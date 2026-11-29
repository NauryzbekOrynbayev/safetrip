"""Generate synthetic but realistic trip scenarios over the real Mangystau road graph.

Scenarios follow the typical incident causes of brief section 2 (fuel, no coverage, wet sor, darkness, heat,
single vehicle off-road, unsuitable car, fatigue, wind/dust, cliffs, permits, sacred sites). Routes, nodes and
fuel stations are real (OpenStreetMap); weather, groups and timings are scenario inputs.

Output: data/trips/trips_train.jsonl and data/trips/trips_val.jsonl. The split is deterministic (seeded) and was
frozen before any metric was computed (see data/trips/SPLIT.md). Gold labels come from tools/reference_labels.py."""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "trips"

ALL_FUEL = ['fuel-akshukur', 'fuel-aktau-helios', 'fuel-aktau-kmg-east', 'fuel-aktau-qazaqoil-1', 'fuel-aktau-qazaqoil-2',
            'fuel-aktau-sinooil', 'fuel-akzhigit-bekoil', 'fuel-beyneu-helios', 'fuel-beyneu-promgaz', 'fuel-beyneu-qazaqoil',
            'fuel-beyneu-sinooil', 'fuel-borankul', 'fuel-eset', 'fuel-fort-2', 'fuel-fort-qazaqoil', 'fuel-kuryk',
            'fuel-kuryk-2', 'fuel-kyzylsai', 'fuel-mangystau-atbulak', 'fuel-saiotes', 'fuel-sarga', 'fuel-senek',
            'fuel-senek-2', 'fuel-shetpe-gas', 'fuel-shetpe-qazaqoil', 'fuel-taushyk-kmg', 'fuel-taushyk-kmg2',
            'fuel-zhanaozen-kmg', 'fuel-zhanaozen-qazaqoil', 'fuel-zhanaozen-sinooil', 'fuel-zhetybai-helios', 'fuel-zhetybai-kmg']

# route templates: list of days, each a list of mandatory nodes; title; point types; sacred; camps
ROUTES = {
    "karagiye": {"title": "Впадина Карагие, полдня", "days": [["aktau", "karagiye", "aktau"]]},
    "fort": {"title": "Форт-Шевченко и музей Шевченко", "days": [["aktau", "fort-shevchenko", "museum-shevchenko", "aktau"]]},
    "kuryk": {"title": "Актау — Курык", "days": [["aktau", "kuryk"]]},
    "sherkala": {"title": "Шеркала через Шетпе", "days": [["aktau", "shetpe", "sherkala", "shetpe"]]},
    "torysh": {"title": "Торыш и Шакпак-Ата", "days": [["aktau", "torysh", "shakpak-ata", "taushyk"]],
               "sacred": ["shakpak-ata"]},
    "sultan": {"title": "Султан-Эпе и Кенты-Баба", "days": [["aktau", "sultan-epe", "kenty-baba", "fort-shevchenko"]],
               "sacred": ["sultan-epe", "kenty-baba"]},
    "pilgrim": {"title": "Паломнический маршрут Шопан-Ата — Бекет-Ата", "days": [["aktau", "zhanaozen", "shopan-ata", "beket-ata"],
                                                                              ["beket-ata", "senek", "zhanaozen"]],
                "sacred": ["shopan-ata", "beket-ata"], "overnight": ["beket-ata"]},
    "bozzhyra": {"title": "Бозжыра с ночёвкой в палатке", "days": [["aktau", "zhanaozen", "bozzhyra-viewpoint"],
                                                                   ["bozzhyra-viewpoint", "bozzhyra", "zhanaozen"]],
                 "camp": {"node": "bozzhyra-viewpoint", "coords": [54.0905, 43.4515]}},
    "tuzbair": {"title": "Сор Тузбаир и гора-сфинкс", "days": [["shetpe", "tuzbair", "sphinx-mountain", "shetpe"]]},
    "beyneu": {"title": "Перегон Актау — Бейнеу", "days": [["aktau", "beyneu"]]},
    "ustyurt": {"title": "Устюрт: родник Онере и Карынжарык", "days": [["zhanaozen", "onere-spring", "karynzharyk"],
                                                                      ["karynzharyk", "zhanaozen"]],
                "camp": {"node": "karynzharyk", "coords": [54.307, 42.583]}},
    "kyzylkup": {"title": "Кызылкуп из Жанаозена", "days": [["zhanaozen", "kyzylkup", "zhanaozen"]]},
    "saura": {"title": "Каньон Саура и Тамшалы", "days": [["fort-shevchenko", "saura-canyon", "tamshaly", "fort-shevchenko"]]},
    "grand": {"title": "Большое кольцо: Бекет-Ата, Бозжыра, Тузбаир", "days": [
        ["aktau", "shopan-ata", "beket-ata"], ["beket-ata", "bozzhyra-viewpoint"], ["bozzhyra-viewpoint", "zhanaozen", "shetpe", "tuzbair"]],
        "sacred": ["shopan-ata", "beket-ata"], "camp": {"node": "bozzhyra-viewpoint", "coords": [54.0905, 43.4515], "day": 2}},
    "manata": {"title": "Каньон Манат из Шетпе", "days": [["shetpe", "manata-canyon", "shetpe"]]},
    "ybykty": {"title": "Каньон Ыбыкты-Сай и Караман-Ата", "days": [["aktau", "ybykty-say", "karaman-ata", "aktau"]],
               "sacred": ["karaman-ata"]},
}

