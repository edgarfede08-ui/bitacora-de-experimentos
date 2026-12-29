"""Figuras estándar y notebooks con los datos y resultados numéricos incluidos."""

import json
import shutil
import subprocess
from pathlib import Path
from .common import value, text

COLORS = [
    "#184d35",
    "#66a678",
    "#32774c",
    "#a1c9a5",
    "#486c44",
    "#78b5a0",
    "#224b43",
    "#bad5af",
]


def notebook(folder, code, title, description, evaluate=True):
    from notebooks import wl, input_cell

    folder = Path(folder)
    method = folder / "Metodo.wl"
    method.write_text(code, encoding="utf-8")
    nb = folder / "Grafica.nb"
    input_codes = [line.strip() for line in code.splitlines() if line.strip()]
    nb.write_text(
        "Notebook[{Cell["
        + wl(title)
        + ',"Title"],'
        + ",".join(input_cell(line) for line in input_codes)
        + ',Cell["__GRAFICA_RESULTADO__","Output"],'
        + input_cell(
            'Export[FileNameJoin[{NotebookDirectory[], "Grafica-reevaluada.svg"}], grafico, "SVG"]'
        )
        + '},CellContext->Notebook,StyleDefinitions->"Default.nb"]',
        encoding="utf-8",
    )
    if not evaluate:
        nb.write_text(nb.read_text(encoding="utf-8").replace(',Cell["__GRAFICA_RESULTADO__","Output"],', ","), encoding="utf-8")
        return dict(
            engine="python",
            note="Notebook reproducible generado; la figura de previsualización fue renderizada por Python.",
        )
    kernel = shutil.which("WolframKernel")
    if not kernel:
        nb.write_text(nb.read_text(encoding="utf-8").replace(',Cell["__GRAFICA_RESULTADO__","Output"],', ","), encoding="utf-8")
        return dict(
            engine="python",
            note="WolframKernel no disponible; figura Python identificada y notebook listo para evaluar.",
        )
    rendered = folder / "Evaluado.nb"
    script = folder / "_exportar.wls"
    script.write_text(
        "Get["
        + wl(str(method))
        + "];\ncodigo=Import["
        + wl(str(method))
        + ',"Text"];held=ToExpression["HoldComplete["<>codigo<>"]",InputForm];\nnb=Get['
        + wl(str(nb))
        + '];nb=nb/.Cell["__GRAFICA_RESULTADO__","Output"]:>Cell[BoxData[ToBoxes[grafico,StandardForm]],"Output"];Put[nb,'
        + wl(str(rendered))
        + "];\nUsingFrontEnd[Export["
        + wl(str(folder / "_wolfram.svg"))
        + ',grafico,"SVG"];Export['
        + wl(str(folder / "_wolfram.png"))
        + ',grafico,"PNG",ImageResolution->180];Export['
        + wl(str(folder / "_wolfram.pdf"))
        + ',grafico,"PDF"]];\n',
        encoding="utf-8",
    )
    try:
        process = subprocess.run(
            [kernel, "-script", str(script)],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=75,
        )
        if (
            process.returncode == 0
            and (folder / "_wolfram.svg").exists()
            and "<svg" in (folder / "_wolfram.svg").read_text()
        ):
            for ext in ("svg", "png", "pdf"):
                source = folder / ("_wolfram." + ext)
                if source.exists() and source.stat().st_size:
                    source.replace(folder / ("Grafica." + ext))
            if rendered.exists() and rendered.read_text().lstrip().startswith(
                "Notebook["
            ):
                rendered.replace(nb)
            return dict(
                engine="wolfram",
                note="La imagen se exportó del gráfico Wolfram del notebook. El ajuste numérico XPS/FTIR, cuando aplica, está documentado en el motor Python y el manifiesto.",
            )
        return dict(
            engine="python",
            note="Wolfram no completó la exportación; se conserva la figura Python y el notebook reproducible.",
        )
    except (OSError, subprocess.TimeoutExpired):
        return dict(
            engine="python",
            note="Wolfram no completó la exportación en el tiempo disponible; figura Python identificada.",
        )
    finally:
        for p in folder.glob("_wolfram.*"):
            p.unlink(missing_ok=True)
        script.unlink(missing_ok=True)
        rendered.unlink(missing_ok=True)


