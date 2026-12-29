'use strict';

let configurationTab = 'journals';
function configurationHeader(title, subtitle) {
  $('#crumb').textContent = 'LABORATORIO / ' + title.split('·')[0].trim().toLocaleUpperCase('es');
  $('#title').textContent = title;
  $('#subtitle').textContent = subtitle;
  $('#headerActions').innerHTML = '';
}
function renderSettings() {
  renderNavigation();
  configurationHeader(configurationTab === 'templates' ? 'Plantillas' : 'Configuración', 'Bitácoras, catálogos y apariencia.');
  $('#tabs').innerHTML = (configurationTab === 'templates' ? [] : [['journals', 'Bitácoras'], ['parameters', 'Parámetros y catálogos'], ['plots', 'Estilo de gráficas']]).map(([id, label]) => `<button data-config="${id}" class="${configurationTab === id ? 'active' : ''}">${label}</button>`).join('');
  $$('[data-config]').forEach(b => b.onclick = () => {
    if (!allowNavigation()) return;
    configurationTab = b.dataset.config;
    renderSettings();
  });
  if (configurationTab === 'journals') return renderJournalSettings();
  if (configurationTab === 'parameters') renderParameterSettings();else if (configurationTab === 'templates') renderTemplateSettings();else renderPlotSettings();
}
function parameterSettingRows() {
  return state.configuration.parameter_definitions.filter(d => !materialParameterKeys.includes(d.key)).map(d => `<tr data-parameter="${esc(d.key)}">
<td>
<input type="checkbox" class="parameter-enabled" ${d.enabled ? 'checked' : ''} aria-label="Mostrar parámetro ${esc(d.label)}">
</td>
<td>
<input class="parameter-label" value="${esc(d.label)}">
<small>${esc(d.key)}</small>
</td>
<td>
<input class="parameter-unit" list="catalogUnits" value="${esc(d.unit)}" ${d.builtin ? 'readonly' : ''}>
</td>
<td>
<input type="checkbox" class="parameter-signed" ${d.signed ? 'checked' : ''} aria-label="Admitir valores negativos">
</td>
</tr>`).join('');
}
function parameterSettingsDraft() {
  return state.configuration.parameter_definitions.map(d => {
    const row = $$('#parameterSettings tr[data-parameter]').find(r => r.dataset.parameter === d.key);
    return row ? {
      ...d,
      label: row.querySelector('.parameter-label').value,
      unit: row.querySelector('.parameter-unit').value,
      enabled: row.querySelector('.parameter-enabled').checked,
      signed: row.querySelector('.parameter-signed').checked
    } : {
      ...d
    };
  });
}
async function saveSettings(patch) {
  await api('configuration', {
    ...state.configuration,
    ...patch
  });
}
function renderParameterSettings() {
  const cfg = state.configuration;
  $('#content').innerHTML = `<form id="parameterSettings">
<div class="card">
<div class="row between">
<h2>Parámetros experimentales</h2>
<button type="button" id="addParameter">＋ Nuevo parámetro</button>
</div>
<p class="notice">Activa los parámetros que aparecerán al preparar una ficha. Las definiciones desactivadas conservan sus datos históricos. Para cambiar la unidad de un parámetro ya utilizado, crea otro.</p>
<div class="table-scroll">
<table>
<thead>
<tr>
<th>Mostrar</th>
<th>Nombre</th>
<th>Unidad</th>
<th>Permitir negativos</th>
</tr>
</thead>
<tbody>${parameterSettingRows()}</tbody>
</table>
</div>
<datalist id="catalogUnits">${cfg.units.map(u => `<option value="${esc(u)}">`).join('')}</datalist>
<button class="primary topgap" type="submit">Guardar parámetros</button>
<div class="settings-error">
</div>
</div>
</form>
<div class="two">
<div class="card">
<h2>Catálogo de reactivos</h2>
<p class="pre">${cfg.reagents.map(esc).join(' · ')}</p>
<button id="addCatalogReagent">＋ Añadir reactivo</button>
</div>
<div class="card">
<h2>Unidades disponibles</h2>
<p>${cfg.units.map(esc).join(' · ')}</p>
<button id="addCatalogUnit">＋ Añadir unidad</button>
</div>
</div>`;
  $('#parameterSettings').onsubmit = async e => {
    e.preventDefault();
    const b = e.submitter || e.target.querySelector('[type=submit]');
    b.disabled = true;
    try {
      await saveSettings({
        parameter_definitions: parameterSettingsDraft()
      });
      await refresh();
      toast('Parámetros guardados.');
    } catch (err) {
      $('#parameterSettings .settings-error').textContent = err.message;
    } finally {
      b.disabled = false;
    }
  };
  $('#addParameter').onclick = () => {
    const draft = parameterSettingsDraft();
    modal(`<h2>Nuevo parámetro experimental</h2>
<div class="grid">${input('label', 'Nombre', '', 'text', 'required')}${input('unit', 'Unidad', '', 'text', 'list="catalogUnits"')}<label class="check wide">
<input name="signed" type="checkbox">Permitir valores negativos</label>
</div>`, async f => {
      const name = f.get('label').trim(),
        base = name.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-zA-Z0-9_]+/g, '_').slice(0, 45);
      let ident = 'usr_' + (base || 'parametro');
      let index = 2;
      while (draft.some(d => d.key === ident)) ident = 'usr_' + base + '_' + index++;
      draft.push({
        key: ident,
        label: name,
        unit: f.get('unit').trim(),
        enabled: true,
        signed: f.has('signed'),
        builtin: false
      });
      await saveSettings({
        parameter_definitions: draft
      });
    });
  };
  $('#addCatalogReagent').onclick = () => catalogForm('reagents', 'reactivo');
  $('#addCatalogUnit').onclick = () => catalogForm('units', 'unidad');
}
function catalogForm(field, label) {
  if (!allowNavigation()) return;
  modal(`<h2>Añadir ${label}</h2>${input('value', 'Nombre de ' + label, '', 'text', 'required')}`, async f => saveSettings({
    [field]: [...state.configuration[field], f.get('value')]
  }));
}
function renderTemplateSettings() {
  $('#content').innerHTML = `<div class="card">
<div class="row between">
<h2>Plantillas de actividades</h2>
<button class="primary" id="newBase">＋ Crear síntesis base</button>
</div>
<p>Escoge los parámetros, reactivos, condiciones y cristalería que se propondrán al crear un experimento. Cada nueva ficha recibe una copia editable.</p>
<div class="table-scroll">
<table>
<thead>
<tr>
<th>Montaje</th>
<th>Tipo</th>
<th>Estado</th>
<th>
</th>
</tr>
</thead>
<tbody>${state.templates.map(t => `<tr>
<td>${esc(t.name)}</td>
<td>${esc((state.activity_types || []).find(a => a.id === (t.activity_type || 'sintesis'))?.label || t.activity_type || 'Síntesis')}</td>
<td>${t.archived ? 'Archivado' : 'Disponible'}</td>
<td>
<button data-base="${esc(t.id)}">Editar</button>
<button class="small" data-new-base="${esc(t.id)}" ${t.archived ? 'disabled' : ''}>Utilizar plantilla</button>
</td>
</tr>`).join('')}</tbody>
</table>
</div>
</div>`;
  $('#newBase').onclick = () => baseForm();
  $$('[data-base]').forEach(b => b.onclick = () => {
    const t = state.templates.find(t => t.id === b.dataset.base);
    if (t.activity_type && t.activity_type !== 'sintesis') editActivityTemplate(t);else baseForm(t);
  });
  $$('[data-new-base]').forEach(b => b.onclick = () => {
    const t = state.templates.find(t => t.id === b.dataset.newBase);
    activityParametersForm({
      activity: t.activity_type || 'sintesis',
      mode: 'template',
      template_id: t.id
    }, contextForNode(canvasNode));
  });
}
function baseForm(existing) {
  const d = existing || {};
  modal(`<h2>${existing ? 'Editar síntesis base' : 'Crear síntesis base'}</h2>
<div class="grid">${input('name', 'Nombre del montaje', d.name || '', 'text', 'required')}<label>Tipo<select name="synthesis_type">${opts(recordTypes, d.synthesis_type || 'nanoparticulas')}</select>
</label>${input('compound', 'Compuesto propuesto', d.compound || 'CsPbBr3')}${input('batch_volume_ml', 'Volumen del lote Cs-oleato (mL)', d.batch_volume_ml ?? 20, 'number', 'min="0.000001" step="any"')}<div class="wide">
<h3>Parámetros a registrar</h3>
<div class="grid three">${parameterFields(d.parameters, d.parameter_selection, true)}</div>
</div>${materialsEditor(d.material_rows || d.reagents || [])}${text('conditions', 'Condiciones base', d.conditions, 'class="wide"')}${text('glassware', 'Cristalería ideal / material base', d.glassware, 'class="wide"')}${text('resources', 'Recursos adicionales, purezas y material', d.resources, 'class="wide"')}${extraEditor(d.extra_parameters || [])}${text('custom', 'Otros parámetros con unidad', d.custom)}${text('notes', 'Notas del montaje', d.notes)}<label class="check wide">
<input name="archived" type="checkbox" ${d.archived ? 'checked' : ''}>Archivar este montaje para que no se proponga en nuevas fichas</label>
</div>`, async f => {
    const item = {
      ...d,
      ...Object.fromEntries(f),
      parameters: formParameters(f),
      parameter_selection: formSelection(f),
      extra_parameters: readExtra(),
      reagents: readMaterials(),
      archived: f.has('archived'),
      batch_volume_ml: Number(f.get('batch_volume_ml'))
    };
    for (const k of Object.keys(item)) if (k.startsWith('p_') || k.startsWith('use_')) delete item[k];
    await api('template', item);
  });
  bindMaterials();
  bindExtra();
}
function renderPlotSettings() {
  const styles = state.configuration.plot_styles;
  $('#content').innerHTML = `<form id="plotSettings">${Object.entries(styles).map(([kind, s]) => `<div class="card" data-plot-style="${kind}">
<h2>${{
    uv: 'UV-Vis',
    pl: 'PL',
    qy: 'PLQY'
  }[kind]}</h2>
<div class="grid three">${input(kind + '_title', 'Título', s.title)}${input(kind + '_x', 'Nombre del eje X', s.x_label)}${input(kind + '_y', 'Nombre del eje Y', s.y_label)}${input(kind + '_width', 'Grosor de línea', s.line_width, 'number', 'step="0.5" min="0.5" max="10"')}${input(kind + '_font', 'Tamaño de etiquetas', s.font_size, 'number', 'min="8" max="28"')}${input(kind + '_background', 'Fondo', s.background, 'color')}<label class="wide">Colores de las series (hexadecimal, separados por coma)<input name="${kind}_colors" value="${esc(s.colors.join(', '))}">
</label>
<label class="check">
<input name="${kind}_legend" type="checkbox" ${s.legend ? 'checked' : ''}>Mostrar leyenda</label>
</div>
</div>`).join('')}<button class="primary" type="submit">Guardar estilo de gráficas</button>
<div class="settings-error">
</div>
</form>`;
  $('#plotSettings').onsubmit = async e => {
    e.preventDefault();
    const b = e.submitter || e.target.querySelector('[type=submit]');
    b.disabled = true;
    try {
      const f = new FormData(e.target),
        patch = {};
      for (const kind of Object.keys(styles)) patch[kind] = {
        title: f.get(kind + '_title'),
        x_label: f.get(kind + '_x'),
        y_label: f.get(kind + '_y'),
        line_width: Number(f.get(kind + '_width')),
        font_size: Number(f.get(kind + '_font')),
        background: f.get(kind + '_background'),
        colors: f.get(kind + '_colors').split(',').map(x => x.trim()).filter(Boolean),
        legend: f.has(kind + '_legend')
      };
      await saveSettings({
        plot_styles: patch
      });
      await refresh();
      toast('Estilos guardados.');
    } catch (err) {
      $('#plotSettings .settings-error').textContent = err.message;
    } finally {
      b.disabled = false;
    }
  };
}
function editActivityTemplate(t) {
  modal(`<h2>Editar plantilla · ${esc(t.name)}</h2><div class="grid">${input('name', 'Nombre de la plantilla', t.name, 'text', 'required')}${input('kind', 'Técnica / proceso', t.kind || '')}${text('conditions', 'Condiciones / procedimiento', t.conditions, 'class="wide"')}${extraEditor(t.extra_parameters || [])}${materialsEditor(t.reagents || [])}${text('glassware', 'Material / cristalería', t.glassware, 'class="wide"')}</div>`, async f => {
    await api('template', {
      ...t,
      ...Object.fromEntries(f),
      extra_parameters: readExtra(),
      reagents: readMaterials()
    });
  });
  bindExtra();
  bindMaterials();
}
function renderJournalSettings() {
  const info = state.journals;
  $('#content').innerHTML = '<div class="card"><div class="row between"><h2>Mis bitácoras</h2><button class="primary" id="newJournal">＋ Crear bitácora</button></div><p>Cada bitácora conserva sus síntesis, su nombre y su apariencia. Las fichas y los archivos originales se mantienen.</p><div class="table-scroll"><table><thead><tr><th>Bitácora</th><th>Registros</th><th>Estilo</th><th></th></tr></thead><tbody>' + info.entries.map(j => '<tr><td><strong>' + esc(j.name) + '</strong>' + (j.id === info.active ? ' <span class="badge">Activa</span>' : '') + '</td><td>' + Object.values(info.members).filter(id => id === j.id).length + '</td><td>' + esc({
    suave: 'Bordes suaves',
    recto: 'Recto',
    redondeado: 'Redondeado'
  }[j.card_style]) + '</td><td><button data-edit-journal="' + j.id + '">Editar apariencia</button> <button data-activate-journal="' + j.id + '" ' + (j.id === info.active ? 'disabled' : '') + '>Abrir</button> <button data-move-journal="' + j.id + '">Mover registros aquí</button></td></tr>').join('') + '</tbody></table></div></div>';
  $('#newJournal').onclick = () => journalForm();
  $$('[data-edit-journal]').forEach(b => b.onclick = () => journalForm(info.entries.find(j => j.id === b.dataset.editJournal)));
  $$('[data-activate-journal]').forEach(b => b.onclick = async () => {
    try {
      await api('journal', {
        action: 'activate',
        id: b.dataset.activateJournal
      });
      mapRecord = null;
      canvasFocus = null;
      selected = null;
      await refresh();
    } catch (e) {
      error(e);
    }
  });
  $$('[data-move-journal]').forEach(b => b.onclick = () => moveJournalForm(info.entries.find(j => j.id === b.dataset.moveJournal)));
}
function journalForm(existing) {
  const d = existing || {
    name: '',
    palette: ['#1d5637', '#6ca478', '#36754d', '#acd0a8', '#547b52'],
    background: '#f3f8ef',
    card_style: 'suave'
  };
  modal('<h2>' + (existing ? 'Editar bitácora' : 'Crear bitácora') + '</h2><div class="grid">' + input('name', 'Nombre', d.name, 'text', 'required') + '<label>Estilo de tarjetas<select name="card_style">' + opts([['suave', 'Bordes suaves'], ['recto', 'Recto'], ['redondeado', 'Redondeado']], d.card_style) + '</select></label>' + input('background', 'Fondo del mapa', d.background, 'color') + '<div class="wide grid three">' + d.palette.map((c, i) => input('color_' + i, ['Síntesis', 'Caracterización', 'Purificación', 'Preparación', 'Otros'][i] || 'Color ' + (i + 1), c, 'color')).join('') + '</div><div class="wide"><div id="journalPreview" class="journal-preview"><span>SÍNTESIS</span><strong>CsPbBr3-04nov26-5s</strong><small>Coloide madre</small></div></div></div>', async f => {
    await api('journal', {
      ...d,
      name: f.get('name'),
      card_style: f.get('card_style'),
      background: f.get('background'),
      palette: d.palette.map((_, i) => f.get('color_' + i))
    });
  });
  const preview = () => {
    const box = $('#journalPreview'),
      style = $('[name=card_style]').value;
    box.style.borderRadius = {
      suave: '12px',
      recto: '3px',
      redondeado: '23px'
    }[style];
    box.style.setProperty('--preview-color', $('[name=color_0]').value);
    box.parentElement.style.background = $('[name=background]').value;
    box.parentElement.style.padding = '12px';
  };
  $('#dialogForm').addEventListener('input', preview);
  preview();
}
function moveJournalForm(journal) {
  const rows = state.experiments.filter(r => state.journals.members[r.id] !== journal.id);
  modal('<h2>Mover registros a ' + esc(journal.name) + '</h2><p>Se mueve la ficha con sus seguimientos y adjuntos. Si hay síntesis hijas, selecciónalas también cuando quieras conservar toda la familia en la misma bitácora.</p><div class="journal-records">' + rows.map(r => '<label class="check"><input type="checkbox" name="records" value="' + esc(r.id) + '">' + esc(r.name) + '</label>').join('') + '</div>', async f => {
    const records = f.getAll('records');
    if (!records.length) throw Error('Selecciona al menos un registro.');
    await api('journal', {
      action: 'assign',
      id: journal.id,
      records
    });
    mapRecord = null;
    selected = null;
  });
}
