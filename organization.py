"""Organización revisable de productos, lavados y adquisiciones históricas.

Las reglas de presentación son independientes de las fichas y de los originales.
"""

import json
import re
from datetime import date


def seed(record):
    rules = {}
    samples = record["samples"]
    mother = next(
        (s["id"] for s in samples if not s.get("parent")),
        samples[0]["id"] if samples else "",
    )
    target = "cspbbr3tms2s23jul26" in re.sub("[^a-z0-9]", "", record["name"].lower())
    if target:
        rules[mother] = dict(label="TMS2S · coloide madre / sin lavar", role="product")
        for s in samples:
            label = s["name"].split(" (origen por confirmar)")[0]
            if label in ("TMS2S", "TMS2S #02"):
                rules[s["id"]] = dict(
                    canonical=mother, role="mother_alias", label=label
                )
            elif label.startswith("Ref_") or "22jul2026" in label:
                rules[s["id"]] = dict(
                    status="unassigned",
                    label=label,
                    reason="Asociación histórica sin confirmar. Esta síntesis no produjo una referencia según la aclaración del usuario.",
                )
            elif "Et-" in label:
                rules[s["id"]] = dict(
                    role="wash",
                    label=label.replace("CsPbBr3-TMS-XPS-", ""),
                    parent=mother,
                )
                if "#2" in label:
                    rules[s["id"]]["role"] = "unconfirmed"
                    rules[s["id"]][
                        "reason"
                    ] = "Confirmar si #2 es otro lavado o una repetición de la medición de Et-1--AC-2; la etiqueta original se conserva."
    return dict(
        _revision=0,
        sample_rules=rules,
        event_rules={},
        expected_washes=3 if target else None,
    )


def read(store, record):
    with store.db() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS organization(record_id TEXT PRIMARY KEY,data TEXT NOT NULL)"
        )
        row = db.execute(
            "SELECT data FROM organization WHERE record_id=?", (record["id"],)
        ).fetchone()
    return json.loads(row[0]) if row else seed(record)


def projected_records(store, records=None):
    import acquisitions

    output = []
    for d in (records if records is not None else store.records_with_lineage()):
        d = dict(d, _organization=read(store, d))
        d["_measurements"] = [
            {
                k: g[k]
                for k in (
                    "id",
                    "event_ids",
                    "sample_id",
                    "kind",
                    "title",
                    "date",
                    "date_basis",
                    "date_confirmed",
                    "replicates",
                )
            }
            for g in acquisitions.groups(d)
        ]
        output.append(d)
    return output


def rules(record):
    return record.get("_organization") or seed(record)


def canonical(record, sample_id):
    config = rules(record)
    seen = set()
    while config["sample_rules"].get(sample_id, {}).get("canonical"):
        if sample_id in seen:
            raise ValueError("Las equivalencias de muestras forman un ciclo.")
        seen.add(sample_id)
        sample_id = config["sample_rules"][sample_id]["canonical"]
    return sample_id


def sample_rule(record, sample_id):
    return rules(record)["sample_rules"].get(sample_id, {})


def sample_status(record, sample_id):
    source = sample_id
    seen = set()
    while source and source not in seen:
        seen.add(source)
        if sample_rule(record, source).get("status") == "unassigned":
            return "unassigned"
        source = sample_rule(record, source).get("canonical")
    return "active"


