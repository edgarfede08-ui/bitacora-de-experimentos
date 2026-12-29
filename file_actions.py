"""Apertura nativa sin interpretar rutas como comandos de consola."""
import os
import subprocess
import sys


def open_path(path):
    if not path.exists():raise ValueError('El archivo ya no existe en la biblioteca.')
    if sys.platform=='win32':os.startfile(path)
    elif sys.platform=='darwin':subprocess.Popen(['open',str(path)])
    else:
        from gi.repository import Gio
        if not Gio.AppInfo.launch_default_for_uri(path.as_uri(),None):
            raise ValueError('No se pudo abrir el archivo con la aplicación asociada.')


def reveal(path):
    if not path.is_file():raise ValueError('El archivo ya no existe en la biblioteca.')
    if sys.platform=='win32':subprocess.Popen(['explorer','/select,',str(path)])
    elif sys.platform=='darwin':subprocess.Popen(['open','-R',str(path)])
    else:
        from gi.repository import Gio,GLib
        try:
            bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
            bus.call_sync('org.freedesktop.FileManager1','/org/freedesktop/FileManager1',
                          'org.freedesktop.FileManager1','ShowItems',GLib.Variant('(ass)',([path.as_uri()],'')),
                          None,Gio.DBusCallFlags.NONE,3000,None)
        except GLib.Error:
            open_path(path.parent)
