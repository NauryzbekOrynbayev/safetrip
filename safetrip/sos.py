"""SOS text (brief 4.10): at most 160 Latin characters with coordinates, number of people, vehicle, water left and a
short description; the check-in (control return) time is stored locally. Nothing is sent automatically: the status
is "prepared" until the user copies the text or hands it to the SMS app when a signal appears."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("SAFETRIP_STATE", ROOT / "state"))
LIMIT = 160
TZ = timezone(timedelta(hours=5))

# Cyrillic (Russian + Kazakh) -> ASCII Latin, readable by a rescuer on any phone (no UCS-2 SMS)
_TR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z", "и": "i", "й": "y",
    "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
    "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ә": "a", "ғ": "g", "қ": "q", "ң": "n", "ө": "o", "ұ": "u", "ү": "u", "һ": "h", "і": "i",
    "—": "-", "–": "-", "«": '"', "»": '"', "№": "N", "’": "'", "…": "...",
}
STATUS = {"prepared": {"ru": "Подготовлено к отправке", "kk": "Жіберуге дайындалды", "en": "Prepared for sending"},
          "need_coordinates": {"ru": "Нужны координаты: укажите широту и долготу или точку маршрута",
                               "kk": "Координаттар қажет: ендік пен бойлықты немесе маршрут нүктесін көрсетіңіз",
                               "en": "Coordinates needed: enter latitude and longitude or a route point"}}


def latin(text: str) -> str:
    out = []
    for ch in text or "":
        low = ch.lower()
        if low in _TR:
            t = _TR[low]
            out.append(t.capitalize() if ch != low and t else t)
        else:
            out.append(ch)
    s = "".join(out)
    s = s.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s).strip()


def _fit(head: str, desc: str, tail: str) -> str:
    """Keep head and tail whole, cut the description on a word boundary so that the whole text fits."""
    sep = " " if desc else ""
    room = LIMIT - len(head) - len(tail) - len(sep) - (2 if tail else 0)
    if len(desc) > room:
        cut = desc[:max(room, 0)]
        if " " in cut and len(cut) > 12:
            cut = cut[:cut.rfind(" ")]
        desc = cut.rstrip(" ,.;:-")
    parts = head + (sep + desc if desc else "")
    if tail:
        parts = parts.rstrip(".") + ". " + tail
    return parts[:LIMIT]


def build_sos(lat=None, lon=None, people=None, vehicle=None, water_l=None, text="", checkin=None, store=True,
              node=None, graph=None, lang="ru", now=None):
    """Returns {"sms", "length", "status", "status_text", "checkin_at", "missing"}."""
    if (lat is None or lon is None) and node and graph is not None:
        c = graph.node_coords(node)
        if c:
            lon, lat = c[0], c[1]
    missing = []
    if lat is None or lon is None:
        missing.append("coordinates")
        return {"sms": None, "length": 0, "status": "need_coordinates", "status_text": STATUS["need_coordinates"][lang],
                "checkin_at": checkin, "missing": missing}
    lat, lon = float(lat), float(lon)
    head = f"SOS {abs(lat):.5f}{'N' if lat >= 0 else 'S'} {abs(lon):.5f}{'E' if lon >= 0 else 'W'}"
    bits = []
    if people:
        bits.append(f"{int(people)} ppl")
    if vehicle:
        bits.append(latin(str(vehicle))[:24])
    if water_l is not None:
        w = float(water_l)
        bits.append(f"water {int(w) if w == int(w) else round(w, 1)}L")
    if bits:
        head += " " + ", ".join(bits) + "."
    tail = ""
    if checkin:
        try:
            dt = datetime.fromisoformat(str(checkin))
            tail = f"Back by {dt.strftime('%d.%m %H:%M')}"
        except ValueError:
            tail = f"Back by {latin(str(checkin))[:16]}"
    sms = _fit(head, latin(text), tail)
    rec = {"sms": sms, "length": len(sms), "status": "prepared", "status_text": STATUS["prepared"][lang],
           "checkin_at": checkin, "missing": missing, "created_at": (now or datetime.now(TZ)).isoformat(timespec="seconds")}
    if store:
        try:
            STATE.mkdir(parents=True, exist_ok=True)
            (STATE / "sos.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
    return rec