def plot_recipe(result, options):
    kind = result["kind"]
    table = result.get("table", {})
    reverse = kind in ("xps", "ftir")
    style = dict(
        title=options.get("title", ""),
        x_label="Longitud de onda (nm)",
        y_label="Señal (u. a.)",
        colors=COLORS,
        background="#ffffff",
        line_width=2,
        font_size=13,
        legend=True,
    )
    series = []
    scatter = False
    if kind == "xps":
        x = table["x"]
        style.update(
            x_label="Energía de enlace (eV)",
            y_label={
                "counts": "Intensidad (cuentas)",
                "cps": "Intensidad (cuentas/s)",
                "arb": "Intensidad (u. a.)",
            }.get(options.get("intensity_unit"), "Intensidad (u. a.)"),
        )
        series = [
            dict(label="Datos", points=list(zip(x, table["raw"])), color=COLORS[0]),
            dict(
                label="Ajuste total", points=list(zip(x, table["fit"])), color=COLORS[1]
            ),
            dict(
                label="Fondo", points=list(zip(x, table["background"])), color=COLORS[2]
            ),
        ]
        series.extend(
            dict(
                label=c["label"],
                points=list(zip(x, curve)),
                color=COLORS[(i + 3) % len(COLORS)],
            )
            for i, (c, curve) in enumerate(
                zip(result["components"], table["components"])
            )
        )
    elif kind == "ftir":
        x = table["x"]
        style.update(x_label="Número de onda (cm⁻¹)", y_label="Absorbancia")
        series = [
            dict(
                label="Absorbancia original", points=list(zip(x, table["absorbance"]))
            ),
            dict(label="Línea base", points=list(zip(x, table["baseline"]))),
            dict(label="Corregida", points=list(zip(x, table["corrected"]))),
        ]
    elif kind == "particles":
        import numpy as np

        counts, edges = np.histogram(table["diameters"], bins="auto")
        series = [
            dict(
                label="Objetos aceptados",
                points=list(
                    zip(((edges[:-1] + edges[1:]) / 2).tolist(), counts.tolist())
                ),
            )
        ]
        style.update(
            x_label="Diámetro equivalente proyectado (nm)", y_label="Número de objetos"
        )
    else:
        series = result["plot_series"]
        scatter = kind == "plqy"
        style.update(
            y_label=(
                "Absorbancia"
                if kind == "uv"
                else (
                    "PL integrada (señal·nm)"
                    if kind == "plqy"
                    else "Intensidad PL (u. a.)"
                )
            )
        )
        if kind == "plqy":
            style["x_label"] = "Absorbancia en λexc"
    if kind in ("uv", "pl", "plqy") and isinstance(options.get("plot_style"), dict):
        patch = options["plot_style"]
        style.update(
            title=text(patch, "title", "", limit=200),
            x_label=text(patch, "x_label", style["x_label"], limit=200),
            y_label=text(patch, "y_label", style["y_label"], limit=200),
            line_width=value(patch, "line_width", 2, 0.5, 10),
            font_size=value(patch, "font_size", 13, 8, 28),
            legend=bool(patch.get("legend", True)),
        )
        import re

        colors = patch.get("colors", COLORS)
        if (
            not isinstance(colors, list)
            or not colors
            or any(
                not isinstance(c, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", c)
                for c in colors
            )
        ):
            raise ValueError("Paleta de gráfica inválida.")
        style["colors"] = colors
    style.update(
        title=text(options, "title", style["title"], limit=200),
        x_label=text(options, "x_label", "", limit=200) or style["x_label"],
        y_label=text(options, "y_label", "", limit=200) or style["y_label"],
    )
    return series, style, scatter, reverse


def plot(folder, result, options):
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    series, style, scatter, reverse = plot_recipe(result, options)
    kind = result["kind"]
    table = result.get("table", {})
    with plt.rc_context(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "black",
            "axes.labelweight": "bold",
            "axes.labelcolor": "black",
            "text.color": "black",
            "xtick.color": "black",
            "ytick.color": "black",
            "svg.fonttype": "none",
            "axes.spines.top": True,
            "axes.spines.right": True,
            "axes.labelsize": style["font_size"],
            "xtick.labelsize": max(8, style["font_size"] - 2),
            "ytick.labelsize": max(8, style["font_size"] - 2),
        }
    ):
        if kind == "xps":
            fig, (ax, resax) = plt.subplots(
                2,
                1,
                figsize=(10, 7),
                gridspec_kw={"height_ratios": [3, 1]},
                sharex=True,
            )
        else:
            fig, ax = plt.subplots(figsize=(10, 6))
            resax = None
        for i, s in enumerate(series):
            x, y = zip(*s["points"])
            color = s.get("color") or style["colors"][i % len(style["colors"])]
            if scatter and i < 2:
                ax.scatter(x, y, label=s["label"], color=color, s=24)
            elif kind == "particles":
                ax.bar(
                    x,
                    y,
                    color=COLORS[2],
                    label=s["label"],
                    width=(x[1] - x[0]) * 0.9 if len(x) > 1 else 1,
                )
            else:
                ax.plot(
                    x,
                    y,
                    label=s["label"],
                    color=color,
                    lw=style["line_width"],
                    linestyle="--" if (kind == "xps" and i == 2) else "-",
                )
        ax.set_ylabel(style["y_label"])
        ax.set_title(style["title"])
        if style["legend"]:
            ax.legend(loc="upper right", fontsize=9)
        ax.tick_params(direction="in", top=True, right=True)
        if reverse:
            ax.invert_xaxis()
        target = resax if resax is not None else ax
        target.set_xlabel(style["x_label"])
        if resax is not None:
            resax.plot(table["x"], table["residual"], color=COLORS[0], lw=0.8)
            resax.axhline(0, color=COLORS[2], lw=0.7)
            resax.set_ylabel("Residuo")
            resax.tick_params(direction="in", top=True, right=True)
        fig.tight_layout()
        for ext in ("svg", "png", "pdf"):
            fig.savefig(Path(folder) / ("Grafica." + ext), dpi=180, facecolor="white")
        plt.close(fig)
    return wolfram_recipe(result, options), style


