"""T-001 (brief 5.1) and every control case of Appendix A, plus edge cases of 4.2, 4.5, 4.7."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from safetrip.assess import assess_trip, risk_level
from safetrip.graph import Graph

ROOT = Path(__file__).resolve().parent.parent


def edge(eid, a, b, km, surface="asphalt", **flags):
    props = {"id": eid, "from": a, "to": b, "length_km": km, "surface": surface}
    props.update(flags)
    return {"type": "Feature", "properties": props, "geometry": {"type": "LineString", "coordinates": [[51.0, 43.0], [51.1, 43.1]]}}


def graph(*edges, nodes=()):
    feats = list(edges)
    for n in nodes:
        feats.append({"type": "Feature", "properties": dict(n), "geometry": {"type": "Point", "coordinates": n.get("coordinates", [51, 43])}})
    return Graph.from_geojson({"type": "FeatureCollection", "features": feats})


G_T001 = graph(edge("A-B", "A", "B", 60, "asphalt"), edge("B-C", "B", "C", 30, "dirt"))

T001 = {
    "trip_id": "T-001",
    "days": [{"day": 1, "nodes": ["A", "C"], "start_at": "2026-11-28T14:00:00+05:00", "stops": [],
              "night_windows": [{"node": "C", "sunset_at": "2026-11-28T17:00:00+05:00",
                                 "next_sunrise_at": "2026-11-29T08:00:00+05:00"}]}],
    "vehicle": {"drive": "4WD", "full_range_km": 200, "fuel_fraction": 0.5},
    "vehicles": 1, "people": 2, "water_l": 12,
    "weather": {"temp_c": 18, "gust_m_s": 3, "rain_72h_mm": 0},
}


def codes(r):
    return sorted(f["code"] for f in r["factors"])


def keys(r):
    return sorted((r["trip_id"], f["code"], f["segment"], f["day"]) for f in r["factors"])


# ------------------------------------------------------------------ T-001
def test_t001_exact():
    r = assess_trip(T001, G_T001)
    assert r["risk"] == "red"
    assert r["segments"][0]["id"] == "A-C"
    assert r["segments"][0]["distance_km"] == 90
    assert r["segments"][0]["drive_min"] == 120
    assert r["segments"][0]["arrive_at"] == "2026-11-28T16:00:00+05:00"
    assert keys(r) == [("T-001", "fuel_gap", "A-C", 1)]
    f = r["factors"][0]
    assert f["evidence"]["distance_km"] == 90 and f["evidence"]["available_range_km"] == 100
    assert [m["code"] for m in r["mitigations"]] == ["fuel_at_start"]
    s = r["calc"]["sunset"][0]
    assert s["minutes_before_sunset"] == 60 and s["node"] == "C"
    for lang in ("ru", "kk", "en"):
        assert r[f"summary_{lang}"]


def test_t001_cli(tmp_path):
    trips = tmp_path / "t.jsonl"
    trips.write_text(json.dumps(T001) + "\n", encoding="utf-8")
    g = tmp_path / "g.geojson"
    g.write_text(json.dumps({"type": "FeatureCollection", "features": [
        edge("A-B", "A", "B", 60, "asphalt"), edge("B-C", "B", "C", 30, "dirt")]}), encoding="utf-8")
    out = tmp_path / "o.jsonl"
    subprocess.run([sys.executable, "-m", "safetrip", "assess", "--trips", str(trips), "--graph", str(g), "--out", str(out)],
                   check=True, cwd=ROOT)
    r = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
    assert r["risk"] == "red" and codes(r) == ["fuel_gap"]


# ------------------------------------------------------------------ Appendix A: fuel 80 % boundary
def test_fuel_exactly_80_percent_is_not_gap():
    t = copy.deepcopy(T001)
    t["vehicle"]["fuel_fraction"] = 112.5 / 200  # 112.5 km at start, 0.8 * 112.5 = 90 km
    r = assess_trip(t, G_T001)
    assert codes(r) == [] and r["risk"] == "green"


def test_fuel_just_above_80_percent():
    t = copy.deepcopy(T001)
    t["vehicle"]["fuel_fraction"] = 112.4 / 200
    assert codes(assess_trip(t, G_T001)) == ["fuel_gap"]


def test_fuel_refill_at_station_splits_interval():
    g = graph(edge("e1", "A", "B", 70), edge("e2", "B", "C", 70))
    t = copy.deepcopy(T001)
    t["days"][0]["nodes"] = ["A", "C"]
    t["days"][0]["night_windows"] = []
    t["vehicle"].update(full_range_km=100, fuel_fraction=1.0)
    r = assess_trip(t, g)
    assert codes(r) == ["fuel_gap"]  # 140 km > 80 km
    t["fuel_stations"] = ["B"]
    r = assess_trip(t, g)
    assert codes(r) == []  # 70 km <= 80 km on both intervals
    assert [x["id"] for x in r["calc"]["fuel"]] == ["A-B", "B-C"]


def test_fuel_station_listed_but_not_available_is_ignored():
    g = graph(edge("e1", "A", "B", 70), edge("e2", "B", "C", 70))
    t = copy.deepcopy(T001)
    t["days"][0]["night_windows"] = []
    t["vehicle"].update(full_range_km=100, fuel_fraction=1.0)
    t["fuel_stations"] = [{"node": "B", "available": False}]
    assert codes(assess_trip(t, g)) == ["fuel_gap"]


def test_multiday_does_not_refuel():
    g = graph(edge("e1", "A", "B", 50), edge("e2", "B", "C", 50))
    t = copy.deepcopy(T001)
    t["days"] = [{"day": 1, "nodes": ["A", "B"], "start_at": "2026-11-28T09:00:00+05:00"},
                 {"day": 2, "nodes": ["B", "C"], "start_at": "2026-11-29T09:00:00+05:00"}]
    t["night_windows"] = [{"node": "B", "sunset_at": "2026-11-28T17:00:00+05:00", "next_sunrise_at": "2026-11-29T08:00:00+05:00"}]
    t["vehicle"].update(full_range_km=110, fuel_fraction=1.0)  # 0.8*110 = 88 < 100
    r = assess_trip(t, g)
    assert keys(r) == [("T-001", "fuel_gap", "A-C", 2)]  # interval id, day it ends


# ------------------------------------------------------------------ Appendix A: sor 5 / 6 mm
G_SOR = graph(edge("A-S", "A", "S1", 10), edge("S", "S1", "S2", 5, "dirt", sor=True), edge("S-C", "S2", "C", 10))


def sor_trip(rain):
    return {"trip_id": "T-SOR", "days": [{"day": 1, "nodes": ["A", "C"], "start_at": "2026-06-01T09:00:00+05:00"}],
            "vehicle": {"drive": "4WD", "full_range_km": 600, "fuel_fraction": 1}, "vehicles": 2, "people": 2,
            "water_l": 20, "weather": {"temp_c": 25, "gust_m_s": 5, "rain_72h_mm": rain}}


def test_sor_exactly_5mm_no_factor():
    r = assess_trip(sor_trip(5), G_SOR)
    assert codes(r) == [] and r["risk"] == "green"


def test_sor_6mm_red():
    r = assess_trip(sor_trip(6), G_SOR)
    assert keys(r) == [("T-SOR", "sor_wet", "S", 1)] and r["risk"] == "red"
    assert [m["code"] for m in r["mitigations"]] == ["avoid_sor_after_rain"]


def test_sor_two_days_only_wet_day_counts():
    """Brief 4.7 example: day 1 0 mm, day 2 6 mm over the same sor -> only (T-002, sor_wet, S, 2)."""
    g = graph(edge("A-S", "A", "S1", 10), edge("S", "S1", "S2", 5, "dirt", sor=True), edge("S-C", "S2", "C", 10),
              edge("C-S", "C", "S2", 10), edge("S:r", "S2", "S1", 5, "dirt", sor=True), edge("S-A", "S1", "A", 10))
    t = {"trip_id": "T-002",
         "days": [{"day": 1, "nodes": ["A", "C", "A"], "start_at": "2026-06-01T09:00:00+05:00"},
                  {"day": 2, "nodes": ["A", "C", "A"], "start_at": "2026-06-02T09:00:00+05:00"}],
         "vehicle": {"drive": "4WD", "full_range_km": 600, "fuel_fraction": 1}, "vehicles": 2, "people": 2, "water_l": 40,
         "weather": {"temp_c": 25, "gust_m_s": 5,
                     "days": [{"day": 1, "rain_72h_mm": 0}, {"day": 2, "rain_72h_mm": 0, "segments": {"S": {"rain_72h_mm": 6}}}]}}
    r = assess_trip(t, g)
    assert keys(r) == [("T-002", "sor_wet", "S", 2)]


# ------------------------------------------------------------------ Appendix A: after sunset
G_LONG = graph(edge("A-C", "A", "C", 60, "asphalt"))


def sunset_trip(start):
    return {"trip_id": "T-SUN", "days": [{"day": 1, "nodes": ["A", "C"], "start_at": start,
                                          "night_windows": [{"node": "C", "sunset_at": "2026-11-28T17:00:00+05:00",
                                                             "next_sunrise_at": "2026-11-29T08:00:00+05:00"}]}],
            "vehicle": {"drive": "4WD", "full_range_km": 600, "fuel_fraction": 1}, "vehicles": 2, "people": 2,
            "water_l": 20, "weather": {"temp_c": 10, "gust_m_s": 3, "rain_72h_mm": 0}, "point_types": {"C": "village"}}


def test_arrival_0030_after_sunset_yellow():
    r = assess_trip(sunset_trip("2026-11-28T23:30:00+05:00"), G_LONG)  # arrive 00:30 next day
    assert keys(r) == [("T-SUN", "after_sunset", "C", 1)] and r["risk"] == "yellow"
    assert r["mitigations"][0]["code"] == "depart_earlier"


@pytest.mark.parametrize("start", ["2026-11-28T16:00:00+05:00", "2026-11-29T07:00:00+05:00"])
def test_arrival_exactly_at_sunset_or_sunrise_no_factor(start):
    r = assess_trip(sunset_trip(start), G_LONG)  # arrive exactly 17:00 or exactly 08:00
    assert codes(r) == [] and r["risk"] == "green"


def test_arrival_one_minute_after_sunset():
    r = assess_trip(sunset_trip("2026-11-28T16:01:00+05:00"), G_LONG)
    assert codes(r) == ["after_sunset"]
    assert r["mitigations"][0]["param"] == 1


def test_astronomical_sunset_when_window_missing():
    g = graph(edge("A-C", "A", "C", 60), nodes=[{"id": "C", "type": "village", "coordinates": [51.17, 43.65]}])
    t = sunset_trip("2026-11-28T18:00:00+05:00")
    t["days"][0]["night_windows"] = []
    r = assess_trip(t, g)
    assert codes(r) == ["after_sunset"]
    assert r["factors"][0]["evidence"]["method"] == "astronomical_noaa"
    t["days"][0]["start_at"] = "2026-11-28T10:00:00+05:00"
    assert codes(assess_trip(t, g)) == []


# ------------------------------------------------------------------ Appendix A: no coverage + single vehicle
def test_single_vehicle_offroad_120km_red():
    g = graph(edge("A-X", "A", "X", 20), edge("X-Y", "X", "Y", 120, "offroad", no_coverage=True), edge("Y-C", "Y", "C", 20))
    t = {"trip_id": "T-NC", "days": [{"day": 1, "nodes": ["A", "C"], "start_at": "2026-05-01T06:00:00+05:00"}],
         "vehicle": {"drive": "4WD", "full_range_km": 900, "fuel_fraction": 1}, "vehicles": 1, "people": 2,
         "water_l": 20, "weather": {"temp_c": 20, "gust_m_s": 3, "rain_72h_mm": 0}}
    r = assess_trip(t, g)
    assert ("T-NC", "no_coverage_long", "X-Y", 1) in keys(r)
    assert ("T-NC", "single_vehicle_offroad", "X-Y", 1) in keys(r)
    assert r["risk"] == "red"
    # two vehicles: only no_coverage_long -> yellow (8h at 15 km/h also makes long_drive > 480 min)
    t["vehicles"] = 2
    r = assess_trip(t, g)
    assert "single_vehicle_offroad" not in codes(r) and r["risk"] == "yellow"


def test_no_coverage_contiguous_edges_sum_and_time_limit():
    g = graph(edge("n1", "A", "B", 50, "dirt", no_coverage=True), edge("n2", "B", "C", 45, "dirt", no_coverage=True))
    t = {"trip_id": "T-NC2", "days": [{"day": 1, "nodes": ["A", "C"], "start_at": "2026-05-01T06:00:00+05:00"}],
         "vehicle": {"drive": "4WD", "full_range_km": 900, "fuel_fraction": 1}, "vehicles": 2, "people": 2,
         "water_l": 20, "weather": {"temp_c": 20, "gust_m_s": 3, "rain_72h_mm": 0}}
    r = assess_trip(t, g)  # 95 km but 190 min > 120
    assert keys(r) == [("T-NC2", "no_coverage_long", "A-C", 1)]


def test_no_coverage_exactly_100km_120min_not_long():
    g = graph(edge("n1", "A", "B", 100, "asphalt", no_coverage=True))  # 100 km, 100 min
    t = {"trip_id": "T", "days": [{"day": 1, "nodes": ["A", "B"], "start_at": "2026-05-01T06:00:00+05:00"}],
         "vehicle": {"drive": "4WD", "full_range_km": 900, "fuel_fraction": 1}, "vehicles": 2, "people": 2,
         "water_l": 20, "weather": {"temp_c": 20, "gust_m_s": 3, "rain_72h_mm": 0}}
    assert codes(assess_trip(t, g)) == []
    g2 = graph(edge("n1", "A", "B", 80, "gravel", no_coverage=True))  # 120 min exactly
    assert codes(assess_trip(t, g2)) == []


# ------------------------------------------------------------------ Appendix A: cliff 30 / 29 m
@pytest.mark.parametrize("dist,expect", [(30, []), (29, ["cliff_camp"]), (29.99, ["cliff_camp"])])
def test_cliff_camp(dist, expect):
    t = copy.deepcopy(T001)
    t["vehicle"]["fuel_fraction"] = 1
    t["camps"] = [{"id": "CAMP-1", "day": 1, "coordinates": [51.1, 43.1], "cliff_distance_m": dist}]
    r = assess_trip(t, G_T001)
    assert codes(r) == expect
    assert r["risk"] == ("yellow" if expect else "green")


# ------------------------------------------------------------------ Appendix A: Beket-Ata sacred
def test_beket_ata_sacred_green_with_rules_from_kb():
    g = graph(edge("e", "AKTAU", "BEKET", 50))
    t = {"trip_id": "T-BA", "days": [{"day": 1, "nodes": ["AKTAU", "BEKET"], "start_at": "2026-05-01T08:00:00+05:00"}],
         "vehicle": {"drive": "4WD", "full_range_km": 900, "fuel_fraction": 1}, "vehicles": 2, "people": 2,
         "water_l": 20, "weather": {"temp_c": 20, "gust_m_s": 3, "rain_72h_mm": 0},
         "sacred_sites": [{"node": "BEKET", "place_id": "beket-ata"}]}
    r = assess_trip(t, g)
    assert codes(r) == ["sacred_site_rules"] and r["risk"] == "green"
    f = r["factors"][0]
    assert f["citations"] == ["kb:place:beket-ata#rules"]
    assert f["evidence"]["rules"]["ru"]
    assert r["mitigations"][0]["code"] == "follow_site_rules"


# ------------------------------------------------------------------ other factors
def base_trip(**kw):
    t = {"trip_id": "T-X", "days": [{"day": 1, "nodes": ["A", "C"], "start_at": "2026-07-01T07:00:00+05:00"}],
         "vehicle": {"drive": "4WD", "full_range_km": 900, "fuel_fraction": 1}, "vehicles": 2, "people": 2,
         "water_l": 20, "weather": {"temp_c": 20, "gust_m_s": 3, "rain_72h_mm": 0}}
    t.update(kw)
    return t


def test_vehicle_mismatch_red():
    g = graph(edge("4", "A", "C", 10, "dirt", requires_4wd=True))
    t = base_trip(vehicle={"drive": "2WD", "full_range_km": 900, "fuel_fraction": 1})
    r = assess_trip(t, g)
    assert keys(r) == [("T-X", "vehicle_mismatch", "4", 1)] and r["risk"] == "red"
    t["vehicle"]["drive"] = "AWD"
    assert codes(assess_trip(t, g)) == []


@pytest.mark.parametrize("temp,water,expect", [(39, 9, ["heat_water"]), (38, 9, []), (39, 10, []), (40, 9.9, ["heat_water"])])
def test_heat_water(temp, water, expect):
    g = graph(edge("e", "A", "C", 10))
    t = base_trip(water_l=water, weather={"temp_c": temp, "gust_m_s": 3, "rain_72h_mm": 0})  # 2 people, 1 day -> 10 l needed
    r = assess_trip(t, g)
    assert codes(r) == expect
    if expect:
        assert r["mitigations"][0]["code"] == "carry_water" and r["mitigations"][0]["param"] == 10


def test_heat_water_uses_all_days():
    g = graph(edge("e", "A", "C", 10), edge("e2", "C", "A", 10))
    t = base_trip(water_l=30, weather={"temp_c": 40, "gust_m_s": 3, "rain_72h_mm": 0})
    t["days"].append({"day": 2, "nodes": ["C", "A"], "start_at": "2026-07-02T07:00:00+05:00"})
    r = assess_trip(t, g)  # 30 / 2 / 2 = 7.5 >= 5
    assert codes(r) == []
    t["water_l"] = 19  # 4.75
    assert keys(assess_trip(t, g)) == [("T-X", "heat_water", "A-C", 1), ("T-X", "heat_water", "C-A", 2)]


def test_long_drive_over_480_and_after_midnight():
    g = graph(edge("e", "A", "C", 481, "asphalt"))  # 481 min
    t = base_trip()
    t["days"][0]["start_at"] = "2026-07-01T20:00:00+05:00"  # passes midnight
    r = assess_trip(t, g)
    assert keys(r) == [("T-X", "long_drive", "day", 1)]
    g2 = graph(edge("e", "A", "C", 480, "asphalt"))
    assert codes(assess_trip(t, g2)) == []


def test_long_drive_excludes_stops():
    g = graph(edge("e1", "A", "B", 240), edge("e2", "B", "C", 240))
    t = base_trip()
    t["days"][0]["stops"] = [{"node": "B", "minutes": 120}]
    r = assess_trip(t, g)
    assert codes(r) == []
    assert r["segments"][0]["arrive_at"] == "2026-07-01T17:00:00+05:00"  # 8 h driving + 2 h stop


def test_wind_dust():
    g = graph(edge("w", "A", "C", 10, "dirt", open_terrain=True))
    assert codes(assess_trip(base_trip(weather={"temp_c": 20, "gust_m_s": 15, "rain_72h_mm": 0}), g)) == []
    r = assess_trip(base_trip(weather={"temp_c": 20, "gust_m_s": 15.1, "rain_72h_mm": 0}), g)
    assert keys(r) == [("T-X", "wind_dust", "w", 1)] and r["risk"] == "yellow"


def test_permit_required_from_trip_and_edge_flag():
    g = graph(edge("e", "A", "B", 10), edge("r", "B", "C", 10, restricted=True, zone="ZONE-1"))
    r = assess_trip(base_trip(), g)
    assert keys(r) == [("T-X", "permit_required", "ZONE-1", 1)]
    assert r["mitigations"][0]["code"] == "check_permit" and r["risk"] == "yellow"
    g2 = graph(edge("e", "A", "B", 10), edge("e2", "B", "C", 10))
    r = assess_trip(base_trip(permit_zones=[{"id": "Z", "nodes": ["B"]}]), g2)
    assert keys(r) == [("T-X", "permit_required", "Z", 1)]


# ------------------------------------------------------------------ routing rules
def test_shortest_path_and_lexicographic_tie_break():
    g = graph(edge("b2", "A", "M", 10), edge("b1", "M", "C", 10), edge("a9", "A", "N", 15), edge("a1", "N", "C", 5),
              edge("z", "A", "C", 25))
    p = g.shortest_path("A", "C")
    assert [e.id for e in p] == ["a9", "a1"]  # both 20 km, ("a9","a1") < ("b2","b1")


def test_directed_edges():
    g = graph(edge("e", "A", "C", 10))
    t = base_trip()
    t["days"][0]["nodes"] = ["C", "A"]
    r = assess_trip(t, g)
    assert r["risk"] == "insufficient_data" and r["status"] == "insufficient_data"


# ------------------------------------------------------------------ incomplete data
def test_missing_field_insufficient_data_not_green():
    t = copy.deepcopy(T001)
    t["vehicle"]["fuel_fraction"] = 1
    del t["weather"]["temp_c"]
    r = assess_trip(t, G_T001)
    assert r["risk"] == "insufficient_data" and "weather.day1.temp_c" in r["missing"]


def test_missing_field_but_red_found_stays_red():
    t = copy.deepcopy(T001)
    del t["water_l"]
    del t["weather"]["temp_c"]
    r = assess_trip(t, G_T001)
    assert r["risk"] == "red" and r["status"] == "insufficient_data"


def test_missing_rain_on_sor_route():
    t = sor_trip(0)
    del t["weather"]["rain_72h_mm"]
    r = assess_trip(t, G_SOR)
    assert r["risk"] == "insufficient_data" and any("rain" in m for m in r["missing"])


# ------------------------------------------------------------------ level rules
def test_risk_levels():
    assert risk_level({"no_coverage_long"}) == "yellow"
    assert risk_level({"no_coverage_long", "single_vehicle_offroad"}) == "red"
    assert risk_level({"sacred_site_rules"}) == "green"
    assert risk_level(set()) == "green"
    assert risk_level({"sacred_site_rules", "cliff_camp"}) == "yellow"
    assert risk_level({"wind_dust", "vehicle_mismatch"}) == "red"


def test_same_code_place_day_counted_once():
    g = graph(edge("w", "A", "B", 10, "dirt", open_terrain=True), edge("w2", "B", "A", 10, "dirt", open_terrain=True))
    t = base_trip(weather={"temp_c": 20, "gust_m_s": 20, "rain_72h_mm": 0})
    t["days"][0]["nodes"] = ["A", "B", "A", "B"]
    r = assess_trip(t, g)
    assert keys(r) == [("T-X", "wind_dust", "w", 1), ("T-X", "wind_dust", "w2", 1)]


# ------------------------------------------------------------------ safe alternative (optional function, brief 4.1)
def _alt_trip(rain):
    t = copy.deepcopy(T001)
    t["trip_id"] = "T-ALT"
    t["vehicle"]["fuel_fraction"] = 1.0
    t["weather"]["rain_72h_mm"] = rain
    return t


G_ALT = graph(edge("A-B", "A", "B", 60), edge("B-C", "B", "C", 30, sor=True),
              edge("B-D", "B", "D", 25), edge("D-C", "D", "C", 20))


def test_safe_alternative_goes_around_wet_sor():
    r = assess_trip(_alt_trip(6), G_ALT)
    assert r["risk"] == "red" and codes(r) == ["sor_wet"]
    alt = r["safe_alternative"]
    assert alt["risk"] == "green" and alt["removed"] == ["sor_wet"] and alt["added"] == []
    assert alt["avoided_edges"] == ["B-C"] and alt["segments"][0]["edges"] == ["A-B", "B-D", "D-C"]
    assert alt["extra_km"] == 15 and alt["distance_km"] == 105


def test_no_alternative_when_route_is_dry_or_detour_impossible():
    assert "safe_alternative" not in assess_trip(_alt_trip(5), G_ALT)        # nothing to avoid
    assert "safe_alternative" not in assess_trip(T001, G_T001)               # fuel_gap is not tied to one road piece
    only = graph(edge("A-B", "A", "B", 60), edge("B-C", "B", "C", 30, sor=True))
    assert "safe_alternative" not in assess_trip(_alt_trip(6), only)          # no other way in


def test_alternative_does_not_change_the_main_result():
    with_alt = assess_trip(_alt_trip(6), G_ALT)
    plain = assess_trip(_alt_trip(6), graph(edge("A-B", "A", "B", 60), edge("B-C", "B", "C", 30, sor=True)))
    assert with_alt["segments"] == plain["segments"] and with_alt["factors"] == plain["factors"]
