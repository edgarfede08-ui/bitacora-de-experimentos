"""Proyección de síntesis para el mismo motor local Archify usado en Servinorte."""

import genealogy
import functools
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
LABELS = {
    "observation": "Observación",
    "record": "Síntesis / registro",
    "sample": "Muestra",
    "event": "Caracterización / seguimiento",
    "file": "Archivo",
}


def model(records, selected="", search="", include_files=False, scope="lineage"):
    if scope not in ("record", "lineage", "branch"):
        raise ValueError("Ámbito de mapa inválido.")
    if scope in ("record", "branch") and not selected and records:
        raise ValueError("Selecciona una síntesis para ver su mapa.")
    if scope == "branch":
        from branch_projection import project

        return project(records, selected, include_files)
    by_id = {d["id"]: d for d in records}
    chosen = set()
    if selected:
        if selected not in by_id:
            raise ValueError("Selecciona un experimento existente.")
        chosen.add(selected)
        # Descendencia completa: un coloide puede convertirse en semilla varias veces.
        changed = scope in ("lineage", "branch")
        while changed:
            changed = False
            for d in records:
                if d["id"] not in chosen and any(
                    p in chosen for p in genealogy.parents(d)
                ):
                    chosen.add(d["id"])
                    changed = True
    else:
        chosen = set(by_id)
    if search.strip():
        terms = search.casefold().split()
        chosen = {
            id
            for id in chosen
            if all(
                t in json.dumps(by_id[id], ensure_ascii=False).casefold() for t in terms
            )
        }
    pending = list(chosen) if scope == "lineage" else []
    while pending:
        ident = pending.pop()
        for parent in genealogy.parents(by_id[ident]):
            if parent in by_id and parent not in chosen:
                chosen.add(parent)
                pending.append(parent)
    nodes = []

    def add(id, parent, kind, title, date, record_id, detail="", **extra):
        nodes.append(
            dict(
                id=id,
                parent=parent,
                kind=kind,
                title=title,
                date=date or "",
                record_id=record_id,
                detail=detail,
                **extra,
            )
        )

    for d in sorted(
        (by_id[id] for id in chosen), key=lambda x: (x["date"] or "9999", x["id"])
    ):
        rid = "r_" + d["id"]
        origins = genealogy.parents(d)
        parent = (
            next((p for p in origins if p in chosen), "")
            if scope == "branch"
            else origins[0] if origins else ""
        )
        link = next(
            (x for x in d.get("precursor_links", []) if x["record_id"] == parent), {}
        )
        parent_node = (
            ("e_" + parent + "_" + link["event_id"])
            if link.get("event_id")
            else (
                ("s_" + parent + "_" + link["sample_id"])
                if link.get("sample_id")
                else "r_" + parent
            )
        )
        add(
            rid,
            parent_node if parent in chosen else None,
            "record",
            d["name"],
            d["date"],
            d["id"],
            "\n".join(
                [
                    d.get("conditions", ""),
                    d.get("observations", ""),
                    d.get("review", ""),
                ]
            ),
            status=d.get("status", ""),
            category=d.get("category", "sintesis"),
            precursors=origins,
            observation=d.get("observations")
            or (d.get("notes", "") if d.get("category") != "archivo" else ""),
            origin_mode=d.get("origin_mode", ""),
        )
        sample_ids = {s["id"] for s in d["samples"]}
        for s in d["samples"]:
            add(
                "s_" + d["id"] + "_" + s["id"],
                (
                    "e_" + d["id"] + "_" + s["origin_event_id"]
                    if s.get("origin_event_id")
                    else (
                        "s_" + d["id"] + "_" + s["parent"]
                        if s.get("parent") in sample_ids
                        else rid
                    )
                ),
                "sample",
                s["name"],
                s.get("date", ""),
                d["id"],
                s.get("conditions", "") + "\n" + s.get("notes", ""),
                sample_id=s["id"],
                observation=s.get("notes", "") if not s.get("origin_event_id") else "",
                origin_mode=s.get("origin_mode", ""),
            )
        event_ids = {e["id"] for e in d["events"]}
        event_parents = genealogy.event_parents(d)
        for e in d["events"]:
            add(
                "e_" + d["id"] + "_" + e["id"],
                (
                    "e_" + d["id"] + "_" + event_parents[e["id"]]
                    if event_parents.get(e["id"])
                    else (
                        "s_" + d["id"] + "_" + e["sample"]
                        if e.get("sample") in sample_ids
                        else rid
                    )
                ),
                "event",
                e["kind"],
                e.get("date", ""),
                d["id"],
                e.get("conditions", "") + "\n" + e.get("notes", ""),
                event_id=e["id"],
                sample_id=e.get("output_sample_id") or e["sample"],
                activity_type=e.get("activity_type", "caracterizacion"),
                origin_mode=e.get("origin_mode", ""),
                observation=e.get("observations")
                or (e.get("notes", "") if e["kind"] != "Archivo histórico" else ""),
                attachment_count=sum(f["event"] == e["id"] for f in d["files"]),
                notebook_count=sum(
                    f["event"] == e["id"] and f["name"].lower().endswith(".nb")
                    for f in d["files"]
                ),
            )
        if include_files:
            for f in d["files"]:
                # La carga del archivo no se presenta como fecha de medida.
                add(
                    "f_" + d["id"] + "_" + f["id"],
                    (
                        "e_" + d["id"] + "_" + f["event"]
                        if f["event"] in event_ids
                        else rid
                    ),
                    "file",
                    f["name"],
                    "",
                    d["id"],
                    "Fecha de medida no inferida de la carga.\nSHA-256: " + f["sha256"],
                    file_id=f["id"],
                )
    lookup = {n["id"]: n for n in nodes}
    for n in nodes:
        seen = set()
        current = n
        while current["parent"]:
            if current["id"] in seen:
                raise ValueError("Hay un ciclo de muestras o lotes en el catálogo.")
            seen.add(current["id"])
            if current["parent"] not in lookup:
                raise ValueError("Falta el origen de un nodo del mapa.")
            current = lookup[current["parent"]]
    return dict(
        nodes=nodes,
        record_count=len(chosen),
        undated=sum(not n["date"] for n in nodes),
        scope=scope,
    )


