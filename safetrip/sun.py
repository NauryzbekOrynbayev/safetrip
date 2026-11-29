"""Astronomical sunrise/sunset (NOAA solar position algorithm, zenith 90.833 deg:
refraction + solar disc). Used only when the trip input does not give
sunset_at / next_sunrise_at for a point (brief 4.2). Accuracy ~1 min for Mangystau latitudes."""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

TZ = timezone(timedelta(hours=5))  # Mangystau, UTC+5 (brief section 5)
ZENITH = 90.833


def _solar_event_utc_minutes(d: date, lat: float, lon: float, rising: bool) -> float | None:
    """Minutes after 00:00 UTC of date d when the sun rises/sets (NOAA spreadsheet method)."""
    # Julian day at 12:00 UTC of the date, iterated twice for accuracy.
    jd0 = datetime(d.year, d.month, d.day, tzinfo=timezone.utc).toordinal() + 1721424.5
    t_min = 720 - 4 * lon  # first guess: solar noon
    for _ in range(3):
        jd = jd0 + t_min / 1440.0
        t = (jd - 2451545.0) / 36525.0
        l0 = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
        m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
        e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
        mr = math.radians(m)
        c = (math.sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t))
             + math.sin(2 * mr) * (0.019993 - 0.000101 * t) + math.sin(3 * mr) * 0.000289)
        true_long = l0 + c
        omega = 125.04 - 1934.136 * t
        app_long = true_long - 0.00569 - 0.00478 * math.sin(math.radians(omega))
        eps0 = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60
        eps = eps0 + 0.00256 * math.cos(math.radians(omega))
        decl = math.degrees(math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(app_long))))
        y = math.tan(math.radians(eps / 2)) ** 2
        l0r = math.radians(l0)
        eqt = 4 * math.degrees(y * math.sin(2 * l0r) - 2 * e * math.sin(mr) + 4 * e * y * math.sin(mr) * math.cos(2 * l0r)
                               - 0.5 * y * y * math.sin(4 * l0r) - 1.25 * e * e * math.sin(2 * mr))
        latr, declr = math.radians(lat), math.radians(decl)
        cos_ha = (math.cos(math.radians(ZENITH)) / (math.cos(latr) * math.cos(declr)) - math.tan(latr) * math.tan(declr))
        if cos_ha < -1 or cos_ha > 1:
            return None  # polar day/night, impossible in Kazakhstan
        ha = math.degrees(math.acos(cos_ha))
        noon = 720 - 4 * lon - eqt
        t_min = noon - 4 * ha if rising else noon + 4 * ha
    return t_min


def sun_event(d: date, lon: float, lat: float, rising: bool) -> datetime:
    mins = _solar_event_utc_minutes(d, lat, lon, rising)
    utc = datetime(d.year, d.month, d.day, tzinfo=timezone.utc) + timedelta(minutes=mins)
    return utc.astimezone(TZ).replace(microsecond=0)


def night_window_containing(arrival: datetime, lon: float, lat: float):
    """Return (sunset, next_sunrise) of the night relevant to `arrival` (local date d):
    if arrival is before today's sunrise -> previous evening's night; otherwise tonight."""
    local = arrival.astimezone(TZ)
    d = local.date()
    sunrise_today = sun_event(d, lon, lat, rising=True)
    if local < sunrise_today:
        return sun_event(d - timedelta(days=1), lon, lat, rising=False), sunrise_today
    return sun_event(d, lon, lat, rising=False), sun_event(d + timedelta(days=1), lon, lat, rising=True)
