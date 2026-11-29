"""Offline assistant (brief 4.8–4.9).

Pipeline per question: language (lang field > detection) -> intent (rules -> embedding centroid -> local LLM) ->
place slot (fuzzy gazetteer over all name variants, transliteration-insensitive) -> handler. Handlers take facts only
from the knowledge base and numbers only from the route module; every claim carries a citation
kb:place:<id>#<field> or calc:<trip_id>#<part>. When a fact is not in the base the assistant says what is missing.

mode="baseline": plain keyword search (BM25) that returns the best-matching KB passage; kept for comparison."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

from ..assess import assess_trip, fmt_dt, load_kb, parse_dt, Cliffs
from ..graph import Graph, GraphError
from ..sun import night_window_containing
from .intents import CentroidClassifier, LLMIntent, describe_is_generic, price_only, rule_intents
from .retrieval import MODELS, Embedder, KBIndex, analyze
from .text import detect_lang, fold

ROOT = Path(__file__).resolve().parents[2]
STATE = Path(os.environ.get("SAFETRIP_STATE", ROOT / "state"))
LANGS = ("ru", "kk", "en")


# ------------------------------------------------------------------ formatting
def hm(minutes: float, lang: str) -> str:
    m = int(round(abs(minutes)))
    h, mm = divmod(m, 60)
    u = {"ru": ("ч", "мин"), "kk": ("сағ", "мин"), "en": ("h", "min")}[lang]
    if h and mm:
        return f"{h} {u[0]} {mm:02d} {u[1]}"
    if h:
        return f"{h} {u[0]}"
    return f"{mm} {u[1]}"


def km(x: float, lang: str) -> str:
    s = f"{x:.1f}"
    return (s if lang == "en" else s.replace(".", ",")) + (" km" if lang == "en" else " км")


def clock(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def day_note(dt: datetime, ref: datetime, lang: str) -> str:
    if dt.date() == ref.date():
        return ""
    return {"ru": f" ({dt.strftime('%d.%m')})", "kk": f" ({dt.strftime('%d.%m')})", "en": f" ({dt.strftime('%d %b')})"}[lang]


def name_of(rec: dict, lang: str) -> str:
    names = rec.get("names") or {}
    for l in (lang, "ru", "kk", "en"):
        if names.get(l):
            return names[l][0]
    return rec["id"]


MISSING = {
    "node": {"ru": "текущий узел маршрута (context.node)", "kk": "маршруттағы ағымдағы түйін (context.node)", "en": "the current route node (context.node)"},
    "now": {"ru": "текущее время (context.now)", "kk": "ағымдағы уақыт (context.now)", "en": "the current time (context.now)"},
    "target": {"ru": "цель поездки (context.target или название места)", "kk": "сапар мақсаты (context.target немесе орын атауы)", "en": "the destination (context.target or a place name)"},
    "place": {"ru": "название места из базы", "kk": "базадағы орын атауы", "en": "a place name from the knowledge base"},
    "trip": {"ru": "данные поездки (context.trip_id)", "kk": "сапар деректері (context.trip_id)", "en": "the trip data (context.trip_id)"},
    "fuel": {"ru": "остаток топлива и запас хода машины", "kk": "жанармай қалдығы мен көліктің жүріс қоры", "en": "the remaining fuel and the vehicle range"},
}
TOPIC = {
    "weather": ({"ru": "прогноз погоды", "kk": "ауа райы болжамы", "en": "the weather forecast"},
                [r"погод", r"прогноз", r"ауа раи", r"weather", r"forecast", r"ветер завтра"]),
    "price": ({"ru": "цены", "kk": "бағалар", "en": "prices"}, [r"цен", r"стоимост", r"стоит", r"\bбаг", r"price", r"cost", r"тенге\b"]),
    "booking": ({"ru": "бронирование", "kk": "брондау", "en": "booking"}, [r"брон", r"book"]),
    "internet": ({"ru": "интернет и Wi-Fi", "kk": "интернет пен Wi-Fi", "en": "internet and Wi-Fi"}, [r"wi-?fi", r"интернет", r"internet", r"ваи ?фаи"]),
    "food": ({"ru": "кафе и питание", "kk": "кафе мен тамақтану", "en": "cafes and food"}, [r"кафе", r"ресторан", r"restaurant", r"меню", r"асхана", r"поесть", r"покушать", r"тамак", r"\bfood\b", r"\beat\b"]),
    "taxi": ({"ru": "такси и трансфер", "kk": "такси мен трансфер", "en": "taxis and transfers"}, [r"такси", r"taxi", r"трансфер", r"transfer"]),
}
T = {
    "no_place": {"ru": "Не нашёл в базе место из вопроса. Нужно: {m}.", "kk": "Сұрақтағы орын базадан табылмады. Қажет: {m}.",
                 "en": "I could not find the place from the question in the knowledge base. Needed: {m}."},
    "unknown_place": {"ru": "Места «{p}» нет в офлайн-базе, поэтому ответить не могу.",
                      "kk": "«{p}» деген орын офлайн-базада жоқ, сондықтан жауап бере алмаймын.",
                      "en": "“{p}” is not in the offline knowledge base, so I cannot answer."},
    "need": {"ru": "Для ответа не хватает данных: {m}.", "kk": "Жауап беру үшін деректер жетіспейді: {m}.", "en": "Not enough data to answer: {m}."},
    "no_field": {"ru": "В базе нет подтверждённых сведений о {f} для места «{p}».",
                 "kk": "Базада «{p}» үшін {f} туралы расталған мәлімет жоқ.",
                 "en": "The knowledge base has no confirmed information on {f} for “{p}”."},
    "oos": {"ru": "В офлайн-базе нет сведений по теме: {t}.", "kk": "Офлайн-базада мына тақырып бойынша мәлімет жоқ: {t}.", "en": "The offline knowledge base has no information on {t}."},
    "oos_part": {"ru": " Нет данных в базе по теме: {t}.", "kk": " Мына тақырып бойынша базада мәлімет жоқ: {t}.", "en": " There is no information on {t} in the base."},
    "no_route": {"ru": "По графу дорог нет пути от «{a}» до «{b}».", "kk": "Жол графында «{a}» мен «{b}» арасында жол жоқ.",
                 "en": "The road graph has no path from “{a}” to “{b}”."},
}
FIELD_WORD = {
    "rules": {"ru": "правилах посещения", "kk": "келу ережелері", "en": "visiting rules"},
    "hours": {"ru": "часах работы", "kk": "жұмыс уақыты", "en": "opening hours"},
    "lodging": {"ru": "ночлеге", "kk": "түнеу орны", "en": "overnight stay"},
    "contacts": {"ru": "контактах", "kk": "байланыс", "en": "contacts"},
}


FIELD_CUES = {
    "elevation_source": r"глубин|глубок|ниже уровня|метр|терен|тереңд|deep|depth|below sea",
    "elevation": r"высот|биікт|биикт|метр|high|elevation|altitude",
    "heritage": r"юнеско|unesco|наслед|мура|мұра|heritage",
    "person": r"кто так|кто ето|кто он[аи]?\b|who'?s\b|кто был|ким болг|кім болғ|who was|who is|биография|омир",
    "distance_from_aktau": r"далеко|как ехать|добрат|кашык|қашық|how far|get there|how to get",
    "population": r"населен|жител|живет|живут|халк|халқ|тұрады|турады|population|people live|inhabitants",
    "lodging": r"ночев|переноч|туне|түне|stay|overnight",
    "fuel_types": r"топлив|дизел|аи-?92|газ|жанармаи түр|fuel type|diesel|lpg",
    "brand": r"бренд|brand|компан",
}


WHEN_Q = re.compile(r"\bкогда\b|во сколько|в котором часу|\bkogda\b|vo skolko|қашан|\bkashan\b|\bqashan\b|қай уақытта|нешеде|\bwhen\b|what time")
MAKE_IT_Q = re.compile(r"успе|успее|жетеміз|жетемiз|жетем|zhetemiz|make it|in time|before (dark|sunset)|до заката|до темноты|күн батқанша|kun batqansha")

class Assistant:
    def __init__(self, graph_path=None, trips_paths=None, mode="hybrid", use_llm=True, kb_path=None):
        self.mode = mode
        self.use_llm = use_llm and mode == "hybrid"
        self.graph_path = Path(graph_path or ROOT / "data" / "geo" / "roads.geojson")
        self.graph = Graph.load(self.graph_path)
        self.kb = load_kb(Path(kb_path) if kb_path else None)
        self.cliffs = Cliffs.load(ROOT / "data" / "geo" / "cliffs.geojson")
        self.index = KBIndex(self.kb, dense=(mode == "hybrid"))
        self.clf = None
        if mode == "hybrid" and self.index.dense is not None:
            try:
                self.clf = CentroidClassifier(self.index.emb)
            except Exception:  # pragma: no cover
                self.clf = None
        self.trips = {}
        paths = list(trips_paths or [])
        if not paths:
            paths = sorted((ROOT / "data" / "trips").glob("trips_*.jsonl"))
        paths.append(STATE / "trips_seen.jsonl")  # trips passed to `safetrip assess` earlier
        canon = {}
        for p in paths:
            p = Path(p)
            if p.exists():
                for line in p.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        try:
                            t = json.loads(line)
                            self.trips[t["trip_id"]] = t
                            if p.name != "trips_seen.jsonl":
                                canon[t["trip_id"]] = t
                        except (json.JSONDecodeError, KeyError):
                            pass
        for tid, t in list(self.trips.items()):  # a remembered trip on nodes this graph lacks and no graph of its own
            if not t.get("_graph") and tid in canon and not all(n in self.graph.nodes for d in t.get("days", []) for n in d.get("nodes", [])):
                self.trips[tid] = canon[tid]
        self.node_place = {}
        for pid, rec in self.kb.items():
            if rec.get("node"):
                self.node_place.setdefault(rec["node"], pid)
        self.last_debug = {}

    # ------------------------------------------------------------------ helpers
    def _place_for_node(self, node):
        if node is None:
            return None
        if node in self.kb:
            return self.kb[node]
        pid = self.node_place.get(node) or (self.graph.nodes.get(node) or {}).get("place_id")
        return self.kb.get(pid) if pid else None

    def _node_for_place(self, rec):
        if rec is None:
            return None
        if rec.get("node") and rec["node"] in self.graph.nodes:
            return rec["node"]
        if rec["id"] in self.graph.nodes:
            return rec["id"]
        return None

    def _places_in(self, q):
        hits = self.index.find_places(q, max_hits=4)
        # keep the order of appearance in the question
        ft = fold(q)
        hits.sort(key=lambda h: ft.find(h[3].split()[0]) if h[3].split()[0] in ft else 999)
        return [self.kb[h[0]] for h in hits]

    def _unknown_name(self, q):
        """A capitalised word that is not a known place and not the first word (likely an unknown place name)."""
        words = re.findall(r"[A-ZА-ЯЁӘҒҚҢӨҰҮҺІ][\w\-]{3,}", q)
        stop = {"What", "Where", "Will", "When", "How", "Tell", "Какие", "Какой", "Какая", "Где", "Что", "Как", "Сколько",
                "Есть", "Расскажи", "Можно", "Успею", "Успеем", "Қандай", "Қайда", "Қанша", "Айтып", "Бар", "Мен", "Біз",
                "Is", "Are", "Do", "Does", "Can", "Which", "Wi-Fi", "Иә", "Да"}
        for w in words:
            if w in stop or q.startswith(w):
                continue
            if not self.index.find_places(w, max_hits=1):
                return w
        return None

    def _graphs_for(self, trip):
        """A trip assessed earlier on another road graph (`safetrip assess --graph ...`) is answered on that graph."""
        gp, cp = (trip or {}).get("_graph"), (trip or {}).get("_cliffs")
        if not gp or not Path(gp).exists() or Path(gp).resolve() == self.graph_path.resolve():
            return self.graph, self.cliffs
        cache = self.__dict__.setdefault("_gcache", {})
        if gp not in cache:
            cache[gp] = (Graph.load(gp), Cliffs.load(cp) if cp and Path(cp).exists() else None)
        return cache[gp]

    def _trip(self, ctx):
        tid = (ctx or {}).get("trip_id")
        return self.trips.get(tid) if tid else None

    def _save_calc(self, cid, part, rec):
        try:
            d = STATE / "calc"
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', cid)}.json"
            cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
            cur[part] = rec
            p.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass

    def _oos_topics(self, q):
        t = fold(q) + " " + q.lower()
        return [k for k, (_, pats) in TOPIC.items() if any(re.search(p, t) for p in pats)]

    # ------------------------------------------------------------------ main
    def answer(self, q: dict) -> dict:
        qid = q.get("qid", "Q")
        text = q.get("question", "")
        lang = q.get("lang") if q.get("lang") in LANGS else detect_lang(text)
        ctx = q.get("context") or {}
        if self.mode == "baseline":
            return self._baseline(qid, text, lang)
        intent, how = self.classify(text)
        self.last_debug = {"intent": intent, "how": how}
        h = getattr(self, f"_h_{intent}", self._h_describe)
        base = (self.graph, self.cliffs)
        try:
            self.graph, self.cliffs = self._graphs_for(self._trip(ctx))
            out = h(qid, text, lang, ctx)
        except GraphError as exc:
            out = self._abstain(lang, T["need"][lang].format(m=str(exc)))
        finally:
            self.graph, self.cliffs = base
        out.update({"qid": qid, "lang": lang, "intent": intent})
        out.setdefault("missing", [])
        return {k: out[k] for k in ("qid", "lang", "answer", "citations", "abstained", "missing", "intent")}

    def classify(self, text):
        hits = [] if os.environ.get("SAFETRIP_NO_RULES") else rule_intents(text)  # ablation switch
        real = [h for h in hits if h != "out_of_scope"]
        if real == ["describe"] and "out_of_scope" in hits and describe_is_generic(text):
            return "out_of_scope", "rules"
        if real and real[0] in ("nearest_fuel", "describe", "lodging", "hours") and price_only(text):
            return "out_of_scope", "rules"
        if real:
            return real[0], "rules"
        if hits:
            return "out_of_scope", "rules"
        if self.clf is not None:
            lab, sc, margin = self.clf.predict(text)
            if margin >= 0.02 or not self.use_llm:
                return lab, f"embedding({sc:.2f},{margin:.2f})"
        if self.use_llm:
            llm = LLMIntent.get(MODELS)
            if llm is not None:
                it, _ = llm.classify(text)
                if it:
                    return it, "llm"
        if self.clf is not None:
            return lab, "embedding-lowmargin"
        return "describe", "default"

    def _abstain(self, lang, msg, missing=None):
        return {"answer": msg, "citations": [], "abstained": True, "missing": missing or []}

    def _ok(self, msg, cites, missing=None):
        return {"answer": msg, "citations": list(dict.fromkeys(cites)), "abstained": False, "missing": missing or []}

    def _with_oos(self, out, text, lang):
        """Partial answer: append what is missing for side questions (brief 4.9)."""
        tops = self._oos_topics(text)
        if tops and not out["abstained"]:
            words = ", ".join(TOPIC[t][0][lang] for t in tops)
            out["answer"] += T["oos_part"][lang].format(t=words)
            out["missing"] = out.get("missing", []) + tops
        return out

    def _resolve_place(self, text, ctx, prefer_target=False):
        found = self._places_in(text)
        if found:
            return found[0]
        for key in (("target", "place_id", "node") if prefer_target else ("place_id", "target", "node")):
            v = ctx.get(key)
            if v:
                rec = self._place_for_node(v) or self.kb.get(v)
                if rec:
                    return rec
        return None

    def _target_node(self, text, ctx):
        """A place named in the question wins over the trip's context target (the user asks about it on purpose);
        the current position is never the target."""
        here = ctx.get("node")
        for rec in self._places_in(text):
            n = self._node_for_place(rec)
            if n and str(n) != str(here):
                return n
        return ctx.get("target")

    # ------------------------------------------------------------------ handlers
    def _route(self, src, dst):
        path = self.graph.shortest_path(src, dst)
        return path, sum(e.length_km for e in path), sum(e.drive_min for e in path)

    def _h_sunset_eta(self, qid, text, lang, ctx):
        node, now = ctx.get("node"), ctx.get("now")
        target = self._target_node(text, ctx)
        miss = [k for k, v in (("node", node), ("now", now), ("target", target)) if not v]
        if miss:
            return self._abstain(lang, T["need"][lang].format(m="; ".join(MISSING[m][lang] for m in miss)), miss)
        trip = self._trip(ctx)
        cid = ctx.get("trip_id") or qid
        path, dist, mins = self._route(node, target)
        t0 = parse_dt(now)
        arrive = t0 + timedelta(minutes=mins)
        wins = []
        for d in (trip or {}).get("days", []):
            for w in d.get("night_windows", []) or []:
                if str(w.get("node")) == str(target):
                    wins.append((parse_dt(w["sunset_at"]), parse_dt(w["next_sunrise_at"])))
        for w in (trip or {}).get("night_windows", []) or []:
            if str(w.get("node")) == str(target):
                wins.append((parse_dt(w["sunset_at"]), parse_dt(w["next_sunrise_at"])))
        method = "input"
        if wins:
            cov = [w for w in wins if w[0] <= arrive <= w[1]]
            ss, sr = cov[0] if cov else min(wins, key=lambda w: abs((w[0] - arrive).total_seconds()))
        else:
            c = self.graph.node_coords(target)
            if not c:
                return self._abstain(lang, T["need"][lang].format(m={"ru": "время заката в точке назначения", "kk": "межелі нүктедегі күн бату уақыты", "en": "the sunset time at the destination"}[lang]), ["sunset_at"])
            ss, sr = night_window_containing(arrive, c[0], c[1])
            if arrive < ss - timedelta(hours=20):
                ss, sr = night_window_containing(ss - timedelta(hours=12), c[0], c[1])
            method = "astronomical_noaa"
        margin = (ss - arrive).total_seconds() / 60
        rec = {"from": node, "to": target, "now": now, "edges": [e.id for e in path], "distance_km": round(dist, 1),
               "drive_min": round(mins), "arrive_at": fmt_dt(arrive), "sunset_at": fmt_dt(ss), "next_sunrise_at": fmt_dt(sr),
               "sunset_method": method, "minutes_before_sunset": round(margin)}
        self._save_calc(cid, "route", rec)
        dn = day_note(arrive, t0, lang)
        # "when is sunset?" gets the time first; "will we make it?" gets yes / no first
        if WHEN_Q.search(text.lower()) and not MAKE_IT_Q.search(text.lower()) and arrive < sr:
            late = arrive > ss
            msg = {"ru": f"Закат в {clock(ss)}. Расчётное прибытие в {clock(arrive)}{dn}" + (f" — на {hm(-margin, lang)} позже заката. Выезжайте раньше или запланируйте ночёвку по пути." if late else f", запас времени — {hm(margin, lang)}."),
                   "kk": f"Күн {clock(ss)}-де батады. Сағат {clock(arrive)}-де{dn} жетесіз" + (f" — күн батқаннан {hm(-margin, lang)} кейін. Ертерек шығыңыз немесе жолда түнеуді жоспарлаңыз." if late else f", уақыт қоры — {hm(margin, lang)}."),
                   "en": f"Sunset is at {clock(ss)}. Arrival is at {clock(arrive)}{dn}" + (f", {hm(-margin, lang)} after sunset. Leave earlier or plan an overnight stop." if late else f", {hm(margin, lang)} before it.")}[lang]
            return self._ok(msg, [f"calc:{cid}#route"])
        if arrive <= ss:
            msg = {"ru": f"Да. Расчётное прибытие в {clock(arrive)}{dn}, закат в {clock(ss)}. Запас времени — {hm(margin, lang)}.",
                   "kk": f"Иә, сағат {clock(arrive)}-де{dn} жетесіз. Күн {clock(ss)}-де батады. Уақыт қоры — {hm(margin, lang)}.",
                   "en": f"Yes. Arrival is at {clock(arrive)}{dn}, {hm(margin, lang)} before sunset ({clock(ss)})."}[lang]
        elif arrive < sr:
            msg = {"ru": f"Нет. Расчётное прибытие в {clock(arrive)}{dn} — на {hm(-margin, lang)} позже заката ({clock(ss)}). Выезжайте раньше или запланируйте ночёвку по пути.",
                   "kk": f"Жоқ. Сағат {clock(arrive)}-де{dn} жетесіз — күн батқаннан ({clock(ss)}) {hm(-margin, lang)} кейін. Ертерек шығыңыз немесе жолда түнеуді жоспарлаңыз.",
                   "en": f"No. Arrival is at {clock(arrive)}{dn}, {hm(-margin, lang)} after sunset ({clock(ss)}). Leave earlier or plan an overnight stop."}[lang]
        else:
            msg = {"ru": f"Прибытие в {clock(arrive)}{dn}, уже после восхода ({clock(sr)}): дорога придётся на ночь.",
                   "kk": f"Сағат {clock(arrive)}-де{dn} жетесіз, күн шыққаннан ({clock(sr)}) кейін: жол түнге түседі.",
                   "en": f"Arrival is at {clock(arrive)}{dn}, after sunrise ({clock(sr)}): the drive runs through the night."}[lang]
        return self._ok(msg, [f"calc:{cid}#route"])

    def _fuel_candidates(self, ctx):
        trip = self._trip(ctx)
        if trip and trip.get("fuel_stations") is not None:
            ids = [s if isinstance(s, str) else s.get("node") for s in trip["fuel_stations"]
                   if isinstance(s, str) or s.get("available", True)]
        else:
            ids = [pid for pid, r in self.kb.items() if r.get("type") == "fuel"]
        nodes = {}
        for pid in ids:
            rec = self.kb.get(pid)
            n = self._node_for_place(rec) if rec else (pid if pid in self.graph.nodes else None)
            if n:
                nodes[n] = rec
        return nodes

    def _h_nearest_fuel(self, qid, text, lang, ctx):
        node = ctx.get("node")
        if not node:
            rec = self._resolve_place(text, {})
            node = self._node_for_place(rec)
        if not node:
            return self._abstain(lang, T["need"][lang].format(m=MISSING["node"][lang]), ["node"])
        cand = self._fuel_candidates(ctx)
        if not cand:
            return self._abstain(lang, {"ru": "В данных поездки нет доступных заправок.", "kk": "Сапар деректерінде қолжетімді жанармай бекеті жоқ.",
                                        "en": "The trip data lists no available fuel stations."}[lang], ["fuel_stations"])
        dist = self.graph.distances_from(node)
        reach = [(round(dist[n][0], 9), (rec or {}).get("id", n), n) for n, rec in cand.items() if n in dist]
        if not reach:
            return self._abstain(lang, {"ru": "От текущей точки по графу не доехать ни до одной доступной заправки.",
                                        "kk": "Ағымдағы нүктеден граф бойынша бірде-бір бекетке жету мүмкін емес.",
                                        "en": "No available fuel station is reachable from the current node on the road graph."}[lang], ["route"])
        d, pid, n = min(reach)  # brief 4.8: minimal path length; on ties the smaller ID
        rec = cand[n]
        mins = dist[n][1]
        cid = ctx.get("trip_id") or qid
        self._save_calc(cid, "nearest_fuel", {"from": node, "station": pid, "node": n, "distance_km": round(d, 1),
                                              "drive_min": round(mins), "edges": dist[n][2],
                                              "candidates": len(reach)})
        nm = name_of(rec, lang) if rec else n
        brand = ((rec or {}).get("fields", {}).get("brand") or {}).get("value")
        nm_full = f"{nm} ({brand})" if brand and brand.lower() not in nm.lower() else nm
        cites = [f"kb:place:{pid}#description", f"calc:{cid}#nearest_fuel"]
        if d == 0:
            msg = {"ru": f"Вы уже у заправки: {nm_full}.", "kk": f"Сіз жанармай бекетінің жанындасыз: {nm_full}.",
                   "en": f"You are already at a fuel station: {nm_full}."}[lang]
        else:
            msg = {"ru": f"Ближайшая доступная заправка — {nm_full}: {km(d, lang)} по дорогам, около {hm(mins, lang)} в пути.",
                   "kk": f"Ең жақын қолжетімді жанармай бекеті — {nm_full}: жол бойынша {km(d, lang)}, шамамен {hm(mins, lang)}.",
                   "en": f"The nearest available fuel station is {nm_full}: {km(d, lang)} by road, about {hm(mins, lang)} of driving."}[lang]
        hours = ((rec or {}).get("fields") or {}).get("hours")
        if hours and hours.get(lang):
            msg += " " + hours[lang]
            cites.append(f"kb:place:{pid}#hours")
        return self._ok(msg, cites)

    def _h_fuel_range(self, qid, text, lang, ctx):
        trip = self._trip(ctx)
        node = ctx.get("node")
        target = self._target_node(text, ctx)
        veh = (trip or {}).get("vehicle") or {}
        full = ctx.get("full_range_km") or veh.get("full_range_km")
        frac = ctx.get("fuel_fraction", veh.get("fuel_fraction"))
        miss = [k for k, v in (("node", node), ("target", target)) if not v] + ([] if full and frac is not None else ["fuel"])
        if miss:
            return self._abstain(lang, T["need"][lang].format(m="; ".join(MISSING[m][lang] for m in miss)), miss)
        path, dist, mins = self._route(node, target)
        avail = float(full) * float(frac)
        thr = 0.8 * avail
        cid = ctx.get("trip_id") or qid
        self._save_calc(cid, "fuel_range", {"from": node, "to": target, "distance_km": round(dist, 1), "available_range_km": round(avail, 1),
                                            "threshold_km": round(thr, 1), "edges": [e.id for e in path]})
        nm = name_of(self._place_for_node(target), lang) if self._place_for_node(target) else target
        if dist <= thr:
            msg = {"ru": f"Да, по конкурсному приближению хватит: до «{nm}» {km(dist, lang)}, запас хода {km(avail, lang)} (порог 80% — {km(thr, lang)}). Запас хода — приближение, проверяйте датчик топлива.",
                   "kk": f"Иә, шамамен жетеді: «{nm}» дейін {km(dist, lang)}, жүріс қоры {km(avail, lang)} (80% шегі — {km(thr, lang)}). Жүріс қоры — шамалы есеп, жанармай датчигін тексеріңіз.",
                   "en": f"Yes, by the contest approximation: {km(dist, lang)} to “{nm}”, range {km(avail, lang)} (80% threshold {km(thr, lang)}). The range is an approximation; watch your fuel gauge."}[lang]
        else:
            msg = {"ru": f"Нет, это риск: до «{nm}» {km(dist, lang)}, а 80% запаса хода — {km(thr, lang)} (запас {km(avail, lang)}). Заправьтесь по пути или возьмите запас топлива.",
                   "kk": f"Жоқ, бұл қауіп: «{nm}» дейін {km(dist, lang)}, ал жүріс қорының 80%-ы — {km(thr, lang)} (қор {km(avail, lang)}). Жолда жанармай құйыңыз немесе қосалқы жанармай алыңыз.",
                   "en": f"No, this is a risk: {km(dist, lang)} to “{nm}” while 80% of the range is {km(thr, lang)} (range {km(avail, lang)}). Refuel on the way or carry spare fuel."}[lang]
        return self._ok(msg, [f"calc:{cid}#fuel_range"])

    def _h_distance(self, qid, text, lang, ctx):
        found = self._places_in(text)
        nodes = [(r, self._node_for_place(r)) for r in found]
        nodes = [(r, n) for r, n in nodes if n]
        src = ctx.get("node")
        dst_rec = None
        if len(nodes) >= 2:
            (r0, src), (dst_rec, dst) = nodes[0], nodes[1]
        elif len(nodes) == 1:
            dst_rec, dst = nodes[0]
        else:
            dst = ctx.get("target")
            dst_rec = self._place_for_node(dst)
        if dst_rec is not None and not src:
            f = (dst_rec.get("fields") or {}).get("distance_from_aktau")
            if f and f.get(lang):
                return self._ok(f[lang], [f"kb:place:{dst_rec['id']}#distance_from_aktau"])
        miss = [k for k, v in (("node", src), ("target", dst)) if not v]
        if miss == ["node"] and dst_rec is not None:
            return self._h_describe(qid, text, lang, ctx)  # no origin: give the sourced description of the place
        if miss:
            return self._abstain(lang, T["need"][lang].format(m="; ".join(MISSING[m][lang] for m in miss)), miss)
        path, dist, mins = self._route(src, dst)
        cid = ctx.get("trip_id") or qid
        self._save_calc(cid, "distance", {"from": src, "to": dst, "distance_km": round(dist, 1), "drive_min": round(mins),
                                          "edges": [e.id for e in path]})
        a = name_of(self._place_for_node(src), lang) if self._place_for_node(src) else src
        b = name_of(dst_rec, lang) if dst_rec else dst
        surf = {}
        for e in path:
            surf[e.surface] = surf.get(e.surface, 0) + e.length_km
        unp = sum(v for k, v in surf.items() if k != "asphalt")
        msg = {"ru": f"От «{a}» до «{b}» {km(dist, lang)} по графу дорог, около {hm(mins, lang)} за рулём без остановок",
               "kk": f"«{a}» мен «{b}» арасы жол графы бойынша {km(dist, lang)}, аялдамасыз шамамен {hm(mins, lang)}",
               "en": f"From “{a}” to “{b}” it is {km(dist, lang)} on the road graph, about {hm(mins, lang)} of driving without stops"}[lang]
        if unp > 0.5:
            msg += {"ru": f"; из них без асфальта {km(unp, lang)}.", "kk": f"; оның ішінде асфальтсыз {km(unp, lang)}.",
                    "en": f"; {km(unp, lang)} of it unpaved."}[lang]
        else:
            msg += "."
        return self._ok(msg, [f"calc:{cid}#distance"])

    def _field_answer(self, qid, text, lang, ctx, field):
        found = self._places_in(text)
        # "hours of the Silk Way hotel in Beyneu": answer from the named place that actually has the field
        rec = next((r for r in found if (r.get("fields") or {}).get(field)), None) or self._resolve_place(text, ctx)
        if rec is None:
            unk = self._unknown_name(text)
            if unk:
                return self._abstain(lang, T["unknown_place"][lang].format(p=unk), ["place"])
            return self._abstain(lang, T["no_place"][lang].format(m=MISSING["place"][lang]), ["place"])
        f = (rec.get("fields") or {}).get(field)
        if not f or not f.get(lang):
            return self._abstain(lang, T["no_field"][lang].format(f=FIELD_WORD[field][lang], p=name_of(rec, lang)), [field])
        out = self._ok(f[lang], [f"kb:place:{rec['id']}#{field}"])
        if f.get("lang_status", {}).get(lang) == "translated":
            out["answer"] += {"ru": " (перевод, ожидает проверки)", "kk": " (аударма, тексерілуде)", "en": " (translated, pending review)"}[lang]
        return out

    def _h_rules(self, qid, text, lang, ctx):
        return self._with_oos(self._field_answer(qid, text, lang, ctx, "rules"), text, lang)

    def _h_hours(self, qid, text, lang, ctx):
        return self._with_oos(self._field_answer(qid, text, lang, ctx, "hours"), text, lang)

    def _h_lodging(self, qid, text, lang, ctx):
        out = self._field_answer(qid, text, lang, ctx, "lodging")
        if out["abstained"] and out.get("missing") == ["lodging"]:
            near = self._lodging_near(self._resolve_place(text, ctx))
            if near:
                rec, items = near
                names = "; ".join(name_of(r, lang) for r, _ in items)
                msg = {"ru": f"В базе есть места ночлега рядом с «{name_of(rec, lang)}»: {names}. Цен и наличия мест в базе нет.",
                       "kk": f"Базада «{name_of(rec, lang)}» маңында түнеу орындары бар: {names}. Бағалар мен бос орындар туралы базада мәлімет жоқ.",
                       "en": f"The base lists places to stay near “{name_of(rec, lang)}”: {names}. Prices and availability are not in the base."}[lang]
                out = self._ok(msg, [f"kb:place:{r['id']}#description" for r, _ in items], missing=["price"])
        return self._with_oos(out, text, lang)

    def _lodging_near(self, rec, radius_km=20.0):
        """Lodging records of the base within radius of a settlement (straight-line distance, nearest first)."""
        from ..graph import haversine_km
        if rec is None or not rec.get("coordinates"):
            return None
        items = []
        for r in self.kb.values():
            if r.get("type") == "lodging" and r.get("coordinates") and r["id"] != rec["id"]:
                d = haversine_km(rec["coordinates"], r["coordinates"])
                if d <= radius_km:
                    items.append((r, d))
        items.sort(key=lambda x: (x[1], x[0]["id"]))
        return (rec, items[:3]) if items else None

    def _h_contacts(self, qid, text, lang, ctx):
        em = self.kb.get("emergency-kz")
        found = [r for r in self._places_in(text) if r["id"] != "emergency-kz"]
        if em is None:
            return self._abstain(lang, T["no_field"][lang].format(f=FIELD_WORD["contacts"][lang], p="—"), ["contacts"])
        c = em["fields"]["contacts"]
        if found and not (found[0].get("fields") or {}).get("contacts"):
            nm = name_of(found[0], lang)
            pre = {"ru": f"Телефона места «{nm}» в базе нет (храним только официальные номера). ",
                   "kk": f"«{nm}» орнының телефоны базада жоқ (тек ресми нөмірлер сақталады). ",
                   "en": f"The base has no phone number for “{nm}” (only official numbers are stored). "}[lang]
            return self._ok(pre + c[lang], ["kb:place:emergency-kz#contacts"], missing=[f"contacts:{found[0]['id']}"])
        return self._ok(c[lang], ["kb:place:emergency-kz#contacts"])

    def _h_trip_risk(self, qid, text, lang, ctx):
        trip = self._trip(ctx)
        if trip is None:
            return self._abstain(lang, T["need"][lang].format(m=MISSING["trip"][lang]), ["trip"])
        res = assess_trip(trip, self.graph, self.cliffs)
        self._save_calc(trip["trip_id"], "factors", {"risk": res["risk"], "factors": res["factors"], "mitigations": res["mitigations"]})
        body = res[f"summary_{lang}"]
        return self._ok(body, [f"calc:{trip['trip_id']}#factors"])

    def _h_out_of_scope(self, qid, text, lang, ctx):
        tops = self._oos_topics(text) or ["other"]
        words = ", ".join(TOPIC[t][0][lang] for t in tops if t in TOPIC) or {"ru": "этот вопрос", "kk": "бұл сұрақ", "en": "this question"}[lang]
        return self._abstain(lang, T["oos"][lang].format(t=words), tops)

    def _h_describe(self, qid, text, lang, ctx):
        found = self._places_in(text)
        rec = found[0] if found else None
        if rec is None:
            unk = self._unknown_name(text)
            if unk:
                return self._abstain(lang, T["unknown_place"][lang].format(p=unk), ["place"])
            rec = self._resolve_place(text, ctx)
        if rec is None:
            return self._abstain(lang, T["no_place"][lang].format(m=MISSING["place"][lang]), ["place"])
        fields = [k for k, v in (rec.get("fields") or {}).items() if isinstance(v, dict) and v.get(lang)]
        if not fields:
            return self._abstain(lang, T["no_field"][lang].format(f={"ru": "этом месте", "kk": "бұл орын", "en": "this place"}[lang], p=name_of(rec, lang)), ["description"])
        best = "description" if "description" in fields else fields[0]
        cued = [f for f in fields if f in FIELD_CUES and re.search(FIELD_CUES[f], fold(text) + " " + text.lower())]
        if cued:
            # several candidate fields: let hybrid retrieval (BM25 + embeddings) rank them
            hits = self.index.search(text, k=len(cued), field_filter=set(cued), place_filter={rec["id"]},
                                     use_dense=self.index.dense is not None)
            best = hits[0]["field"] if hits else cued[0]
        f = rec["fields"][best]
        out = self._ok(f[lang], [f"kb:place:{rec['id']}#{best}"])
        if f.get("lang_status", {}).get(lang) == "translated":
            out["answer"] += {"ru": " (перевод, ожидает проверки)", "kk": " (аударма, тексерілуде)", "en": " (translated, pending review)"}[lang]
        return self._with_oos(out, text, lang)

    # ------------------------------------------------------------------ baseline
    def _baseline(self, qid, text, lang):
        hits = self.index.search(text, k=1, use_dense=False)
        if not hits or (hits[0].get("bm25") or 0) < 3.0:
            return {"qid": qid, "lang": lang, "answer": {"ru": "Не знаю.", "kk": "Білмеймін.", "en": "I don't know."}[lang],
                    "citations": [], "abstained": True, "missing": [], "intent": "baseline"}
        h = hits[0]
        rec = self.kb[h["place"]]
        txt = rec["fields"][h["field"]].get(lang) or h["text"]
        return {"qid": qid, "lang": lang, "answer": txt, "citations": [f"kb:place:{h['place']}#{h['field']}"],
                "abstained": False, "missing": [], "intent": "baseline"}
