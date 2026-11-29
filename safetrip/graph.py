"""Directed road graph: loading from GeoJSON and deterministic shortest paths (brief, section 4.1)."""
from __future__ import annotations

import heapq
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

# Brief 4.1: design speeds by surface, km/h.
SPEED_KMH = {"asphalt": 60.0, "gravel": 40.0, "dirt": 30.0, "offroad": 15.0}

# Accepted spellings of surface values (jury graphs may use Russian or English).
SURFACE_ALIASES = {
    "asphalt": "asphalt", "paved": "asphalt", "асфальт": "asphalt", "асфальтовое": "asphalt",
    "gravel": "gravel", "grader": "gravel", "graded": "gravel", "грейдер": "gravel", "compacted": "gravel",
    "dirt": "dirt", "ground": "dirt", "unpaved": "dirt", "грунт": "dirt", "грунтовка": "dirt", "track": "dirt",
    "offroad": "offroad", "off-road": "offroad", "off_road": "offroad", "бездорожье": "offroad", "none": "offroad",
}

FLAG_NAMES = ("offroad", "requires_4wd", "no_coverage", "sor", "open_terrain", "restricted")

EPS = 1e-9


def haversine_km(a, b) -> float:
    """Great-circle distance between two [lon, lat] points in km."""
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def line_length_km(coords) -> float:
    return sum(haversine_km(coords[i], coords[i + 1]) for i in range(len(coords) - 1))


def as_bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "да", "y", "t")
    return bool(v)


@dataclass
class Edge:
    id: str
    src: str
    dst: str
    length_km: float
    surface: str
    flags: dict
    props: dict = field(default_factory=dict)
    coords: list | None = None

    @property
    def speed_kmh(self) -> float:
        return SPEED_KMH[self.surface]

    @property
    def drive_min(self) -> float:
        # Brief 4.2: minutes = 60 * km / speed
        return 60.0 * self.length_km / self.speed_kmh

    @property
    def offroad(self) -> bool:
        return self.flags["offroad"] or self.surface == "offroad"

    def f(self, name: str) -> bool:
        return bool(self.flags.get(name))


class GraphError(ValueError):
    pass


