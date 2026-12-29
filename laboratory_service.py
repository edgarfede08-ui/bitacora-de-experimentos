"""Accesos explícitos a los programas interactivos de Mathematica."""

import hashlib
import json
import shutil
from pathlib import Path
from core import encode, sha
from notebooks import wl
import extension_service as extensions
import pcpdf

KINDS = ("XPS", "SAED", "TEM")
SURVEY = [
    dict(Nombre="Pb 4f", Buscar=[136.0, 140.5], Separacion=4.87, Ratio=0.75),
    dict(Nombre="Br 3d", Buscar=[66.0, 71.5], Separacion=1.04, Ratio=2 / 3),
    dict(Nombre="Cs 3d", Buscar=[722.0, 728.0], Separacion=14.0, Ratio=2 / 3),
    dict(
        Nombre="S 2p / Cs 4p",
        Buscar=[159.0, 166.0],
        Separacion=0.0,
        Ratio=0.0,
        Nota="Posible solapamiento. No identifica azufre por si solo.",
    ),
    dict(Nombre="Cs 4d", Buscar=[73.0, 82.0], Separacion=2.3, Ratio=2 / 3),
    dict(Nombre="Pb 4d", Buscar=[409.0, 418.0], Separacion=23.0, Ratio=2 / 3),
    dict(Nombre="Br 3p", Buscar=[179.0, 190.0], Separacion=7.5, Ratio=0.5),
    dict(Nombre="C 1s", Buscar=[282.0, 288.0], Separacion=0.0, Ratio=0.0),
    dict(Nombre="N 1s", Buscar=[396.0, 404.0], Separacion=0.0, Ratio=0.0),
    dict(Nombre="O 1s", Buscar=[527.0, 536.0], Separacion=0.0, Ratio=0.0),
]
SURVEY_SOURCES = [
    "https://srdata.nist.gov/xps/",
    "https://assets.thermofisher.com/TFS-Assets/MSD/posters/xps-elements-table-ps0125.pdf",
    "https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/non-metal/sulfur.html",
    "https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=928898",
]
WINDOWS = {
    "Pb 4f": [134.0, 148.0],
    "S 2p": [157.0, 173.0],
    "Br 3d": [64.0, 74.0],
    "Cs 3d": [718.0, 744.0],
    "C 1s": [280.0, 292.0],
    "O 1s": [525.0, 538.0],
}


def write_catalog(folder):
    (folder / "Catalogo-XPS.json").write_text(
        encode(
            dict(
                Presets=extensions.catalog()["presets"],
                Ventanas=WINDOWS,
                Survey=SURVEY,
                FuentesSurvey=SURVEY_SOURCES,
            )
        )
    )


def start_button(kind):
    label = {
        "XPS": "Iniciar deconvolución XPS",
        "SAED": "Iniciar selección de anillos y puntos",
        "TEM": "Iniciar análisis de partículas",
    }[kind]
    code = (
        'Module[{Carpeta=NotebookDirectory[EvaluationNotebook[]],Peticion},SetDirectory[Carpeta];Scan[Get[FileNameJoin[{Carpeta,#}]]&, {"Comun.wl","Xps.wl","Tem.wl","Saed.wl","Survey.wl","Laboratorio.wl"}];Peticion=Import[FileNameJoin[{Carpeta,"Peticion-Wolfram.json"}],"RawJSON"];CreateDocument[ExpressionCell[BitacoraLab`PanelLaboratorio[Peticion,Carpeta],"Output"],WindowTitle->'
        + wl(label)
        + ',WindowSize->{1250,900},StyleDefinitions->"Default.nb"]]'
    )
    return (
        "Cell[BoxData[ButtonBox["
        + wl(label)
        + ",ButtonFunction->(("
        + code
        + ')&),Evaluator->Automatic,Enabled->True,Method->"Queued"]],"Output"]'
    )


def signature(kind):
    return hashlib.sha256(
        encode(
            dict(
                kind=kind,
                version=2,
                adapter=sha(Path(__file__).with_name("vgd_import.py")),
                modules={
                    name: sha(extensions.PROGRAM / name) for name in extensions.MODULES
                },
                catalog=extensions.catalog()["presets"],
                windows=WINDOWS,
                survey=SURVEY,
            )
        ).encode()
    ).hexdigest()


