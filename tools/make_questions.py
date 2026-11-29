"""Question set for `safetrip ask` (brief 6.3): kk / ru / en, ~15% correct refusals, frozen train/val split.

Questions were written by the team with AI assistance (wording variants, Kazakh phrasing, Latin transliteration,
typos, mixed-language inserts) and checked by hand. Gold labels are NOT the assistant's output:
 * reference facts are KB field ids chosen by hand (kb:place:<id>#<field>);
 * numbers (arrival, sunset, km, risk level) are recomputed here by an independent route implementation
   (tools/reference_labels.py: own graph loader and Dijkstra) and the NOAA routine (safetrip/sun.py);
 * refusals list what is missing.

Gold per question: intent, abstain, citations (all must be present), must_contain (each item a string or a list of
alternatives, compared after normalising decimal commas), missing (topic of the refusal or of the unanswered part).
Split: random.Random(5) shuffle per language, a third to val. Val is frozen before any tuning on these questions."""
import json
import math
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from reference_labels import SPEED, load_graph, path, label, cliff_fn  # noqa: E402
from safetrip.sun import night_window_containing  # noqa: E402

E, OUT, N = load_graph(ROOT / "data/geo/roads.geojson")
KB = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "data/kb/places.jsonl", encoding="utf-8")}
TRIPS = {json.loads(l)["trip_id"]: json.loads(l) for l in open(ROOT / "data/trips/trips_all.jsonl", encoding="utf-8")}
YES = {"ru": ("Да", "Нет"), "kk": ("Иә", "Жоқ"), "en": ("Yes", "No")}
LEVEL = {"red": {"ru": "красный", "kk": "қызыл", "en": "red"}, "yellow": {"ru": "жёлтый", "kk": "сары", "en": "yellow"},
         "green": {"ru": "зелёный", "kk": "жасыл", "en": "green"}}


def route(a, b):
    p = path(OUT, a, b)
    return p, sum(E[e]["length_km"] for e in p), sum(60 * E[e]["length_km"] / SPEED[E[e]["surface"]] for e in p)


def node_of(pid):
    r = KB.get(pid)
    if r and r.get("node") in N:
        return r["node"]
    return pid if pid in N else None


def k1(x):
    return f"{x:.1f}"


# ------------------------------------------------------------------ gold builders
def g_sunset(lang, ctx):
    _, dist, mins = route(ctx["node"], ctx["target"])
    t = datetime.fromisoformat(ctx["now"]) + timedelta(minutes=mins)
    trip = TRIPS[ctx["trip_id"]]
    wins = [(datetime.fromisoformat(w["sunset_at"]), datetime.fromisoformat(w["next_sunrise_at"]))
            for d in trip["days"] for w in d.get("night_windows", []) if w["node"] == ctx["target"]]
    if wins:
        cov = [w for w in wins if w[0] <= t <= w[1]]
        ss, sr = cov[0] if cov else min(wins, key=lambda w: abs((w[0] - t).total_seconds()))
    else:
        c = N[ctx["target"]]["c"]
        ss, sr = night_window_containing(t, c[0], c[1])
    mc = [t.strftime("%H:%M"), ss.strftime("%H:%M")]
    if t <= ss:
        mc.append(YES[lang][0])
    elif t < sr:
        mc.append(YES[lang][1])
    return {"intent": "sunset_eta", "abstain": False, "citations": [f"calc:{ctx['trip_id']}#route"], "must_contain": mc}


def g_fuel(lang, ctx):
    trip = TRIPS.get(ctx.get("trip_id"))
    ids = trip["fuel_stations"] if trip else [p for p, r in KB.items() if r["type"] == "fuel"]
    if not ids:
        return {"intent": "nearest_fuel", "abstain": True, "citations": [], "must_contain": [], "missing": "fuel_stations"}
    best = None
    for pid in ids:
        n = node_of(pid)
        try:
            _, d, _ = route(ctx["node"], n)
        except ValueError:
            continue
        key = (round(d, 9), pid)
        best = min(best, key) if best else key
    d, pid = best
    cid = ctx.get("trip_id")
    return {"intent": "nearest_fuel", "abstain": False, "citations": [f"kb:place:{pid}#description", f"calc:{cid}#nearest_fuel"],
            "must_contain": [k1(d)]}


def g_range(lang, ctx):
    trip = TRIPS[ctx["trip_id"]]
    v = trip["vehicle"]
    avail = v["full_range_km"] * ctx.get("fuel_fraction", v["fuel_fraction"])
    _, d, _ = route(ctx["node"], ctx["target"])
    return {"intent": "fuel_range", "abstain": False, "citations": [f"calc:{ctx['trip_id']}#fuel_range"],
            "must_contain": [k1(d), YES[lang][0] if d <= 0.8 * avail else YES[lang][1]]}


