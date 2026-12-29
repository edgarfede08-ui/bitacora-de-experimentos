"""Un notebook por conjunto, con inventario y secciones de todas las fuentes."""

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
import acquisitions
import organization
from measurement_summary import read_spectra, summary
from notebooks import wl, input_cell, plot_input_codes


def fingerprint(record, group):
    value = [
        [
            (f["id"], f["sha256"])
            for f in record["files"]
            if f["event"] in group["event_ids"]
            and (f in group["files"] or f.get("role") == "analysis")
        ],
        organization.rules(record),
        [(e["id"], e.get("analyses", [])) for e in group["events"]],
    ]
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def current_fingerprint(store, record, group):
    return (
        fingerprint(record, group)
        + (
            "analysis-v2"
            if any(
                f["event"] in group["event_ids"] and f.get("role") == "analysis"
                for f in record["files"]
            )
            else ""
        )
        + (
            "images-v2"
            if any(
                Path(f["name"]).suffix.lower() in acquisitions.IMAGES
                for f in group["files"]
            )
            else ""
        )
        + hashlib.sha256(
            json.dumps(store.configuration()["plot_styles"], sort_keys=True).encode()
        ).hexdigest()
    )


def build(store, record_id, event_ids):
    from core import uid, now, encode

    if (
        not isinstance(event_ids, list)
        or not event_ids
        or any(not isinstance(e, str) for e in event_ids)
    ):
        raise ValueError("Selecciona una adquisición del conjunto.")
    d = organization.projected_records(store, [store.get(record_id)])[0]
    group = next(
        (g for g in acquisitions.groups(d) if set(event_ids) <= set(g["event_ids"])),
        None,
    )
    if not group:
        raise ValueError(
            "Las adquisiciones deben pertenecer al mismo conjunto activo de muestra, técnica y fecha."
        )
    if not group["files"]:
        raise ValueError(
            "Adjunta los archivos del conjunto antes de generar el notebook."
        )
    # También al reutilizar un notebook: detectar fuentes borradas o modificadas
    # fuera de la aplicación antes de presentar el conjunto como vigente.
    for source in d["files"]:
        if (
            source in group["files"]
            or source["event"] in group["event_ids"]
            and source.get("role") == "analysis"
        ):
            store.filepath(record_id, source["id"])
    signature = current_fingerprint(store, d, group)
    for f in reversed(d["files"]):
        if f.get("role") == "collection_manifest" and f["event"] in group["event_ids"]:
            try:
                manifest = json.loads(store.filepath(record_id, f["id"]).read_text())
            except (ValueError, OSError):
                continue
            if manifest.get("fingerprint") == signature:
                nb = next(
                    (
                        n
                        for n in d["files"]
                        if n.get("bundle") == f.get("bundle")
                        and n["name"] == "Conjunto.nb"
                    ),
                    None,
                )
                if nb:
                    store.filepath(record_id, nb["id"])
                    return dict(
                        notebook=nb,
                        files=[
                            n for n in d["files"] if n.get("bundle") == f.get("bundle")
                        ],
                        reused=True,
                        plot_engine=manifest.get("plot_engine"),
                        warnings=manifest.get("warnings", []),
                    )
    ticket = summary(store, d, group)
    bundle = uid()
    sources = []
    sections = []
    warnings = []
    points = 0
    cells = [
        "Cell[" + wl(d["name"] + " · " + group["title"]) + ',"Title"]',
        "Cell["
        + wl(
            "Un solo contenedor del conjunto. Las fechas sugeridas y las métricas estimadas requieren revisión. No se ejecutan notebooks adjuntos ni se descodifican formatos propietarios."
        )
        + ',"Text"]',
        input_cell("Grid[" + wl(ticket["rows"]) + ", Frame -> All, Alignment -> Left]"),
    ]
    styles = store.configuration()["plot_styles"]
    for index, f in enumerate(group["files"], 1):
        path = store.filepath(record_id, f["id"])
        suffix = path.suffix.lower()
        alias = f"Fuente-{index:04d}" + (
            suffix if re.fullmatch(r"\.[a-z0-9]{1,12}", suffix) else ".bin"
        )
        entry = dict(
            id=f["id"],
            name=f["name"],
            alias=alias,
            sha256=f["sha256"],
            event_id=f["event"],
        )
        sources.append(entry)
        cells.append("Cell[" + wl(f["name"]) + ',"Section"]')
        cells.append(
            "Cell["
            + wl("Fuente: " + f["id"] + " · SHA-256 " + f["sha256"])
            + ',"Text"]'
        )
        try:
            curves = read_spectra(path)
        except (ValueError, OSError, UnicodeError, KeyError, TypeError) as exc:
            curves = []
            warnings.append(f["name"] + ": " + str(exc)[:300])
        if curves and points + sum(len(s["points"]) for s in curves) <= 1000000:
            style = dict(styles["uv" if group["kind"] == "UV-Vis" else "pl"])
            if group["kind"] not in ("UV-Vis", "PL"):
                style.update(
                    x_label="X (unidad de la fuente)",
                    y_label="Señal (unidad de la fuente)",
                )
            for start in range(0, len(curves), 20):
                subset = curves[start : start + 20]
                points += sum(len(s["points"]) for s in subset)
                codes = plot_input_codes(subset, style)
                code = "\n".join(codes)
                cells.extend(input_cell(line) for line in codes)
                output_cell = len(cells) + 1
                sections.append((output_cell, code))
                cells.append('Cell["__GRAFICA_RESULTADO__","Output"]')
            entry["status"] = "tabla numérica validada"
        elif suffix in acquisitions.IMAGES:
            # Cargar cada imagen sólo cuando el usuario lo solicite; evita
            # materializar cientos de TIFF simultáneamente al abrir el conjunto.
            code = (
                "With[{ruta = FileNameJoin[{NotebookDirectory[], "
                + wl(alias)
                + '}]}, Button["Mostrar imagen", CreateDocument[{ExpressionCell[Import[ruta], "Output"]}]] ]'
            )
            cells.append(input_cell(code))
            # ButtonBox es visible sin evaluar previamente la celda Input.
            # https://reference.wolfram.com/language/ref/ButtonBox.html
            action = (
                "With[{ruta=FileNameJoin[{NotebookDirectory[], "
                + wl(alias)
                + '}]},CreateDocument[{ExpressionCell[Import[ruta],"Output"]}]]'
            )
            cells.append(
                'Cell[BoxData[ButtonBox["Mostrar imagen",ButtonFunction->(('
                + action
                + ')&),Evaluator->Automatic,Enabled->True,Method->"Queued"]],"Output"]'
            )
            entry["status"] = "imagen; cargar bajo demanda"
        else:
            entry["status"] = "inventario; exportación numérica o revisión requerida"
            message = "Archivo conservado. "
            if suffix == ".vgd":
                message += "Abrir el Programa XPS de esta medición para adaptar VGD espectrales a CSV. Las imágenes VGD X/Y se conservan como adjuntos; para formatos no soportados exportar desde Avantage."
            elif curves:
                message += "El conjunto supera el límite de un millón de puntos embebidos; reducir una copia de análisis o dividir adquisiciones con criterio experimental."
            else:
                message += "No se encontró una tabla numérica con el formato estándar. Consultar Ayuda y formatos."
            cells.append("Cell[" + wl(message) + ',"Text"]')
            warnings.append(f["name"] + ": " + message)
    metrics = ticket.get("spectral_metrics", [])
    if metrics:
        cells.append('Cell["Resumen por serie (estimaciones)","Section"]')
        rows = [
            [
                "Fuente / serie",
                "Máximo PL (nm)",
                "FWHM (nm)",
                "Banda UV candidata (nm)",
                "Revisión",
            ]
        ]
        for item in metrics:
            rows.append(
                [
                    item["source"] + " / " + item["series"],
                    str(item.get("peak_nm", "—")),
                    str(item.get("fwhm_nm", "—")),
                    str(item.get("absorption_candidate_nm", "—")),
                    item.get("shoulders") or item.get("status", ""),
                ]
            )
        cells.append(
            input_cell("Grid[" + wl(rows) + ",Frame -> All,Alignment -> Left]")
        )
    analyses = []
    for result_file in (
        f
        for f in d["files"]
        if f["event"] in group["event_ids"]
        and f.get("role") == "analysis"
        and f["name"] == "Resultado.json"
    ):
        try:
            from metodos.rendering import plot_recipe, wolfram_recipe

            result = json.loads(
                store.filepath(record_id, result_file["id"]).read_text(),
                parse_constant=lambda _: (_ for _ in ()).throw(
                    ValueError("Número no finito.")
                ),
            )
            method_manifest = next(
                (
                    f
                    for f in d["files"]
                    if f.get("bundle") == result_file.get("bundle")
                    and f["name"] == "Manifest.json"
                ),
                None,
            )
            options = (
                json.loads(
                    store.filepath(record_id, method_manifest["id"]).read_text()
                ).get("options", {})
                if method_manifest
                else {}
            )
            curves, _, _, _ = plot_recipe(result, options)
            size = sum(len(c["points"]) for c in curves)
            if points + size > 1000000:
                raise ValueError("Límite de un millón de puntos embebidos.")
            points += size
            code = wolfram_recipe(result, options)
            cells.append(
                "Cell["
                + wl(
                    "Análisis guardado · "
                    + result["kind"]
                    + " · "
                    + result_file.get("bundle", "")
                )
                + ',"Section"]'
            )
            cells.append(
                "Cell["
                + wl(
                    json.dumps(result.get("summary", {}), ensure_ascii=False, indent=2)
                )
                + ',"Text"]'
            )
            sections.append((len(cells), code))
            cells.append(input_cell(code))
            analyses.append(
                dict(
                    id=result_file["id"],
                    sha256=result_file["sha256"],
                    bundle=result_file.get("bundle"),
                )
            )
        except (ValueError, KeyError, TypeError, OSError) as exc:
            warnings.append("Análisis " + result_file["id"] + ": " + str(exc))
    old = [
        f["name"]
        for f in d["files"]
        if f["event"] in group["event_ids"]
        and f["name"].lower().endswith(".nb")
        and f["name"] != "Conjunto.nb"
    ]
    if old:
        cells.append(
            "Cell["
            + wl("Notebooks previos preservados como adjuntos: " + ", ".join(old))
            + ',"Text"]'
        )
    manifest = dict(
        version=1,
        id=bundle,
        record_id=record_id,
        event_ids=group["event_ids"],
        title=group["title"],
        created=now(),
        fingerprint=signature,
        sources=sources,
        analyses=analyses,
        ticket=ticket,
        warnings=warnings,
    )
    with tempfile.TemporaryDirectory(prefix="bitacora-conjunto-") as tmp:
        folder = Path(tmp)
        nb = folder / "Conjunto.nb"
        manifest_path = folder / "Conjunto.json"
        nb.write_text(
            "Notebook[{"
            + ",".join(cells)
            + "},WindowTitle->"
            + wl(group["title"])
            + ',CellContext->Notebook,StyleDefinitions->"Default.nb"]',
            encoding="utf-8",
        )
        engine = "sin evaluar"
        kernel = shutil.which("WolframKernel")
        # Sólo código generado por la aplicación y números ya validados.
        # El resultado permanece utilizable si Wolfram no está disponible.
        if sections and kernel:
            script = folder / "evaluar.wls"
            out = folder / "Evaluado.nb"
            script.write_text(
                "nb=Get["
                + wl(str(nb))
                + "]; cells=nb[[1]];\n"
                + "\n".join(
                    "(" + code + "; cells=ReplacePart[cells," + str(index) + '->Cell[BoxData[ToBoxes[grafico,StandardForm]],"Output"]);'
                    for index, code in sections
                )
                + "\nnb=ReplacePart[nb,1->cells];Put[nb,"
                + wl(str(out))
                + "];",
                encoding="utf-8",
            )
            try:
                result = subprocess.run(
                    [kernel, "-script", str(script)],
                    capture_output=True,
                    text=True,
                    timeout=55,
                )
                if (
                    result.returncode == 0
                    and out.is_file()
                    and out.read_text().lstrip().startswith("Notebook[")
                ):
                    out.replace(nb)
                    engine = "Wolfram"
            except (OSError, subprocess.TimeoutExpired):
                pass
        if engine != "Wolfram":
            nb.write_text(
                nb.read_text(encoding="utf-8").replace(
                    ',Cell["__GRAFICA_RESULTADO__","Output"],', ","
                ),
                encoding="utf-8",
            )
        manifest["plot_engine"] = engine
        manifest_path.write_text(encode(manifest), encoding="utf-8")
        specs = [
            dict(
                name=p.name,
                source=p,
                role=role,
                bundle=bundle,
                source_ids=[f["id"] for f in group["files"]],
                original="Conjunto generado por Bitácora",
            )
            for p, role in [(nb, "notebook"), (manifest_path, "collection_manifest")]
        ]
        with store.lock:
            if (
                store.get(record_id).get("_revision") != d.get("_revision")
                or organization.read(store, d) != d["_organization"]
            ):
                raise ValueError(
                    "El conjunto cambió mientras se generaba. Vuelve a intentarlo."
                )
            added = store.add_files(record_id, group["event_ids"][0], specs)
    return dict(
        notebook=added[0],
        files=added,
        warnings=warnings,
        plot_engine=engine,
        reused=False,
    )