def open_program(store, payload, launch=True):
    kind = payload.get("kind")
    if kind not in KINDS:
        raise ValueError("Selecciona XPS, TEM o SAED.")
    rid = payload.get("experiment")
    eid = payload.get("event")
    sig = signature(kind)
    if rid:
        from journals import state

        info = state(store)
        if info["members"].get(rid) != info["active"]:
            raise ValueError("Selecciona una síntesis de la bitácora activa.")
        d = store.get(rid)
        event = next(
            (
                e
                for e in d["events"]
                if e["id"] == eid
                and e.get("activity_type") != "documentacion_protocolo"
            ),
            None,
        )
        if not event or kind not in __import__("instruments").techniques(event["kind"]):
            raise ValueError("Selecciona un seguimiento de " + kind + ".")
        import organization

        projected = organization.projected_records(store, [d])[0]
        if (
            organization.sample_status(projected, event["sample"]) == "unassigned"
            or organization.rules(projected)["event_rules"].get(eid, {}).get("status")
            == "unassigned"
        ):
            raise ValueError(
                "Confirma el origen de esta medición antes de asociar el análisis."
            )
        suffixes = (
            {".csv", ".txt", ".tsv", ".xlsx", ".vgd"}
            if kind == "XPS"
            else {".dm3", ".dm4", ".tif", ".tiff", ".png", ".jpg", ".jpeg", ".bmp"}
        )
        files = [
            f
            for f in d["files"]
            if f["event"] == eid
            and f.get("role") not in extensions.GENERATED
            and Path(f["name"]).suffix.lower() in suffixes
        ]
        omitted = []
        if kind == "XPS":
            from vgd_import import is_spectrum
            for f in list(files):
                if Path(f["name"]).suffix.lower() == ".vgd" and not is_spectrum(store.filepath(rid, f["id"])):
                    files.remove(f)
                    omitted.append(dict(name=f["name"], reason="Imagen VGD X/Y; se conserva como adjunto, no se ajusta como espectro."))
        if "TEM" in __import__("instruments").techniques(event["kind"]) and "SAED" in __import__("instruments").techniques(event["kind"]):
            from dm_import import read
            files = [f for f in files if Path(f["name"]).suffix.lower() not in (".dm3", ".dm4") or read(store.filepath(rid, f["id"]))[1]["kind"] == kind]
        chosen = payload.get("file")
        if kind == "SAED":
            if chosen and not any(f["id"] == chosen for f in files):
                raise ValueError("La imagen seleccionada no corresponde a SAED; elige el patrón con calibración recíproca o la detección automática.")
            files = [
                next(
                    (f for f in files if f["id"] == chosen), files[0] if files else None
                )
            ]
            files = [f for f in files if f]
        if kind != "XPS" and not files:
            raise ValueError(
                "Adjunta primero la imagen TEM/SAED al seguimiento, o abre el programa sin vincular."
            )
        ids = [f["id"] for f in files]
        cached = None
        for f in reversed(d["files"]):
            if f["event"] == eid and f.get("role") == "extension_manifest":
                manifest = json.loads(store.filepath(rid, f["id"]).read_text())
                if (
                    manifest.get("interactive")
                    and manifest.get("program_signature") == sig
                    and manifest.get("selected_files") == ids
                ):
                    cached = next(
                        (
                            n
                            for n in d["files"]
                            if n.get("bundle") == f.get("bundle")
                            and n["name"] == "Extension-" + kind + ".nb"
                        ),
                        None,
                    )
                    if cached:
                        break
        if cached:
            nb = cached
        else:
            components = extensions.catalog()["presets"]["Pb 4f"][:1]
            packet = extensions.prepare(
                store,
                dict(
                    experiment=rid,
                    event=eid,
                    kind=kind,
                    files=ids,
                    components=components,
                    options={"Formato": "Automatic"},
                    program_signature=sig,
                ),
                interactive=True,
            )
            nb = packet["notebook"]
        path = store.working_notebook(rid, nb["id"])
        result = dict(
            mode="linked",
            notebook=nb,
            experiment=rid,
            event=eid,
            kind=kind,
            path=str(path),
            omitted=omitted,
        )
    else:
        # Directorio por versión; volver a abrir conserva las ediciones y sesiones.
        folder = store.root / "06_Programas" / kind / sig[:16]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ("Extension-" + kind + ".nb")
        if not path.exists():
            for name in extensions.MODULES:
                shutil.copy2(extensions.PROGRAM / name, folder / name)
            write_catalog(folder)
            request = dict(
                Tipo=kind,
                Nombre="Programa independiente " + kind,
                Fuentes=[],
                Opciones={"Formato": "Automatic"},
                Componentes=extensions.catalog()["presets"]["Pb 4f"][:1],
                Salida="Resultados",
                CatalogoXPS="Catalogo-XPS.json",
            )
            if kind == "SAED":
                (folder / "PCPDF-Base.json").write_text(
                    encode(pcpdf.load(extensions.HERE.parent / "PCPDF_Cards_Data.ods"))
                )
                request["BasePCPDF"] = "PCPDF-Base.json"
            (folder / "Peticion-Wolfram.json").write_text(encode(request))
            extensions._notebook(folder, request, interactive=True)
        result = dict(mode="standalone", kind=kind, path=str(path))
    if launch:
        from file_actions import open_path

        open_path(path)
    return result
