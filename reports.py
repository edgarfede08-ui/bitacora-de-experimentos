"""Reportes seleccionados: LaTeX escapado, figuras locales y PDF sin shell escape."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


def ensure(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY,data TEXT NOT NULL)"
    )


def list_reports(store, journal_id):
    with store.db() as db:
        ensure(db)
        rows = [
            json.loads(r[0])
            for r in db.execute("SELECT data FROM reports ORDER BY rowid DESC")
        ]
    return [r for r in rows if r["journal_id"] == journal_id]


def path_for(store, ident, which="pdf"):
    with store.db() as db:
        ensure(db)
        row = db.execute("SELECT data FROM reports WHERE id=?", (ident,)).fetchone()
    if not row:
        raise ValueError("Reporte inexistente.")
    report = json.loads(row[0])
    names = {
        "pdf": "Reporte.pdf",
        "tex": "Reporte.tex",
        "zip": "Reporte.zip",
        "folder": "",
        "notebooks": "notebooks",
    }
    if which not in names:
        raise ValueError("Archivo de reporte inválido.")
    base = (store.root / "04_Reportes" / report["id"]).resolve()
    if base.parent != (store.root / "04_Reportes").resolve():
        raise ValueError("Ruta de reporte inválida.")
    target = base / names[which]
    if not target.exists():
        raise ValueError("El reporte ya no está disponible.")
    return target


def _prepare_notebook_copies(jobs):
    """Add explicit SVG export inputs after saved graphics output cells."""
    from notebooks import input_cell, wl

    kernel = shutil.which("WolframKernel")
    if not kernel or not jobs:
        return []
    script = jobs[0]["path"].with_name("_preparar-notebooks.wls")
    try:
        paths = [str(job["path"]) for job in jobs]
        prefixes = [job["prefix"] for job in jobs]
        templates = [f"Grafica-actualizada-{prefix}-001.svg" for prefix in prefixes]
        cells = [
            input_cell(
                f'Export[FileNameJoin[{{NotebookDirectory[], "{template}"}}], Out[-1], "SVG"]'
            )
            for template in templates
        ]
        script.write_text(
            "paths=" + wl(paths) + ";prefixes=" + wl(prefixes) + ";templates=" + wl(templates) + ";cells=" + wl(cells) + ";counts={};Do[nb=Get[paths[[i]]];n=0;base=cells[[i]];nb=nb/.c:Cell[BoxData[b_],\"Output\",opts___]/;!FreeQ[b,_GraphicsBox]:>(n++;celda=ToExpression[StringReplace[base,templates[[i]]->(\"Grafica-actualizada-\"<>prefixes[[i]]<>\"-\"<>IntegerString[n,10,3]<>\".svg\")],InputForm];Sequence[c,celda]);If[n>0,Put[nb,paths[[i]]]];AppendTo[counts,n],{i,Length[paths]}];Print[\"GRAPH_OUTPUT_COUNTS=\"<>StringRiffle[ToString/@counts,\",\"]];",
            encoding="utf-8",
        )
        result = subprocess.run(
            [kernel, "-script", str(script)],
            capture_output=True,
            text=True,
            timeout=240,
        )
        match = re.search(r"GRAPH_OUTPUT_COUNTS=([0-9,]+)", result.stdout)
        if result.returncode != 0 or not match:
            return [[] for _ in jobs]
        counts = [min(int(x), 100) for x in match.group(1).split(",")]
        return [
            [dict(index=i, path=f"{job['export_dir']}/Grafica-actualizada-{job['prefix']}-{i:03d}.svg") for i in range(1, count + 1)]
            for job, count in zip(jobs, counts)
        ]
    except (OSError, subprocess.TimeoutExpired):
        return [[] for _ in jobs]
    finally:
        script.unlink(missing_ok=True)


def update_figures(store, payload):
    """Refresh selected report images from SVGs exported in copied notebooks."""
    if payload.get("confirmed") is not True:
        raise ValueError("Confirma que modificaste uno o más gráficos antes de actualizarlos.")
    updates = payload.get("updates")
    if not isinstance(updates, list) or not updates or len(updates) > 120:
        raise ValueError("Selecciona al menos una figura modificada.")
    with store.db() as db:
        ensure(db)
        row = db.execute("SELECT data FROM reports WHERE id=?", (payload.get("report_id"),)).fetchone()
    if not row:
        raise ValueError("Reporte inexistente.")
    manifest = json.loads(row[0])
    base = (store.root / "04_Reportes" / manifest["id"]).resolve()
    if base.parent != (store.root / "04_Reportes").resolve() or not base.is_dir():
        raise ValueError("La carpeta del reporte ya no está disponible.")
    figures = {x["file_id"]: x for x in manifest.get("figures", [])}
    normalized = []
    seen = set()
    for item in updates:
        if not isinstance(item, dict) or item.get("file_id") not in figures or item["file_id"] in seen:
            raise ValueError("La selección de figuras ya no corresponde a este reporte.")
        figure_info = figures[item["file_id"]]
        output = item.get("output_path")
        allowed = {x["path"] for x in figure_info.get("notebook_outputs", [])}
        if not isinstance(output, str) or output not in allowed:
            raise ValueError("El gráfico seleccionado no corresponde al notebook de esta figura.")
        source = (base / output).resolve()
        if not source.is_relative_to(base) or source.suffix.lower() != ".svg" or not source.is_file():
            raise ValueError("Abre el notebook, evalúa el gráfico y ejecuta su celda de exportación SVG antes de actualizar.")
        if source.stat().st_size > 12 * 1024 * 1024:
            raise ValueError("La gráfica SVG supera 12 MB.")
        target = (base / figure_info["report_path"]).resolve()
        if not target.is_relative_to(base) or not target.is_file() or target.suffix.lower() not in (".pdf", ".png"):
            raise ValueError("No se pudo localizar la figura dentro del reporte.")
        seen.add(item["file_id"])
        normalized.append((figure_info, source, target))
    compiler = shutil.which("xelatex")
    if not compiler:
        raise ValueError("Falta XeLaTeX para actualizar el PDF del reporte.")
    import cairosvg
    from core import encode, now, sha

    backups = []
    pdf = base / "Reporte.pdf"
    zip_path = base / "Reporte.zip"
    source_manifest = base / "Fuentes.json"
    preserved = {p: p.read_bytes() for p in (pdf, zip_path, source_manifest) if p.is_file()}
    backup_dir = base / "figuras" / "versiones"
    env = {**os.environ, "openin_any": "p", "openout_any": "p", "TEXMFOUTPUT": str(base)}
    try:
        for figure_info, source, target in normalized:
            raw = source.read_bytes()
            with tempfile.TemporaryDirectory(prefix="reporte-svg-validado-") as checked:
                validated = figure(source, Path(checked) / "validacion")
            backup_dir.mkdir(parents=True, exist_ok=True)
            backup = backup_dir / f"{target.stem}-{now().replace(':','').replace('-','')}{target.suffix}"
            shutil.copy2(target, backup)
            backups.append((target, backup))
            if target.suffix.lower() == ".pdf":
                temp_pdf = target.with_name(target.stem + ".actualizando.pdf")
                shutil.copy2(validated, temp_pdf)
                temp_pdf.replace(target)
            else:
                temp_png = target.with_name(target.stem + ".actualizando.png")
                cairosvg.svg2png(bytestring=raw, write_to=str(temp_png), output_width=1800, unsafe=False)
                temp_png.replace(target)
            figure_info["figure_sha256"] = sha(target)
            figure_info["updated_from_notebook"] = source.relative_to(base).as_posix()
            figure_info["updated_source_sha256"] = sha(source)
            figure_info["updated_at"] = now()
            output_ref = next(x for x in figure_info["notebook_outputs"] if x["path"] == source.relative_to(base).as_posix())
            notebook = next(x for x in manifest.get("notebooks", []) if x["id"] == output_ref["notebook_id"])
            notebook_path = (base / notebook["path"]).resolve()
            if not notebook_path.is_relative_to(base) or not notebook_path.is_file():
                raise ValueError("El notebook editado ya no está dentro de la carpeta del reporte.")
            notebook["sha256"] = sha(notebook_path)
            notebook["updated_at"] = now()
        for _ in range(2):
            result = subprocess.run(
                [compiler, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "Reporte.tex"],
                cwd=base, env=env, capture_output=True, text=True, timeout=80,
            )
            if result.returncode or not pdf.is_file():
                raise ValueError("No se pudo recompilar el PDF del reporte: " + result.stdout[-1200:])
        manifest["updated_at"] = now()
        source_manifest.write_text(encode(manifest), encoding="utf-8")
        for suffix in ("aux", "out", "toc", "log"):
            (base / ("Reporte." + suffix)).unlink(missing_ok=True)
        zip_path.unlink(missing_ok=True)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in base.rglob("*"):
                if path.is_file() and path != zip_path:
                    archive.write(path, str(path.relative_to(base)))
        with store.db() as db:
            ensure(db)
            db.execute("UPDATE reports SET data=? WHERE id=?", (encode(manifest), manifest["id"]))
    except BaseException:
        for target, backup in backups:
            if backup.exists():
                shutil.copy2(backup, target)
        for path, content in preserved.items():
            path.write_bytes(content)
        raise
    return {"id": manifest["id"], "updated": [x[0]["file_id"] for x in normalized], "updated_at": manifest["updated_at"]}


def tex(value):
    table = {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "#": r"\#",
        "$": r"\$",
        "%": r"\%",
        "&": r"\&",
        "_": r"\_",
        "^": r"\textasciicircum{}",
        "~": r"\textasciitilde{}",
    }
    return "".join(
        table.get(c, c)
        for c in str(value if value is not None else "")
        if c == "\n" or ord(c) >= 32
    ).replace("\n", r"\newline ")


def item_tables(store, item):
    lines = []
    parameters = {
        **item.get("parameters", {}),
        **{
            p["name"]: str(p.get("value", "")) + " " + p.get("unit", "")
            for p in item.get("extra_parameters", [])
        },
    }
    if parameters:
        lines.append(
            r"\begin{longtable}{p{0.48\linewidth}p{0.44\linewidth}}\textbf{Parámetro} & \textbf{Valor}\\\hline"
        )
        for key, val in parameters.items():
            lines.append(
                tex(store.parameter_labels().get(key, key)) + " & " + tex(val) + r"\\"
            )
        lines.append(r"\end{longtable}")
    reagents = store.material_rows(item)
    if reagents:
        lines.append(
            r"\textbf{Reactivos y materiales}\begin{longtable}{p{0.48\linewidth}p{0.44\linewidth}}"
        )
        for r in reagents:
            lines.append(
                tex(r.get("name", ""))
                + " & "
                + tex(r.get("quantity"))
                + " "
                + tex(r.get("unit", ""))
                + r"\\"
            )
        lines.append(r"\end{longtable}")
    return lines


def figure(source, target):
    ext = source.suffix.lower()
    if ext == ".svg":
        raw = source.read_bytes()
        if len(raw) > 12 * 1024 * 1024:
            raise ValueError("La figura SVG supera 12 MB.")
        from defusedxml import ElementTree

        root = ElementTree.fromstring(raw)
        for node in root.iter():
            for key, val in node.attrib.items():
                if key.split("}")[-1] in ("href", "src") and not val.startswith("#"):
                    raise ValueError(
                        "El SVG contiene recursos externos. Exporta una imagen PNG local."
                    )
                if any(
                    not u.strip().strip("\"'").startswith("#")
                    for u in re.findall(r"url\(([^)]+)\)", val)
                ):
                    raise ValueError(
                        "El SVG contiene una referencia externa no permitida."
                    )
            if (
                node.tag.split("}")[-1] == "style"
                and node.text
                and (
                    "@import" in node.text
                    or any(
                        not u.strip().strip("\"'").startswith("#")
                        for u in re.findall(r"url\(([^)]+)\)", node.text)
                    )
                )
            ):
                raise ValueError("El SVG contiene estilos externos.")
        import cairosvg

        cairosvg.svg2pdf(
            bytestring=raw, write_to=str(target.with_suffix(".pdf")), unsafe=False
        )
        return target.with_suffix(".pdf")
    if ext not in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"):
        raise ValueError(
            "Incluye figuras SVG generadas o imágenes PNG/JPEG/TIFF. Los datos se documentan sin interpretarlos como imagen."
        )
    from PIL import Image

    with Image.open(source) as im:
        if im.width * im.height > 30000000:
            raise ValueError("La figura supera 30 millones de píxeles.")
        im.convert("RGB").save(target.with_suffix(".png"))
    return target.with_suffix(".png")


def generate(store, payload):
    if payload.get("layout") == "slides":
        from slides_report import generate as slides

        return slides(store, payload)
    from core import uid, now, encode, sha
    from journals import state as journal_state

    info = journal_state(store)
    jid = payload.get("journal_id", info["active"])
    if jid != info["active"]:
        raise ValueError("La bitácora activa cambió; revisa la selección.")
    records = payload.get("records", [])
    events = payload.get("events", [])
    figures = payload.get("figures", [])
    if (
        not all(isinstance(v, list) for v in (records, events, figures))
        or not records
        or len(records) > 100
        or len(events) > 500
        or len(figures) > 120
    ):
        raise ValueError(
            "Selecciona de 1 a 100 registros, hasta 500 seguimientos y 120 figuras."
        )
    if len(set(records)) != len(records):
        raise ValueError("No repitas registros en el reporte.")
    title = payload.get("title", "Reporte experimental")
    author = payload.get("author", "")
    if (
        not isinstance(title, str)
        or not title.strip()
        or len(title) > 200
        or not isinstance(author, str)
        or len(author) > 200
    ):
        raise ValueError("Revisa título y autor del reporte.")
    selected = []
    import organization, acquisitions
    from measurement_summary import summary as measurement_ticket

    all_records = {d["id"]: d for d in organization.projected_records(store)}
    event_keys = set()
    for rid in records:
        if not isinstance(rid, str) or info["members"].get(rid) != jid:
            raise ValueError(
                "Los registros seleccionados deben pertenecer a la bitácora activa."
            )
        selected.append(all_records[rid])
    for key in events:
        if not isinstance(key, dict) or key.get("record_id") not in records:
            raise ValueError("Seguimiento fuera de los registros seleccionados.")
        d = all_records[key["record_id"]]
        eid = key.get("event_id")
        if not any(e["id"] == eid for e in d["events"]):
            raise ValueError("Seguimiento inexistente.")
        event = next(e for e in d["events"] if e["id"] == eid)
        er = organization.rules(d)["event_rules"].get(eid, {})
        if (
            er.get("status") == "unassigned"
            or organization.sample_status(d, er.get("sample") or event.get("sample"))
            == "unassigned"
        ):
            raise ValueError(
                "Confirma el origen de la medición antes de incluirla en el reporte."
            )
        pair = (d["id"], eid)
        if pair in event_keys:
            raise ValueError("No repitas seguimientos en el reporte.")
        event_keys.add(pair)
    chosen_figures = []
    seen = set()
    for key in figures:
        if not isinstance(key, dict) or key.get("record_id") not in records:
            raise ValueError("Figura fuera de los registros seleccionados.")
        d = all_records[key["record_id"]]
        f = next((f for f in d["files"] if f["id"] == key.get("file_id")), None)
        if not f or (d["id"], f["event"]) not in event_keys:
            raise ValueError("Incluye el seguimiento de cada figura seleccionada.")
        if (d["id"], f["id"]) in seen:
            raise ValueError("No repitas figuras.")
        seen.add((d["id"], f["id"]))
        chosen_figures.append((d, f))
    compiler = shutil.which("xelatex")
    if not compiler:
        raise ValueError("Falta XeLaTeX para compilar el PDF en esta computadora.")
    journal = next(j for j in info["entries"] if j["id"] == jid)
    ident = uid()
    created = now()
    sources = []
    refs = {}
    with tempfile.TemporaryDirectory(prefix="bitacora-reporte-") as tmp:
        folder = Path(tmp)
        assets = folder / "figuras"
        assets.mkdir()
        graph_names = {}
        for i, (d, f) in enumerate(chosen_figures):
            source = store.filepath(d["id"], f["id"])
            target = figure(source, assets / f"figura_{i+1:03d}")
            graph_names[(d["id"], f["id"])] = "figuras/" + target.name
            sources.append(
                dict(
                    record_id=d["id"],
                    event_id=f["event"],
                    file_id=f["id"],
                    name=f["name"],
                    sha256=sha(source),
                    figure_sha256=sha(target),
                    report_path="figuras/" + target.name,
                )
            )
            sources[-1]["data_sources"] = []
            for source_id in f.get("source_ids", []):
                raw = next((x for x in d["files"] if x["id"] == source_id), None)
                if raw:
                    store.filepath(d["id"], raw["id"])
                    sources[-1]["data_sources"].append(
                        dict(id=raw["id"], name=raw["name"], sha256=raw["sha256"])
                    )
            for reference in [
                x
                for x in d["files"]
                if x.get("bundle") == f.get("bundle")
                and x.get("bundle")
                and x["name"] == "Referencias.json"
            ]:
                for r in json.loads(
                    store.filepath(d["id"], reference["id"]).read_text()
                ):
                    refs[r["id"]] = r
        notebooks_dir = folder / "notebooks"
        notebook_candidates = {}
        for d, f in chosen_figures:
            event_files = [
                x for x in d["files"]
                if x.get("event") == f.get("event")
                and x.get("name", "").lower().endswith(".nb")
            ]
            exact = [x for x in event_files if f.get("bundle") and x.get("bundle") == f.get("bundle")]
            source_ids = set(f.get("source_ids", []))
            related = exact or [x for x in event_files if source_ids.intersection(x.get("source_ids", []))]
            if not related:
                related = event_files
            for nb in related:
                key = (d["id"], nb["id"])
                entry = notebook_candidates.setdefault(key, (d, nb, set()))
                entry[2].add(f["id"])
        notebook_entries = []
        notebook_jobs = []
        for index, ((record_id, file_id), (d, nb, figure_ids)) in enumerate(notebook_candidates.items(), 1):
            source = store.filepath(record_id, file_id)
            subdir_name = f"nb_{index:03d}"
            subdir = notebooks_dir / subdir_name
            subdir.mkdir(parents=True, exist_ok=True)
            safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(nb["name"]).stem).strip("._")[:60] or "Notebook"
            copied = subdir / (safe_stem + ".nb")
            shutil.copy2(source, copied)
            item = dict(
                id=file_id,
                record_id=record_id,
                event_id=nb["event"],
                name=nb["name"],
                sha256=sha(source),
                path=f"notebooks/{subdir_name}/{copied.name}",
                figure_ids=sorted(figure_ids),
                outputs=[],
            )
            notebook_entries.append(item)
            notebook_jobs.append(dict(path=copied, prefix=f"{index:03d}", export_dir=f"notebooks/{subdir_name}"))
        for item, outputs in zip(notebook_entries, _prepare_notebook_copies(notebook_jobs)):
            item["outputs"] = outputs
        for source in sources:
            refs_for_figure = []
            for notebook in notebook_entries:
                if source["file_id"] not in notebook["figure_ids"]:
                    continue
                refs_for_figure.extend(
                    dict(notebook_id=notebook["id"], output_index=out["index"], path=out["path"], notebook=notebook["name"])
                    for out in notebook["outputs"]
                )
            source["notebook_outputs"] = refs_for_figure
        body = [
            r"\documentclass[11pt,a4paper]{article}",
            r"\usepackage[margin=24mm]{geometry}",
            r"\usepackage{fontspec}",
            r"\setmainfont{DejaVu Serif}",
            r"\setsansfont{DejaVu Sans}",
            r"\usepackage{graphicx,longtable,array,xcolor,hyperref}",
            r"\definecolor{verde}{HTML}{1D5637}",
            r"\hypersetup{colorlinks=true,linkcolor=verde,urlcolor=verde}",
            r"\setlength{\parindent}{0pt}",
            r"\setlength{\parskip}{6pt}",
            r"\begin{document}",
            r"\title{" + tex(title) + r"}",
            r"\author{" + tex(author) + r"}",
            r"\date{" + tex(created[:10]) + r"}",
            r"\maketitle",
            r"\textbf{Bitácora:} " + tex(journal["name"]),
            r"\tableofcontents\newpage",
        ]
        revisions = {d["id"]: d.get("_revision", 0) for d in selected}
        for d in selected:
            body.extend(
                [
                    r"\section{" + tex(d["name"]) + "}",
                    r"\textbf{ID:} "
                    + tex(d["id"])
                    + r"\quad\textbf{Fecha:} "
                    + tex(d.get("date") or "Sin confirmar"),
                    r"\textbf{Material:} " + tex(d.get("compound", "")),
                ]
            )
            for label, key in [
                ("Tipo", "synthesis_type"),
                ("Condiciones", "conditions"),
                ("Observaciones", "observations"),
                ("Notas", "notes"),
                ("Cristalería", "glassware"),
                ("Recursos", "resources"),
            ]:
                if d.get(key):
                    body.append(r"\textbf{" + tex(label) + ":} " + tex(d[key]))
            body.extend(item_tables(store, d))
            import genealogy

            for parent in genealogy.parents(d):
                body.append(
                    r"\textbf{Origen documentado:} "
                    + tex(all_records.get(parent, {}).get("name", parent))
                )
            groups = acquisitions.groups(d)
            summarized = set()
            for e in sorted(d["events"], key=lambda e: (e.get("date", ""), e["id"])):
                if (d["id"], e["id"]) not in event_keys:
                    continue
                group = next((g for g in groups if e["id"] in g["event_ids"]), None)
                sid = group["sample_id"] if group else e.get("sample")
                sample = organization.sample_rule(d, sid).get("label") or next(
                    (s["name"] for s in d["samples"] if s["id"] == sid), ""
                )
                heading = (
                    group["title"]
                    if group
                    else e["kind"] + " · " + (e.get("date") or "NoDate")
                )
                body.extend(
                    [
                        r"\subsection{" + tex(heading) + "}",
                        r"\textbf{Muestra:} " + tex(sample),
                    ]
                )
                if group and group["id"] not in summarized:
                    summarized.add(group["id"])
                    body.append(
                        r"\begin{longtable}{p{0.35\linewidth}p{0.57\linewidth}}"
                    )
                    for key, value in measurement_ticket(store, d, group)["rows"]:
                        body.append(tex(key) + " & " + tex(value) + r"\\")
                    body.append(r"\end{longtable}")
                    if not set(group["event_ids"]) <= {
                        eid for rid, eid in event_keys if rid == d["id"]
                    }:
                        body.append(
                            tex(
                                "El ticket describe el conjunto completo; las observaciones y figuras siguientes corresponden sólo a las adquisiciones seleccionadas."
                            )
                        )
                for label, key in [
                    ("Etiqueta", "name"),
                    ("Condiciones", "conditions"),
                    ("Observaciones", "observations"),
                    ("Notas", "notes"),
                    ("Instrumento", "instrument"),
                    ("Temperatura", "temperature"),
                    ("Excitación", "excitation"),
                ]:
                    if e.get(key) not in ("", None):
                        body.append(r"\textbf{" + label + ":} " + tex(e[key]))
                for label, value in __import__("instruments").laser_rows(e):
                    body.append(r"\textbf{" + label + ":} " + tex(value))
                body.extend(item_tables(store, e))
                previous_qy = [
                    a
                    for a in e.get("analyses", [])
                    if isinstance(a.get("result", {}).get("percent"), (int, float))
                ]
                if previous_qy:
                    analysis = previous_qy[-1]
                    body.append(
                        r"\textbf{Último PLQY registrado en el seguimiento:} "
                        + tex(analysis["result"]["percent"])
                        + r"\%"
                    )
                    body.append(
                        r"\textbf{Fuente declarada:} "
                        + tex(analysis.get("input", {}).get("source", ""))
                    )
                for _, f in chosen_figures:
                    if (d["id"], f["id"]) not in graph_names or f["event"] != e["id"]:
                        continue
                    body.extend(
                        [
                            r"\begin{figure}[htbp]\centering",
                            r"\includegraphics[width=0.95\linewidth,height=0.66\textheight,keepaspectratio]{"
                            + graph_names[(d["id"], f["id"])]
                            + "}",
                            r"\caption{"
                            + tex(e["kind"] + " · " + f["name"])
                            + r"}\end{figure}",
                        ]
                    )
                    resultfile = next(
                        (
                            x
                            for x in d["files"]
                            if x.get("bundle")
                            and x.get("bundle") == f.get("bundle")
                            and x["name"] == "Resultado.json"
                        ),
                        None,
                    )
                    if resultfile:
                        result = json.loads(
                            store.filepath(d["id"], resultfile["id"]).read_text()
                        )
                        summary = result.get("summary", result)
                        for label, key in [
                            ("Calibración declarada", "calibration_note"),
                            ("Referencia declarada", "reference_source"),
                            ("Condiciones del método", "conditions"),
                        ]:
                            if summary.get(key):
                                body.append(
                                    r"\textbf{" + label + ":} " + tex(summary[key])
                                )
                        if result["kind"] == "xps":
                            body.append(
                                r"\textbf{Fondo:} "
                                + tex(summary.get("background", {}).get("kind", ""))
                                + r"\quad\textbf{Corrección BE:} "
                                + tex(summary.get("energy_shift", 0))
                                + " eV"
                            )
                        if result["kind"] == "ftir":
                            body.append(
                                r"\textbf{Línea base FTIR:} "
                                + tex(summary.get("baseline", {}).get("kind", ""))
                            )

                        if result["kind"] == "xps":
                            body.append(
                                r"\textbf{Ajuste XPS:} "
                                + tex(summary.get("material", ""))
                                + "; "
                                + tex(summary.get("region", ""))
                                + "; "
                                + tex(summary.get("shape", ""))
                            )
                            body.append(
                                r"\begin{longtable}{p{.27\linewidth}rrrr}\textbf{Componente} & BE (eV) & FWHM & Área & Fracción\\\hline"
                            )
                            for c in summary.get("components", []):
                                body.append(
                                    tex(c["label"])
                                    + " & "
                                    + f"{c['center']:.4g} & {c['fwhm']:.4g} & {c['area']:.5g} & {c['area_fraction']:.4g}"
                                    + r"\\"
                                )
                            body.append(r"\end{longtable}")
                        if result["kind"] == "plqy":
                            body.append(
                                r"\textbf{PLQY relativo:} "
                                + f"{summary['quantum_yield']['percent']:.4g}"
                                + r"\%"
                            )
                        if result["kind"] == "particles":
                            body.append(
                                r"\textbf{Tamaños proyectados:} "
                                + tex(summary.get("accepted"))
                                + " objetos; media "
                                + tex(round(summary.get("mean_nm", 0), 4))
                                + " nm; mediana "
                                + tex(round(summary.get("median_nm", 0), 4))
                                + " nm; desviación estándar "
                                + tex(summary.get("sd_nm"))
                                + " nm."
                            )
                        if result["kind"] == "ftir":
                            bands = sorted(
                                summary.get("bands", []),
                                key=lambda b: b["prominence"],
                                reverse=True,
                            )
                            body.append(
                                r"\textbf{Bandas FTIR candidatas:} "
                                + str(len(bands))
                                + ". Se muestran hasta 20 por prominencia, sin asignación automática."
                            )
                            if bands:
                                body.append(
                                    r"\begin{longtable}{rrrr}Número de onda & Altura & Prominencia & Anchura\\\hline"
                                )
                                for band in bands[:20]:
                                    body.append(
                                        " & ".join(
                                            f"{band[k]:.5g}"
                                            for k in (
                                                "wavenumber",
                                                "height",
                                                "prominence",
                                                "width_half_prominence",
                                            )
                                        )
                                        + r"\\"
                                    )
                                body.append(r"\end{longtable}")
                        for warning in summary.get("warnings", []):
                            body.append(r"\textit{" + tex(warning) + "}")
            body.append(r"\clearpage")
        body.extend(
            [
                r"\section{Trazabilidad}",
                r"Los resultados e interpretaciones se conservan con sus fuentes y parámetros. Este reporte contiene únicamente los registros y seguimientos seleccionados.",
                r"\begin{longtable}{p{.34\linewidth}p{.58\linewidth}}\textbf{Archivo} & \textbf{SHA-256}\\\hline",
            ]
        )
        trace_sources = []
        seen_sources = set()
        for s in sources:
            for item in [s, *s.get("data_sources", [])]:
                key = (item["name"], item["sha256"])
                if key not in seen_sources:
                    trace_sources.append(item)
                    seen_sources.add(key)
        for s in trace_sources:
            body.append(
                tex(s["name"])
                + r" & \texttt{\tiny "
                + tex(s["sha256"][:32])
                + r"\newline "
                + tex(s["sha256"][32:])
                + r"}\\"
            )
        body.append(r"\end{longtable}")
        if notebook_entries:
            body.extend(
                [
                    r"\section{Notebooks editables de graficación}",
                    r"Las copias de los notebooks relacionados con las figuras están incluidas en la carpeta notebooks del reporte y en el ZIP de fuentes.",
                    r"\begin{longtable}{p{.42\linewidth}p{.5\linewidth}}\textbf{Notebook} & \textbf{Carpeta del reporte}\\\hline",
                ]
            )
            for item in notebook_entries:
                body.append(tex(item["name"]) + " & " + tex(item["path"]) + r"\\")
            body.append(r"\end{longtable}")
        if refs:
            body.append(r"\section{Referencias de los métodos}")
            for r in refs.values():
                body.append(
                    tex(r["title"])
                    + r"\newline \url{"
                    + r["url"].replace("%", r"\%").replace("#", r"\#")
                    + "}"
                )
        body.append(r"\end{document}")
        (folder / "Reporte.tex").write_text("\n".join(body), encoding="utf-8")
        manifest = dict(
            id=ident,
            title=title,
            author=author,
            created=created,
            journal_id=jid,
            records=records,
            events=events,
            figures=sources,
            notebooks=notebook_entries,
            record_revisions=revisions,
            compiler="xelatex -no-shell-escape",
            references=list(refs.values()),
        )
        (folder / "Fuentes.json").write_text(encode(manifest), encoding="utf-8")
        env = {
            **os.environ,
            "openin_any": "p",
            "openout_any": "p",
            "TEXMFOUTPUT": str(folder),
        }
        for _ in range(2):
            try:
                p = subprocess.run(
                    [
                        compiler,
                        "-no-shell-escape",
                        "-interaction=nonstopmode",
                        "-halt-on-error",
                        "Reporte.tex",
                    ],
                    cwd=folder,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=80,
                )
            except subprocess.TimeoutExpired:
                raise ValueError(
                    "LaTeX superó el tiempo disponible; reduce el número de figuras."
                ) from None
            if p.returncode or not (folder / "Reporte.pdf").exists():
                raise ValueError(
                    "LaTeX no pudo compilar el reporte: " + p.stdout[-1400:]
                )
        for suffix in ("aux", "out", "toc", "log"):
            (folder / ("Reporte." + suffix)).unlink(missing_ok=True)
        with zipfile.ZipFile(folder / "Reporte.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for path in folder.rglob("*"):
                if path.is_file() and path.name != "Reporte.zip":
                    z.write(path, str(path.relative_to(folder)))
        dest = store.root / "04_Reportes" / ident
        with store.lock:
            for d in selected:
                if organization.read(store, d) != d["_organization"]:
                    raise ValueError(
                        "La organización cambió mientras se compilaba. Revisa la selección."
                    )
                if store.get(d["id"]).get("_revision", 0) != revisions[d["id"]]:
                    raise ValueError(
                        "Una ficha cambió mientras se compilaba. Revisa la selección y genera de nuevo."
                    )
            dest.parent.mkdir(exist_ok=True)
            if dest.exists():
                raise ValueError("Ya existe un reporte con ese identificador.")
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
