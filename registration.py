"""Registro atómico desde el lienzo: actividad, procedencia y plantilla reutilizable."""
import copy
import json
import re
from configuration import clean

ACTIVITIES = [('sintesis', 'Síntesis'), ('caracterizacion', 'Caracterización'),
              ('purificacion', 'Purificación'), ('preparacion_muestra', 'Preparación de muestra')]
TEMPLATE_FIELDS = ('compound', 'main_parameter', 'parameters', 'parameter_selection', 'extra_parameters',
                   'reagents', 'glassware', 'resources', 'conditions', 'notes', 'observations',
                   'synthesis_type', 'batch_volume_ml', 'kind', 'instrument', 'temperature',
                   'equipment_ids', 'laser_source', 'laser_power', 'laser_power_unit', 'laser_pulses', 'tracking_mode',
                   'excitation', 'solvent', 'antisolvent', 'ratio', 'wash', 'creates_sample')


def activity_types(store):
    with store.db() as db:
        custom = [row[0] for row in db.execute('SELECT name FROM activity_catalog ORDER BY name COLLATE NOCASE')]
    return [dict(id=k, label=v) for k, v in ACTIVITIES] + [dict(id='custom:'+v, label=v) for v in custom]


def normalize_draft(store, fields):
    if not isinstance(fields, dict):
        raise ValueError('Los parámetros de la actividad deben ser un objeto.')
    draft = {k: copy.deepcopy(v) for k, v in fields.items() if k in TEMPLATE_FIELDS or k in ('name', 'date')}
    store.validate_text(draft)
    if 'extra_parameters' in draft:
        import genealogy
        genealogy.normalize_fields(draft)
    store.normalize_reagents(draft)
    store.validate_parameters(draft.get('parameters', {}))
    store.validate_selection(draft)
    for key in ('kind', 'instrument'):
        if key in draft and not isinstance(draft[key], str):
            raise ValueError('Revisa el campo '+key+'.')
    for key in ('temperature', 'excitation'):
        if draft.get(key) not in ('', None):
            from spectra import number
            value = number(draft[key])
            if key == 'excitation' and value <= 0:
                raise ValueError('La excitación debe ser positiva.')
            draft[key] = value
    if 'creates_sample' in draft and not isinstance(draft['creates_sample'], bool):
        raise ValueError('Indica si se obtiene una nueva muestra.')
    from instruments import normalize
    normalize(store, draft)
    return draft


def commit_registration(store, db, registration):
    """Se ejecuta dentro de la misma transacción que records y audit."""
    from core import encode
    template = registration.get('template')
    if template:
        db.execute('INSERT INTO templates VALUES (?,?)', (template['id'], encode(template)))
        store.register_material_catalog(db, template)
    custom = registration.get('custom')
    if custom:
        db.execute('INSERT OR IGNORE INTO activity_catalog VALUES (?)', (custom,))
    db.execute('INSERT INTO registration_requests VALUES (?,?)',
               (registration['request_id'], encode(registration['result'])))


