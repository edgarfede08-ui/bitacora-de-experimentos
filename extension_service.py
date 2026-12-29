"""Puente de archivos/JSON con extensiones Wolfram nativas y paquetes trazables."""

import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from core import HERE, uid, encode, now, sha
from notebooks import input_cell, wl
from acquisitions import GENERATED
import pcpdf

PROGRAM = HERE / "wolfram/Extensiones"
MODULES = (
    "Comun.wl",
    "Xps.wl",
    "Tem.wl",
    "Saed.wl",
    "Optica.wl",
    "Ejecutar.wls",
    "Laboratorio.wl",
    "Survey.wl",
)
TYPES = ("UV-Vis", "PL", "UV-Vis+PL", "PLQY", "XPS", "TEM", "SAED", "FTIR")
REFERENCES = [
    dict(
        title="Major et al., Practical guide for curve fitting in XPS",
        url="https://doi.org/10.1116/6.0000377",
        use="Restricciones físicas, residuos y complejidad del modelo.",
    ),
    dict(
        title="Shirley (1972)",
        url="https://doi.org/10.1103/PhysRevB.5.4709",
        use="Fondo integral fijo antes del ajuste.",
    ),
    dict(
        title="CsPbBr3 y PbBr2, estudio de control de estados de Pb (2025)",
        url="https://pubs.acs.org/jacsat/article/147/10/8881/3736356/Activated-Corrosion-and-Recovery-in-Lead-Mixed",
        use="Pb 4f: perovskita aproximadamente 138.1–138.4 eV; control PbBr2 138.9 eV. Hipótesis revisables.",
    ),
    dict(
        title="PbS QDs obtenidos con precursor PbBr2 (2015)",
        url="https://pubs.rsc.org/en/content/articlehtml/2015/ra/c5ra13499d",
        use="Componentes Pb 4f observadas a 137.5 y 138.5 eV, dependientes de superficie y preparación.",
    ),
    dict(
        title="Fotooxidación de PbS QDs (2018)",
        url="https://pmc.ncbi.nlm.nih.gov/articles/PMC5977355/",
        use="Posible contribución oxidada próxima a 138.3 eV. Revisar S 2p y O 1s.",
    ),
    dict(
        title="Gwyddion: importación de TIFF y dimensiones físicas",
        url="https://gwyddion.net/documentation/user-guide-en/specific-data-import.html",
        use="Confirmar dimensiones y unidades. TIFF genérico no implica escala conocida.",
    ),
    dict(
        title="Wolfram ComponentMeasurements",
        url="https://reference.wolfram.com/language/ref/ComponentMeasurements.html",
        use="MinimalBoundingBox da cuatro vértices del rectángulo orientado mínimo.",
    ),
    dict(
        title="PCPDF_Cards_Data.ods",
        url="",
        use="Tabla personal importada de JCPDS. Conservar tarjeta, fila, hkl y d originales.",
    ),
    dict(
        title="Bitacora-V2.nb",
        url="",
        use="DataSelectCol, SumRange y PLQYcalc; Φ=0.49, índices 1.375/1.36, editables. Rodamina B-21ago26-27ago (20 scans): excitación 400 nm, 13 ms, EtOH 99.98 %.",
    ),
    dict(
        title="XPS_Carbon_correction.nb",
        url="",
        use="Estándar local: C1s a 284.6 eV, shift común medido. No aplicar un desplazamiento fijo de 10 eV.",
    ),
]
REGIONS = {
    "Pb 4f": dict(
        split=4.87,
        ratio=0.75,
        seeds={
            "CsPbBr3": (138.0, 138.7),
            "PbBr2": (138.5, 139.4),
            "PbS": (137.0, 138.2),
            "Pb oxidado (hipótesis)": (138.1, 139.6),
            "Pb metálico (opcional)": (136.3, 137.3),
        },
    ),
    "S 2p": dict(
        split=1.16,
        ratio=0.5,
        seeds={
            "Sulfuro": (160.0, 162.0),
            "S superficial / ligandos": (162.0, 164.6),
            "S oxidado (hipótesis)": (166.0, 169.5),
        },
    ),
    "Br 3d": dict(
        split=1.04,
        ratio=2 / 3,
        seeds={"Bromuro (asignación por revisar)": (67.0, 69.8)},
    ),
    "Cs 3d": dict(
        split=14.0, ratio=2 / 3, seeds={"Cs (asignación por revisar)": (723.0, 726.0)}
    ),
    "C 1s": dict(
        split=0.0,
        ratio=0.0,
        seeds={
            "C-C / C-H (referencia)": (284.2, 285.0),
            "C-O": (285.5, 287.0),
            "O-C=O": (288.0, 290.0),
        },
    ),
    "O 1s": dict(split=0.0, ratio=0.0, seeds={"Oxígeno (hipótesis)": (529.0, 533.8)}),
}


