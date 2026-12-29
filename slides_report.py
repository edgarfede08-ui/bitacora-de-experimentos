"""Bitácora PDF 16:9, portada institucional, dos columnas y timelines vectoriales."""

import copy
import json
import math
import os
import shutil
import subprocess
import tempfile
import textwrap
import zipfile
from pathlib import Path
from reports import tex, figure, ensure
from core import uid, now, encode
import organization
import acquisitions
from diagram_export import svg, pages


def _row_cost(label, value):
    return max(1, math.ceil(len(str(value)) / 36), math.ceil(len(str(label)) / 15))


def _chunks(rows, budget=21):
    chunk = []
    used = 0
    for label, value in rows:
        value = str(value)
        parts = textwrap.wrap(
            value, 330, break_long_words=True, replace_whitespace=False
        ) or ["—"]
        for index, part in enumerate(parts):
            cost = _row_cost(label, part)
            if chunk and used + cost > budget:
                yield chunk
                chunk = []
                used = 0
            chunk.append((label + (" (cont.)" if index else ""), part))
            used += cost
    if chunk:
        yield chunk


def _image_scale(store, record, figure_file):
    companion = next(
        (
            f
            for f in record["files"]
            if f.get("bundle")
            and f.get("bundle") == figure_file.get("bundle")
            and f["name"].endswith("-calibracion.json")
        ),
        None,
    )
    if not companion:
        return []
    info = json.loads(store.filepath(record["id"], companion["id"]).read_text())
    values = info.get("scale_yx", [])
    if len(values) != 2:
        return []
    unit = info.get("normalized_unit", "").replace("/pixel", "/píxel")
    value = (
        f"{values[1]:.7g} {unit}"
        if math.isclose(values[0], values[1], rel_tol=1e-8)
        else f"X={values[1]:.7g}; Y={values[0]:.7g} {unit}"
    )
    return [("Escala de esta imagen", value)]


