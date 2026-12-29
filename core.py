"""Bitácora local: SQLite, copias trazables y exportación por experimento."""

import hashlib
import json
import math
import re
import shutil
import sqlite3
import threading
import unicodedata
import uuid
import logging
import tempfile
from contextlib import contextmanager, closing
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo
from configuration import ConfigurationMixin
import genealogy

HERE = Path(__file__).resolve().parent
MONTHS = [
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
]
KINDS = [
    "UV-Vis",
    "PL coloide",
    "PLQY",
    "TEM",
    "TEM + SAED",
    "SAED",
    "FTIR",
    "PL",
    "SEM",
    "Película delgada",
    "PL temperatura-tiempo",
    "Purificación / lavado",
    "XPS",
    "Nota / cambio",
    "Archivo histórico",
]
PARAMETERS = {
    "inyeccion_s": "Tiempo de inyección real (s)",
    "PbBr2_mg": "PbBr₂ (mg)",
    "ODE_mL": "ODE (mL)",
    "OA_mL": "OA (mL)",
    "OAm_mL": "OAm (mL)",
    "temperatura_C": "Temperatura de inyección (°C)",
    "rpm_1": "RPM primera purificación",
    "duracion_centrifugado_min": "Centrifugado (min)",
    "volumen_Cs_mL": "Precursor Cs (mL)",
}
PARAMETERS.update(
    {
        "reaccion_s": "Tiempo de reacción (s)",
        "quenching_s": "Tiempo hasta quenching (s)",
        "Cs2CO3_mg": "Cs₂CO₃ (mg)",
        "PbI2_mg": "PbI₂ (mg)",
        "temperatura_preparacion_C": "Temperatura de preparación (°C)",
        "duracion_preparacion_min": "Duración de preparación (min)",
        "agitacion_rpm": "Agitación (RPM)",
        "temperatura_centrifugado_C": "Temperatura de centrifugado (°C)",
    }
)


def is_stock(d):
    return (
        d.get("category") == "sintesis"
        and d.get("synthesis_type", "nanoparticulas") == "cs_oleato"
    )


def consumed_ml(d):
    value = d.get("parameters", {}).get("volumen_Cs_mL")
    return None if value in ("", None) else float(value)


def now():
    return datetime.now(ZoneInfo("America/Mexico_City")).isoformat(timespec="seconds")


def uid():
    return uuid.uuid4().hex[:12]


def encode(x):
    return json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", s).strip(".-")[:130] or "Experimento"


def atom(path, value):
    path = Path(path)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=path.parent,
        prefix="." + path.name + "-",
        delete=False,
    ) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(value)
            stream.flush()
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def iso(s, optional=False):
    if optional and not s:
        return ""
    return date.fromisoformat(s).isoformat()


def label_date(s):
    d = date.fromisoformat(s)
    return f"{d.day:02d}{MONTHS[d.month-1]}{d.year%100:02d}"