def catalog(store=None):
    presets = {}
    for region, info in REGIONS.items():
        presets[region] = [
            dict(
                Nombre=name,
                CentroMin=lo,
                CentroMax=hi,
                Separacion=info["split"],
                Ratio=info["ratio"],
                FWHM=0.9,
                FWHMMin=0.3,
                FWHMMax=2.5,
            )
            for name, (lo, hi) in info["seeds"].items()
        ]
    return dict(
        types=TYPES,
        presets=presets,
        references=REFERENCES,
        wolfram=bool(shutil.which("WolframKernel")),
        pcpdf=(HERE.parent / "PCPDF_Cards_Data.ods").exists(),
        defaults=dict(
            ReferenciaCarbono=284.6,
            PhiReferencia=0.49,
            IndiceMuestra=1.375,
            IndiceReferencia=1.36,
            ExcitacionNm=400,
            RangoPL=[400, 600],
            Integracion="SumRange",
        ),
        equipment=equipment(store) if store else [],
    )


def equipment(store, payload=None):
    from instruments import catalog as seed_catalog

    with store.lock, store.db() as db:
        seed_catalog(db)
        if payload:
            name = payload.get("name", "").strip()
            profile = payload.get("profile", "Automatic")
            if (
                not name
                or len(name) > 200
                or profile not in ("Automatic", "Pares", "Compartida", "XPS")
            ):
                raise ValueError("Revisa equipo y formato de importación.")
            rows = [json.loads(r[0]) for r in db.execute("SELECT data FROM equipment")]
            old = next(
                (r for r in rows if r["name"].casefold() == name.casefold()), None
            )
            kinds = payload.get("techniques", (old or {}).get("techniques", []))
            if not isinstance(kinds, list) or len(kinds)>20 or any(not isinstance(k,str) or len(k)>100 for k in kinds):
                raise ValueError("Técnicas de equipo inválidas.")
            item = dict(
                id=old["id"] if old else uid(),
                name=name,
                profile=profile,
                techniques=payload.get("techniques", (old or {}).get("techniques", [])),
                notes=str(payload.get("notes", (old or {}).get("notes", "")))[:2000],
            )
            db.execute(
                "INSERT OR REPLACE INTO equipment VALUES (?,?)",
                (item["id"], encode(item)),
            )
            return item
        return [
            json.loads(r[0])
            for r in db.execute("SELECT data FROM equipment ORDER BY rowid")
        ]


def _literal(value):
    if isinstance(value, dict):
        return (
            "<|" + ",".join(wl(k) + "->" + _literal(v) for k, v in value.items()) + "|>"
        )
    if isinstance(value, list):
        return "{" + ",".join(_literal(v) for v in value) + "}"
    if isinstance(value, bool):
        return "True" if value else "False"
    if value is None:
        return "Null"
    return wl(value)


def validate_options(options):
    if not isinstance(options, dict) or len(encode(options)) > 30000:
        raise ValueError("Opciones inválidas.")

    def finite(value):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("Valores finitos requeridos.")
        if isinstance(value, dict):
            for entry in value.values():
                finite(entry)
        if isinstance(value, list):
            for entry in value:
                finite(entry)

    finite(options)
    for key in (
        "PhiReferencia",
        "IndiceMuestra",
        "IndiceReferencia",
        "ExcitacionNm",
        "AreaMin",
        "RatioCubo",
    ):
        if key in options and (
            isinstance(options[key], bool)
            or not isinstance(options[key], (int, float))
            or options[key] <= 0
        ):
            raise ValueError("Revisa el valor positivo de " + key)
    if not 0 < options.get("PhiReferencia", 0.49) <= 1:
        raise ValueError("Phi de referencia debe estar entre 0 y 1.")
    if "NmPorPixel" in options and (
        not isinstance(options["NmPorPixel"], (float, int)) or options["NmPorPixel"] < 0
    ):
        raise ValueError("Escala TEM inválida.")
    if "RangoPL" in options and (
        not isinstance(options["RangoPL"], list)
        or len(options["RangoPL"]) != 2
        or not all(isinstance(x, (float, int)) for x in options["RangoPL"])
        or not options["RangoPL"][0] < options["RangoPL"][1]
    ):
        raise ValueError("Revisa el rango de integración PL.")
    # Strings JSON se consideran datos. Nunca se evalúan como instrucciones.
    return options


