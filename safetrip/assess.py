"""Trip risk assessment by the competition rules (brief, section 4).

Everything numeric here is deterministic code; no model is involved.
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from .graph import Edge, Graph, GraphError, haversine_km
from .sun import TZ, night_window_containing

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# ---------------------------------------------------------------- thresholds (brief 4.5)
FUEL_GAP_SHARE = 0.80
NO_COVERAGE_KM = 100.0
NO_COVERAGE_MIN = 120.0
SOR_RAIN_MM = 5.0
HEAT_TEMP_C = 38.0
WATER_L_PER_PERSON_DAY = 5.0
LONG_DRIVE_MIN = 480.0
WIND_GUST_MS = 15.0
CLIFF_M = 30.0

RED_CODES = {"fuel_gap", "sor_wet", "vehicle_mismatch"}
ALL_CODES = ["fuel_gap", "no_coverage_long", "sor_wet", "after_sunset", "heat_water", "single_vehicle_offroad",
             "vehicle_mismatch", "long_drive", "wind_dust", "cliff_camp", "permit_required", "sacred_site_rules"]
FOUR_WD = {"4wd", "awd", "4x4", "4×4", "full", "полный", "полный привод"}
CHECK_POINT_TYPES = {"overnight", "night", "camp", "village", "settlement", "town", "city", "посёлок", "поселок",
                     "ночёвка", "ночевка", "ауыл", "stay", "lodging", "guesthouse", "hotel"}


def parse_dt(s) -> datetime:
    if isinstance(s, datetime):
        dt = s
    else:
        s = str(s).strip().replace(" ", "T")
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ)
    return dt


def fmt_dt(dt: datetime) -> str:
    return dt.astimezone(TZ).isoformat(timespec="seconds")


def r1(x: float) -> float:
    """Display rounding of distances: 0.1 km (brief 4.4). Comparisons use raw values."""
    return float(f"{x + 1e-12:.1f}")


def rmin(x: float) -> int:
    """Display rounding of times: whole minutes, half up."""
    return int(math.floor(x + 0.5 + 1e-9))


def num(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- mitigations
_MITIGATIONS = None


def load_mitigations(path: Path | None = None) -> dict:
    global _MITIGATIONS
    if _MITIGATIONS is None or path is not None:
        rows = {}
        with open(path or DATA_DIR / "mitigations.csv", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                rows[row["code"]] = row
        _MITIGATIONS = rows
    return _MITIGATIONS


# ---------------------------------------------------------------- KB lookup for sacred site rules
_KB = None


def load_kb(path: Path | None = None) -> dict:
    global _KB
    if _KB is None or path is not None:
        import json
        p = path or DATA_DIR / "kb" / "places.jsonl"
        recs = {}
        if p.exists():
            with open(p, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        r = json.loads(line)
                        recs[r["id"]] = r
        _KB = recs
    return _KB


def kb_place_for(node_id: str, graph: Graph, place_hint: str | None = None):
    kb = load_kb()
    for cand in (place_hint, (graph.nodes.get(node_id) or {}).get("place_id"), node_id):
        if cand and cand in kb:
            return kb[cand]
    for rec in kb.values():
        if rec.get("node") == node_id:
            return rec
    return None


# ---------------------------------------------------------------- trip model
@dataclass
class EdgeVisit:
    day: int
    edge: Edge
    leg_id: str
    t_in: datetime
    t_out: datetime


@dataclass
class Arrival:
    day: int
    node: str
    at: datetime
    required: bool


@dataclass
class Result:
    trip_id: str
    factors: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    segments: list = field(default_factory=list)
    calc: dict = field(default_factory=dict)
    _seen: set = field(default_factory=set)

    def add(self, code, loc, day, evidence, **extra):
        key = (code, str(loc), int(day))
        if key in self._seen:  # brief 4.7: repeats of one code at one place on one day count once
            return
        self._seen.add(key)
        f = {"code": code, "segment": str(loc), "day": int(day), "evidence": evidence}
        f.update(extra)
        self.factors.append(f)

    def need(self, fieldname):
        if fieldname not in self.missing:
            self.missing.append(fieldname)


def _first(d: dict, *keys, default=None):
    for k in keys:
        if isinstance(d, dict) and k in d and d[k] is not None:
            return d[k]
    return default


def _ids(items, key="node"):
    out = []
    for it in items or []:
        if isinstance(it, dict):
            if it.get("available", True) in (False, "false", "no"):
                continue
            v = _first(it, key, "id", "node", "place_id")
            if v is not None:
                out.append(str(v))
        else:
            out.append(str(it))
    return out


class WeatherView:
    """Resolves weather for (day, edge, leg) with the most specific value winning:
    segment override (edge id, leg id, sor/zone id) > day value > trip value."""

    def __init__(self, trip: dict):
        w = trip.get("weather")
        self.base = {}
        self.days = {}
        if isinstance(w, list):
            day_list = w
        else:
            w = w or {}
            self.base = {k: v for k, v in w.items() if not isinstance(v, (list, dict))}
            day_list = _first(w, "days", "by_day", default=[]) or []
            if isinstance(day_list, dict):
                day_list = [dict(v, day=int(k)) for k, v in day_list.items()]
        for dw in day_list:
            self.days[int(dw.get("day", 0))] = dw
        # Per-day weather may also be written inside the day element itself.
        for d in trip.get("days", []):
            if isinstance(d.get("weather"), dict):
                merged = dict(self.days.get(int(d.get("day", 0)), {}))
                merged.update(d["weather"])
                self.days[int(d.get("day", 0))] = merged

    _ALIASES = {
        "temp_c": ("temp_c", "temperature_c", "t_max_c", "temp_max_c", "temp"),
        "gust_m_s": ("gust_m_s", "gust_ms", "wind_gust_m_s", "gusts_m_s", "gust"),
        "rain_72h_mm": ("rain_72h_mm", "precip_72h_mm", "rain_mm_72h", "precipitation_72h_mm", "rain_72h"),
    }

    def get(self, var: str, day: int, edge: Edge | None = None, leg_id: str | None = None):
        keys = self._ALIASES[var]
        dw = self.days.get(day, {})
        segs = _first(dw, "segments", "edges", default={}) or {}
        if isinstance(segs, list):
            segs = {str(s.get("id", s.get("edge", s.get("segment")))): s for s in segs}
        cands = []
        if edge is not None:
            cands += [edge.id, edge.props.get("sor_id"), edge.props.get("zone"), edge.props.get("segment")]
        cands.append(leg_id)
        for c in cands:
            if c is not None and str(c) in segs:
                v = num(_first(segs[str(c)], *keys))
                if v is not None:
                    return v
        v = num(_first(dw, *keys))
        if v is not None:
            return v
        return num(_first(self.base, *keys))


# Factors tied to one road piece. A safe alternative routes around these pieces (brief 4.1, optional function).
EDGE_CODES = ("sor_wet", "vehicle_mismatch", "single_vehicle_offroad", "wind_dust")
RISK_RANK = {"green": 0, "yellow": 1, "red": 2}
ALT_ROUNDS = 4
ALT_MAX_EXTRA = 1.5


def assess_trip(trip: dict, graph: Graph, cliffs=None) -> dict:
    """Assessment by the brief's rules, plus `safe_alternative` when a longer route lowers the risk level."""
    out = _assess(trip, graph, cliffs)
    alt = safe_alternative(trip, graph, cliffs, out)
    if alt:
        out["safe_alternative"] = alt
    return out