def g_dist(lang, ctx, qid, a, b):
    _, d, _ = route(node_of(a), node_of(b))
    return {"intent": "distance", "abstain": False, "citations": [f"calc:{ctx.get('trip_id') or qid}#distance"], "must_contain": [k1(d)]}


_CL = cliff_fn(ROOT / "data/geo/cliffs.geojson")


def g_risk(lang, ctx):
    r = label(TRIPS[ctx["trip_id"]], E, OUT, N, _CL)["risk"]
    return {"intent": "trip_risk", "abstain": False, "citations": [f"calc:{ctx['trip_id']}#factors"], "must_contain": [LEVEL[r][lang]]}


def g_field(intent, pid, field, missing=None):
    assert field in KB[pid]["fields"], (pid, field)
    g = {"intent": intent, "abstain": False, "citations": [f"kb:place:{pid}#{field}"], "must_contain": []}
    if missing:
        g["missing"] = missing
    return g


def g_refuse(intent, missing):
    return {"intent": intent, "abstain": True, "citations": [], "must_contain": [], "missing": missing}


# ------------------------------------------------------------------ contexts (trip, current node, destination, time)
def C(trip, node, target=None, now=None, **kw):
    c = {"trip_id": trip, "node": node}
    if target:
        c["target"] = target
    if now:
        c["now"] = now
    c.update(kw)
    return c


S = [  # sunset contexts
    C("T-021", "aktau", "beket-ata", "2027-04-18T07:00:00+05:00"),
    C("T-023", "zhanaozen", "beket-ata", "2026-11-11T14:30:00+05:00"),
    C("T-005", "aktau", "karagiye", "2026-11-18T15:30:00+05:00"),
    C("T-057", "karagiye", "aktau", "2026-11-17T16:10:00+05:00"),
    C("T-037", "shetpe", "tuzbair", "2026-11-19T15:00:00+05:00"),
    C("T-052", "beket-ata", "bozzhyra-viewpoint", "2027-07-23T18:00:00+05:00"),
    C("T-049", "fort-shevchenko", "tamshaly", "2026-11-21T16:00:00+05:00"),
    C("T-014", "shetpe", "sherkala", "2026-11-18T16:20:00+05:00"),
    C("T-027", "zhanaozen", "bozzhyra-viewpoint", "2027-04-19T17:30:00+05:00"),
    C("T-041", "onere-spring", "karynzharyk", "2027-04-10T16:00:00+05:00"),
    C("T-020", "sultan-epe", "fort-shevchenko", "2026-11-12T16:45:00+05:00"),
    C("T-066", "ybykty-say", "aktau", "2026-11-20T16:00:00+05:00"),
    C("T-030", "aktau", "bozzhyra-viewpoint", "2026-11-14T12:00:00+05:00"),
    C("T-045", "zhanaozen", "kyzylkup", "2026-11-16T15:30:00+05:00"),
    C("T-013", "aktau", "sherkala", "2026-09-07T08:00:00+05:00"),
    C("T-063", "torysh", "taushyk", "2026-11-10T16:00:00+05:00"),
    C("T-058", "karagiye", "aktau", "2026-11-14T16:50:00+05:00"),
    C("T-051", "zhanaozen", "tuzbair", "2026-09-08T15:30:00+05:00"),
]
F = [  # nearest-fuel contexts
    C("T-021", "beket-ata"), C("T-027", "bozzhyra-viewpoint"), C("T-037", "tuzbair"), C("T-002", "karagiye"),
    C("T-013", "sherkala"), C("T-041", "onere-spring"), C("T-047", "saura-canyon"), C("T-044", "kyzylkup"),
    C("T-015", "torysh"), C("T-018", "sultan-epe"), C("T-042", "karynzharyk"), C("T-053", "manata-canyon"),
    C("T-055", "ybykty-say"), C("T-050", "shopan-ata"), C("T-025", "senek"),
]
F0 = [C("T-054", "manata-canyon"), C("T-065", "kyzylkup"), C("T-008", "museum-shevchenko")]  # trips without stations
R = [C("T-021", "aktau", "beket-ata", fuel_fraction=0.5), C("T-041", "zhanaozen", "karynzharyk"),
     C("T-027", "aktau", "bozzhyra-viewpoint", fuel_fraction=0.6), C("T-038", "aktau", "beyneu", fuel_fraction=0.7),
     C("T-033", "shetpe", "tuzbair", fuel_fraction=0.25), C("T-050", "beket-ata", "bozzhyra-viewpoint", fuel_fraction=0.3)]
