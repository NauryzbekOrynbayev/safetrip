"""Build the offline base map (land / sea and state borders) for the UI from Natural Earth 1:10m.

Source: Natural Earth 1:10m land and admin-0 countries (public domain), as TopoJSON from the npm package
world-atlas@2.0.2 (ISC). Preparation step only: the app reads data/geo/basemap.geojson offline.

usage: python tools/build_basemap.py path/to/world-atlas/package"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BBOX = (49.0, 40.0, 58.0, 47.5)  # lon0, lat0, lon1, lat1 — Mangystau with margin


def decode_arcs(topo):
    tr = topo.get("transform")
    out = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for p in arc:
            if tr:
                x += p[0]; y += p[1]
                pts.append([x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]])
            else:
                pts.append(p[:2])
        out.append(pts)
    return out


def ring(arcs, idx):
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts


def geoms(topo, obj):
    arcs = decode_arcs(topo)
    o = topo["objects"][obj]
    for g in (o["geometries"] if o["type"] == "GeometryCollection" else [o]):
        if g["type"] == "Polygon":
            yield g, [[ring(arcs, r) for r in g["arcs"]]]
        elif g["type"] == "MultiPolygon":
            yield g, [[ring(arcs, r) for r in poly] for poly in g["arcs"]]


def clip(pts, b):
    """Sutherland-Hodgman clip of one ring to the bbox rectangle."""
    def edge(pts, inside, inter):
        out = []
        for i, cur in enumerate(pts):
            prev = pts[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(inter(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(inter(prev, cur))
        return out

    def ix(x):
        return lambda p, q: [x, p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0])]

    def iy(y):
        return lambda p, q: [p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1]), y]
    x0, y0, x1, y1 = b
    for inside, inter in ((lambda p: p[0] >= x0, ix(x0)), (lambda p: p[0] <= x1, ix(x1)),
                          (lambda p: p[1] >= y0, iy(y0)), (lambda p: p[1] <= y1, iy(y1))):
        if not pts:
            break
        pts = edge(pts, inside, inter)
    return pts


def simplify(pts, eps):
    if len(pts) < 4:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]; bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        L = (dx * dx + dy * dy) or 1e-18
        best, bi = -1, None
        for i in range(a + 1, b):
            px, py = pts[i]
            t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
            d = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if d > best:
                best, bi = d, i
        if bi is not None and best > eps * eps:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def rnd(pts):
    out = []
    for x, y in pts:
        p = [round(x, 4), round(y, 4)]
        if not out or out[-1] != p:
            out.append(p)
    return out


def main():
    pkg = Path(sys.argv[1])
    feats = []
    land = json.loads((pkg / "land-10m.json").read_text())
    for _, polys in geoms(land, "land"):
        for poly in polys:
            rings = [rnd(simplify(clip(r, BBOX), 0.003)) for r in poly]
            rings = [r for r in rings if len(r) >= 4]
            if rings and len(rings[0]) >= 4:
                feats.append({"type": "Feature", "properties": {"kind": "land"},
                              "geometry": {"type": "Polygon", "coordinates": rings}})
    # state borders: shared arcs between Kazakhstan and its neighbours inside the bbox
    ctry = json.loads((pkg / "countries-10m.json").read_text())
    arcs = decode_arcs(ctry)
    owners = {}
    for g in ctry["objects"]["countries"]["geometries"]:
        name = (g.get("properties") or {}).get("name")
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
        for poly in polys:
            for r in poly:
                for i in r:
                    owners.setdefault(i if i >= 0 else ~i, set()).add(name)
    for i, names in owners.items():
        if len(names) == 2 and "Kazakhstan" in names:
            pts = [p for p in arcs[i] if BBOX[0] <= p[0] <= BBOX[2] and BBOX[1] <= p[1] <= BBOX[3]]
            if len(pts) >= 2:
                other = (names - {"Kazakhstan"}).pop()
                feats.append({"type": "Feature", "properties": {"kind": "border", "with": other},
                              "geometry": {"type": "LineString", "coordinates": rnd(simplify(pts, 0.002))}})
    out = {"type": "FeatureCollection",
           "source": {"name": "Natural Earth 1:10m (land, admin-0 countries) via world-atlas@2.0.2",
                      "license": "public domain (Natural Earth); world-atlas ISC", "url": "https://www.naturalearthdata.com/"},
           "features": feats}
    p = ROOT / "data" / "geo" / "basemap.geojson"
    p.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(p, len(feats), "features", p.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