def node_label(node):
    if node["kind"] == "record" and node.get("category") == "archivo":
        return "Archivo por revisar"
    if node["kind"] == "record" and node.get("category") == "referencia":
        return "Referencia"
    if node["kind"] == "event" and node["title"] == "Archivo histórico":
        return "Archivo histórico"
    if node.get("origin_mode") == "as_received":
        return "As received"
    if node["kind"] == "event":
        activity = node.get("activity_type", "caracterizacion")
        return {
            "purificacion": "Purificación",
            "preparacion_muestra": "Preparación de muestra",
            "caracterizacion": "Caracterización",
        }.get(activity, activity.replace("custom:", ""))
    return LABELS[node["kind"]]


def candidate(data, mode="tree"):
    meta = dict(
        title="Bitácora · Síntesis y seguimiento",
        locale="es",
        output="mapa.html",
        quality_profile="showcase",
    )
    if mode == "tree":
        nodes = [
            dict(
                id="biblioteca",
                label="Bitácora de síntesis",
                sublabel=f'{data["record_count"]} registros · relaciones documentadas',
            )
        ]
        children = {}
        for node in data["nodes"]:
            children.setdefault(node["parent"], []).append(node)
        ordered = []
        stack = list(
            reversed(
                sorted(
                    children.get(None, []), key=lambda n: (n["date"] or "9999", n["id"])
                )
            )
        )
        while stack:
            node = stack.pop()
            ordered.append(node)
            stack.extend(
                reversed(
                    sorted(
                        children.get(node["id"], []),
                        key=lambda n: (n["date"] or "9999", n["id"]),
                    )
                )
            )
        nodes += [
            dict(
                id=n["id"],
                parent=n["parent"] or "biblioteca",
                label=n["title"],
                sublabel=(n["date"] or "Fecha por confirmar") + " · " + node_label(n),
            )
            for n in ordered
        ]
        if data.get("scope") in ("record", "branch") and data["nodes"]:
            origin = next(
                n["id"]
                for n in data["nodes"]
                if n["kind"] == "record" and not n["parent"]
            )
            nodes = nodes[1:]
            for node in nodes:
                if node["id"] == origin:
                    node.pop("parent", None)
        if not data["nodes"]:
            nodes = (
                [dict(id="empty", label="Añade tu primera síntesis")]
                if data.get("scope") == "branch"
                else nodes
                + [dict(id="empty", parent="biblioteca", label="Sin coincidencias")]
            )
        cards = data.get("scope") == "branch"
        if cards:
            # Archify calcula el árbol; el visor presenta contenido y botones.
            for n in nodes:
                if n["id"] != "empty":
                    n["label"] = "Registro"
                    n.pop("sublabel", None)
        return dict(
            schema_version=1,
            diagram_type="tree",
            meta=meta,
            layout=dict(
                direction="right",
                nodeW=280 if cards else 180,
                nodeMaxW=280 if cards else 260,
                cardHeight=176 if cards else 0,
                gapX=110 if cards else 70,
                gapY=75 if cards else 85,
            ),
            nodes=nodes,
        )
    if mode != "timeline":
        raise ValueError("Vista de mapa no válida.")
    events = []
    for n in data["nodes"]:
        if not n["date"]:
            continue
        events.append(
            dict(
                id=n["id"],
                at=datetime.fromisoformat(n["date"])
                .replace(tzinfo=ZoneInfo("America/Mexico_City"))
                .isoformat(timespec="seconds"),
                title=n["title"],
                detail=node_label(n)
                + " · "
                + n["date"]
                + "\nLa posición usa el día civil; 00:00 no es una hora experimental registrada.",
                lane="r_" + n["record_id"],
                kind="default",
            )
        )
    if not events:
        raise ValueError(
            "No hay fechas confirmadas para construir esta cronología. Usa el mapa de ramas."
        )
    meta.update(evidence="observed", timezone="America/Mexico_City")
    return dict(
        schema_version=1,
        diagram_type="timeline",
        meta=meta,
        layout=dict(
            width=1100,
            breaks="auto",
            cardWidth=280 if data.get("scope") == "branch" else 0,
            cardHeight=176 if data.get("scope") == "branch" else 0,
        ),
        lanes=[
            dict(id=n["id"], label=n["title"])
            for n in data["nodes"]
            if n["kind"] == "record"
        ],
        events=events,
    )