def materialize_sources(store, record, notebook, folder):
    """Reunir fuentes verificadas; jamás sobreescribir una edición de trabajo."""
    manifest_file = next(
        (
            f
            for f in record["files"]
            if f.get("bundle") == notebook.get("bundle")
            and f.get("role") == "collection_manifest"
        ),
        None,
    )
    if not manifest_file:
        return
    manifest = json.loads(store.filepath(record["id"], manifest_file["id"]).read_text())
    seen = set()
    for entry in manifest["sources"]:
        alias = entry["alias"]
        if not re.fullmatch(r"Fuente-\d{4}\.[a-z0-9]{1,12}", alias) or alias in seen:
            raise ValueError("Alias de fuente inválido en el conjunto.")
        seen.add(alias)
        f = next((f for f in record["files"] if f["id"] == entry["id"]), None)
        if not f or f["sha256"] != entry["sha256"]:
            raise ValueError("La fuente del conjunto no coincide con el catálogo.")
        target = folder / alias
        if target.exists():
            continue
        source = store.filepath(record["id"], f["id"])
        if shutil.disk_usage(folder).free < source.stat().st_size + 64 * 1024 * 1024:
            raise ValueError("No hay espacio para reunir las fuentes del notebook.")
        with tempfile.NamedTemporaryFile(
            dir=folder, prefix=".fuente-", delete=False
        ) as tmp:
            temp = Path(tmp.name)
        try:
            shutil.copy2(source, temp)
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
