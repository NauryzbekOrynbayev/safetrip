"""Build data/kb/places.jsonl from the OSM extract (data/raw/osm_poi_selected.tsv) and curated,
sourced enrichments (data/raw/enrichments.json).

Every record carries `sources` (name, url, date, licence). Every text field records its language
status: `source` (written from the cited source in that language), `translated` (machine/LLM
translation of the source text, pending native-speaker review) or `template` (generated from
structured source data such as OSM tags)."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OSM_DATE = "2026-11-28"  # Overpass (maps.mail.ru mirror) timestamp_osm_base 2026-11-28T11:29Z

KIND_TYPE = {
    "city": "city", "town": "settlement", "village": "settlement", "hamlet": "settlement", "sacred": "sacred_site",
    "nature": "nature", "viewpoint": "viewpoint", "attraction": "attraction", "protected": "protected_area",
    "water": "water", "museum": "museum", "medical": "medical", "emergency": "emergency", "lodging": "lodging",
    "fuel": "fuel",
}

TYPE_WORD = {
    "city": ("Қала", "Город", "City"), "settlement": ("Елді мекен", "Населённый пункт", "Settlement"),
    "sacred_site": ("Киелі орын", "Сакральный объект", "Sacred site"), "nature": ("Табиғи нысан", "Природный объект", "Natural site"),
    "viewpoint": ("Шолу нүктесі", "Смотровая точка", "Viewpoint"), "attraction": ("Көрікті жер", "Достопримечательность", "Attraction"),
    "protected_area": ("Ерекше қорғалатын табиғи аумақ", "Особо охраняемая природная территория", "Protected area"),
    "water": ("Су көзі", "Источник воды", "Water source"), "museum": ("Мұражай", "Музей", "Museum"),
    "medical": ("Медициналық мекеме", "Медицинское учреждение", "Medical facility"),
    "emergency": ("Шұғыл қызмет", "Экстренная служба", "Emergency service"), "lodging": ("Түнеу орны", "Место ночлега", "Lodging"),
    "fuel": ("Жанармай құю бекеті", "Автозаправочная станция", "Fuel station"),
}


def osm_url(osm):
    kind = {"n": "node", "w": "way", "r": "relation"}[osm[0]]
    return f"https://www.openstreetmap.org/{kind}/{osm[1:]}"


def parse_extra(s):
    out = {}
    for part in (s or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def hours_text(oh):
    if oh in ("24/7", "Mo-Su 00:00-00:00"):
        return {"ru": "Круглосуточно (24/7), по данным OSM.", "kk": "Тәулік бойы (24/7), OSM деректері бойынша.",
                "en": "Open 24/7 according to OSM."}
    return {"ru": f"Часы работы по данным OSM: {oh}.", "kk": f"OSM деректері бойынша жұмыс уақыты: {oh}.",
            "en": f"Opening hours according to OSM: {oh}."}


def main():
    enrich = json.loads((RAW / "enrichments.json").read_text(encoding="utf-8"))
    src_catalog = enrich["sources"]
    rows = list(csv.DictReader(open(RAW / "osm_poi_selected.tsv", encoding="utf-8"), delimiter="\t"))
    graph_nodes = set()
    gpath = ROOT / "data" / "geo" / "roads.geojson"
    if gpath.exists():
        g = json.loads(gpath.read_text(encoding="utf-8"))
        for ft in g["features"]:
            p = ft["properties"]
            if p.get("kind") == "node":
                graph_nodes.add(p["id"])
    out = []
    ids = set()
    for r in rows:
        pid = r["id"]
        assert pid not in ids, pid
        ids.add(pid)
        typ = KIND_TYPE[r["kind"]]
        extra = parse_extra(r.get("extra"))
        names = {"kk": [r["name_kk"]], "ru": [r["name_ru"]], "en": [r["name_en"]]}
        aliases = [a.strip() for a in (r.get("aliases") or "").split(",") if a.strip()]
        sources = [{"name": "OpenStreetMap", "url": osm_url(r["osm"]), "date": OSM_DATE, "license": "ODbL 1.0",
                    "osm_id": r["osm"]}]
        tw = TYPE_WORD[typ]
        fields = {}
        desc = {"kk": f"{tw[0]}: {r['name_kk']}, Маңғыстау облысы.", "ru": f"{tw[1]}: {r['name_ru']}, Мангистауская область.",
                "en": f"{tw[2]}: {r['name_en']}, Mangystau Region.",
                "lang_status": {"kk": "template", "ru": "template", "en": "template"}, "source": 0}
        if extra.get("description"):
            desc["ru"] += f" Описание в OSM: «{extra['description']}»."
            desc["en"] += f" OSM note: “{extra['description']}”."
        if extra.get("approx"):
            desc["ru"] += " Координаты в OSM помечены как приблизительные."
            desc["kk"] += " OSM-дегі координаттар шамамен берілген."
            desc["en"] += " OSM marks the location as approximate."
        fields["description"] = desc
        if extra.get("population"):
            p = extra["population"]
            fields["population"] = {"value": int(p), "ru": f"Население по данным OSM: {p} чел.",
                                    "kk": f"OSM деректері бойынша халқы: {p} адам.", "en": f"Population according to OSM: {p}.",
                                    "lang_status": {"kk": "template", "ru": "template", "en": "template"}, "source": 0}
        if extra.get("ele"):
            e = extra["ele"]
            fields["elevation"] = {"value": float(e), "ru": f"Высота по данным OSM: {e} м.", "kk": f"OSM бойынша биіктігі: {e} м.",
                                   "en": f"Elevation according to OSM: {e} m.",
                                   "lang_status": {"kk": "template", "ru": "template", "en": "template"}, "source": 0}
        if extra.get("opening_hours"):
            h = hours_text(extra["opening_hours"])
            h.update({"value": extra["opening_hours"], "lang_status": {"kk": "template", "ru": "template", "en": "template"},
                      "source": 0})
            fields["hours"] = h
        if typ == "fuel":
            kinds = [k for k, lab in (("diesel", "ДТ"), ("octane_92", "АИ-92"), ("lpg", "газ (LPG)")) if extra.get(k) == "yes"]
            if kinds:
                ru = ", ".join({"diesel": "дизель", "octane_92": "АИ-92", "lpg": "газ (LPG)"}[k] for k in kinds)
                kk = ", ".join({"diesel": "дизель", "octane_92": "АИ-92", "lpg": "газ (LPG)"}[k] for k in kinds)
                en = ", ".join({"diesel": "diesel", "octane_92": "92 octane", "lpg": "LPG"}[k] for k in kinds)
                fields["fuel_types"] = {"value": kinds, "ru": f"Виды топлива по данным OSM: {ru}.",
                                        "kk": f"OSM бойынша жанармай түрлері: {kk}.", "en": f"Fuel types according to OSM: {en}.",
                                        "lang_status": {"kk": "template", "ru": "template", "en": "template"}, "source": 0}
            if extra.get("brand"):
                fields["brand"] = {"value": extra["brand"], "ru": f"Бренд: {extra['brand']}.", "kk": f"Бренд: {extra['brand']}.",
                                   "en": f"Brand: {extra['brand']}.",
                                   "lang_status": {"kk": "template", "ru": "template", "en": "template"}, "source": 0}
        if extra.get("wikipedia"):
            lang, title = extra["wikipedia"].split(":", 1)
            sources.append({"name": f"Wikipedia ({lang})", "url": f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}",
                            "date": OSM_DATE, "license": "CC BY-SA 4.0", "note": "linked from the OSM object"})
        # curated, sourced enrichments
        e = enrich["places"].get(pid)
        if e:
            for sref in e.get("sources", []):
                s = dict(src_catalog[sref])
                s["ref"] = sref
                sources.append(s)
            for fname, fval in e.get("fields", {}).items():
                fv = dict(fval)
                if "source" in fv and isinstance(fv["source"], str):
                    fv["source"] = next(i for i, s in enumerate(sources) if s.get("ref") == fv["source"])
                fields[fname] = fv
            aliases += [a for a in e.get("aliases", []) if a not in aliases]
            if e.get("type"):
                typ = e["type"]
        rec = {"id": pid, "names": names, "aliases": aliases, "coordinates": [float(r["lon"]), float(r["lat"])],
               "type": typ, "osm_kind": r["kind"], "sources": sources, "fields": fields,
               "confidence": "medium" if extra.get("approx") else ("high" if e else "medium")}
        if pid in graph_nodes:
            rec["node"] = pid
        out.append(rec)
    # records that are not OSM objects (official services)
    for pid, e in enrich.get("extra_records", {}).items():
        rec = dict(e)
        rec["id"] = pid
        rec["sources"] = [dict(src_catalog[s], ref=s) for s in e["sources"]]
        for fv in rec["fields"].values():
            if isinstance(fv.get("source"), str):
                fv["source"] = next(i for i, s in enumerate(rec["sources"]) if s["ref"] == fv["source"])
        out.append(rec)
    dst = ROOT / "data" / "kb" / "places.jsonl"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "w", encoding="utf-8") as fh:
        for rec in out:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{len(out)} places -> {dst}", file=sys.stderr)


if __name__ == "__main__":
    main()
