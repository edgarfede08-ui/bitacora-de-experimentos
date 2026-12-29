"""Ciclo de vida compartido: un escritor por Biblioteca y cierre del servidor."""
import fcntl
import json
import os
import secrets
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from core import Store

class LibraryLease:
    def __init__(self,root):
        self.root=Path(root).resolve();self.stream=None
    def acquire(self):
        self.root.mkdir(parents=True,exist_ok=True)
        self.stream=(self.root/'.organizador.lock').open('a+')
        try:fcntl.flock(self.stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            self.stream.close();self.stream=None
            raise ValueError('Esta Biblioteca ya está abierta. Cambia a la ventana existente o ciérrala antes de volver a abrirla.') from None
        self.stream.seek(0);self.stream.truncate();self.stream.write(json.dumps({'pid':os.getpid()}));self.stream.flush()
        return self
    def close(self):
        if self.stream is not None:
            fcntl.flock(self.stream,fcntl.LOCK_UN);self.stream.close();self.stream=None
    def __enter__(self):return self.acquire()
    def __exit__(self,*args):self.close()

class LocalServer:
    def __init__(self,root,port=0,desktop=False):
        self.lease=LibraryLease(root).acquire();self.server=None;self.thread=None
        try:
            from app import Handler
            self.store=Store(root)
            self.server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
            self.server.daemon_threads=False;self.server.block_on_close=True
            self.server.store=self.store;self.server.workspace=Path(root).resolve().parent
            self.server.long_tasks=0;self.server.long_task_lock=threading.Lock()
            self.server.token=secrets.token_urlsafe(32);self.server.desktop=desktop;self.server.on_stop=None
            self.store.backup();self.store.repair_exports()
        except BaseException:
            if self.server:self.server.server_close()
            self.lease.close();raise
    @property
    def url(self):return f'http://127.0.0.1:{self.server.server_port}'
    def start(self):
        self.thread=threading.Thread(target=self.server.serve_forever,name='bitacora-http',daemon=True);self.thread.start();return self
    def close(self):
        if self.server is None:return
        if self.thread is not None and self.thread.is_alive():self.server.shutdown()
        self.server.server_close()
        if self.thread:self.thread.join(timeout=5)
        self.server=None;self.lease.close()
    def __enter__(self):return self.start()
    def __exit__(self,*args):self.close()
