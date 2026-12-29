"""Fotos opcionales del protocolo, separadas de caracterizaciones científicas."""

from pathlib import Path


def event_id(store, record_id, category):
    if category not in ("sintesis", "bitacora"):
        raise ValueError("Selecciona foto de síntesis o de bitácora.")
    with store.lock:
        d = store.get(record_id)
        kind = "Foto de síntesis" if category == "sintesis" else "Foto de bitácora"
        old = next(
            (
                e
                for e in d["events"]
                if e.get("activity_type") == "documentacion_protocolo"
                and e.get("media_category") == category
            ),
            None,
        )
        if old:
            return old["id"]
        updated = store.event(
            record_id,
            dict(
                kind=kind,
                date="",
                legacy=True,
                sample=d["samples"][0]["id"],
                activity_type="documentacion_protocolo",
                media_category=category,
                notes="Documentación opcional del protocolo. La ficha puede usarse sin fotografía.",
            ),
        )
        return updated["events"][-1]["id"]


def images(record):
    ids = {
        e["id"]
        for e in record["events"]
        if e.get("activity_type") == "documentacion_protocolo"
    }
    return [
        f
        for f in record["files"]
        if f["event"] in ids
        and Path(f["name"]).suffix.lower()
        in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".pdf")
    ]