class Store(ConfigurationMixin):
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.export_errors = []
        self.dbpath = self.root / "catalogo.sqlite3"
        with self.db() as db:
            db.executescript(
                """CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, data TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS templates(id TEXT PRIMARY KEY, data TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, time TEXT, record_id TEXT, action TEXT, data TEXT);
              CREATE TABLE IF NOT EXISTS activity_catalog(name TEXT PRIMARY KEY);
              CREATE TABLE IF NOT EXISTS registration_requests(id TEXT PRIMARY KEY, data TEXT NOT NULL);"""
            )
            self.ensure_configuration(db)
            from journals import ensure

            ensure(db)
            if not db.execute("SELECT 1 FROM templates LIMIT 1").fetchone():
                for title, extra in [
                    ("Hot injection — base", ""),
                    (
                        "Hot injection — quenching rápido",
                        "Quenching rápido: registrar medio, temperatura y tiempo real.",
                    ),
                    (
                        "Lavado de coloide",
                        "Registrar volúmenes y proporción solvente:antisolvente en cada ciclo.",
                    ),
                ]:
                    item = {
                        "id": uid(),
                        "name": title,
                        "parameters": {},
                        "conditions": extra,
                        "resources": "Matraz de tres bocas\nAgitador y barra magnética\nTermopar\nJeringa y aguja (indicar capacidad/calibre)\nViales y tubos de centrifugado\nPbBr2 (indicar pureza/lote)\nPrecursor de Cs (indicar preparación/lote)\nODE\nOA\nOAm",
                        "notes": "Lista base sugerida: ajustar al montaje real; las cantidades quedan sin asumir.",
                        "wash": False,
                        "solvent": "",
                        "antisolvent": "",
                        "ratio": "",
                    }
                    db.execute(
                        "INSERT INTO templates VALUES (?,?)", (item["id"], encode(item))
                    )
            # Identificador reservado para añadir el montaje una sola vez en bibliotecas existentes.
            if not db.execute(
                "SELECT 1 FROM templates WHERE id=?", ("base-cs-oleato",)
            ).fetchone():
                item = {
                    "id": "base-cs-oleato",
                    "name": "Cs-oleato — solución madre 20 mL",
                    "synthesis_type": "cs_oleato",
                    "batch_volume_ml": 20,
                    "parameters": {},
                    "conditions": "Registrar preparación, atmósfera, temperatura, duración y almacenamiento.",
                    "resources": "Precursor de cesio (indicar identidad, pureza, masa y lote)\nOA y medio de preparación (registrar cantidades reales)\nMatraz, agitación, termopar, jeringas y recipiente de almacenamiento (verificar material utilizado)",
                    "notes": "Lote base de 20 mL; confirmar volumen final. Las cantidades de reactivos y la concentración no se presuponen.",
                }
                db.execute(
                    "INSERT INTO templates VALUES (?,?)", (item["id"], encode(item))
                )
        common = self.root / "00_Metodos"
        common.mkdir(exist_ok=True)
        for p in (HERE / "wolfram").glob("*.wl"):
            target = common / p.name
            versions = common / "versiones"
            versions.mkdir(exist_ok=True)
            if target.exists() and sha(target) != sha(p):
                shutil.copy2(target, versions / (sha(target) + ".wl"))
            shutil.copy2(p, target)
            version = versions / (sha(p) + ".wl")
            if not version.exists():
                shutil.copy2(p, version)
        self.export_configuration()

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.dbpath, timeout=30)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def record_dir(self, d):
        relative = Path(d["folder"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Ruta de experimento inválida.")
        path = (self.root / relative).resolve()
        if path == self.root or not path.is_relative_to(self.root):
            raise ValueError("Ruta fuera de Biblioteca.")
        return path

    def safe_path(self, d, relative):
        base = self.record_dir(d)
        path = (base / relative).resolve()
        if not path.is_relative_to(base):
            raise ValueError("Ruta fuera del experimento.")
        return path

    def repair_exports(self):
        self.export_errors = []
        with self.lock:
            for d in self.all():
                try:
                    self.export(d)
                except Exception as e:
                    self.export_errors.append(str(e))
                    logging.exception("No se pudo regenerar una ficha")
        return list(self.export_errors)

    def backup(self):
        dest = self.root / "00_Respaldos"
        dest.mkdir(exist_ok=True)
        path = dest / (
            datetime.now(ZoneInfo("America/Mexico_City")).strftime("%Y%m%d-%H%M%S")
            + "-"
            + uid()
            + ".sqlite3"
        )
        with self.lock, self.db() as src, closing(sqlite3.connect(path)) as target:
            src.backup(target)
        return path

    def all(self):
        with self.db() as db:
            return [json.loads(x[0]) for x in db.execute("SELECT data FROM records")]

    def lineage(self, d, records=None):
        records = self.all() if records is None else records
        if is_stock(d):
            uses = [
                {
                    "id": x["id"],
                    "name": x["name"],
                    "date": x["date"],
                    "volume_ml": consumed_ml(x),
                }
                for x in records
                if x.get("cs_oleate_batch_id") == d["id"]
            ]
            uses.sort(key=lambda x: (x["date"], x["name"]))
            used = math.fsum(x["volume_ml"] for x in uses if x["volume_ml"] is not None)
            return {
                "role": "stock",
                "batch_volume_ml": float(d["batch_volume_ml"]),
                "uses": uses,
                "recorded_used_ml": used,
                "unquantified_uses": sum(x["volume_ml"] is None for x in uses),
                "balance_ml": max(0, float(d["batch_volume_ml"]) - used),
            }
        if (
            d.get("category") == "sintesis"
            and d.get("synthesis_type", "nanoparticulas") == "nanoparticulas"
        ):
            batch = next(
                (x for x in records if x["id"] == d.get("cs_oleate_batch_id")), None
            )
            return {
                "role": "consumer",
                "batch": (
                    {k: batch[k] for k in ("id", "name", "date", "folder")}
                    if batch
                    else None
                ),
                "volume_ml": consumed_ml(d),
            }
        return None

    def records_with_lineage(self):
        records = self.all()
        return [
            dict(
                d,
                cs_oleate=self.lineage(d, records),
                material_rows=self.material_rows(d),
            )
            for d in records
        ]

    def validate_lineage(self, records):
        """Valida el estado propuesto completo dentro de la transacción de escritura."""
        by_id = {d["id"]: d for d in records}
        totals = {}
        for d in records:
            kind = d.get("synthesis_type", "nanoparticulas")
            if kind not in (
                "nanoparticulas",
                "cs_oleato",
                "preparacion",
                "general",
                "precursor",
            ):
                raise ValueError("Tipo de síntesis inválido.")
            if d.get("category") != "sintesis" and (
                kind == "cs_oleato" or d.get("cs_oleate_batch_id")
            ):
                raise ValueError("El Cs-oleato sólo se vincula entre síntesis.")
            if kind == "preparacion" and d.get("cs_oleate_batch_id"):
                raise ValueError(
                    "Vincula el Cs-oleato en la síntesis de nanopartículas."
                )
            if is_stock(d):
                value = d.get("batch_volume_ml")
                try:
                    volume = float(value)
                except (ValueError, TypeError):
                    raise ValueError(
                        "Indica el volumen final del lote de Cs-oleato (mL)."
                    ) from None
                if isinstance(value, bool) or not math.isfinite(volume) or volume <= 0:
                    raise ValueError("El volumen del lote debe ser positivo y finito.")
                if d.get("cs_oleate_batch_id"):
                    raise ValueError(
                        "Un lote de Cs-oleato no puede consumir otro lote de Cs-oleato."
                    )
                if consumed_ml(d) is not None:
                    raise ValueError(
                        "El volumen de precursor consumido corresponde a la síntesis de nanopartículas, no a su preparación."
                    )
            batch_id = d.get("cs_oleate_batch_id", "")
            if not isinstance(batch_id, str):
                raise ValueError("El identificador del lote debe ser texto.")
            if not batch_id:
                continue
            batch = by_id.get(batch_id)
            if not batch or not is_stock(batch):
                raise ValueError(
                    "Selecciona un lote de Cs-oleato registrado como síntesis."
                )
            if batch_id == d["id"]:
                raise ValueError("Una síntesis no puede ser su propio precursor.")
            if not d.get("date") or not batch.get("date") or d["date"] < batch["date"]:
                raise ValueError(
                    "La síntesis no puede preceder a la preparación del Cs-oleato."
                )
            volume = consumed_ml(d)
            if volume is not None:
                if not math.isfinite(volume) or volume <= 0:
                    raise ValueError(
                        "El volumen tomado del lote debe ser mayor que cero; déjalo vacío si se desconoce."
                    )
                if volume > float(batch["batch_volume_ml"]):
                    raise ValueError(
                        "El consumo excede el volumen preparado del lote de Cs-oleato."
                    )
                totals.setdefault(batch_id, []).append(volume)
        genealogy.validate([d for d in records if "samples" in d])
        for batch_id, volumes in totals.items():
            try:
                total = math.fsum(volumes)
            except OverflowError:
                raise ValueError(
                    "Los consumos registrados exceden el volumen preparado del lote de Cs-oleato."
                ) from None
            limit = float(by_id[batch_id]["batch_volume_ml"])
            if total > limit and not math.isclose(
                total, limit, rel_tol=1e-12, abs_tol=0
            ):
                raise ValueError(
                    "Los consumos registrados exceden el volumen preparado del lote de Cs-oleato."
                )

    def get(self, id):
        with self.db() as db:
            row = db.execute("SELECT data FROM records WHERE id=?", (id,)).fetchone()
        if not row:
            raise ValueError("Experimento no encontrado.")
        return json.loads(row[0])

    def templates(self):
        with self.db() as db:
            return [json.loads(x[0]) for x in db.execute("SELECT data FROM templates")]

    def template(self, item):
        item = dict(item)
        genealogy.normalize_fields(item)
        self.validate_text(item)
        item["id"] = item.get("id") or uid()
        self.normalize_reagents(item)
        self.validate_selection(item)
        self.validate_parameters(item.get("parameters", {}))
        if not item.get("name", "").strip():
            raise ValueError("Indica nombre del montaje.")
        # Una plantilla copia el montaje, nunca la identidad de un lote consumible.
        item.pop("precursor_links", None)
        item.pop("cs_oleate_batch_id", None)
        item.pop("cs_oleate", None)
        item.pop("material_rows", None)
        if item.get("synthesis_type") == "cs_oleato":
            item.setdefault("batch_volume_ml", 20)
        self.validate_lineage([dict(item, category="sintesis")])
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(
                "SELECT data FROM templates WHERE id=?", (item["id"],)
            ).fetchone()
            revision = json.loads(previous[0]).get("_revision", 0) if previous else 0
            if previous and item.get("_revision", 0) != revision:
                raise ValueError("El montaje cambió. Recárgalo antes de guardar.")
            item["_revision"] = revision + 1
            self.register_material_catalog(db, item)
            db.execute(
                "INSERT OR REPLACE INTO templates VALUES (?,?)",
                (item["id"], encode(item)),
            )
        self.export_configuration()
        return item

    def _save(self, item, action, registration=None):
        genealogy.normalize_fields(item)
        self.normalize_reagents(item)
        self.validate_parameters(item.get("parameters", {}))
        self.validate_selection(item)
        item["updated"] = now()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT data FROM records WHERE id=?", (item["id"],)
            ).fetchone()
            current = json.loads(row[0]) if row else None
            if current is not None and current.get("_revision", 0) != item.get(
                "_revision", 0
            ):
                raise ValueError(
                    "El registro cambió en otra operación. Recarga la ficha antes de guardar."
                )
            records = [
                json.loads(x[0])
                for x in db.execute(
                    "SELECT data FROM records WHERE id<>?", (item["id"],)
                )
            ] + [item]
            self.validate_lineage(records)
            self.register_material_catalog(db, item)
            if registration:
                from registration import commit_registration

                commit_registration(self, db, registration)
            item["_revision"] = (current or {}).get("_revision", 0) + 1
            db.execute(
                "INSERT OR REPLACE INTO records VALUES (?,?)",
                (item["id"], encode(item)),
            )
            if current is None:
                from journals import assign_new

                assign_new(db, item["id"])
            db.execute(
                "INSERT INTO audit(time,record_id,action,data) VALUES (?,?,?,?)",
                (now(), item["id"], action, encode(item)),
            )
        # El catálogo ya está guardado. Una exportación fallida no debe inducir a duplicar el registro.
        try:
            self.export_configuration()
        except Exception as e:
            self.export_errors.append("Configuración: " + str(e))
        related = {
            item["id"],
            item.get("cs_oleate_batch_id"),
            (current or {}).get("cs_oleate_batch_id"),
        }
        related.update(
            x["id"] for x in records if x.get("cs_oleate_batch_id") == item["id"]
        )
        for d in records:
            if d["id"] not in related:
                continue
            try:
                self.export(d)
            except Exception as e:
                self.export_errors.append(f"{d['id']}: {e}")
                logging.exception(
                    "Registro guardado; exportación pendiente de reintento"
                )
        return item

    def create(self, data):
        with self.lock:
            return self._save(self.prepare_record(data), "crear")

    def prepare_record(self, data):
        d = dict(data)
        self.validate_text(d)
        d["id"] = uid()
        d["date"] = iso(
            d.get("date", ""), d.get("category") in ("archivo", "referencia")
        )
        d.setdefault("category", "sintesis")
        if is_stock(d):
            d.setdefault("batch_volume_ml", 20)
            d.setdefault("compound", "Cs-Oleato")
            d.setdefault("main_parameter", "Lote20mL")
        if not d.get("name", "").strip():
            if not d["date"]:
                raise ValueError("Indica nombre o fecha.")
            d["name"] = (
                f"{slug(d.get('compound','CsPbBr3'))}-{label_date(d['date'])}-{slug(d.get('main_parameter','SinParametro'))}"
            )
        d.setdefault("category", "sintesis")
        d.setdefault("status", "Activo")
        d.setdefault("parameters", {})
        if d["category"] not in ("sintesis", "referencia", "archivo"):
            raise ValueError("Tipo de registro inválido.")
        self.validate_text(d)
        self.validate_parameters(d["parameters"])
        d["created"] = now()
        d["events"] = []
        d["files"] = []
        d["samples"] = [
            {
                "id": uid(),
                "name": (
                    "Solución madre de Cs-oleato"
                    if is_stock(d)
                    else (
                        "Coloide madre"
                        if d["category"] == "sintesis"
                        else "Material / colección"
                    )
                ),
                "kind": (
                    "Solución madre"
                    if is_stock(d)
                    else "Coloide" if d["category"] == "sintesis" else "Archivo"
                ),
                "parent": "",
                "date": d["date"],
                "notes": "",
                "conditions": "",
            }
        ]
        if d.get("synthesis_type") in ("preparacion", "precursor", "general"):
            labels = {
                "preparacion": ("Material preparado", "Reactivo / material"),
                "precursor": ("Material precursor", "Precursor / semilla"),
                "general": ("Material sintetizado", "Producto"),
            }
            name, kind = labels[d["synthesis_type"]]
            d["samples"][0].update(name=name, kind=kind)
        section = {"referencia": "02_Referencias", "archivo": "03_Por_revisar"}.get(
            d["category"], "01_Experimentos"
        )
        d["folder"] = f"{section}/{slug(d['name'])}--{d['id']}"
        return d

    def validate_text(self, d):
        for key in (
            "name",
            "compound",
            "main_parameter",
            "conditions",
            "resources",
            "notes",
            "observations",
            "changes",
            "custom",
            "solvent",
            "antisolvent",
            "ratio",
            "status",
            "glassware",
        ):
            if key in d and not isinstance(d[key], str):
                raise ValueError("El campo " + key + " debe ser texto.")

    def validate_selection(self, d):
        keys = {x["key"] for x in self.configuration()["parameter_definitions"]}
        selection = d.get("parameter_selection", [])
        if not isinstance(selection, list) or any(
            not isinstance(x, str) or x not in keys for x in selection
        ):
            raise ValueError("Selección de parámetros inválida.")

    def validate_parameters(self, p):
        if not isinstance(p, dict):
            raise ValueError("Los parámetros deben ser un objeto.")
        definitions = {
            x["key"]: x for x in self.configuration()["parameter_definitions"]
        }
        for key, x in p.items():
            if x in ("", None):
                continue
            if key in definitions:
                if isinstance(x, bool):
                    raise ValueError("Parámetro numérico inválido: " + key)
                try:
                    v = float(x)
                except (TypeError, ValueError):
                    raise ValueError("Parámetro numérico inválido: " + key) from None
                if not math.isfinite(v) or (
                    not definitions[key].get("signed") and v < 0
                ):
                    raise ValueError("Parámetro numérico inválido: " + key)

    def update(self, id, data):
        with self.lock:
            d = self.get(id)
            if "_revision" in data and data["_revision"] != d.get("_revision", 0):
                raise ValueError("La ficha cambió. Recárgala antes de guardar.")
            old_kind = d.get("synthesis_type", "nanoparticulas")
            for key in (
                "name",
                "compound",
                "main_parameter",
                "conditions",
                "resources",
                "notes",
                "observations",
                "changes",
                "wash",
                "solvent",
                "antisolvent",
                "ratio",
                "parameters",
                "custom",
                "status",
                "resources_confirmed",
                "synthesis_type",
                "batch_volume_ml",
                "cs_oleate_batch_id",
                "reagents",
                "glassware",
                "parameter_selection",
                "extra_parameters",
                "precursor_links",
                "material_class",
                "supplier",
                "storage",
                "lot",
                "origin_mode",
                "origin_note",
            ):
                if key in data:
                    d[key] = data[key]
            if old_kind != d.get("synthesis_type", "nanoparticulas"):
                if d["events"] or d["files"] or len(d["samples"]) > 1:
                    raise ValueError(
                        "No cambies el tipo de una síntesis con seguimiento o derivadas. Crea la preparación de Cs-oleato como una síntesis propia."
                    )
                for sample in d["samples"]:
                    sample.update(
                        name=(
                            "Solución madre de Cs-oleato"
                            if is_stock(d)
                            else (
                                "Material preparado"
                                if d.get("synthesis_type") == "preparacion"
                                else "Coloide madre"
                            )
                        ),
                        kind=(
                            "Solución madre"
                            if is_stock(d)
                            else (
                                "Reactivo / material"
                                if d.get("synthesis_type") == "preparacion"
                                else "Coloide"
                            )
                        ),
                    )
                    if d.get("synthesis_type") in ("general", "precursor"):
                        sample.update(
                            name=(
                                "Material precursor"
                                if d["synthesis_type"] == "precursor"
                                else "Material sintetizado"
                            ),
                            kind=(
                                "Precursor / semilla"
                                if d["synthesis_type"] == "precursor"
                                else "Producto"
                            ),
                        )
            self.validate_text(d)
            if not d.get("name", "").strip():
                raise ValueError("El nombre no puede quedar vacío.")
            if "date" in data:
                new_date = iso(
                    data["date"], d.get("category") in ("archivo", "referencia")
                )
                old_date = d["date"]
                if new_date and any(
                    e.get("date") and e["date"] < new_date for e in d["events"]
                ):
                    raise ValueError(
                        "La fecha propuesta es posterior a una medición registrada. Añade una corrección de seguimiento antes de cambiarla."
                    )
                if new_date and any(
                    x.get("parent") and x.get("date") and x["date"] < new_date
                    for x in d["samples"]
                ):
                    raise ValueError(
                        "La fecha propuesta es posterior a una muestra derivada."
                    )
                d["date"] = new_date
                for x in d["samples"]:
                    if not x.get("parent") and x.get("date") == old_date:
                        x["date"] = new_date
            self.validate_parameters(d.get("parameters", {}))
            return self._save(d, "editar ficha")

    def sample(self, id, data):
        with self.lock:
            d = self.get(id)
            s = dict(data)
            s["date"] = iso(s.get("date", ""))
            s["id"] = uid()
            if not s.get("name", "").strip():
                raise ValueError("Pon nombre a la muestra derivada.")
            if s.get("parent") not in {x["id"] for x in d["samples"]}:
                raise ValueError("Selecciona la muestra de origen.")
            parent = next(x for x in d["samples"] if x["id"] == s["parent"])
            if parent.get("date") and s["date"] < parent["date"]:
                raise ValueError(
                    "La derivada no puede preceder a su muestra de origen."
                )
            self.validate_text(s)
            d["samples"].append(s)
            return self._save(d, "crear derivada")

    def event(self, id, data):
        with self.lock:
            d = self.get(id)
            e = dict(data)
            e["date"] = iso(
                e.get("date", ""),
                d.get("category") in ("archivo", "referencia")
                or e.get("legacy", False),
            )
            from configuration import clean

            e["kind"] = clean(e.get("kind"), "la técnica / actividad")
            if e.get("branch_mode", "auto") not in ("auto", "new"):
                raise ValueError("Modo de rama inválido.")
            sample = next((x for x in d["samples"] if x["id"] == e.get("sample")), None)
            if sample is None:
                raise ValueError("Selecciona la muestra medida.")
            if e["date"] and sample.get("date") and e["date"] < sample["date"]:
                raise ValueError("La medición no puede preceder a la muestra.")
            self.validate_text(e)
            genealogy.normalize_fields(e)
            for key in ("temperature", "excitation"):
                value = e.get(key, "")
                if value not in ("", None):
                    try:
                        v = float(value)
                    except (TypeError, ValueError):
                        raise ValueError("Valor inválido: " + key) from None
                    if not math.isfinite(v) or (key == "excitation" and v <= 0):
                        raise ValueError("Valor inválido: " + key)
            from instruments import normalize

            normalize(self, e)
            e["id"] = uid()
            e["created"] = now()
            d["events"].append(e)
            return self._save(d, "añadir seguimiento")

    def measurement_workflow(self, id, data):
        """Store status and repeat history on a single measurement event."""
        statuses = {
            "medido (no data attach)", "medido (Raw Data)", "análisis en proceso",
            "analizado", "análisis incompleta", "no requiere análisis", "Evidenciado",
        }
        with self.lock:
            d = self.get(id)
            event_id = data.get("event")
            e = next((x for x in d["events"] if x["id"] == event_id), None)
            if e is None and data.get("record") is True and data.get("action", "status") == "status" and data.get("status") in statuses:
                d["workflow_status"] = data["status"]
                d["workflow_updated"] = now()
                return self._save(d, "actualizar estado de evidencia del registro")
            if e is None:
                raise ValueError("El seguimiento ya no existe. Actualiza la vista.")
            action = data.get("action", "status")
            if action == "status":
                status = data.get("status")
                if status not in statuses:
                    raise ValueError("Selecciona un estado válido.")
                if status == "análisis incompleta" and not (data.get("description", "").strip() and data.get("reason", "").strip()):
                    raise ValueError("Describe la medición y por qué quedó incompleta.")
                previous = e.get("workflow_status")
                if previous != status:
                    e.setdefault("workflow_history", []).append({"status": previous, "at": now()})
                e["workflow_status"] = status
                e["workflow_updated"] = now()
                if status == "análisis incompleta":
                    e["incomplete_description"] = data["description"].strip()
                    e["incomplete_reason"] = data["reason"].strip()
                elif data.get("note"):
                    e["workflow_note"] = data["note"].strip()
                return self._save(d, "actualizar estado de caracterización")
            if action == "continue":
                e.setdefault("analysis_history", []).append({
                    "started_at": now(), "type": "continuación", "previous_status": e.get("workflow_status"),
                    "file_ids": [f["id"] for f in d["files"] if f.get("event") == event_id],
                })
                e["workflow_status"] = "análisis en proceso"
                e["workflow_updated"] = now()
                return self._save(d, "continuar análisis anterior")
            if action == "repeat":
                mode = data.get("mode")
                if mode not in ("duplicado", "triplicado", "repetición por desperfecto"):
                    raise ValueError("Selecciona si es duplicado, triplicado o repetición por desperfecto.")
                reason = (data.get("reason") or "").strip()
                if mode == "repetición por desperfecto" and not reason:
                    raise ValueError("Describe brevemente el desperfecto de la medición.")
                clone = {k: v for k, v in e.items() if k not in ("id", "created", "updated", "workflow_history", "analysis_history")}
                clone["id"] = uid()
                clone["created"] = now()
                clone["date"] = iso(data.get("date") or date.today().isoformat())
                clone["name"] = (e.get("name") or e["kind"]) + " · " + mode
                clone["repeat_of"] = event_id
                clone["repeat_mode"] = mode
                clone["repeat_reason"] = reason
                clone["workflow_status"] = "medido (no data attach)"
                clone["workflow_history"] = []
                clone["analysis_history"] = [{"type": "análisis anterior conservado", "event_id": event_id, "at": now()}]
                d["events"].append(clone)
                return self._save(d, "crear repetición de caracterización")
            raise ValueError("Acción de seguimiento inválida.")

    def update_event(self, id, data):
        with self.lock:
            d = self.get(id)
            e = next((x for x in d["events"] if x["id"] == data.get("event")), None)
            if e is None:
                raise ValueError("El seguimiento ya no existe. Actualiza la vista.")
            from configuration import clean
            e["name"] = clean(data.get("name"), "el nombre del seguimiento")
            e["kind"] = clean(data.get("kind"), "la técnica / actividad")
            e["date"] = iso(data.get("date", ""), False)
            e["observations"] = (data.get("observations") or "").strip()
            e["conditions"] = (data.get("conditions") or "").strip()
            self.validate_text(e)
            return self._save(d, "editar seguimiento")

    def file(self, id, event_id, name, source=None, content=None, original=""):
        return self.add_files(
            id,
            event_id,
            [
                {
                    "name": name,
                    "source": source,
                    "content": content,
                    "original": original,
                }
            ],
        )[0]

    def add_files(self, id, event_id, specs):
        with self.lock:
            d = self.get(id)
            if not any(x["id"] == event_id for x in d["events"]):
                raise ValueError("Selecciona un seguimiento para los datos.")
            if not specs:
                raise ValueError("Selecciona al menos un archivo.")
            prepared = []
            for spec in specs:
                name = Path(spec["name"]).name
                if name in ("", ".", "..") or "\x00" in name:
                    raise ValueError("Nombre de archivo inválido.")
                source = (
                    Path(spec["source"]).resolve()
                    if spec.get("source") is not None
                    else None
                )
                if source is not None and not source.is_file():
                    raise ValueError("No existe el archivo: " + str(source))
                if source is None and not isinstance(spec.get("content"), bytes):
                    raise ValueError("Falta contenido del archivo.")
                prepared.append((spec, name, source))
            created = []
            added = []
            try:
                for spec, name, source in prepared:
                    file_id = uid()
                    rel = f"datos/{event_id}/{file_id}/{name}"
                    target = self.safe_path(d, rel)
                    target.parent.mkdir(parents=True, exist_ok=False)
                    created.append(target.parent)
                    if source is not None:
                        shutil.copy2(source, target)
                    else:
                        target.write_bytes(spec["content"])
                    digest = sha(target)
                    if source is not None and sha(source) != digest:
                        raise ValueError(
                            "El archivo de origen cambió durante la copia: "
                            + str(source)
                        )
                    a = {
                        "id": file_id,
                        "event": event_id,
                        "name": name,
                        "path": rel,
                        "sha256": digest,
                        "bytes": target.stat().st_size,
                        "original": spec.get("original", ""),
                        "added": now(),
                    }
                    for key in ("role", "bundle", "preview_engine", "source_ids"):
                        if key in spec:
                            a[key] = spec[key]
                    d["files"].append(a)
                    added.append(a)
                self._save(d, "añadir archivos")
            except BaseException:
                # Si la interrupción ocurrió tras el commit, los originales ya están registrados.
                recorded = {f["id"] for f in self.get(id)["files"]}
                for folder in created:
                    if folder.name not in recorded:
                        shutil.rmtree(folder, ignore_errors=True)
                raise
            return added

    def filepath(self, exp_id, file_id, verify=True):
        d = self.get(exp_id)
        f = next((x for x in d["files"] if x["id"] == file_id), None)
        if not f:
            raise ValueError("Archivo no encontrado.")
        path = self.safe_path(d, f["path"])
        if not path.is_file():
            raise ValueError("Falta el archivo registrado: " + f["name"])
        if verify and sha(path) != f["sha256"]:
            raise ValueError(
                "El archivo fue modificado fuera del organizador: " + f["name"]
            )
        return path

    def working_notebook(self, id, file_id):
        """Abrir una copia editable conserva inmutable el .nb adjunto y su SHA-256."""
        with self.lock:
            d = self.get(id)
            f = next((f for f in d["files"] if f["id"] == file_id), None)
            if not f or Path(f["name"]).suffix.lower() != ".nb":
                raise ValueError("Selecciona un notebook .nb.")
            path = self.safe_path(
                d, "wolfram/trabajo/" + f["id"] + "/" + Path(f["name"]).name
            )
            if not path.exists():
                source = self.filepath(id, file_id)
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, path)
            if not path.is_file():
                raise ValueError("La copia de trabajo no es un archivo.")
            # Los notebooks de imagen y el motor independiente utilizan fuentes
            # relativas. Reunir el paquete sin reemplazar ediciones de trabajo.
            if f.get("bundle"):
                companions = [x for x in d["files"] if x.get("bundle") == f["bundle"]]
                names = {}
                for companion in companions:
                    name = Path(companion["name"]).name
                    if name in names and names[name] != companion["sha256"]:
                        raise ValueError(
                            "El paquete contiene nombres de archivo ambiguos: " + name
                        )
                    names[name] = companion["sha256"]
                    target = path.parent / name
                    if not target.exists():
                        shutil.copy2(self.filepath(id, companion["id"]), target)
            if f.get("bundle"):
                from collection_notebooks import materialize_sources

                materialize_sources(self, d, f, path.parent)
                from extension_service import materialize

                materialize(self, d, f, path.parent)
            return path

    def qy_result(self, id, event_id, payload, result):
        with self.lock:
            d = self.get(id)
            e = next((x for x in d["events"] if x["id"] == event_id), None)
            if e is None or e["kind"] != "PLQY":
                raise ValueError(
                    "Selecciona un seguimiento PLQY para guardar el resultado."
                )
            e.setdefault("analyses", []).append(
                {
                    "id": uid(),
                    "date": now(),
                    "method": "PLQY relativo; ajuste con intercepto libre; A <= 0.10",
                    "input": payload,
                    "result": result,
                }
            )
            return self._save(d, "guardar análisis PLQY")

    def history(self, id):
        with self.db() as db:
            return [
                dict(zip(("date", "action"), r))
                for r in db.execute(
                    "SELECT time,action FROM audit WHERE record_id=? ORDER BY id DESC",
                    (id,),
                )
            ]

    def export(self, d):
        p = self.record_dir(d)
        p.mkdir(parents=True, exist_ok=True)
        for sub in ("datos", "procesados", "graficos", "wolfram"):
            (p / sub).mkdir(exist_ok=True)
        snapshot = dict(d)
        snapshot["material_rows"] = self.material_rows(d)
        snapshot["methods_sha256"] = sha(self.root / "00_Metodos/Metodos.wl")
        snapshot["cs_oleate"] = self.lineage(d)
        atom(p / "experimento.json", encode(snapshot))
        lines = [
            f"# {d['name']}",
            f"ID: {d['id']}",
            f"Fecha de síntesis / registro: {d['date'] or 'Por confirmar'}",
            f"Estado: {d.get('status','')}",
            "\n## Condiciones",
            d.get("conditions", ""),
            "\n## Parámetros",
            encode(d.get("parameters", {})),
            "\n## Recursos",
            d.get("resources", ""),
            "\n## Notas",
            d.get("notes", ""),
            "\n## Observaciones",
            d.get("observations", ""),
            "\n## Cambios",
            d.get("changes", ""),
            "\n## Seguimiento",
        ]
        for e in sorted(d["events"], key=lambda x: (x.get("date") or "9999", x["id"])):
            lines += [
                f"\n### {e.get('date') or 'Fecha por confirmar'} — {e['kind']}",
                f"Muestra: {e['sample']}",
                e.get("notes", ""),
                e.get("conditions", ""),
            ]
        lines += [
            "\n## Precursores / semillas",
            encode(d.get("precursor_links", [])),
            "\n## Parámetros adicionales",
            encode(d.get("extra_parameters", [])),
        ]
        lines += [
            "\n## Reactivos y unidades",
            encode(self.material_rows(d)),
            "\n## Cristalería / material base",
            d.get("glassware", ""),
        ]
        reported = d.get("reported_characterizations")
        if reported:
            lines += [
                "\n## Caracterizaciones reportadas en tabla (sin recalcular)",
                f"Absorción (texto original): {reported.get('absorption','')}",
                f"Emisión (texto original): {reported.get('emission','')}",
                f"FWHM (columna FHWM): {reported.get('fwhm','')}",
                f"PLQY reportado (%): {reported.get('plqy_percent') if reported.get('plqy_percent') is not None else 'Sin dato'}",
                "Fecha de caracterización no proporcionada.",
                encode(reported.get("source_flags", {})),
            ]
        if d.get("source_entries"):
            lines += [
                "\n## Procedencia y etiquetas originales",
                encode(d.get("aliases", [])),
                d.get("custom", ""),
                d.get("review", ""),
            ]
            lines += [
                f"Fuente: {entry['source_path']} · fila {entry['row']} · SHA-256 {entry['source_sha256']}"
                for entry in d["source_entries"]
            ]
        relation = snapshot["cs_oleate"]
        if relation:
            lines += ["\n## Trazabilidad del Cs-oleato"]
            if relation["role"] == "stock":
                lines += [
                    f"Preparación de solución madre: {relation['batch_volume_ml']:g} mL",
                    f"Consumo cuantificado: {relation['recorded_used_ml']:g} mL; balance registrado: {relation['balance_ml']:g} mL",
                    f"Usos sin volumen: {relation['unquantified_uses']}. El balance no incluye pérdidas ni usos sin registrar.",
                ]
                lines += [
                    f"- {x['date']} · {x['name']} · ID {x['id']} · "
                    + (
                        "volumen por confirmar"
                        if x["volume_ml"] is None
                        else f"{x['volume_ml']:g} mL"
                    )
                    for x in relation["uses"]
                ]
            else:
                batch = relation["batch"]
                lines += [
                    (
                        f"Lote: {batch['name']} · ID {batch['id']} · preparado {batch['date']}"
                        if batch
                        else "Lote de Cs-oleato por confirmar."
                    ),
                    "Volumen tomado: "
                    + (
                        "por confirmar"
                        if relation["volume_ml"] is None
                        else f"{relation['volume_ml']:g} mL"
                    ),
                ]
        atom(p / "REGISTRO.md", "\n".join(lines))
        # Se regeneran los datos, nunca el análisis manual del investigador.
        init = """(* Inicio generado por el organizador. Edita analisis.wl para trabajo manual. *)\nbaseDir = DirectoryName[DirectoryName[$InputFileName]];\nGet[FileNameJoin[{baseDir, "..", "..", "00_Metodos", "Metodos.wl"}]];\nexperimento = Import[FileNameJoin[{baseDir, "experimento.json"}], "RawJSON"];\nseguimiento = experimento["events"];\narchivos = experimento["files"];\nrutaDato[id_String] := FileNameJoin[{baseDir, FirstCase[archivos, a_ /; a["id"] == id :> a["path"], "NO_ENCONTRADO"]}];\n"""
        init += '\najustesVisuales = Import[FileNameJoin[{baseDir, "..", "..", "00_Metodos", "configuracion.json"}], "RawJSON"];\nreactivos = Lookup[experimento, "material_rows", {}];\n'
        init += '\ndatosReportados = Lookup[experimento, "reported_characterizations", <||>];\n'
        init += '\n(* Trazabilidad de la solución madre y sus síntesis consumidoras. *)\ncsOleato = Lookup[experimento, "cs_oleate", Null];\n'
        atom(p / "wolfram" / "inicio.wl", init)
        manual = p / "wolfram" / "analisis.wl"
        if not manual.exists():
            manual.write_text(
                """(* ::Title:: *)\n(* Análisis del experimento *)\n(* Evalúa primero inicio.wl desde Seguimiento.nb. *)\n\n(* ::Section:: *)\n(* UV-Vis *)\n(* uv = DataSelectCol[Import[rutaDato["ID_ARCHIVO"], "CSV"], 3, 4]; *)\n(* uvPlot = ListLinePlot[uv, Evaluate[Sequence @@ uvSingleFormat]]; *)\n\n(* ::Section:: *)\n(* PL *)\n(* pl = ImportSpectrum[rutaDato["ID_ARCHIVO"]]; *)\n(* plPlot = ListLinePlot[pl, Evaluate[Sequence @@ plSingleFormat]]; *)\n(* area = SumRange[pl, 480, 600, 0]; (* límites y blanco a confirmar *) *)\n\n(* ::Section:: *)\n(* PLQY con Rodamina B *)\n(* paresX y paresR: {{Aexc, areaPL}, ...}; nunca normalizar PL para integrar. *)\n(* resultado = PLQYcalc[paresX, paresR, phiRef, nX, nRef]; *)\n\n(* ::Section:: *)\n(* TEM / SEM / películas / temperatura y tiempo *)\n(* Usa los ID de muestra y evento; no unas series sólo por el nombre. *)\n""",
                encoding="utf-8",
            )
        nb = p / "wolfram" / "Seguimiento.nb"
        if not nb.exists():

            def cell(code):
                tokens = re.findall(
                    r'"(?:\\.|[^"\\])*"|[A-Za-z$][A-Za-z0-9$`]*|\d+|@@|:=|->|[^\s]',
                    code,
                )
                return (
                    "Cell[BoxData[RowBox[{"
                    + ",".join(json.dumps(t, ensure_ascii=False) for t in tokens)
                    + '}]], "Input"]'
                )

            cells = [
                "Cell[" + json.dumps(d["name"], ensure_ascii=False) + ',"Title"]',
                'Cell["Bitácora por experimento. Reevalúa inicio para actualizar ficha y seguimiento. El análisis manual está en analisis.wl.","Text"]',
                cell('Get[FileNameJoin[{NotebookDirectory[], "inicio.wl"}]]'),
                'Cell["Ficha del experimento","Section"]',
                cell("Dataset[experimento]"),
                'Cell["Seguimiento cronológico","Section"]',
                cell(
                    'Dataset[SortBy[seguimiento, Replace[Lookup[#, "date", ""], "" -> "9999-12-31"] &]]'
                ),
                'Cell["Archivos e identificadores","Section"]',
                cell("Dataset[archivos]"),
                'Cell["Análisis manual","Section"]',
                cell('SystemOpen[FileNameJoin[{NotebookDirectory[], "analisis.wl"}]]'),
                cell('Get[FileNameJoin[{NotebookDirectory[], "analisis.wl"}]]'),
            ]
            nb.write_text(
                "Notebook[{"
                + ",\n".join(cells)
                + '}, WindowTitle->"Seguimiento experimental", CellContext->Notebook, StyleDefinitions->"Default.nb"]',
                encoding="utf-8",
            )
        self.export_index()

    def export_index(self):
        items = sorted(self.all(), key=lambda x: (x["date"], x["name"]))
        atom(
            self.root / "INDICE.json",
            encode(
                [
                    {
                        "id": x["id"],
                        "name": x["name"],
                        "date": x["date"],
                        "folder": x["folder"],
                        "status": x.get("status", ""),
                    }
                    for x in items
                ]
            ),
        )
        atom(
            self.root / "INDICE.md",
            "# Índice de experimentos\n\n"
            + "\n".join(
                f"- {x['date'] or 'Sin fecha'} · [{x['name']}]({x['folder']}/REGISTRO.md) · {x.get('status','')}"
                for x in items
            ),
        )