def metadata(store, d, event, payload):
    values = payload.get("metadata") or {}
    if not values:
        return d
    allowed = {
        k: values[k]
        for k in ("date", "instrument", "conditions", "equipment_id", "equipment_ids", "laser_source", "laser_power", "laser_power_unit", "laser_pulses")
        if k in values
    }
    for key in ("instrument", "conditions", "equipment_id"):
        if key in allowed and (
            not isinstance(allowed[key], str) or len(allowed[key]) > 10000
        ):
            raise ValueError("Metadatos de medición inválidos.")
    if allowed.get("date"):
        from core import iso

        day = iso(allowed["date"])
        sample = next(s for s in d["samples"] if s["id"] == event["sample"])
        if day < max(d.get("date", ""), sample.get("date", "")):
            raise ValueError("La medición no puede preceder a su muestra.")
    if allowed.get("equipment_id") and not any(
        e["id"] == allowed["equipment_id"] for e in equipment(store)
    ):
        raise ValueError("Equipo inexistente.")
    from instruments import normalize
    measured = dict(event, **allowed)
    normalize(store, measured)
    allowed.update({k: measured[k] for k in ("equipment_ids", "equipment", "equipment_id", "instrument", "laser_source", "laser_power", "laser_power_unit", "laser_pulses") if k in measured})
    if all(event.get(k, "") == v for k, v in allowed.items()):
        return d
    with store.lock:
        fresh = store.get(d["id"])
        if fresh["_revision"] != d["_revision"]:
            raise ValueError("La ficha cambió. Actualiza la selección.")
        next(e for e in fresh["events"] if e["id"] == event["id"]).update(allowed)
        return store._save(fresh, "documentar equipo y condiciones de medición")


def _notebook(folder, request, interactive=False):
    kind = request["Tipo"]
    cells = [
        "Cell[" + wl("Extensión " + kind + " · " + request["Nombre"]) + ',"Title"]'
    ]

    if interactive:
        from laboratory_service import start_button

        cells += [
            "Cell["
            + wl(
                "Pulsa Iniciar para abrir el programa con controles. No es necesario evaluar los bloques de la receta."
            )
            + ',"Text"]',
            start_button(kind),
        ]

    def step(title, code, note=""):
        group = ["Cell[" + wl(title) + ',"Section"]']
        if note:
            group.append("Cell[" + wl(note) + ',"Text"]')
        group.append(input_cell(code))
        cells.append("Cell[CellGroupData[{" + ",".join(group) + "},Open]]")

    step(
        "Paso 1. Variables principales y módulos",
        'CarpetaPaso1 = NotebookDirectory[]; SetDirectory[CarpetaPaso1];\nScan[Get[FileNameJoin[{CarpetaPaso1,#}]]&, {"Comun.wl","Xps.wl","Tem.wl","Saed.wl","Optica.wl","Laboratorio.wl","Survey.wl"}];\nPeticionPaso1 = Import[FileNameJoin[{CarpetaPaso1,"Peticion-Wolfram.json"}],"RawJSON"];',
        "La extensión conserva sus fuentes verificadas. Las funciones discretas están en los módulos .wl adjuntos.",
    )
    step(
        "Paso 2. Importaciones, lista inicial y limpieza",
        'ArchivosPaso2 = PeticionPaso1["Fuentes"];\nOpcionesPaso2 = '
        + _literal(request.get("Opciones", {}))
        + ";\n"
        + (
            'SeriesPaso2 = Flatten[LeerSeries[#,Lookup[OpcionesPaso2,"Formato","Automatic"]]&/@ArchivosPaso2];\nDataset[KeyDrop[#,"Datos"]&/@SeriesPaso2]'
            if kind not in ("TEM", "SAED")
            else (
                "ImagenPaso2 = Import[First[ArchivosPaso2]];\nImagenPaso2"
                if request.get("Fuentes")
                else '"Seleccionar imagenes con el boton Iniciar"'
            )
        ),
        "Revisar formato, columnas y nombres antes de ajustar. Cada número se valida; las cadenas de los archivos no se ejecutan.",
    )
    if kind == "XPS":
        step(
            "Paso 3. Referencia de carbono y componentes",
            "ReferenciaCarbonoPaso3 = 284.6;\nComponentesPaso3 = "
            + _literal(request.get("Componentes", []))
            + ";\nDataset[ComponentesPaso3]",
            "Editar cotas y modelos según evidencia. El panel exige confirmar C1s antes de ajustar. El desplazamiento se aplica una sola vez a las regiones de la misma adquisición.",
        )
        panel = 'PanelXPS[Join[PeticionPaso1,<|"Opciones"->Join[OpcionesPaso2,<|"ReferenciaCarbono"->ReferenciaCarbonoPaso3|>],"Componentes"->ComponentesPaso3|>]]'
    elif kind == "TEM":
        panel = 'PanelTEM[Join[PeticionPaso1,<|"Opciones"->OpcionesPaso2|>]]'
    elif kind == "SAED":
        panel = 'PanelSAED[Join[PeticionPaso1,<|"Opciones"->OpcionesPaso2|>]]'
    else:
        panel = 'PanelOptica[Join[PeticionPaso1,<|"Opciones"->OpcionesPaso2|>]]'
    if interactive:
        panel = "BitacoraLab`PanelLaboratorio[PeticionPaso1,CarpetaPaso1]"
    step(
        "Paso 4. Análisis y ajustes finos",
        panel,
        (
            "SAED: definir 000, calibrar en nm^-1/pixel, seleccionar, calcular y aceptar planos. Centro o escala nuevos requieren seleccionar de nuevo los planos."
            if kind == "SAED"
            else "Los parámetros quedan visibles y editables. Guardar conserva el resultado y sus figuras en la carpeta Resultados."
        ),
    )
    step(
        "Paso 5. Exportaciones y regreso a la bitácora",
        'CarpetaResultadosPaso5 = FileNameJoin[{CarpetaPaso1,"Resultados"}];\nFileNames["*",CarpetaResultadosPaso5]',
        "En la aplicación pulsa «Recoger resultados de Mathematica» para adjuntar la tabla, el notebook calculado y las imágenes de esta versión.",
    )
    folder.joinpath("Extension-" + kind.replace("/", "-") + ".nb").write_text(
        "Notebook[{"
        + ",".join(cells)
        + "},WindowTitle->"
        + wl("Extensión " + kind)
        + ',CellContext->Notebook,StyleDefinitions->"Default.nb"]',
        encoding="utf-8",
    )