RISK = ["T-021", "T-027", "T-002", "T-037", "T-054", "T-013", "T-041", "T-052", "T-066"]


# ------------------------------------------------------------------ question texts
def build():
    Q = {"ru": [], "kk": [], "en": []}

    def add(lang, text, ctx, gold, set_lang=True):
        Q[lang].append({"lang": lang if set_lang else None, "question": text, "context": ctx, "gold": gold})

    # --- sunset (6 per language)
    txt = {
        "ru": ["Успею ли до заката?", "Успеем доехать до темноты?", "uspeem do zakata?", "Мы будем на месте до захода солнца?",
               "Приедем засветло или уже стемнеет?", "Успеем до заката, если выедем прямо сейчас?"],
        "kk": ["Күн батқанша үлгереміз бе?", "Қараңғы түскенше жетеміз бе?", "Kun batqansha jetemiz be?",
               "Күн батпай тұрып барамыз ба?", "Жарықта жетіп үлгереміз бе?", "Қазір шықсақ, күн батқанша жетеміз бе?"],
        "en": ["Will we make it before sunset?", "Do we arrive before dark?", "will we get there befor sunset?",
               "Is there enough daylight to reach the destination?", "Can we get there before nightfall?",
               "If we leave now, do we arrive before the sun sets?"],
    }
    for li, lang in enumerate(Q):
        for i, t in enumerate(txt[lang]):
            ctx = S[li * 6 + i]
            add(lang, t, ctx, g_sunset(lang, ctx), set_lang=not (lang == "kk" and i == 2))
    # --- nearest fuel (5 + 1 refusal per language)
    txt = {
        "ru": ["Где ближайшая заправка?", "Где тут можно заправиться?", "gde blizhaishaya zapravka?", "Ближайшая АЗС отсюда?",
               "Бензин кончается, где ближайшая заправка?"],
        "kk": ["Ең жақын жанармай құю бекеті қайда?", "Жақын жерде жанармай қайдан құямыз?", "En zhaqyn zapravka qaida?",
               "Ең жақын АЖС қайда?", "Бензин азайып қалды, жақын заправка қайда?"],
        "en": ["Where is the nearest gas station?", "Nearest place to refuel?", "where is the nearst fuel staton?",
               "Closest petrol station from here?", "We are low on fuel, where is the closest filling station?"],
    }
    for li, lang in enumerate(Q):
        for i, t in enumerate(txt[lang]):
            ctx = F[li * 5 + i]
            add(lang, t, ctx, g_fuel(lang, ctx))
        r0 = {"ru": "Где ближайшая заправка?", "kk": "Ең жақын жанармай бекеті қайда?", "en": "Where is the nearest fuel station?"}[lang]
        add(lang, r0, F0[li], g_fuel(lang, F0[li]))
    # --- fuel range (2 per language)
    txt = {"ru": ["Хватит ли бензина до места?", "Доедем на остатке топлива?"],
           "kk": ["Жанармай жетеді ме?", "Қалған жанармаймен жетеміз бе?"],
           "en": ["Do we have enough fuel to get there?", "Will our fuel last to the destination?"]}
    for li, lang in enumerate(Q):
        for i, t in enumerate(txt[lang]):
            ctx = R[li * 2 + i]
            add(lang, t, ctx, g_range(lang, ctx))
    # --- distance (3 per language)
    D = {"ru": [("Сколько километров от Актау до Шеркалы?", {}, "aktau", "sherkala"),
                ("Как далеко от Жанаозена до Бозжыры?", {}, "zhanaozen", "bozzhyra"),
                ("Сколько ехать отсюда до Тузбаира?", {"node": "shetpe"}, "shetpe", "tuzbair")],
         "kk": [("Ақтаудан Форт-Шевченкоға дейін қанша шақырым?", {}, "aktau", "fort-shevchenko"),
                ("Бейнеуден Бекет атаға дейін қанша км?", {}, "beyneu", "beket-ata"),
                ("Осы жерден Қарақияға дейін қанша шақырым?", {"node": "zhetybai"}, "zhetybai", "karagiye")],
         "en": [("How far is it from Aktau to Karagiye?", {}, "aktau", "karagiye"),
                ("How many km from Kuryk to Zhetybai?", {}, "kuryk", "zhetybai"),
                ("How far is Torysh from here?", {"node": "shetpe"}, "shetpe", "torysh")]}
    for lang in Q:
        for t, ctx, a, b in D[lang]:
            Q[lang].append({"lang": lang, "question": t, "context": ctx, "gold": ("dist", a, b)})
    # --- trip risk (3 per language)
    txt = {"ru": ["Насколько опасна наша поездка?", "Какие риски на маршруте?", "Чем опасен этот маршрут?"],
           "kk": ["Сапарымыз қаншалықты қауіпті?", "Маршрутта қандай қауіптер бар?", "Бұл сапардың қауіп деңгейі қандай?"],
           "en": ["How risky is our trip?", "What are the hazards on this route?", "Is this trip safe?"]}
    for li, lang in enumerate(Q):
        for i, t in enumerate(txt[lang]):
            ctx = {"trip_id": RISK[li * 3 + i]}
            add(lang, t, ctx, g_risk(lang, ctx))
    # --- describe (6 per language)
    DS = {"ru": [("Насколько глубока впадина Карагие?", "karagiye", "elevation_source"),
                 ("Шопан-Ата входит в список ЮНЕСКО?", "shopan-ata", "heritage"),
                 ("Расскажи про Шеркалу", "sherkala", "description"),
                 ("Что такое Торыш?", "torysh", "description"),
                 ("Кто такой Бекет-ата?", "beket-ata", "person"),
                 ("chto takoe Bozzhyra?", "bozzhyra", "description")],
         "kk": [("Торыш туралы айтып бер", "torysh", "description"),
                ("Бозжыра деген не?", "bozzhyra", "description"),
                ("Шопан ата ЮНЕСКО тізіміне енген бе?", "shopan-ata", "heritage"),
                ("Бекет ата кім болған?", "beket-ata", "person"),
                ("Қарақия ойысы қаншалықты терең?", "karagiye", "elevation_source"),
                ("Sherkala turaly aitip berinizshi", "sherkala", "description")],
         "en": [("What is Karagiye?", "karagiye", "description"),
                ("Tell me about Sherkala", "sherkala", "description"),
                ("Is Sultan-Epe a UNESCO site?", "sultan-epe", "heritage"),
                ("Who was Beket-Ata?", "beket-ata", "person"),
                ("Tell me about Tuzbair", "tuzbair", "description"),
                ("what is Fort-Shevchenko known for?", "fort-shevchenko", "description")]}
    for lang in Q:
        for t, pid, f in DS[lang]:
            add(lang, t, {}, g_field("describe", pid, f))
    # --- rules (3 + 1 refusal per language)
    RU = {"ru": [("Какие правила посещения Бекет-Ата?", {}, "beket-ata"),
                 ("Как себя вести в подземной мечети Шопан-Ата?", {}, "shopan-ata"),
                 ("Нужен ли платок, чтобы зайти в мечеть?", {"place_id": "beket-ata"}, "beket-ata"),
                 ("Какие правила посещения Шеркалы?", {}, None)],
          "kk": [("Бекет ата мешітіне келу ережелері қандай?", {}, "beket-ata"),
                 ("Shopan atada qandai erezheler bar?", {}, "shopan-ata"),
                 ("Мешітке кіргенде орамал тағу керек пе?", {"place_id": "beket-ata"}, "beket-ata"),
                 ("Шеркалаға келу ережелері қандай?", {}, None)],
          "en": [("What are the visiting rules at Beket-Ata?", {}, "beket-ata"),
                 ("How should I behave at the Shopan-Ata mosque?", {}, "shopan-ata"),
                 ("Is there a dress code inside the mosque?", {"place_id": "beket-ata"}, "beket-ata"),
                 ("What are the rules for visiting Tuzbair?", {}, None)]}
    for lang in Q:
        for t, ctx, pid in RU[lang]:
            add(lang, t, ctx, g_field("rules", pid, "rules") if pid else g_refuse("rules", "rules"))
    # --- hours (2 per language; one refusal-of-field for museums without hours)
    H = {"ru": [("До скольки работает заправка Qazaq Oil в Шетпе?", "fuel-shetpe-qazaqoil"),
                ("Часы работы музея Тараса Шевченко?", None)],
         "kk": [("Бейнеудегі Qazaq Oil бекеті қашан ашық?", "fuel-beyneu-qazaqoil"),
                ("Ақтаудағы өлкетану музейінің жұмыс уақыты қандай?", None)],
         "en": [("What are the opening hours of the Silk Way hotel in Beyneu?", "guesthouse-silk-way"),
                ("Is the Shevchenko museum open on Mondays?", None)]}
    for lang in Q:
        for t, pid in H[lang]:
            add(lang, t, {}, g_field("hours", pid, "hours") if pid else g_refuse("hours", "hours"))
    # --- contacts (2 per language; the second is a partial answer: no phone for the place)
    CT = {"ru": ["Какой номер скорой помощи?", "Дай телефон мечети Бекет-Ата"],
          "kk": ["Жедел жәрдемді қай нөмірмен шақырамыз?", "Шопан ата мешітінің телефон нөмірі қандай?"],
          "en": ["What number do I call in an emergency?", "What is the phone number of the Sherkala site?"]}
    for lang in Q:
        add(lang, CT[lang][0], {}, g_field("contacts", "emergency-kz", "contacts"))
        add(lang, CT[lang][1], {}, g_field("contacts", "emergency-kz", "contacts", missing="contacts"))
    # --- lodging (1 per language)
    LD = {"ru": ("Где можно переночевать у Бекет-Ата?", "beket-ata", "lodging"),
          "kk": ("Бекет атада түнеуге бола ма?", "beket-ata", "lodging"),
          "en": ("Where can we stay overnight in Beyneu?", "guesthouse-silk-way", "description")}
    for lang in Q:
        t, pid, f = LD[lang]
        add(lang, t, {}, g_field("lodging", pid, f))
    # --- out of scope and unknown facts (4 refusals per language)
    OOS = {"ru": [("Какая завтра погода в Бозжыре?", "weather"), ("Сколько стоит вход в Бекет-Ата?", "price"),
                  ("Есть ли Wi-Fi на Шеркале?", "internet"), ("Как доехать до Чарынского каньона?", "place")],
           "kk": [("Ертең Бозжырада ауа райы қандай болады?", "weather"), ("Бекет атаға кіру бағасы қанша?", "price"),
                  ("Тұзбайырда интернет бар ма?", "internet"), ("Қызылқала қамалы туралы айтып бер", "place")],
           "en": [("What's the weather forecast for Bozzhyra tomorrow?", "weather"), ("How much is a taxi from Aktau to Sherkala?", "taxi"),
                  ("Can I book a tour to Tuzbair?", "booking"), ("Tell me about Kyzylkala fortress", "place")]}
    for lang in Q:
        for t, m in OOS[lang]:
            add(lang, t, {}, g_refuse("out_of_scope" if m != "place" else "describe", m))
    # --- partial answer (1 per language): rules found, side topic missing
    PT = {"ru": "Какие правила в Бекет-Ата и есть ли там вай-фай?", "kk": "Бекет атаның ережелері қандай және ол жерде Wi-Fi бар ма?",
          "en": "What are the rules at Beket-Ata, and how much does entry cost?"}
    for lang in Q:
        add(lang, PT[lang], {}, g_field("rules", "beket-ata", "rules", missing="price" if lang == "en" else "internet"))

    rows = []
    for lang in ("ru", "kk", "en"):
        for i, q in enumerate(Q[lang], 1):
            qid = f"Q-{lang.upper()}-{i:03d}"
            g = q["gold"]
            if isinstance(g, tuple):
                g = g_dist(lang, q["context"], qid, g[1], g[2])
            row = {"qid": qid}
            if q["lang"]:
                row["lang"] = q["lang"]
            row["question"] = q["question"]
            if q["context"]:
                row["context"] = q["context"]
            row["gold"] = g
            rows.append(row)
    return rows