def node_runtime():
    for path in [
        os.environ.get("BITACORA_NODE", ""),
        shutil.which("node") or "",
        str(
            Path.home()
            / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
        ),
    ]:
        if path and Path(path).is_file() and os.access(path, os.X_OK):
            return path
    raise ValueError(
        "Archify necesita Node.js 18 o posterior. Indica su ruta con BITACORA_NODE."
    )


@functools.lru_cache(maxsize=4)
def _render(encoded, mode):
    data = json.loads(encoded)
    spec = candidate(data, mode)
    with tempfile.TemporaryDirectory(prefix="bitacora-archify-") as tmp:
        folder = Path(tmp)
        source = folder / "candidate.json"
        source.write_text(json.dumps(spec, ensure_ascii=False))
        output = folder / "mapa.html"
        renderer = HERE / f"vendor/archify/archify/renderers/{mode}/render-{mode}.mjs"
        process = subprocess.run(
            [node_runtime(), str(renderer), str(source), str(output)],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=60,
            env={**os.environ, "ARCHIFY_QUALITY_PROFILE": "showcase"},
        )
        if process.returncode:
            raise ValueError(
                "Archify no pudo generar la vista: "
                + (process.stderr or process.stdout)[-2000:]
            )
        html = output.read_text()
    from canvas_html import wrap

    return wrap(html, data)


def render(
    records,
    selected="",
    search="",
    include_files=False,
    mode="tree",
    scope="lineage",
    journal=None,
):
    data = model(records, selected, search, include_files, scope)
    if journal:
        data["journal"] = journal
    return {
        "mode": mode,
        "model": data,
        "html": _render(json.dumps(data, ensure_ascii=False, sort_keys=True), mode),
    }
