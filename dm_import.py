"""Adaptador DM3/DM4: lectura binaria, píxeles TIFF idénticos y calibración trazable."""

import hashlib
import json
import os
from pathlib import Path


def read(path, dataset=0):
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/bitacora-mpl-dm")
    import numpy as np
    from ncempy.io import dm

    path = Path(path)
    with dm.fileDM(path) as stream:
        raw = stream.getDataset(dataset)
        tags = stream.allTags
        data = np.asarray(raw["data"])
        if data.ndim != 2 or data.size > 30000000 or np.iscomplexobj(data):
            raise ValueError(
                "Selecciona una imagen 2D real de hasta 30 millones de píxeles."
            )
        if not np.isfinite(data).all():
            raise ValueError("La imagen contiene intensidades no finitas.")
        scales = [float(x) for x in raw["pixelSize"]]
        units = [str(x) for x in raw["pixelUnit"]]

        def norm(unit):
            return (
                unit.lower()
                .replace("μ", "u")
                .replace("µ", "u")
                .replace("å", "a")
                .replace(" ", "")
            )

        factor = {"nm": 1.0, "um": 1000.0, "a": 0.1, "angstrom": 0.1, "m": 1e9}
        reciprocal = {
            "1/nm": 1.0,
            "nm^-1": 1.0,
            "nm-1": 1.0,
            "1/a": 10.0,
            "1/angstrom": 10.0,
            "1/um": 0.001,
        }
        normalized = [norm(u) for u in units]
        kind = (
            "TEM"
            if all(u in factor for u in normalized)
            else "SAED" if all(u in reciprocal for u in normalized) else "Por confirmar"
        )
        converted = (
            [
                s * (factor[u] if kind == "TEM" else reciprocal[u])
                for s, u in zip(scales, normalized)
            ]
            if kind != "Por confirmar"
            else []
        )
        metadata = {
            k: str(v)
            for k, v in tags.items()
            if any(
                t in k
                for t in (
                    "DataBar.Acquisition Date",
                    "DataBar.Acquisition Time",
                    "Microscope Info.Name",
                    "Microscope Info.Voltage",
                    "Microscope Info.Imaging Mode",
                    "Microscope Info.Indicated Magnification",
                    "Camera Length",
                )
            )
        }
        info = dict(
            source=path.name,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            dataset=dataset,
            shape=list(data.shape),
            dtype=str(data.dtype),
            pixel_size_yx=scales,
            pixel_unit_yx=units,
            pixel_origin_yx=[float(x) for x in raw.get("pixelOrigin", [])],
            kind=kind,
            scale_yx=converted,
            normalized_unit=(
                "nm/pixel"
                if kind == "TEM"
                else "nm^-1/pixel" if kind == "SAED" else None
            ),
            pixel_sha256=hashlib.sha256(data.tobytes()).hexdigest(),
            metadata=metadata,
            reader="ncempy",
            reader_note="Dataset científico; miniatura RGB omitida por el lector. Escalas en orden NumPy Y,X.",
        )
    return data, info


def convert(path, folder, dataset=0):
    import numpy as np
    import tifffile
    from PIL import Image

    data, info = read(path, dataset)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = Path(path).stem
    target = folder / (stem + ".tiff")
    tifffile.imwrite(
        target,
        data,
        photometric="minisblack",
        description=json.dumps(info, ensure_ascii=True),
        metadata=None,
    )
    if not np.array_equal(tifffile.imread(target), data):
        raise ValueError("La conversión TIFF no preservó exactamente los píxeles.")
    low, high = np.percentile(data, [0.5, 99.5])
    display = (
        np.clip((data.astype(float) - low) / max(float(high - low), 1e-12), 0, 1) * 255
    ).astype("uint8")
    preview = folder / (stem + "-vista.png")
    Image.fromarray(display).save(preview)
    info["tiff_pixel_equality"] = True
    info["preview_note"] = (
        "Contraste de visualización por percentiles 0.5–99.5; las intensidades del TIFF permanecen originales."
    )
    manifest = folder / (stem + "-calibracion.json")
    manifest.write_text(json.dumps(info, ensure_ascii=False, indent=2))
    return dict(tiff=target, preview=preview, manifest=manifest, info=info)
