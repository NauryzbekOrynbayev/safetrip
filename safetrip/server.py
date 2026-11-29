"""Offline web UI and JSON API (standard library only; binds to localhost, never calls the internet).

GET  /                  the app (web/index.html)
GET  /api/bootstrap     places, trips, mitigations and compact map layers
GET  /api/trip?id=      one stored trip
POST /api/assess        {"trip": {...}}            -> assess result (also remembered for the assistant)
POST /api/ask           {"question", "lang", "context"} -> answer with citations
GET  /api/cite?ref=     kb:place:<id>#<field> | calc:<id>#<part> -> the record behind a citation
POST /api/sos           SOS fields -> 160-char Latin SMS, check-in time saved locally
GET  /api/health"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .assess import Cliffs, assess_trip, load_kb, load_mitigations
from .graph import Graph, GraphError


def clone(o):
    return json.loads(json.dumps(o))

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
GEO = ROOT / "data" / "geo"
STATE = Path(os.environ.get("SAFETRIP_STATE", ROOT / "state"))


class App:
    def __init__(self, graph_path=None):
        self.graph_path = Path(graph_path or GEO / "roads.geojson")
        self.graph = Graph.load(self.graph_path)
        self.cliffs = Cliffs.load(GEO / "cliffs.geojson")
        self.kb = load_kb(None)
        self.mit = load_mitigations(None)
        self.trips = {}
        for p in sorted((ROOT / "data" / "trips").glob("trips_*.jsonl")):
            if p.name == "trips_all.jsonl":
                continue
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    t = json.loads(line)
                    self.trips[t["trip_id"]] = t
        self.presets = clone(self.trips)  # stored scenarios as given; self.trips also holds what the UI assessed last
        self.results = {}
        self.asst = None
        self.asst_error = None
        self.lock = threading.Lock()
        self._boot = None
        threading.Thread(target=self._load_assistant, daemon=True).start()

    def _load_assistant(self):
        try:
            from .ask.engine import Assistant
            self.asst = Assistant(graph_path=self.graph_path)
        except Exception as exc:  # pragma: no cover
            self.asst_error = str(exc)

    # ------------------------------------------------------------------ data for the UI
    def bootstrap(self):
        if self._boot is None:
            g = json.loads(self.graph_path.read_text(encoding="utf-8"))
            edges, nodes = [], []
            for f in g["features"]:
                p = f["properties"]
                if p.get("kind") == "edge" and not p["id"].endswith("r"):  # one direction is enough to draw
                    flags = "".join(c for c, k in (("o", "offroad"), ("4", "requires_4wd"), ("n", "no_coverage"), ("s", "sor"),
                                                   ("t", "open_terrain"), ("r", "restricted")) if p.get(k))
                    edges.append([p["id"][:-1] if p["id"][-1] in "fr" else p["id"], p["surface"], flags,
                                  [[round(x, 4), round(y, 4)] for x, y in f["geometry"]["coordinates"]]])
                elif p.get("kind") == "node" and p.get("type") != "junction":
                    nodes.append(p["id"])
            places = []
            for pid, r in self.kb.items():
                if not r.get("coordinates"):
                    continue
                node = r.get("node") if r.get("node") in self.graph.nodes else (pid if pid in self.graph.nodes else None)
                places.append({"id": pid, "type": r.get("type"), "names": {l: (r.get("names") or {}).get(l, [pid])[0] for l in ("ru", "kk", "en")},
                               "c": [round(r["coordinates"][0], 5), round(r["coordinates"][1], 5)], "node": node,
                               "sacred": r.get("type") == "sacred_site", "fields": sorted((r.get("fields") or {}).keys())})
            layers = {}
            for name in ("basemap", "sor", "restricted", "coverage", "cliffs"):
                p = GEO / f"{name}.geojson"
                if p.exists():
                    layers[name] = json.loads(p.read_text(encoding="utf-8"))
            trips = []
            for t in self.presets.values():
                v, w = t.get("vehicle") or {}, t.get("weather") or {}
                try:
                    risk = assess_trip(clone(t), self.graph, self.cliffs)["risk"]
                except Exception:  # pragma: no cover
                    risk = None
                trips.append({"id": t["trip_id"], "title": t.get("title", t["trip_id"]), "days": len(t.get("days", [])),
                              "start": t["days"][0]["start_at"] if t.get("days") else None,
                              "end": t["days"][-1]["start_at"] if t.get("days") else None, "risk": risk,
                              "desc": {"drive": str(v.get("drive", "")).upper() or None, "vehicles": t.get("vehicles"),
                                       "temp": w.get("temp_c"), "rain": w.get("rain_72h_mm")}})
            mit = {k: {l: v.get(f"text_{l}") for l in ("ru", "kk", "en")} | {"factor": v.get("factor"), "param": v.get("param")}
                   for k, v in self.mit.items()}
            self._boot = {"edges": edges, "places": places, "layers": layers, "trips": trips, "mitigations": mit}
        return self._boot

    def assess(self, trip):
        res = assess_trip(trip, self.graph, self.cliffs)
        tid = str(trip.get("trip_id", ""))
        with self.lock:
            self.trips[tid] = trip
            self.results[tid] = res
        if self.asst is not None:
            self.asst.trips[tid] = trip
        try:
            STATE.mkdir(parents=True, exist_ok=True)
            with open(STATE / "trips_seen.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(trip, ensure_ascii=False) + "\n")
            cdir = STATE / "calc"
            cdir.mkdir(exist_ok=True)
            p = cdir / f"{tid}.json"
            cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
            cur.update(res.get("calc") or {})
            cur["factors"] = {"risk": res["risk"], "factors": res["factors"], "mitigations": res["mitigations"]}
            p.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
        return res

    def ask(self, body):
        for _ in range(300):
            if self.asst is not None or self.asst_error:
                break
            time.sleep(0.1)
        if self.asst is None:
            return {"error": "assistant not ready: " + str(self.asst_error)}
        q = {"qid": body.get("qid", "UI"), "question": body.get("question", ""), "context": body.get("context") or {}}
        if body.get("lang") in ("kk", "ru", "en"):
            q["lang"] = body["lang"]
        t0 = time.perf_counter()
        with self.lock:
            ans = self.asst.answer(q)
            ans["how"] = self.asst.last_debug.get("how")
        ans["seconds"] = round(time.perf_counter() - t0, 2)
        # snapshot of every record behind the answer: the assistant's own route/fuel calculations can differ from the
        # trip assessment stored under the same trip id, so the chat shows exactly what this answer was computed from
        recs = {}
        for ref in ans.get("citations") or []:
            rec = None
            if ref.startswith("calc:"):
                cid, _, part = ref[len("calc:"):].partition("#")
                p = STATE / "calc" / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', cid)}.json"
                try:
                    got = json.loads(p.read_text(encoding="utf-8")).get(part) if p.exists() else None
                except (OSError, ValueError):
                    got = None
                if got is not None:
                    rec = {"kind": "calc", "ref": ref, "id": cid, "part": part, "record": got}
            recs[ref] = rec or self.cite(ref)
        ans["records"] = recs
        return ans

    def cite(self, ref):
        if ref.startswith("kb:place:"):
            pid, _, field = ref[len("kb:place:"):].partition("#")
            rec = self.kb.get(pid)
            if rec is None:
                return {"error": f"no place {pid}"}
            f = (rec.get("fields") or {}).get(field)
            if f is None:
                return {"error": f"no field {field} in {pid}"}
            srcs = rec.get("sources") or []
            si = f.get("source")
            src = srcs[si] if isinstance(si, int) and 0 <= si < len(srcs) else (srcs[0] if srcs else None)
            return {"kind": "kb", "ref": ref, "place": pid, "names": rec.get("names"), "type": rec.get("type"),
                    "coordinates": rec.get("coordinates"), "field": field,
                    "text": {l: f.get(l) for l in ("ru", "kk", "en")}, "value": f.get("value"),
                    "lang_status": f.get("lang_status"), "source": src, "all_sources": srcs}
        if ref.startswith("calc:"):
            cid, _, part = ref[len("calc:"):].partition("#")
            rec = None
            res = self.results.get(cid)
            if res is not None:
                rec = (res.get("calc") or {}).get(part)
                if rec is None and part == "factors":
                    rec = {"risk": res["risk"], "factors": res["factors"], "mitigations": res["mitigations"]}
            if rec is None:
                p = STATE / "calc" / f"{cid}.json"
                if p.exists():
                    rec = json.loads(p.read_text(encoding="utf-8")).get(part)
            if rec is None:
                return {"error": f"no calculation record {ref}"}
            return {"kind": "calc", "ref": ref, "id": cid, "part": part, "record": rec}
        return {"error": "unknown citation format"}

    def sos(self, body):
        from .sos import build_sos
        return build_sos(lat=body.get("lat"), lon=body.get("lon"), people=body.get("people"), vehicle=body.get("vehicle"),
                         water_l=body.get("water_l"), text=body.get("text", ""), checkin=body.get("checkin"),
                         node=body.get("node"), graph=self.graph, lang=body.get("lang", "ru"))


def make_handler(app: App):
    class H(BaseHTTPRequestHandler):
        server_version = "SafeTrip/1.0"

        def log_message(self, fmt, *args):  # quiet
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            try:
                if u.path in ("/", "/index.html"):
                    return self._send(200, (WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
                if u.path.startswith("/static/"):
                    p = (WEB / u.path[len("/static/"):]).resolve()
                    if WEB.resolve() in p.parents and p.is_file():
                        return self._send(200, p.read_bytes(), mimetypes.guess_type(p.name)[0] or "application/octet-stream")
                    return self._send(404, {"error": "not found"})
                if u.path == "/api/bootstrap":
                    return self._send(200, app.bootstrap())
                if u.path == "/api/trip":
                    t = app.presets.get((qs.get("id") or [""])[0])
                    return self._send(200 if t else 404, t or {"error": "no such trip"})
                if u.path == "/api/cite":
                    r = app.cite((qs.get("ref") or [""])[0])
                    return self._send(404 if "error" in r else 200, r)
                if u.path == "/api/health":
                    return self._send(200, {"ok": True, "assistant": app.asst is not None, "error": app.asst_error,
                                            "dense": bool(app.asst and app.asst.index.dense is not None),
                                            "classifier": bool(app.asst and app.asst.clf is not None)})
                return self._send(404, {"error": "not found"})
            except Exception as exc:  # pragma: no cover
                return self._send(500, {"error": str(exc)})

        def do_POST(self):
            u = urlparse(self.path)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except json.JSONDecodeError:
                return self._send(400, {"error": "invalid JSON"})
            try:
                if u.path == "/api/assess":
                    return self._send(200, app.assess(body.get("trip") or body))
                if u.path == "/api/ask":
                    return self._send(200, app.ask(body))
                if u.path == "/api/sos":
                    return self._send(200, app.sos(body))
                return self._send(404, {"error": "not found"})
            except GraphError as exc:
                return self._send(400, {"error": str(exc)})
            except Exception as exc:  # pragma: no cover
                return self._send(500, {"error": f"{type(exc).__name__}: {exc}"})
    return H


def serve(host="127.0.0.1", port=8080, graph=None):
    app = App(graph)
    srv = ThreadingHTTPServer((host, port), make_handler(app))
    print(f"SafeTrip UI: http://{host}:{port}/  (offline, Ctrl+C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
