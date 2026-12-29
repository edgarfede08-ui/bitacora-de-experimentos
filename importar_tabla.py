"""Importación revisada e idempotente de una tabla histórica, con procedencia por fila.

La normalización numérica es explícita en importaciones/tabla-20261026.json.
No se deducen parámetros por expresiones regulares ni se heredan protocolos.
"""
import argparse
import csv
import json
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from core import Store,HERE,atom,encode,sha,uid,now
from runtime import LibraryLease

DEFAULT_SPEC=HERE/'importaciones/tabla-20261026.json'
FLAGS=('Grafico PL','Grafico UV-Vis','Tauc','PLQY')

def load_rows(source,spec_path=DEFAULT_SPEC):
    source=Path(source);spec=json.loads(Path(spec_path).read_text())
    if sha(source)!=spec['source_sha256']:raise ValueError('La tabla no coincide con la normalización revisada. Revisa el mapeo antes de importar otra versión.')
    with source.open(encoding='utf-8-sig',newline='') as stream:raw=list(csv.DictReader(stream,delimiter='\t'))
    if len(raw)!=len(spec['rows']):raise ValueError('Cantidad de filas inesperada.')
    rows=[]
    for row,cfg in zip(raw,spec['rows']):
        if None in row or any(v is None for v in row.values()):raise ValueError('Columnas incompletas o adicionales en la tabla.')
        if not cfg.get('skip') and row['Label']!=cfg['label']:raise ValueError('La etiqueta no coincide con el mapeo revisado.')
        rows.append((row,cfg))
    return spec['source_sha256'],rows

def join_text(previous,new):
    return '\n\n'.join(x for x in (previous or '',new or '') if x)

def reported_results(raw):
    fields={'absorption':raw['Absorción (nm)'],'emission':raw['Emision'],'fwhm':raw['FHWM']}
    flags={k:raw[k]=='TRUE' for k in FLAGS}
    percent=raw['%PLQY'].strip().rstrip('%').strip()
    return dict(fields,plqy_percent=float(percent) if percent else None,source_flags=flags,verification='Reportado en tabla; sin recalcular ni validar con espectros.',measurement_date='')

def find_record(records,cfg,source_key):
    same=[d for d in records if any(e.get('key')==source_key for e in d.get('source_entries',[]))]
    if not same and cfg.get('legacy_key'):same=[d for d in records if d.get('legacy_key')==cfg['legacy_key']]
    if not same:
        same=[d for d in records if d.get('category')=='sintesis' and d['date']==cfg['date'] and d.get('synthesis_type','nanoparticulas')==cfg.get('synthesis_type','nanoparticulas') and (d.get('compound')==cfg['compound'] or d['name']==cfg['name'])]
    if len(same)>1:raise ValueError('Hay más de una posible síntesis para '+cfg['name'])
    if same and same[0]['date']!=cfg['date']:raise ValueError('Fecha distinta en la coincidencia: '+cfg['name'])
    return same[0] if same else None

