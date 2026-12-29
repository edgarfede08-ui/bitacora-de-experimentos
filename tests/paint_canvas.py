"""Inspección del repintado WebKit: la posición anterior debe quedar vacía."""

import json
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smoke_ui import native_evaluate, capture_smoke
from tracking_map import render
from organization import projected_records
from measurement_summary import enrich
from core import Store
import webview
import gi

gi.require_version("WebKit2", "4.1")
from gi.repository import GLib, WebKit2

root = Path(__file__).resolve().parents[2]
dest = root / "Organizador/validacion/ramas-20261106"
dest.mkdir(exist_ok=True)
store = Store(root / "Biblioteca")
records = projected_records(store)
records = enrich(store, records, "c06f543d66a1")
html = render(records, selected="c06f543d66a1", scope="branch")["html"]
window = webview.create_window(
    "Validación de repintado", html=html, width=1280, height=860
)
bridge = SimpleNamespace(_guard_view=None)
started = threading.Event()


def run():
    try:

        def find_view():
            def find(widget):
                if isinstance(widget, WebKit2.WebView):
                    return widget
                for child in (
                    widget.get_children() if hasattr(widget, "get_children") else []
                ):
                    result = find(child)
                    if result is not None:
                        return result

            bridge._guard_view = find(window.native)
            return False

        GLib.idle_add(find_view)
        for _ in range(100):
            if bridge._guard_view is not None and native_evaluate(
                bridge, "typeof canvasState==='function'"
            ):
                break
            time.sleep(0.1)
        native_evaluate(
            bridge,
            "const n=document.querySelector('.node-card');window.postMessage({type:'bitacora-map-command',command:'init',layout:{positions:{},camera:{x:200-parseFloat(n.style.left),y:350-parseFloat(n.style.top),scale:1}}},'*');null",
        )
        time.sleep(0.3)
        capture_smoke(window, dest / "arrastre-antes.png")
        before = native_evaluate(
            bridge,
            "({count:document.querySelectorAll('[data-node-id]').length,rect:(()=>{const r=document.querySelector('.node-card').getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}})()})",
        )
        native_evaluate(
            bridge,
            "const first=document.querySelector('.node-card'),v=document.querySelector('#canvasViewport');for(const [type,target,y,buttons] of [['pointerdown',first,400,1],['pointermove',v,190,1],['pointerup',v,190,0]])target.dispatchEvent(new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:123,button:0,buttons,clientX:240,clientY:y}));null",
        )
        time.sleep(0.4)
        capture_smoke(window, dest / "arrastre-despues.png")
        after = native_evaluate(
            bridge,
            "({count:document.querySelectorAll('[data-node-id]').length,foreign:document.querySelectorAll('foreignObject').length,rect:(()=>{const r=document.querySelector('.node-card').getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}})()})",
        )
        from PIL import Image

        r = before["rect"]
        area = (
            round(r["x"] + 20),
            round(r["y"] + 90),
            round(r["x"] + r["width"] - 20),
            round(r["y"] + r["height"] - 20),
        )

        def white(path):
            pixels = list(Image.open(path).convert("RGB").crop(area).getdata())
            return sum(min(p) > 250 for p in pixels) / len(pixels)

        result = dict(
            before=before,
            after=after,
            white_before=white(dest / "arrastre-antes.png"),
            white_after=white(dest / "arrastre-despues.png"),
        )
        result["success"] = (
            before["count"] == after["count"]
            and after["foreign"] == 0
            and abs(after["rect"]["y"] - before["rect"]["y"] + 210) < 1
            and result["white_before"] > 0.8
            and result["white_after"] < 0.05
        )
        (dest / "repintado.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result))
    except Exception as exc:
        (dest / "repintado.json").write_text(
            json.dumps(dict(success=False, error=str(exc)))
        )
        print(str(exc))
    finally:
        window.destroy()


def loaded():
    if not started.is_set():
        started.set()
        threading.Thread(target=run, daemon=True).start()


window.events.loaded += loaded
webview.start(gui="gtk", private_mode=True)
if not json.loads((dest / "repintado.json").read_text())["success"]:
    raise SystemExit(1)
