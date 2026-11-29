"""Build data/geo/*.geojson from the compact OSM extracts in data/raw/.

Inputs (all derived from OpenStreetMap, Overpass mirror maps.mail.ru, timestamp_osm_base 2026-11-28T11:29Z, ODbL 1.0):
  osm_poi_selected.tsv  curated POIs (anchors of the road graph)
  osm_junctions.txt     junction nodes  "J12 lon lat"
  osm_edges.txt         road pieces     "a|b|km|<surface letter><4wd 0/1><confidence t/k/h>|ref|osm_way|geometry"
                        geometry: first point lon*1000 lat*1000, then deltas in the same unit
  osm_areas.txt         wetland / protected / military polygons, 1e-3 deg delta encoding
  osm_cliffs.txt        natural=cliff ways within 1.5 km of tourist sites, 1e-4 deg delta encoding

Outputs:
  roads.geojson      nodes (Point, kind=node) + directed edges (LineString, both directions)
  sor.geojson        salt flats (sor) used for the sor flag
  coverage.geojson   estimated mobile coverage circles (no open operator data exists; see properties.method)
  cliffs.geojson     cliff lines for cliff_camp
  restricted.geojson protected areas and military land; restricted=true where entry needs a permit
"""
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
GEO = ROOT / "data" / "geo"
OSM_SOURCE = {"name": "OpenStreetMap", "date": "2026-11-28", "license": "ODbL 1.0",
              "url": "https://www.openstreetmap.org/copyright"}

SURF = {"A": "asphalt", "G": "gravel", "D": "dirt", "O": "offroad"}
CONF = {"t": "osm_surface_tag", "k": "osm_tracktype", "h": "inferred_from_highway_class"}

# Estimated coverage radius (km) by settlement size. Kazakhstan has no open coverage dataset, so this is a
# documented model, marked as such in every edge (coverage_method) and in coverage.geojson.
def coverage_radius(kind, pop):
    if kind == "city":
        return 25.0
    if kind == "town" or (pop or 0) >= 10000:
        return 15.0
    if (pop or 0) >= 1000:
        return 8.0
    return 5.0


