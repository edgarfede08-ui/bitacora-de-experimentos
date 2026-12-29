#!/usr/bin/env python3
"""Servicio local privado de la aplicación de escritorio. Modo navegador: --web."""

import argparse
import base64
import json
import mimetypes
import secrets
import subprocess
import sys
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from core import Store, HERE, KINDS, PARAMETERS, encode, sha
from spectra import read_series, integrate, interpolate, quantum_yield, number


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    @property
    def store(self):
        return self.server.store

    def send(self, status, content, mime="application/json; charset=utf-8"):
        if not isinstance(content, bytes):
            content = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(content)

    def send_file(self, path):
        size = path.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                self.wfile.write(chunk)

    def secure(self, api=False):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            raise ValueError("Host no autorizado.")
        origin = self.headers.get("Origin")
        if origin and origin != f"http://127.0.0.1:{self.server.server_port}":
            raise ValueError("Origen no autorizado.")
        if api and not secrets.compare_digest(
            self.headers.get("X-Bitacora-Token", ""), self.server.token
        ):
            raise ValueError("Sesión inválida. Recarga la página.")

    def do_GET(self):
        try:
            path = urlparse(self.path)
            q = parse_qs(path.query)
            self.secure(path.path.startswith("/api/"))
            if path.path == "/api/state":
                return self.send(
                    200,
                    encode(
                        {
                            "journals": __import__("journals").state(self.store),
                            "experiments": __import__("organization").projected_records(
                                self.store
                            ),
                            "templates": [
                                dict(t, material_rows=self.store.material_rows(t))
                                for t in self.store.templates()
                            ],
                            "configuration": self.store.configuration(),
                            "activity_types": __import__("registration").activity_types(
                                self.store
                            ),
                            "kinds": list(dict.fromkeys(KINDS + [e["kind"] for d in self.store.all() for e in d["events"] if e.get("activity_type", "caracterizacion") == "caracterizacion"])),
                            "equipment": __import__("extension_service").equipment(self.store),
                            "parameters": self.store.parameter_labels(),
                            "root": str(self.store.root),
                            "desktop": getattr(self.server, "desktop", False),
                            "warnings": self.store.export_errors,
                        }
                    ),
                )
            if path.path == "/api/pending":
                from pending import list_items

                return self.send(200, encode(list_items(self.store)))
            if path.path == "/api/organization":
                from organization import read

                return self.send(
                    200, encode(read(self.store, self.store.get(q["id"][0])))
                )
            if path.path == "/api/method-history":
                from methods_service import history

                return self.send(
                    200, encode(history(self.store, q["experiment"][0], q["event"][0]))
                )
            if path.path == "/api/extensions":
                from extension_service import catalog

                return self.send(200, encode(catalog(self.store)))
            if path.path == "/api/equipment":
                from extension_service import equipment

                return self.send(200, encode(equipment(self.store)))
            if path.path == "/api/methods":
                from methods_service import catalog

                return self.send(200, encode(catalog()))
            if path.path == "/api/reports":
                from reports import list_reports
                from journals import state as journal_state

                return self.send(
                    200,
                    encode(
                        list_reports(self.store, journal_state(self.store)["active"])
                    ),
                )
            if path.path == "/api/report-file":
                from reports import path_for

                return self.send_file(
                    path_for(self.store, q["id"][0], q.get("which", ["pdf"])[0])
                )
            if path.path == "/api/image-info":
                p = self.store.filepath(q["experiment"][0], q["file"][0])
                if p.suffix.lower() not in (
                    ".png",
                    ".jpg",
                    ".jpeg",
                    ".tif",
                    ".tiff",
                    ".bmp",
                ):
                    raise ValueError("Selecciona una imagen compatible.")
                from PIL import Image

                with Image.open(p) as im:
                    result = {
                        "width": im.width,
                        "height": im.height,
                        "frames": getattr(im, "n_frames", 1),
                    }
                return self.send(200, encode(result))
            if path.path == "/api/image":
                p = self.store.filepath(q["experiment"][0], q["file"][0])
                if p.suffix.lower() not in (
                    ".png",
                    ".jpg",
                    ".jpeg",
                    ".tif",
                    ".tiff",
                    ".bmp",
                ):
                    raise ValueError("Selecciona una imagen compatible.")
                import io
                from PIL import Image

                with Image.open(p) as im:
                    if im.width * im.height > 30000000:
                        raise ValueError("La imagen supera 30 millones de píxeles.")
                    im = im.convert("RGB")
                    im.thumbnail((1500, 1100))
                    buffer = io.BytesIO()
                    im.save(buffer, format="PNG")
                return self.send(200, buffer.getvalue(), "image/png")
            if path.path == "/api/dm3-preview":
                p = self.store.filepath(q["experiment"][0], q["file"][0])
                if p.suffix.lower() not in (".dm3", ".dm4"):
                    raise ValueError("Selecciona un archivo DM3 o DM4.")
                import io
                import numpy as np
                from PIL import Image
                from dm_import import read

                data, info = read(p)
                low, high = np.percentile(data, [0.5, 99.5])
                display = (
                    np.clip((data.astype(float) - low) / max(float(high - low), 1e-12), 0, 1)
                    * 255
                ).astype("uint8")
                image = Image.fromarray(display)
                image.thumbnail((900, 700))
                buffer = io.BytesIO()
                image.save(buffer, format="PNG")
                return self.send(200, buffer.getvalue(), "image/png")
            if path.path == "/api/canvas-layout":
                from canvas_layout import read

                return self.send(
                    200, encode(read(self.store, q.get("key", ["board"])[0]))
                )
            if path.path == "/api/history":
                return self.send(200, encode(self.store.history(q["id"][0])))
            if path.path == "/api/spectrum":
                p = self.store.filepath(q["experiment"][0], q["file"][0])
                return self.send(200, encode(read_series(p)))
            if path.path == "/api/preview":
                d = self.store.get(q["experiment"][0])
                f = next(
                    (
                        f
                        for f in d["files"]
                        if f["id"] == q["file"][0] and f.get("role") == "preview"
                    ),
                    None,
                )
                if not f:
                    raise ValueError("Vista previa no encontrada.")
                return self.send(
                    200,
                    self.store.filepath(d["id"], f["id"]).read_bytes(),
                    "image/svg+xml",
                )
            if path.path == "/api/figure-export":
                d = self.store.get(q["experiment"][0])
                f = next((x for x in d["files"] if x["id"] == q["file"][0]), None)
                if not f or f.get("role") not in ("preview", "figure"):
                    raise ValueError("Selecciona una gráfica generada.")
                source = self.store.filepath(d["id"], f["id"])
                fmt = q.get("format", [""])[0].lower()
                import io
                import cairosvg

                if source.suffix.lower() != ".svg":
                    raise ValueError("La exportación en otros formatos se habilita para gráficas SVG generadas.")
                raw = source.read_bytes()
                if fmt == "svg" and source.suffix.lower() == ".svg":
                    return self.send(200, raw, "image/svg+xml")
                if fmt == "pdf":
                    payload, mime = cairosvg.svg2pdf(bytestring=raw), "application/pdf"
                elif fmt in ("png", "jpg", "jpeg"):
                    png = cairosvg.svg2png(bytestring=raw, output_width=1800)
                    if fmt in ("jpg", "jpeg"):
                        from PIL import Image

                        image = Image.open(io.BytesIO(png)).convert("RGB")
                        buffer = io.BytesIO()
                        image.save(buffer, format="JPEG", quality=95)
                        payload, mime = buffer.getvalue(), "image/jpeg"
                    else:
                        payload, mime = png, "image/png"
                else:
                    raise ValueError("Formato disponible: JPG, PNG, SVG o PDF.")
                return self.send(200, payload, mime)
            if path.path == "/api/download":
                p = self.store.filepath(q["experiment"][0], q["file"][0])
                return self.send_file(p)
            if path.path == "/api/export":
                d = self.store.get(q["id"][0])
                which = q.get("which", ["json"])[0]
                rel = {
                    "json": "experimento.json",
                    "wl": "wolfram/analisis.wl",
                    "nb": "wolfram/Seguimiento.nb",
                    "md": "REGISTRO.md",
                }.get(which)
                if not rel:
                    raise ValueError("Exportación no válida.")
                return self.send_file(self.store.safe_path(d, rel))
            if path.path == "/":
                body = (
                    (HERE / "web/index.html")
                    .read_text()
                    .replace("__TOKEN__", self.server.token)
                )
                return self.send(200, body, "text/html; charset=utf-8")
            scripts = (
                "app",
                "materials",
                "forms",
                "records",
                "characterizations",
                "analysis",
                "configuration",
                "map",
                "help",
                "registration",
                "calendar",
                "methods",
                "reporting",
                "pending",
                "organize",
                "extensions",
                "shell",
            )
            assets = {
                "/style.css": "text/css; charset=utf-8",
                **{
                    "/" + name + ".js": "text/javascript; charset=utf-8"
                    for name in scripts
                },
            }
            if path.path in assets:
                return self.send(
                    200, (HERE / "web" / path.path[1:]).read_bytes(), assets[path.path]
                )
            self.send(404, encode({"error": "Ruta no encontrada."}))
        except (ValueError, KeyError, IndexError, OSError) as e:
            self.send(400, encode({"error": str(e)}))
        except Exception as e:
            self.send(500, encode({"error": "Error interno: " + str(e)}))

    def do_POST(self):
        try:
            self.secure(True)
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0:
                raise ValueError("Longitud de solicitud inválida.")
            if length > 48 * 1024 * 1024:
                raise ValueError(
                    "Carga demasiado grande. Usa Importar rutas locales para archivos grandes."
                )
            data = json.loads(
                self.rfile.read(length),
                parse_constant=lambda v: (_ for _ in ()).throw(
                    ValueError("JSON no finito.")
                ),
            )
            if not isinstance(data, dict):
                raise ValueError("La solicitud debe ser un objeto JSON.")
            path = urlparse(self.path).path
            if path == "/api/experiment":
                result = (
                    self.store.update(data["id"], data)
                    if data.get("id")
                    else self.store.create(data)
                )
            elif path == "/api/protocol-media":
                from protocol_media import event_id

                result = {
                    "event": event_id(self.store, data["experiment"], data["category"])
                }
            elif path == "/api/laboratory-program":
                from laboratory_service import open_program

                with self.server.long_task_lock:
                    self.server.long_tasks += 1
                try:
                    result = open_program(self.store, data)
                finally:
                    with self.server.long_task_lock:
                        self.server.long_tasks -= 1
            elif path == "/api/diagram-export":
                from diagram_export import export

                result = export(self.store, data["experiment"])
            elif path == "/api/equipment":
                from extension_service import equipment

                result = equipment(self.store, data)
            elif path in (
                "/api/extension-prepare",
                "/api/extension-run",
                "/api/extension-collect",
            ):
                from extension_service import prepare, collect

                with self.server.long_task_lock:
                    self.server.long_tasks += 1
                try:
                    result = (
                        collect(self.store, data)
                        if path.endswith("collect")
                        else prepare(self.store, data, execute=path.endswith("run"))
                    )
                finally:
                    with self.server.long_task_lock:
                        self.server.long_tasks -= 1
            elif path == "/api/pending":
                from pending import save

                result = save(self.store, data)
            elif path == "/api/organization":
                from organization import save

                result = save(self.store, data)
            elif path == "/api/collection-notebook":
                from collection_notebooks import build

                with self.server.long_task_lock:
                    self.server.long_tasks += 1
                try:
                    result = build(self.store, data["experiment"], data["events"])
                finally:
                    with self.server.long_task_lock:
                        self.server.long_tasks -= 1
            elif path == "/api/canvas-layout":
                from canvas_layout import save

                result = save(self.store, data.get("key", "board"), data)
            elif path == "/api/register":
                from registration import register

                result = register(self.store, data)
            elif path == "/api/journal":
                from journals import save

                result = save(self.store, data)
            elif path == "/api/configuration":
                result = self.store.save_configuration(data)
            elif path == "/api/map":
                from tracking_map import render
                from journals import records, state as journal_state

                info = journal_state(self.store)
                journal_id = data.get("journal_id", info["active"])
                journal = next(
                    (j for j in info["entries"] if j["id"] == journal_id), None
                )
                if not journal:
                    raise ValueError("Bitácora inexistente.")
                from organization import projected_records
                from measurement_summary import enrich

                prepared = projected_records(
                    self.store, records(self.store, journal_id)
                )
                prepared = enrich(self.store, prepared, data.get("selected", ""))
                result = render(
                    prepared,
                    data.get("selected", ""),
                    data.get("search", ""),
                    bool(data.get("include_files")),
                    data.get("mode", "tree"),
                    data.get("scope", "lineage"),
                    journal=journal,
                )
            elif path in ("/api/method-run", "/api/report", "/api/report-update-figures"):
                from methods_service import run
                from reports import generate, update_figures

                with self.server.long_task_lock:
                    self.server.long_tasks += 1
                try:
                    handler = run if path == "/api/method-run" else generate if path == "/api/report" else update_figures
                    result = handler(self.store, data)
                finally:
                    with self.server.long_task_lock:
                        self.server.long_tasks -= 1
            elif path == "/api/open-report":
                from reports import path_for
                from file_actions import open_path

                p = path_for(self.store, data["id"], data.get("which", "pdf"))
                open_path(p)
                result = {"opened": str(p)}
            elif path == "/api/reference":
                from metodos.references import REFERENCES

                ref = next((r for r in REFERENCES if r["id"] == data.get("id")), None)
                if not ref:
                    raise ValueError("Referencia inexistente.")
                webbrowser.open(ref["url"])
                result = {"opened": True}
            elif path == "/api/notebook":
                from notebooks import build_bundle

                with self.server.long_task_lock:
                    self.server.long_tasks += 1
                try:
                    result = build_bundle(
                        self.store,
                        data["experiment"],
                        data["event"],
                        data["files"],
                        data.get("layout", "shared"),
                        data.get("sheet", ""),
                        data.get("x_label", ""),
                        data.get("y_label", ""),
                    )
                finally:
                    with self.server.long_task_lock:
                        self.server.long_tasks -= 1
            elif path == "/api/standard-preview":
                from standard_data import read_table

                result = read_table(
                    self.store.filepath(data["experiment"], data["file"]),
                    data.get("layout", "shared"),
                    data.get("sheet", ""),
                )
            elif path == "/api/template":
                result = self.store.template(data)
            elif path == "/api/sample":
                result = self.store.sample(data["experiment"], data)
            elif path == "/api/tags":
                d = self.store.get(data["experiment"])
                target = data.get("target")
                if target == "record":
                    item = d
                elif target == "sample":
                    item = next((x for x in d["samples"] if x["id"] == data.get("id")), None)
                elif target == "event":
                    item = next((x for x in d["events"] if x["id"] == data.get("id")), None)
                elif target == "file":
                    item = next((x for x in d["files"] if x["id"] == data.get("id")), None)
                else:
                    raise ValueError("Elige una muestra, archivo o registro para etiquetar.")
                if item is None:
                    raise ValueError("El elemento ya no existe. Actualiza la vista.")
                tags = data.get("tags")
                if not isinstance(tags, list) or len(tags) > 20:
                    raise ValueError("Usa hasta 20 etiquetas separadas por coma.")
                cleaned = []
                for tag in tags:
                    if not isinstance(tag, str) or not tag.strip() or len(tag.strip()) > 32:
                        raise ValueError("Cada etiqueta debe tener de 1 a 32 caracteres.")
                    value = tag.strip()
                    if value.casefold() not in {x.casefold() for x in cleaned}:
                        cleaned.append(value)
                item["tags"] = cleaned
                self.store._save(d, "actualizar etiquetas")
                result = {"tags": cleaned}
            elif path == "/api/event":
                result = self.store.event(data["experiment"], data)
            elif path == "/api/measurement-workflow":
                result = self.store.measurement_workflow(data["experiment"], data)
            elif path == "/api/event-update":
                result = self.store.update_event(data["experiment"], data)
            elif path == "/api/upload-batch":
                specs = [
                    dict(
                        name=f["name"],
                        content=base64.b64decode(f["content"], validate=True),
                        original="Carga GUI: " + f["name"],
                    )
                    for f in data["files"]
                ]
                result = self.store.add_files(data["experiment"], data["event"], specs)
            elif path == "/api/upload":
                result = self.store.file(
                    data["experiment"],
                    data["event"],
                    data["name"],
                    content=base64.b64decode(data["content"], validate=True),
                    original="Carga GUI: " + data["name"],
                )
            elif path == "/api/import":
                specs = []
                for name in data["paths"]:
                    p = Path(name).expanduser().resolve()
                    if not p.is_relative_to(self.server.workspace) or p.is_relative_to(
                        self.store.root
                    ):
                        raise ValueError(
                            "Las rutas deben estar dentro de Experimentos y fuera de Biblioteca."
                        )
                    if not p.is_file():
                        raise ValueError("No existe archivo: " + str(p))
                    specs.append(
                        {
                            "name": p.name,
                            "source": p,
                            "original": str(p.relative_to(self.server.workspace)),
                        }
                    )
                result = self.store.add_files(data["experiment"], data["event"], specs)
            elif path == "/api/integrate":
                series = read_series(
                    self.store.filepath(data["experiment"], data["file"])
                )
                s = next(x for x in series if x["column"] == int(data["column"]))
                result = {
                    "area": integrate(
                        s["points"],
                        number(data["lo"]),
                        number(data["hi"]),
                        number(data.get("baseline", 0)),
                    ),
                    "absorbance": None,
                }
                if data.get("excitation"):
                    result["absorbance"] = interpolate(
                        s["points"], number(data["excitation"])
                    )
            elif path == "/api/qy":
                if (
                    not data.get("confirmed")
                    or not data.get("source", "").strip()
                    or not data.get("conditions", "").strip()
                ):
                    raise ValueError(
                        "Documenta referencia y condiciones; confirma corrección espectral y ajustes comparables."
                    )
                if number(data["excitation"]) <= 0:
                    raise ValueError("Excitación inválida.")
                pairs = {}
                trace = []
                for role in ("sample", "reference"):
                    pairs[role] = []
                    for row in data[role]:
                        r = dict(row)
                        a = number(r["a"])
                        if r.get("uv_source"):
                            uv = r["uv_source"]
                            if number(uv["excitation"]) != number(data["excitation"]):
                                raise ValueError(
                                    "La excitación cambió: vuelve a seleccionar la absorbancia UV-Vis de esa dilución."
                                )
                            uv_path = self.store.filepath(uv["experiment"], uv["file"])
                            uv_series = next(
                                x
                                for x in read_series(uv_path)
                                if x["column"] == int(uv["column"])
                            )
                            observed = interpolate(
                                uv_series["points"], number(data["excitation"])
                            )
                            if abs(a - observed) > 1e-9:
                                raise ValueError(
                                    "La absorbancia manual difiere del archivo enlazado. Vuelve a seleccionar el UV-Vis."
                                )
                            r["uv_source"]["sha256"] = sha(uv_path)
                        area = (
                            number(r["area"])
                            if r.get("area") not in ("", None)
                            else None
                        )
                        if r.get("pl_file"):
                            pl_path = self.store.filepath(r["experiment"], r["pl_file"])
                            r["pl_sha256"] = sha(pl_path)
                            series = read_series(pl_path)
                            s = next(
                                x for x in series if x["column"] == int(r["column"])
                            )
                            area = integrate(
                                s["points"],
                                number(r["lo"]),
                                number(r["hi"]),
                                number(r.get("baseline", 0)),
                            )
                        if area is None:
                            raise ValueError(
                                "Falta área o archivo PL para una dilución."
                            )
                        r["computed_area"] = area
                        r["role"] = role
                        trace.append(r)
                        pairs[role].append([a, area])
                result = quantum_yield(
                    pairs["sample"],
                    pairs["reference"],
                    number(data["phi"]),
                    number(data["nx"]),
                    number(data["ns"]),
                )
                data["trace"] = trace
                result["trace"] = trace
                if data.get("save"):
                    self.store.qy_result(
                        data["experiment"], data["event"], data, result
                    )
            elif path == "/api/open":
                d = self.store.get(data["id"])
                p = self.store.record_dir(d)
                if data.get("which") == "attachment":
                    p = self.store.filepath(d["id"], data["file"])
                    if p.suffix.lower() == ".nb":
                        p = self.store.working_notebook(d["id"], data["file"])
                elif data.get("which") == "working-folder":
                    p = self.store.working_notebook(d["id"], data["file"]).parent
                elif data.get("which") == "reveal":
                    p = self.store.filepath(d["id"], data["file"])
                elif data.get("which") == "notebook":
                    p = p / "wolfram/Seguimiento.nb"
                elif data.get("which") != "folder":
                    raise ValueError("Destino no válido.")
                from file_actions import open_path, reveal

                if data.get("which") == "reveal":
                    reveal(p)
                else:
                    open_path(p)
                result = {"opened": str(p)}
            elif path == "/api/open-gwyddion":
                d = self.store.get(data["id"])
                p = self.store.filepath(d["id"], data["file"])
                if p.suffix.lower() not in (".dm3", ".dm4"):
                    raise ValueError("Gwyddion se puede abrir desde aquí para archivos DM3/DM4.")
                import shutil
                import subprocess

                executable = shutil.which("gwyddion")
                if not executable:
                    raise ValueError("No encontré Gwyddion instalado. Puedes abrir el archivo desde su carpeta.")
                subprocess.Popen([executable, str(p)], start_new_session=True)
                result = {"opened": str(p)}
            elif path == "/api/stop":
                self.send(200, encode({"stopped": True}))
                callback = getattr(self.server, "on_stop", None)
                threading.Thread(
                    target=callback or self.server.shutdown, daemon=True
                ).start()
                return
            elif path == "/api/backup":
                result = {"path": str(self.store.backup())}
            else:
                raise ValueError("Acción no disponible.")
            self.send(200, encode(result))
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            StopIteration,
            FileNotFoundError,
            OverflowError,
        ) as e:
            self.send(
                400,
                encode({"error": str(e) or "Revisa archivo y columna seleccionados."}),
            )
        except Exception as e:
            self.send(500, encode({"error": "Error interno: " + str(e)}))


def web_main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--root", type=Path, default=HERE.parent / "Biblioteca")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    from runtime import LocalServer

    try:
        with LocalServer(args.root, args.port) as service:
            print("Organizador listo: " + service.url, flush=True)
            if not args.no_browser:
                webbrowser.open(service.url)
            while service.thread.is_alive():
                service.thread.join(timeout=0.5)
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError) as e:
        parser.exit(1, str(e) + "\n")


def main():
    # El modo público de arranque es escritorio; el servidor de prueba queda explícito.
    if "--web" in sys.argv:
        args = sys.argv[1:]
        args.remove("--web")
        web_main(args)
    else:
        from desktop import main as desktop_main

        desktop_main()


if __name__ == "__main__":
    main()
