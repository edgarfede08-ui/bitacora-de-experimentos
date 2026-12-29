"""Configuración y catálogos locales, compartidos por la GUI y las exportaciones."""
import json
import math
import re
import unicodedata

UNITS=['g','mg','L','mL','µL','mol','mmol']
REAGENTS=['Cs2CO3','PbBr2','PbI2','ODE','OA','OAm','DPP','Hexano','Tolueno','Acetona','Etil acetato']
MATERIAL_KEYS={'PbBr2':('PbBr2_mg','mg'),'PbI2':('PbI2_mg','mg'),'Cs2CO3':('Cs2CO3_mg','mg'),'ODE':('ODE_mL','mL'),'OA':('OA_mL','mL'),'OAm':('OAm_mL','mL')}

def key(value):return unicodedata.normalize('NFKC',value).strip().casefold()
def clean(value,label,limit=120):
    if not isinstance(value,str) or not value.strip() or len(value.strip())>limit or any(ord(c)<32 for c in value):raise ValueError('Revisa '+label+'.')
    return value.strip()
def unit(value):
    value=clean(value,'la unidad',32).replace('μ','µ')
    return value

def default_configuration():
    from core import PARAMETERS
    defs=[]
    for ident,label in PARAMETERS.items():
        match=re.search(r'\(([^()]*)\)$',label)
        defs.append({'key':ident,'label':label,'unit':match.group(1) if match else 'RPM' if 'rpm' in ident else '', 'enabled':True,'signed':ident.endswith('_C'),'builtin':True})
    colors=['#1d5637','#6ca478','#36754d','#acd0a8','#547b52','#83b49a','#315f4c']
    plots={}
    for kind,y in [('uv','Absorbancia (adimensional)'),('pl','Intensidad PL (u. a.)'),('qy','PL integrada (señal·nm)')]:
        plots[kind]={'title':'','x_label':'Absorbancia en λexc' if kind=='qy' else 'Longitud de onda (nm)','y_label':y,'colors':list(colors),'background':'#ffffff','line_width':2,'font_size':13,'legend':True}
    return {'_revision':0,'parameter_definitions':defs,'reagents':list(REAGENTS),'units':list(UNITS),'plot_styles':plots,'series_styles':{}}