def apply_table(store,source,spec_path=DEFAULT_SPEC):
    digest,rows=load_rows(source,spec_path);source_rel=f'00_Fuentes/tabla-sintesis-{digest[:12]}.tsv'
    report={'source':source_rel,'sha256':digest,'imported_at':now(),'rows':[],'counts':{'created':0,'updated':0,'unchanged':0,'skipped':0},'policy':'Datos reportados; fechas de medición desconocidas; sin herencia de parámetros ni asociación de archivos ambiguos.'}
    for raw,cfg in rows:
        if cfg.get('skip'):
            report['counts']['skipped']+=1;report['rows'].append(dict(cfg,action='skipped'));continue
        key='tabla-historica:'+cfg['date']+':'+cfg['label']
        current=find_record(store.all(),cfg,key)
        if current and any(e.get('key')==key and e.get('source_sha256')==digest for e in current.get('source_entries',[])):
            report['counts']['unchanged']+=1;report['rows'].append({'row':cfg['row'],'id':current['id'],'name':current['name'],'action':'unchanged'});continue
        issues=list(cfg.get('issues',[]));result=reported_results(raw)
        if result['plqy_percent'] is not None and not result['source_flags']['PLQY']:issues.append('Hay un porcentaje PLQY reportado aunque la casilla PLQY del origen es FALSE. Se conservan ambos datos sin inferir el significado de la casilla.')
        params=dict((current or {}).get('parameters',{}))
        for k,v in cfg['parameters'].items():
            if k in params and params[k] not in ('',None) and float(params[k])!=float(v):
                issues.append(f'Conflicto en {k}: catálogo {params[k]}, tabla {v}. Se conservó el valor del catálogo; revisar la fuente adjunta.')
            else:params[k]=v
        data={'name':cfg['name'],'date':cfg['date'],'compound':cfg['compound'],'category':'sintesis','synthesis_type':cfg.get('synthesis_type','nanoparticulas'),'main_parameter':cfg['main_parameter'],'parameters':params,'status':'Por revisar' if issues or current else 'Activo','resources_confirmed':False}
        if data['synthesis_type']=='cs_oleato':data['batch_volume_ml']=cfg['batch_volume_ml']
        if cfg.get('stock_date'):
            lots=[d for d in store.all() if d['date']==cfg['stock_date'] and d.get('synthesis_type')=='cs_oleato']
            if len(lots)!=1:raise ValueError('Lote de Cs-oleato ambiguo o ausente: '+cfg['stock_date'])
            if current and current.get('cs_oleate_batch_id') not in ('',None,lots[0]['id']):issues.append('El catálogo vincula otro lote; se conserva ese vínculo y se deja la cita de la tabla pendiente.')
            else:data['cs_oleate_batch_id']=lots[0]['id']
        heading=f"Tabla histórica, fila {cfg['row']} ({cfg['label']}):"
        data['conditions']=join_text((current or {}).get('conditions'),heading+'\n'+raw['Condiciones Experimentales'] if raw['Condiciones Experimentales'] else '')
        data['resources']=join_text((current or {}).get('resources'),'Condiciones del laboratorio / material declarado: '+raw['Condiciones del lab'] if raw['Condiciones del lab'] else '')
        data['custom']=join_text((current or {}).get('custom'),'Clima (texto original, unidades sin reinterpretar): '+raw['Clima (opcional)'] if raw['Clima (opcional)'] else '')
        data['observations']=join_text((current or {}).get('observations'),raw['Observaciones'])
        data['notes']=join_text((current or {}).get('notes'),'Fuente: tabla histórica proporcionada por el usuario; etiqueta original: '+raw['Label']+'. Las fechas de las caracterizaciones no se proporcionaron.')
        data['review']=' '.join(issues+(['Los archivos históricos y sus asociaciones conservan su estado de revisión previo.'] if current and current.get('legacy_key') else []))
        data['aliases']=list(dict.fromkeys([*(current or {}).get('aliases',[]),*([current['name']] if current and current['name']!=cfg['name'] else []),raw['Label']]))
        data['source_entries']=[*(current or {}).get('source_entries',[]),{'key':key,'source_path':source_rel,'source_sha256':digest,'row':cfg['row'],'raw':raw,'normalized':cfg,'issues':issues,'imported_at':now()}]
        if any(raw[k] for k in ('Absorción (nm)','Emision','FHWM','%PLQY')):data['reported_characterizations']=result
        action='updated' if current else 'created'
        if not current:current=store.create({k:v for k,v in data.items() if k not in ('source_entries','reported_characterizations','aliases')})
        d=dict(current);d.update(data)
        for seconds in cfg.get('aliquots_s',[]):
            sample_key=key+f':alicuota:{seconds}'
            if not any(x.get('source_key')==sample_key for x in d['samples']):
                d['samples'].append({'id':uid(),'name':f'Alícuota {seconds} s','kind':'Alícuota','parent':d['samples'][0]['id'],'date':cfg['date'],'conditions':f'Alícuota durante la reacción a {seconds} s, según la tabla. La fecha corresponde a la síntesis; no se asigna fecha de caracterización.','notes':'','reaction_elapsed_s':seconds,'source_key':sample_key})
        store.validate_text(d);store.validate_parameters(d['parameters']);store._save(d,'importar tabla histórica: fila '+str(cfg['row']))
        report['counts'][action]+=1
        report['rows'].append({'row':cfg['row'],'id':d['id'],'name':d['name'],'date':d['date'],'action':action,'parameters':params,'cs_oleate_batch_id':d.get('cs_oleate_batch_id'),'issues':issues,'folder':d['folder']})
    return report

def import_table(root,source,spec_path=DEFAULT_SPEC):
    root=Path(root).resolve();source=Path(source).resolve();load_rows(source,spec_path)
    with LibraryLease(root):
        store=Store(root);backup=store.backup()
        # Ejecutar la importación completa en un catálogo clonado antes de tocar los registros reales.
        with tempfile.TemporaryDirectory(prefix='tabla-preflight-') as tmp:
            stage_root=Path(tmp)
            with store.db() as src,closing(sqlite3.connect(stage_root/'catalogo.sqlite3')) as dst:src.backup(dst)
            stage=Store(stage_root);apply_table(stage,source,spec_path)
            if stage.export_errors:raise ValueError('Falló la exportación durante la comprobación previa: '+str(stage.export_errors))
        digest=sha(source);dest=root/'00_Fuentes'/f'tabla-sintesis-{digest[:12]}.tsv';dest.parent.mkdir(exist_ok=True)
        if dest.exists() and sha(dest)!=digest:raise ValueError('La copia de la fuente cambió; no se sobrescribió.')
        if not dest.exists():shutil.copy2(source,dest)
        if sha(dest)!=digest:raise ValueError('Falló la verificación de la fuente copiada.')
        report=apply_table(store,source,spec_path);report['backup']=str(backup);report['export_errors']=store.repair_exports()
        out=root/'00_Fuentes'/f'IMPORTACION-{digest[:12]}.json';atom(out,encode(report))
        lines=['# Actualización desde tabla histórica',f"Fuente: {dest.name}; SHA-256: {digest}",f"Respaldo: {backup}",f"Resultado: {report['counts']}",'','Se conservó cada fila original. Los resultados espectrales y PLQY son reportados, sin recalcular. No se reasignaron archivos de colecciones ambiguas.','']
        for row in report['rows']:
            lines += [f"## Fila {row['row']} — {row.get('name',row.get('date',''))}",f"Acción: {row['action']}"]
            if row.get('skip'):lines.append(row['skip'])
            if row.get('folder'):lines.append(f"[Ficha](../{row['folder']}/REGISTRO.md)")
            lines += ['- '+x for x in row.get('issues',[])]
        atom(out.with_suffix('.md'),'\n'.join(lines)+'\n')
        return report

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('source',type=Path);parser.add_argument('--root',type=Path,default=HERE.parent/'Biblioteca');parser.add_argument('--spec',type=Path,default=DEFAULT_SPEC);args=parser.parse_args()
    report=import_table(args.root,args.source,args.spec);print(encode({'counts':report['counts'],'backup':report['backup'],'export_errors':report['export_errors']}))

if __name__=='__main__':main()