def safe_alternative(trip: dict, graph: Graph, cliffs, base: dict):
    """Re-route the same mandatory points around road pieces that raised a factor, a few rounds, and keep the
    result only if the trip's level becomes strictly lower. The detour is checked by the same rules, so a new
    problem on it (fuel, no coverage, sunset) counts against it."""
    if base.get("status") != "ok" or base.get("risk") not in ("red", "yellow"):
        return None
    avoid = set()
    cur = base
    best = None
    for _ in range(ALT_ROUNDS):
        new = {f["segment"] for f in cur["factors"] if f["code"] in EDGE_CODES} - avoid
        if not new:
            break
        avoid |= new
        cur = _assess(trip, graph, cliffs, frozenset(avoid))
        if cur.get("status") != "ok":
            break
        if RISK_RANK[cur["risk"]] < RISK_RANK[base["risk"]]:
            # a detour longer than half the trip is a different trip, not a safer variant of this one
            if cur["calc"]["route"]["distance_km"] <= ALT_MAX_EXTRA * base["calc"]["route"]["distance_km"]:
                best = cur
            break
    if best is None:
        return None
    b, a = base["calc"]["route"], best["calc"]["route"]
    bc, ac = {f["code"] for f in base["factors"]}, {f["code"] for f in best["factors"]}
    return {"risk": best["risk"], "distance_km": a["distance_km"], "drive_min": a["drive_min"],
            "extra_km": r1(a["distance_km"] - b["distance_km"]), "extra_min": a["drive_min"] - b["drive_min"],
            "arrive_at": a["arrive_at"], "avoided_edges": sorted(avoid),
            "removed": [c for c in sorted(bc - ac)], "added": [c for c in sorted(ac - bc)],
            "segments": [{"id": sg["id"], "day": sg["day"], "edges": sg["edges"]} for sg in best["segments"]]}