def save(store, payload):
    from core import encode

    d = store.get(payload["id"])
    old = read(store, d)
    if payload.get("_revision") != old["_revision"]:
        raise ValueError("La organización cambió. Recarga antes de guardar.")
    samples = {s["id"]: s for s in d["samples"]}
    events = {e["id"]: e for e in d["events"]}
    sr = payload.get("sample_rules", {})
    er = payload.get("event_rules", {})
    if not isinstance(sr, dict) or not isinstance(er, dict):
        raise ValueError("Reglas de organización inválidas.")
    result = dict(
        _revision=old["_revision"] + 1,
        sample_rules={},
        event_rules={},
        expected_washes=payload.get("expected_washes"),
    )
    expected = result["expected_washes"]
    if expected is not None and (
        isinstance(expected, bool)
        or not isinstance(expected, int)
        or not 0 <= expected <= 100
    ):
        raise ValueError("Número previsto de lavados inválido.")
    for sid, row in sr.items():
        if sid not in samples or not isinstance(row, dict):
            raise ValueError("Muestra de organización inexistente.")
        row = {
            k: v
            for k, v in row.items()
            if k in ("label", "role", "status", "canonical", "parent", "reason")
        }
        if any(not isinstance(v, str) or len(v) > 2000 for v in row.values()):
            raise ValueError("El texto de la muestra no es válido.")
        if row.get("status", "active") not in ("active", "unassigned"):
            raise ValueError("Estado de muestra inválido.")
        if row.get("role", "product") not in (
            "product",
            "wash",
            "preparation",
            "mother_alias",
            "unconfirmed",
        ):
            raise ValueError("Tipo de muestra inválido.")
        for key in ("canonical", "parent"):
            if row.get(key) and (row[key] not in samples or row[key] == sid):
                raise ValueError("Origen o equivalencia de muestra inválidos.")
        result["sample_rules"][sid] = row
    proposed = dict(d, _organization=result)
    for sid in samples:
        canonical(proposed, sid)
        seen = set()
        current = sid
        while current:
            if current in seen:
                raise ValueError("La organización produciría un ciclo entre muestras.")
            seen.add(current)
            current = (
                result["sample_rules"]
                .get(current, {})
                .get("parent", samples[current].get("parent"))
            )
    # Comprobar también el grafo resultante al reunir etiquetas equivalentes.
    parents = {}
    for sid, sample in samples.items():
        if canonical(proposed, sid) != sid:
            continue
        parent = result["sample_rules"].get(sid, {}).get("parent", sample.get("parent"))
        parents[sid] = canonical(proposed, parent) if parent else ""
        if (
            sample_status(proposed, sid) == "active"
            and parent
            and sample_status(proposed, parent) == "unassigned"
        ):
            raise ValueError(
                "Una muestra activa no puede depender de un origen por revisar. Confirma o corrige su origen."
            )
    for sid in parents:
        seen = set()
        current = sid
        while current:
            if current in seen:
                raise ValueError(
                    "Las equivalencias y orígenes producirían un ciclo. Cambia también el origen del material canónico."
                )
            seen.add(current)
            current = parents.get(current, "")
    for eid, row in er.items():
        if eid not in events or not isinstance(row, dict):
            raise ValueError("Medición inexistente.")
        row = {
            k: v
            for k, v in row.items()
            if k in ("sample", "date", "date_confirmed", "status", "note")
        }
        if row.get("sample") and row["sample"] not in samples:
            raise ValueError("Muestra de medición inválida.")
        if row.get("date"):
            day = date.fromisoformat(row["date"]).isoformat()
            if d.get("date") and day < d["date"]:
                raise ValueError("La medición no puede preceder a la síntesis.")
            origin = row.get("sample") or events[eid].get("sample")
            origin = canonical(proposed, origin)
            if samples.get(origin, {}).get("date") and day < samples[origin]["date"]:
                raise ValueError(
                    "La medición no puede preceder a la preparación de su muestra."
                )
        if "date_confirmed" in row and not isinstance(row["date_confirmed"], bool):
            raise ValueError("Confirmación de fecha inválida.")
        if row.get("status", "active") not in ("active", "unassigned"):
            raise ValueError("Estado de medición inválido.")
        if row.get("note") and (
            not isinstance(row["note"], str) or len(row["note"]) > 2000
        ):
            raise ValueError("Nota de revisión inválida.")
        result["event_rules"][eid] = row
    with store.lock, store.db() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT data FROM organization WHERE record_id=?", (d["id"],)
        ).fetchone()
        current = json.loads(row[0])["_revision"] if row else 0
        if current != old["_revision"]:
            raise ValueError("La organización cambió. Recarga antes de guardar.")
        db.execute(
            "INSERT OR REPLACE INTO organization VALUES (?,?)",
            (d["id"], encode(result)),
        )
    return result