def generate(store, payload):
    from journals import state

    info = state(store)
    jid = payload.get("journal_id", info["active"])
    if jid != info["active"]:
        raise ValueError("La bitácora activa cambió.")
    ids = payload.get("records", [])
    events = payload.get("events", [])
    figures = payload.get("figures", [])
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= 100
        or len(ids) != len(set(ids))
        or not isinstance(events, list)
        or not isinstance(figures, list)
        or len(events) > 500
        or len(figures) > 120
    ):
        raise ValueError("Revisa la selección del reporte.")
    all_records = {d["id"]: d for d in organization.projected_records(store)}
    selected = []
    for rid in ids:
        if info["members"].get(rid) != jid:
            raise ValueError("Selecciona registros de la bitácora activa.")
        selected.append(all_records[rid])
    event_keys = set()
    for row in events:
        if not isinstance(row, dict) or row.get("record_id") not in ids:
            raise ValueError("Seguimiento fuera de selección.")
        d = all_records[row["record_id"]]
        e = next((e for e in d["events"] if e["id"] == row.get("event_id")), None)
        if not e:
            raise ValueError("Seguimiento inexistente.")
        rule = organization.rules(d)["event_rules"].get(e["id"], {})
        if (
            rule.get("status") == "unassigned"
            or organization.sample_status(d, rule.get("sample") or e["sample"])
            == "unassigned"
        ):
            raise ValueError("Confirma el origen de las mediciones por revisar.")
        if (d["id"], e["id"]) in event_keys:
            raise ValueError("La selección repite una medición.")
        event_keys.add((d["id"], e["id"]))
    chosen = []
    for row in figures:
        if not isinstance(row, dict):
            raise ValueError("Figura inválida.")
        if row.get("record_id") not in ids:
            raise ValueError("Figura fuera de selección.")
        d = all_records[row["record_id"]]
        f = next((f for f in d["files"] if f["id"] == row.get("file_id")), None)
        if not f or (d["id"], f["event"]) not in event_keys:
            raise ValueError("La figura debe pertenecer a una medición seleccionada.")
        chosen.append((d, f))
    title = payload.get("title") or "Bitácora experimental"
    author = payload.get("author") or ""
    if (
        not isinstance(title, str)
        or len(title) > 200
        or not isinstance(author, str)
        or len(author) > 200
    ):
        raise ValueError("Título o autor inválidos.")
    ident = uid()
    created = now()
    revisions = {d["id"]: d["_revision"] for d in selected}
    sources = []
    generated_diagrams = []
    with tempfile.TemporaryDirectory(prefix="bitacora-diapositivas-") as tmp:
        folder = Path(tmp)
        body = [
            r"\documentclass[aspectratio=169,10pt]{beamer}",
            r"\usepackage{fontspec}\setmainfont{DejaVu Sans}\usepackage{graphicx,tabularx,array}",
            r"\definecolor{VerdeFondo}{HTML}{F2F8EE}\definecolor{VerdeOscuro}{HTML}{1D5637}\definecolor{VerdeClaro}{HTML}{DCEED9}",
            r"\setbeamercolor{background canvas}{bg=VerdeFondo}\setbeamercolor{normal text}{fg=VerdeOscuro}\setbeamercolor{frametitle}{fg=VerdeOscuro}\setbeamercolor{structure}{fg=VerdeOscuro}\setbeamertemplate{navigation symbols}{}\setbeamertemplate{footline}[frame number]",
            r"\setbeamersize{text margin left=6mm,text margin right=6mm}\setlength{\tabcolsep}{3pt}\renewcommand{\arraystretch}{1.15}",
            r"\begin{document}",
            r"\begin{frame}[plain]\centering",
            r"{\small UNIVERSIDAD AUTÓNOMA DE NUEVO LEÓN}\par\vspace{2mm}",
            r"{\scriptsize FACULTAD DE INGENIERÍA MECÁNICA Y ELÉCTRICA}\par",
            r"{\scriptsize DIVISIÓN DE ESTUDIOS DE POSGRADO}\par\vspace{5mm}",
        ]
        logo = Path(
            "/home/usuario/Documentos/Doctorado/Tesis PhD Latex/Imagenes/Logo_UANL.pdf"
        )
        if logo.is_file():
            shutil.copy2(logo, folder / "Logo.pdf")
            body.append(r"\includegraphics[height=15mm]{Logo.pdf}\par\vspace{4mm}")
        body.extend(
            [
                r"{\LARGE\bfseries " + tex(title) + r"}\par\vspace{3mm}",
                r"{\large Registro de síntesis y caracterizaciones}\par\vspace{4mm}",
                tex(author) + r"\par" if author else "",
                tex(created[:10]) + r"\par",
                r"\end{frame}",
            ]
        )

        def frame(heading, rows, image=None, caption=""):
            table = (
                r"\begin{tabularx}{\linewidth}{>{\bfseries\raggedright\arraybackslash}p{.27\linewidth}>{\raggedright\arraybackslash}X}"
                + "".join(tex(k) + " & " + tex(v) + r"\\\hline " for k, v in rows)
                + r"\end{tabularx}"
            )
            body.extend(
                [
                    r"\begin{frame}[t]{" + tex(heading) + r"}",
                    r"\begin{columns}[T,onlytextwidth]\begin{column}{.44\textwidth}\scriptsize "
                    + table,
                    r"\end{column}\begin{column}{.53\textwidth}\centering",
                ]
            )
            if image:
                body.append(
                    r"\includegraphics[width=\linewidth,height=.67\textheight,keepaspectratio]{"
                    + image
                    + "}"
                    + r"\par{\tiny "
                    + tex(caption)
                    + "}"
                )
            body.append(r"\end{column}\end{columns}\end{frame}")

        for d in selected:
            rows = [
                ("Muestra", d["name"]),
                ("Síntesis / registro", d.get("date") or "NoDate"),
                (
                    "Material",
                    d.get("compound") or d.get("material_class") or "Por registrar",
                ),
            ]
            rows += [
                (store.parameter_labels().get(k, k), str(v))
                for k, v in d.get("parameters", {}).items()
            ]
            rows += [
                (p["name"], str(p.get("value", "")) + " " + p.get("unit", ""))
                for p in d.get("extra_parameters", [])
            ]
            rows += [
                (label, d[key])
                for label, key in [
                    ("Descripción / protocolo", "conditions"),
                    ("Observaciones", "observations"),
                    ("Notas", "notes"),
                    ("Recursos", "resources"),
                    ("Cristalería", "glassware"),
                ]
                if d.get(key)
            ]
            protocol_images = __import__("protocol_media").images(d)
            chunks = list(_chunks(rows))
            for index, chunk in enumerate(chunks):
                pic = None
                caption = ""
                if index < len(protocol_images):
                    f = protocol_images[index]
                    p = store.filepath(d["id"], f["id"])
                    target = folder / ("protocolo-" + f["id"])
                    if p.suffix.lower() == ".pdf":
                        shutil.copy2(p, target.with_suffix(".pdf"))
                        pic = target.with_suffix(".pdf").name
                    else:
                        pic = figure(p, target).name
                    caption = f["name"]
                    sources.append(
                        dict(
                            record_id=d["id"],
                            id=f["id"],
                            name=f["name"],
                            sha256=f["sha256"],
                        )
                    )
                frame(
                    "Protocolo de síntesis" + (" · continuación" if index else ""),
                    chunk,
                    pic,
                    caption,
                )
            for f in protocol_images[len(chunks) :]:
                target = folder / ("protocolo-" + f["id"])
                source = store.filepath(d["id"], f["id"])
                if source.suffix.lower() == ".pdf":
                    shutil.copy2(source, target.with_suffix(".pdf"))
                    pic = target.with_suffix(".pdf").name
                else:
                    pic = figure(source, target).name
                frame("Documentación del protocolo", rows[:3], pic, f["name"])
                sources.append(
                    dict(
                        record_id=d["id"],
                        id=f["id"],
                        name=f["name"],
                        sha256=f["sha256"],
                    )
                )
            # Diagrama vectorial exportado con las mismas relaciones del mapa.
            import cairosvg

            diagram_records = copy.deepcopy(selected)
            for item in diagram_records:
                item["events"] = [
                    ev
                    for ev in item["events"]
                    if (item["id"], ev["id"]) in event_keys
                    or ev.get("output_sample_id")
                ]
            diagrams = [svg(diagram_records, d["id"]), *pages(diagram_records, d["id"])]
            for diagram_index, diagram in enumerate(diagrams):
                name = (
                    "timeline-"
                    + d["id"]
                    + ("-detalle-" + str(diagram_index) if diagram_index else "")
                )
                (folder / (name + ".svg")).write_text(diagram)
                cairosvg.svg2pdf(
                    bytestring=diagram.encode(), write_to=str(folder / (name + ".pdf"))
                )
                generated_diagrams.append(name + ".svg")
                body.extend(
                    [
                        r"\begin{frame}{Línea temporal"
                        + (
                            " · detalle " + str(diagram_index)
                            if diagram_index
                            else " · panorama"
                        )
                        + r"}\centering",
                        r"\includegraphics[width=\linewidth,height=.80\textheight,keepaspectratio]{"
                        + name
                        + r".pdf}",
                        r"\end{frame}",
                    ]
                )
            measurement_record = copy.deepcopy(d)
            measurement_record["events"] = [
                ev for ev in d["events"] if (d["id"], ev["id"]) in event_keys
            ]
            measurement_record["files"] = [
                f for f in d["files"] if (d["id"], f["event"]) in event_keys
            ]
            groups = acquisitions.groups(measurement_record)
            for e in d["events"]:
                if (d["id"], e["id"]) not in event_keys or e.get(
                    "activity_type"
                ) == "documentacion_protocolo":
                    continue
                group = next((g for g in groups if e["id"] in g["event_ids"]), None)
                date = group["date"] if group else e.get("date", "")
                date_text = date or "NoDate"
                if group and date and not group["date_confirmed"]:
                    date_text += " (sugerida, por confirmar)"
                s = next(
                    (
                        s
                        for s in d["samples"]
                        if s["id"] == (group["sample_id"] if group else e["sample"])
                    ),
                    {},
                )
                erows = [
                    ("Muestra", d["name"]),
                    (
                        "Derivado",
                        organization.sample_rule(d, s.get("id")).get("label")
                        or s.get("name", ""),
                    ),
                    ("Síntesis", d.get("date") or "NoDate"),
                    ("Medición", date_text),
                    ("Técnica", e["kind"]),
                    ("Equipo", e.get("instrument") or "Por registrar"),
                ]
                erows += __import__("instruments").laser_rows(e)
                display_event = dict(e)
                if (
                    e.get("legacy")
                    and e.get("legacy_group")
                    and e.get("notes", "").startswith(
                        "Origen: "
                        + e["legacy_group"]
                        + "\nFecha de medición no determinada;"
                    )
                ):
                    display_event["notes"] = "Origen: " + e["legacy_group"]
                erows += [
                    (label, str(display_event[key]))
                    for label, key in [
                        ("Condiciones", "conditions"),
                        ("Excitación nm", "excitation"),
                        ("Temperatura °C", "temperature"),
                        ("Observaciones", "observations"),
                        ("Notas", "notes"),
                    ]
                    if e.get(key) not in ("", None)
                ]
                if group:
                    from measurement_summary import summary

                    erows += [
                        (k, str(v))
                        for k, v in summary(store, measurement_record, group)["rows"]
                        if k
                        not in ("Muestra", "Medición", "Fecha", "Procedencia de fecha")
                    ]
                imgs = [
                    f
                    for rec, f in chosen
                    if rec["id"] == d["id"] and f["event"] == e["id"]
                ]
                base_rows = erows[:6]
                parts = list(
                    _chunks(
                        erows[6:],
                        budget=max(7, 21 - sum(_row_cost(k, v) for k, v in base_rows)),
                    )
                ) or [[]]
                count = max(len(parts), len(imgs), 1)
                for index in range(count):
                    image = None
                    caption = ""
                    if index < len(imgs):
                        f = imgs[index]
                        image = figure(
                            store.filepath(d["id"], f["id"]),
                            folder / ("figura-" + f["id"]),
                        ).name
                        caption = f["name"]
                        sources.append(
                            dict(
                                record_id=d["id"],
                                id=f["id"],
                                name=f["name"],
                                sha256=f["sha256"],
                            )
                        )
                    scale_rows = (
                        _image_scale(store, d, imgs[index]) if index < len(imgs) else []
                    )
                    frame(
                        e["kind"] + " · " + (date or "NoDate"),
                        base_rows
                        + scale_rows
                        + (parts[index] if index < len(parts) else []),
                        image,
                        caption,
                    )
        bullets = []
        for d in selected:
            chosen_events = [
                e
                for e in d["events"]
                if (d["id"], e["id"]) in event_keys
                and e.get("activity_type") != "documentacion_protocolo"
            ]
            lines = [
                d["name"] + " (" + (d.get("date") or "NoDate") + ").",
                "Caracterizaciones seleccionadas: "
                + ", ".join(dict.fromkeys(e["kind"] for e in chosen_events))
                + ".",
            ]
            if d.get("main_parameter"):
                lines.append("Parámetro principal: " + d["main_parameter"] + ".")
            if d.get("conditions"):
                lines.append("Condiciones registradas: " + str(d["conditions"])[:250])
            selected_record = copy.deepcopy(d)
            selected_record["events"] = [
                ev for ev in d["events"] if (d["id"], ev["id"]) in event_keys
            ]
            selected_record["files"] = [
                f for f in d["files"] if (d["id"], f["event"]) in event_keys
            ]
            for g in acquisitions.groups(selected_record):
                if not any((d["id"], eid) in event_keys for eid in g["event_ids"]):
                    continue
                from measurement_summary import summary

                for key, value in summary(store, selected_record, g)["rows"]:
                    if key in (
                        "PLQY calculado",
                        "Lado nm",
                        "Ancho nm",
                        "Largo nm",
                        "PLQY registrado",
                        "Tamaño 2D",
                        "Largo 2D",
                        "Máximo PL",
                        "FWHM estimado",
                        "Banda UV candidata",
                    ):
                        lines.append(key + ": " + str(value))
            if d.get("observations"):
                lines.append("Observación registrada: " + d["observations"][:300])
            bullets.extend(lines)
        for i, chunk in enumerate(_chunks([("", line) for line in bullets], budget=24)):
            body.append(
                r"\begin{frame}[t]{Resumen experimental"
                + (" · continuación" if i else "")
                + r"}\small\begin{itemize}"
            )
            body.extend(r"\item " + tex(line) for label, line in chunk)
            body.append(r"\end{itemize}\end{frame}")
        body.append(r"\end{document}")
        (folder / "Reporte.tex").write_text("\n".join(body))
        manifest = dict(
            id=ident,
            title=title,
            author=author,
            created=created,
            journal_id=jid,
            records=ids,
            events=events,
            figures=sources,
            record_revisions=revisions,
            measurements=[
                dict(record_id=d["id"], **e)
                for d in selected
                for e in d["events"]
                if (d["id"], e["id"]) in event_keys
            ],
            raw_data=[
                dict(
                    record_id=d["id"],
                    file_id=f["id"],
                    name=f["name"],
                    sha256=f["sha256"],
                )
                for d in selected
                for f in acquisitions.raw_files(
                    d, [eid for rec, eid in event_keys if rec == d["id"]]
                )
            ],
            compiler="xelatex beamer -no-shell-escape",
            layout="slides",
            timelines=generated_diagrams,
        )
        (folder / "Fuentes.json").write_text(encode(manifest))
        for _ in range(2):
            run = subprocess.run(
                [
                    "xelatex",
                    "-no-shell-escape",
                    "-interaction=nonstopmode",
                    "-halt-on-error",
                    "Reporte.tex",
                ],
                cwd=folder,
                capture_output=True,
                text=True,
                timeout=100,
                env={
                    **os.environ,
                    "openin_any": "p",
                    "openout_any": "p",
                    "TEXMFOUTPUT": str(folder),
                },
            )
            if run.returncode or not (folder / "Reporte.pdf").is_file():
                raise ValueError(
                    "No se pudo compilar la bitácora de diapositivas: "
                    + run.stdout[-1800:]
                )
        for ext in ("aux", "log", "nav", "out", "snm", "toc", "vrb"):
            (folder / ("Reporte." + ext)).unlink(missing_ok=True)
        with zipfile.ZipFile(
            folder / "Reporte.zip", "w", zipfile.ZIP_DEFLATED
        ) as archive:
            for p in folder.iterdir():
                if p.is_file() and p.name != "Reporte.zip":
                    archive.write(p, p.name)
        dest = store.root / "04_Reportes" / ident
        with store.lock:
            for d in selected:
                if (
                    store.get(d["id"])["_revision"] != revisions[d["id"]]
                    or organization.read(store, d) != d["_organization"]
                ):
                    raise ValueError(
                        "Una ficha u organización cambió durante la exportación."
                    )
            dest.parent.mkdir(exist_ok=True)
            try:
                shutil.copytree(folder, dest)
                with store.db() as db:
                    ensure(db)
                    db.execute(
                        "INSERT INTO reports VALUES (?,?)", (ident, encode(manifest))
                    )
            except BaseException:
                shutil.rmtree(dest, ignore_errors=True)
                raise
    return manifest