def wolfram_recipe(result, options):
    """La misma receta numérica para el método y el notebook de conjunto."""
    from notebooks import plot_code, wl

    series, style, scatter, reverse = plot_recipe(result, options)
    kind = result["kind"]
    table = result.get("table", {})
    for s in series:
        s["points"] = [list(p) for p in s["points"]]
    code = plot_code(series, style, scatter)
    if reverse:
        code = code.replace(
            "grafico = ListLinePlot[datos, Evaluate[Sequence @@ estilo]];",
            'grafico = ListLinePlot[datos, Evaluate[Sequence @@ estilo], ScalingFunctions -> {"Reverse", None}];',
        )
    if kind == "xps":
        code += (
            "\nresiduos = "
            + wl([list(p) for p in zip(table["x"], table["residual"])])
            + ';\ngraficoPrincipal = grafico;\ngraficoResiduo = ListLinePlot[residuos, Frame -> True, Axes -> False, FrameTicks -> All, FrameStyle -> Black, FrameLabel -> (Style[#,Black,Bold]& /@ {"Energía de enlace (eV)", "Residuo"}), ScalingFunctions -> {"Reverse",None}, PlotStyle -> Darker[Green], ImageSize -> 900, AspectRatio -> .20];\ngrafico = GraphicsColumn[{graficoPrincipal,graficoResiduo},ImageSize->900];\ngrafico\n'
        )
    return code
