import json
import math
from pathlib import Path


def value(data, key, default, lo=-math.inf, hi=math.inf):
    raw = data.get(key, default)
    if isinstance(raw, bool):
        raise ValueError("Valor numérico inválido: " + key)
    try:
        v = float(raw)
    except (TypeError, ValueError):
        raise ValueError("Valor numérico inválido: " + key) from None
    if not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError(f"{key} debe estar entre {lo:g} y {hi:g}.")
    return v


def integer(data, key, default, lo, hi):
    v = value(data, key, default, lo, hi)
    if int(v) != v:
        raise ValueError("Se necesita un entero: " + key)
    return int(v)


def text(data, key, default="", required=False, limit=2000):
    v = data.get(key, default)
    if not isinstance(v, str) or len(v) > limit or (required and not v.strip()):
        raise ValueError("Revisa " + key + ".")
    return v.strip()


def series(path, options):
    from standard_data import read_table

    data = read_table(path, options.get("layout", "shared"), options.get("sheet", ""))
    index = integer(options, "series_index", 0, 0, len(data) - 1)
    return data, index


def write_json(path, data):
    Path(path).write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )


def jsonable(value):
    if hasattr(value, "tolist"):
        return jsonable(value.tolist())
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value
