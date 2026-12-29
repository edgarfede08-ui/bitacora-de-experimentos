'use strict';

const measurementKinds = ['UV-Vis', 'PL', 'PLQY', 'TEM + SAED', 'TEM', 'SAED', 'FTIR', 'SEM', 'EDS', 'XPS'];
function availableMeasurementKinds() {return [...new Set([...measurementKinds,...(state.experiments || []).flatMap(r=>r.events.filter(e=>e.activity_type==='caracterizacion').map(e=>e.kind))])];}
function measurementTechniques(kind) {
  const value = String(kind).toUpperCase().replace(/[ -]/g, '');
  if (value.includes('PLQY') || value.includes('UV') && value.includes('PL')) return ['UV-Vis','PL'];
  if (value.includes('TEM') && value.includes('SAED')) return ['TEM','SAED'];
  return ['SAED','TEM','SEM','EDS','FTIR','XPS','PL'].find(k=>value.includes(k)) ? [['SAED','TEM','SEM','EDS','FTIR','XPS','PL'].find(k=>value.includes(k))] : value.includes('UV') ? ['UV-Vis'] : [kind];
}
function measurementEquipmentHTML(d = {}) {
  return `<section class="wide" id="measurementEquipment"><h3>Equipos y condiciones de medición</h3><p>Selecciona los equipos realmente utilizados. PLQY y TEM + SAED admiten un conjunto de equipos.</p><div id="measurementEquipmentChoices" class="grid"></div><div class="row"><button type="button" id="registerMeasurementEquipment">Registrar otro equipo</button></div><div class="grid">${input('instrument','Equipo adicional / texto histórico',d.instrument || '')}${input('temperature','Temperatura (°C)',d.temperature ?? '', 'number','step="any"')}${input('excitation','Excitación (nm)',d.excitation ?? '', 'number','step="any" min="0.000001"')}</div><details id="measurementLaser"><summary>Fuente de excitación, potencia y pulsos (opcionales)</summary><div class="grid">${input('laser_source','Fuente / láser',d.laser_source || '')}${input('laser_power','Potencia',d.laser_power ?? '', 'number','step="any" min="0.000001"')}<label>Unidad de potencia<select name="laser_power_unit">${opts(['mW','W','µW','mW/cm²','W/cm²'].map(x=>[x,x]),d.laser_power_unit || 'mW')}</select></label>${input('laser_pulses','Pulsos / régimen / frecuencia',d.laser_pulses || '', 'text','placeholder="Continuo, 100 fs a 80 MHz…"')}</div></details></section>`;
}
function bindMeasurementEquipment(d = {}) {
  const retained = new Set(d.equipment_ids || []);
  const field = $('[name=kind]');
  const paint = () => {
    const kinds = measurementTechniques(field?.value || '');
    const rows = (state.equipment || []).filter(e=>!e.techniques?.length || e.techniques.some(k=>kinds.includes(k)));
    $('#measurementEquipmentChoices').innerHTML = rows.length ? rows.map(e=>`<label class="check"><input type="checkbox" name="equipment_ids" value="${esc(e.id)}" ${retained.has(e.id)?'checked':''}>${esc(e.name)}${e.techniques?.length ? ' · '+esc(e.techniques.join(' / ')):''}</label>`).join('') : '<p>Sin equipos registrados para esta técnica; puedes añadir uno.</p>';
    $('#measurementLaser').hidden = !kinds.includes('PL');
    $('#measurementLaser').querySelectorAll('input,select').forEach(el=>el.disabled=!kinds.includes('PL'));
    $('#measurementEquipmentChoices').onchange = () => {
      for (const e of rows) retained.delete(e.id);
      $$('[name=equipment_ids]:checked').forEach(x=>retained.add(x.value));
    };
  };
  field?.addEventListener('input', paint);field?.addEventListener('change',paint);
  $('#registerMeasurementEquipment').onclick = async () => {
    const name = window.prompt('Nombre del equipo y fabricante:');
    if (!name?.trim()) return;
    try {
      const eq = await api('equipment',{name:name.trim(),techniques:measurementTechniques(field.value)});
      state.equipment = [...(state.equipment || []).filter(e=>e.id!==eq.id),eq];retained.add(eq.id);paint();
    } catch(e) {error(e);}
  };
  paint();
}