def hav(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def decode(s, scale):
    pts = []
    for i, p in enumerate(s.split(",")):
        x, y = (int(v) for v in p.split())
        if i == 0:
            cx, cy = x, y
        else:
            cx, cy = cx + x, cy + y
        pts.append([cx / scale, cy / scale])
    return pts


def pip(pt, ring):
    c = False
    j = len(ring) - 1
    for i in range(len(ring)):
        a, b = ring[i], ring[j]
        if (a[1] > pt[1]) != (b[1] > pt[1]) and pt[0] < (b[0] - a[0]) * (pt[1] - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
        j = i
    return c


def densify(coords, step_km=0.5):
    out = [coords[0]]
    for a, b in zip(coords, coords[1:]):
        n = max(1, int(hav(a, b) / step_km))
        for k in range(1, n + 1):
            out.append([a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n])
    return out


def circle(c, r_km, n=32):
    pts = []
    for k in range(n + 1):
        t = 2 * math.pi * k / n
        dlat = r_km / 110.574 * math.sin(t)
        dlon = r_km / (111.320 * math.cos(math.radians(c[1]))) * math.cos(t)
        pts.append([round(c[0] + dlon, 5), round(c[1] + dlat, 5)])
    return pts


def main():
    pois = {}
    for r in csv.DictReader(open(RAW / "osm_poi_selected.tsv", encoding="utf-8"), delimiter="\t"):
        extra = dict(p.split("=", 1) for p in (r["extra"] or "").split(";") if "=" in p)
        pois[r["id"]] = {"coords": [float(r["lon"]), float(r["lat"])], "kind": r["kind"], "name_ru": r["name_ru"],
                         "name_kk": r["name_kk"], "name_en": r["name_en"], "osm": r["osm"],
                         "pop": int(extra["population"]) if extra.get("population", "").isdigit() else None}
    junc = {}
    for tok in (RAW / "osm_junctions.txt").read_text(encoding="utf-8").replace(";", "\n").split("\n"):
        tok = tok.strip()
        if tok:
            n, lon, lat = tok.split()
            junc[n] = [float(lon), float(lat)]

    # ---------------- areas
    sor_polys, restricted_feats, sor_feats = [], [], []
    for line in (RAW / "osm_areas.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        kind, oid, name, pclass, geom = line.split("|", 4)
        rings = [decode(g, 1000) for g in geom.split("#")]
        rings = [r + [r[0]] if r[0] != r[-1] else r for r in rings if len(r) >= 3]
        if not rings:
            continue
        osm_url = f"https://www.openstreetmap.org/{'way' if oid[0] == 'w' else 'relation'}/{oid[1:]}"
        props = {"id": oid, "name": name or None, "osm_url": osm_url, "date": OSM_SOURCE["date"], "license": OSM_SOURCE["license"]}
        if kind.startswith("wet:"):
            # Desert wetlands in Mangystau are salt flats (sor); OSM tags them natural=wetland (+wetland=saltmarsh).
            props.update({"kind": "sor", "osm_tag": "natural=wetland" + (f", wetland={kind[4:]}" if kind[4:] else "")})
            sor_polys.append((oid, rings))
            sor_feats.append({"type": "Feature", "properties": props, "geometry": {"type": "Polygon", "coordinates": rings}})
        else:
            is_mil = kind == "mil"
            # A state nature reserve (zapovednik, "заповедник") admits visitors only with a permit
            # (Law of RK "On specially protected natural areas"); military land is closed.
            strict = is_mil or "заповедник" in name.lower()
            props.update({"kind": "military" if is_mil else "protected_area", "protect_class": pclass or None,
                          "restricted": strict, "permit_required": strict and not is_mil})
            restricted_feats.append({"type": "Feature", "properties": props, "geometry": {"type": "Polygon", "coordinates": rings}})
    # Tuzbair is itself a sor (OSM info board "сор Тұзбайыр", node 11824218491): 1.5 km buffer around the POI.
    tuz = pois["tuzbair"]["coords"]
    tuz_ring = circle(tuz, 1.5)
    sor_polys.append(("tuzbair-buffer", [tuz_ring]))
    sor_feats.append({"type": "Feature", "properties": {"id": "tuzbair-buffer", "kind": "sor", "name": "сор Тұзбайыр",
                                                        "method": "1.5 km buffer around OSM info board 'сор Тұзбайыр'",
                                                        "osm_url": "https://www.openstreetmap.org/node/11824218491",
                                                        "date": OSM_SOURCE["date"], "license": "ODbL 1.0"},
                      "geometry": {"type": "Polygon", "coordinates": [tuz_ring]}})
    strict_polys = [(f["properties"]["id"], f["geometry"]["coordinates"], f["properties"]) for f in restricted_feats
                    if f["properties"]["restricted"]]

    # ---------------- coverage model
    cov_sites = [(pid, p["coords"], coverage_radius(p["kind"], p["pop"])) for pid, p in pois.items()
                 if p["kind"] in ("city", "town", "village")]
    settle_sites = [(pid, p["coords"], 5.0 if p["kind"] in ("city", "town") else 2.0) for pid, p in pois.items()
                    if p["kind"] in ("city", "town", "village")]

    def covered(pt):
        return any(hav(pt, c) <= r for _, c, r in cov_sites)

    def in_settlement(pt):
        return any(hav(pt, c) <= r for _, c, r in settle_sites)

    # ---------------- graph
    lines = [l.split("|") for l in (RAW / "osm_edges.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    used = set()
    edges = []
    for n, (a, b, km, cls, ref, way, geom) in enumerate(lines, 1):
        coords = decode(geom, 1000)
        ca = pois[a]["coords"] if a in pois else junc[a]
        cb = pois[b]["coords"] if b in pois else junc[b]
        coords = [ca] + coords[1:-1] + [cb] if len(coords) > 2 else [ca, cb]
        surface = SURF[cls[0]]
        dense = densify(coords)
        unc = sum(1 for p in dense if not covered(p)) / len(dense)
        sor_frac = sum(1 for p in dense if any(any(pip(p, r) for r in rings) for _, rings in sor_polys)) / len(dense)
        zone = None
        for zid, rings, zp in strict_polys:
            if any(any(pip(p, r) for r in rings) for p in dense):
                zone = zp
                break
        settled = sum(1 for p in dense if in_settlement(p)) / len(dense)
        props = {
            "kind": "edge", "length_km": float(km), "surface": surface,
            "offroad": surface == "offroad", "requires_4wd": cls[1] == "1",
            "no_coverage": unc > 0.5, "sor": sor_frac > 0, "open_terrain": settled < 0.5,
            "restricted": zone is not None,
            "ref": ref or None, "osm_way": int(way), "surface_source": CONF[cls[2]],
            "confidence": "high" if cls[2] in "tk" else "medium",
            "coverage_method": "estimate: radius around settlements by population (no open operator data)",
            "coverage_uncovered_share": round(unc, 2), "sor_share": round(sor_frac, 2),
        }
        if zone:
            props.update({"zone": zone["id"], "zone_name": zone["name"], "permit_required": zone["permit_required"]})
        used.update((a, b))
        edges.append((f"e{n:03d}", a, b, props, coords))

    feats = []
    for nid in sorted(used):
        if nid in pois:
            p = pois[nid]
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": p["coords"]},
                          "properties": {"kind": "node", "id": nid, "place_id": nid, "name": p["name_ru"],
                                         "name_kk": p["name_kk"], "name_en": p["name_en"], "type": p["kind"],
                                         "osm": p["osm"], **({"sacred": True} if p["kind"] == "sacred" else {})}})
        else:
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": junc[nid]},
                          "properties": {"kind": "node", "id": nid, "type": "junction"}})
    for eid, a, b, props, coords in edges:
        for suffix, s, d, c in (("f", a, b, coords), ("r", b, a, list(reversed(coords)))):
            p = dict(props, id=f"{eid}{suffix}", **{"from": s, "to": d})
            feats.append({"type": "Feature", "properties": p,
                          "geometry": {"type": "LineString", "coordinates": [[round(x, 5), round(y, 5)] for x, y in c]}})
    GEO.mkdir(parents=True, exist_ok=True)
    meta = {"source": OSM_SOURCE, "generated_by": "tools/build_graph.py"}
    dump = lambda name, fs, **kw: (GEO / name).write_text(
        json.dumps({"type": "FeatureCollection", "metadata": {**meta, **kw}, "features": fs}, ensure_ascii=False),
        encoding="utf-8")
    dump("roads.geojson", feats, speeds_kmh={"asphalt": 60, "gravel": 40, "dirt": 30, "offroad": 15})
    dump("sor.geojson", sor_feats)
    dump("restricted.geojson", restricted_feats)
    dump("coverage.geojson", [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [circle(c, r)]},
                               "properties": {"site": pid, "radius_km": r, "method": "estimate by settlement size"}}
                              for pid, c, r in cov_sites],
         note="Estimated coverage. Operators do not publish open coverage maps; radii: city 25 km, town/>=10k 15 km, "
              ">=1k 8 km, smaller 5 km.")
    cl = []
    for line in (RAW / "osm_cliffs.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            oid, g = line.split("|", 1)
            pts = decode(g, 10000)
            if len(pts) >= 2:
                cl.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": pts},
                           "properties": {"id": oid, "kind": "cliff", "osm_url": f"https://www.openstreetmap.org/way/{oid[1:]}"}})
    dump("cliffs.geojson", cl, note="natural=cliff within 1.5 km of tourist sites, simplified to ~10 m")
    n_e = len(edges)
    stats = {k: sum(1 for e in edges if e[3][k]) for k in ("offroad", "requires_4wd", "no_coverage", "sor", "open_terrain", "restricted")}
    print(f"nodes {len(used)}, undirected pieces {n_e} (directed {2 * n_e}), flags {stats}, sor polys {len(sor_feats)}, "
          f"restricted {len(restricted_feats)}, cliffs {len(cl)}", file=sys.stderr)


if __name__ == "__main__":
    main()
