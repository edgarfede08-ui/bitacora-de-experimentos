"""Ajuste de regiones XPS con áreas positivas y dobletes físicamente enlazados."""

import math
from functools import lru_cache
import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.optimize import least_squares, brentq
from scipy.special import voigt_profile
from .common import value, integer, text, jsonable
from .references import REGIONS, MATERIALS


@lru_cache(maxsize=2048)
def unit_voigt_width(eta):
    sigma = (1 - eta) / (2 * math.sqrt(2 * math.log(2)))
    gamma = eta / 2
    maximum = voigt_profile(0, sigma, gamma)
    return 2 * brentq(
        lambda x: voigt_profile(x, sigma, gamma) - maximum / 2, 0, 20, xtol=1e-12
    )


def profile(x, center, width, eta, shape):
    z = (x - center) / width
    gaussian = (
        math.sqrt(4 * math.log(2) / math.pi) * np.exp(-4 * math.log(2) * z * z) / width
    )
    if shape == "gaussian":
        return gaussian
    lorentz = 2 / (math.pi * width) / (1 + 4 * z * z)
    if shape == "lorentzian":
        return lorentz
    if shape == "pseudo_voigt":
        return (1 - eta) * gaussian + eta * lorentz
    scale = width / unit_voigt_width(float(eta))
    return voigt_profile(
        x - center,
        (1 - eta) * scale / (2 * math.sqrt(2 * math.log(2))),
        eta * scale / 2,
    )


def background(x, y, kind, endpoint_points=3):
    a = float(np.mean(y[:endpoint_points]))
    b = float(np.mean(y[-endpoint_points:]))
    if kind == "none":
        return np.zeros_like(y), dict(kind=kind, iterations=0, converged=True)
    base = np.interp(x, [x[0], x[-1]], [a, b])
    if kind == "linear":
        return base, dict(kind=kind, iterations=0, converged=True, endpoints=[a, b])
    if kind != "shirley":
        raise ValueError("Fondo XPS no reconocido.")
    # Eje creciente de energía de enlace. Se integra señal positiva sobre el
    # fondo; amortiguación evita oscilaciones sin alterar el dato original.
    for iteration in range(250):
        integral = cumulative_trapezoid(np.maximum(y - base, 0), x, initial=0)
        if integral[-1] <= np.finfo(float).eps:
            raise ValueError(
                "Shirley no encuentra señal positiva. Revisa extremos o usa otro fondo."
            )
        target = a + (b - a) * integral / integral[-1]
        new = 0.5 * base + 0.5 * target
        if np.max(np.abs(new - base)) <= 1e-7 * max(1, np.max(np.abs(y))):
            return new, dict(
                kind=kind,
                iterations=iteration + 1,
                converged=True,
                endpoints=[a, b],
                positive_integral=True,
            )
        base = new
    raise ValueError(
        "El fondo Shirley no convergió. Cambia los extremos o compara con un fondo lineal."
    )


