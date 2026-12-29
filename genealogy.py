"""Relaciones entre materiales y secuencias de medición, sin reescribir históricos."""
import math
from configuration import clean, unit


def parents(d):
    result=[x['record_id'] for x in d.get('precursor_links',[])]
    if d.get('cs_oleate_batch_id') and d['cs_oleate_batch_id'] not in result:result.append(d['cs_oleate_batch_id'])
    return result


def normalize_fields(d):
    if d.get('origin_mode') not in (None,'','as_received','registered','independent'):raise ValueError('Procedencia inválida.')
    if d.get('origin_mode')=='as_received' and not str(d.get('origin_note','')).strip():raise ValueError('As received requiere una nota de procedencia.')
    for field in ('extra_parameters','precursor_links'):
        if field not in d:continue
        rows=d[field]
        if not isinstance(rows,list):raise ValueError('Lista inválida: '+field)
        result=[]
        for row in rows:
            if not isinstance(row,dict):raise ValueError('Fila inválida: '+field)
            if field=='extra_parameters':
                name=clean(row.get('name'),'el parámetro')
                value=row.get('value','')
                if not isinstance(value,(str,int,float)) or isinstance(value,bool) or isinstance(value,float) and not math.isfinite(value):raise ValueError('Valor de parámetro inválido.')
                result.append(dict(name=name,value=value,unit=unit(row['unit']) if row.get('unit') else '',section=clean(row.get('section','Experimental'),'la sección')))
            else:
                ident=clean(row.get('record_id'),'el precursor')
                quantity=row.get('quantity')
                if quantity not in ('',None):
                    if isinstance(quantity,bool):raise ValueError('Cantidad de precursor inválida.')
                    try:quantity=float(quantity)
                    except (ValueError,TypeError):raise ValueError('Cantidad de precursor inválida.') from None
                    if not math.isfinite(quantity) or quantity<=0:raise ValueError('Cantidad de precursor inválida.')
                else:quantity=None
                result.append(dict(record_id=ident,sample_id=str(row.get('sample_id','')),event_id=str(row.get('event_id','')),role=clean(row.get('role') or 'Precursor / semilla','el papel'),quantity=quantity,unit=unit(row['unit']) if row.get('unit') else ''))
        d[field]=result
    for k in ('material_class','supplier','storage','lot','origin_note'):
        if k in d and (not isinstance(d[k],str) or len(d[k])>2000):raise ValueError('Campo de material inválido: '+k)


def validate(records):
    by_id={d['id']:d for d in records}
    for d in records:
        for link in d.get('precursor_links',[]):
            p=by_id.get(link['record_id'])
            if not p:raise ValueError('El precursor seleccionado no existe.')
            if p['id']==d['id']:raise ValueError('Un material no puede ser su propio precursor.')
            sample=next((s for s in p['samples'] if s['id']==link.get('sample_id')),None)
            event=next((e for e in p['events'] if e['id']==link.get('event_id')),None)
            if link.get('sample_id') and not sample:raise ValueError('La muestra del precursor no existe.')
            if link.get('event_id') and not event:raise ValueError('El seguimiento de origen no existe.')
            if event and sample and event.get('sample')!=sample['id']:raise ValueError('El seguimiento no pertenece a la muestra del precursor.')
            start=(event or sample or p).get('date')
            if start and d.get('date') and d['date']<start:raise ValueError('La síntesis no puede preceder a su precursor o actividad de origen.')
        samples={s['id']:s for s in d['samples']};events={e['id']:e for e in d['events']}
        for sample in d['samples']:
            if sample.get('origin_event_id'):
                source=events.get(sample['origin_event_id'])
                if not source or source.get('sample')!=sample.get('parent') or source.get('output_sample_id')!=sample['id']:
                    raise ValueError('La muestra no coincide con su actividad de preparación.')
                if sample.get('date') and source.get('date') and sample['date']<source['date']:raise ValueError('La muestra no puede preceder a la actividad que la obtuvo.')
        # Una fecha de raíz no debe dejar mediciones o muestras anteriores a ella.
        for e in d['events']:
            sample=next((s for s in d['samples'] if s['id']==e.get('sample')),None)
            if sample and sample.get('date') and e.get('date') and e['date']<sample['date']:raise ValueError('La medición no puede preceder a la muestra.')
        event_parents(d)  # comprueba también los enlaces explícitos
    visited=set();active=set()
    def visit(ident):
        if ident in active:raise ValueError('La relación de precursores produciría un ciclo.')
        if ident in visited:return
        active.add(ident)
        for parent in parents(by_id[ident]):
            if parent not in by_id:raise ValueError('Falta un precursor registrado.')
            visit(parent)
        active.remove(ident);visited.add(ident)
    for ident in by_id:visit(ident)


def event_parents(d):
    """Automático: técnica + muestra, por fecha; explícito: vínculo comprobado."""
    events=d['events'];by_id={e['id']:e for e in events};result={};last={};positions={e['id']:i for i,e in enumerate(events)}
    for e in sorted(events,key=lambda e:(e.get('date') or '9999',e.get('created',''),positions[e['id']])):
        branch=(e.get('sample'),e['kind'].casefold().strip())
        activity=e.get('parent_activity_id')
        explicit=e.get('parent_event_id')
        if activity:
            p=by_id.get(activity)
            if not p or p['id']==e['id']:raise ValueError('Actividad de origen inválida.')
            if e.get('sample') not in (p.get('sample'),p.get('output_sample_id')):raise ValueError('La actividad de origen corresponde a otra muestra.')
            if p.get('date') and e.get('date') and p['date']>e['date']:raise ValueError('La actividad no puede preceder a su origen.')
            result[e['id']]=activity
        elif explicit:
            p=by_id.get(explicit)
            if not p or p['id']==e['id']:raise ValueError('Seguimiento anterior inválido.')
            if p.get('sample')!=e.get('sample') or p['kind'].casefold().strip()!=branch[1]:raise ValueError('La continuación debe corresponder a la misma técnica y muestra.')
            if p.get('date') and e.get('date') and p['date']>e['date']:raise ValueError('La continuación no puede preceder a su medición anterior.')
            result[e['id']]=explicit
        elif e.get('branch_mode')=='new' or not e.get('date'):result[e['id']]=None
        else:result[e['id']]=last.get(branch)
        if e.get('date'):last[branch]=e['id']
    for ident in result:
        seen=set();current=ident
        while current:
            if current in seen:raise ValueError('Hay un ciclo de seguimientos.')
            seen.add(current);current=result.get(current)
    return result
