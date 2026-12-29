"""Orquesta el motor separado y registra paquetes verificables como adjuntos."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from metodos.references import REFERENCES, REGIONS, MATERIALS


def catalog():
    return dict(
        methods=[
            dict(id=k, label=v)
            for k, v in [
                ("uv", "UV-Vis"),
                ("pl", "PL"),
                ("plqy", "PLQY · Rodamina B"),
                ("particles", "Tamaños TEM / SEM"),
                ("xps", "Ajustes XPS"),
                ("ftir", "FTIR"),
            ]
        ],
        regions=REGIONS,
        materials=MATERIALS,
        references=REFERENCES,
        available=all(
            importlib.util.find_spec(m) for m in ("numpy", "scipy", "matplotlib")
        ),
        wolfram=bool(shutil.which("WolframKernel")),
        latex=bool(shutil.which("xelatex")),
    )


def run(store, payload):
    from core import uid, encode, sha, now

    record_id = payload.get("experiment")
    event_id = payload.get("event")
    d = store.get(record_id)
    event = next((e for e in d["events"] if e["id"] == event_id), None)
    if not event:
        raise ValueError("Selecciona el seguimiento donde guardar el análisis.")
    ids = payload.get("files")
    if (
        not isinstance(ids, list)
        or not ids
        or len(ids) > 12
        or len(set(ids)) != len(ids)
    ):
        raise ValueError(
            "Selecciona de 1 a 12 archivos de la misma caracterización, sin repetir."
        )
    files = []
    for ident in ids:
        f = next(
            (f for f in d["files"] if f["id"] == ident and f["event"] == event_id), None
        )
        if not f or f.get("role") in (
            "preview",
            "notebook",
            "method",
            "manifest",
            "analysis",
            "analysis_input",
            "figure",
            "report",
        ):
            raise ValueError(
                "Escoge datos originales del seguimiento, no un resultado generado."
            )
        files.append(f)
    kind = payload.get("kind")
    options = payload.get("options", {})
    if kind not in {m["id"] for m in catalog()["methods"]} or not isinstance(
        options, dict
    ):
        raise ValueError("Método u opciones inválidos.")
    if not catalog()["available"]:
        raise ValueError(
            "Faltan las dependencias numéricas del entorno privado de la app."
        )
    options = dict(options)
    if kind in ("uv", "pl", "plqy"):
        options["plot_style"] = store.configuration()["plot_styles"][
            {"uv": "uv", "pl": "pl", "plqy": "qy"}[kind]
        ]
    bundle = uid()
    with tempfile.TemporaryDirectory(prefix="bitacora-metodos-") as temp:
        base = Path(temp)
        output = base / "salida"
        request_path = base / "peticion.json"
        sources = []
        for f in files:
            path = store.filepath(record_id, f["id"])
            sources.append(dict(id=f["id"], name=f["name"], sha256=sha(path)))
        request = dict(
            kind=kind,
            options=options,
            inputs=[str(store.filepath(record_id, f["id"])) for f in files],
            context=dict(
                record_id=record_id,
                event_id=event_id,
                sample_id=event["sample"],
                record_name=d["name"],
                event_kind=event["kind"],
                event_date=event["date"],
                sources=sources,
            ),
        )
        request_path.write_text(encode(request), encoding="utf-8")
        env = {
            **os.environ,
            "MPLCONFIGDIR": str(base / "cache"),
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }
        try:
            process = subprocess.run(
                [sys.executable, "-m", "metodos", str(request_path), str(output)],
                cwd=Path(__file__).resolve().parent,
                env=env,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except subprocess.TimeoutExpired:
            raise ValueError(
                "El método superó cinco minutos. Reduce puntos, componentes, arranques o bootstrap; no se guardaron resultados parciales."
            ) from None
        try:
            reply = json.loads(process.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            raise ValueError(
                "El motor no devolvió un resultado válido: " + process.stderr[-1200:]
            ) from None
        if process.returncode or not reply.get("ok"):
            raise ValueError(reply.get("error") or process.stderr[-1200:])
        manifest = dict(
            version=1,
            id=bundle,
            created=now(),
            method=kind,
            record_id=record_id,
            event_id=event_id,
            sources=sources,
            options=options,
            result=reply["summary"],
            rendering=reply["rendering"],
            files={p.name: sha(p) for p in output.iterdir() if p.is_file()},
        )
        (output / "Manifest.json").write_text(encode(manifest), encoding="utf-8")
        specs = []
        for p in sorted(output.iterdir()):
            if not p.is_file():
                continue
            role = (
                "notebook"
                if p.suffix.lower() == ".nb"
                else (
                    "preview"
                    if p.name == "Grafica.svg"
                    else (
                        "figure"
                        if p.suffix.lower() in (".png", ".pdf")
                        else (
                            "manifest"
                            if p.name
                            in (
                                "Manifest.json",
                                "Referencias.json",
                                "Entorno.json",
                                "Peticion.json",
                            )
                            else (
                                "method"
                                if p.suffix.lower() in (".wl", ".zip", ".py")
                                else (
                                    "analysis_input"
                                    if p.name.startswith(
                                        ("Entrada-", "Imagen-original")
                                    )
                                    else "analysis"
                                )
                            )
                        )
                    )
                )
            )
            specs.append(
                dict(
                    name=p.name,
                    source=p,
                    original="Método " + kind + " · motor separado",
                    role=role,
                    bundle=bundle,
                    source_ids=ids,
                    preview_engine=reply["rendering"]["engine"],
                )
            )
        with store.lock:
            if store.get(record_id).get("_revision") != d.get("_revision"):
                raise ValueError(
                    "La ficha cambió durante el análisis. Ejecuta el método de nuevo para confirmar sus fuentes."
                )
            for source in sources:
                if sha(store.filepath(record_id, source["id"])) != source["sha256"]:
                    raise ValueError(
                        "Los datos cambiaron durante el análisis; no se guardaron resultados."
                    )
            attached = store.add_files(record_id, event_id, specs)
    return dict(
        bundle=bundle,
        files=attached,
        summary=reply["summary"],
        rendering=reply["rendering"],
        context=dict(
            record_name=d["name"], event_kind=event["kind"], event_date=event["date"]
        ),
    )


def history(store, record_id, event_id):
    """Versiones de análisis guardadas, sin reconstruirlas desde nombres de archivo."""
    d = store.get(record_id)
    if not any(e["id"] == event_id for e in d["events"]):
        raise ValueError("Selecciona un seguimiento existente.")
    entries = []
    manifests = [
        f
        for f in d["files"]
        if f["event"] == event_id and f["name"] == "Manifest.json" and f.get("bundle")
    ]
    for f in manifests[-50:]:
        m = json.loads(store.filepath(record_id, f["id"]).read_text())
        if not m.get("method") or "options" not in m:
            continue
        entries.append(
            dict(
                bundle=m["id"],
                created=m["created"],
                kind=m["method"],
                options=m["options"],
                sources=m["sources"],
                summary=m["result"],
                rendering=m["rendering"],
                experiment=record_id,
                event=event_id,
                context=dict(
                    record_name=d["name"],
                    event_kind=next(
                        e["kind"] for e in d["events"] if e["id"] == event_id
                    ),
                ),
                files=[x for x in d["files"] if x.get("bundle") == m["id"]],
            )
        )
    return list(reversed(entries))