def _assess(trip: dict, graph: Graph, cliffs=None, avoid=frozenset()) -> dict:
    tid = str(trip.get("trip_id", ""))
    res = Result(tid)
    if not tid:
        res.need("trip_id")
    days = sorted(trip.get("days") or [], key=lambda d: int(d.get("day", 0)))
    if not days:
        res.need("days")
        return _finish(trip, res, graph)

    vehicle = trip.get("vehicle") or {}
    weather = WeatherView(trip)

    # point types: trip level, day level, graph node props
    ptypes = {}
    for k, v in (trip.get("point_types") or {}).items():
        ptypes[str(k)] = str(v).lower()
    for p in trip.get("points") or []:
        if isinstance(p, dict) and p.get("node") and p.get("type"):
            ptypes[str(p["node"])] = str(p["type"]).lower()

    windows = {}  # node -> list of (sunset, sunrise)
    for src in [trip] + days:
        for w in src.get("night_windows") or []:
            try:
                windows.setdefault(str(w["node"]), []).append((parse_dt(w["sunset_at"]), parse_dt(w["next_sunrise_at"])))
            except (KeyError, ValueError):
                res.need("night_windows[].sunset_at/next_sunrise_at")

    fuel_nodes = set(_ids(_first(trip, "fuel_stations", "available_fuel", "fuel_available", "refuel_nodes",
                                 "available_fuel_stations", default=[])))

    # ------------------------------------------------ build timeline
    visits: list[EdgeVisit] = []
    arrivals: list[Arrival] = []
    day_drive = {}
    day_bounds = {}
    for d in days:
        dn = int(d.get("day", 0))
        nodes = [str(n) for n in (d.get("nodes") or [])]
        if "start_at" not in d:
            res.need(f"days[{dn}].start_at")
            continue
        if len(nodes) < 2:
            res.need(f"days[{dn}].nodes")
            continue
        for p in d.get("points") or []:
            if isinstance(p, dict) and p.get("node") and p.get("type"):
                ptypes[str(p["node"])] = str(p["type"]).lower()
        for k, v in (d.get("point_types") or {}).items():
            ptypes[str(k)] = str(v).lower()
        t = parse_dt(d["start_at"])
        stops = []
        for s in d.get("stops") or []:
            if isinstance(s, dict):
                mins = num(_first(s, "minutes", "duration_min", "dwell_min", "min", "duration"))
                if s.get("node") is not None and mins is not None:
                    stops.append([str(s["node"]), mins])
        drive = 0.0
        day_bounds[dn] = (nodes[0], nodes[-1])
        arrivals.append(Arrival(dn, nodes[0], t, True))
        # a stop at the start node delays departure
        for st in stops:
            if st[0] == nodes[0] and st[1] is not None:
                t += timedelta(minutes=st[1])
                st[1] = None
                break
        segs_for_day = []
        for a, b in zip(nodes, nodes[1:]):
            leg_id = f"{a}-{b}"
            try:
                path = graph.shortest_path(a, b, avoid)
            except GraphError as exc:
                res.need(f"route {a}->{b} ({exc})")
                continue
            depart = t
            for i, e in enumerate(path):
                t_in = t
                t = t + timedelta(minutes=e.drive_min)
                drive += e.drive_min
                visits.append(EdgeVisit(dn, e, leg_id, t_in, t))
                is_req = (i == len(path) - 1)
                arrivals.append(Arrival(dn, e.dst, t, is_req))
                for st in stops:
                    if st[1] is not None and st[0] == e.dst:
                        t += timedelta(minutes=st[1])
                        st[1] = None
                        break
            dist = sum(e.length_km for e in path)
            dmin = sum(e.drive_min for e in path)
            seg = {"id": leg_id, "day": dn, "from": a, "to": b, "distance_km": r1(dist), "drive_min": rmin(dmin),
                   "depart_at": fmt_dt(depart), "arrive_at": fmt_dt(arrivals[-1].at if path else depart),
                   "edges": [e.id for e in path],
                   "surfaces": sorted({e.surface for e in path}),
                   "flags": sorted({k for e in path for k, v in e.flags.items() if v})}
            segs_for_day.append(seg)
        res.segments.extend(segs_for_day)
        day_drive[dn] = drive

    total_km = sum(v.edge.length_km for v in visits)
    total_min = sum(v.edge.drive_min for v in visits)
    res.calc["route"] = {"distance_km": r1(total_km), "drive_min": rmin(total_min),
                         "arrive_at": fmt_dt(arrivals[-1].at) if arrivals else None,
                         "days": {str(k): {"drive_min": rmin(v)} for k, v in day_drive.items()}}

    _check_fuel(trip, res, visits, days, vehicle, fuel_nodes)
    _check_coverage(res, visits)
    _check_edges(res, visits, trip, vehicle, weather)
    _check_heat_water(res, trip, visits, days, weather)
    _check_long_drive(res, day_drive)
    _check_sunset(res, arrivals, windows, ptypes, days, day_bounds, graph)
    _check_cliffs(res, trip, days, cliffs)
    _check_permits(res, trip, visits, graph)
    _check_sacred(res, trip, visits, arrivals, graph)
    return _finish(trip, res, graph, arrivals)