function openAddActivity(activity = 'sintesis', context = {}) {
  if (!allowNavigation()) return;
  let choice;
  modal(`<h2>Añadir al mapa</h2><div class="grid"><label>Actividad<select name="activity" id="addActivityType">${opts([...(state.activity_types || []).map(a => [a.id, a.label]), ['otro', 'Otro…']], activity)}</select></label><label id="customActivityLabel" ${activity !== 'otro' ? 'hidden' : ''}>¿Qué actividad?<input name="custom_kind" placeholder="Ej. Secado, intercambio de ligandos…"></label></div><div class="add-source-choice"><label><input type="radio" name="mode" value="template"> Desde una plantilla</label><label><input type="radio" name="mode" value="new" checked> Añadir nuevo</label></div><label id="activityTemplateLabel" hidden>Plantilla<select name="template_id" id="activityTemplate"></select></label><p id="templateHint" class="notice">El registro nuevo se guardará también como plantilla con el nombre de la muestra.</p>`, f => {
    choice = {
      activity: f.get('activity'),
      custom_kind: f.get('custom_kind'),
      mode: f.get('mode'),
      template_id: f.get('template_id')
    };
    if (choice.mode === 'template' && !choice.template_id) throw Error('Selecciona una plantilla.');
    if (choice.activity === 'otro' && !choice.custom_kind.trim()) throw Error('Indica el nombre de la actividad.');
  }, 'Continuar', false, () => activityParametersForm(choice, context));
  const update = () => {
    const type = $('#addActivityType').value,
      isTemplate = $('[name=mode]:checked').value === 'template';
    $('#customActivityLabel').hidden = type !== 'otro';
    $('[name=custom_kind]').required = type === 'otro';
    $('#activityTemplateLabel').hidden = !isTemplate;
    const templates = state.templates.filter(t => !t.archived && (t.activity_type || 'sintesis') === type);
    $('#activityTemplate').innerHTML = '<option value="">Seleccionar…</option>' + opts(templates.map(t => [t.id, t.name]));
    $('#templateHint').textContent = isTemplate ? templates.length ? 'Se copiarán parámetros y recursos. Confirma la fecha y la procedencia de esta muestra.' : 'Todavía no hay plantillas para esta actividad. Escoge Añadir nuevo.' : 'El registro nuevo se guardará también como plantilla con el nombre de la muestra.';
  };
  $('#addActivityType').onchange = update;
  $$('[name=mode]').forEach(r => r.onchange = update);
  update();
}
function activityParametersForm(choice, context) {
  const t = choice.mode === 'template' ? state.templates.find(t => t.id === choice.template_id) : {};
  const d = t || {},
    activity = choice.activity,
    synthesis = activity === 'sintesis';
  const source = state.experiments.find(r => r.id === context.record_id),
    kind = d.kind || context.kind || (activity === 'caracterizacion' ? 'UV-Vis' : activity === 'purificacion' ? 'Purificación / lavado' : activity === 'preparacion_muestra' ? 'Preparación de muestra' : choice.custom_kind || activity.replace('custom:', ''));
  const requestId = window.crypto?.randomUUID?.() || Date.now() + '-' + Math.random().toString(36).slice(2);
  const originMode = source ? 'registered' : synthesis ? 'none' : state.experiments.length ? 'registered' : 'as_received';
  let saved;
  const activityName = (state.activity_types || []).find(a => a.id === activity)?.label || choice.custom_kind || activity.replace('custom:', '');
  modal(`<h2>${esc(activityName)} · ${choice.mode === 'template' ? 'desde plantilla' : 'nuevo'}</h2><p class="notice">${choice.mode === 'template' ? 'Plantilla: ' + esc(d.name) : 'Se guardará una plantilla con este nombre de muestra.'}</p><div class="grid">
 ${input('name', 'Nombre de la muestra / etiqueta', '', 'text', 'required id="registrationName"')}${input('date', 'Fecha de la actividad', context.date || today(), 'date', 'required')}${input('compound', 'Compuesto / material', d.compound || context.compound || source?.compound || '', 'text', 'placeholder="CsPbBr3, material recibido…"')}${synthesis ? `<label>Tipo de síntesis<select name="synthesis_type">${opts(recordTypes, d.synthesis_type || context.synthesis_type || 'general')}</select></label>${input('main_parameter', 'Parámetro principal de la etiqueta', d.main_parameter || '', 'text', 'placeholder="5s-QuenchingRapido"')}` : `${activity === 'caracterizacion' ? `<label>Tipo de caracterización<select id="measurementTechnique">${opts([...availableMeasurementKinds().map(k=>[k,k]),['Otro','Otro…']],availableMeasurementKinds().includes(kind)?kind:'Otro')}</select></label>` : ''}<label>Técnica / proceso<input name="kind" value="${esc(kind)}" list="registrationKinds" required><datalist id="registrationKinds">${[...new Set([...measurementKinds,...state.kinds])].map(k => `<option value="${esc(k)}">`).join('')}</datalist></label>`}
 <label>Procedencia<select name="origin_mode" id="registrationOrigin">${synthesis ? '<option value="none">Síntesis independiente</option>' : ''}${opts([['registered', 'Desde una síntesis / muestra registrada'], ...(!synthesis ? [['as_received', 'As received']] : [])], originMode)}</select></label>
 <section class="wide origin-registered"><div class="grid"><label>Síntesis / material de origen<select name="source_record" id="registrationRecord"><option value="">Seleccionar…</option>${opts([...journalRecords()].sort((a, b) => b.date.localeCompare(a.date)).map(r => [r.id, r.name]), source?.id)}</select></label><label>Muestra de origen<select name="source_sample" id="registrationSample"></select></label><label class="wide">Continuar después de una actividad (opcional)<select name="source_event" id="registrationEvent"></select></label></div></section>
 <section class="wide origin-received"><p class="notice"><strong>As received:</strong> muestra de una empresa, por ejemplo Sigma Aldrich, o material que no necesita declarar una síntesis previa.</p><div class="grid">${input('received_name', 'Nombre del material recibido', '')}${input('supplier', 'Empresa / procedencia', '', 'text', 'placeholder="Sigma Aldrich, colaborador, material comercial…"')}${text('origin_note', 'Nota de procedencia', '', 'class="wide"')}</div></section>
 <section class="wide registration-stock" hidden>${input('batch_volume_ml', 'Volumen final del Cs-oleato (mL)', d.batch_volume_ml ?? 20, 'number', 'step="any" min="0.000001"')}</section>
 ${activity === 'caracterizacion' ? `<label class="wide">Registro<select name="tracking_mode">${opts([['single','Caracterización en esta fecha'],['time_series','Seguimiento temporal · repetir la caracterización de esta muestra']],context.event_id ? 'time_series' : d.tracking_mode || 'single')}</select></label><p class="notice wide">Cada fecha es una adquisición nueva, con sus propios datos y equipos. La misma técnica continúa su rama temporal; cambiar de técnica abre otra rama de la muestra.</p>` : ''}
 ${text('observations', 'Observación principal · disponible en el botón Nota', '', 'class="wide" placeholder="Estado, resultado o cambio principal…"')}
 <details class="wide registration-parameters" ${choice.mode === 'template' ? 'open' : ''}><summary>Parámetros experimentales</summary><div class="grid three" id="registrationParameters">${parameterFields(d.parameters, d.parameter_selection, true)}</div></details>
 ${extraEditor(d.extra_parameters || [])}
 <details class="wide" ${d.reagents?.length ? 'open' : ''}><summary>Reactivos y recursos</summary>${materialsEditor(d.material_rows || d.reagents || [])}<div class="grid">${text('glassware', 'Cristalería / material', d.glassware)}${text('resources', 'Otros recursos', d.resources)}</div></details>
 ${text('conditions', 'Condiciones / procedimiento', d.conditions, 'class="wide"')}
 ${!synthesis ? measurementEquipmentHTML(d) : ''}
 ${activity.startsWith('custom:') || activity === 'otro' ? '<label class="check wide"><input name="creates_sample" type="checkbox">Este proceso produce una muestra nueva</label>' : ''}
 ${!synthesis ? `<label class="check wide"><input name="attach_after" type="checkbox" ${context.attach_after ? 'checked' : ''}>Adjuntar archivos después de guardar</label>` : ''}
 </div>`, async f => {
    const fields = {
      name: f.get('name'),
      date: f.get('date'),
      compound: f.get('compound'),
      main_parameter: f.get('main_parameter') || '',
      kind: f.get('kind') || '',
      synthesis_type: f.get('synthesis_type') || 'general',
      parameters: formParameters(f),
      parameter_selection: formSelection(f),
      extra_parameters: readExtra(),
      reagents: readMaterials(),
      glassware: f.get('glassware') || '',
      resources: f.get('resources') || '',
      conditions: f.get('conditions') || '',
      observations: f.get('observations') || '',
      instrument: f.get('instrument') || '',
      temperature: f.get('temperature') || '',
      excitation: f.get('excitation') || '',
      equipment_ids: f.getAll('equipment_ids'),
      laser_source: f.get('laser_source') || '',
      laser_power: f.get('laser_power') || '',
      laser_power_unit: f.get('laser_power_unit') || 'mW',
      laser_pulses: f.get('laser_pulses') || '',
      tracking_mode: f.get('tracking_mode') || 'single',
      creates_sample: f.has('creates_sample')
    };
    if (fields.synthesis_type === 'cs_oleato') fields.batch_volume_ml = Number(f.get('batch_volume_ml'));
    const origin = {
      mode: f.get('origin_mode'),
      record_id: f.get('source_record'),
      sample_id: f.get('source_sample'),
      event_id: f.get('source_event'),
      name: f.get('received_name'),
      supplier: f.get('supplier') || '',
      note: f.get('origin_note')
    };
    saved = await api('register', {
      ...choice,
      request_id: requestId,
      journal_id: state.journals.active,
      template_revision: d._revision,
      fields,
      origin
    });
    selected = saved.record_id;
    if (!mapView?.model.nodes.some(n => n.record_id === saved.record_id)) mapRecord = saved.record_id;
    screen = 'map';
    mapOptions.mode = 'tree';
    canvasFocus = saved.event_id ? 'e_' + saved.record_id + '_' + saved.event_id : 'r_' + saved.record_id;
  }, 'Guardar en el mapa', true, () => {
    if (saved && $('#dialogForm [name=attach_after]')?.checked) attachFilesForm(saved.event_id);
  });
  bindExtra();
  bindMaterials();
  const updateSources = (initial = false) => {
    const r = state.experiments.find(r => r.id === $('#registrationRecord').value);
    $('#registrationSample').innerHTML = '<option value="">Seleccionar…</option>' + opts((r?.samples || []).map(s => [s.id, s.name]), initial ? context.sample_id : r?.samples[0]?.id);
    $('#registrationEvent').innerHTML = '<option value="">Desde la muestra / rama automática</option>' + opts((r?.events || []).filter(e => [$('#registrationSample').value, e.output_sample_id].includes(e.sample) || e.output_sample_id === $('#registrationSample').value).map(e => [e.id, (e.date || 'Sin fecha') + ' · ' + e.kind]), initial ? context.event_id : '');
  };
  if (!synthesis) {
    bindMeasurementEquipment(d);
    const preset = $('#measurementTechnique');
    if (preset) {
      const field = $('[name=kind]');
      const sync = () => {preset.value=availableMeasurementKinds().includes(field.value)?field.value:'Otro';field.closest('label').hidden=preset.value!=='Otro';};
      preset.onchange=()=>{field.value=preset.value==='Otro'?'':preset.value;field.closest('label').hidden=preset.value!=='Otro';field.dispatchEvent(new Event('input'));if(preset.value==='Otro')field.focus();};
      field.addEventListener('input',sync);sync();
    }
  }
  const originChange = () => {
    const mode = $('#registrationOrigin').value;
    for (const [selector, on] of [['.origin-registered', mode === 'registered'], ['.origin-received', mode === 'as_received']]) {
      const section = $('#dialogForm ' + selector);
      section.hidden = !on;
      section.querySelectorAll('input,select,textarea').forEach(el => el.disabled = !on);
    }
    $('#registrationRecord').required = mode === 'registered';
    $('#registrationSample').required = mode === 'registered';
    $('[name=origin_note]').required = mode === 'as_received';
    $('[name=compound]').required = mode === 'as_received';
  };
  $('#registrationOrigin').onchange = originChange;
  $('#registrationRecord').onchange = () => {
    updateSources();
    updateName();
  };
  $('#registrationSample').onchange = () => {
    const value = $('#registrationSample').value,
      r = state.experiments.find(r => r.id === $('#registrationRecord').value);
    $('#registrationEvent').innerHTML = '<option value="">Desde la muestra / rama automática</option>' + opts((r?.events || []).filter(e => e.sample === value || e.output_sample_id === value).map(e => [e.id, (e.date || 'Sin fecha') + ' · ' + e.kind]));
  };
  updateSources(true);
  originChange();
  const name = $('#registrationName');
  name.dataset.auto = 'true';
  name.oninput = () => name.dataset.auto = 'false';
  function updateName() {
    if (name.dataset.auto === 'false') return;
    const date = $('[name=date]').value,
      compound = $('[name=compound]').value || state.experiments.find(r => r.id === $('#registrationRecord').value)?.compound || 'Muestra',
      parameter = $('[name=main_parameter]')?.value || $('[name=kind]')?.value || activityName;
    const parts = date.split('-'),
      month = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'][Number(parts[1]) - 1];
    name.value = compound.replace(/\s+/g, '-') + '-' + (parts.length === 3 ? parts[2] + month + parts[0].slice(-2) : date) + '-' + parameter.replace(/\s+/g, '-');
  }
  for (const field of ['date', 'compound', 'main_parameter', 'kind']) if ($('[name=' + field + ']')) $('[name=' + field + ']').addEventListener('input', updateName);
  updateName();
  if (synthesis) {
    const updateStock = () => {
      const on = $('[name=synthesis_type]').value === 'cs_oleato';
      $('.registration-stock').hidden = !on;
      $('[name=batch_volume_ml]').disabled = !on;
      if (on && !$('[name=compound]').value) {
        $('[name=compound]').value = 'Cs-Oleato';
        updateName();
      }
    };
    $('[name=synthesis_type]').onchange = updateStock;
    updateStock();
  }
}