def fit(points, options):
    arr = np.asarray(points, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != 2 or not np.isfinite(arr).all():
        raise ValueError("XPS requiere dos columnas numéricas finitas.")
    if not 20 <= len(arr) <= 12000:
        raise ValueError(
            "XPS admite de 20 a 12000 puntos por región; no ajustes un survey completo."
        )
    arr = arr[np.argsort(arr[:, 0])]
    x, y = arr.T
    if np.any(np.diff(x) <= 0):
        raise ValueError("La energía no puede repetirse.")
    shift = value(options, "energy_shift", 0, -30, 30)
    x = x + shift
    lo = value(options, "lo", float(x[0]))
    hi = value(options, "hi", float(x[-1]))
    if lo >= hi or hi - lo > 80:
        raise ValueError(
            "Selecciona una región de hasta 80 eV, con mínimo menor que máximo."
        )
    keep = (x >= lo) & (x <= hi)
    x = x[keep]
    y = y[keep]
    if len(x) < 20:
        raise ValueError("La región seleccionada tiene menos de 20 puntos.")
    if np.ptp(y) <= 1e-12:
        raise ValueError("La región no contiene variación de señal.")
    calibration = text(options, "calibration_note", required=True)
    material = options.get("material", "Otro")
    if material not in MATERIALS:
        raise ValueError("Escoge un material o la opción Otro.")
    region = options.get("region", "Pb 4f")
    if region not in REGIONS:
        raise ValueError("Región XPS desconocida.")
    ref = REGIONS[region]
    shape = options.get("shape", "voigt")
    if shape not in ("voigt", "pseudo_voigt", "gaussian", "lorentzian"):
        raise ValueError("Perfil XPS desconocido.")
    loss = options.get("loss", "linear")
    if loss not in ("linear", "soft_l1", "huber"):
        raise ValueError("Pérdida de ajuste desconocida.")
    weighting = options.get("weighting", "uniform")
    if weighting not in ("uniform", "poisson"):
        raise ValueError("Ponderación no reconocida.")
    if weighting == "poisson" and (
        options.get("intensity_unit") != "counts" or np.any(y < 0)
    ):
        raise ValueError(
            "La ponderación Poisson requiere cuentas sin normalizar y no negativas; CPS utiliza pesos uniformes."
        )
    sigma = np.sqrt(np.maximum(y, 1)) if weighting == "poisson" else np.ones(len(y))
    base, bg = background(
        x,
        y,
        options.get("background", "shirley"),
        integer(options, "endpoint_points", 3, 1, min(30, len(x) // 5)),
    )
    signal = y - base
    area_guess = max(float(np.trapezoid(np.maximum(signal, 0), x)), np.ptp(y) * 0.01)
    components = options.get("components")
    if not isinstance(components, list) or not 1 <= len(components) <= 6:
        raise ValueError(
            "Declara entre 1 y 6 componentes químicos; cada uno puede ser un doblete."
        )
    initial = []
    lower = []
    upper = []
    names = []
    specs = []
    fixed = {}
    instrument = value(options, "instrument_fwhm", 0, 0, 5)

    def parameter(name, start, a, b):
        if a > b or not a <= start <= b:
            raise ValueError("Cotas o valor inicial inválidos: " + name)
        if a == b:
            fixed[name] = float(a)
            return name
        names.append(name)
        initial.append(float(start))
        lower.append(float(a))
        upper.append(float(b))
        return name

    for i, c in enumerate(components):
        if not isinstance(c, dict):
            raise ValueError("Componente inválido.")
        label = text(c, "label", f"Componente {i+1}", True, 120)
        center = value(
            c, "center", float(x[np.argmax(signal)]), float(x[0]), float(x[-1])
        )
        a = value(c, "center_min", max(float(x[0]), center - 0.6))
        b = value(c, "center_max", min(float(x[-1]), center + 0.6))
        fmin = value(c, "fwhm_min", max(0.2, instrument), max(0.02, instrument), 15)
        fmax = value(c, "fwhm_max", 2.5, fmin, 20)
        width = value(c, "fwhm", 1, fmin, fmax)
        split = value(c, "split", ref["split"], 0, 30)
        ratio = value(c, "ratio", ref["ratio"], 0, 2)
        if (split == 0) != (ratio == 0):
            raise ValueError(
                "Un singlete requiere separación=0 y razón=0; un doblete necesita ambas positivas."
            )
        if split and (center + split > x[-1] or center + split < x[0]):
            raise ValueError(
                "La región debe contener ambos miembros del doblete de " + label + "."
            )
        if a < float(x[0]) or b + split > float(x[-1]):
            raise ValueError(
                "Las cotas del centro deben conservar el doblete completo dentro de la región: "
                + label
            )
        ident = str(i)
        spec = dict(
            label=label,
            reference=text(c, "reference", "", limit=1000),
            split=split,
            ratio=ratio,
            center=parameter(ident + ".center", center, a, b),
            fwhm=parameter(ident + ".fwhm", width, fmin, fmax),
            area=parameter(
                ident + ".area",
                value(c, "area", area_guess / len(components), 0, area_guess * 20),
                0,
                area_guess * 20,
            ),
        )
        if shape in ("voigt", "pseudo_voigt"):
            spec["eta"] = parameter(
                ident + ".eta",
                value(c, "eta", 0.3, 0, 1),
                value(c, "eta_min", 0, 0, 1),
                value(c, "eta_max", 1, 0, 1),
            )
        else:
            spec["eta"] = None
        specs.append(spec)

    def unpack(p):
        return {**fixed, **dict(zip(names, p))}

    def curves(p):
        vals = unpack(p)
        out = []
        for s in specs:
            center = vals[s["center"]]
            width = vals[s["fwhm"]]
            area = vals[s["area"]]
            eta = vals[s["eta"]] if s["eta"] else (1 if shape == "lorentzian" else 0)
            strong = profile(x, center, width, eta, shape)
            weak = (
                profile(x, center + s["split"], width, eta, shape) if s["split"] else 0
            )
            out.append(area * (strong + s["ratio"] * weak) / (1 + s["ratio"]))
        return np.asarray(out)

    def residual(p, target=y):
        return (base + np.sum(curves(p), axis=0) - target) / sigma

    if len(x) <= len(initial) + 2:
        raise ValueError("No hay suficientes puntos para los parámetros libres.")
    rng = np.random.default_rng(integer(options, "seed", 2026, 0, 2**31 - 1))
    starts = integer(options, "starts", 6, 1, 20)
    initial = np.array(initial)
    lower = np.array(lower)
    upper = np.array(upper)
    best = None
    for i in range(starts):
        start = (
            initial
            if i == 0
            else np.clip(
                initial + rng.normal(0, 0.12, len(initial)) * (upper - lower),
                lower + 1e-9 * (upper - lower),
                upper - 1e-9 * (upper - lower),
            )
        )
        attempt = least_squares(
            residual,
            start,
            bounds=(lower, upper),
            loss=loss,
            f_scale=value(options, "f_scale", 1, 1e-8, 1e12),
            max_nfev=integer(options, "max_nfev", 1500, 50, 5000),
            x_scale="jac",
            ftol=1e-9,
            xtol=1e-9,
            gtol=1e-9,
        )
        if (
            best is None
            or (attempt.success and not best.success)
            or (attempt.success == best.success and attempt.cost < best.cost)
        ):
            best = attempt
    if not best.success:
        raise ValueError(
            "El ajuste no convergió. Revisa componentes, cotas y resolución; no se guardó como resultado válido."
        )
    values = unpack(best.x)
    parts = curves(best.x)
    total = base + np.sum(parts, axis=0)
    res = y - total
    n = len(y)
    k = len(best.x)
    rss = float(res @ res)
    weighted = float(np.sum((res / sigma) ** 2))
    jac = best.jac
    singular = np.linalg.svd(jac, compute_uv=False)
    rank = int(np.linalg.matrix_rank(jac))
    condition = float(singular[0] / singular[-1]) if singular[-1] > 0 else math.inf
    warnings = []
    se = {}
    cov = None
    if rank == k and condition < 1e10 and loss == "linear":
        cov = np.linalg.inv(jac.T @ jac) * (
            1 if weighting == "poisson" else weighted / (n - k)
        )
        se = {name: float(math.sqrt(max(0, cov[i, i]))) for i, name in enumerate(names)}
    else:
        warnings.append(
            "Covarianza no fiable: parámetros correlacionados, rango deficiente o pérdida robusta. No se presentan errores estándar engañosos."
        )
    bounds_hit = [
        name
        for i, name in enumerate(names)
        if min(
            (best.x[i] - lower[i]) / (upper[i] - lower[i]),
            (upper[i] - best.x[i]) / (upper[i] - lower[i]),
        )
        < 1e-4
    ]
    if bounds_hit:
        warnings.append("Parámetros en una cota: " + ", ".join(bounds_hit))
    if condition > 1e7:
        warnings.append(
            "Alta correlación/condicionamiento: las especies podrían no ser distinguibles con estos datos."
        )
    step = float(np.median(np.diff(x)))
    results = []
    for i, s in enumerate(specs):
        center = values[s["center"]]
        width = values[s["fwhm"]]
        eta = values[s["eta"]] if s["eta"] else (1 if shape == "lorentzian" else 0)
        if width < 2 * step:
            warnings.append("FWHM submuestreado en " + s["label"] + ".")
        results.append(
            dict(
                label=s["label"],
                reference=s["reference"],
                center=center,
                fwhm=width,
                eta=eta,
                area=values[s["area"]],
                area_fraction=values[s["area"]] / sum(values[q["area"]] for q in specs),
                split=s["split"],
                weak_to_strong_area=s["ratio"],
                center_se=se.get(s["center"]),
                fwhm_se=se.get(s["fwhm"]),
                area_se=se.get(s["area"]),
            )
        )
    if (
        len(results) > 1
        and min(
            abs(a["center"] - b["center"])
            for i, a in enumerate(results)
            for b in results[i + 1 :]
        )
        < 0.35
    ):
        warnings.append(
            "Centros muy próximos: comparar un modelo más sencillo y otras regiones antes de asignar fases."
        )
    if (
        bg.get("endpoints", [0, 1])[1] < bg.get("endpoints", [0, 1])[0]
        and bg["kind"] == "shirley"
    ):
        warnings.append(
            "El fondo decrece hacia mayor BE; verifica extremos y elección de Shirley."
        )
    if 1 - rss / float(np.sum((y - y.mean()) ** 2)) < 0.9:
        warnings.append(
            "El ajuste explica poco de la variación observada. Revisa la región, el fondo y los residuos antes de interpretar áreas."
        )
    warnings.append(
        "Áreas relativas sólo dentro de esta región: no son porcentajes atómicos ni prueban una estructura core–shell. Incertidumbres condicionadas al fondo, calibración y modelo elegidos."
    )
    bootstrap = integer(options, "bootstrap", 0, 0, 40)
    intervals = []
    if bootstrap:
        draws = []
        for _ in range(bootstrap):
            target = (
                rng.poisson(np.maximum(total, 0))
                if weighting == "poisson"
                else total + rng.choice(res - np.mean(res), size=n, replace=True)
            )
            bfit = least_squares(
                lambda p: residual(p, target),
                best.x,
                bounds=(lower, upper),
                loss=loss,
                max_nfev=500,
                x_scale="jac",
            )
            if bfit.success:
                draws.append(bfit.x)
        if len(draws) >= max(5, bootstrap // 2):
            quant = np.quantile(draws, [0.025, 0.975], axis=0)
            intervals = [
                dict(parameter=name, low=float(quant[0, i]), high=float(quant[1, i]))
                for i, name in enumerate(names)
            ]
        else:
            warnings.append(
                "Bootstrap con pocas réplicas convergentes; no se publican intervalos."
            )
    metrics = dict(
        bootstrap_kind=(
            "paramétrico Poisson" if weighting == "poisson" else "residuos centrados"
        ),
        points=n,
        free_parameters=k,
        rss=rss,
        rmse=math.sqrt(rss / n),
        r2=1 - rss / float(np.sum((y - y.mean()) ** 2)),
        reduced_chi_square=weighted / (n - k) if weighting == "poisson" else None,
        aic=n * math.log(max(rss / n, 1e-300)) + 2 * k if loss == "linear" else None,
        bic=(
            n * math.log(max(rss / n, 1e-300)) + k * math.log(n)
            if loss == "linear"
            else None
        ),
        jacobian_rank=rank,
        condition_number=condition,
        starts=starts,
        converged=True,
    )
    return jsonable(
        dict(
            kind="xps",
            material=material,
            region=region,
            shape=shape,
            calibration_note=calibration,
            energy_shift=shift,
            components=results,
            metrics=metrics,
            background=bg,
            bootstrap_intervals=intervals,
            warnings=warnings,
            table=dict(
                x=x, raw=y, background=base, fit=total, residual=res, components=parts
            ),
            references=["nist-xps", "xps-guide", "shirley", ref["reference"], "scipy"],
        )
    )
