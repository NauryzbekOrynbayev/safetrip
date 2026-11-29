"""Compare the browser port (web/assess_local.js) with safetrip/assess.py.

Writes every trip in data/trips/*.jsonl plus N random trips with their Python assessment to a temp file,
runs tools/check_engine_port.js on it and prints the mismatches. Exit code 1 on any mismatch.

Usage: python tools/check_engine_port.py [N_RANDOM]
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from safetrip.assess import assess_trip  # noqa: E402
from safetrip.graph import Graph  # noqa: E402


def random_trip(rng, nodes, fuel, i):
    days = []
    start = rng.choice(nodes)
    for d in range(rng.randint(1, 3)):
        seq = [start] + rng.sample(nodes, rng.randint(1, 4))
        days.append({"day": d + 1, "nodes": seq, "start_at": f"2027-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}T{rng.randint(4, 20):02d}:{rng.choice(['00', '15', '30', '45'])}:00+05:00",
                     "stops": [{"node": seq[1], "minutes": rng.choice([10, 30, 60])}] if len(seq) > 2 else []})
        start = seq[-1]
    return {"trip_id": f"R-{i:04d}", "days": days,
            "vehicle": {"drive": rng.choice(["4WD", "2WD", "AWD"]), "full_range_km": rng.choice([300, 450, 600, 800]), "fuel_fraction": rng.choice([0.25, 0.5, 1])},
            "vehicles": rng.choice([1, 2]), "people": rng.randint(1, 8), "water_l": rng.choice([5, 20, 60, 120]),
            "weather": {"temp_c": rng.choice([10, 30, 39, 44]), "gust_m_s": rng.choice([3, 12, 18]), "rain_72h_mm": rng.choice([0, 3, 9])},
            "fuel_stations": rng.sample(fuel, min(len(fuel), rng.randint(0, 12)))}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    g = Graph.load(ROOT / "data" / "geo" / "roads.geojson")
    trips = []
    for p in sorted((ROOT / "data" / "trips").glob("*.jsonl")):
        trips += [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    rng = random.Random(11)
    named = sorted(nid for nid, p in g.nodes.items() if p.get("type") != "junction")
    fuel = sorted(nid for nid, p in g.nodes.items() if p.get("type") == "fuel")
    trips += [random_trip(rng, named, fuel, i) for i in range(n)]
    cases = []
    for t in trips:
        res = assess_trip(json.loads(json.dumps(t)), g)
        cases.append({"trip": t, "py": res})
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
        json.dump(cases, fh, ensure_ascii=False)
        path = fh.name
    r = subprocess.run(["node", str(ROOT / "tools" / "check_engine_port.js"), path, str(ROOT / "dist" / "preview" / "engine.json")])
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
