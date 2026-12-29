"""Generación y ejecución de segmentación calibrada con Wolfram Language."""

import json
import shutil
import subprocess
from pathlib import Path
from PIL import Image
from .common import value, integer, text


def analyze(path, options, folder):
    from notebooks import wl, input_cell

    path = Path(path)
    folder = Path(folder)
    if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"):
        raise ValueError("Usa PNG, JPEG, TIFF o BMP para tamaños de partícula.")
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("La imagen supera 64 MB.")
    with Image.open(path) as image:
        w, h = image.size
        if getattr(image, "n_frames", 1) != 1:
            raise ValueError(
                "Exporta un único plano de la imagen; no se analizan pilas TIFF automáticamente."
            )
        if w * h > 30000000:
            raise ValueError(
                "Máximo 30 millones de píxeles; recorta la región científica antes de importar."
            )
    calibration = value(options, "nm_per_pixel", 0, 0.000001, 1e6)
    calibration_note = text(options, "calibration_note", required=True)
    left = integer(options, "roi_left", 0, 0, w - 1)
    top = integer(options, "roi_top", 0, 0, h - 1)
    width = integer(options, "roi_width", w - left, 5, w - left)
    height = integer(options, "roi_height", h - top, 5, h - top)
    minimum = value(options, "min_area", 10, 1, width * height)
    maximum = value(options, "max_area", width * height, minimum, width * height)
    blur = value(options, "blur_sigma", 0.8, 0, 5)
    threshold = options.get("threshold", "auto")
    threshold_expr = (
        'FindThreshold[gris, Method -> "Cluster"]'
        if threshold == "auto"
        else repr(value(options, "threshold", 0.5, 0, 1))
    )
    dark = options.get("polarity", "dark")
    if dark not in ("dark", "bright"):
        raise ValueError("Indica si las partículas son oscuras o claras.")
    exclude = options.get("exclude_ids", [])
    if (
        not isinstance(exclude, list)
        or len(exclude) > 10000
        or any(isinstance(i, bool) or not isinstance(i, int) or i <= 0 for i in exclude)
    ):
        raise ValueError(
            "Los objetos excluidos se indican mediante IDs enteros positivos."
        )
    circularity = value(options, "min_circularity", 0, 0, 1)
    kernel = shutil.which("WolframKernel")
    if not kernel:
        raise ValueError(
            "Este método requiere WolframKernel local; no se sustituye por otra segmentación."
        )
    copied = folder / ("Imagen-original" + path.suffix.lower())
    shutil.copy2(path, copied)
    use_watershed = options.get("watershed", False)
    if not isinstance(use_watershed, bool):
        raise ValueError("Opción watershed inválida.")
    border = options.get("exclude_border", True)
    if not isinstance(border, bool):
        raise ValueError("Opción de bordes inválida.")
    code = """(* ::Section:: *)
(* Tamaños 2D proyectados: calibración declarada, ROI sin barra de escala. *)
baseDir = If[StringQ[$InputFileName] && $InputFileName != "", DirectoryName[$InputFileName], NotebookDirectory[]];
imagen = Import[FileNameJoin[{baseDir, IMAGEN}]];
roi = ImageTake[imagen, {TOP, BOTTOM}, {LEFT, RIGHT}];
gris = ColorConvert[roi, "Grayscale"];
PREPARACION
umbral = UMBRAL;
mascara = FillingTransform[Binarize[gris, umbral]];
SEGMENTACION
medidas = ComponentMeasurements[etiquetas, {"Area", "EquivalentDiskRadius", "Centroid", "Length", "Width", "Circularity", "AdjacentBorderCount"}];
seleccionadas = Select[medidas, (MINAREA <= #[[2,1]] <= MAXAREA && #[[2,6]] >= CIRCULARIDAD && BORDE && !MemberQ[EXCLUIDOS, #[[1]]]) &];
If[Length[seleccionadas] == 0, Print["Sin objetos aceptados: revisar ROI, umbral y filtros."]; Quit[2]];
escala = ESCALA;
filas = Map[Function[r, <|"id" -> r[[1]], "area_px2" -> N[r[[2,1]]], "diametro_equivalente_nm" -> N[2*r[[2,2]]*escala], "eje_mayor_nm" -> N[r[[2,4]]*escala], "eje_menor_nm" -> N[r[[2,5]]*escala], "circularidad" -> N[r[[2,6]]], "centro_x_px" -> N[r[[2,3,1]]], "centro_y_px" -> N[r[[2,3,2]]]|>], seleccionadas];
diametros = Lookup[filas, "diametro_equivalente_nm"];
grafico = Histogram[diametros, Automatic, "Count", Frame -> True, Axes -> False, FrameTicks -> All, FrameStyle -> Black, FrameLabel -> (Style[#,Black,Bold]& /@ {"Diámetro equivalente proyectado (nm)", "Número de objetos"}), ChartStyle -> RGBColor[0.20,0.48,0.31], PlotLegends -> Placed[{"Objetos aceptados"},{Right,Top}], ImageSize -> 900, Background -> White];
superposicion = Show[roi, Graphics[{Directive[RGBColor[0.05,0.50,0.25],Thick], Map[Function[r, {Circle[r[[2,3]], r[[2,2]]], Text[Style[ToString[r[[1]]], Black, Bold, 11], r[[2,3]]]}], seleccionadas]}]];
Export[FileNameJoin[{baseDir, "Segmentacion.png"}], superposicion];
Export[FileNameJoin[{baseDir, "Mascara.png"}], Colorize[etiquetas]];
Export[FileNameJoin[{baseDir, "Particulas.csv"}], Prepend[Values /@ filas, Keys[First[filas]]], "CSV"];
Export[FileNameJoin[{baseDir, "Particulas.json"}], <|"particles" -> filas, "threshold" -> N[umbral], "accepted" -> Length[filas], "segmented" -> Length[medidas], "mean_nm" -> N[Mean[diametros]], "median_nm" -> N[Median[diametros]], "sd_nm" -> If[Length[diametros]>1,N[StandardDeviation[diametros]],Null]|>, "RawJSON"];
"""
    preparation = ("gris = ColorNegate[gris];\n" if dark == "dark" else "") + (
        f"gris = GaussianFilter[gris, {blur!r}];\n" if blur else ""
    )
    segmentation = (
        "marcadores = MaxDetect[DistanceTransform[mascara], "
        + repr(value(options, "watershed_tolerance", 0.5, 0, 20))
        + "];\netiquetas = WatershedComponents[GradientFilter[mascara, 1], marcadores];\netiquetas = MapThread[If[#1 > 0, #2, 0] &, {ImageData[mascara], etiquetas}, 2];"
        if use_watershed
        else "etiquetas = MorphologicalComponents[mascara];"
    )
    replacements = dict(
        IMAGEN=wl(copied.name),
        TOP=top + 1,
        BOTTOM=top + height,
        LEFT=left + 1,
        RIGHT=left + width,
        PREPARACION=preparation,
        UMBRAL=threshold_expr,
        SEGMENTACION=segmentation,
        MINAREA=minimum,
        MAXAREA=maximum,
        CIRCULARIDAD=circularity,
        BORDE="#[[2,7]] == 0" if border else "True",
        EXCLUIDOS="{" + ",".join(map(str, exclude)) + "}",
        ESCALA=repr(calibration),
    )
    import re

    code = re.sub(
        r"\b(" + "|".join(replacements) + r")\b",
        lambda m: str(replacements[m.group(0)]),
        code,
    )
    # Return abandona sólo el método; nunca cierra el kernel del usuario.
    code = (
        "Module[{},\nClear[grafico];\n"
        + code.replace("Quit[2]", "Return[$Failed]")
        + "\n]"
    )
    script = folder / "Particulas.wl"
    script.write_text(code, encoding="utf-8")
    run = subprocess.run(
        [kernel, "-script", str(script)],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=140,
    )
    target = folder / "Particulas.json"
    if run.returncode or not target.exists():
        raise ValueError(
            "Wolfram no completó la segmentación: " + (run.stdout + run.stderr)[-1800:]
        )
    result = json.loads(target.read_text())
    if not result.get("accepted"):
        raise ValueError("Wolfram no encontró objetos aceptados.")
    warning = "Medición 2D por segmentación, no diámetro cristalográfico. Revisar máscara y agregados; una barra de escala dentro de la ROI puede contarse como objeto. La media depende de los filtros/exclusiones declarados."
    result.update(
        centroid_coordinate_system="Coordenadas Wolfram relativas a ROI: origen inferior izquierdo. La ROI se declara desde la esquina superior izquierda.",
        kind="particles",
        nm_per_pixel=calibration,
        calibration_note=calibration_note,
        roi=dict(left=left, top=top, width=width, height=height),
        warnings=[warning],
        references=["wolfram-particles"],
        table=dict(
            diameters=[r["diametro_equivalente_nm"] for r in result["particles"]]
        ),
    )
    script.unlink(missing_ok=True)
    return result, code
