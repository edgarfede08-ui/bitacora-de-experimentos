"""Copia independiente por año para consulta directa; no modifica Biblioteca."""
import csv
import hashlib
import html
import json
import re
import shutil
import sqlite3
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
TARGET_ID = 'c06f543d66a1'
TARGET_NAME = 'CsPbBr3-TMS2S-23jul26-TMS-6s-5s'


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def safe(name, limit=130):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .')[:limit] or 'Sin nombre'


def copy(source, destination, expected=None):
    source, destination = Path(source), Path(destination)
    before = digest(source)
    if expected and before != expected:
        raise ValueError('La fuente no coincide con su registro: ' + str(source))
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and digest(destination) != before:
        destination = destination.with_name(destination.stem + '--' + before[:8] + destination.suffix)
    if not destination.exists():
        shutil.copy2(source, destination)
    if digest(destination) != before or digest(source) != before:
        raise ValueError('No se pudo verificar la copia: ' + str(source))
    return destination, before


def export(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect('file:' + str(ROOT/'Biblioteca/catalogo.sqlite3') + '?mode=ro', uri=True) as db:
        records = [json.loads(r[0]) for r in db.execute('SELECT data FROM records')]
    manifest, index = [], []
    for record in records:
        year = record.get('date', '')[:4] or 'Sin fecha confirmada'
        folder = destination/year/safe(record['name'], 100)
        folder.mkdir(parents=True, exist_ok=True)
        (folder/'Ficha del experimento.json').write_text(json.dumps(record,ensure_ascii=False,indent=2))
        body = [record['name'], '='*len(record['name']), '', 'Fecha: '+(record.get('date') or 'NoDate'), 'ID: '+record['id']]
        for label,key in [('Condiciones','conditions'),('Parámetros','parameters'),('Recursos','resources'),('Observaciones','observations'),('Notas','notes')]:
            value=record.get(key)
            if value:body += ['',label, str(value) if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2)]
        (folder/'LEEME - Registro.txt').write_text('\n'.join(body))
        events={e['id']:e for e in record['events']}
        rows=[]
        for item in record['files']:
            if item.get('role'):continue
            event=events.get(item['event'],{})
            from organization import sample_rule
            samples={s['id']:s for s in record['samples']}
            label=sample_rule(record,event.get('sample')).get('label') or samples.get(event.get('sample'),{}).get('name','Muestra')
            group=safe((event.get('date') or 'NoDate')+' - '+event.get('kind','Histórico')+' - '+label[:55]+' - '+item['event'][:6],120)
            source=ROOT/'Biblioteca'/record['folder']/item['path']
            target, checksum=copy(source,folder/'Raw data'/'Catalogo registrado'/group/safe(item['name']),item['sha256'])
            row=dict(registro=record['id'],muestra=record['name'],evento=item['event'],fecha_medicion=event.get('date',''),tecnica=event.get('kind',''),archivo_original=item['name'],destino=str(target.relative_to(destination)),sha256=checksum,origen=item.get('original',''),bytes=target.stat().st_size)
            manifest.append(row);rows.append(row)
        if rows:
            with (folder/'INDICE de archivos.csv').open('w',newline='',encoding='utf-8-sig') as out:
                writer=csv.DictWriter(out,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        index.append(dict(year=year,name=record['name'],path=str(folder.relative_to(destination)),kind=record.get('category',''),count=len(rows)))
    # La asociación de la sesión Mariana Verano con el 23-jul fue confirmada por el usuario.
    july=destination/'2026'/TARGET_NAME
    source=ROOT/'Mariana Verano (jul-ago 2026)'
    for item in source.rglob('*'):
        if not item.is_file() or item.is_symlink():continue
        target, checksum=copy(item,july/'Raw data'/'Mariana Verano (jul-ago 2026)'/item.relative_to(source))
        manifest.append(dict(registro=TARGET_ID,muestra=TARGET_NAME,evento='sesion-mariana',fecha_medicion='',tecnica='Sesión mixta; ver etiquetas',archivo_original=item.name,destino=str(target.relative_to(destination)),sha256=checksum,origen=str(item),bytes=target.stat().st_size))
    reports=destination/'Reportes';reports.mkdir(exist_ok=True)
    for source in (ROOT/'Biblioteca/04_Reportes').glob('*/Reporte.pdf'):
        copy(source,reports/'Reportes previos'/('Reporte-'+source.parent.name+'.pdf'))
    usb_manifest=ROOT/'output/organizacion-escritorio-20261111/usb-copiada.json'
    if usb_manifest.exists():
        for item in json.loads(usb_manifest.read_text()):
            path=destination/item['destino']
            if path.exists():
                manifest.append(dict(registro=TARGET_ID,muestra=TARGET_NAME,evento='usb',fecha_medicion='',tecnica='Ver archivo y reporte',archivo_original=Path(item['origen']).name,destino=item['destino'],sha256=item['sha256'],origen=item['origen'],bytes=item['bytes']))
    (destination/'Inventario completo.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    with (destination/'Inventario completo.csv').open('w',newline='',encoding='utf-8-sig') as out:
        writer=csv.DictWriter(out,fieldnames=list(manifest[0]));writer.writeheader();writer.writerows(manifest)
    entries=''.join('<tr><td>'+html.escape(e['year'])+'</td><td><a href="'+quote(e['path'])+'/">'+html.escape(e['name'])+'</a></td><td>'+str(e['count'])+'</td></tr>' for e in sorted(index,key=lambda e:(e['year'],e['name'])))
    (destination/'INDICE.html').write_text('''<!doctype html><html lang="es"><meta charset="utf-8"><title>Experimentos organizados</title><style>body{font:16px system-ui;background:#f1f7ed;color:#194b35;margin:4vw}a{color:#235e40}table{border-collapse:collapse;background:white;width:100%}td,th{padding:12px;border-bottom:1px solid #dce7d5;text-align:left}input{padding:12px;width:70%;margin:20px 0}nav{display:flex;gap:24px}</style><h1>Experimentos organizados</h1><p>Consulta independiente del programa. Copia del 12 de noviembre de 2026; los originales se conservan.</p><nav><a href="Reportes/">Reportes</a><a href="M%C3%A9todos%20de%20graficaci%C3%B3n/">Métodos de graficación</a><a href="Inventario%20completo.csv">Inventario de archivos</a></nav><input id="busca" placeholder="Buscar muestra o año"><table><thead><tr><th>Año</th><th>Experimento</th><th>Archivos registrados originales</th></tr></thead><tbody>'''+entries+'''</tbody></table><script>document.getElementById('busca').oninput=e=>document.querySelectorAll('tbody tr').forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(e.target.value.toLowerCase()))</script></html>''')
    (destination/'LEEME.txt').write_text('''EXPERIMENTOS ORGANIZADOS - 12 noviembre 2026

Abre las carpetas por año o INDICE.html. Cada ficha tiene Raw data y un índice con procedencia y SHA-256.
Reportes contiene los PDF y sus figuras/tablas. Métodos de graficación contiene notebooks de plantilla independientes de la app.

Esta carpeta es una copia de consulta, no una reubicación de Biblioteca. Los archivos de los años 2025 y 2026 conservan las fechas registradas. Sin fecha confirmada conserva colecciones históricas cuya fecha individual no fue establecida.
Los datos Mariana Verano pertenecen a la síntesis CsPbBr3-TMS del 23-jul-2026 por confirmación del usuario. Se conservaron sus nombres originales, incluso los que mencionan 22-jul; eso no confirma su fecha de medición.
La USB se leyó sin modificarla. Sólo se copiaron archivos de las sesiones relacionadas con esta muestra, incluidos UV-Vis del 10-nov y la referencia óptica de su sesión.
Los notebooks y ODS tratados se preservan como fuentes; no se cuentan como réplicas independientes de una misma curva.
Las actualizaciones futuras del programa no se reflejan automáticamente en esta copia.
''')
    return dict(registros=len(records),originales_exportados=len(manifest),carpeta=str(destination))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('destino',type=Path,nargs='?',default=ROOT/'Archivo de experimentos');args=parser.parse_args()
    print(json.dumps(export(args.destino),ensure_ascii=False,indent=2))