# ---------------------------------------------------------------- checks
def _check_fuel(trip, res, visits, days, vehicle, fuel_nodes):
    full = num(_first(vehicle, "full_range_km", "range_km", "full_tank_range_km"))
    frac = num(_first(vehicle, "fuel_fraction", "fuel_level", "fuel_share"))
    if full is None:
        res.need("vehicle.full_range_km")
    if frac is None:
        res.need("vehicle.fuel_fraction")
    if full is None or frac is None or not visits:
        return
    if frac > 1.0:  # tolerate percents
        frac = frac / 100.0
    start_node = visits[0].edge.src
    intervals = []
    cur = {"start": start_node, "range": full * frac, "km": 0.0, "min": 0.0, "first": True, "end_day": visits[0].day}
    if start_node in fuel_nodes:
        cur = {"start": start_node, "range": full, "km": 0.0, "min": 0.0, "first": False, "end_day": visits[0].day,
               "refuelled_at_start": True}
    for i, v in enumerate(visits):
        # a day that starts somewhere else than the previous end (transfer) with a station there
        if i > 0 and v.edge.src != visits[i - 1].edge.dst and v.edge.src in fuel_nodes:
            intervals.append(dict(cur, end=v.edge.src))
            cur = {"start": v.edge.src, "range": full, "km": 0.0, "min": 0.0, "first": False, "end_day": v.day}
        cur["km"] += v.edge.length_km
        cur["min"] += v.edge.drive_min
        cur["end_day"] = v.day
        last = i == len(visits) - 1
        if v.edge.dst in fuel_nodes and not last:
            intervals.append(dict(cur, end=v.edge.dst))
            cur = {"start": v.edge.dst, "range": full, "km": 0.0, "min": 0.0, "first": False, "end_day": v.day}
    intervals.append(dict(cur, end=visits[-1].edge.dst))
    res.calc["fuel"] = []
    for it in intervals:
        if it["km"] <= 0:
            continue
        thr = FUEL_GAP_SHARE * it["range"]
        iid = f"{it['start']}-{it['end']}"
        res.calc["fuel"].append({"id": iid, "distance_km": r1(it["km"]), "available_range_km": r1(it["range"]),
                                 "threshold_km": r1(thr), "day": it["end_day"]})
        if it["km"] > thr + 1e-9:
            mit = []
            if it["first"]:
                mit.append(("fuel_at_start", None))
                if it["km"] > FUEL_GAP_SHARE * full + 1e-9:
                    mit.append(("carry_spare_fuel", math.ceil(it["km"] - FUEL_GAP_SHARE * full)))
            else:
                mit.append(("carry_spare_fuel", math.ceil(it["km"] - thr)))
            res.add("fuel_gap", iid, it["end_day"],
                    {"distance_km": r1(it["km"]), "available_range_km": r1(it["range"]), "threshold_km": r1(thr)},
                    _mit=mit)


