#!/usr/bin/env python3
"""Comprueba las copias registradas; no modifica el catálogo ni los archivos."""
import argparse
import json
import sqlite3
from pathlib import Path
from core import HERE, sha

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--originales',action='store_true');args=parser.parse_args()
    root=HERE.parent;library=root/'Biblioteca';errors=[];count=0
    with sqlite3.connect(library/'catalogo.sqlite3') as db:
        records=[json.loads(r[0]) for r in db.execute('SELECT data FROM records')]
    for d in records:
        for f in d['files']:
            p=library/d['folder']/f['path'];count+=1
            if not p.is_file() or sha(p)!=f['sha256']:errors.append(str(p))
    originals=0
    if args.originales:
        for x in json.loads((library/'INVENTARIO_ORIGINAL.json').read_text()):
            p=root/x['original'];originals+=1
            if not p.is_file() or sha(p)!=x['sha256']:errors.append('Original: '+str(p))
    print(json.dumps({'copias_comprobadas':count,'originales_comprobados':originals,'errores':errors},ensure_ascii=False,indent=2))
    raise SystemExit(bool(errors))
if __name__=='__main__':main()
