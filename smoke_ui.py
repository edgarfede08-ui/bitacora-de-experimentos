"""Prueba del espacio de síntesis dentro del propio visor WebKit de escritorio."""

import time
import json
import logging
import threading
from core import atom
from pathlib import Path
from desktop_js import evaluate_js


def run_ui_checks(window):
    checks = []
    for name in ("ui_canvas.js", "ui_methods.js", "ui_pending.js", "ui_extensions.js"):
        script = Path(__file__).with_name("tests") / name
        evaluate_js(window, script.read_text(encoding="utf-8"))
        deadline = time.monotonic() + 420
        while time.monotonic() < deadline:
            result = evaluate_js(window, "window.__desktopQA") or {}
            if result.get("done"):
                if result.get("error"):
                    last = (result.get("checks") or [])[-1:]
                    raise RuntimeError(
                        f"{result['error']}; última comprobación: {last}; {result.get('formError','')}"
                    )
                checks.extend(result["checks"])
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("La prueba de interfaz no terminó a tiempo: " + name)
    return checks


def capture_smoke(window, path):
    """Instantánea del contenido del propio visor, sólo para la prueba temporal."""
    from gi.repository import GLib, WebKit2

    completed = threading.Event()
    outcome = {}

    def snapshot():
        def find(widget):
            if isinstance(widget, WebKit2.WebView):
                return widget
            for child in (
                widget.get_children() if hasattr(widget, "get_children") else []
            ):
                result = find(child)
                if result is not None:
                    return result
            return None

        view = find(window.native)

        def saved(widget, result, *_):
            try:
                widget.get_snapshot_finish(result).write_to_png(str(path))
            except Exception as e:
                outcome["error"] = str(e)
            finally:
                completed.set()

        view.get_snapshot(
            WebKit2.SnapshotRegion.VISIBLE,
            WebKit2.SnapshotOptions.NONE,
            None,
            saved,
            None,
        )
        return False

    GLib.idle_add(snapshot)
    if not completed.wait(10):
        raise RuntimeError("No se pudo capturar la ventana de prueba.")
    if outcome:
        raise RuntimeError(outcome["error"])


def wait_for_map(window):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if evaluate_js(
            window, "document.querySelector('#mapFrame')?.dataset.ready==='true'"
        ):
            return
        time.sleep(0.1)
    raise RuntimeError("El mapa no terminó de cargar.")


