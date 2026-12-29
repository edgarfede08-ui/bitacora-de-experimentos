"""Catálogo por técnica y metadatos de adquisición, sin asignaciones retrospectivas."""

import hashlib
import json
import math

DEFAULTS = [
    ("Cary 5000 - Agilent Technologies", ["UV-Vis"]),
    ("V-700 - JASCO", ["UV-Vis"]),
    ("SILVER-NOVA TE - StellarNet", ["PL"]),
    ("FLS1000 - Edinburgh Instruments", ["PL"]),
    ("Paragon 1000 - Perkin Elmer (ATR)", ["FTIR"]),
    ("Titan G² 80-300 - FEI", ["TEM", "SAED"]),
    ("Nova NanoSEM 200 - FEI", ["SEM", "EDS"]),
    ("SU8020 - HITACHI", ["SEM", "EDS"]),
]


def techniques(kind):
    s = str(kind).upper().replace(" ", "").replace("-", "")
    if "PLQY" in s or "UV" in s and "PL" in s:
        return ["UV-Vis", "PL"]
    if "TEM" in s and "SAED" in s:
        return ["TEM", "SAED"]
    for key in ("SAED", "TEM", "SEM", "EDS", "FTIR", "XPS", "PL"):
        if key in s:
            return [key]
    return ["UV-Vis"] if "UV" in s else [str(kind).strip()]


def catalog(db):
    db.execute("CREATE TABLE IF NOT EXISTS equipment(id TEXT PRIMARY KEY,data TEXT NOT NULL)")
    rows = [json.loads(r[0]) for r in db.execute("SELECT data FROM equipment")]
    names = {r["name"].casefold() for r in rows}
    for name, kinds in DEFAULTS:
        if name.casefold() not in names:
            item = dict(id="eq-" + hashlib.sha256(name.encode()).hexdigest()[:12], name=name,
                        techniques=kinds, profile="Automatic", notes="Catálogo del laboratorio; confirmar uso en cada medición.")
            db.execute("INSERT INTO equipment VALUES (?,?)", (item["id"], json.dumps(item, ensure_ascii=False)))
            rows.append(item)
    return rows


def normalize(store, event):
    """Valida la selección; preserva texto libre histórico si no hay IDs nuevos."""
    if "equipment_ids" in event:
        ids = event["equipment_ids"]
        if not isinstance(ids, list) or len(ids) > 20 or any(not isinstance(i, str) for i in ids) or len(ids) != len(set(ids)):
            raise ValueError("Selecciona un conjunto válido de equipos.")
        with store.db() as db:
            available = {e["id"]: e for e in catalog(db)}
        allowed = set(techniques(event.get("kind", "")))
        selected = []
        for ident in ids:
            eq = available.get(ident)
            if not eq:
                raise ValueError("El equipo seleccionado ya no está registrado.")
            if eq.get("techniques") and not allowed.intersection(eq["techniques"]):
                raise ValueError("El equipo no corresponde a la técnica seleccionada: " + eq["name"])
            selected.append(dict(id=ident, name=eq["name"], techniques=eq.get("techniques", [])))
        event["equipment"] = selected
        event["equipment_id"] = ids[0] if ids else ""
        if selected:
            event["instrument"] = "; ".join(e["name"] for e in selected)
    for key in ("laser_source", "laser_pulses", "laser_power_unit"):
        if key in event and (not isinstance(event[key], str) or len(event[key]) > 2000):
            raise ValueError("Revisa las condiciones de excitación.")
    if event.get("laser_power") not in (None, ""):
        try:
            value = float(event["laser_power"])
        except (ValueError, TypeError):
            raise ValueError("La potencia debe ser numérica.") from None
        if isinstance(event["laser_power"], bool) or not math.isfinite(value) or value <= 0:
            raise ValueError("La potencia debe ser positiva.")
        event["laser_power"] = value
        if event.get("laser_power_unit") not in ("W", "mW", "µW", "uW", "W/cm²", "mW/cm²"):
            raise ValueError("Indica la unidad de potencia.")
    if "tracking_mode" in event and event["tracking_mode"] not in ("single", "time_series"):
        raise ValueError("Selecciona medición única o seguimiento en el tiempo.")


def laser_rows(event):
    rows = []
    for label, key in [("Fuente de excitación", "laser_source"), ("Pulsos / régimen", "laser_pulses")]:
        if event.get(key):
            rows.append((label, event[key]))
    if event.get("laser_power") not in (None, ""):
        rows.append(("Potencia", str(event["laser_power"]) + " " + event.get("laser_power_unit", "")))
    return rows