def _check_coverage(res, visits):
    runs = []
    cur = None
    for v in visits:
        if v.edge.f("no_coverage"):
            if cur is None:
                cur = {"start": v.edge.src, "km": 0.0, "min": 0.0, "edges": []}
            cur["km"] += v.edge.length_km
            cur["min"] += v.edge.drive_min
            cur["edges"].append(v.edge.id)
            cur["end"] = v.edge.dst
            cur["day"] = v.day
        elif cur is not None:
            runs.append(cur)
            cur = None
    if cur is not None:
        runs.append(cur)
    res.calc["no_coverage"] = [{"id": f"{r['start']}-{r['end']}", "distance_km": r1(r["km"]),
                                "drive_min": rmin(r["min"]), "day": r["day"]} for r in runs]
    for r in runs:
        if r["km"] > NO_COVERAGE_KM + 1e-9 or r["min"] > NO_COVERAGE_MIN + 1e-9:
            res.add("no_coverage_long", f"{r['start']}-{r['end']}", r["day"],
                    {"distance_km": r1(r["km"]), "drive_min": rmin(r["min"]), "edges": r["edges"]},
                    _mit=[("share_itinerary", None), ("satellite_messenger", None)])


def _check_edges(res, visits, trip, vehicle, weather):
    drive = _first(vehicle, "drive", "drivetrain", "drive_type")
    nveh = num(_first(trip, "vehicles", "vehicle_count", "cars"))
    need_drive = any(v.edge.f("requires_4wd") for v in visits)
    if need_drive and drive is None:
        res.need("vehicle.drive")
    if nveh is None and any(v.edge.offroad and v.edge.f("no_coverage") for v in visits):
        res.need("vehicles")
    for v in visits:
        e = v.edge
        if e.f("sor"):
            rain = weather.get("rain_72h_mm", v.day, e, v.leg_id)
            if rain is None:
                res.need(f"weather.day{v.day}.rain_72h_mm")
            elif rain > SOR_RAIN_MM:
                res.add("sor_wet", e.id, v.day, {"rain_72h_mm": rain, "threshold_mm": SOR_RAIN_MM},
                        _mit=[("avoid_sor_after_rain", None)])
        if e.f("requires_4wd") and drive is not None and str(drive).strip().lower() not in FOUR_WD:
            res.add("vehicle_mismatch", e.id, v.day, {"requires_4wd": True, "vehicle_drive": drive},
                    _mit=[("use_4wd", None)])
        if e.offroad and e.f("no_coverage") and nveh is not None and nveh <= 1:
            res.add("single_vehicle_offroad", e.id, v.day, {"vehicles": int(nveh), "offroad": True, "no_coverage": True},
                    _mit=[("second_vehicle", None)])
        if e.f("open_terrain"):
            gust = weather.get("gust_m_s", v.day, e, v.leg_id)
            if gust is None:
                res.need(f"weather.day{v.day}.gust_m_s")
            elif gust > WIND_GUST_MS:
                res.add("wind_dust", e.id, v.day, {"gust_m_s": gust, "threshold_m_s": WIND_GUST_MS},
                        _mit=[("wait_out_wind", None)])