def register(store, payload):
    from core import uid, iso, now, slug, label_date
    if not isinstance(payload, dict):
        raise ValueError('Registro inválido.')
    request = payload.get('request_id', '')
    if not isinstance(request, str) or not re.fullmatch(r'[A-Za-z0-9_-]{12,100}', request):
        raise ValueError('La solicitud necesita un identificador de registro.')
    with store.lock:
        if payload.get('journal_id'):
            from journals import state as journal_state
            if journal_state(store)['active']!=payload['journal_id']:raise ValueError('La bitácora activa cambió. Recarga antes de registrar.')
        with store.db() as db:
            row = db.execute('SELECT data FROM registration_requests WHERE id=?', (request,)).fetchone()
        if row:
            result = json.loads(row[0])
            return dict(result, record=store.get(result['record_id']), repeated=True)
        category = payload.get('activity', '')
        if not isinstance(category,str):raise ValueError('Actividad inválida.')
        custom = ''
        if category.startswith('custom:'):
            custom = clean(category[7:], 'el tipo de actividad', 80)
        elif category == 'otro':
            custom = clean(payload.get('custom_kind'), 'el tipo de actividad', 80)
            category = 'custom:'+custom
        elif category not in dict(ACTIVITIES):
            raise ValueError('Selecciona una actividad válida.')
        mode = payload.get('mode')
        if mode not in ('new', 'template'):
            raise ValueError('Escoge nuevo o desde plantilla.')
        template_id = ''
        draft = {}
        if mode == 'template':
            template_id = payload.get('template_id')
            template = next((t for t in store.templates() if t['id'] == template_id and not t.get('archived')), None)
            if not template or template.get('activity_type', 'sintesis') != category:
                raise ValueError('La plantilla no corresponde a esta actividad o está archivada.')
            if payload.get('template_revision') is not None and payload['template_revision']!=template.get('_revision',0):
                raise ValueError('La plantilla cambió. Vuelve a seleccionarla antes de registrar.')
            draft = {k: copy.deepcopy(template[k]) for k in TEMPLATE_FIELDS if k in template}
            draft.pop('observations',None)
        fields = payload.get('fields', {})
        if not isinstance(fields, dict):
            raise ValueError('Parámetros de actividad inválidos.')
        draft.update(fields)
        draft = normalize_draft(store, draft)
        draft['date'] = iso(draft.get('date', ''))
        if not draft.get('name', '').strip():
            compound = slug(draft.get('compound') or 'Muestra')
            parameter = slug(draft.get('main_parameter') or draft.get('kind') or dict(ACTIVITIES).get(category, custom))
            draft['name'] = f"{compound}-{label_date(draft['date'])}-{parameter}"
        origin = payload.get('origin', {})
        if not isinstance(origin, dict):
            raise ValueError('Indica la procedencia de la muestra.')
        received = origin.get('mode') == 'as_received'
        if category != 'sintesis' and origin.get('mode') not in ('registered', 'as_received'):
            raise ValueError('Indica desde qué muestra proviene o selecciona As received.')
        origin_record = None
        source_sample = None
        source_event = None
        if origin.get('mode') == 'registered':
            origin_record = store.get(origin.get('record_id'))
            source_sample = next((s for s in origin_record['samples'] if s['id'] == origin.get('sample_id')), None)
            if not source_sample:
                raise ValueError('Selecciona la muestra de origen.')
            if origin.get('event_id'):
                source_event = next((e for e in origin_record['events'] if e['id'] == origin['event_id']), None)
                if not source_event:
                    raise ValueError('La actividad de origen no existe.')
                if source_sample['id'] not in (source_event.get('sample'), source_event.get('output_sample_id')):
                    raise ValueError('La actividad no corresponde a la muestra de origen.')
                if source_event.get('date') and draft['date'] < source_event['date']:
                    raise ValueError('La actividad no puede preceder a su origen.')
            if source_sample.get('date') and draft['date'] < source_sample['date']:
                raise ValueError('La actividad no puede preceder a la preparación de la muestra.')
        if received:
            if category=='sintesis':raise ValueError('Una síntesis nueva requiere origen independiente o un material registrado.')
            if not draft.get('compound','').strip():raise ValueError('Indica qué compuesto o material recibiste.')
            origin_note = clean(origin.get('note'), 'la nota de procedencia As received', 2000)
        elif origin.get('mode') not in ('registered', 'none', None, ''):
            raise ValueError('Procedencia inválida.')
        result_event = ''
        result_sample = ''
        if category == 'sintesis':
            data = dict(draft, category='sintesis')
            data.setdefault('synthesis_type', 'general')
            if origin_record:
                if origin_record.get('synthesis_type')=='cs_oleato' and data['synthesis_type'] in ('general','nanoparticulas'):
                    data['cs_oleate_batch_id']=origin_record['id']
                data['precursor_links'] = [dict(record_id=origin_record['id'], sample_id=source_sample['id'], event_id=(source_event or {}).get('id',''), role='Precursor / semilla')]
            if received:
                data.update(origin_mode='as_received', origin_note=origin_note)
            data['activity_type'] = category
            record = store.prepare_record(data)
            result_sample = record['samples'][0]['id']
        else:
            if received:
                root_name = clean(origin.get('name') or draft['name'], 'el nombre de la muestra recibida', 200)
                record = store.prepare_record(dict(name=root_name, date=draft['date'], category='sintesis', synthesis_type='precursor',
                    compound=draft.get('compound', ''), origin_mode='as_received', origin_note=origin_note,
                    supplier=origin.get('supplier', ''), notes=origin_note))
                source_sample = record['samples'][0]
                source_sample.update(name=root_name, kind='As received', origin_mode='as_received')
            else:
                record = origin_record
            kind = clean(draft.get('kind') or dict(ACTIVITIES).get(category, custom), 'la actividad / técnica')
            event = {k: copy.deepcopy(v) for k, v in draft.items() if k not in ('synthesis_type', 'batch_volume_ml')}
            event.update(id=uid(), created=now(), kind=kind, activity_type=category, sample=source_sample['id'], branch_mode='auto')
            if source_event and not source_event.get('output_sample_id'):
                from instruments import techniques
                if category == 'caracterizacion':
                    if techniques(kind) == techniques(source_event['kind']) and kind.casefold().strip() == source_event['kind'].casefold().strip():
                        event['parent_event_id'] = source_event['id']
                else:
                    event['parent_activity_id'] = source_event['id']
            if received:
                event.update(origin_mode='as_received', origin_note=origin_note)
            record['events'].append(event)
            result_event = event['id']
            result_sample = source_sample['id']
            if category in ('purificacion', 'preparacion_muestra') or draft.get('creates_sample'):
                sample = dict(id=uid(), name=draft['name'], kind=kind, date=draft['date'], parent=source_sample['id'],
                              origin_event_id=event['id'], notes=draft.get('observations') or draft.get('notes',''), conditions=draft.get('conditions',''))
                record['samples'].append(sample)
                event['output_sample_id'] = sample['id']
                result_sample = sample['id']
        new_template = None
        if mode == 'new':
            template_id = uid()
            new_template = {k: copy.deepcopy(draft[k]) for k in TEMPLATE_FIELDS if k in draft}
            new_template.update(id=template_id, name=draft['name'], activity_type=category, _revision=1)
        target = next((e for e in record['events'] if e['id'] == result_event), record)
        target['template_id'] = template_id
        target['template_revision'] = new_template['_revision'] if new_template else template.get('_revision',0)
        result = dict(record_id=record['id'], event_id=result_event, sample_id=result_sample, template_id=template_id, activity_type=category)
        registration = dict(request_id=request, template=new_template, custom=custom, result=result)
        saved = store._save(record, 'registrar desde lienzo', registration=registration)
        return dict(result, record=saved, repeated=False)