SEASONS = {"nov": ("2026-11-{d:02d}", (10, 22), (-2, 14)), "apr": ("2027-04-{d:02d}", (5, 25), (12, 26)),
           "jul": ("2027-07-{d:02d}", (5, 25), (32, 44)), "sep": ("2026-09-{d:02d}", (5, 25), (22, 34))}


def mk(rng, rid, route, season, i, **ov):
    datefmt, drange, trange = SEASONS[season]
    day0 = rng.randint(*drange)
    nd = len(route["days"])
    people = ov.get("people", rng.choice([1, 2, 2, 3, 4, 5]))
    temp = ov.get("temp", rng.randint(*trange))
    water_pp = ov.get("water_pp", rng.choice([3, 4, 5, 6, 8]))
    trip = {
        "trip_id": f"T-{i:03d}", "title": route["title"],
        "days": [],
        "vehicle": {"drive": ov.get("drive", rng.choice(["4WD", "4WD", "AWD", "2WD"])),
                    "full_range_km": ov.get("range", rng.choice([450, 500, 550, 600, 650])),
                    "fuel_fraction": ov.get("frac", rng.choice([0.25, 0.4, 0.5, 0.75, 1.0])),
                    "model": ov.get("model", "")},
        "vehicles": ov.get("vehicles", rng.choice([1, 1, 2])),
        "people": people,
        "water_l": ov.get("water", float(water_pp * people * nd)),
        "weather": {"temp_c": temp, "gust_m_s": ov.get("gust", rng.choice([4, 6, 8, 10, 12])),
                    "rain_72h_mm": ov.get("rain", rng.choice([0, 0, 0, 1, 3])), "days": []},
        "fuel_stations": ov.get("fuel", ALL_FUEL),
    }
    if not trip["vehicle"]["model"]:
        del trip["vehicle"]["model"]
    start_hours = ov.get("start", None)
    for k, nodes in enumerate(route["days"], 1):
        date = datefmt.format(d=min(day0 + k - 1, 28))
        h = start_hours[k - 1] if isinstance(start_hours, list) else (start_hours if start_hours is not None else rng.choice([7, 8, 8, 9, 10]))
        hh, mm = int(h), int(round((h - int(h)) * 60))
        d = {"day": k, "nodes": nodes, "start_at": f"{date}T{hh:02d}:{mm:02d}:00+05:00",
             "stops": [{"node": n, "minutes": ov.get("stop_min", rng.choice([20, 30, 45, 60]))} for n in nodes[1:-1]]}
        pt = {}
        for n in route.get("overnight", []):
            if n in nodes:
                pt[n] = "overnight"
        cp = route.get("camp")
        if cp and nodes[-1] == cp["node"] and k == cp.get("day", 1):
            pt[cp["node"]] = "camp"
        if pt:
            d["point_types"] = pt
        trip["days"].append(d)
        dw = {"day": k}
        if "day_weather" in ov and k in ov["day_weather"]:
            dw.update(ov["day_weather"][k])
        if len(dw) > 1:
            trip["weather"]["days"].append(dw)
    if not trip["weather"]["days"]:
        del trip["weather"]["days"]
    if route.get("camp"):
        cp = route["camp"]
        camp = {"id": f"camp-{cp['node']}", "day": cp.get("day", 1), "node": cp["node"]}
        if "cliff_m" in ov:
            camp["cliff_distance_m"] = ov["cliff_m"]
        elif "camp_coords" in ov:
            camp["coordinates"] = ov["camp_coords"]
        else:
            camp["coordinates"] = cp["coords"]
        trip["camps"] = [camp]
    if route.get("sacred"):
        trip["sacred_sites"] = [{"node": n, "place_id": n} for n in route["sacred"]]
    if "night_windows" in ov:  # given as (node, sunset HH:MM, next sunrise HH:MM) on the trip's own dates
        node, ss, sr = ov["night_windows"]
        d0 = trip["days"][0]["start_at"][:10]
        nxt = datefmt.format(d=min(day0 + 1, 28))
        trip["days"][0]["night_windows"] = [{"node": node, "sunset_at": f"{d0}T{ss}:00+05:00",
                                             "next_sunrise_at": f"{nxt}T{sr}:00+05:00"}]
    if ov.get("permit"):
        trip["permit_zones"] = ov["permit"]
    return trip


