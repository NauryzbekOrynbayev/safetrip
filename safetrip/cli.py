"""Command line: safetrip assess | ask | sos | serve | eval."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATA = Path(__file__).resolve().parent.parent / "data"
DEFAULT_GRAPH = DATA / "geo" / "roads.geojson"
DEFAULT_CLIFFS = DATA / "geo" / "cliffs.geojson"


def read_jsonl(path):
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    stripped = text.strip()
    if stripped.startswith("["):
        return json.loads(stripped)
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as exc:
            print(f"warning: {path}:{i}: bad JSON ({exc})", file=sys.stderr)
    return out


def write_jsonl(path, rows):
    p = Path(path)
    if p.parent and not p.parent.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def _remember_trips(trips, graph=None, cliffs=None):
    """Keep the assessed trips locally so that `safetrip ask` can resolve context.trip_id later (offline)."""
    import os
    state = Path(os.environ.get("SAFETRIP_STATE", DATA.parent / "state"))
    try:
        state.mkdir(parents=True, exist_ok=True)
        p = state / "trips_seen.jsonl"
        cur = {}
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    t = json.loads(line)
                    cur[t.get("trip_id")] = t
        for t in trips:
            if isinstance(t, dict) and t.get("trip_id"):
                t = dict(t)
                # the road graph the trip was assessed on, so that `ask` about this trip uses the same graph
                if graph:
                    t["_graph"] = str(Path(graph).resolve())
                if cliffs:
                    t["_cliffs"] = str(Path(cliffs).resolve())
                cur[t["trip_id"]] = t
        write_jsonl(p, cur.values())
    except (OSError, json.JSONDecodeError):
        pass


def cmd_assess(args):
    from .assess import Cliffs, assess_trip
    from .graph import Graph
    graph = Graph.load(args.graph)
    cliffs = Cliffs.load(args.cliffs) if args.cliffs else None
    trips = read_jsonl(args.trips)
    t0 = time.perf_counter()
    out = []
    for trip in trips:
        try:
            out.append(assess_trip(trip, graph, cliffs))
        except Exception as exc:  # one bad record must not kill the batch
            out.append({"trip_id": trip.get("trip_id"), "risk": "insufficient_data", "status": "error",
                        "missing": [f"error: {exc}"], "segments": [], "factors": [], "mitigations": []})
    write_jsonl(args.out, out)
    _remember_trips(trips, args.graph, args.cliffs)
    dt = time.perf_counter() - t0
    print(f"assess: {len(out)} trips in {dt:.2f} s ({dt / max(len(out), 1) * 1000:.1f} ms/trip) -> {args.out}",
          file=sys.stderr)


def _sibling_trip_files(questions):
    out = []
    for p in sorted(Path(questions).resolve().parent.glob("*.jsonl")):
        try:
            with open(p, encoding="utf-8") as fh:
                first = json.loads(fh.readline() or "{}")
        except (OSError, ValueError):
            continue
        if isinstance(first, dict) and "trip_id" in first and "days" in first:
            out.append(p)
    return out


def cmd_ask(args):
    t0 = time.perf_counter()  # brief 10.2: the whole batch run, model loading included
    from .ask.engine import Assistant
    trips = list(args.trips or [])
    if not trips:
        # context.trip_id may refer to trips submitted next to the questions (separate `docker run` calls share no
        # state): pick up sibling JSONL files whose records look like trips
        trips = sorted((ROOT / "data" / "trips").glob("trips_*.jsonl")) + _sibling_trip_files(args.questions)
    asst = Assistant(graph_path=args.graph, trips_paths=trips, mode=args.mode, use_llm=not args.no_llm)
    qs = read_jsonl(args.questions)
    out = [asst.answer(q) for q in qs]
    write_jsonl(args.out, out)
    dt = time.perf_counter() - t0
    print(f"ask[{args.mode}]: {len(out)} questions in {dt:.2f} s ({dt / max(len(out), 1):.2f} s/question) -> {args.out}",
          file=sys.stderr)


def cmd_sos(args):
    from .sos import build_sos
    graph = None
    if args.node:
        from .graph import Graph
        graph = Graph.load(args.graph or ROOT / "data" / "geo" / "roads.geojson")
    rec = build_sos(lat=args.lat, lon=args.lon, people=args.people, vehicle=args.vehicle, water_l=args.water,
                    text=args.text, checkin=args.checkin, store=not args.no_store, node=args.node, graph=graph, lang=args.lang)
    print(json.dumps(rec, ensure_ascii=False, indent=1))


def cmd_serve(args):
    from .server import serve
    serve(args.host, args.port, args.graph)


def main(argv=None):
    p = argparse.ArgumentParser(prog="safetrip", description="SafeTrip Mangystau: offline trip risk check and assistant")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("assess", help="assess trips (brief section 4)")
    a.add_argument("--trips", required=True)
    a.add_argument("--graph", default=str(DEFAULT_GRAPH))
    a.add_argument("--cliffs", default=str(DEFAULT_CLIFFS), help="cliff lines layer for camps given by coordinates")
    a.add_argument("--out", required=True)
    a.set_defaults(func=cmd_assess)

    q = sub.add_parser("ask", help="answer questions offline")
    q.add_argument("--questions", required=True)
    q.add_argument("--graph", default=str(DEFAULT_GRAPH))
    q.add_argument("--trips", action="append", default=None,
                   help="trip files used to resolve context.trip_id (default: data/trips/trips_*.jsonl and trips seen by `assess`)")
    q.add_argument("--mode", choices=["hybrid", "baseline"], default="hybrid")
    q.add_argument("--no-llm", action="store_true", help="disable the local LLM (search + templates only)")
    q.add_argument("--out", required=True)
    q.set_defaults(func=cmd_ask)

    s = sub.add_parser("sos", help="prepare an SOS SMS (<=160 latin chars)")
    s.add_argument("--lat", type=float)
    s.add_argument("--lon", type=float)
    s.add_argument("--people", type=int, required=True)
    s.add_argument("--vehicle", default="")
    s.add_argument("--water", type=float)
    s.add_argument("--text", default="")
    s.add_argument("--checkin", help="control return time, ISO 8601 with +05:00")
    s.add_argument("--node", help="route node to take the coordinates from when --lat/--lon are absent")
    s.add_argument("--graph")
    s.add_argument("--lang", choices=["kk", "ru", "en"], default="ru")
    s.add_argument("--no-store", action="store_true", help="do not save the control time to state/sos.json")
    s.set_defaults(func=cmd_sos)

    v = sub.add_parser("serve", help="offline web UI on localhost")
    v.add_argument("--host", default="127.0.0.1")
    v.add_argument("--port", type=int, default=8080)
    v.add_argument("--graph", default=str(DEFAULT_GRAPH))
    v.set_defaults(func=cmd_serve)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
