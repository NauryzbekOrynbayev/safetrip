"""Assistant on the brief's own example (5.1 / Q-001) and the Appendix A refusal case, through the CLI."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _graph():
    def e(i, a, b, km, s):
        return {"type": "Feature", "properties": {"id": i, "from": a, "to": b, "length_km": km, "surface": s},
                "geometry": {"type": "LineString", "coordinates": [[51.0, 43.0], [51.1, 43.1]]}}
    return {"type": "FeatureCollection", "features": [e("A-B", "A", "B", 60, "asphalt"), e("B-C", "B", "C", 30, "dirt")]}


TRIP = {"trip_id": "T-001", "days": [{"day": 1, "nodes": ["A", "C"], "start_at": "2026-11-28T14:00:00+05:00", "stops": [],
        "night_windows": [{"node": "C", "sunset_at": "2026-11-28T17:00:00+05:00", "next_sunrise_at": "2026-11-29T08:00:00+05:00"}]}],
        "vehicle": {"drive": "4WD", "full_range_km": 200, "fuel_fraction": 0.5}, "vehicles": 1, "people": 2, "water_l": 12,
        "weather": {"temp_c": 18, "gust_m_s": 3, "rain_72h_mm": 0}}
CTX = {"trip_id": "T-001", "node": "A", "target": "C", "now": "2026-11-28T14:00:00+05:00"}
QS = [{"qid": "Q-001", "lang": "ru", "question": "Успею ли до заката?", "context": CTX},
      {"qid": "Q-002", "lang": "kk", "question": "Күн батқанша үлгеремін бе?", "context": CTX},
      {"qid": "Q-003", "lang": "en", "question": "Will I make it before sunset?", "context": CTX},
      {"qid": "Q-004", "lang": "ru", "question": "Сколько стоит билет на паром в Баку?"},
      {"qid": "Q-005", "lang": "kk", "question": "Ертең Шеркалада ауа райы қандай болады?"},
      {"qid": "Q-006", "lang": "en", "question": "Is there Wi-Fi at Tuzbair?"},
      {"qid": "Q-007", "lang": "ru", "question": "Какие правила посещения Бекет-Ата?"},
      {"qid": "Q-008", "question": "Где ближайшая заправка?", "context": {"node": "zhanaozen"}}]


def _run(tmp, *args, state):
    env = dict(os.environ, SAFETRIP_STATE=str(state), SAFETRIP_NO_LLM="1", SAFETRIP_NO_EMB="1")
    return subprocess.run([sys.executable, "-m", "safetrip", *args], cwd=ROOT, env=env, capture_output=True, text=True, check=True)


def test_q001_and_refusals(tmp_path):
    (tmp_path / "graph.geojson").write_text(json.dumps(_graph()), encoding="utf-8")
    (tmp_path / "trips.jsonl").write_text(json.dumps(TRIP) + "\n", encoding="utf-8")
    (tmp_path / "qa.jsonl").write_text("\n".join(json.dumps(q, ensure_ascii=False) for q in QS[:6]) + "\n", encoding="utf-8")
    # fresh state: the trip is found next to the questions file
    _run(tmp_path, "ask", "--questions", str(tmp_path / "qa.jsonl"), "--graph", str(tmp_path / "graph.geojson"),
         "--out", str(tmp_path / "a.jsonl"), state=tmp_path / "state")
    A = {r["qid"]: r for r in map(json.loads, (tmp_path / "a.jsonl").read_text(encoding="utf-8").splitlines())}
    for q in ("Q-001", "Q-002", "Q-003"):
        assert "16:00" in A[q]["answer"] and "17:00" in A[q]["answer"], A[q]
        assert A[q]["citations"] == ["calc:T-001#route"] and A[q]["abstained"] is False
    assert A["Q-001"]["answer"].startswith("Да") and A["Q-002"]["answer"].startswith("Иә") and A["Q-003"]["answer"].startswith("Yes")
    calc = json.loads((tmp_path / "state" / "calc" / "T-001.json").read_text(encoding="utf-8"))
    assert calc["route"]["arrive_at"] == "2026-11-28T16:00:00+05:00"
    for q, lang in (("Q-004", "ru"), ("Q-005", "kk"), ("Q-006", "en")):
        assert A[q]["abstained"] is True and A[q]["lang"] == lang and A[q]["citations"] == [] and A[q]["missing"], A[q]


def test_kb_rules_and_fuel(tmp_path):
    (tmp_path / "qa.jsonl").write_text("\n".join(json.dumps(q, ensure_ascii=False) for q in QS[6:]) + "\n", encoding="utf-8")
    _run(tmp_path, "ask", "--questions", str(tmp_path / "qa.jsonl"), "--out", str(tmp_path / "a.jsonl"), state=tmp_path / "s")
    A = {r["qid"]: r for r in map(json.loads, (tmp_path / "a.jsonl").read_text(encoding="utf-8").splitlines())}
    assert A["Q-007"]["citations"] == ["kb:place:beket-ata#rules"] and "головной убор" in A["Q-007"]["answer"]
    assert A["Q-008"]["lang"] == "ru" and any(c.endswith("#nearest_fuel") for c in A["Q-008"]["citations"])


def test_ask_uses_the_graph_the_trip_was_assessed_on(tmp_path):
    """`assess --graph toy` then `ask` without --graph: the trip's own graph is used, not the Mangystau one."""
    (tmp_path / "graph.geojson").write_text(json.dumps(_graph()), encoding="utf-8")
    (tmp_path / "trips.jsonl").write_text(json.dumps(TRIP) + "\n", encoding="utf-8")
    st = tmp_path / "state"
    _run(tmp_path, "assess", "--trips", str(tmp_path / "trips.jsonl"), "--graph", str(tmp_path / "graph.geojson"),
         "--out", str(tmp_path / "r.jsonl"), state=st)
    q = [{"qid": "Q-1", "lang": "en", "question": "How risky is our trip?", "context": {"trip_id": "T-001"}},
         {"qid": "Q-2", "lang": "ru", "question": "Успею ли до заката?", "context": CTX}]
    (tmp_path / "qa.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in q) + "\n", encoding="utf-8")
    _run(tmp_path, "ask", "--questions", str(tmp_path / "qa.jsonl"), "--out", str(tmp_path / "a.jsonl"), state=st)
    A = {r["qid"]: r for r in map(json.loads, (tmp_path / "a.jsonl").read_text(encoding="utf-8").splitlines())}
    assert A["Q-1"]["abstained"] is False and A["Q-1"]["citations"] == ["calc:T-001#factors"], A["Q-1"]
    assert "16:00" in A["Q-2"]["answer"], A["Q-2"]


def test_place_names_do_not_match_look_alikes():
    os.environ.setdefault("SAFETRIP_NO_EMB", "1")
    sys.path.insert(0, str(ROOT))
    from safetrip.ask.engine import Assistant
    a = Assistant(mode="rules", use_llm=False)
    ids = lambda q: [h[0] for h in a.index.find_places(q, 4)]  # noqa: E731
    assert ids("Сауран қаласы туралы айтып бер") == []            # Sauran (Turkistan) is not Saura canyon
    assert ids("Түркістан туралы айтып беріңізші") == []
    assert ids("tell me smth about Torysh valley of balls") == ["torysh"]  # not the village Turysh
    assert set(ids("Ақтаудан Форт-Шевченкоға дейін қанша шақырым?")) == {"aktau", "fort-shevchenko"}
    assert ids("Бейнеудегі Qazaq Oil бекеті қашан ашық?")[0] == "fuel-beyneu-qazaqoil"
    assert a.classify("Сколько стоит бензин АИ-92 в Жанаозене?")[0] == "out_of_scope"
    assert a.classify("Zhanarmai zhetedi me?")[0] == "fuel_range"


def test_place_in_question_wins_over_context_target():
    """In the app the context target is the trip's end; a question that names another place is about that place."""
    os.environ.setdefault("SAFETRIP_NO_EMB", "1")
    sys.path.insert(0, str(ROOT))
    from safetrip.ask.engine import Assistant
    a = Assistant(mode="rules", use_llm=False)
    ctx = {"node": "aktau", "target": "beket-ata", "now": "2026-04-18T07:00:00+05:00", "full_range_km": 600, "fuel_fraction": 1}
    r = a.answer({"qid": "Q-T1", "lang": "kk", "question": "Zhanaozenge deiin zhanarmai zhetedi me?", "context": ctx})
    assert "Бекет" not in r["answer"] and "Жаңаөзен" in r["answer"], r["answer"]
    r = a.answer({"qid": "Q-T2", "lang": "ru", "question": "Успеем до заката?", "context": ctx})
    assert r["abstained"] is False and r["citations"] == ["calc:Q-T2#route"], r
