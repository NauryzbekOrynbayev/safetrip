"""Short human summaries of an assessment in ru / kk / en. All numbers come from the factor evidence.

Factors of one kind are told once (an off-road rule can fire on 25 edges, the traveller needs one sentence), and every
place is named by its knowledge-base name; internal ids (edges, junctions) never reach the text. The machine-readable
ids stay in "factors"."""
from __future__ import annotations

LEVEL = {
    "red": {"ru": "Высокий риск (красный).", "kk": "Қауіп жоғары (қызыл).", "en": "High risk (red)."},
    "yellow": {"ru": "Средний риск (жёлтый).", "kk": "Орташа қауіп (сары).", "en": "Moderate risk (yellow)."},
    "green": {"ru": "Низкий риск (зелёный).", "kk": "Қауіп төмен (жасыл).", "en": "Low risk (green)."},
    "insufficient_data": {"ru": "Недостаточно данных для оценки.", "kk": "Бағалау үшін деректер жеткіліксіз.",
                          "en": "Not enough data for an assessment."},
}
ORDER = ["fuel_gap", "vehicle_mismatch", "sor_wet", "no_coverage_long", "single_vehicle_offroad", "heat_water",
         "after_sunset", "long_drive", "wind_dust", "cliff_camp", "permit_required", "sacred_site_rules"]


def _num(x, lang, d=1):
    x = round(float(x), d)
    s = str(int(x)) if x == int(x) else f"{x:.{d}f}"
    return s if lang == "en" else s.replace(".", ",")


def _dur(m, lang):
    m = int(round(float(m)))
    h, mm = divmod(m, 60)
    u = {"ru": ("ч", "мин"), "kk": ("сағ", "мин"), "en": ("h", "min")}[lang]
    return f"{h} {u[0]} {mm} {u[1]}" if h and mm else (f"{h} {u[0]}" if h else f"{mm} {u[1]}")


def _hm(iso):
    return iso[11:16] if iso else "?"


_KB = None


def _kb():
    global _KB
    if _KB is None:
        try:
            from .assess import load_kb
            _KB = load_kb(None)
        except Exception:  # pragma: no cover
            _KB = {}
    return _KB


_ZONES = None


def _zone_names():
    global _ZONES
    if _ZONES is None:
        import json
        from pathlib import Path
        p = Path(__file__).resolve().parent.parent / "data" / "geo" / "restricted.geojson"
        try:
            _ZONES = {f["properties"]["id"]: f["properties"].get("name") for f in json.loads(p.read_text(encoding="utf-8"))["features"]}
        except (OSError, ValueError, KeyError):  # pragma: no cover
            _ZONES = {}
    return _ZONES


def place_name(node, lang):
    """Human name of a route point from the knowledge base (the id itself only when the base has no record)."""
    if _zone_names().get(node):
        return _zone_names()[node]
    kb = _kb()
    rec = kb.get(node) or next((r for r in kb.values() if r.get("node") == node), None)
    names = (rec or {}).get("names") or {}
    for l in (lang, "ru", "en"):
        if names.get(l):
            return names[l][0]
    return str(node)


