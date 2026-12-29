#!/usr/bin/env python3
"""Aplicación de escritorio Python/GTK con servicio privado de duración limitada."""
import argparse
from desktop_js import evaluate_js
import base64
import json
import logging
import os
import secrets
import shutil
import sys
import threading
from contextlib import contextmanager
from pathlib import Path
from core import HERE, atom
from runtime import LocalServer

class DesktopBridge:
    def __init__(self,service,window=None,webview_module=None):
        self._service=service;self._window=window;self._webview=webview_module
        self._guard_installed=False;self._grants={};self._lock=threading.RLock();self._busy=0;self._dirty=False;self._closing_approved=False;self._asking_close=False
    @contextmanager
    def _operation(self):
        with self._lock:self._busy+=1
        try:yield
        finally:
            with self._lock:self._busy-=1
    def _destination(self,name):
        name=Path(name).name
        chosen=self._window.create_file_dialog(self._webview.FileDialog.SAVE,save_filename=name)
        if not chosen:return None
        path=Path(chosen[0] if isinstance(chosen,(tuple,list)) else chosen).expanduser().absolute()
        # Nunca sustituir datos o fuentes del programa al exportar una figura o una copia.
        if path.resolve().is_relative_to(self._service.store.root) or path.resolve().is_relative_to(HERE):
            raise ValueError('Exporta fuera de Biblioteca y de Organizador para proteger datos y código.')
        if path.is_dir():raise ValueError('Selecciona un archivo de destino, no una carpeta.')
        if path.exists() and not self._window.create_confirmation_dialog('Reemplazar archivo','El archivo ya existe. ¿Deseas reemplazarlo?\n'+str(path)):return None
        return path
    def choose_files(self):
        with self._operation():
            paths=self._window.create_file_dialog(self._webview.FileDialog.OPEN,allow_multiple=True)
            if not paths:return {'cancelled':True}
            return self._grant_files(paths)
    def _grant_files(self,paths):
        files=tuple(Path(p).expanduser().resolve() for p in paths)
        if not files or not all(p.is_file() for p in files):raise ValueError('La selección incluye archivos no disponibles.')
        grant=secrets.token_urlsafe(24)
        with self._lock:
            while len(self._grants)>=16:self._grants.pop(next(iter(self._grants)))
            self._grants[grant]=files
        return {'grant':grant,'names':[p.name for p in files]}
    def import_selected(self,experiment,event,grant):
        with self._operation(),self._lock:
            paths=self._grants.get(grant)
            if not paths:raise ValueError('Vuelve a seleccionar los archivos.')
            specs=[{'name':p.name,'source':p,'original':str(p)} for p in paths]
            result=self._service.store.add_files(experiment,event,specs)
            del self._grants[grant]
            return result
    def save_bytes(self,name,content):
        with self._operation():
            if len(content)>48*1024*1024:raise ValueError('Exportación demasiado grande.')
            raw=base64.b64decode(content,validate=True)
            path=self._destination(name)
            if path is None:return {'cancelled':True}
            # Archivo temporal y sustitución al final: un fallo no trunca un export anterior.
            import tempfile
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as stream:
                tmp=Path(stream.name)
                try:stream.write(raw);stream.flush()
                except BaseException:tmp.unlink(missing_ok=True);raise
            try:tmp.replace(path)
            finally:tmp.unlink(missing_ok=True)
            return {'path':str(path)}
    def export_attachment(self,experiment,file):
        with self._operation():
            source=self._service.store.filepath(experiment,file)
            destination=self._destination(source.name)
            if destination is None:return {'cancelled':True}
            self._copy_export(source,destination)
            return {'path':str(destination)}
    def export_record(self,experiment,which):
        with self._operation():
            d=self._service.store.get(experiment)
            relative={'json':'experimento.json','md':'REGISTRO.md','nb':'wolfram/Seguimiento.nb','wl':'wolfram/analisis.wl'}.get(which)
            if relative is None:raise ValueError('Exportación inválida.')
            source=self._service.store.safe_path(d,relative)
            destination=self._destination(d['name']+'.'+which)
            if destination is None:return {'cancelled':True}
            self._copy_export(source,destination)
            return {'path':str(destination)}
    def _copy_export(self,source,destination):
        import tempfile
        with tempfile.NamedTemporaryFile(dir=destination.parent,delete=False) as stream:tmp=Path(stream.name)
        try:shutil.copyfile(source,tmp);tmp.replace(destination)
        finally:tmp.unlink(missing_ok=True)
    def close(self):
        self._window.destroy()
        return True
    def set_dirty(self,value):
        if not isinstance(value,bool):raise ValueError('Estado de formulario inválido.')
        self._dirty=value
        return True
    def _can_close(self):
        # GTK emite closing en su hilo principal: nunca esperar allí a evaluate_js o a otro diálogo.
        if self._closing_approved:return True
        if self._busy or getattr(getattr(self._service,'server',None),'long_tasks',0):
            threading.Thread(target=lambda:evaluate_js(self._window,"toast('Espera a que termine la operación de archivos o la generación de la gráfica antes de cerrar.')"),daemon=True).start()
            return False
        if self._dirty:
            if not self._asking_close:
                self._asking_close=True
                def ask():
                    try:
                        if self._window.create_confirmation_dialog('Cerrar bitácora','Hay cambios sin guardar. ¿Deseas descartarlos y cerrar?'):
                            self._closing_approved=True;self._window.destroy()
                    finally:self._asking_close=False
                threading.Thread(target=ask,daemon=True).start()
            return False
        return True