def _trip_days(trip, days):
    n = num(_first(trip, "trip_days", "duration_days", "n_days"))
    return int(n) if n else max(len(days), 1)


def _check_heat_water(res, trip, visits, days, weather):
    people = num(_first(trip, "people", "persons", "group_size"))
    water = num(_first(trip, "water_l", "water_liters", "water"))
    ndays = _trip_days(trip, days)
    for d in days:
        dn = int(d.get("day", 0))
        dv = [v for v in visits if v.day == dn]
        temps = []
        hot_leg = None
        for v in dv:
            t = weather.get("temp_c", dn, v.edge, v.leg_id)
            if t is not None:
                temps.append(t)
                if t > HEAT_TEMP_C and hot_leg is None:
                    hot_leg = v.leg_id
        if not dv:
            t = weather.get("temp_c", dn)
            if t is not None:
                temps.append(t)
        if not temps:
            res.need(f"weather.day{dn}.temp_c")
            continue
        tmax = max(temps)
        if tmax > HEAT_TEMP_C:
            if people is None or people <= 0:
                res.need("people")
                continue
            if water is None:
                res.need("water_l")
                continue
            pp = water / people / ndays
            if pp < WATER_L_PER_PERSON_DAY - 1e-12:
                need_l = math.ceil(WATER_L_PER_PERSON_DAY * people * ndays)
                res.add("heat_water", hot_leg or "day", dn,
                        {"temp_c": tmax, "water_l_per_person_day": round(pp, 2), "threshold_l": WATER_L_PER_PERSON_DAY},
                        _mit=[("carry_water", need_l)])
    if people is not None and water is not None and people > 0:
        res.calc["water"] = {"water_l": water, "people": people, "days": ndays,
                             "l_per_person_day": round(water / people / ndays, 2)}


def _check_long_drive(res, day_drive):
    for dn, m in sorted(day_drive.items()):
        if m > LONG_DRIVE_MIN + 1e-9:
            res.add("long_drive", "day", dn, {"drive_min": rmin(m), "threshold_min": LONG_DRIVE_MIN},
                    _mit=[("split_drive_day", rmin(m))])


def _check_sunset(res, arrivals, windows, ptypes, days, day_bounds, graph):
    last_day = max(day_bounds) if day_bounds else None
    checks = []
    for a in arrivals:
        if a.at is None:
            continue
        typ = ptypes.get(a.node) or str((graph.nodes.get(a.node) or {}).get("type", "")).lower()
        explicit = a.node in windows
        typed = typ in CHECK_POINT_TYPES
        overnight_end = (a.required and day_bounds.get(a.day, (None, None))[1] == a.node and a.day != last_day)
        # the start node of a day is not an arrival
        if day_bounds.get(a.day, (None,))[0] == a.node and a.at == _day_start(days, a.day):
            continue
        if explicit or ((typed or overnight_end) and a.required):
            checks.append(a)
    res.calc["sunset"] = []
    for a in checks:
        method = "input"
        wins = windows.get(a.node, [])
        if wins:
            covering = [w for w in wins if w[0] <= a.at <= w[1]]
            if covering:
                win = covering[0]
            else:  # nearest window by sunset time; arrival lies outside every given night
                win = min(wins, key=lambda w: abs((w[0] - a.at).total_seconds()))
        else:
            c = graph.node_coords(a.node)
            if c is None:
                res.need(f"night_windows[{a.node}] or node coordinates")
                continue
            win = night_window_containing(a.at, c[0], c[1])
            method = "astronomical_noaa"
        ss, sr = win
        rec = {"node": a.node, "day": a.day, "arrive_at": fmt_dt(a.at), "sunset_at": fmt_dt(ss),
               "next_sunrise_at": fmt_dt(sr), "method": method,
               "minutes_before_sunset": rmin((ss - a.at).total_seconds() / 60)}
        res.calc["sunset"].append(rec)
        if ss < a.at < sr:  # strictly inside the open interval (brief 4.2)
            late = math.ceil((a.at - ss).total_seconds() / 60 - 1e-9)
            res.add("after_sunset", a.node, a.day,
                    {"arrive_at": fmt_dt(a.at), "sunset_at": fmt_dt(ss), "next_sunrise_at": fmt_dt(sr), "method": method},
                    _mit=[("depart_earlier", late)])


