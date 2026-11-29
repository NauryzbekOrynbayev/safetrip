"""Independent reference implementation of brief section 4, used to produce gold labels for our trips.

It is written separately from safetrip/assess.py (own graph loader, own Dijkstra, own timeline) so that the gold
labels are not the system's own output. Shared on purpose: the NOAA sunset routine (safetrip/sun.py, tested
separately) and the interpretation choices documented in README (a start node that is an available station counts
as a refuel; checked arrivals = required nodes that are settlements/overnight/camp points or end a non-final day,
plus nodes with explicit night_windows).

Output per trip: {"trip_id", "risk", "factors": [[code, segment, day]], "mitigations": [[code, param]]}."""
import heapq
import json
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from safetrip.sun import night_window_containing  # noqa: E402

SPEED = {"asphalt": 60, "gravel": 40, "dirt": 30, "offroad": 15}
CHECK = {"overnight", "camp", "village", "town", "city"}
RED = {"fuel_gap", "sor_wet", "vehicle_mismatch"}


def load_graph(path):
    g = json.loads(Path(path).read_text(encoding="utf-8"))
    E, out, N = {}, {}, {}
    for f in g["features"]:
        p = f["properties"]
        if p.get("kind") == "node":
            N[p["id"]] = {"type": p.get("type"), "c": f["geometry"]["coordinates"], "sacred": p.get("sacred")}
    for f in g["features"]:
        p = f["properties"]
        if p.get("kind") == "edge":
            E[p["id"]] = p
            out.setdefault(p["from"], []).append(p)
    return E, out, N


def path(out, a, b):
    best = {a: (0.0, ())}
    pq = [(0.0, (), a)]
    while pq:
        d, pth, u = heapq.heappop(pq)
        if best[u] != (d, pth):
            continue
        if u == b:
            return list(pth)
        for e in out.get(u, []):
            nd, npth = round(d + e["length_km"], 9), pth + (e["id"],)
            if e["to"] not in best or (nd, npth) < best[e["to"]]:
                best[e["to"]] = (nd, npth)
                heapq.heappush(pq, (nd, npth, e["to"]))
    raise ValueError(f"no path {a}->{b}")


