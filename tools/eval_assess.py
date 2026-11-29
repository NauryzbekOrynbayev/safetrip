"""Metrics of `safetrip assess` against gold labels (brief section 10 style).

usage: python tools/eval_assess.py --pred assess_val.jsonl --gold data/labels/assess_gold_val.jsonl [--json out.json]
Levels: macro-F1 over red/yellow/green. Factors: micro-F1 over (trip_id, code, segment, day).
Mitigations: micro-F1 over (trip_id, code, param). Red: recall and false-positive rate."""
import argparse
import json


def f1(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return (2 * p * r / (p + r) if p + r else 0.0), p, r


def norm_param(v):
    if v is None or v == "":
        return None
    try:
        x = float(v)
        return int(x) if x == int(x) else round(x, 1)
    except (TypeError, ValueError):
        return str(v)


def evaluate(pred, gold):
    P = {r["trip_id"]: r for r in pred}
    out = {"n": len(gold)}
    levels = ["red", "yellow", "green"]
    per = {}
    for lv in levels:
        tp = sum(1 for g in gold if g["risk"] == lv and P.get(g["trip_id"], {}).get("risk") == lv)
        fp = sum(1 for g in gold if g["risk"] != lv and P.get(g["trip_id"], {}).get("risk") == lv)
        fn = sum(1 for g in gold if g["risk"] == lv and P.get(g["trip_id"], {}).get("risk") != lv)
        per[lv] = f1(tp, fp, fn)[0]
    out["level_macro_f1"] = round(sum(per.values()) / 3, 4)
    out["level_f1"] = {k: round(v, 4) for k, v in per.items()}
    out["level_accuracy"] = round(sum(1 for g in gold if P.get(g["trip_id"], {}).get("risk") == g["risk"]) / len(gold), 4)
    pos = [g for g in gold if g["risk"] == "red"]
    neg = [g for g in gold if g["risk"] != "red"]
    out["red_recall"] = round(sum(1 for g in pos if P.get(g["trip_id"], {}).get("risk") == "red") / max(len(pos), 1), 4)
    out["red_fpr"] = round(sum(1 for g in neg if P.get(g["trip_id"], {}).get("risk") == "red") / max(len(neg), 1), 4)
    G = {(g["trip_id"], c, str(s), int(d)) for g in gold for c, s, d in g["factors"]}
    Q = {(r["trip_id"], f["code"], str(f["segment"]), int(f["day"])) for r in pred for f in r.get("factors", [])}
    Q = {q for q in Q if q[0] in {g["trip_id"] for g in gold}}
    fv, p, r = f1(len(G & Q), len(Q - G), len(G - Q))
    out["factor_micro_f1"], out["factor_precision"], out["factor_recall"] = round(fv, 4), round(p, 4), round(r, 4)
    out["factor_errors"] = {"missed": sorted(G - Q)[:20], "extra": sorted(Q - G)[:20]}
    GM = {(g["trip_id"], c, norm_param(pv)) for g in gold for c, pv in g["mitigations"]}
    QM = {(r["trip_id"], m["code"], norm_param(m.get("param"))) for r in pred for m in r.get("mitigations", [])
          if r["trip_id"] in {g["trip_id"] for g in gold}}
    mv, p, r = f1(len(GM & QM), len(QM - GM), len(GM - QM))
    out["mitigation_micro_f1"], out["mitigation_precision"], out["mitigation_recall"] = round(mv, 4), round(p, 4), round(r, 4)
    out["mitigation_errors"] = {"missed": sorted(GM - QM, key=str)[:20], "extra": sorted(QM - GM, key=str)[:20]}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred", required=True)
    ap.add_argument("--gold", required=True)
    ap.add_argument("--json")
    a = ap.parse_args()
    pred = [json.loads(l) for l in open(a.pred, encoding="utf-8") if l.strip()]
    gold = [json.loads(l) for l in open(a.gold, encoding="utf-8") if l.strip()]
    res = evaluate(pred, gold)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=list))
    if a.json:
        open(a.json, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1, default=list))


if __name__ == "__main__":
    main()