def main():
    rng = random.Random(20261128)
    no_fuel_east = [f for f in ALL_FUEL if not f.startswith(("fuel-zhanaozen", "fuel-kyzylsai", "fuel-senek", "fuel-zhetybai"))]
    plan = [
        # (route, season, overrides) — designed to cover every factor and level, then randomised details
        ("karagiye", "nov", {"drive": "4WD", "vehicles": 2, "gust": 6, "start": 10}),
        ("karagiye", "apr", {"drive": "2WD", "vehicles": 1, "gust": 8, "start": 9}),
        ("karagiye", "jul", {"temp": 41, "water_pp": 3, "start": 8}),
        ("karagiye", "jul", {"temp": 41, "water_pp": 5, "start": 8}),
        ("karagiye", "nov", {"start": 15.5, "gust": 5}),
        ("fort", "nov", {"drive": "2WD", "vehicles": 1, "gust": 6, "start": 9}),
        ("fort", "sep", {"gust": 17, "start": 9}),
        ("fort", "apr", {"frac": 0.25, "range": 450, "fuel": [], "start": 9}),
        ("kuryk", "nov", {"start": 16.8, "gust": 5}),
        ("kuryk", "apr", {"gust": 9, "start": 10}),
        ("sherkala", "apr", {"drive": "2WD", "start": 8}),
        ("sherkala", "apr", {"drive": "4WD", "vehicles": 2, "gust": 7, "start": 8}),
        ("sherkala", "sep", {"drive": "4WD", "gust": 18, "start": 8}),
        ("sherkala", "nov", {"drive": "4WD", "start": 13.5}),
        ("torysh", "apr", {"drive": "4WD", "vehicles": 2, "gust": 8, "start": 8}),
        ("torysh", "jul", {"drive": "4WD", "temp": 40, "water_pp": 4, "start": 7}),
        ("torysh", "sep", {"drive": "2WD", "start": 9}),
        ("sultan", "apr", {"drive": "4WD", "vehicles": 1, "start": 8}),
        ("sultan", "apr", {"drive": "4WD", "vehicles": 2, "start": 8}),
        ("sultan", "nov", {"drive": "AWD", "vehicles": 2, "start": 12}),
        ("pilgrim", "apr", {"drive": "4WD", "vehicles": 2, "frac": 1.0, "start": [7, 8]}),
        ("pilgrim", "sep", {"drive": "2WD", "start": [7, 8]}),
        ("pilgrim", "nov", {"drive": "4WD", "start": [11, 9]}),
        ("pilgrim", "jul", {"drive": "4WD", "temp": 42, "water_pp": 4, "start": [6, 7]}),
        ("pilgrim", "apr", {"drive": "4WD", "frac": 0.5, "range": 450, "fuel": no_fuel_east, "start": [7, 8]}),
        ("bozzhyra", "apr", {"drive": "4WD", "vehicles": 1, "start": [8, 8]}),
        ("bozzhyra", "apr", {"drive": "4WD", "vehicles": 2, "start": [8, 8], "camp_coords": [54.0905, 43.4515]}),
        ("bozzhyra", "sep", {"drive": "4WD", "vehicles": 2, "cliff_m": 12, "start": [8, 8]}),
        ("bozzhyra", "sep", {"drive": "4WD", "vehicles": 2, "cliff_m": 30, "start": [8, 8]}),
        ("bozzhyra", "nov", {"drive": "4WD", "vehicles": 2, "start": [12, 8]}),
        ("bozzhyra", "apr", {"drive": "4WD", "vehicles": 2, "gust": 19, "start": [8, 8]}),
        ("bozzhyra", "jul", {"drive": "4WD", "vehicles": 2, "temp": 43, "water_pp": 6, "start": [6, 6]}),
        ("tuzbair", "apr", {"drive": "4WD", "rain": 12, "start": 9}),
        ("tuzbair", "apr", {"drive": "4WD", "rain": 5, "start": 9}),
        ("tuzbair", "apr", {"drive": "4WD", "rain": 0, "day_weather": {1: {"rain_72h_mm": 7}}, "start": 9}),
        ("tuzbair", "sep", {"drive": "4WD", "rain": 0, "vehicles": 2, "start": 9}),
        ("tuzbair", "nov", {"drive": "2WD", "rain": 6, "start": 9}),
        ("beyneu", "apr", {"drive": "2WD", "frac": 1.0, "start": 8}),
        ("beyneu", "nov", {"drive": "2WD", "frac": 1.0, "start": 11, "stop_min": 0}),
        ("beyneu", "apr", {"drive": "4WD", "frac": 0.5, "range": 500, "fuel": [], "start": 7}),
        ("ustyurt", "apr", {"drive": "4WD", "vehicles": 2, "start": [7, 8]}),
        ("ustyurt", "sep", {"drive": "4WD", "vehicles": 1, "start": [7, 8]}),
        ("ustyurt", "apr", {"drive": "4WD", "vehicles": 2, "permit": [{"id": "ustyurt-reserve", "nodes": ["onere-spring"]}], "start": [7, 8]}),
        ("kyzylkup", "apr", {"drive": "4WD", "vehicles": 2, "start": 9}),
        ("kyzylkup", "nov", {"drive": "2WD", "start": 9}),
        ("kyzylkup", "sep", {"drive": "4WD", "gust": 21, "start": 9}),
        ("saura", "apr", {"drive": "4WD", "vehicles": 2, "start": 9}),
        ("saura", "apr", {"drive": "4WD", "vehicles": 1, "start": 9}),
        ("saura", "nov", {"drive": "4WD", "vehicles": 2, "start": 13}),
        ("grand", "apr", {"drive": "4WD", "vehicles": 2, "start": [7, 8, 7]}),
        ("grand", "sep", {"drive": "4WD", "vehicles": 1, "rain": 9, "start": [7, 8, 7]}),
        ("grand", "jul", {"drive": "4WD", "vehicles": 2, "temp": 44, "water_pp": 4, "start": [6, 7, 6]}),
        ("manata", "apr", {"drive": "4WD", "vehicles": 2, "start": 9}),
        ("manata", "nov", {"drive": "4WD", "frac": 0.25, "range": 450, "fuel": [], "start": 9}),
        ("ybykty", "apr", {"drive": "4WD", "vehicles": 2, "start": 9}),
        ("ybykty", "apr", {"drive": "2WD", "start": 9}),
        ("karagiye", "nov", {"night_windows": ("aktau", "17:00", "08:00"), "start": 15.0, "stop_min": 30}),
        ("karagiye", "nov", {"night_windows": ("aktau", "17:00", "08:00"), "start": 14.0, "stop_min": 30, "frac": 1.0}),
        ("bozzhyra", "apr", {"drive": "4WD", "vehicles": 2, "start": [8, 8], "camp_coords": [54.090698, 43.451302]}),
        ("kuryk", "nov", {"start": 7.0, "gust": 10}),
        ("fort", "jul", {"temp": 39, "water_pp": 5, "start": 8}),
        ("sherkala", "jul", {"drive": "4WD", "temp": 39, "water_pp": 4.9, "start": 7}),
        ("torysh", "nov", {"drive": "4WD", "gust": 15, "start": 9}),
        ("saura", "sep", {"drive": "4WD", "vehicles": 2, "gust": 15.5, "start": 9}),
        ("kyzylkup", "apr", {"drive": "4WD", "vehicles": 2, "frac": 0.2, "range": 400, "fuel": [], "start": 9}),
        ("ybykty", "nov", {"drive": "4WD", "vehicles": 2, "start": 14.5}),
    ]
    trips = [mk(rng, r, ROUTES[r], s, i + 1, **ov) for i, (r, s, ov) in enumerate(plan)]
    # frozen split: every 3rd trip (after a seeded shuffle) goes to validation
    ids = [t["trip_id"] for t in trips]
    rs = random.Random(9)  # first seed whose split covers all 12 factors and 3 levels in both parts
    order = ids[:]
    rs.shuffle(order)
    val = set(order[: len(order) // 3])
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "trips_train.jsonl", "w", encoding="utf-8") as ft, open(OUT / "trips_val.jsonl", "w", encoding="utf-8") as fv:
        for t in trips:
            (fv if t["trip_id"] in val else ft).write(json.dumps(t, ensure_ascii=False) + "\n")
    (OUT / "trips_all.jsonl").write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in trips), encoding="utf-8")
    print(len(trips), "trips;", len(val), "val")


if __name__ == "__main__":
    main()