def prepare(store, payload, execute=False, interactive=False):
    rid = payload.get("experiment")
    eid = payload.get("event")
    d = store.get(rid)
    event = next((e for e in d["events"] if e["id"] == eid), None)
    if not event:
        raise ValueError("Selecciona una caracterización para el análisis.")
    kind = payload.get("kind")
    options = validate_options(payload.get("options", {}))
    if kind not in TYPES:
        raise ValueError("Selecciona un método disponible.")
    if kind == "FTIR":
        raise ValueError(
            "FTIR conserva el motor existente en Métodos → FTIR. Las extensiones nativas actuales son XPS, TEM, SAED y óptica."
        )
    ids = payload.get("files", [])
    if (
        not isinstance(ids, list)
        or not (0 if interactive and kind == "XPS" and not execute else 1)
        <= len(ids)
        <= 120
        or len(ids) != len(set(ids))
    ):
        raise ValueError("Selecciona entre 1 y 120 archivos de esta caracterización.")
    chosen = []
    for ident in ids:
        f = next(
            (
                f
                for f in d["files"]
                if f["id"] == ident
                and f["event"] == eid
                and f.get("role") not in GENERATED
                and Path(f["name"]).suffix.lower() not in (".nb", ".wl")
            ),
            None,
        )
        if not f:
            raise ValueError(
                "La fuente no pertenece a la caracterización o es un resultado generado."
            )
        chosen.append((rid, f))
    if (
        execute
        and kind == "XPS"
        and (
            not options.get("CarbonoConfirmado")
            or not isinstance(options.get("PicoCarbonoMedido"), (int, float))
        )
    ):
        raise ValueError(
            "Confirma una posición numérica de C 1s; no se asume un corrimiento fijo."
        )
    components = payload.get("components", [])
    if kind == "XPS":
        if not isinstance(components, list) or not 1 <= len(components) <= 8:
            raise ValueError("Selecciona de uno a ocho componentes XPS.")
        for c in components:
            if not isinstance(c, dict) or not isinstance(c.get("Nombre"), str):
                raise ValueError("Componente XPS inválido.")
            for key in (
                "CentroMin",
                "CentroMax",
                "Separacion",
                "Ratio",
                "FWHMMin",
                "FWHMMax",
            ):
                v = c.get(key)
                if (
                    isinstance(v, bool)
                    or not isinstance(v, (float, int))
                    or not math.isfinite(v)
                ):
                    raise ValueError("Revisa cotas y anchuras XPS.")
            if (
                not c["CentroMin"] < c["CentroMax"]
                or not 0 < c["FWHMMin"] < c["FWHMMax"]
                or not 0 <= c["Ratio"] <= 1
                or c["Separacion"] < 0
            ):
                raise ValueError("Cotas o restricciones XPS inválidas.")
    d = metadata(store, d, event, payload)
    event = next(e for e in d["events"] if e["id"] == eid)
    source_rows = []
    aliases = {}
    bundle = uid()
    if (kind == "SAED" or kind == "TEM" and execute) and len(ids) != 1:
        raise ValueError(
            "Selecciona una imagen por ejecución para confirmar su escala."
        )
    if kind == "PLQY":
        reference_id = payload.get("reference_record", "32eb780ca64e")
        ref = store.get(reference_id)
        if ref.get("category") != "referencia":
            raise ValueError("Selecciona una referencia registrada de Rodamina B.")
        chosen.extend(
            (ref["id"], f)
            for f in ref["files"]
            if f.get("role") not in GENERATED
            and Path(f["name"]).suffix.lower() in (".csv", ".ssm", ".txt", ".xlsx")
        )
    request = dict(
        CalibracionesFuentes={},
        Tipo=kind,
        Nombre=d["name"],
        Fuentes=[],
        Opciones=options,
        Salida="Resultados",
        Componentes=components,
        Contexto=dict(
            record_id=rid,
            event_id=eid,
            sample_id=event["sample"],
            date=event.get("date", ""),
            instrument=event.get("instrument", ""),
            equipment=event.get("equipment", []),
            laser_source=event.get("laser_source", ""),
            laser_power=event.get("laser_power", ""),
            laser_power_unit=event.get("laser_power_unit", ""),
            laser_pulses=event.get("laser_pulses", ""),
            conditions=event.get("conditions", ""),
        ),
    )
    target = next(
        (f for rec, f in chosen if f["id"] == payload.get("target_file")), None
    )
    if kind == "XPS" and payload.get("target_file") and not target:
        raise ValueError(
            "Selecciona también el archivo de la región que quieres ajustar."
        )
    if target:
        request["ArchivoAjuste"] = target["name"]
    roles = payload.get("roles", {})
    for name in ("UVMuestra", "PLMuestra", "UVReferencia", "PLReferencia"):
        request[name] = []
    with tempfile.TemporaryDirectory(prefix="bitacora-extension-") as tmp:
        folder = Path(tmp)
        for i, (record_id, f) in enumerate(chosen, 1):
            path = store.filepath(record_id, f["id"])
            ext = path.suffix.lower()
            alias = f"Fuente-{i:04d}" + (
                ext if re.fullmatch(r"\.[a-z0-9]{1,12}", ext) else ".bin"
            )
            shutil.copy2(path, folder / alias)
            source_rows.append(
                dict(
                    record_id=record_id,
                    id=f["id"],
                    name=f["name"],
                    alias=alias,
                    sha256=f["sha256"],
                )
            )
            if target and f["id"] == target["id"]:
                request["ArchivoAjusteAlias"] = alias
            if ext == ".vgd":
                if kind != "XPS":
                    raise ValueError("VGD corresponde a XPS.")
                from vgd_import import convert, is_spectrum
                if not is_spectrum(path):
                    source_rows[-1]["adaptation_note"] = "Imagen VGD X/Y; no es un espectro de energía."
                    continue
                converted = convert(path, folder / ("AdaptacionVGD-" + str(i)))
                adaptations = []
                for j, row in enumerate(converted["spectra"], 1):
                    csv_alias = f"Fuente-{i:04d}-{j:03d}.csv"
                    shutil.copy2(row["path"], folder / csv_alias)
                    request["Fuentes"].append(csv_alias)
                    adaptations.append(dict(alias=csv_alias, sha256=sha(folder/csv_alias), points=row["points"]))
                source_rows[-1]["adaptations"] = adaptations
                source_rows[-1]["vgd"] = {k:v for k,v in converted.items() if k != "spectra"}
                if target and f["id"] == target["id"]:
                    request["ArchivoAjusteAlias"] = adaptations[0]["alias"]
            elif ext in (".dm3", ".dm4"):
                from dm_import import convert

                adapted = convert(path, folder / "AdaptacionDM3")
                tiff_alias = f"Fuente-{i:04d}.tiff"
                shutil.copy2(adapted["tiff"], folder / tiff_alias)
                request["Fuentes"].append(tiff_alias)
                source_rows[-1]["adapted_alias"] = tiff_alias
                source_rows[-1]["adapted_sha256"] = sha(folder / tiff_alias)
                source_rows[-1]["calibration"] = adapted["info"]
                scale = adapted["info"]["scale_yx"]
                if kind == "TEM" and adapted["info"]["kind"] != "TEM":
                    raise ValueError(
                        "Este DM3 tiene escala recíproca; selecciona SAED."
                    )
                if kind == "SAED" and adapted["info"]["kind"] != "SAED":
                    raise ValueError(
                        "Este DM3 contiene una imagen de espacio real; no asumir nm^-1. Selecciona TEM."
                    )
                if kind == "TEM":
                    request["CalibracionesFuentes"][tiff_alias] = {
                        "NmPorPixel": scale[1]
                    }
                if kind == "TEM" and not options.get("NmPorPixel"):
                    if not math.isclose(scale[0], scale[1], rel_tol=1e-5):
                        raise ValueError(
                            "Píxeles anisótropos: confirmar y corregir escala antes de medir TEM."
                        )
                    options["NmPorPixel"] = scale[1]
                if kind == "SAED" and not options.get("EscalaNmInversoPorPixel"):
                    options["EscalaNmInversoPorPixel"] = [scale[1], scale[0]]
            else:
                request["Fuentes"].append(alias)
            role = (
                roles.get(f["id"])
                or ("PLReferencia" if ext == ".ssm" else "UVReferencia")
                if record_id != rid
                else roles.get(f["id"])
                or ("PLMuestra" if ext == ".ssm" else "UVMuestra")
            )
            if role in request:
                request[role].append(alias)
        if not request["Fuentes"] and (execute or not interactive):
            raise ValueError("No hay espectros de energía compatibles; las imágenes VGD X/Y no son curvas XPS.")
        request["EtiquetasFuentes"] = {
            r.get("adapted_alias", r["alias"]): r["name"] for r in source_rows
        }
        for r in source_rows:
            for a in r.get("adaptations", []):
                request["EtiquetasFuentes"][a["alias"]] = r["name"] + (" · adquisición " + str(r["adaptations"].index(a)+1) if len(r["adaptations"])>1 else "")
        request["HashesFuentes"] = {
            r.get("adapted_alias", r["alias"]): r.get("adapted_sha256", r["sha256"])
            for r in source_rows
        }
        for r in source_rows:
            for a in r.get("adaptations", []):
                request["HashesFuentes"][a["alias"]] = a["sha256"]
        if kind == "PLQY":
            request["MapeoMuestra"] = payload.get("mapping_sample", [])
            request["MapeoReferencia"] = payload.get("mapping_reference", [])
        for name in MODULES:
            shutil.copy2(PROGRAM / name, folder / name)
        if kind == "SAED":
            data = pcpdf.load(HERE.parent / "PCPDF_Cards_Data.ods")
            (folder / "PCPDF-Base.json").write_text(encode(data))
            request["BasePCPDF"] = "PCPDF-Base.json"
        (folder / "Peticion-Wolfram.json").write_text(encode(request))
        (folder / "Referencias-Wolfram.json").write_text(encode(REFERENCES))
        if interactive:
            request["CatalogoXPS"] = "Catalogo-XPS.json"
            (folder / "Peticion-Wolfram.json").write_text(encode(request))
            from laboratory_service import write_catalog

            write_catalog(folder)
        _notebook(folder, request, interactive=interactive)
        computed = False
        if execute:
            if not shutil.which("WolframKernel"):
                raise ValueError("WolframKernel no está disponible.")
            try:
                process = subprocess.run(
                    [
                        shutil.which("WolframKernel"),
                        "-script",
                        str(folder / "Ejecutar.wls"),
                        str(folder / "Peticion-Wolfram.json"),
                    ],
                    cwd=folder,
                    capture_output=True,
                    text=True,
                    timeout=240,
                )
            except subprocess.TimeoutExpired:
                raise ValueError(
                    "El análisis agotó su tiempo. Abre el notebook para ajustar la región, las cotas o el número de componentes; los originales se conservan."
                ) from None
            result_path = folder / "Resultados/Resultado-Wolfram.json"
            if process.returncode or not result_path.is_file():
                message = process.stdout.strip().splitlines()[-1:] or [
                    process.stderr[-500:]
                ]
                raise ValueError("Wolfram: " + " ".join(message)[-1500:])
            computed = True
        manifest = dict(
            version=1,
            bundle=bundle,
            record_id=rid,
            event_id=eid,
            kind=kind,
            created=now(),
            sources=source_rows,
            request=request,
            computed=computed,
            interactive=interactive,
            program_signature=payload.get("program_signature") if interactive else None,
            selected_files=ids,
            program_sha256={name: sha(PROGRAM / name) for name in MODULES},
        )
        (folder / "Extension-Manifest.json").write_text(encode(manifest))
        specs = []
        for p in folder.iterdir():
            if not p.is_file() or p.name.startswith("Fuente-"):
                continue
            role = (
                "notebook"
                if p.suffix == ".nb"
                else (
                    "extension_manifest"
                    if p.name == "Extension-Manifest.json"
                    else "method" if p.suffix in (".wl", ".wls") else "manifest"
                )
            )
            specs.append(
                dict(
                    name=p.name,
                    source=p,
                    role=role,
                    bundle=bundle,
                    source_ids=ids,
                    original=(
                        "Programa interactivo Wolfram"
                        if interactive
                        else "Extensión nativa Wolfram"
                    ),
                )
            )
        for row in source_rows:
            for a in row.get("adaptations", []):
                specs.append(dict(name=a["alias"], source=folder/a["alias"], role="analysis_input", bundle=bundle, source_ids=[row["id"]], original="Adaptación VGD a CSV; cuentas originales verificadas"))
            if row.get("adapted_alias"):
                specs.append(
                    dict(
                        name=row["adapted_alias"],
                        source=folder / row["adapted_alias"],
                        role="analysis_input",
                        bundle=bundle,
                        source_ids=ids,
                        original="Adaptación DM3 a TIFF verificada píxel por píxel",
                    )
                )
        for p in (folder / "Resultados").glob("*"):
            if p.is_file() and p.suffix.lower() in (".json", ".csv", ".png", ".nb"):
                role = (
                    "extension_result"
                    if p.suffix == ".json"
                    else (
                        "figure"
                        if p.suffix == ".png"
                        else "notebook" if p.suffix == ".nb" else "analysis"
                    )
                )
                specs.append(
                    dict(
                        name=p.name,
                        source=p,
                        role=role,
                        bundle=bundle,
                        source_ids=ids,
                        original="Calculado en Wolfram",
                    )
                )
        with store.lock:
            if store.get(rid)["_revision"] != d["_revision"]:
                raise ValueError(
                    "La ficha cambió durante el cálculo. Recarga la selección."
                )
            added = store.add_files(rid, eid, specs)
    return dict(
        bundle=bundle,
        notebook=next(
            f
            for f in added
            if f["name"].startswith("Extension-") and f["name"].endswith(".nb")
        ),
        files=added,
        computed=computed,
        kind=kind,
    )


