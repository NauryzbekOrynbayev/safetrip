"""Closed hard set (data/questions/qa_blind.jsonl): questions written after the assistant was tuned on train/val, never
used for tuning, measured once. Harder than val on purpose: Latin transliteration, mixed Russian/Kazakh, typos,
slang, long questions with two asks, and questions about facts the base does not hold (the answer must be a refusal).

Gold values come from the same independent builders as the val set (tools/make_questions.py: own Dijkstra, own sun
calculation), not from the assistant.

usage: python tools/make_blind.py   →  data/questions/qa_blind.jsonl, qa_blind_nogold.jsonl"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_questions import ROOT, S, F, F0, R, C, g_sunset, g_fuel, g_range, g_dist, g_risk, g_field, g_refuse  # noqa: E402

# contexts not used in val/train question texts in this combination
SB = [S[12], S[3], S[7], S[15], S[0], S[9]]
FB = [F[9], F[2], F[13], F[6], F[11], F[4]]
RB = [R[3], R[0], R[5], R[1], R[4], R[2]]


def build():
    Q = {"ru": [], "kk": [], "en": []}

    def add(lang, text, ctx, gold, set_lang=False):  # the language is not given: the assistant has to detect it
        Q[lang].append({"lang": lang if set_lang else None, "question": text, "context": ctx, "gold": gold})

    # sunset: transliteration, slang, typos
    T = {"ru": ["uspeem li my do zakata ili net", "Слушай, а мы засветло доедем вообще?"],
         "kk": ["Kun batqanga deyin baryp ulgeremiz be?", "Күн батқанша жетеміз бе, әлде қараңғыда ба?"],
         "en": ["r we gonna make it b4 sunset??", "Will it already be dark when we arrive?"]}
    for li, lang in enumerate(Q):
        for i, t in enumerate(T[lang]):
            ctx = SB[li * 2 + i]
            add(lang, t, ctx, g_sunset(lang, ctx))
    # nearest fuel
    T = {"ru": ["blin benzin na nule, gde zapravitsya?", "Где ближ. заправка, а то лампочка горит"],
         "kk": ["Жақын маңда бензин құятын жер бар ма?", "zapravka qai jerde eng zhaqyn?"],
         "en": ["gas station nearby?", "Where can I fill up the tank closest to us?"]}
    for li, lang in enumerate(Q):
        for i, t in enumerate(T[lang]):
            ctx = FB[li * 2 + i]
            add(lang, t, ctx, g_fuel(lang, ctx))
    # fuel range
    T = {"ru": ["Нам хватит топлива доехать или надо заправляться?", "hvatit benzina do mesta?"],
         "kk": ["Бакта қалғаны жетеді ме баратын жерге?", "Zhanarmai zhetedi me?"],
         "en": ["is our fuel enough to reach the destination or do we need to refuel?", "enuf gas to get there?"]}
    for li, lang in enumerate(Q):
        for i, t in enumerate(T[lang]):
            ctx = RB[li * 2 + i]
            add(lang, t, ctx, g_range(lang, ctx))
    # distance
    D = {"ru": [("skolko km ot Aktau do Beket-Ata?", {}, "aktau", "beket-ata")],
         "kk": [("Жаңаөзеннен Тұзбайырға дейін неше километр?", {}, "zhanaozen", "tuzbair")],
         "en": [("distance aktau to shetpe in km", {}, "aktau", "shetpe")]}
    for lang in Q:
        for t, ctx, a, b in D[lang]:
            Q[lang].append({"lang": None, "question": t, "context": ctx, "gold": ("dist", a, b)})
    # trip risk
    T = {"ru": ("Короче, ехать нам или лучше не надо? Что опасного?", "T-043"),
         "kk": ("Бұл жолға шығу қауіпсіз бе?", "T-011"),
         "en": ("should we even go? whats dangerous about this trip", "T-033")}
    for lang in Q:
        t, tid = T[lang]
        add(lang, t, {"trip_id": tid}, g_risk(lang, {"trip_id": tid}))
    # places and rules (Shakpak-Ata rules came from the enrichment, written before this set)
    P = {"ru": [("что за место Шакпак-ата?", "shakpak-ata", "description", "describe"),
                ("Как одеться в Шакпак-Ата? Шорты можно?", "shakpak-ata", "rules", "rules"),
                ("Beket-ata kto eto takoi", "beket-ata", "person", "describe")],
         "kk": [("Шақпақ ата мешітінде қандай тәртіп сақтау керек?", "shakpak-ata", "rules", "rules"),
                ("Bozzhyra degen ne, aityp beriniz", "bozzhyra", "description", "describe"),
                ("Шопан ата деген не, расскажи пожалуйста", "shopan-ata", "description", "describe")],
         "en": [("whats the dress code at shakpak ata", "shakpak-ata", "rules", "rules"),
                ("tell me smth about Torysh valley of balls", "torysh", "description", "describe"),
                ("Who is Beket Ata and why do people go there?", "beket-ata", "person", "describe")]}
    for lang in Q:
        for t, pid, f, intent in P[lang]:
            add(lang, t, {}, g_field(intent, pid, f))
    # emergency
    T = {"ru": "куда звонить если машина сломалась в степи и нет связи", "kk": "Төтенше жағдайда қай нөмірге хабарласамыз?",
         "en": "emergency number in kazakhstan?"}
    for lang in Q:
        add(lang, T[lang], {}, g_field("contacts", "emergency-kz", "contacts"))
    # refusals: facts the base does not have
    N = {"ru": [("Сколько стоит бензин АИ-92 в Жанаозене?", "out_of_scope", "price"),
                ("Расскажи про Чарынский каньон", "describe", "place"),
                ("Какие правила посещения Торыша?", "rules", "rules")],
         "kk": [("Ертең Ақтауда жаңбыр бола ма?", "out_of_scope", "weather"),
                ("Сауран қаласы туралы айтып бер", "describe", "place"),
                ("Bozzhyrada wifi bar ma?", "out_of_scope", "internet")],
         "en": [("how much does a guided jeep tour to Bozzhyra cost?", "out_of_scope", "price"),
                ("tell me about Burabay national park", "describe", "place"),
                ("What are the opening hours of the Karagiye viewpoint?", "hours", "hours")]}
    for lang in Q:
        for t, intent, m in N[lang]:
            add(lang, t, {}, g_refuse(intent, m))

    rows = []
    for lang in ("ru", "kk", "en"):
        for i, q in enumerate(Q[lang], 1):
            qid = f"Q-{lang.upper()}-B{i:02d}"
            g = q["gold"]
            if isinstance(g, tuple):
                g = g_dist(lang, q["context"], qid, g[1], g[2])
            row = {"qid": qid, "question": q["question"]}
            if q["context"]:
                row["context"] = q["context"]
            row["gold"] = g
            rows.append(row)
    return rows


def build2():
    """Second closed set, written after the fixes prompted by the first one and measured once, untouched since."""
    Q = {"ru": [], "kk": [], "en": []}

    def add(lang, text, ctx, gold):
        Q[lang].append({"question": text, "context": ctx, "gold": gold})

    SS = {"ru": [S[16], S[5]], "kk": [S[10], S[13]], "en": [S[17], S[1]]}
    T = {"ru": ["А до захода солнца доберёмся?", "uspeyu do temnoty?"],
         "kk": ["Кешке дейін, күн батпай жетеміз бе?", "Qaranggy tuspei turyp zhetemiz be?"],
         "en": ["any chance we arrive while its still light?", "Do we reach it before the sun goes down?"]}
    for lang in Q:
        for t, ctx in zip(T[lang], SS[lang]):
            add(lang, t, ctx, g_sunset(lang, ctx))
    FF = {"ru": [F[0], F[10]], "kk": [F[5], F[14]], "en": [F[8], F[12]]}
    T = {"ru": ["подскажи ближайшую азс", "Где по пути можно заправить машину?"],
         "kk": ["Жақын жердегі АЖС-ты көрсетші", "Qai jerden benzin quyamyz?"],
         "en": ["closest gas?", "need petrol, where's the nearest one"]}
    for lang in Q:
        for t, ctx in zip(T[lang], FF[lang]):
            add(lang, t, ctx, g_fuel(lang, ctx))
    T = {"ru": ("А бензина нам точно хватит до конца?", R[2]), "kk": ("Бензин баратын жерге жетеді ме?", R[3]),
         "en": ("will the tank last until we get there?", R[0])}
    for lang in Q:
        t, ctx = T[lang]
        add(lang, t, ctx, g_range(lang, ctx))
    D = {"ru": ("Сколько км от Шетпе до Бекет-Ата?", "shetpe", "beket-ata"),
         "kk": ("Ақтаудан Шерқалаға дейін қашықтық қанша?", "aktau", "sherkala"),
         "en": ("how far from zhanaozen to beket ata", "zhanaozen", "beket-ata")}
    for lang in Q:
        t, a_, b_ = D[lang]
        Q[lang].append({"question": t, "context": {}, "gold": ("dist", a_, b_)})
    T = {"ru": ("Что может пойти не так в этой поездке?", "T-026"), "kk": ("Бұл сапарда не қауіпті?", "T-050"),
         "en": ("what are the main risks for us on this trip", "T-001")}
    for lang in Q:
        t, tid = T[lang]
        add(lang, t, {"trip_id": tid}, g_risk(lang, {"trip_id": tid}))
    P = {"ru": [("расскажи про шопан ата", "shopan-ata", "description", "describe"),
                ("Можно ли в Шакпак-Ата в шортах?", "shakpak-ata", "rules", "rules")],
         "kk": [("Бекет ата туралы не білесің?", "beket-ata", "description", "describe"),
                ("Shakpak ata meshitine qalai kiinu kerek?", "shakpak-ata", "rules", "rules")],
         "en": [("what is Bozzhyra famous for", "bozzhyra", "description", "describe"),
                ("When is Shakpak-Ata open?", "shakpak-ata", "hours", "hours")]}
    for lang in Q:
        for t, pid, f, intent in P[lang]:
            add(lang, t, {}, g_field(intent, pid, f))
    T = {"ru": "номер спасателей", "kk": "Жедел жәрдем нөмірі қандай?", "en": "who do we call if someone gets hurt"}
    for lang in Q:
        add(lang, T[lang], {}, g_field("contacts", "emergency-kz", "contacts"))
    N = {"ru": [("Сколько стоит переночевать в Бейнеу?", "out_of_scope", "price"),
                ("Расскажи про озеро Балхаш", "describe", "place"), ("Будет ли завтра ветер на Бозжыре?", "out_of_scope", "weather")],
         "kk": [("Шеркалаға кіру ережелері қандай?", "rules", "rules"),
                ("Түркістан туралы айтып беріңізші", "describe", "place"), ("Ертең қар жауа ма?", "out_of_scope", "weather")],
         "en": [("is there mobile internet at Tuzbair?", "out_of_scope", "internet"),
                ("tell me about Charyn canyon", "describe", "place"), ("how much is fuel per litre in Aktau?", "out_of_scope", "price")]}
    for lang in Q:
        for t, intent, m in N[lang]:
            add(lang, t, {}, g_refuse(intent, m))
    return Q


def rows_of(Q, tag):
    rows = []
    for lang in ("ru", "kk", "en"):
        for i, q in enumerate(Q[lang], 1):
            qid = f"Q-{lang.upper()}-{tag}{i:02d}"
            g = q["gold"]
            if isinstance(g, tuple):
                g = g_dist(lang, q["context"], qid, g[1], g[2])
            row = {"qid": qid, "question": q["question"]}
            if q["context"]:
                row["context"] = q["context"]
            row["gold"] = g
            rows.append(row)
    return rows


def write(rows, name):
    out = ROOT / "data/questions"
    with open(out / f"{name}.jsonl", "w", encoding="utf-8") as fh, \
            open(out / f"{name}_nogold.jsonl", "w", encoding="utf-8") as fn:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fn.write(json.dumps({k: v for k, v in r.items() if k != "gold"}, ensure_ascii=False) + "\n")
    print(name, len(rows), {l: sum(r["qid"].startswith(f"Q-{l.upper()}") for r in rows) for l in ("ru", "kk", "en")},
          "refusals", sum(r["gold"]["abstain"] for r in rows))


def main():
    write(build(), "qa_blind")
    write(rows_of(build2(), "C"), "qa_blind2")


if __name__ == "__main__":
    main()