def show_error(message):
    try:
        import gi
        gi.require_version('Gtk','3.0')
        from gi.repository import Gtk
        dialog=Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR,buttons=Gtk.ButtonsType.CLOSE,text='Bitácora de experimentos')
        dialog.format_secondary_text(message);dialog.run();dialog.destroy()
    except Exception:print(message,file=sys.stderr)

def main(argv=None):
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=HERE.parent/'Biblioteca');parser.add_argument('--smoke-test',type=Path,help=argparse.SUPPRESS);parser.add_argument('--self-test-ui',action='store_true',help=argparse.SUPPRESS);args=parser.parse_args(argv)
    if args.self_test_ui and (args.root/'catalogo.sqlite3').exists():parser.error('Las pruebas de interfaz requieren una Biblioteca temporal vacía.')
    logs=HERE/'logs';logs.mkdir(exist_ok=True)
    logging.basicConfig(filename=logs/'desktop.log',level=logging.WARNING,format='%(asctime)s %(levelname)s %(message)s')
    service=None
    try:
        import webview
        from gi.repository import GLib
        GLib.set_prgname('bitacora-experimentos');GLib.set_application_name('Bitácora de experimentos')
        webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER']=False
        webview.settings['ALLOW_FILE_URLS']=False
        webview.settings['ALLOW_DOWNLOADS']=False # Las exportaciones pasan por Guardar como nativo.
        webview.settings['OPEN_DEVTOOLS_IN_DEBUG']=False
        service=LocalServer(args.root,desktop=True).start()
        bridge=DesktopBridge(service,webview_module=webview)
        window=webview.create_window('Bitácora de experimentos · Materiales y síntesis',service.url,js_api=bridge,width=1280,height=860,min_size=(760,560),background_color='#f1f5f8')
        bridge._window=window
        from desktop_guard import install
        window.events.before_show+=lambda:install(window,bridge,service.url)
        window.events.closing+=bridge._can_close
        service.server.on_stop=window.destroy
        if args.smoke_test:
            from smoke_ui import run_smoke
            smoke_started=threading.Event()
            def start_smoke():
                if not smoke_started.is_set():
                    smoke_started.set();threading.Thread(target=run_smoke,args=(window,bridge,args),daemon=True).start()
            window.events.loaded += start_smoke
        webview.start(gui='gtk',debug=False,private_mode=True,icon=str(HERE/'icon.png'))
    except Exception as e:
        logging.exception('No se pudo abrir la aplicación')
        if args.smoke_test:atom(args.smoke_test,json.dumps({'success':False,'error':str(e)},ensure_ascii=False))
        else:show_error(str(e))
        raise SystemExit(1)
    finally:
        if service:service.close()
    if args.smoke_test and not json.loads(args.smoke_test.read_text()).get('success'):raise SystemExit(1)

if __name__=='__main__':main()