def materialize(store, record, notebook, folder):
    manifest_file = next(
        (
            f
            for f in record["files"]
            if f.get("bundle") == notebook.get("bundle")
            and f.get("role") == "extension_manifest"
        ),
        None,
    )
    if not manifest_file:
        return
    manifest = json.loads(store.filepath(record["id"], manifest_file["id"]).read_text())
    for row in manifest["sources"]:
        if not re.fullmatch(r"Fuente-\d{4}\.[a-z0-9]{1,12}", row["alias"]):
            raise ValueError("Alias de fuente inválido.")
        source = store.filepath(row["record_id"], row["id"])
        if sha(source) != row["sha256"]:
            raise ValueError("Cambió una fuente de la extensión.")
        target = folder / row["alias"]
        if not target.exists():
            shutil.copy2(source, target)


def _session_sources(store, rid, eid, working, results):
    """Sólo copias dentro de Entradas, ligadas a una sesión que sí fue calculada."""
    manifests = set()
    for result in results:
        for parent in result.parents:
            if parent == working:
                break
            candidate = parent / "Fuentes-Analisis.json"
            if candidate.is_file():
                manifests.add(candidate)
                break
    input_root = working / "Entradas"
    if manifests and (
        input_root.is_symlink()
        or not input_root.resolve().is_relative_to(working.resolve())
    ):
        raise ValueError("Entradas debe ser una carpeta de esta copia de trabajo.")
    known = store.get(rid)["files"]
    specs = []
    source_ids = []
    seen = set()
    for path in sorted(manifests):
        if path.is_symlink() or not path.resolve().is_relative_to(
            (working / "Resultados").resolve()
        ):
            raise ValueError("Manifiesto de fuentes fuera de la sesión.")
        data = json.loads(path.read_text())
        rows = data.get("sources", [])
        if not isinstance(rows, list) or not 1 <= len(rows) <= 120:
            raise ValueError("Inventario de fuentes inválido.")
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("path"), str):
                raise ValueError("Fuente inválida.")
            raw = working / row["path"]
            if (
                raw.is_symlink()
                or not raw.is_file()
                or not raw.resolve().is_relative_to((working / "Entradas").resolve())
            ):
                raise ValueError(
                    "La fuente debe estar en Entradas de esta copia de trabajo."
                )
            digest = sha(raw)
            if digest != row.get("sha256"):
                raise ValueError(
                    "Cambió una fuente después del análisis. Volver a calcular antes de recoger."
                )
            matching = next(
                (f for f in known if f["event"] == eid and f["sha256"] == digest), None
            )
            if matching:
                source_ids.append(matching["id"])
            elif digest not in seen:
                specs.append(
                    dict(
                        name=Path(str(row.get("name") or raw.name)).name,
                        source=raw,
                        original="Copia de entrada seleccionada en el programa Wolfram; SHA-256 verificado",
                    )
                )
                seen.add(digest)
    added = store.add_files(rid, eid, specs) if specs else []
    return added, list(dict.fromkeys(source_ids + [f["id"] for f in added]))


