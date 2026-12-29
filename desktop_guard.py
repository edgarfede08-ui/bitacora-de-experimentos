"""Evita que un archivo arrastrado sustituya la aplicación por un documento."""
import json
import threading
from pathlib import Path
from urllib.parse import urlsplit,unquote
from desktop_js import evaluate_js


def allowed_navigation(uri,origin):
    if uri in ('about:blank','about:srcdoc'):return True
    try:
        parsed=urlsplit(uri);base=urlsplit(origin)
        return parsed.scheme==base.scheme and parsed.hostname==base.hostname and parsed.port==base.port and not parsed.username and not parsed.password and parsed.path=='/'
    except ValueError:return False


def local_drop(uris):
    result=[]
    for uri in uris:
        p=urlsplit(uri)
        if p.scheme!='file' or p.netloc not in ('','localhost'):raise ValueError('Sólo se pueden adjuntar archivos locales.')
        path=Path(unquote(p.path)).resolve()
        if not path.is_file():raise ValueError('Arrastra archivos, no carpetas.')
        result.append(path)
    return tuple(result)


def install(window,bridge,origin):
    from gi.repository import Gtk,WebKit2
    def find(widget):
        if isinstance(widget,WebKit2.WebView):return widget
        for child in widget.get_children() if hasattr(widget,'get_children') else []:
            result=find(child)
            if result is not None:return result
        return None
    view=find(window.native)
    if view is None:raise RuntimeError('No se encontró el visor para proteger los adjuntos.')
    def policy(widget,decision,kind):
        if kind in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION,WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            uri=decision.get_navigation_action().get_request().get_uri()
            if not allowed_navigation(uri,origin):
                bridge._last_blocked_uri=uri;decision.ignore();return True
        return False
    def dropped(widget,context,x,y,data,info,timestamp):
        uris=data.get_uris()
        if not uris:return False
        try:
            paths=local_drop(uris);payload=bridge._grant_files(paths)
            script='receiveNativeDrop('+json.dumps(payload,ensure_ascii=True)+')'
        except Exception as e:script='toast('+json.dumps(str(e))+')'
        widget.stop_emission_by_name('drag-data-received');Gtk.drag_finish(context,True,False,timestamp)
        threading.Thread(target=lambda:evaluate_js(window,script),daemon=True).start()
        return True
    view.connect('decide-policy',policy);view.connect('drag-data-received',dropped);bridge._guard_installed=True;bridge._guard_view=view
