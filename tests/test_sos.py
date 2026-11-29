from safetrip.sos import build_sos, latin, LIMIT


def test_latin_kk_ru():
    assert latin("Қызылсай, жол жабық") == "Qyzylsay, zhol zhabyq"
    assert latin("Щучье") == "Schuche"


def test_sms_fits_and_keeps_essentials():
    r = build_sos(lat=43.45203, lon=54.08757, people=4, vehicle="Land Cruiser 4WD", water_l=6,
                  text="Машина застряла в соре после дождя. " * 10, checkin="2026-11-28T19:00:00+05:00", store=False)
    assert r["status"] == "prepared" and r["status_text"] == "Подготовлено к отправке"
    s = r["sms"]
    assert len(s) <= LIMIT and s.isascii()
    for part in ("43.45203N", "54.08757E", "4 ppl", "water 6L", "Back by 28.11 19:00"):
        assert part in s


def test_asks_for_coordinates():
    r = build_sos(people=2, text="help", store=False, lang="en")
    assert r["status"] == "need_coordinates" and r["sms"] is None and "coordinates" in r["missing"]
