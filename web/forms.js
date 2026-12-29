'use strict';

const recordTypes = [['general', 'Síntesis / proceso libre'], ['nanoparticulas', 'Nanopartículas · hot injection'], ['cs_oleato', 'Cs-oleato · solución madre'], ['precursor', 'Precursor / semilla'], ['preparacion', 'Material / reactivo preparado']];
function parameterFields(p = {}, selection = [], includeCs = false) {
  return state.configuration.parameter_definitions.filter(d => !materialParameterKeys.includes(d.key) && (includeCs || d.key !== 'volumen_Cs_mL') && (d.enabled || p[d.key] !== undefined || (selection || []).includes(d.key))).map(d => {
    const k = d.key,
      l = parameterLabel(d);
    return `<div class="row">
<label class="check">
<input type="checkbox" name="use_${k}" aria-label="Registrar ${esc(l)}" ${p[k] !== undefined || (selection || []).includes(k) ? 'checked' : ''}>
</label>${input('p_' + k, esc(l), p[k] ?? '', 'number', `step="any" ${d.signed ? '' : 'min="0"'}`)}</div>`;
  }).join('');
}
function experimentForm(existing, initialBatch = '') {
  const d = existing || window.recordDraft || {},
    defaultDate = today(),
    stocks = state.experiments.filter(isCsStock);
  modal(`<h2>${existing ? 'Editar ficha' : 'Nuevo experimento'}</h2>${!existing ? `<label>Montaje base<select id="setup">
<option value="">Sin plantilla</option>${opts(state.templates.filter(t => !t.archived).map(t => [t.id, t.name]))}</select>
</label>
<p class="notice">Los montajes prellenan recursos; verifica cantidades y uso real.</p>` : ''}<div class="grid">${!existing ? '<label>Tipo de registro<select name="category"><option value="sintesis">Síntesis</option><option value="referencia">Referencia (Rodamina B, etc.)</option></select></label>' : ''}<label id="synthesisTypeLabel">Tipo de síntesis<select name="synthesis_type">${opts(recordTypes, d.synthesis_type || 'nanoparticulas')}</select>
</label>${input('name', 'Nombre / etiqueta', d.name || '', 'text', 'placeholder="Automático: compuesto-fecha-parámetro"')}${input('date', 'Fecha de síntesis', existing ? d.date : defaultDate, 'date', d.category === 'archivo' || d.category === 'referencia' ? '' : 'required')}${input('compound', 'Compuesto', d.compound ?? 'CsPbBr3')}${input('main_parameter', 'Parámetro principal para la etiqueta', d.main_parameter || '', 'text', 'placeholder="5s-QuenchingRapido o Lote20mL"')}<label>Estado<select name="status">${opts(['Activo', 'Por revisar', 'Finalizado', 'Archivado'].map(x => [x, x]), d.status || 'Activo')}</select>
</label>
<section class="stockOnly wide">
<h3>Preparación del lote de Cs-oleato</h3>${input('batch_volume_ml', 'Volumen final de solución madre (mL)', d.batch_volume_ml ?? 20, 'number', 'required min="0.000001" step="any"')}<p class="notice">Base habitual: 20 mL. Confirma el volumen realmente preparado; documenta concentración, reactivos, temperatura, duración y almacenamiento en condiciones y recursos.</p>
</section>
<section class="consumerOnly wide">
<h3>Solución madre utilizada</h3>
<label>Lote de Cs-oleato<select name="cs_oleate_batch_id">
<option value="">Por confirmar / sin lote registrado</option>${opts(stocks.map(x => [x.id, x.name + ' · ' + x.date + ' · ' + x.batch_volume_ml + ' mL']), d.cs_oleate_batch_id || initialBatch)}</select>
</label>
<div class="row topgap">
<label class="check">
<input type="checkbox" name="use_volumen_Cs_mL" ${d.parameters?.volumen_Cs_mL !== undefined ? 'checked' : ''}>Registrar volumen tomado</label>${input('p_volumen_Cs_mL', 'Cs-oleato tomado para esta síntesis (mL)', d.parameters?.volumen_Cs_mL ?? '', 'number', 'step="any" min="0.000001"')}</div>
<p class="notice">Si no conoces el volumen, déjalo sin registrar. Puedes asignar el lote a síntesis anteriores desde esta misma ficha.</p>
</section>
<div class="wide">
<h3>Parámetros que variarás</h3>
<div class="grid three" id="parameters">${parameterFields(d.parameters, d.parameter_selection)}</div>
</div>${materialsEditor(d.material_rows || d.reagents || [])}${text('glassware', 'Cristalería / material base', d.glassware, 'class="wide"')}${text('conditions', 'Condiciones / montaje / atmósfera', d.conditions, 'class="wide"')}${text('custom', 'Otros parámetros (nombre, valor y unidad)', d.custom)}${text('resources', 'Recursos: material, cantidades, pureza, lotes', d.resources)}<label class="check wide">
<input name="resources_confirmed" type="checkbox" ${d.resources_confirmed ? 'checked' : ''}>Verifiqué estos recursos como realmente utilizados</label>
<label class="check">
<input type="checkbox" name="wash" ${d.wash ? 'checked' : ''}>Lavado / purificación adicional</label>${input('solvent', 'Solvente', d.solvent || '', 'text', 'placeholder="hexano"')}${input('antisolvent', 'Antisolvente / mezcla', d.antisolvent || '', 'text', 'placeholder="acetona:etil acetato"')}${input('ratio', 'Proporción y volúmenes', d.ratio || '')}${text('notes', 'Notas', d.notes)}${text('observations', 'Observaciones', d.observations)}${text('changes', 'Cambios respecto al montaje base', d.changes)}</div>`, async f => {
    const data = {
      ...Object.fromEntries(f),
      ...readFlexibleForm()
    };
    data.parameters = formParameters(f);
    data.parameter_selection = formSelection(f);
    data.reagents = readMaterials();
    for (const k of ['wash', 'resources_confirmed']) data[k] = f.has(k);
    for (const k of Object.keys(data)) if (k.startsWith('p_') || k.startsWith('use_')) delete data[k];
    const category = existing ? d.category : data.category;
    data.synthesis_type = category === 'sintesis' ? f.get('synthesis_type') : 'nanoparticulas';
    data.cs_oleate_batch_id = f.get('cs_oleate_batch_id') || '';
    if (data.synthesis_type === 'cs_oleato') data.batch_volume_ml = Number(f.get('batch_volume_ml'));
    if (existing) {
      data.id = d.id;
      data._revision = d._revision ?? 0;
    }
    const out = await api('experiment', data);
    selected = out.id;
    tab = existing ? tab : 'events';
    screen = 'record';
  });
  const syncType = (autofill = false) => {
    const category = existing ? d.category : $('[name=category]').value,
      kind = $('[name=synthesis_type]').value,
      stock = category === 'sintesis' && kind === 'cs_oleato';
    $('#synthesisTypeLabel').hidden = category !== 'sintesis';
    $('[name=synthesis_type]').disabled = category !== 'sintesis';
    for (const [selector, visible] of [['.stockOnly', stock], ['.consumerOnly', category === 'sintesis' && kind === 'nanoparticulas']]) {
      const section = $('#dialogForm ' + selector);
      section.hidden = !visible;
      section.querySelectorAll('input,select').forEach(el => el.disabled = !visible);
    }
    const params = $('#parameters').parentElement;
    if (['general', 'precursor'].includes(kind)) {
      if (!params.closest('details')) {
        const details = document.createElement('details');
        details.className = 'wide';
        details.innerHTML = '<summary>Parámetros predefinidos del laboratorio (opcional)</summary>';
        params.before(details);
        details.append(params);
      }
    }
    if (autofill) {
      const compound = $('[name=compound]'),
        main = $('[name=main_parameter]');
      if (!compound.value || ['CsPbBr3', 'Cs-Oleato'].includes(compound.value)) compound.value = stock ? 'Cs-Oleato' : kind === 'nanoparticulas' ? 'CsPbBr3' : '';
      if (!main.value || main.value === 'Lote20mL') main.value = stock ? 'Lote20mL' : '';
    }
  };
  mountFlexibleForm(d);
  bindMaterials();
  syncType();
  $('[name=synthesis_type]').onchange = () => syncType(true);
  if (!existing) $('[name=category]').onchange = () => syncType();
  $('[name=p_volumen_Cs_mL]').oninput = () => {
    $('[name=use_volumen_Cs_mL]').checked = $('[name=p_volumen_Cs_mL]').value !== '';
  };
  if (!existing) $('#setup').onchange = e => {
    const t = state.templates.find(x => x.id === e.target.value);
    if (!t) return;
    for (const k of ['conditions', 'resources', 'notes', 'solvent', 'antisolvent', 'ratio', 'custom', 'glassware']) {
      const el = $(`[name=${k}]`);
      if (el) el.value = t[k] || '';
    }
    $('[name=wash]').checked = !!t.wash;
    $('#parameters').innerHTML = parameterFields(t.parameters, t.parameter_selection);
    $('#extraRows').innerHTML = (t.extra_parameters || []).map(extraRow).join('');
    bindExtra();
    $('#materialRows').innerHTML = ((t.material_rows || t.reagents)?.length ? t.material_rows || t.reagents : [{}]).map(materialRow).join('');
    bindMaterials();
    if (t.compound) $('[name=compound]').value = t.compound;
    $('[name=synthesis_type]').value = t.synthesis_type || 'nanoparticulas';
    $('[name=batch_volume_ml]').value = t.batch_volume_ml ?? 20;
    const volume = t.parameters?.volumen_Cs_mL;
    $('[name=p_volumen_Cs_mL]').value = volume ?? '';
    $('[name=use_volumen_Cs_mL]').checked = volume !== undefined;
    syncType(true);
    $('#dialogForm').dataset.dirty = 'true';
  };
  organizeExperimentForm();
}
function setupForm(d) {
  modal(`<h2>Guardar montaje base</h2>${input('name', 'Nombre del montaje', d.name + ' — base', 'text', 'required')}<p>Se guardan parámetros, condiciones y recursos. Cada experimento nuevo podrá ajustarlos.</p>`, async f => {
    let t = {};
    for (const k of ['parameters', 'conditions', 'resources', 'notes', 'wash', 'solvent', 'antisolvent', 'ratio', 'custom', 'synthesis_type', 'batch_volume_ml', 'glassware', 'parameter_selection', 'extra_parameters', 'material_class']) t[k] = d[k];
    t.reagents = d.material_rows || d.reagents || [];
    t.name = f.get('name');
    await api('template', t);
  });
}
function newMaterial(kind = 'general', origin = null) {
  openAddActivity('sintesis', {
    synthesis_type: kind,
    ...(origin ? {
      record_id: origin.id,
      sample_id: origin.samples[0]?.id
    } : {})
  });
}
function organizeExperimentForm() {
  const form = $('#dialogForm');
  const grid = form.querySelector(':scope > .grid');
  const sections = [['general', 'Datos'], ['materials', 'Reactivos y parámetros'], ['origins', 'Precursores'], ['conditions', 'Condiciones']];
  const panels = new Map(sections.map(([id]) => {
    const panel = document.createElement('div');
    panel.className = 'grid form-panel';
    panel.dataset.formPanel = id;
    panel.id = 'form-panel-' + id;
    return [id, panel];
  }));
  const general = new Set(['category', 'synthesis_type', 'name', 'date', 'compound', 'main_parameter', 'status']);
  const material = new Set(['resources', 'resources_confirmed', 'glassware', 'custom']);
  for (const child of Array.from(grid.children)) {
    let target = 'conditions';
    const field = child.querySelector('input[name],select[name],textarea[name]');
    if (child.matches('.stockOnly,.consumerOnly') || child.querySelector('#precursorRows')) target = 'origins';else if (child.querySelector('#parameters,#extraRows,#materialRows') || material.has(field?.name)) target = 'materials';else if (general.has(field?.name)) target = 'general';
    panels.get(target).append(child);
  }
  const tabs = document.createElement('nav');
  tabs.className = 'form-tabs';
  tabs.setAttribute('aria-label', 'Datos de la síntesis');
  tabs.innerHTML = sections.map(([id, label]) => `<button type="button" data-form-tab="${id}" aria-controls="form-panel-${id}">${label}</button>`).join('');
  grid.before(tabs);
  for (const panel of panels.values()) grid.before(panel);
  grid.remove();
  const show = id => {
    for (const [key, panel] of panels) panel.hidden = key !== id;
    tabs.querySelectorAll('button').forEach(button => button.classList.toggle('active', button.dataset.formTab === id));
  };
  tabs.querySelectorAll('button').forEach(button => button.onclick = () => show(button.dataset.formTab));
  form.addEventListener('invalid', event => {
    const panel = event.target.closest('[data-form-panel]');
    if (panel) show(panel.dataset.formPanel);
  }, true);
  show('general');
}
