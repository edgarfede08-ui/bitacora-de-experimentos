"""FTIR: conversión explícita, línea base revisable y bandas candidatas."""

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.signal import find_peaks, peak_widths, savgol_filter
from .common import value, integer, jsonable


def als(y, lam=1e6, p=0.01, iterations=40):
    n = len(y)
    d = sparse.diags(
        [np.ones(n - 2), -2 * np.ones(n - 2), np.ones(n - 2)],
        [0, 1, 2],
        shape=(n - 2, n),
        format="csc",
    )
    penalty = lam * (d.T @ d)
    w = np.ones(n)
    baseline = y.copy()
    for i in range(iterations):
        baseline = spsolve(sparse.diags(w, format="csc") + penalty, w * y)
        new = np.where(y > baseline, p, 1 - p)
        if np.max(np.abs(w - new)) < 1e-8:
            return baseline, i + 1
        w = new
    return baseline, iterations


def analyze(points, options):
    data = np.asarray(points, float)
    if (
        data.ndim != 2
        or data.shape[1] != 2
        or not np.isfinite(data).all()
        or not 20 <= len(data) <= 50000
    ):
        raise ValueError("FTIR requiere de 20 a 50000 pares numéricos finitos.")
    data = data[np.argsort(data[:, 0])]
    x, y = data.T
    if np.any(np.diff(x) <= 0) or np.any(x <= 0):
        raise ValueError("El número de onda debe ser positivo y no repetirse.")
    lo = value(options, "lo", float(x[0]))
    hi = value(options, "hi", float(x[-1]))
    keep = (x >= lo) & (x <= hi)
    x = x[keep]
    y = y[keep]
    if lo >= hi or len(x) < 20:
        raise ValueError("La región FTIR necesita al menos 20 puntos.")
    original = y.copy()
    unit = options.get("signal_unit", "absorbance")
    if unit in ("percent_transmittance", "transmittance"):
        if np.any(y <= 0):
            raise ValueError(
                "La transmitancia debe ser mayor que cero para convertirla a absorbancia; no se recortan datos."
            )
        y = -np.log10(y / (100 if unit == "percent_transmittance" else 1))
    elif unit != "absorbance":
        raise ValueError("Declara si la señal es absorbancia, transmitancia o %T.")
    kind = options.get("baseline", "none")
    iterations = 0
    if kind == "none":
        base = np.zeros(len(y))
    elif kind == "linear":
        count = integer(options, "endpoint_points", 5, 1, min(100, len(y) // 5))
        base = np.interp(x, [x[0], x[-1]], [np.mean(y[:count]), np.mean(y[-count:])])
    elif kind == "als":
        if (
            np.max(np.abs(np.diff(x) - np.median(np.diff(x))))
            > np.median(np.diff(x)) * 0.05
        ):
            raise ValueError(
                "ALS necesita espaciado aproximadamente uniforme. Exporta una malla uniforme y conserva el original."
            )
        base, iterations = als(
            y,
            value(options, "lambda", 1e6, 1, 1e12),
            value(options, "asymmetry", 0.01, 0.00001, 0.49),
        )
    else:
        raise ValueError("Línea base FTIR desconocida.")
    corrected = y - base
    detected = corrected.copy()
    window = integer(options, "smooth_window", 0, 0, 501)
    if window:
        if window % 2 == 0 or window < 5 or window >= len(y):
            raise ValueError(
                "Savitzky–Golay requiere ventana impar ≥5 y menor que el número de puntos."
            )
        detected = savgol_filter(corrected, window, 2)
    noise = float(
        np.median(np.abs(np.diff(detected) - np.median(np.diff(detected))))
        / 0.67449
        / np.sqrt(2)
    )
    prominence = value(options, "prominence", max(3 * noise, 0.001), 1e-12, 1e12)
    step = float(np.median(np.diff(x)))
    distance = value(options, "min_distance", 5, 0, 1000)
    peaks, props = find_peaks(
        detected, prominence=prominence, distance=max(1, int(distance / step))
    )
    if len(peaks) > 300:
        raise ValueError(
            "Se detectaron más de 300 bandas. Aumenta prominencia o distancia mínima."
        )
    widths = (
        peak_widths(detected, peaks, rel_height=0.5) if len(peaks) else ([], [], [], [])
    )
    bands = [
        dict(
            wavenumber=float(x[i]),
            height=float(corrected[i]),
            prominence=float(props["prominences"][j]),
            width_half_prominence=float(
                np.interp(widths[3][j], np.arange(len(x)), x)
                - np.interp(widths[2][j], np.arange(len(x)), x)
            ),
        )
        for j, i in enumerate(peaks)
    ]
    warnings = [
        "Las bandas son candidatas, sin asignación automática de enlaces ni especies. Comparar con referencias, blanco y método de adquisición.",
        "La anchura se mide a media prominencia; no se presenta como FWHM de una banda deconvolucionada.",
    ]
    if kind != "none":
        warnings.append(
            "La corrección de línea base se conserva junto con la señal original y sus parámetros; verifica que no elimine bandas anchas."
        )
    return jsonable(
        dict(
            kind="ftir",
            signal_unit=unit,
            baseline=dict(kind=kind, iterations=iterations),
            bands=bands,
            noise_estimate=noise,
            warnings=warnings,
            references=["ftir-nist", "als"],
            table=dict(
                x=x,
                original=original,
                absorbance=y,
                baseline=base,
                corrected=corrected,
                detection_signal=detected,
            ),
        )
    )
