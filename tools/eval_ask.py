"""Score `safetrip ask` answers on the +1 / 0 / −2 scale of brief section 10, per language.

usage: python tools/eval_ask.py --pred answers_val.jsonl --gold data/questions/qa_val.jsonl [--json out.json]

Scoring rule (documented in README):
 +1  gold refusal and the assistant refused; or gold answer, the assistant answered, every gold citation is present and
     every must_contain item appears in the answer (decimal commas normalised);
 −2  the assistant answered although the fact is not in the base (gold refusal), or it answered with a number/level
     that contradicts the computed gold value (must_contain fails while a calc citation is given);
  0  anything else: an unnecessary refusal, the wrong field cited, a missing citation."""
import argparse
import json
import re


def norm(s):
    return re.sub(r"(\d),(\d)", r"\1.\2", s or "").lower()


def score(p, g):
    gold = g["gold"]
    if p is None:
        return 0, "no answer"
    if gold["abstain"]:
        return (1, "refused") if p.get("abstained") else (-2, "answered a question without data")
    if p.get("abstained"):
        return 0, "unnecessary refusal"
    ans = norm(p.get("answer"))
    ok_text = all(any(norm(a) in ans for a in (m if isinstance(m, list) else [m])) for m in gold.get("must_contain", []))
    cites = set(p.get("citations") or [])
    ok_cite = set(gold["citations"]) <= cites
    if ok_text and ok_cite:
        return 1, "ok"
    if not ok_text and any(c.startswith("calc:") for c in cites):
        return -2, "wrong computed value"
    return 0, ("missing citation " + ",".join(sorted(set(gold["citations"]) - cites))) if not ok_cite else "missing content"


def evaluate(pred, gold):
    P = {r["qid"]: r for r in pred}
    out = {"n": len(gold), "by_lang": {}, "errors": []}
    tot = []
    for lang in ("kk", "ru", "en"):
        G = [g for g in gold if g.get("lang", g["qid"].split("-")[1].lower()) == lang or g["qid"].startswith(f"Q-{lang.upper()}-")]
        G = [g for g in G if g["qid"].startswith(f"Q-{lang.upper()}-")]
        sc = []
        for g in G:
            s, why = score(P.get(g["qid"]), g)
            sc.append(s)
            if s < 1:
                out["errors"].append({"qid": g["qid"], "score": s, "why": why, "q": g["question"],
                                      "answer": (P.get(g["qid"]) or {}).get("answer", "")[:160]})
        tot += sc
        out["by_lang"][lang] = {"n": len(sc), "accuracy": round(sum(1 for s in sc if s == 1) / max(len(sc), 1), 4),
                                "mean_score": round(sum(sc) / max(len(sc), 1), 4), "minus2": sum(1 for s in sc if s == -2)}
    out["accuracy"] = round(sum(1 for s in tot if s == 1) / max(len(tot), 1), 4)
    out["mean_score"] = round(sum(tot) / max(len(tot), 1), 4)
    ab = [g for g in gold if g["gold"]["abstain"]]
    out["refusal_recall"] = round(sum(1 for g in ab if (P.get(g["qid"]) or {}).get("abstained")) / max(len(ab), 1), 4)
    na = [g for g in gold if not g["gold"]["abstain"]]
    out["false_refusal_rate"] = round(sum(1 for g in na if (P.get(g["qid"]) or {}).get("abstained")) / max(len(na), 1), 4)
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
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if a.json:
        open(a.json, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
