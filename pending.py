"""Pendientes accionables, automáticos y manuales, separados del dato científico."""

import json
from pathlib import Path
import organization
import acquisitions


def ensure(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS pending_items(id TEXT PRIMARY KEY,data TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS pending_resolutions(id TEXT PRIMARY KEY,data TEXT NOT NULL)"
    )


def list_items(store):
    from journals import state

    info = state(store)
    jid = info["active"]
    records = [
        d
        for d in organization.projected_records(store)
        if info["members"].get(d["id"]) == jid
    ]
    out = []

    def add(ident, d, title, category, reason, steps, action, event="", sample=""):
        out.append(
            dict(
                id=ident,
                record_id=d["id"],
                record_name=d["name"],
                event_id=event,
                sample_id=sample,
                title=title,
                category=category,
                reason=str(reason),
                steps=steps,
                action=action,
                status="open",
                automatic=True,
                journal_id=jid,
            )
        )

    for d in records:
        config = organization.rules(d)
        for s in d["samples"]:
            if organization.sample_status(d, s["id"]) == "unassigned":
                add(
                    "association:" + d["id"] + ":" + s["id"],
                    d,
                    "Confirmar origen: " + s["name"].split(" (")[0],
                    "documento",
                    "Esta carpeta está apartada de las ramas activas porque su asociación no está confirmada.",
                    [
                        "Revisar el nombre, protocolo y documentos originales.",
                        "Identificar la síntesis o muestra real de origen.",
                        "Corregir la organización; no inventar una referencia o una fecha.",
                    ],
                    "organize",
                    sample=s["id"],
                )
            elif organization.sample_rule(d, s["id"]).get("reason"):
                add(
                    "identity:" + d["id"] + ":" + s["id"],
                    d,
                    "Revisar identificación: " + s["name"].split(" (")[0],
                    "documento",
                    organization.sample_rule(d, s["id"])["reason"],
                    [
                        "Contrastar la etiqueta con el registro de preparación y adquisición.",
                        "Si es la misma muestra, establecer Equivalente a; si es otro lavado, confirmar su identidad.",
                        "Guardar la organización y documentar la revisión.",
                    ],
                    "organize",
                    sample=s["id"],
                )
        for eid, rule in config["event_rules"].items():
            if rule.get("status") == "unassigned":
                add(
                    "event-association:" + d["id"] + ":" + eid,
                    d,
                    "Confirmar asociación de medición",
                    "documento",
                    rule.get("note")
                    or "La adquisición está apartada de las ramas activas.",
                    [
                        "Revisar su muestra y el registro del instrumento.",
                        "Corregir muestra, fecha y asociación en Organización.",
                    ],
                    "organize",
                    eid,
                )
        if d.get("review"):
            add(
                "review:" + d["id"],
                d,
                "Revisar la ficha y su documento fuente",
                "documento",
                d["review"],
                [
                    "Abrir la ficha y contrastar el documento de origen.",
                    "Corregir únicamente los valores confirmados.",
                    "Anotar qué se corrigió, o por qué el punto no aplica.",
                ],
                "record",
            )
        if d["category"] == "sintesis" and not any(
            e.get("activity_type") != "documentacion_protocolo" for e in d["events"]
        ):
            add(
                "tracking:" + d["id"],
                d,
                "Registrar el seguimiento previsto",
                "experimento",
                "La síntesis está registrada, pero todavía no hay actividades posteriores. No implica que sea obligatorio medirla.",
                [
                    "Decidir qué caracterización o preparación falta.",
                    "Si falta realizarla, crear un pendiente manual con sus pasos.",
                    "Cuando exista, registrar la actividad y adjuntar sus datos; si no aplica, dejarlo documentado.",
                ],
                "add",
            )
        expected = config.get("expected_washes")
        if expected is not None:
            actual = sum(
                organization.sample_rule(d, s["id"]).get("role") == "wash"
                and organization.canonical(d, s["id"]) == s["id"]
                and organization.sample_status(d, s["id"]) != "unassigned"
                for s in d["samples"]
            )
            if actual < expected:
                add(
                    "washes:" + d["id"],
                    d,
                    "Identificar " + str(expected - actual) + " lavado(s) pendiente(s)",
                    "experimento",
                    f"Se declararon {expected} lavados y hay {actual} identificados. No se crean muestras ficticias.",
                    [
                        "Confirmar si el lavado se realizó y cuál fue su etiqueta.",
                        "Registrar la muestra real o corregir el número previsto.",
                        "Enlazar sus caracterizaciones a esa muestra.",
                    ],
                    "organize",
                )
        for g in acquisitions.groups(d):
            e = g["events"][0]
            prefix = d["id"] + ":" + e["id"]
            if not g["date_confirmed"]:
                add(
                    "date:" + prefix,
                    d,
                    "Confirmar fecha de " + g["kind"],
                    "fecha",
                    (
                        "Fecha sugerida: " + g["date"] + ". "
                        if g["date"]
                        else "No se conoce una fecha coherente. "
                    )
                    + g["date_basis"],
                    [
                        "Buscar la fecha en el registro de adquisición o documento del instrumento.",
                        "Compararla con la síntesis y la preparación de muestra.",
                        "Confirmarla en Organización o conservar NoDate y explicar que no se dispone de ella.",
                    ],
                    "organize",
                    e["id"],
                )
            if g["kind"] == "PLQY" and g["files"] and d["category"] != "referencia":
                from measurement_summary import summary

                ticket = summary(store, d, g)
                if not any(
                    row[0] in ("PLQY calculado", "PLQY registrado")
                    for row in ticket["rows"]
                ):
                    add(
                        "plqy:" + prefix,
                        d,
                        "Completar el cálculo trazable de PLQY",
                        "datos",
                        "Hay fuentes adjuntas pero no un resultado de PLQY calculado y vinculado a este conjunto.",
                        [
                            "Identificar las diluciones de muestra y de Rodamina B, y sus absorbancias y áreas PL corregidas.",
                            "Confirmar excitación, blancos, solventes, índices de refracción y valor de referencia con su fuente.",
                            "Preparar la tabla estándar muestra/referencia y ejecutar Métodos → PLQY; revisar el ajuste y guardar el resultado.",
                        ],
                        "method_plqy",
                        e["id"],
                    )
            if g["replicates"] > 1 and not g["date"]:
                add(
                    "replicas:" + prefix,
                    d,
                    "Confirmar agrupación de adquisiciones sin fecha",
                    "documento",
                    "X"
                    + str(g["replicates"])
                    + " reúne adquisiciones de la misma muestra y técnica sin fecha conocida. No prueba que sean réplicas experimentales.",
                    [
                        "Consultar los detalles de X"
                        + str(g["replicates"])
                        + " y los archivos originales.",
                        "Confirmar las fechas para separar adquisiciones de días diferentes.",
                        "Si corresponden a otro material, corregir su muestra en Organización.",
                    ],
                    "organize",
                    e["id"],
                )
            if not g["files"]:
                add(
                    "data:" + prefix,
                    d,
                    "Adjuntar datos de " + g["kind"],
                    "datos",
                    "La actividad existe, pero no tiene archivos fuente.",
                    [
                        "Abrir el seguimiento.",
                        "Adjuntar el set completo de archivos originales.",
                        "Comprobar muestra, técnica y fecha antes de generar el notebook.",
                    ],
                    "attach",
                    e["id"],
                )
                continue
            attached = [f for f in d["files"] if f["event"] in g["event_ids"]]
            complete = False
            from collection_notebooks import current_fingerprint

            signature = current_fingerprint(store, d, g)
            for manifest in (
                f for f in attached if f.get("role") == "collection_manifest"
            ):
                try:
                    matches = (
                        json.loads(
                            store.filepath(d["id"], manifest["id"]).read_text()
                        ).get("fingerprint")
                        == signature
                    )
                except (ValueError, OSError):
                    matches = False
                if matches and any(
                    f.get("bundle") == manifest.get("bundle")
                    and f["name"] == "Conjunto.nb"
                    for f in attached
                ):
                    complete = True
                    break
            if not complete:
                raw_ids = {f["id"] for f in g["files"]}
                for packet in (
                    f for f in attached if f.get("role") == "extension_manifest"
                ):
                    try:
                        packet_data = json.loads(
                            store.filepath(d["id"], packet["id"]).read_text()
                        )
                    except (ValueError, OSError):
                        continue
                    covered = {
                        r["id"]
                        for r in packet_data.get("sources", [])
                        if r.get("record_id") == d["id"]
                    }
                    if raw_ids <= covered and any(
                        f.get("bundle") == packet.get("bundle")
                        and f["name"].startswith("Extension-")
                        and f["name"].endswith(".nb")
                        for f in attached
                    ):
                        complete = True
                        break
            if not complete:
                add(
                    "notebook:" + prefix,
                    d,
                    "Unificar el conjunto " + g["kind"] + " en un notebook",
                    "notebook",
                    "El conjunto no tiene un notebook unificado actual que incluya todos sus archivos.",
                    [
                        "Comprobar los archivos y las réplicas del conjunto.",
                        "Generar un único Conjunto.nb con sus secciones e inventario.",
                        "Abrir el notebook y revisar tablas, gráficas o imágenes.",
                    ],
                    "collection",
                    e["id"],
                )
            adapted_vgd = False
            for packet in (f for f in attached if f.get("role") == "extension_manifest"):
                try:
                    rows = json.loads(store.filepath(d["id"], packet["id"]).read_text()).get("sources", [])
                    adapted_vgd = adapted_vgd or any(row.get("adaptations") for row in rows)
                except (ValueError, OSError, TypeError):
                    pass  # El aviso de archivo ausente/corrupto se conserva.
            if not adapted_vgd and any(
                Path(f["name"]).suffix.lower() == ".vgd" for f in g["files"]
            ) and not any(
                Path(f["name"]).suffix.lower() in (".csv", ".txt", ".tsv", ".xlsx")
                for f in g["files"]
            ):
                add(
                    "format:" + prefix,
                    d,
                    "Preparar o revisar los espectros de " + g["kind"],
                    "datos",
                    "Hay VGD sin una adaptación numérica registrada. El programa XPS puede adaptar espectros unidimensionales Al Kα; las imágenes VGD permanecen como adjuntos.",
                    [
                        "Abrir Métodos → Programa XPS y elegir esta medición; se adaptan los VGD compatibles.",
                        "Revisar que Survey y regiones corresponden a esta muestra y confirmar C1s.",
                        "Si un formato VGD no está soportado, exportarlo desde Avantage a CSV/XLSX y adjuntarlo aquí.",
                    ],
                    "attach",
                    e["id"],
                )
            for f in g["files"]:
                path = store.safe_path(d, f["path"])
                if not path.exists():
                    add(
                        "file:" + d["id"] + ":" + f["id"],
                        d,
                        "Localizar archivo faltante: " + f["name"],
                        "datos",
                        "El catálogo conserva la referencia, pero falta su copia.",
                        [
                            "Consultar el respaldo y la ubicación original.",
                            "Restaurar la copia conservando su identidad y huella, o adjuntar una nueva versión.",
                        ],
                        "record",
                        e["id"],
                    )
    with store.db() as db:
        ensure(db)
        manual = [
            json.loads(r[0]) for r in db.execute("SELECT data FROM pending_items")
        ]
        resolutions = {
            r[0]: json.loads(r[1])
            for r in db.execute("SELECT id,data FROM pending_resolutions")
        }
    for item in out:
        if item["id"] in resolutions:
            item.update(resolutions[item["id"]])
    out.extend(p for p in manual if p["journal_id"] == jid)
    return sorted(
        out,
        key=lambda x: (
            x.get("status") in ("done", "dismissed"),
            x.get("due") or "9999",
            x["title"],
        ),
    )


def save(store, payload):
    from core import uid, now, encode
    from journals import state

    action = payload.get("action", "save")
    jid = state(store)["active"]
    with store.lock, store.db() as db:
        ensure(db)
        if action == "resolve":
            ident = payload.get("id")
            status = payload.get("status")
            note = payload.get("resolution", "")
            if (
                status not in ("open", "done", "dismissed", "blocked")
                or not isinstance(note, str)
                or len(note) > 3000
            ):
                raise ValueError("Estado o explicación inválidos.")
            if status in ("done", "dismissed") and not note.strip():
                raise ValueError(
                    "Explica qué resolviste o por qué no aplica; no se elimina el dato pendiente."
                )
            valid = next((i for i in list_items(store) if i["id"] == ident), None)
            if not valid:
                raise ValueError("Pendiente inexistente en esta bitácora.")
            result = dict(status=status, resolution=note, updated=now())
            if valid["automatic"]:
                db.execute(
                    "INSERT OR REPLACE INTO pending_resolutions VALUES (?,?)",
                    (ident, encode(result)),
                )
            else:
                db.execute(
                    "UPDATE pending_items SET data=? WHERE id=?",
                    (encode(dict(valid, **result)), ident),
                )
        elif action == "save":
            ident = payload.get("id") or uid()
            old = db.execute(
                "SELECT data FROM pending_items WHERE id=?", (ident,)
            ).fetchone()
            if old and json.loads(old[0])["journal_id"] != jid:
                raise ValueError("El pendiente pertenece a otra bitácora.")
            if payload.get("id") and not old:
                raise ValueError("Pendiente manual inexistente.")
            title = payload.get("title", "")
            steps = payload.get("steps", [])
            category = payload.get("category", "otro")
            rid = payload.get("record_id", "")
            if (
                not isinstance(title, str)
                or not title.strip()
                or len(title) > 200
                or not isinstance(steps, list)
                or len(steps) > 40
                or any(not isinstance(s, str) or len(s) > 1000 for s in steps)
            ):
                raise ValueError("Revisa el título y los pasos del pendiente.")
            if category not in ("datos", "experimento", "documento", "otro"):
                raise ValueError("Tipo de pendiente inválido.")
            if rid and state(store)["members"].get(rid) != jid:
                raise ValueError("El registro no pertenece a esta bitácora.")
            due = payload.get("due", "")
            if due:
                __import__("datetime").date.fromisoformat(due)
            result = dict(
                id=ident,
                journal_id=jid,
                title=title.strip(),
                category=category,
                reason=str(payload.get("reason", ""))[:3000],
                steps=steps,
                record_id=rid,
                status="open",
                due=due,
                action="manual",
                automatic=False,
                created=(json.loads(old[0]).get("created") if old else now()),
            )
            if old:
                original = json.loads(old[0])
                result.update(
                    {k: original[k] for k in ("status", "resolution") if k in original}
                )
                result["updated"] = now()
            db.execute(
                "INSERT OR REPLACE INTO pending_items VALUES (?,?)",
                (ident, encode(result)),
            )
        else:
            raise ValueError("Acción de pendientes inválida.")
    return result