class _Ctx:
    def __init__(self, res, graph):
        self.segments = list(getattr(res, "segments", None) or [])
        self.graph = graph

    def km(self, edges):
        if self.graph is None:
            return None
        return sum(self.graph.edges[e].length_km for e in edges if e in self.graph.edges)

    def legs(self, edges, lang):
        """'Жанаозен → Шопан-Ата → Бекет-Ата' for the route legs the edges run through."""
        if not edges:
            return ""
        ia = next((i for i, s in enumerate(self.segments) if edges[0] in (s.get("edges") or [])), None)
        ib = next((i for i in range(len(self.segments) - 1, -1, -1) if edges[-1] in (self.segments[i].get("edges") or [])), None)
        if ia is None:
            return ""
        ib = ia if ib is None or ib < ia else ib
        names = [place_name(self.segments[ia]["from"], lang)] + [place_name(s["to"], lang) for s in self.segments[ia:ib + 1]]
        if len(names) > 3:
            names = [names[0], names[len(names) // 2], names[-1]]
        return " → ".join(names)


def _edges(f, ctx):
    ev = f.get("evidence") or {}
    if ev.get("edges"):
        return list(ev["edges"])
    seg = str(f.get("segment"))
    if ctx.graph is not None and seg in ctx.graph.edges:
        return [seg]
    for s in ctx.segments:
        if s.get("id") == seg:
            return list(s.get("edges") or [])
    return []


def _group_sentence(code, items, ctx, lang):
    f = items[0]
    ev = f.get("evidence") or {}
    days = sorted({x["day"] for x in items})
    dtxt = {"ru": ("день " if len(days) == 1 else "дни ") + ", ".join(map(str, days)),
            "kk": ", ".join(map(str, days)) + "-күн", "en": ("day " if len(days) == 1 else "days ") + ", ".join(map(str, days))}[lang]
    all_edges = []
    for x in items:
        for e in _edges(x, ctx):
            if e not in all_edges:
                all_edges.append(e)
    km = ctx.km(all_edges)
    kmt = f"{_num(km, lang)} {'km' if lang == 'en' else 'км'}" if km is not None else ""
    where = ctx.legs(all_edges, lang)

    def biggest(key):
        return max(items, key=lambda x: float((x.get("evidence") or {}).get(key) or 0))

    if code == "fuel_gap":
        b = biggest("distance_km")
        e, w = b["evidence"], ctx.legs(_edges(b, ctx), lang)
        d, a, t = _num(e["distance_km"], lang), _num(e["available_range_km"], lang), _num(e.get("threshold_km", 0.8 * e["available_range_km"]), lang)
        return {"ru": f"Долго без заправки: {d} км, а допустимо {t} км (80 % запаса хода {a} км){', ' + w if w else ''}, день {b['day']}.",
                "kk": f"Жанармайсыз ұзақ жол: {d} км, ал рұқсат {t} км ({a} км қордың 80 %-ы){', ' + w if w else ''}, {b['day']}-күн.",
                "en": f"Long stretch without fuel: {d} km where {t} km is allowed (80% of the {a} km range){', ' + w if w else ''}, day {b['day']}."}[lang]
    if code == "no_coverage_long":
        b = biggest("distance_km")
        e, w = b["evidence"], ctx.legs(_edges(b, ctx), lang)
        more = len(items) - 1
        tail = {"ru": f" Ещё участков без связи: {more}.", "kk": f" Байланыссыз тағы {more} бөлік бар.", "en": f" {more} more such stretch{'es' if more > 1 else ''}."}[lang] if more else ""
        return {"ru": f"Долго без связи: {_num(e['distance_km'], lang)} км подряд, {_dur(e['drive_min'], lang)} за рулём{' (' + w + ')' if w else ''}, день {b['day']}.{tail}",
                "kk": f"Байланыссыз ұзақ жол: қатарынан {_num(e['distance_km'], lang)} км, рульде {_dur(e['drive_min'], lang)}{' (' + w + ')' if w else ''}, {b['day']}-күн.{tail}",
                "en": f"Long stretch without signal: {_num(e['distance_km'], lang)} km in a row, {_dur(e['drive_min'], lang)} of driving{' (' + w + ')' if w else ''}, day {b['day']}.{tail}"}[lang]
    if code == "sor_wet":
        mm = _num(biggest("rain_72h_mm")["evidence"]["rain_72h_mm"], lang)
        return {"ru": f"Мокрый сор: {mm} мм осадков за 3 дня (порог 5 мм), по сору {kmt}{' (' + where + ')' if where else ''}, {dtxt}.",
                "kk": f"Дымқыл сор: 3 күнде {mm} мм жауын (шегі 5 мм), сор арқылы {kmt}{' (' + where + ')' if where else ''}, {dtxt}.",
                "en": f"Wet salt flat: {mm} mm of rain in 3 days (limit 5 mm), {kmt} across the sor{' (' + where + ')' if where else ''}, {dtxt}."}[lang]
    if code == "vehicle_mismatch":
        dr = ev.get("vehicle_drive")
        return {"ru": f"Нужна машина 4×4: {kmt} дороги требуют полного привода{' (' + where + ')' if where else ''}, а у машины привод {dr}.",
                "kk": f"4×4 көлік керек: {kmt} жол толық жетекті талап етеді{' (' + where + ')' if where else ''}, ал көліктің жетегі {dr}.",
                "en": f"A 4×4 is needed: {kmt} of road require four-wheel drive{' (' + where + ')' if where else ''}, but the vehicle is {dr}."}[lang]
    if code == "single_vehicle_offroad":
        return {"ru": f"Одна машина на бездорожье без связи: {kmt}{' (' + where + ')' if where else ''}, {dtxt}.",
                "kk": f"Байланыссыз жолсыз жерде бір ғана көлік: {kmt}{' (' + where + ')' if where else ''}, {dtxt}.",
                "en": f"A single vehicle off-road without signal: {kmt}{' (' + where + ')' if where else ''}, {dtxt}."}[lang]
    if code == "heat_water":
        return {"ru": f"Жара {_num(ev['temp_c'], lang)} °C, а воды {_num(ev['water_l_per_person_day'], lang)} л на человека в день (нужно не меньше 5 л).",
                "kk": f"Ыстық {_num(ev['temp_c'], lang)} °C, ал су адамға күніне {_num(ev['water_l_per_person_day'], lang)} л (кемінде 5 л керек).",
                "en": f"Heat of {_num(ev['temp_c'], lang)} °C with {_num(ev['water_l_per_person_day'], lang)} L of water per person per day (at least 5 L needed)."}[lang]
    if code == "after_sunset":
        out = []
        for x in items:
            e, p = x["evidence"], place_name(x["segment"], lang)
            out.append({"ru": f"Прибытие в {p} в {_hm(e['arrive_at'])}, после заката ({_hm(e['sunset_at'])}), день {x['day']}.",
                        "kk": f"{p} нүктесіне {_hm(e['arrive_at'])}-де жетесіз, күн батқаннан кейін ({_hm(e['sunset_at'])}), {x['day']}-күн.",
                        "en": f"Arrival at {p} at {_hm(e['arrive_at'])}, after sunset ({_hm(e['sunset_at'])}), day {x['day']}."}[lang])
        return " ".join(out)
    if code == "long_drive":
        out = []
        for x in items:
            m = x["evidence"]["drive_min"]
            out.append({"ru": f"День {x['day']}: {_dur(m, lang)} за рулём, больше 8 часов.",
                        "kk": f"{x['day']}-күн: рульде {_dur(m, lang)}, 8 сағаттан көп.",
                        "en": f"Day {x['day']}: {_dur(m, lang)} of driving, over 8 hours."}[lang])
        return " ".join(out)
    if code == "wind_dust":
        g = _num(biggest("gust_m_s")["evidence"]["gust_m_s"], lang)
        return {"ru": f"Порывы ветра до {g} м/с на открытой местности (порог 15 м/с){', ' + where if where else ''}, {dtxt}.",
                "kk": f"Ашық жерде жел екпіні {g} м/с дейін (шегі 15 м/с){', ' + where if where else ''}, {dtxt}.",
                "en": f"Wind gusts up to {g} m/s on open ground (limit 15 m/s){', ' + where if where else ''}, {dtxt}."}[lang]
    if code == "cliff_camp":
        out = []
        for x in items:
            e = x["evidence"]
            dist = e.get("cliff_distance_m", e.get("distance_m"))
            p = place_name((e.get("node") or x["segment"]), lang)
            out.append({"ru": f"Стоянка у {p} в {_num(dist, lang, 0)} м от края обрыва (нужно не ближе 30 м).",
                        "kk": f"{p} маңындағы тұрақ жар жиегінен {_num(dist, lang, 0)} м жерде (кемінде 30 м керек).",
                        "en": f"The camp near {p} is {_num(dist, lang, 0)} m from a cliff edge (at least 30 m needed)."}[lang])
        return " ".join(out)
    if code == "permit_required":
        zones = []
        for x in items:
            z = (x.get("evidence") or {}).get("zone_name") or place_name((x.get("evidence") or {}).get("zone") or x["segment"], lang)
            if z not in zones:
                zones.append(z)
        zt = ", ".join(f"«{z}»" if lang != "en" else f"“{z}”" for z in zones)
        return {"ru": f"Маршрут заходит в зону {zt}, нужен пропуск.", "kk": f"Маршрут {zt} аймағына кіреді, рұқсат қағаз керек.",
                "en": f"The route enters {zt}, a permit is needed."}[lang]
    if code == "sacred_site_rules":
        p = place_name(f["segment"], lang)
        return {"ru": f"На маршруте святыня {p}: соблюдайте правила посещения.",
                "kk": f"Маршрутта киелі орын бар — {p}: келу ережелерін сақтаңыз.",
                "en": f"The route visits the sacred site {p}: follow the visiting rules."}[lang]
    return code


def factor_sentences(res, lang, graph=None):
    ctx = _Ctx(res, graph)
    groups = {}
    for f in getattr(res, "factors", None) or []:
        key = (f["code"], f["segment"] if f["code"] == "sacred_site_rules" else "")
        groups.setdefault(key, []).append(f)
    keys = sorted(groups, key=lambda k: (ORDER.index(k[0]) if k[0] in ORDER else 99))
    return [_group_sentence(k[0], groups[k], ctx, lang) for k in keys]


def summaries(res, level: str, mitig: list, graph=None) -> dict:
    out = {}
    for lang in ("ru", "kk", "en"):
        parts = [LEVEL[level][lang]]
        if res.missing:
            miss = ", ".join(res.missing)
            parts.append({"ru": f"Не хватает данных: {miss}.", "kk": f"Деректер жетіспейді: {miss}.",
                          "en": f"Missing data: {miss}."}[lang])
        parts += factor_sentences(res, lang, graph)
        seen = set()
        for m in mitig:
            t = m.get(f"text_{lang}")
            if t and t not in seen and m.get("code") != "follow_site_rules":
                seen.add(t)
                parts.append(t)
        if not res.factors and not res.missing:
            parts.append({"ru": "Факторов риска по правилам не выявлено.", "kk": "Ережелер бойынша қауіп факторлары анықталған жоқ.",
                          "en": "No risk factors found by the rules."}[lang])
        out[f"summary_{lang}"] = " ".join(parts)
    return out
