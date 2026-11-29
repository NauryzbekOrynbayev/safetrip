"""Build the static preview of the UI (dist/preview): the same web/index.html + web/app.js, with every answer the
preview can show precomputed by the real server code (assessment, assistant with the local models, citations, SOS
rules ported to JS). Nothing in the preview is written by hand: change a preset or a question and rebuild.

usage: SAFETRIP_STATE=/tmp/st python tools/build_preview.py [--out dist/preview]"""
import argparse
import itertools
import json
import subprocess
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from safetrip.server import App  # noqa: E402

PRESETS = ["T-021", "T-026", "T-033", "T-050", "T-001", "T-038", "T-043", "T-011"]
START = "T-021"
VARIANTS = {"temp": ["o", 42], "gust": ["o", 18], "rain": ["o", 0, 10]}
DRIVES, VEHICLES = ["4WD", "2WD"], [1, 2]
CALC_PARTS = ["route", "fuel", "no_coverage", "water", "sunset", "factors"]


def sugg_lists():
    js = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
    found = re.findall(r"\n\s+sugg: (\[.*?\]),\n", js)
    assert len(found) == 3, "expected sugg lists for ru, kk, en"
    return dict(zip(("ru", "kk", "en"), (json.loads(x) for x in found)))


def normq(s):
    return re.sub(r"[^\w]+", " ", s.lower().replace("ё", "е").replace("_", " ")).strip()


def variant_trip(base, drive, vehicles, pv):
    tr = json.loads(json.dumps(base))
    tr["vehicle"]["drive"] = drive
    tr["vehicles"] = vehicles
    for k, key in (("temp", "temp_c"), ("gust", "gust_m_s"), ("rain", "rain_72h_mm")):
        if pv[k] != "o":
            tr["weather"].pop("days", None)
            for d in tr["days"]:
                d.pop("weather", None)
            tr["weather"][key] = pv[k]
    return tr


def slim(c):
    """The UI lists factors of a stored calculation by code, place and day; edge lists stay in the full app."""
    if isinstance(c, dict) and c.get("kind") == "calc" and c.get("part") == "factors" and isinstance(c.get("record"), dict):
        c = json.loads(json.dumps(c))
        for f in c["record"].get("factors", []):
            f["evidence"] = {k: v for k, v in (f.get("evidence") or {}).items() if k not in ("edges", "rules")}
        c["record"].pop("mitigations", None)
    return c