class Graph:
    def __init__(self):
        self.edges: dict[str, Edge] = {}
        self.out: dict[str, list[Edge]] = {}
        self.nodes: dict[str, dict] = {}  # node id -> properties (coords, name, type, place_id)

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, path: str | Path) -> "Graph":
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return cls.from_geojson(data)

    @classmethod
    def from_geojson(cls, data: dict) -> "Graph":
        g = cls()
        feats = data.get("features", []) if isinstance(data, dict) else data
        line_feats = []
        for ft in feats:
            geom = ft.get("geometry") or {}
            props = dict(ft.get("properties") or {})
            gtype = geom.get("type")
            if gtype == "Point" or props.get("kind") == "node":
                nid = str(props.get("id") or props.get("node") or ft.get("id"))
                node = g.nodes.setdefault(nid, {})
                node.update(props)
                if geom.get("coordinates"):
                    node["coordinates"] = geom["coordinates"]
            elif gtype in ("LineString", "MultiLineString") or "from" in props or "src" in props:
                line_feats.append(ft)
        for ft in line_feats:
            g._add_edge_feature(ft)
        return g

    def _add_edge_feature(self, ft: dict):
        props = dict(ft.get("properties") or {})
        geom = ft.get("geometry") or {}
        eid = props.get("id", ft.get("id"))
        if eid is None:
            raise GraphError("edge without id")
        eid = str(eid)
        src = props.get("from", props.get("src", props.get("start", props.get("u"))))
        dst = props.get("to", props.get("dst", props.get("end", props.get("v"))))
        if src is None or dst is None:
            raise GraphError(f"edge {eid}: missing from/to")
        src, dst = str(src), str(dst)
        coords = geom.get("coordinates")
        if geom.get("type") == "MultiLineString" and coords:
            coords = [p for part in coords for p in part]
        length = props.get("length_km", props.get("length", props.get("km")))
        if length is None:
            if not coords or len(coords) < 2:
                raise GraphError(f"edge {eid}: no length_km and no geometry")
            length = line_length_km(coords)
        length = float(length)
        surf_raw = str(props.get("surface", props.get("coverage_type", "dirt"))).strip().lower()
        surface = SURFACE_ALIASES.get(surf_raw)
        if surface is None:
            raise GraphError(f"edge {eid}: unknown surface '{surf_raw}'")
        flags = {k: as_bool(props.get(k, False)) for k in FLAG_NAMES}
        if surface == "offroad":
            flags["offroad"] = True
        if eid in self.edges:
            raise GraphError(f"duplicate edge id {eid}")
        e = Edge(eid, src, dst, length, surface, flags, props, coords)
        self.edges[eid] = e
        self.out.setdefault(src, []).append(e)
        for n, c in ((src, coords[0] if coords else None), (dst, coords[-1] if coords else None)):
            node = self.nodes.setdefault(n, {"id": n})
            if c is not None and "coordinates" not in node:
                node["coordinates"] = c
        if props.get("bidirectional") in (True, "true", "yes"):
            # convenience for team data: emit reverse edge with suffix ":r"
            rev = dict(ft)
            rp = dict(props)
            rp.update({"id": f"{eid}:r", "from": dst, "to": src, "bidirectional": False})
            rev["properties"] = rp
            if coords:
                rev["geometry"] = {"type": "LineString", "coordinates": list(reversed(coords))}
            self._add_edge_feature(rev)

    # ------------------------------------------------------------------ routing
    def shortest_path(self, src: str, dst: str, avoid=frozenset()) -> list[Edge]:
        """Shortest directed path by length; ties broken by the lexicographically
        smallest sequence of edge IDs (brief 4.1). Edges in `avoid` are skipped (safe alternative only)."""
        if src not in self.nodes and src not in self.out:
            raise GraphError(f"unknown node {src}")
        if dst not in self.nodes:
            raise GraphError(f"unknown node {dst}")
        if src == dst:
            return []
        # Lengths are compared after rounding to 1e-9 km to make float ties exact.
        best: dict[str, tuple] = {src: (0.0, ())}
        heap = [(0.0, (), src)]
        while heap:
            d, path, u = heapq.heappop(heap)
            cur = best.get(u)
            if cur is None or (round(d, 9), path) != (round(cur[0], 9), cur[1]):
                continue
            if u == dst:
                break
            for e in self.out.get(u, ()):
                if e.id in avoid:
                    continue
                nd = d + e.length_km
                npath = path + (e.id,)
                old = best.get(e.dst)
                if old is None or (round(nd, 9), npath) < (round(old[0], 9), old[1]):
                    best[e.dst] = (nd, npath)
                    heapq.heappush(heap, (round(nd, 9), npath, e.dst))
        if dst not in best:
            raise GraphError(f"no path {src} -> {dst}")
        return [self.edges[i] for i in best[dst][1]]

    def distances_from(self, src: str):
        """Dijkstra from src over all nodes: {node: (km, minutes, edge_ids)} with the same tie-break."""
        best: dict[str, tuple] = {src: (0.0, ())}
        heap = [(0.0, (), src)]
        done = set()
        while heap:
            d, path, u = heapq.heappop(heap)
            if u in done:
                continue
            if (round(d, 9), path) != (round(best[u][0], 9), best[u][1]):
                continue
            done.add(u)
            for e in self.out.get(u, ()):
                nd = d + e.length_km
                npath = path + (e.id,)
                old = best.get(e.dst)
                if old is None or (round(nd, 9), npath) < (round(old[0], 9), old[1]):
                    best[e.dst] = (nd, npath)
                    heapq.heappush(heap, (round(nd, 9), npath, e.dst))
        out = {}
        for n, (d, p) in best.items():
            out[n] = (d, sum(self.edges[i].drive_min for i in p), list(p))
        return out

    def node_coords(self, nid: str):
        n = self.nodes.get(nid) or {}
        return n.get("coordinates")
