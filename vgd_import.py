"""Adaptación VGD de solo lectura: energía y cuentas originales verificables."""

import csv
import json
import struct
from pathlib import Path


def is_spectrum(source):
    """Los VGD también almacenan imágenes X/Y; nunca tratarlas como espectros."""
    import olefile
    with olefile.OleFileIO(source) as ole:
        axes = ole.openstream('VGDataAxes').read()
        if len(axes) < 16:
            raise ValueError("VGD sin dimensiones válidas.")
        return struct.unpack_from('<i', axes, 4)[0] == 1


def convert(source, folder):
    import numpy as np
    import olefile
    from vgd_reader import read_vgd
    from core import sha

    source, folder = Path(source), Path(folder)
    if source.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("VGD supera 64 MB; exporta la adquisición a tablas.")
    before = sha(source)
    if not is_spectrum(source):
        raise ValueError("Este VGD es una imagen X/Y, no un espectro de energía.")
    # El lector externo asume Al Kα si no encuentra energía; aquí se rechaza ese caso.
    with olefile.OleFileIO(source) as ole:
        props = ole.openstream('\x05Q5nw4m3lIjudbfwyAayojlptCa').read()
        energies = [struct.unpack_from('<f', props, i)[0] for i in range(0, len(props)-4, 4)]
        if not any(1480 < x < 1490 for x in energies):
            raise ValueError("VGD sin energía Al Kα verificable; exporta BE e intensidad desde Avantage.")
    parsed = read_vgd(str(source))
    if not 1 <= len(parsed.spectra) <= 120:
        raise ValueError("Número de espectros VGD no admitido.")
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, spectrum in enumerate(parsed.spectra, 1):
        x, raw = np.asarray(spectrum.binding_energy), np.asarray(spectrum.intensity)
        if x.ndim != 1 or x.shape != raw.shape or not 20 <= len(x) <= 300000 or not np.isfinite(x).all() or not np.isfinite(raw).all() or len(np.unique(x)) != len(x):
            raise ValueError("VGD con dimensiones o valores espectrales inválidos.")
        # La normalización del lector usa heurísticas de metadatos. Preservar cuentas
        # originales evita aplicarla silenciosamente y deja la corrección al análisis.
        dest = folder / f"Espectro-{i:03d}.csv"
        with dest.open('w', newline='', encoding='utf-8') as out:
            writer = csv.writer(out); writer.writerow(['Binding Energy (eV)', 'Raw intensity (counts)'])
            writer.writerows(zip(x, raw))
        rows.append(dict(path=str(dest), points=len(x), energy_min=float(x.min()), energy_max=float(x.max()),
                         spectrum_index=i, source_energy=float(spectrum.source_energy)))
    if sha(source) != before:
        raise ValueError("El VGD cambió durante su lectura.")
    info = dict(source=source.name, sha256=before, reader='vgd-reader 0.1.0', spectra=rows,
                signal='Cuentas originales; sin normalización temporal ni corrección de carbono',
                energy='BE = energía Al Kα detectada - energía cinética; revisar C1s',
                reference='https://github.com/gkerherve/vgd_reader')
    (folder/'Adaptacion-VGD.json').write_text(json.dumps(info, ensure_ascii=False, indent=2))
    return info
