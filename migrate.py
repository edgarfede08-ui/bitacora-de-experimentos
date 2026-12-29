"""Importación inicial idempotente, con copias verificadas y procedencia explícita."""
from pathlib import Path
import argparse
import csv
from core import Store, sha, encode, atom, HERE

# Las colecciones ambiguas se conservan juntas. No se infiere un experimento por cada fecha en un nombre.
MAPPING = {
'CsPbBr3-12ago26':('12ago','CsPbBr3-12ago26','2026-08-12','sintesis','Archivo histórico',''),
'CsPbBr3-20ago26-QuenchingR-5.5s':('20ago','CsPbBr3-20ago26-QuenchingR-5.5s','2026-08-20','sintesis','Archivo histórico',''),
'PLQY-CsPbBr3-20ago26-QuenchingR-5.5s':('20ago','CsPbBr3-20ago26-QuenchingR-5.5s','2026-08-20','sintesis','PLQY',''),
'CsPbBr3-24ago26-QuenchingR-585ms':('24ago','CsPbBr3-24ago26-QuenchingR-585ms','2026-08-24','sintesis','PLQY',''),
'PLQY-CsPbBr3-24ago26-26ago26-filtrado':('24ago','CsPbBr3-24ago26-QuenchingR-585ms','2026-08-24','sintesis','PLQY','2026-08-26'),
'PLQY-CsPbBr3-24ago-27ago26-filtrado-20scans-23msItime':('24ago','CsPbBr3-24ago26-QuenchingR-585ms','2026-08-24','sintesis','PLQY','2026-08-27'),
'PLQY-CsPbBr3-28ago26-420ms':('28ago','CsPbBr3-28ago26-420ms','2026-08-28','sintesis','PLQY',''),
'PLQY-RodaminB-21ago26-EtOH':('RB21','RodaminaB-21ago26-EtOH','2026-08-21','referencia','PLQY','2026-08-21'),
'PLQY-RodaminB-22jul26-a-21ago26':('RB22','RodaminaB-22jul26-a-21ago26','','referencia','PLQY',''),
'PLQY-CsPbBr3-TMS-23jul26-a-21ago26':('TMS','CsPbBr3-TMS-23jul26 (por confirmar)','2026-07-23','sintesis','PLQY',''),
'XPS CsPbBr3-TMS-23jul26':('TMS','CsPbBr3-TMS-23jul26 (por confirmar)','2026-07-23','sintesis','XPS',''),
}
REVIEW = {
'24ago':'La carpeta dice 585ms; Bitacora-V2.nb dice 5.85s. No se rellenó el tiempo numérico. Confirmar el valor real y los vínculos del 26/27 de agosto.',
'28ago':'La carpeta dice 420ms; Bitacora-V2.nb dice 4.2s. La fecha de síntesis se dedujo del nombre y está por confirmar.',
'TMS':'La carpeta principal dice 23jul26, pero hay archivos internos con 22jul26 y varias muestras XPS (referencia y tratamientos). Se conservan en un registro provisional; confirmar síntesis y separar derivados antes de comparar.',
'RB22':'El nombre contiene preparación y seguimiento (22jul a 21ago); no se asignó fecha de preparación ni de medición.',
}

def migrate(root=HERE.parent):
    root=Path(root).resolve();store=Store(root/'Biblioteca')
    manifest=store.root/'MIGRACION.json'
    if manifest.exists():
        print('La importación inicial ya existe. No se duplicaron archivos.');return
    sources=sorted(p for p in root.rglob('*') if p.is_file() and p.relative_to(root).parts[0] not in ('Organizador','Biblioteca') and not p.relative_to(root).parts[0].startswith('.') and p.name not in ('Abrir organizador.sh','LEEME-ORGANIZADOR.md'))
    inventory=[{'original':str(p.relative_to(root)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sources]
    atom(store.root/'INVENTARIO_ORIGINAL.json',encode(inventory))
    experiments={}
    for d in store.all():
        if d.get('legacy_key'):experiments[d['legacy_key']]=d['id']
    event_cache={};rows=[]
    for p,source in zip(sources,inventory):
        rel=p.relative_to(root);top=rel.parts[0]
        if top in MAPPING:key,name,dt,category,kind,event_date=MAPPING[top]
        else:
            key='archivo:'+top if len(rel.parts)>1 else 'notebooks-raiz'
            name=top if len(rel.parts)>1 else 'Bitácoras y datos globales originales'
            dt='';category='archivo';kind='Archivo histórico';event_date=''
        if key not in experiments:
            d=store.create({'name':name,'date':dt,'category':category,'compound':'Rodamina B' if category=='referencia' else 'CsPbBr3','status':'Por revisar','legacy_key':key,'review':REVIEW.get(key,'Registro histórico importado a partir de la ruta. Confirmar condiciones, fecha real y muestra medida. No se asumieron cantidades ni parámetros.'),'notes':'Importación conservadora. Originales preservados en sus rutas anteriores. Los nombres heredados no sustituyen la ficha experimental.','resources':'','parameters':{}})
            experiments[key]=d['id']
        id=experiments[key];d=store.get(id)
        # Reejecución parcial: reutilizar archivo de origen ya copiado.
        found=next((f for f in d['files'] if f['original']==source['original'] and f['sha256']==source['sha256']),None)
        if found:f=found
        else:
            group=top
            if key=='TMS' and kind=='XPS' and len(rel.parts)>2:group=top+'/'+rel.parts[1]
            cache_key=(id,group)
            if cache_key not in event_cache:
                existing=next((e for e in d['events'] if e.get('legacy_group')==group),None)
                if existing:event_cache[cache_key]=existing['id']
                else:
                    event_sample=d['samples'][0]['id']
                    if key=='TMS' and kind=='XPS' and len(rel.parts)>2:
                        s={'id':__import__('uuid').uuid4().hex[:12],'name':rel.parts[1]+' (origen por confirmar)','kind':'Muestra XPS histórica','parent':d['samples'][0]['id'],'date':'','notes':'El nombre del subdirectorio distingue la muestra; la preparación y genealogía requieren confirmación.','conditions':''}
                        d['samples'].append(s);store._save(d,'importar muestra histórica');event_sample=s['id']
                    event={'kind':kind,'date':event_date,'sample':event_sample,'legacy':True,'legacy_group':group,'notes':'Origen: '+group+'\nFecha de medición '+('inferida del nombre; confirmar.' if event_date else 'no determinada; no se usó la fecha de modificación del archivo.'),'conditions':''}
                    out=store.event(id,event);event_cache[cache_key]=out['events'][-1]['id']
            f=store.file(id,event_cache[cache_key],p.name,source=p,original=source['original'])
        target=store.filepath(id,f['id'])
        if sha(target)!=source['sha256'] or sha(p)!=source['sha256']:raise RuntimeError('Fallo de integridad: '+str(p))
        rows.append({**source,'experiment_id':id,'file_id':f['id'],'organized':str(target.relative_to(root))})
    atom(manifest,encode({'schema':1,'policy':'Copias verificadas; originales sin mover ni modificar; inferencias por revisar.','files':rows,'count':len(rows),'bytes':sum(x['bytes'] for x in rows)}))
    with (store.root/'MIGRACION.csv').open('w',newline='',encoding='utf-8-sig') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    store.backup()
    print(f'Copiados y verificados: {len(rows)} archivos, {len(experiments)} registros, {sum(x["bytes"] for x in rows):,} bytes.')
if __name__=='__main__':migrate()