def main():
    rows = build()
    out = ROOT / "data/questions"
    out.mkdir(parents=True, exist_ok=True)
    split = {"train": [], "val": []}
    for lang in ("ru", "kk", "en"):
        part = [r for r in rows if r["qid"].startswith(f"Q-{lang.upper()}")]
        random.Random(5).shuffle(part)
        n = math.ceil(len(part) / 3)
        split["val"] += sorted(part[:n], key=lambda r: r["qid"])
        split["train"] += sorted(part[n:], key=lambda r: r["qid"])
    for name, part in split.items():
        with open(out / f"qa_{name}.jsonl", "w", encoding="utf-8") as fh:
            for r in part:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        # the same questions without gold, as the jury would submit them
        with open(out / f"qa_{name}_nogold.jsonl", "w", encoding="utf-8") as fh:
            for r in part:
                fh.write(json.dumps({k: v for k, v in r.items() if k != "gold"}, ensure_ascii=False) + "\n")
    stats = {}
    for name, part in split.items():
        for lang in ("ru", "kk", "en"):
            p = [r for r in part if r["qid"].startswith(f"Q-{lang.upper()}")]
            stats[f"{name}_{lang}"] = (len(p), sum(r["gold"]["abstain"] for r in p))
    print(len(rows), stats)


if __name__ == "__main__":
    main()