def vkey(tid, drive, vehicles, pv):
    return "|".join(map(str, [tid, drive, vehicles, pv["temp"], pv["rain"], pv["gust"]]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dist" / "preview"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    app = App()
    t0 = time.time()
    while app.asst is None and not app.asst_error:
        time.sleep(0.2)
    if app.asst is None:
        sys.exit(f"assistant failed to load: {app.asst_error}")
    print(f"assistant ready in {time.time() - t0:.1f}s; dense={app.asst.index.dense is not None}")
    originals = json.loads(json.dumps({t: app.presets[t] for t in PRESETS}))
    boot = json.loads(json.dumps(app.bootstrap()))
    boot["trips"] = [t for t in boot["trips"] if t["id"] in PRESETS]
    sugg = sugg_lists()
    results, rindex, answers, aindex = [], {}, [], {}
    akeys, qkeys, cites = {}, {}, {}

    cvals, cindex = [], {}

    def keep(lst, idx, obj):
        s = json.dumps({k: v for k, v in obj.items() if k != "seconds"}, ensure_ascii=False, sort_keys=True)
        if s not in idx:
            idx[s] = len(lst)
            lst.append(obj)
        return idx[s]

    for pid, rec in app.kb.items():  # map cards: every place description
        if "description" in (rec.get("fields") or {}):
            cites[f"kb:place:{pid}#description"] = keep(cvals, cindex, app.cite(f"kb:place:{pid}#description"))
    n_ask = 0
    for tid in PRESETS:
        base = originals[tid]
        d0 = base["days"][0]
        ctx = {"trip_id": tid, "node": d0["nodes"][0], "target": d0["nodes"][-1], "now": d0["start_at"],
               "fuel_fraction": (base.get("vehicle") or {}).get("fuel_fraction")}
        base_ans, risky = {}, set()
        combos = list(itertools.product(DRIVES, VEHICLES, VARIANTS["temp"], VARIANTS["gust"], VARIANTS["rain"]))
        base_combo = (str(base["vehicle"]["drive"]).upper(), base.get("vehicles") or 1, "o", "o", "o")
        combos.sort(key=lambda c: c != base_combo)  # the scenario as given goes first
        for drive, veh, temp, gust, rain in combos:
            pv = {"temp": temp, "gust": gust, "rain": rain}
            tr = variant_trip(base, drive, veh, pv)
            key = vkey(tid, drive, veh, pv)
            res = app.assess(tr)
            akeys[key] = keep(results, rindex, res)
            for part in CALC_PARTS:
                c = app.cite(f"calc:{tid}#{part}")
                if "error" not in c:
                    cites[f"{key}::calc:{tid}#{part}"] = keep(cvals, cindex, slim(c))
            for f in res["factors"]:
                for ref in f.get("citations") or []:
                    cites.setdefault(ref, keep(cvals, cindex, app.cite(ref)))
            for lang, qs in sugg.items():
                for q in qs:
                    nq = normq(q)
                    if base_ans and nq not in risky:
                        qkeys[f"{key}|{nq}"] = base_ans[nq]
                        continue
                    ans = app.ask({"question": q, "context": ctx})
                    ans["records"] = {r: slim(v) for r, v in (ans.get("records") or {}).items()}
                    n_ask += 1
                    idx = keep(answers, aindex, ans)
                    qkeys[f"{key}|{nq}"] = idx
                    if ans.get("intent") in ("trip_risk", "fuel_range"):
                        risky.add(nq)
            if not base_ans:
                base_ans = {k.split("|", 6)[-1]: v for k, v in qkeys.items() if k.startswith(key + "|")}
        print(f"{tid}: {len(combos)} variants, results so far {len(results)}, answers {len(answers)}, asks {n_ask}, {time.time() - t0:.0f}s")
    data = {"start": START, "boot": boot, "trips": originals,
            "base": {t: originals[t].get("weather") or {} for t in PRESETS}, "variants": VARIANTS, "sugg": sugg,
            "results": results, "akeys": akeys, "answers": answers, "qkeys": qkeys, "cites": cites, "cvals": cvals,
            "built": time.strftime("%Y-%m-%d %H:%M")}
    (out / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "app.js").write_text((ROOT / "web" / "app.js").read_text(encoding="utf-8"), encoding="utf-8")
    # a route the user builds in the preview is assessed in the browser by the JS port of assess.py
    (out / "assess_local.js").write_text((ROOT / "web" / "assess_local.js").read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "tools" / "export_engine.py"), str(out / "engine.json")], check=True)
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    head = re.search(r"<head>(.*?)</head>", html, re.S).group(1)
    body = re.search(r"<body>(.*?)</body>", html, re.S).group(1)
    head = re.sub(r'<meta (charset|name="viewport"|name="color-scheme"|name="theme-color")[^>]*>\s*', "", head)
    head = head.replace("<title>SafeTrip Mangystau</title>", '<title>SafeTrip Mangystau</title>\n<meta name="claude:viewport-fit-sides" content="cover">')
    loader = ('<script>\nfetch("data.json").then(function (r) { return r.json(); }).then(function (d) {\n'
              '  window.SAFETRIP_STATIC = d; var s = document.createElement("script"); s.src = "app.js"; document.body.appendChild(s);\n'
              '}).catch(function (e) { var p = document.createElement("p"); p.style.cssText = "position:fixed;inset:auto 16px 16px;padding:12px;background:#fff;border-radius:12px";'
              ' p.textContent = "Preview data failed to load: " + e; document.body.appendChild(p); });\n</script>')
    body = body.replace('<script src="/static/app.js"></script>', loader)
    (out / "index.html").write_text(head.strip() + "\n" + body.strip() + "\n", encoding="utf-8")
    for p in sorted(out.iterdir()):
        print(p, p.stat().st_size)


if __name__ == "__main__":
    main()
