"""Tickets tabulados a partir de fuentes y resultados, sin inventar asignaciones."""

import hashlib
import json
import re
from pathlib import Path
import acquisitions
import organization


def read_spectra(path):
    from standard_data import read_table
    from spectra import read_series

    suffix = path.suffix.lower()
    if suffix not in (".csv", ".ssm", ".txt", ".tsv", ".xlsx"):
        return []
    if suffix == ".ssm":
        return read_series(path)
    layout = "shared"
    if suffix != ".xlsx":
        raw = path.read_bytes()[:2000]
        header = raw.decode(
            "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        ).splitlines()
        if len(header) > 1 and header[1].lower().count("wavelength") > 1:
            return read_series(path)
        header = header[0]
        if re.search(r"\b\w+_x\b", header) and re.search(r"\b\w+_y\b", header):
            layout = "pairs"
    return read_table(path, layout)


def features(points, kind):
    import numpy as np
    from scipy.signal import find_peaks

    data = np.asarray(points, dtype=float)
    if (
        data.ndim != 2
        or data.shape[1] != 2
        or len(data) < 7
        or not np.isfinite(data).all()
    ):
        return {}
    data = data[np.argsort(data[:, 0])]
    x, y = data.T
    if np.any(np.diff(x) <= 0) or x.min() <= 0:
        return {}
    k = max(2, min(20, len(y) // 30))
    background = np.interp(x, [x[0], x[-1]], [np.median(y[:k]), np.median(y[-k:])])
    signal = y - background
    noise = float(
        np.median(np.abs(np.diff(signal) - np.median(np.diff(signal))))
        / 0.67449
        / np.sqrt(2)
    )
    threshold = max(5 * noise, float(np.max(signal)) * 0.02, 1e-12)
    peaks, props = find_peaks(
        signal, prominence=threshold, distance=max(1, len(signal) // 200)
    )
    if not len(peaks):
        return dict(
            status="banda no resuelta",
            method="extremos lineales; prominencia ≥ max(5 MAD, 2 % altura)",
        )
    main = int(peaks[np.argmax(signal[peaks])])
    height = signal[main]
    if height <= 0:
        return {}
    fwhm = None
    left = main
    right = main
    half = height / 2
    while left > 0 and signal[left] > half:
        left -= 1
    while right < len(signal) - 1 and signal[right] > half:
        right += 1
    if left < main < right and signal[left] <= half and signal[right] <= half:
        a = float(
            np.interp(half, [signal[left], signal[left + 1]], [x[left], x[left + 1]])
        )
        b = float(
            np.interp(
                half, [signal[right], signal[right - 1]], [x[right], x[right - 1]]
            )
        )
        fwhm = b - a
    if kind == "UV-Vis":
        return dict(
            absorption_candidate_nm=float(x[peaks[-1]]),
            status="candidata de mayor longitud de onda; confirmar",
            method="máximos con prominencia tras línea base de extremos",
        )
    neighbours = [
        float(x[p])
        for p in peaks
        if p != main and (fwhm is None or abs(x[p] - x[main]) <= 2 * fwhm)
    ]
    return dict(
        peak_nm=float(x[main]),
        fwhm_nm=fwhm,
        secondary_maxima_nm=neighbours,
        shoulders=(
            "Revisar " + str(len(neighbours)) + " máximos secundarios cercanos"
            if neighbours
            else "No concluyente; revisar forma de banda"
        ),
        method="FWHM a media altura sobre línea base lineal de extremos; sin suavizar",
    )


def summary(store, record, group):
    files = group["files"]
    ids = group["event_ids"]
    related = [f for f in record["files"] if f["event"] in ids]
    signature = hashlib.sha256(
        json.dumps(
            [
                "summary-instrument-v3",
                [(f["id"], f["sha256"]) for f in related],
                organization.rules(record),
                group["date"],
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    key = group["id"]
    with store.db() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS measurement_summaries(id TEXT PRIMARY KEY,signature TEXT NOT NULL,data TEXT NOT NULL)"
        )
        row = db.execute(
            "SELECT data FROM measurement_summaries WHERE id=? AND signature=?",
            (key, signature),
        ).fetchone()
    if row:
        return json.loads(row[0])
    result = basic(record, group)
    rows = result["rows"]
    kind = group["kind"]
    metrics = []
    if kind in ("PL", "UV-Vis"):
        for f in files:
            try:
                curves = read_spectra(store.filepath(record["id"], f["id"]))
                for curve in curves[:40]:
                    if curve["label"].strip().casefold() in {
                        "hex",
                        "hexano",
                        "etoh",
                        "ethanol",
                        "blanco",
                        "blank",
                    }:
                        continue
                    item = features(curve["points"], kind)
                    if item:
                        metrics.append(
                            dict(
                                source_id=f["id"],
                                source=f["name"],
                                series=curve["label"],
                                **item,
                            )
                        )
            except (ValueError, OSError, UnicodeError, KeyError, TypeError):
                pass
        if metrics:
            item = metrics[0]
            rows.append(["Serie resumida", item["source"] + " / " + item["series"]])
            if item.get("peak_nm") is not None:
                rows.append(["Máximo PL", f"{item['peak_nm']:.4g} nm"])
                rows.append(
                    [
                        "FWHM estimado",
                        (
                            f"{item['fwhm_nm']:.4g} nm"
                            if item.get("fwhm_nm") is not None
                            else "No resuelto dentro del rango"
                        ),
                    ]
                )
                rows.append(["Hombros", item["shoulders"]])
            if item.get("absorption_candidate_nm") is not None:
                rows.append(
                    [
                        "Banda UV-Vis candidata",
                        f"{item['absorption_candidate_nm']:.4g} nm · confirmar",
                    ]
                )
            if len(metrics) > 1:
                rows.append(
                    ["Series con resumen", str(len(metrics)) + " · ver tabla completa"]
                )
    results = [
        f
        for f in related
        if f.get("role") in ("analysis", "extension_result")
        and (
            f["name"] == "Resultado.json"
            or f["name"].endswith("Resultado-Wolfram.json")
        )
    ]
    for f in results[-8:]:
        try:
            data = json.loads(store.filepath(record["id"], f["id"]).read_text())
            s = data.get("summary", data)
            if data.get("Tipo") == "TEM":
                rows.append(["Imagen analizada", data.get("Archivo", "Por registrar")])
                key = "Lado" if data.get("FraccionCuadrada", 0) > 0.5 else "Ancho"
                stat = data[key]
                rows.append(
                    [
                        "Tamaño 2D",
                        f"{stat['Media']:.4g}"
                        + (f" ± {stat['DE']:.3g}" if stat.get("DE") is not None else "")
                        + " nm (DE entre objetos)",
                    ]
                )
                rows.append(["Objetos medidos", str(data["N"])])
                if key == "Ancho":
                    rows.append(["Largo 2D", f"{data['Largo']['Media']:.4g} nm"])
            if data.get("Tipo") == "PLQY":
                rows.append(["PLQY calculado", f"{data['Porcentaje']:.4g} %"])
            if data.get("kind") == "particles":
                mean = s["mean_nm"]
                sd = s.get("sd_nm")
                rows.append(
                    [
                        "Tamaño 2D",
                        f"{mean:.4g}"
                        + (f" ± {sd:.3g}" if sd is not None else "")
                        + " nm (DE entre objetos)",
                    ]
                )
                rows.append(["Objetos medidos", str(s["accepted"])])
            if data.get("kind") == "plqy":
                q = s["quantum_yield"]
                rows.append(["PLQY calculado", f"{q['percent']:.4g} %"])
                rows.append(["Diluciones de muestra", str(q["sample"]["n"])])
        except (ValueError, OSError, KeyError, TypeError):
            continue
    analyses = [
        a
        for e in group["events"]
        for a in e.get("analyses", [])
        if a.get("result", {}).get("percent") is not None
    ]
    if analyses:
        rows.append(["PLQY registrado", f"{analyses[-1]['result']['percent']:.4g} %"])
    result["spectral_metrics"] = metrics
    result["method"] = (
        "ticket-v1; resultados calculados o datos de nombre, diferenciados"
    )
    with store.db() as db:
        db.execute(
            "INSERT OR REPLACE INTO measurement_summaries VALUES (?,?,?)",
            (key, signature, json.dumps(result, ensure_ascii=False, allow_nan=False)),
        )
    return result


def basic(record, group):
    sid = group["sample_id"]
    sample = next((s for s in record["samples"] if s["id"] == sid), {})
    rule = organization.sample_rule(record, sid)
    kind = group["kind"]
    files = group["files"]
    rows = [
        ["Muestra", rule.get("label") or sample.get("name", "")],
        ["Medición", group["title"]],
        ["Fecha", group["date"] or "NoDate"],
        ["Procedencia de fecha", group["date_basis"]],
        ["Archivos fuente", str(len(files))],
    ]
    if group["replicates"] > 1:
        rows.append(["Adquisiciones", str(group["replicates"])])
    if kind in ("XPS", "EDS"):
        regions = sorted(
            set(
                m.group(0).replace(" ", "")
                for f in files
                for m in re.finditer(
                    r"\b[A-Z][a-z]?\s?[1-7][spdf](?:\d/\d)?\b", f["name"]
                )
            )
        )
        if regions:
            rows.append(["Regiones / elementos", ", ".join(regions)])
        if any("survey" in f["name"].lower() for f in files):
            rows.append(["Survey", "Incluido"])
    if kind in ("TEM", "SEM"):
        images = [
            f
            for f in files
            if Path(f["name"]).suffix.lower()
            in (acquisitions.IMAGES | {".dm3", ".dm4"})
        ]
        rows.append(["Imágenes", str(len(images))])
        unique = len({f["sha256"] for f in images})
        if unique < len(images):
            rows.append(["Imágenes únicas por hash", str(unique)])
    if kind == "PLQY":
        dilutions = set(
            m.group(0).upper()
            for f in files
            for m in re.finditer(r"(?i)\b[DC]\d+\b", f["name"])
        )
        if dilutions:
            rows.append(["Diluciones identificadas", str(len(dilutions))])
    return dict(rows=rows, spectral_metrics=[])


def enrich(store, records, selected):
    chosen = {selected}
    changed = True
    while changed:
        changed = False
        for d in records:
            if d["id"] not in chosen and any(
                p in chosen for p in __import__("genealogy").parents(d)
            ):
                chosen.add(d["id"])
                changed = True
    output = []
    for d in records:
        if d["id"] in chosen:
            tickets = {g["id"]: summary(store, d, g) for g in acquisitions.groups(d)}
            d = dict(d, _tickets=tickets)
        output.append(d)
    return output
