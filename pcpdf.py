"""Lectura fiel y verificable de la tabla PCPDF suministrada por el investigador."""

import hashlib
import math
import zipfile
from pathlib import Path
from defusedxml import ElementTree

NS = {
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
}


def rows(path, sheet):
    with zipfile.ZipFile(path) as archive:
        item = archive.getinfo("content.xml")
        if item.file_size > 24 * 1024 * 1024:
            raise ValueError("La tabla ODS supera el límite de lectura.")
        root = ElementTree.fromstring(archive.read(item))
    tab = next(
        (
            t
            for t in root.findall(".//table:table", NS)
            if t.get("{" + NS["table"] + "}name") == sheet
        ),
        None,
    )
    if tab is None:
        raise ValueError("Falta la hoja " + sheet)
    output = []
    for row in tab.findall("table:table-row", NS):
        values = []
        for cell in list(row):
            text = " ".join(
                "".join(p.itertext()) for p in cell.findall("text:p", NS)
            ).strip()
            value = cell.get("{" + NS["office"] + "}value")
            if (
                value is not None
                and cell.get("{" + NS["office"] + "}value-type") == "float"
            ):
                text = value
            repeat = int(cell.get("{" + NS["table"] + "}number-columns-repeated", "1"))
            # La cola vacía de Calc suele representar miles de columnas.
            if not text and repeat > 100:
                break
            if repeat > 100:
                raise ValueError("Repetición de columnas no admisible.")
            values.extend([text] * repeat)
        while values and values[-1] == "":
            values.pop()
        if values:
            output.append(values)
        if len(output) > 100000:
            raise ValueError("Demasiadas filas PCPDF.")
    return output


def load(path):
    path = Path(path)
    table = rows(path, "Diff_peaks")
    header = table[0]
    reflections = []
    issues = []
    for index, row in enumerate(table[1:], 2):
        row = row + [""] * max(0, len(header) - len(row))
        data = dict(zip(header, row))
        try:
            d = float(str(data.get("d[A]", "")).replace(",", "."))
        except ValueError:
            d = None
        valid = d is not None and math.isfinite(d) and 0.05 <= d <= 100
        hkl = "(" + ",".join(str(data.get(k, "")) or "?" for k in ("h", "k", "l")) + ")"
        item = dict(
            Tarjeta=data.get("PDF_number", ""),
            Formula=data.get("Formula", ""),
            Nombre=data.get("Name", ""),
            dAngstrom=d if d is not None and math.isfinite(d) else None,
            hkl=hkl,
            Intensidad=data.get("Int.", ""),
            Sistema=data.get("Cristal_Sys", ""),
            Fila=index,
            Hoja="Diff_peaks",
            Valido=valid and "?" not in hkl,
            ValorOriginalD=data.get("d[A]", ""),
        )
        reflections.append(item)
        if not valid or "?" in hkl:
            issues.append(
                dict(
                    Fila=index,
                    Motivo="d fuera de rango de revisión (0.05 a 100 Å), no numérico o índices incompletos.",
                    Valores=row[:9],
                )
            )
    return dict(
        Archivo=path.name,
        SHA256=hashlib.sha256(path.read_bytes()).hexdigest(),
        Hoja="Diff_peaks",
        Reflexiones=reflections,
        PorRevisar=issues,
        Convencion="g=1/d; g en nm^-1, d en angstrom; error=100*abs(dMedido-dRef)/dRef",
    )


def nearest(data, d_angstrom, tolerance=5, limit=30):
    if not math.isfinite(d_angstrom) or d_angstrom <= 0:
        raise ValueError("Distancia d positiva y finita.")
    hits = []
    for row in data["Reflexiones"]:
        if row["Valido"]:
            error = 100 * abs(d_angstrom - row["dAngstrom"]) / row["dAngstrom"]
            if error <= tolerance:
                hits.append(dict(row, ErrorPorcentaje=error))
    return sorted(hits, key=lambda r: r["ErrorPorcentaje"])[:limit]