def collect(store, payload):
    rid = payload["experiment"]
    fid = payload["notebook"]
    d = store.get(rid)
    nb = next(
        (
            f
            for f in d["files"]
            if f["id"] == fid
            and f["name"].startswith("Extension-")
            and f["name"].endswith(".nb")
        ),
        None,
    )
    if not nb:
        raise ValueError("Selecciona el notebook de la extensión.")
    working = store.working_notebook(rid, fid).parent
    folder = working / "Resultados"
    if not folder.resolve().is_relative_to(working.resolve()):
        raise ValueError(
            "La carpeta de resultados debe pertenecer a esta copia de trabajo."
        )
    results = sorted(folder.rglob("Resultado-Wolfram.json")) if folder.is_dir() else []
    if not results:
        raise ValueError(
            "En Mathematica pulsa Calcular/Guardar antes de recoger resultados."
        )
    for result in results:
        if result.is_symlink() or not result.resolve().is_relative_to(folder.resolve()):
            raise ValueError("Resultado fuera de la copia de trabajo.")
        data = json.loads(result.read_text())
        if data.get("Tipo") not in TYPES:
            raise ValueError("Resultado de extensión no reconocido.")
    imported_sources, session_ids = _session_sources(
        store, rid, nb["event"], working, results
    )
    provenance_ids = list(dict.fromkeys(nb.get("source_ids", []) + session_ids))
    specs = []
    bundle = uid()
    for path in sorted(folder.rglob("*")):
        if not any(
            path.parent == r.parent
            or path.parent in r.parents
            or path.is_relative_to(r.parent)
            for r in results
        ):
            continue
        if (
            path.is_symlink()
            or not path.is_file()
            or not path.resolve().is_relative_to(folder.resolve())
            or path.suffix.lower() not in (".json", ".csv", ".png", ".nb")
        ):
            continue
        rel = path.relative_to(folder)
        name = "--".join(rel.parts)
        digest = sha(path)
        if any(
            f.get("sha256") == digest
            and f["name"] == name
            and f["event"] == nb["event"]
            for f in d["files"]
        ):
            continue
        specs.append(
            dict(
                name=name,
                source=path,
                role=(
                    "extension_result"
                    if path.name == "Resultado-Wolfram.json"
                    else (
                        "manifest"
                        if path.suffix == ".json"
                        else (
                            "figure"
                            if path.suffix == ".png"
                            else "notebook" if path.suffix == ".nb" else "analysis"
                        )
                    )
                ),
                bundle=bundle,
                source_ids=provenance_ids,
                original="Recogido de la copia de trabajo Wolfram",
            )
        )
    if specs:
        # Versionar también la receta realmente editada, no sólo el paquete inicial.
        recipe = []
        for name in (*MODULES, "Peticion-Wolfram.json", nb["name"]):
            path = working / name
            if path.is_file() and not path.is_symlink():
                recipe.append(dict(name=name, sha256=sha(path)))
                specs.append(
                    dict(
                        name="Receta-" + name,
                        source=path,
                        role=(
                            "notebook"
                            if path.suffix == ".nb"
                            else (
                                "method"
                                if path.suffix in (".wl", ".wls")
                                else "manifest"
                            )
                        ),
                        bundle=bundle,
                        source_ids=[nb["id"]],
                        original="Receta de la copia de trabajo al recoger resultados",
                    )
                )
        specs.append(
            dict(
                name="Receta-Resultado.json",
                content=encode(
                    dict(notebook_id=nb["id"], created=now(), recipe=recipe)
                ).encode(),
                role="manifest",
                bundle=bundle,
                source_ids=[nb["id"]],
                original="Proveniencia de resultados recogidos",
            )
        )
    return dict(
        files=imported_sources
        + (store.add_files(rid, nb["event"], specs) if specs else []),
        kind=data["Tipo"],
    )
