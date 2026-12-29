"""CLI independiente: python -m metodos Peticion.json carpeta_resultados."""

import argparse
import csv
import json
import os
import sys
import zipfile
from pathlib import Path
from .common import write_json, text, value, jsonable, series
from . import VERSION


def calculate(request, folder):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(folder / "_cache_mpl"))
    kind = request.get("kind")
    options = request.get("options", {})
    inputs = request.get("inputs")
    if (
        not isinstance(options, dict)
        or not isinstance(inputs, list)
        or not 1 <= len(inputs) <= 12
    ):
        raise ValueError("Indica opciones y entre 1 y 12 fuentes.")
    if kind not in ("uv", "pl", "plqy", "xps", "ftir", "particles"):
        raise ValueError("Método desconocido.")
    from .references import REFERENCES
    from .rendering import plot, notebook

    if kind == "particles":
        if len(inputs) != 1:
            raise ValueError(
                "Analiza una imagen por ejecución para confirmar su calibración."
            )
        from .particles import analyze

        result, code = analyze(inputs[0], options, folder)
        _, style = plot(folder, result, options)
    else:
        tables = []
        for path in inputs:
            parsed, index = series(path, options)
            tables.append((parsed, index))
        if kind in ("xps", "ftir"):
            if len(inputs) != 1:
                raise ValueError("Ajusta una región o espectro por ejecución.")
            parsed, index = tables[0]
            if kind == "xps":
                from .xps import fit

                result = fit(parsed[index]["points"], options)
            else:
                from .ftir import analyze

                result = analyze(parsed[index]["points"], options)
        elif kind == "plqy":
            from spectra import quantum_yield

            if len(inputs) != 1:
                raise ValueError(
                    "Usa una tabla de diluciones para muestra y referencia."
                )
            parsed, _ = tables[0]
            if len(parsed) != 2:
                raise ValueError(
                    "PLQY requiere exactamente dos series: muestra y Rodamina B. Usa x,A,B o A_x,A_y,B_x,B_y."
                )
            reference = text(options, "reference_source", required=True)
            conditions = text(options, "conditions", required=True)
            qy = quantum_yield(
                parsed[0]["points"],
                parsed[1]["points"],
                value(options, "phi_reference", 0, 1e-8, 1),
                value(options, "n_sample", 0, 1e-8, 5),
                value(options, "n_reference", 0, 1e-8, 5),
            )
            curves = [
                dict(
                    label="Muestra · " + parsed[0]["label"], points=parsed[0]["points"]
                ),
                dict(
                    label="Rodamina B · " + parsed[1]["label"],
                    points=parsed[1]["points"],
                ),
            ]
            for p, key in zip(parsed, ("sample", "reference")):
                x = [r[0] for r in p["points"]]
                f = qy[key]
                curves.append(
                    dict(
                        label="Ajuste " + key,
                        points=[
                            [a, f["intercept"] + f["slope"] * a]
                            for a in (min(x), max(x))
                        ],
                    )
                )
            result = dict(
                kind=kind,
                quantum_yield=qy,
                reference_source=reference,
                conditions=conditions,
                plot_series=curves,
                warnings=qy["warnings"]
                + [
                    "La incertidumbre mostrada sólo propaga las pendientes; no incluye Φ de referencia ni índices de refracción."
                ],
                references=["plqy"],
            )
        else:
            import numpy as np

            curves = []
            normalization = options.get("normalization", "none")
            if normalization not in ("none", "max", "area"):
                raise ValueError("Normalización desconocida.")
            for path, (parsed, _) in zip(inputs, tables):
                for s in parsed:
                    points = np.asarray(s["points"], float)
                    keep = np.ones(len(points), bool)
                    if options.get("lo") not in ("", None):
                        keep &= points[:, 0] >= value(options, "lo", 0)
                    if options.get("hi") not in ("", None):
                        keep &= points[:, 0] <= value(options, "hi", 0)
                    points = points[keep]
                    if len(points) < 2:
                        raise ValueError(
                            "Cada serie debe conservar al menos dos puntos."
                        )
                    divisor = (
                        float(np.max(points[:, 1]))
                        if normalization == "max"
                        else (
                            float(np.trapezoid(points[:, 1], points[:, 0]))
                            if normalization == "area"
                            else 1
                        )
                    )
                    if divisor <= 0:
                        raise ValueError(
                            "No se puede normalizar con máximo o área no positivos."
                        )
                    points[:, 1] /= divisor
                    curves.append(
                        dict(
                            label=(Path(path).stem + " · " if len(inputs) > 1 else "")
                            + s["label"],
                            points=points.tolist(),
                        )
                    )
            labels = options.get("labels", [])
            if labels:
                if (
                    not isinstance(labels, list)
                    or len(labels) != len(curves)
                    or any(
                        not isinstance(s, str) or not s.strip() or len(s) > 160
                        for s in labels
                    )
                ):
                    raise ValueError(
                        "Escribe un nombre por serie, sin dejar nombres vacíos."
                    )
                for s, label in zip(curves, labels):
                    s["label"] = label
            if len(curves) > 40:
                raise ValueError("Máximo 40 curvas por figura.")
            result = dict(
                kind=kind,
                normalization=normalization,
                plot_series=curves,
                warnings=[],
                references=[],
            )
        code, style = plot(folder, result, options)
    summary = {
        k: v
        for k, v in result.items()
        if k not in ("table", "plot_series", "particles")
    }
    result["summary"] = summary
    if result.get("table") and kind in ("xps", "ftir"):
        table = result["table"]
        keys = [k for k, v in table.items() if k != "components"]
        with (folder / "Curvas.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(keys)
            writer.writerows(zip(*(table[k] for k in keys)))
        if kind == "xps":
            with (folder / "Componentes.csv").open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["x"] + [c["label"] for c in result["components"]])
                writer.writerows(zip(table["x"], *table["components"]))
    if kind == "ftir":
        with (folder / "Bandas.csv").open("w", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "wavenumber",
                    "height",
                    "prominence",
                    "width_half_prominence",
                ],
            )
            writer.writeheader()
            writer.writerows(result["bands"])
    description = (
        "Método "
        + kind
        + " · motor "
        + VERSION
        + "\nContexto y fuentes: "
        + json.dumps(request.get("context", {}), ensure_ascii=False)
        + "\n"
        + json.dumps(summary, ensure_ascii=False, indent=2)
    )
    rendering = notebook(
        folder,
        code,
        text(options, "title", "Análisis " + kind, limit=200),
        description,
        options.get("evaluate_wolfram", True),
    )
    result["rendering"] = rendering
    result["method_version"] = VERSION
    write_json(folder / "Resultado.json", jsonable(result))
    refs = [r for r in REFERENCES if r["id"] in result.get("references", [])]
    write_json(folder / "Referencias.json", refs)
    portable = dict(request)
    portable["inputs"] = []
    for i, path in enumerate(inputs):
        source = Path(path)
        name = (
            ("Imagen-original" + source.suffix.lower())
            if kind == "particles"
            else f"Entrada-{i+1:02d}" + source.suffix.lower()
        )
        target = folder / name
        if source.resolve() != target.resolve() and not target.exists():
            __import__("shutil").copy2(source, target)
        portable["inputs"].append(name)
    write_json(folder / "Peticion.json", portable)
    import importlib.metadata

    write_json(
        folder / "Entorno.json",
        {
            name: importlib.metadata.version(name)
            for name in ("numpy", "scipy", "matplotlib", "Pillow", "openpyxl")
        },
    )
    # Copia del motor permite reproducir el análisis fuera de la interfaz.
    with zipfile.ZipFile(
        folder / "Motor-reproducible.zip", "w", zipfile.ZIP_DEFLATED
    ) as z:
        package = Path(__file__).resolve().parent
        for source in sorted(package.glob("*.py")):
            z.write(source, "metodos/" + source.name)
        for name in ("notebooks.py", "standard_data.py", "spectra.py"):
            z.write(package.parent / name, name)
        z.writestr(
            "LEEME.txt",
            "Instala las versiones de Entorno.json y openpyxl si usas XLSX. Ejecuta python -m metodos Peticion.json salida. En Peticion.json ajusta inputs a tus fuentes. Los notebooks contienen las tablas y gráficas para Wolfram. Las imágenes requieren su original y calibración.\n",
        )
    shutil = __import__("shutil")
    shutil.rmtree(folder / "_cache_mpl", ignore_errors=True)
    return dict(
        summary=summary,
        rendering=rendering,
        files=[p.name for p in folder.iterdir() if p.is_file()],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        request = json.loads(args.request.read_text())
        request["inputs"] = [
            (
                str((args.request.resolve().parent / Path(p)).resolve())
                if not Path(p).is_absolute()
                else p
            )
            for p in request.get("inputs", [])
        ]
        result = calculate(request, args.output)
        print(json.dumps(dict(ok=True, **result), ensure_ascii=False, allow_nan=False))
    except Exception as e:
        print(json.dumps(dict(ok=False, error=str(e)), ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
