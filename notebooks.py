"""Paquetes reproducibles por caracterización: tabla, método, NB y vista previa."""

import html
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from standard_data import read_table


def wl(value):
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (float, int)):
        return repr(value).replace("e", "*^")
    if isinstance(value, list):
        return "{" + ",".join(wl(x) for x in value) + "}"
    raise ValueError("Dato no exportable a Wolfram.")


def input_cell(code):
    # Los operadores compuestos deben ser un solo token de RowBox. Separar
    # <| o |> produce una celda visualmente plausible que no se puede evaluar.
    pattern = r'"(?:\\.|[^"\\])*"|\(\*[\s\S]*?\*\)|[A-Za-z$][A-Za-z0-9$`]*(?:_{1,3}(?:[A-Za-z$][A-Za-z0-9$`]*)?)?|_{1,3}(?:[A-Za-z$][A-Za-z0-9$`]*)?|(?:\d+(?:\.\d*)?|\.\d+)(?:\*\^[+-]?\d+)?|@@@|===|=!=|<\||\|>|@@|/@|:=|:>|->|/;|/\.|//\.|//|;;|&&|\|\||==|!=|<=|>=|\+\+|--|\+=|-=|\*=|/=|#[A-Za-z$][A-Za-z0-9$`]*|#[0-9]*|[^\s]'
    raw = [t for t in re.findall(pattern, code) if not t.startswith("(*")]
    tokens = []
    brackets = []
    i = 0
    while i < len(raw):
        token = raw[i]
        if token == "[" and i + 1 < len(raw) and raw[i + 1] == "[":
            tokens.append("[[")
            brackets.append("[[")
            i += 2
            continue
        if token == "[":
            brackets.append("[")
        elif token == "]" and brackets:
            opening = brackets.pop()
            if opening == "[[" and i + 1 < len(raw) and raw[i + 1] == "]":
                tokens.append("]]")
                i += 2
                continue
        tokens.append(token)
        i += 1
    return "Cell[BoxData[RowBox[{" + ",".join(wl(t) for t in tokens) + '}]],"Input"]'


def plot_input_codes(series, style, scatter=False):
    colors = style.get("colors", ["#24664e", "#ba783c", "#427a9d"])
    rgb = [[int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)] for c in colors]
    codes = [f"datos{i} = {wl(s['points'])};" for i, s in enumerate(series, 1)]
    codes.extend(
        [
            "datos = {" + ",".join(f"datos{i}" for i in range(1, len(series) + 1)) + "};",
            "nombres = " + wl([s["label"] for s in series]) + ";",
            "colores = (RGBColor @@ # &) /@ " + wl(rgb) + ";",
            "estilo = {Frame -> True, Axes -> False, FrameTicks -> All, FrameStyle -> Directive[Black, "
            + str(style.get("font_size", 13))
            + "], FrameLabel -> (Style[#, Black, Bold] & /@ "
            + wl([style["x_label"], style["y_label"]])
            + "), LabelStyle -> Directive[Black, Bold], PlotLegends -> Placed[nombres, {Right, Top}], PlotStyle -> Table[Directive[colores[[1 + Mod[i-1, Length[colores]]]], AbsoluteThickness["
            + str(style.get("line_width", 2))
            + "]], {i, Length[datos]}], PlotRange -> All, Background -> White, "
            + ("PlotLabel -> Style[" + wl(style["title"]) + ", Black, Bold], " if style.get("title") else "")
            + "ImageSize -> 900};",
            "grafico = " + ("ListPlot" if scatter else "ListLinePlot") + "[datos, Evaluate[Sequence @@ estilo]];",
            "grafico",
        ]
    )
    return codes


def plot_code(series, style, scatter=False):
    return "\n".join(plot_input_codes(series, style, scatter)) + "\n"