def _day_start(days, dn):
    for d in days:
        if int(d.get("day", 0)) == dn and d.get("start_at"):
            return parse_dt(d["start_at"])
    return None


def _camps(trip, days):
    out = []
    for c in _first(trip, "camps", "stays", "campsites", default=[]) or []:
        out.append((c, int(c.get("day", 1))))
    for d in days:
        for c in _first(d, "camps", "stays", "campsites", default=[]) or []:
            out.append((c, int(c.get("day", d.get("day", 1)))))
    return out


def _check_cliffs(res, trip, days, cliffs):
    for c, dn in _camps(trip, days):
        cid = str(_first(c, "id", "node", "name", default="camp"))
        dist = num(_first(c, "cliff_distance_m", "distance_to_cliff_m", "cliff_m"))
        method = "input"
        if dist is None and c.get("coordinates") and cliffs is not None:
            dist = cliffs.distance_m(c["coordinates"])
            method = "geo/cliffs.geojson"
        if dist is None:
            res.need(f"camps[{cid}].cliff_distance_m")
            continue
        res.calc.setdefault("camps", []).append({"id": cid, "day": dn, "cliff_distance_m": round(dist, 1), "method": method})
        if dist < CLIFF_M - 1e-9:
            res.add("cliff_camp", cid, dn, {"cliff_distance_m": round(dist, 1), "threshold_m": CLIFF_M, "method": method},
                    _mit=[("move_camp", int(CLIFF_M))])


def _check_permits(res, trip, visits, graph):
    zones = _first(trip, "permit_zones", "restricted_zones", "zones_with_permit", default=[]) or []
    route_nodes = {}
    route_edges = {}
    for v in visits:
        route_edges.setdefault(v.edge.id, set()).add(v.day)
        route_nodes.setdefault(v.edge.src, set()).add(v.day)
        route_nodes.setdefault(v.edge.dst, set()).add(v.day)
    for z in zones:
        if isinstance(z, dict):
            zid = str(_first(z, "id", "zone", "name", default="zone"))
            zn = [str(x) for x in z.get("nodes", [])]
            ze = [str(x) for x in z.get("edges", [])]
            if not zn and not ze:
                zn = ze = [zid]
        else:
            zid = str(z)
            zn = ze = [zid]
        hit_days = [d for n in zn for d in route_nodes.get(n, ())] + [d for e in ze for d in route_edges.get(e, ())]
        hit_days += [v.day for v in visits if str(v.edge.props.get("zone", "")) == zid]
        # brief 4.7: one record per place and day; entering the same zone on two days gives two records
        for dn in sorted(set(hit_days)):
            res.add("permit_required", zid, dn, {"zone": zid}, _mit=[("check_permit", None)])
    for v in visits:
        if v.edge.f("restricted"):
            zid = str(v.edge.props.get("zone") or v.edge.props.get("restricted_zone") or v.edge.id)
            if not any(f["code"] == "permit_required" and f["segment"] == zid and f["day"] == v.day for f in res.factors):
                res.add("permit_required", zid, v.day, {"zone": zid, "edge": v.edge.id}, _mit=[("check_permit", None)])