def run_smoke(window, bridge, args):
    """Arranque y capturas de lectura; sólo la opción self_test_ui crea datos temporales."""
    try:
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            status = evaluate_js(
                window,
                """({
                ready:!!document.querySelector('#mapFrame')&&document.querySelector('#mapFrame').dataset.ready==='true'&&document.querySelector('#mapFrame').dataset.initialized==='true',
                bridge:!!window.pywebview?.api?.choose_files,
                title:document.querySelector('#title')?.textContent,
                desktop:typeof state!=='undefined'&&!!state?.desktop,
                records:typeof state!=='undefined'?state?.experiments?.length:null,
                initialSelection:typeof selected!=='undefined'?selected:null,
                primaryCanvas:!!document.querySelector('#mapFrame'),
                settingsButton:!!document.querySelector('#settings'),
                compactButton:!!document.querySelector('#widget'),
                cs2co3:typeof state!=='undefined'&&!!state?.configuration?.reagents?.includes('Cs2CO3')
            })""",
            )
            if status.get("ready") and status.get("bridge"):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("La ventana no terminó de cargar.")
        status["navigationGuard"] = bridge._guard_installed
        if not bridge._guard_installed:
            raise RuntimeError("No se instaló la protección de navegación.")
        if args.self_test_ui:
            status["checks"] = run_ui_checks(window)
        if args.self_test_ui:
            capture_smoke(
                window,
                args.smoke_test.with_name(args.smoke_test.stem + "-reportes.png"),
            )
            evaluate_js(window, "screen='calendar';render();null")
            time.sleep(0.3)
            capture_smoke(
                window,
                args.smoke_test.with_name(args.smoke_test.stem + "-calendario.png"),
            )
            evaluate_js(
                window,
                "screen='methods';methodKind='xps';methodLast=window.__xpsQA;methodRecord=methodLast.experiment;methodEvent=methodLast.event;render();null",
            )
            time.sleep(0.7)
            capture_smoke(
                window,
                args.smoke_test.with_name(
                    args.smoke_test.stem + "-metodos-parametros.png"
                ),
            )
            evaluate_js(
                window,
                "document.querySelector('#methodResult')?.scrollIntoView({block:'start'});null",
            )
            time.sleep(0.3)
            capture_smoke(
                window, args.smoke_test.with_name(args.smoke_test.stem + "-metodos.png")
            )
            evaluate_js(window, "screen='map';render();null")
            wait_for_map(window)
        capture_smoke(window, args.smoke_test.with_suffix(".png"))
        window.resize(760, 560)
        time.sleep(0.5)
        if not evaluate_js(
            window,
            "document.body.scrollWidth<=innerWidth && document.querySelector('#canvasAdd').getBoundingClientRect().right<=innerWidth",
        ):
            raise RuntimeError(
                "Los controles del lienzo no caben en la ventana mínima."
            )
        capture_smoke(
            window, args.smoke_test.with_name(args.smoke_test.stem + "-760.png")
        )
        status["smallWindow"] = True
        window.resize(1280, 860)
        time.sleep(0.3)
        if args.self_test_ui:
            html = evaluate_js(window, "mapView.html")
            status["checks"].extend(run_gesture_checks(window, bridge, html))
        status["success"] = True
        atom(args.smoke_test, json.dumps(status, ensure_ascii=False, indent=2))
    except Exception as e:
        logging.exception("Falló la prueba de ventana")
        atom(
            args.smoke_test,
            json.dumps({"success": False, "error": str(e)}, ensure_ascii=False),
        )
    finally:
        native_evaluate(
            bridge,
            "document.querySelectorAll('form').forEach(f=>delete f.dataset.dirty);null",
        )
        bridge._dirty = False
        window.destroy()


def run_gesture_checks(window, bridge, html):
    """Prueba el SVG/gestor del propio programa como documento principal de WebKit."""
    window.load_html(html, base_uri=bridge._service.url + "/")
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if native_evaluate(bridge, "typeof canvasState==='function'"):
            break
        time.sleep(0.1)
    else:
        raise RuntimeError("El diagrama de prueba no terminó de cargar.")
    script = Path(__file__).with_name("tests") / "canvas_gestures.js"
    native_evaluate(bridge, script.read_text() + ";null;")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        result = native_evaluate(bridge, "window.__gestureQA") or {}
        if result.get("done"):
            if result.get("error"):
                raise RuntimeError(
                    result["error"] + "; " + str(result.get("checks", [])[-1:])
                )
            return result["checks"]
        time.sleep(0.1)
    raise RuntimeError("La prueba de gestos no terminó a tiempo.")


def native_evaluate(bridge, script):
    """Evalúa el guion de prueba directamente; conserva la CSP sin unsafe-eval."""
    from gi.repository import GLib

    done = threading.Event()
    outcome = {}

    def callback(view, task):
        try:
            value = view.evaluate_javascript_finish(task)
            encoded = value.to_json(0)
            outcome["value"] = json.loads(encoded) if encoded else None
        except Exception as error:
            outcome["error"] = str(error)
        finally:
            done.set()

    def execute():
        bridge._guard_view.evaluate_javascript(
            script=script,
            length=len(script.encode("utf-8")),
            world_name=None,
            source_uri=None,
            cancellable=None,
            callback=callback,
        )
        return False

    GLib.idle_add(execute)
    if not done.wait(20):
        raise RuntimeError("WebKit no devolvió el estado de prueba.")
    if "error" in outcome:
        raise RuntimeError(outcome["error"])
    return outcome.get("value")
