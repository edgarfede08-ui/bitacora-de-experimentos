"""Posiciones visuales del lienzo; arrastrar nunca cambia la procedencia científica."""
import json
import math
import re


def read(store, key='board'):
    key = validate_key(key)
    with store.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS canvas_layouts(id TEXT PRIMARY KEY,data TEXT NOT NULL)')
        row = db.execute('SELECT data FROM canvas_layouts WHERE id=?', (key,)).fetchone()
    return json.loads(row[0]) if row else dict(_revision=0, positions={}, camera=None)


def validate_key(key):
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_:-]{1,120}', key):
        raise ValueError('Vista de lienzo inválida.')
    return key


def finite(value, limit=1000000):
    if isinstance(value, bool) or not isinstance(value, (float,int)) or not math.isfinite(value) or abs(value)>limit:
        raise ValueError('Coordenada de lienzo inválida.')
    return value


def save(store, key, data):
    from core import encode
    key = validate_key(key)
    if not isinstance(data, dict) or not isinstance(data.get('positions'), dict) or len(data['positions'])>5000:
        raise ValueError('Posiciones del lienzo inválidas.')
    positions={}
    for ident, point in data['positions'].items():
        if not isinstance(ident,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,160}', ident) or not isinstance(point,dict):
            raise ValueError('Nodo de lienzo inválido.')
        positions[ident] = dict(x=finite(point.get('x')), y=finite(point.get('y')))
    camera = data.get('camera')
    if camera is not None:
        if not isinstance(camera,dict) or not .05<=finite(camera.get('scale'),10)<=4:
            raise ValueError('Zoom inválido.')
        camera = dict(x=finite(camera.get('x')),y=finite(camera.get('y')),scale=camera['scale'])
    with store.lock,store.db() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS canvas_layouts(id TEXT PRIMARY KEY,data TEXT NOT NULL)')
        row=db.execute('SELECT data FROM canvas_layouts WHERE id=?',(key,)).fetchone()
        revision=json.loads(row[0])['_revision'] if row else 0
        if data.get('_revision')!=revision:
            raise ValueError('La disposición cambió. Recarga el mapa antes de guardar posiciones.')
        result=dict(_revision=revision+1,positions=positions,camera=camera)
        db.execute('INSERT OR REPLACE INTO canvas_layouts VALUES (?,?)',(key,encode(result)))
    return result