def label(trip, E, out, N, cliffs):
    F, M = set(), set()
    veh = trip["vehicle"]
    st = {s if isinstance(s, str) else s["node"] for s in trip.get("fuel_stations", [])}
    W = trip["weather"]
    wd = {d["day"]: d for d in W.get("days", [])}

    def wv(key, day, eid):
        d = wd.get(day, {})
        seg = d.get("segments", {}).get(eid, {})
        for src in (seg, d, W):
            if key in src:
                return src[key]
        return None

    vis = []      # (day, edge)
    arr = []      # (day, node, time, required)
    dd = {}
    for d in trip["days"]:
        t = datetime.fromisoformat(d["start_at"])
        stops = {s["node"]: s["minutes"] for s in d.get("stops", [])}
        used = set()
        if d["nodes"][0] in stops:
            t += timedelta(minutes=stops[d["nodes"][0]])
            used.add(d["nodes"][0])
        drive = 0.0
        for a, b in zip(d["nodes"], d["nodes"][1:]):
            p = path(out, a, b)
            for k, eid in enumerate(p):
                e = E[eid]
                m = 60 * e["length_km"] / SPEED[e["surface"]]
                t += timedelta(minutes=m)
                drive += m
                vis.append((d["day"], e))
                arr.append((d["day"], e["to"], t, k == len(p) - 1))
                if e["to"] in stops and e["to"] not in used:
                    t += timedelta(minutes=stops[e["to"]])
                    used.add(e["to"])
        dd[d["day"]] = drive
    # fuel (4.3)
    full, frac = veh["full_range_km"], veh["fuel_fraction"]
    start = vis[0][1]["from"]
    cur = [start, full if start in st else full * frac, 0.0, start not in st]
    ivs = []
    prev_to = None
    for i, (day, e) in enumerate(vis):
        if prev_to is not None and e["from"] != prev_to and e["from"] in st:
            ivs.append(cur + [e["from"], vis[i - 1][0]])
            cur = [e["from"], full, 0.0, False]
        cur[2] += e["length_km"]
        if e["to"] in st and i < len(vis) - 1:
            ivs.append(cur + [e["to"], day])
            cur = [e["to"], full, 0.0, False]
        prev_to = e["to"]
    ivs.append(cur + [vis[-1][1]["to"], vis[-1][0]])
    for s, rng, km, first, end, day in ivs:
        if km > 0 and km > 0.8 * rng:
            F.add(("fuel_gap", f"{s}-{end}", day))
            if first:
                M.add(("fuel_at_start", None))
                if km > 0.8 * full:
                    M.add(("carry_spare_fuel", math.ceil(km - 0.8 * full)))
            else:
                M.add(("carry_spare_fuel", math.ceil(km - 0.8 * rng)))
    # coverage
    run = None
    runs = []
    for day, e in vis:
        if e["no_coverage"]:
            if run is None:
                run = [e["from"], None, 0.0, 0.0, day]
            run[1] = e["to"]
            run[2] += e["length_km"]
            run[3] += 60 * e["length_km"] / SPEED[e["surface"]]
            run[4] = day
        elif run:
            runs.append(run)
            run = None
    if run:
        runs.append(run)
    for a, b, km, mn, day in runs:
        if km > 100 or mn > 120:
            F.add(("no_coverage_long", f"{a}-{b}", day))
            M.update({("share_itinerary", None), ("satellite_messenger", None)})
    # per edge
    nveh = trip["vehicles"]
    fwd = str(veh["drive"]).upper() in ("4WD", "AWD")
    for day, e in vis:
        if e["sor"] and wv("rain_72h_mm", day, e["id"]) > 5:
            F.add(("sor_wet", e["id"], day)); M.add(("avoid_sor_after_rain", None))
        if e["requires_4wd"] and not fwd:
            F.add(("vehicle_mismatch", e["id"], day)); M.add(("use_4wd", None))
        if (e["offroad"] or e["surface"] == "offroad") and e["no_coverage"] and nveh <= 1:
            F.add(("single_vehicle_offroad", e["id"], day)); M.add(("second_vehicle", None))
        if e["open_terrain"] and wv("gust_m_s", day, e["id"]) > 15:
            F.add(("wind_dust", e["id"], day)); M.add(("wait_out_wind", None))
        if e.get("restricted"):
            F.add(("permit_required", e.get("zone") or e["id"], day)); M.add(("check_permit", None))
    # heat & water
    nd = len(trip["days"])
    pp = trip["water_l"] / trip["people"] / nd
    for d in trip["days"]:
        temps = [wv("temp_c", d["day"], e["id"]) for day, e in vis if day == d["day"]]
        if max(temps) > 38 and pp < 5:
            F.add(("heat_water", f"{d['nodes'][0]}-{d['nodes'][1]}", d["day"]))
            M.add(("carry_water", math.ceil(5 * trip["people"] * nd)))
    # long drive
    for day, m in dd.items():
        if m > 480:
            F.add(("long_drive", "day", day)); M.add(("split_drive_day", round(m)))
    # sunset
    last = trip["days"][-1]["day"]
    windows = {}
    ptypes = {}
    for d in trip["days"]:
        ptypes.update(d.get("point_types", {}))
        for w in d.get("night_windows", []):
            windows.setdefault(w["node"], []).append((datetime.fromisoformat(w["sunset_at"]), datetime.fromisoformat(w["next_sunrise_at"])))
    ends = {d["day"]: d["nodes"][-1] for d in trip["days"]}
    for day, node, t, req in arr:
        typ = ptypes.get(node) or N.get(node, {}).get("type")
        if not (node in windows or (req and (typ in CHECK or (ends[day] == node and day != last)))):
            continue
        if node in windows:
            ws = windows[node]
            cov = [w for w in ws if w[0] <= t <= w[1]]
            ss, sr = cov[0] if cov else min(ws, key=lambda w: abs((w[0] - t).total_seconds()))
        else:
            c = N[node]["c"]
            ss, sr = night_window_containing(t, c[0], c[1])
        if ss < t < sr:
            F.add(("after_sunset", node, day))
            M.add(("depart_earlier", math.ceil((t - ss).total_seconds() / 60 - 1e-9)))
    # cliffs
    for c in trip.get("camps", []):
        dist = c.get("cliff_distance_m")
        if dist is None:
            dist = cliffs(c["coordinates"])
        if dist < 30:
            F.add(("cliff_camp", c["id"], c.get("day", 1))); M.add(("move_camp", 30))
    # permit zones from input
    for z in trip.get("permit_zones", []):
        zid = z if isinstance(z, str) else z["id"]
        zn = set() if isinstance(z, str) else set(z.get("nodes", []))
        ze = set() if isinstance(z, str) else set(z.get("edges", []))
        days = [day for day, e in vis if e["id"] in ze or e["from"] in zn or e["to"] in zn]
        for day in set(days):
            F.add(("permit_required", zid, day)); M.add(("check_permit", None))
    # sacred
    seen = {}
    for day, node, t, req in arr:
        seen.setdefault(node, day)
    sac = {s["node"] if isinstance(s, dict) else s for s in trip.get("sacred_sites", [])}
    sac |= {n for n, p in N.items() if p.get("sacred")}
    for n in sac:
        if n in seen:
            F.add(("sacred_site_rules", n, seen[n])); M.add(("follow_site_rules", None))
    codes = {f[0] for f in F}
    if codes & RED or {"no_coverage_long", "single_vehicle_offroad"} <= codes:
        risk = "red"
    elif codes - {"sacred_site_rules"}:
        risk = "yellow"
    else:
        risk = "green"
    return {"trip_id": trip["trip_id"], "risk": risk, "factors": sorted([list(f) for f in F]),
            "mitigations": sorted([list(m) for m in M], key=lambda x: (x[0], str(x[1])))}


def cliff_fn(path):
    g = json.loads(Path(path).read_text(encoding="utf-8"))
    lines = [f["geometry"]["coordinates"] for f in g["features"]]

    def dist(pt):
        kx, ky = 111320 * math.cos(math.radians(pt[1])), 110540
        best = 1e18
        for ln in lines:
            for a, b in zip(ln, ln[1:]):
                ax, ay, bx, by = a[0] * kx, a[1] * ky, b[0] * kx, b[1] * ky
                px, py = pt[0] * kx, pt[1] * ky
                L = (bx - ax) ** 2 + (by - ay) ** 2
                u = 0 if L == 0 else max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L))
                best = min(best, math.hypot(px - ax - u * (bx - ax), py - ay - u * (by - ay)))
        return best
    return dist


def main():
    E, out, N = load_graph(ROOT / "data/geo/roads.geojson")
    cl = cliff_fn(ROOT / "data/geo/cliffs.geojson")
    for split in ("train", "val"):
        trips = [json.loads(l) for l in open(ROOT / f"data/trips/trips_{split}.jsonl", encoding="utf-8")]
        dst = ROOT / f"data/labels/assess_gold_{split}.jsonl"
        dst.parent.mkdir(parents=True, exist_ok=True)
        with open(dst, "w", encoding="utf-8") as fh:
            for t in trips:
                fh.write(json.dumps(label(t, E, out, N, cl), ensure_ascii=False) + "\n")
        print(split, len(trips), "->", dst)


if __name__ == "__main__":
    main()