class ConfigurationMixin:
    def ensure_configuration(self,db):
        db.execute('CREATE TABLE IF NOT EXISTS configuration(id TEXT PRIMARY KEY,data TEXT NOT NULL)')
        if not db.execute('SELECT 1 FROM configuration WHERE id=?',('main',)).fetchone():
            db.execute('INSERT INTO configuration VALUES (?,?)',('main',json.dumps(default_configuration(),ensure_ascii=False)))
    def configuration(self):
        with self.db() as db:return json.loads(db.execute('SELECT data FROM configuration WHERE id=?',('main',)).fetchone()[0])
    def parameter_labels(self):return {d['key']:d['label'] if d.get('builtin') or not d['unit'] else d['label']+' ('+d['unit']+')' for d in self.configuration()['parameter_definitions']}
    def save_configuration(self,data):
        from core import encode,now
        with self.lock,self.db() as db:
            db.execute('BEGIN IMMEDIATE');old=json.loads(db.execute('SELECT data FROM configuration WHERE id=?',('main',)).fetchone()[0])
            if data.get('_revision')!=old['_revision']:raise ValueError('La configuración cambió. Recárgala antes de guardar.')
            cfg={**old,**{k:v for k,v in data.items() if k in ('parameter_definitions','reagents','units','plot_styles','series_styles')}}
            for field in ('reagents','units'):
                if not isinstance(cfg[field],list):raise ValueError('Catálogo inválido: '+field)
                merged=[]
                # Las opciones utilizadas no desaparecen de experimentos o montajes históricos.
                for value in [*old[field],*cfg[field]]:
                    value=unit(value) if field=='units' else clean(value,'el reactivo')
                    if key(value) not in {key(x) for x in merged}:merged.append(value)
                cfg[field]=merged
            defs=cfg['parameter_definitions'];seen=set();olddefs={d['key']:d for d in old['parameter_definitions']}
            if not isinstance(defs,list):raise ValueError('Parámetros inválidos.')
            for d in defs:
                if not isinstance(d,dict) or not isinstance(d.get('key'),str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',d['key']) or d['key'] in seen:raise ValueError('Identificador de parámetro inválido o repetido.')
                seen.add(d['key']);d['label']=clean(d.get('label'),'el nombre del parámetro');d['unit']=unit(d['unit']) if d.get('unit') else ''
                if not isinstance(d.get('enabled'),bool) or not isinstance(d.get('signed'),bool):raise ValueError('Estado de parámetro inválido.')
                previous=olddefs.get(d['key']);d['builtin']=bool(previous and previous.get('builtin'))
                if previous and previous['unit']!=d['unit']:
                    records=[json.loads(r[0]) for r in db.execute('SELECT data FROM records UNION ALL SELECT data FROM templates')]
                    if previous.get('builtin') or any(d['key'] in x.get('parameters',{}) for x in records):raise ValueError('No cambies la unidad de un parámetro existente con datos. Crea otro parámetro para esa unidad.')
                if previous and previous.get('signed') and not d['signed']:
                    values=[json.loads(r[0]).get('parameters',{}).get(d['key']) for r in db.execute('SELECT data FROM records UNION ALL SELECT data FROM templates')]
                    if any(v not in ('',None) and float(v)<0 for v in values):raise ValueError('Hay valores negativos registrados para este parámetro. Conserva su rango o crea otra definición.')
                if d['unit'] and key(d['unit']) not in {key(x) for x in cfg['units']}:cfg['units'].append(d['unit'])
            if not set(olddefs).issubset(seen):raise ValueError('Para retirar un parámetro desactívalo; no elimines su definición histórica.')
            if not isinstance(cfg['plot_styles'],dict) or set(cfg['plot_styles'])!={'uv','pl','qy'}:raise ValueError('Define los estilos UV-Vis, PL y PLQY.')
            for style in cfg['plot_styles'].values():
                if not isinstance(style,dict):raise ValueError('Estilo de gráfica inválido.')
                for name in ('title','x_label','y_label'):
                    if not isinstance(style.get(name),str) or len(style[name])>200:raise ValueError('Etiqueta de gráfica inválida.')
                if not isinstance(style.get('colors'),list) or not 1<=len(style['colors'])<=20:raise ValueError('Define de 1 a 20 colores.')
                if any(not isinstance(c,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',c) for c in [*style['colors'],style.get('background')]):raise ValueError('Usa colores hexadecimales como #24664e.')
                for field,lo,hi in [('line_width',.5,10),('font_size',8,28)]:
                    value=style.get(field)
                    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not lo<=value<=hi:raise ValueError('Tamaño de gráfica fuera de rango: '+field)
                if not isinstance(style.get('legend'),bool):raise ValueError('Estado de leyenda inválido.')
            series=cfg.get('series_styles',{})
            if not isinstance(series,dict) or len(series)>2000:raise ValueError('Preferencias de series inválidas.')
            for ident,style in series.items():
                if not isinstance(ident,str) or len(ident)>200 or not isinstance(style,dict) or not isinstance(style.get('label'),str) or len(style['label'])>200 or not isinstance(style.get('color'),str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',style['color']):raise ValueError('Nombre o color de serie inválido.')
            cfg['_revision']=old['_revision']+1
            db.execute('UPDATE configuration SET data=? WHERE id=?',(encode(cfg),'main'))
            db.execute('INSERT INTO audit(time,record_id,action,data) VALUES (?,?,?,?)',(now(),'configuration','editar configuración',encode(cfg)))
        self.export_configuration()
        return cfg
    def export_configuration(self):
        from core import atom,encode
        path=self.root/'00_Metodos'/'configuracion.json'
        if path.parent.exists():atom(path,encode(self.configuration()))
    def material_rows(self,d):
        if 'reagents' in d:return d['reagents']
        return [{'name':name,'quantity':d.get('parameters',{}).get(ident),'unit':units,'lot':'','notes':''} for name,(ident,units) in MATERIAL_KEYS.items() if d.get('parameters',{}).get(ident) not in ('',None)]
    def normalize_reagents(self,d):
        if 'reagents' not in d:return
        cfg=self.configuration();catalog={key(x):x for x in cfg['reagents']};unit_catalog={key(x):x for x in cfg['units']};rows=d['reagents']
        if not isinstance(rows,list) or len(rows)>200:raise ValueError('Lista de reactivos inválida.')
        normalized=[];groups={}
        for row in rows:
            if not isinstance(row,dict):raise ValueError('Reactivo inválido.')
            name=clean(row.get('name'),'el nombre del reactivo');name=catalog.get(key(name),name);units=unit(row.get('unit'));units=unit_catalog.get(key(units),units)
            q=row.get('quantity')
            if q not in ('',None):
                if isinstance(q,bool):raise ValueError('Cantidad de reactivo inválida.')
                try:q=float(q)
                except (TypeError,ValueError):raise ValueError('Cantidad de reactivo inválida.') from None
                if not math.isfinite(q) or q<=0:raise ValueError('Las cantidades deben ser positivas; déjalas vacías si no se conocen.')
            else:q=None
            lot=row.get('lot','');notes=row.get('notes','')
            if not isinstance(lot,str) or not isinstance(notes,str) or len(lot)>200 or len(notes)>2000:raise ValueError('Lote o notas de reactivo inválidos.')
            normalized.append({'name':name,'quantity':q,'unit':units,'lot':lot,'notes':notes});groups.setdefault(key(name),[]).append(normalized[-1])
        d['reagents']=normalized;p=d.setdefault('parameters',{})
        if not isinstance(p,dict):raise ValueError('Los parámetros deben ser un objeto.')
        for name,(ident,target) in MATERIAL_KEYS.items():
            p.pop(ident,None);entries=groups.get(key(name),[])
            factors={'mg':1,'g':1000,'µg':.001} if target=='mg' else {'mL':1,'L':1000,'µL':.001}
            if entries and all(x['quantity'] is not None and x['unit'] in factors for x in entries):
                try:value=math.fsum(x['quantity']*factors[x['unit']] for x in entries)
                except OverflowError:raise ValueError('La cantidad del reactivo excede el rango numérico.') from None
                if not math.isfinite(value):raise ValueError('La cantidad del reactivo excede el rango numérico.')
                p[ident]=value
        cs=groups.get(key('Cs-oleato'),[])
        if cs and len(cs)==1 and cs[0]['quantity'] is not None and cs[0]['unit'] in {'L','mL','µL'}:
            consumed=cs[0]['quantity']*{'L':1000,'mL':1,'µL':.001}[cs[0]['unit']]
            if p.get('volumen_Cs_mL') not in ('',None) and not math.isclose(float(p['volumen_Cs_mL']),consumed,rel_tol=1e-9):raise ValueError('El volumen de Cs-oleato en reactivos no coincide con el volumen tomado del lote.')
            p['volumen_Cs_mL']=consumed
    def register_material_catalog(self,db,d):
        from core import encode
        cfg=json.loads(db.execute('SELECT data FROM configuration WHERE id=?',('main',)).fetchone()[0]);changed=False
        for row in d.get('reagents',[]):
            for field,value in [('reagents',row['name']),('units',row['unit'])]:
                if key(value) not in {key(x) for x in cfg[field]}:cfg[field].append(value);changed=True
        for row in [*d.get('extra_parameters',[]),*d.get('precursor_links',[])]:
            value=row.get('unit')
            if value and key(value) not in {key(x) for x in cfg['units']}:cfg['units'].append(value);changed=True
        if changed:
            cfg['_revision']+=1;db.execute('UPDATE configuration SET data=? WHERE id=?',(encode(cfg),'main'))
