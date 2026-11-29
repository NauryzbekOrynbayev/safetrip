"""Export the road graph and the sacred-site rules for the in-browser assessment of the static preview.

The preview has no Python server, so a trip the user builds there is assessed by the JavaScript port of
safetrip/assess.py in web/app.js (function assessLocal). This file gives it the same data the server uses.
tools/check_engine_port.js compares both on every preset trip and on random trips.

Usage: python tools/export_engine.py [out.json]   (default dist/preview/engine.json)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from safetrip.assess import as_true, kb_place_for  # noqa: E402
from safetrip.graph import FLAG_NAMES, Graph  # noqa: E402


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "preview" / "engine.json"
    g = Graph.load(ROOT / "data" / "geo" / "roads.geojson")
    nodes = {}
    for nid, p in g.nodes.items():
        c = p.get("coordinates")
        nodes[nid] = [c[0] if c else None, c[1] if c else None, p.get("type") or "", p.get("place_id") or "", 1 if as_true(p.get("sacred")) else 0]
    edges = []
    for e in g.edges.values():
        bits = "".join("1" if e.flags.get(k) else "0" for k in FLAG_NAMES)
        edges.append([e.id, e.src, e.dst, e.length_km, e.surface, bits, str(e.props.get("zone") or ""), str(e.props.get("restricted_zone") or ""),
                      str(e.props.get("sor_id") or ""), str(e.props.get("segment") or "")])
    rules = {}
    for nid, p in g.nodes.items():
        if as_true(p.get("sacred")):
            rec = kb_place_for(nid, g, p.get("place_id"))
            if rec:
                r = (rec.get("fields") or {}).get("rules") or {}
                rules[nid] = {"place_id": rec["id"], "rules": {k: v for k, v in r.items() if k in ("ru", "kk", "en")}}
    data = {"flags": list(FLAG_NAMES), "nodes": nodes, "edges": edges, "sacred": rules}
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{out}: {len(nodes)} nodes, {len(edges)} edges, {len(rules)} sacred sites, {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
