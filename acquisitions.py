"""Adquisiciones lógicas: muestras canónicas, fechas con procedencia y réplicas."""

import re
import unicodedata
from datetime import date, datetime
from zoneinfo import ZoneInfo
import organization

MONTHS = (
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
)
GENERATED = {
    "preview",
    "notebook",
    "method",
    "manifest",
    "figure",
    "analysis",
    "analysis_input",
    "report",
    "collection_manifest",
    "extension_manifest",
    "extension_result",
    "ticket",
}
IMAGES = {".tif", ".tiff", ".png", ".jpg", ".jpeg", ".bmp"}


def technique(kind):
    text = (
        unicodedata.normalize("NFKD", kind)
        .encode("ascii", "ignore")
        .decode()
        .lower()
        .replace("-", "")
        .replace(" ", "")
    )
    if "plqy" in text or "quantum" in text:
        return "PLQY"
    if text.startswith(("uvvis", "uv")):
        return "UV-Vis"
    if text.startswith("pl"):
        return "PL-T" if "temperatura" in text else "PL"
    for name in ("XPS", "FTIR", "TEM", "SEM", "EDS"):
        if text.startswith(name.lower()):
            return name
    return kind


def raw_files(record, event_ids):
    from pathlib import Path

    return [
        f
        for f in record["files"]
        if f["event"] in event_ids
        and f.get("role") not in GENERATED
        and Path(f["name"]).suffix.lower() not in (".nb", ".wl")
    ]


def dates_in_name(name):
    values = []
    for match in re.finditer(r"(?<!\d)(\d{1,2})[-_](\d{1,2})[-_](20\d{2})(?!\d)", name):
        day, month, year = map(int, match.groups())
        try:
            values.append((match.start(), date(year, month, day).isoformat()))
        except ValueError:
            pass
    for match in re.finditer(
        r"(?<!\d)(\d{1,2})(" + "|".join(MONTHS) + r")(20\d{2}|\d{2})(?!\d)",
        name.lower(),
    ):
        day, month, year = match.groups()
        year = int(year) + (2000 if len(year) == 2 else 0)
        try:
            values.append(
                (
                    match.start(),
                    date(year, MONTHS.index(month) + 1, int(day)).isoformat(),
                )
            )
        except ValueError:
            pass
    return [v for _, v in sorted(values)]


def measurement_date(record, event):
    er = organization.rules(record)["event_rules"].get(event["id"], {})
    declared = er.get("date") or event.get("date", "")
    sid = organization.canonical(record, er.get("sample") or event.get("sample"))
    sample = next((s for s in record["samples"] if s["id"] == sid), {})
    root = max(record.get("date", ""), sample.get("date", ""))
    if declared and (not root or declared >= root):
        return dict(
            date=declared,
            basis=(
                "confirmada"
                if er.get("date_confirmed", True)
                else "declarada por revisar"
            ),
            confirmed=er.get("date_confirmed", True),
        )
    if event.get("date_status") == "ambiguous":
        return dict(
            date="",
            basis="fecha instrumental ambigua: " + str(event.get("date_raw", "")),
            confirmed=False,
        )
    today = datetime.now(ZoneInfo("America/Mexico_City")).date().isoformat()
    suggestions = set()
    conflicts = [declared] if declared else []
    for f in raw_files(record, [event["id"]]):
        candidates = dates_in_name(f["name"])
        valid = [d for d in candidates if (not root or d >= root) and d <= today]
        if valid:
            suggestions.add(valid[-1])
        elif candidates:
            conflicts.extend(candidates)
    if len(suggestions) == 1:
        return dict(
            date=next(iter(suggestions)),
            basis="nombre de archivo; confirmar",
            confirmed=False,
        )
    return dict(
        date="",
        basis=(
            "fechas contradictorias"
            if len(suggestions) > 1 or conflicts
            else "sin fecha de medición"
        ),
        confirmed=False,
    )


def short_date(value, year=False):
    if not value:
        return "NoDate"
    d = date.fromisoformat(value)
    return f"{d.day:02d}{MONTHS[d.month-1]}" + (f"{d.year%100:02d}" if year else "")


def groups(record, include_unassigned=False):
    grouped = {}
    event_rules = organization.rules(record)["event_rules"]
    for index, e in enumerate(record["events"]):
        rule = event_rules.get(e["id"], {})
        sid = rule.get("sample") or e.get("sample")
        sid = organization.canonical(record, sid)
        excluded = (
            rule.get("status") == "unassigned"
            or organization.sample_status(record, rule.get("sample") or e.get("sample"))
            == "unassigned"
        )
        if excluded and not include_unassigned:
            continue
        if e.get("output_sample_id") or e.get("activity_type") in (
            "purificacion",
            "preparacion_muestra",
            "documentacion_protocolo",
        ):
            continue
        info = measurement_date(record, e)
        kind = technique(e["kind"])
        # Fechas distintas siguen su secuencia. Las adquisiciones de la misma
        # muestra/técnica/día (incluido NoDate) se conservan como réplicas.
        key = (sid, kind, info["date"], excluded)
        if key not in grouped:
            grouped[key] = dict(
                sample_id=sid,
                kind=kind,
                date=info["date"],
                date_basis=info["basis"],
                date_confirmed=info["confirmed"],
                events=[],
                event_ids=[],
                excluded=excluded,
                index=index,
            )
        grouped[key]["date_confirmed"] = (
            grouped[key]["date_confirmed"] and info["confirmed"]
        )
        if info["basis"] not in grouped[key]["date_basis"].split(" / "):
            grouped[key]["date_basis"] += " / " + info["basis"]
        grouped[key]["events"].append(e)
        grouped[key]["event_ids"].append(e["id"])
    result = list(grouped.values())
    for group in result:
        group["id"] = "e_" + record["id"] + "_" + group["event_ids"][0]
        group["title"] = (
            group["kind"]
            + "-"
            + short_date(record.get("date", ""))
            + "-"
            + short_date(group["date"], True)
        )
        group["replicates"] = len(group["event_ids"])
        group["files"] = raw_files(record, group["event_ids"])
    return sorted(
        result,
        key=lambda g: (g["sample_id"], g["kind"], g["date"] or "9999", g["index"]),
    )