def _check_sacred(res, trip, visits, arrivals, graph):
    listed = {}
    for s in _first(trip, "sacred_sites", "sacred_points", "sacred", default=[]) or []:
        if isinstance(s, dict):
            listed[str(_first(s, "node", "id"))] = s.get("place_id")
        else:
            listed[str(s)] = None
    for n, props in graph.nodes.items():
        if as_true(props.get("sacred")) and n not in listed:
            listed[n] = props.get("place_id")
    seen_nodes = {}
    for a in arrivals:
        seen_nodes.setdefault(a.node, a.day)
    for n, hint in listed.items():
        if n in seen_nodes:
            rec = kb_place_for(n, graph, hint)
            ev = {"node": n}
            cites = []
            if rec:
                ev["place_id"] = rec["id"]
                rules = (rec.get("fields") or {}).get("rules")
                if rules:
                    ev["rules"] = {k: v for k, v in rules.items() if k in ("ru", "kk", "en")}
                    cites.append(f"kb:place:{rec['id']}#rules")
            res.add("sacred_site_rules", n, seen_nodes[n], ev, citations=cites, _mit=[("follow_site_rules", None)])


def as_true(v):
    return v is True or (isinstance(v, str) and v.lower() in ("true", "yes", "1"))


# ---------------------------------------------------------------- level, mitigations, summaries
def risk_level(codes: set[str]) -> str:
    if codes & RED_CODES or {"no_coverage_long", "single_vehicle_offroad"} <= codes:
        return "red"
    if codes - {"sacred_site_rules"}:
        return "yellow"
    return "green"


def _finish(trip, res: Result, graph: Graph, arrivals=None) -> dict:
    catalog = load_mitigations()
    codes = {f["code"] for f in res.factors}
    level = risk_level(codes)
    status = "ok"
    if res.missing:
        status = "insufficient_data"
        if level != "red":  # brief 4.4: never default to green when a value is missing
            level = "insufficient_data"
    mitig = []
    seen = set()
    for f in res.factors:
        for code, param in f.pop("_mit", []):
            key = (code, f["segment"])
            if key in seen:  # brief 4.7: same measure for the same place counts once per trip
                continue
            seen.add(key)
            row = catalog.get(code, {})
            m = {"code": code, "factor": f["code"], "segment": f["segment"], "day": f["day"]}
            if param is not None:
                m["param"] = param
            for lang in ("ru", "kk", "en"):
                txt = row.get(f"text_{lang}", "")
                m[f"text_{lang}"] = txt.replace("{param}", str(param)) if param is not None else txt
            mitig.append(m)
    out = {"trip_id": res.trip_id, "risk": level, "status": status}
    if res.missing:
        out["missing"] = res.missing
    out["segments"] = res.segments
    out["factors"] = res.factors
    out["mitigations"] = mitig
    from .summary import summaries
    out.update(summaries(res, level, mitig, graph))
    out["calc"] = res.calc
    out["calc_ref"] = f"calc:{res.trip_id}"
    out["notes"] = {
        "ru": "Запас хода — конкурсное приближение. Фактическая обстановка на маршруте может измениться.",
        "kk": "Жүріс қоры — конкурстық жуықтау. Маршруттағы нақты жағдай өзгеруі мүмкін.",
        "en": "Fuel range is a competition approximation. Actual conditions on the route may change.",
    }
    return out


class Cliffs:
    """Cliff lines from geo/cliffs.geojson; distance from a point to the nearest line, metres."""

    def __init__(self, lines):
        self.lines = lines

    @classmethod
    def load(cls, path):
        import json
        p = Path(path)
        if not p.exists():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        lines = []
        for ft in data.get("features", []):
            g = ft.get("geometry") or {}
            if g.get("type") == "LineString":
                lines.append(g["coordinates"])
            elif g.get("type") == "MultiLineString":
                lines.extend(g["coordinates"])
        return cls(lines)

    def distance_m(self, pt):
        best = float("inf")
        lat0 = math.radians(pt[1])
        kx = 111320.0 * math.cos(lat0)
        ky = 110540.0
        px, py = pt[0] * kx, pt[1] * ky
        for line in self.lines:
            for a, b in zip(line, line[1:]):
                ax, ay, bx, by = a[0] * kx, a[1] * ky, b[0] * kx, b[1] * ky
                dx, dy = bx - ax, by - ay
                L = dx * dx + dy * dy
                t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L))
                cx, cy = ax + t * dx, ay + t * dy
                best = min(best, math.hypot(px - cx, py - cy))
        return best