def preview_svg(series, style, scatter=False):
    """Reserva transparente para equipos sin FrontEnd de Wolfram; misma tabla validada."""
    colors = style.get("colors", ["#24664e"])
    font = style.get("font_size", 13)
    points = [p for s in series for p in s["points"]]
    xmin = min(p[0] for p in points)
    xmax = max(p[0] for p in points)
    ymin = min(p[1] for p in points)
    ymax = max(p[1] for p in points)
    if xmin == xmax:
        xmax = xmin + 1
    if ymin == ymax:
        ymax = ymin + 1
    pad = (ymax - ymin) * 0.04
    ymin -= pad
    ymax += pad
    left, top, right, bottom = 100, 45, 650, 445
    x = lambda v: left + (v - xmin) / (xmax - xmin) * (right - left)
    y = lambda v: bottom - (v - ymin) / (ymax - ymin) * (bottom - top)
    height = max(530, 75 + len(series) * 25)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {height}" role="img"><rect width="1000" height="{height}" fill="white"/><g font-family="sans-serif" font-size="{font}" fill="black"><rect x="{left}" y="{top}" width="{right-left}" height="{bottom-top}" fill="none" stroke="black" stroke-width="1.5"/>'
    ]
    for i in range(6):
        a = xmin + (xmax - xmin) * i / 5
        b = ymin + (ymax - ymin) * i / 5
        out.append(
            f'<path d="M{x(a)} {bottom}v-6 M{x(a)} {top}v6 M{left} {y(b)}h6 M{right} {y(b)}h-6" stroke="black"/><text x="{x(a)}" y="{bottom+23}" text-anchor="middle">{a:.5g}</text><text x="{left-12}" y="{y(b)+5}" text-anchor="end">{b:.5g}</text>'
        )
    for i, s in enumerate(series):
        color = s.get("color") or colors[i % len(colors)]
        # Reducir sólo la reserva visual, nunca los datos del notebook.
        pts = s["points"]
        step = max(1, math.ceil(len(pts) / 10000))
        visible = pts[::step]
        if visible[-1] != pts[-1]:
            visible.append(pts[-1])
        if scatter:
            out.extend(
                f'<circle cx="{x(a):.3f}" cy="{y(b):.3f}" r="3" fill="{color}"/>'
                for a, b in visible
            )
        else:
            out.append(
                f'<polyline fill="none" stroke="{color}" stroke-width="{style.get("line_width",2)}" points="'
                + " ".join(f"{x(a):.3f},{y(b):.3f}" for a, b in visible)
                + '"/>'
            )
        out.append(
            f'<path d="M680 {65+i*25}h22" stroke="{color}" stroke-width="2"/><text x="712" y="{70+i*25}">{html.escape(s["label"])}</text>'
        )
    out.append(
        f'<text font-weight="bold" x="375" y="500" text-anchor="middle">{html.escape(style["x_label"])}</text><text font-weight="bold" transform="translate(25 245) rotate(-90)" text-anchor="middle">{html.escape(style["y_label"])}</text></g></svg>'
    )
    return "".join(out)


def build_bundle(
    store,
    record_id,
    event_id,
    file_ids,
    layout="shared",
    sheet="",
    x_label="",
    y_label="",
):
    from core import uid, encode, now, sha

    d = store.get(record_id)
    e = next((e for e in d["events"] if e["id"] == event_id), None)
    if not e:
        raise ValueError("Selecciona una caracterización registrada.")
    if (
        not isinstance(file_ids, list)
        or not file_ids
        or len(file_ids) != len(set(file_ids))
    ):
        raise ValueError("Selecciona archivos de datos sin repetir.")
    inputs = []
    series = []
    for ident in file_ids:
        f = next(
            (f for f in d["files"] if f["id"] == ident and f["event"] == event_id), None
        )
        if not f:
            raise ValueError(
                "Los datos deben estar adjuntos a la caracterización seleccionada."
            )
        if f.get("role") in ("notebook", "preview", "method", "manifest"):
            raise ValueError("Selecciona los datos originales, no un archivo generado.")
        loaded = read_table(store.filepath(record_id, ident), layout, sheet)
        for s in loaded:
            if len(file_ids) > 1:
                s["label"] = Path(f["name"]).stem + " · " + s["label"]
        series.extend(loaded)
        inputs.append(dict(id=ident, name=f["name"], sha256=f["sha256"]))
    if len(series) > 40:
        raise ValueError(
            "Máximo 40 series por notebook. Genera varios paquetes para conservar legibilidad."
        )
    kind = "uv" if e["kind"] == "UV-Vis" else "qy" if e["kind"] == "PLQY" else "pl"
    style = dict(store.configuration()["plot_styles"][kind])
    if e["kind"] not in ("UV-Vis", "PL coloide", "PLQY"):
        style.update(x_label="X (unidad)", y_label="Señal (unidad)")
    style.update(
        x_label=x_label or style["x_label"], y_label=y_label or style["y_label"]
    )
    if any(
        not isinstance(style[k], str) or len(style[k]) > 200
        for k in ("x_label", "y_label")
    ):
        raise ValueError("Etiquetas de eje inválidas.")
    scatter = e["kind"] == "PLQY"
    input_codes = plot_input_codes(series, style, scatter)
    code = "\n".join(input_codes) + "\n"
    nb_inputs = ",".join(input_cell(line) for line in input_codes)
    if sum(len(s["points"]) for s in series) > 300000:
        raise ValueError("Máximo 300000 puntos por notebook; divide las adquisiciones.")
    context = {
        k: d.get(k)
        for k in (
            "id",
            "name",
            "date",
            "compound",
            "material_class",
            "parameters",
            "extra_parameters",
            "precursor_links",
            "reagents",
            "conditions",
        )
    }
    context["measurement"] = {
        k: e.get(k)
        for k in (
            "id",
            "kind",
            "date",
            "sample",
            "instrument",
            "operator",
            "temperature",
            "excitation",
            "conditions",
            "notes",
            "extra_parameters",
        )
    }
    bundle = uid()
    status = "reserva"
    detail = "Vista previa alternativa calculada con la misma tabla; Wolfram no completó la exportación de imagen en este intento."
    with tempfile.TemporaryDirectory(prefix="bitacora-nb-") as tmp:
        folder = Path(tmp)
        nb = folder / "Grafica.nb"
        svg = folder / "Grafica.svg"
        method = folder / "Metodo.wl"
        method.write_text(code, encoding="utf-8")
        nb.write_text(
            "Notebook[{Cell["
            + wl(d["name"] + " · " + e["kind"] + " · " + e["date"])
            + ',"Title"],Cell['
            + wl(
                "Fuentes SHA-256: "
                + encode(inputs)
                + "\nContexto experimental: "
                + encode(context)
            )
            + ',"Text"],'
            + nb_inputs
            + ',Cell["__GRAFICA_RESULTADO__","Output"],'
            + input_cell(
                'Export[FileNameJoin[{NotebookDirectory[], "Grafica-reevaluada.svg"}], grafico, "SVG"]'
            )
            + '},WindowTitle->"Caracterización",CellContext->Notebook,StyleDefinitions->"Default.nb"]',
            encoding="utf-8",
        )
        # No se ejecutan notebooks ni instrucciones procedentes de los adjuntos.
        rendered_nb = folder / "Evaluado.nb"
        kernel = shutil.which("WolframKernel")
        if kernel:
            script = folder / "render.wls"
            script.write_text(
                "Get["
                + wl(str(method))
                + "];\ncodigo=Import["
                + wl(str(method))
                + ',"Text"];held=ToExpression["HoldComplete["<>codigo<>"]",InputForm];If[!MatchQ[held,HoldComplete[_]],Quit[2]];\nnb=Get['
                + wl(str(nb))
                + '];\nnb=nb/.Cell["__GRAFICA_RESULTADO__","Output"]:>Cell[BoxData[ToBoxes[grafico,StandardForm]],"Output"];\nPut[nb,'
                + wl(str(rendered_nb))
                + "];\nQuiet[UsingFrontEnd[Export["
                + wl(str(svg))
                + ',grafico,"SVG"]]];\n',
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
                    and rendered_nb.exists()
                    and rendered_nb.read_text().lstrip().startswith("Notebook[")
                ):
                    rendered_nb.replace(nb)
                if (
                    result.returncode == 0
                    and svg.exists()
                    and "<svg" in svg.read_text()
                ):
                    status = "wolfram"
                    detail = "Imagen exportada del mismo gráfico Wolfram incluido en el notebook."
            except (OSError, subprocess.TimeoutExpired):
                pass
        if status != "wolfram":
            nb.write_text(
                nb.read_text(encoding="utf-8").replace(
                    ',Cell["__GRAFICA_RESULTADO__","Output"],', ","
                ),
                encoding="utf-8",
            )
            svg.write_text(preview_svg(series, style, scatter), encoding="utf-8")
        manifest = dict(
            version=1,
            id=bundle,
            record_id=record_id,
            event_id=event_id,
            created=now(),
            format=layout,
            sheet=sheet,
            inputs=inputs,
            style=style,
            preview_engine=status,
            preview_note=detail,
            context=context,
            series=[dict(label=s["label"], points=len(s["points"])) for s in series],
            method_sha256=sha(method),
        )
        (folder / "Manifest.json").write_text(encode(manifest), encoding="utf-8")
        specs = [
            dict(
                name=name,
                source=folder / name,
                original="Generado por Bitácora",
                role=role,
                bundle=bundle,
                preview_engine=status,
                source_ids=file_ids,
            )
            for name, role in [
                ("Grafica.nb", "notebook"),
                ("Grafica.svg", "preview"),
                ("Metodo.wl", "method"),
                ("Manifest.json", "manifest"),
            ]
        ]
        with store.lock:
            if store.get(record_id).get("_revision") != d.get("_revision"):
                raise ValueError(
                    "La ficha cambió mientras se generaba la gráfica. Vuelve a generar el notebook."
                )
            added = store.add_files(record_id, event_id, specs)
    return dict(
        bundle=bundle,
        files=added,
        preview_engine=status,
        note=detail,
        series=manifest["series"],
    )
