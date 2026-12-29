'use strict';

const materialParameterKeys = ['PbBr2_mg', 'PbI2_mg', 'Cs2CO3_mg', 'ODE_mL', 'OA_mL', 'OAm_mL'];
const parameterLabel = d => d.builtin || !d.unit ? d.label : `${d.label} (${d.unit})`;
function materialRow(row = {}) {
  const catalog = state.configuration.reagents,
    units = state.configuration.units,
    name = row.name || '',
    u = row.unit || '';
  return `<div class="material-row">
<div class="grid three">
<label>Reactivo<select class="material-name">
<option value="">Seleccionar…</option>${opts(catalog.map(x => [x, x]), catalog.includes(name) ? name : '__other__')}<option value="__other__" ${name && !catalog.includes(name) ? 'selected' : ''}>Otro…</option>
</select>
</label>
<label class="material-other-label" ${!name || catalog.includes(name) ? 'hidden' : ''}>Nombre del otro reactivo<input class="material-other" value="${esc(catalog.includes(name) ? '' : name)}" placeholder="Ej. SnBr3">
</label>
<label>Cantidad<input class="material-quantity" type="number" step="any" min="0" value="${esc(row.quantity ?? '')}">
</label>
<label>Unidad<select class="material-unit">
<option value="">Seleccionar…</option>${opts(units.map(x => [x, x]), units.includes(u) ? u : '__other__')}<option value="__other__" ${u && !units.includes(u) ? 'selected' : ''}>Otra…</option>
</select>
</label>
<label class="unit-other-label" ${!u || units.includes(u) ? 'hidden' : ''}>Otra unidad<input class="unit-other" value="${esc(units.includes(u) ? '' : u)}" placeholder="Ej. µg">
</label>
<label>Lote / pureza<input class="material-lot" value="${esc(row.lot || '')}">
</label>
<label class="wide">Notas / etapa<input class="material-notes" value="${esc(row.notes || '')}">
</label>
</div>
<button type="button" class="small remove-material topgap">Quitar reactivo</button>
</div>`;
}
function materialsEditor(rows = []) {
  return `<section class="wide" id="materialsEditor">
<h3>Reactivos y cantidades</h3>
<p class="notice">Elige Otro para escribir un reactivo. Al guardar, su nombre y las unidades nuevas quedarán disponibles en los desplegables. La cantidad puede quedar pendiente.</p>
<div id="materialRows">${(rows.length ? rows : [{}]).map(materialRow).join('')}</div>
<button type="button" id="addMaterial">＋ Reactivo</button>
</section>`;
}
function bindMaterials() {
  $$('#materialRows .material-row').forEach(row => {
    row.querySelector('.material-name').onchange = e => {
      row.querySelector('.material-other-label').hidden = e.target.value !== '__other__';
    };
    row.querySelector('.material-unit').onchange = e => {
      row.querySelector('.unit-other-label').hidden = e.target.value !== '__other__';
    };
    row.querySelector('.remove-material').onclick = () => {
      row.closest('form').dataset.dirty = 'true';
      row.remove();
    };
  });
  if ($('#addMaterial')) $('#addMaterial').onclick = () => {
    $('#materialRows').insertAdjacentHTML('beforeend', materialRow());
    bindMaterials();
    $('#materialRows').closest('form').dataset.dirty = 'true';
  };
}
function readMaterials() {
  return $$('#materialRows .material-row').map(row => {
    const chosen = row.querySelector('.material-name').value,
      name = chosen === '__other__' ? row.querySelector('.material-other').value.trim() : chosen;
    const q = row.querySelector('.material-quantity').value,
      chosenUnit = row.querySelector('.material-unit').value,
      u = chosenUnit === '__other__' ? row.querySelector('.unit-other').value.trim() : chosenUnit;
    const lot = row.querySelector('.material-lot').value,
      notes = row.querySelector('.material-notes').value;
    if (!name && !q && !lot && !notes && !u) return null;
    if (!name) throw Error('Indica el nombre del reactivo.');
    if (!u) throw Error('Selecciona una unidad para ' + name + '.');
    return {
      name,
      quantity: q === '' ? null : Number(q),
      unit: u,
      lot,
      notes
    };
  }).filter(Boolean);
}
function formParameters(f) {
  const p = {};
  for (const k of Object.keys(state.parameters)) if (f.has('use_' + k) && f.get('p_' + k) !== '') p[k] = Number(f.get('p_' + k));
  return p;
}
function formSelection(f) {
  return Object.keys(state.parameters).filter(k => f.has('use_' + k));
}
function materialTable(d) {
  const rows = d.material_rows || d.reagents || [];
  return rows.length ? `<div class="table-scroll">
<table>
<thead>
<tr>
<th>Reactivo</th>
<th>Cantidad</th>
<th>Lote / pureza</th>
<th>Notas</th>
</tr>
</thead>
<tbody>${rows.map(r => `<tr>
<td>${esc(r.name)}</td>
<td>${r.quantity === null ? 'Por confirmar' : esc(r.quantity)} ${esc(r.unit)}</td>
<td>${esc(r.lot)}</td>
<td>${esc(r.notes)}</td>
</tr>`).join('')}</tbody>
</table>
</div>` : '<p>Sin cantidades de reactivos registradas.</p>';
}
function extraRow(p = {}) {
  return `<div class="extra-row grid">${input('', 'Parámetro', p.name || '', 'text', 'class="extra-name" placeholder="Presión, sustrato, atmósfera…"')}${input('', 'Valor (número o texto)', p.value ?? '', 'text', 'class="extra-value"')}${input('', 'Unidad', p.unit || '', 'text', 'class="extra-unit" list="flexUnits"')}${input('', 'Sección', p.section || 'Experimental', 'text', 'class="extra-section"')}<button type="button" class="remove-extra">Quitar</button>
</div>`;
}
function extraEditor(rows = []) {
  return `<section class="wide">
<h3>Parámetros libres</h3>
<p class="notice">Añade las filas que necesites: valores numéricos o texto, con su unidad. Para reutilizarlos en montajes usa Configuración.</p>
<div id="extraRows">${rows.map(extraRow).join('')}</div>
<button type="button" id="addExtra">＋ Parámetro</button>
<datalist id="flexUnits">${state.configuration.units.map(u => `<option value="${esc(u)}">`).join('')}</datalist>
</section>`;
}
function bindExtra() {
  const host = $('#extraRows');
  if (!host) return;
  host.querySelectorAll('.remove-extra').forEach(b => b.onclick = () => {
    b.parentElement.remove();
    $('#dialogForm').dataset.dirty = 'true';
  });
  $('#addExtra').onclick = () => {
    host.insertAdjacentHTML('beforeend', extraRow());
    bindExtra();
    $('#dialogForm').dataset.dirty = 'true';
  };
}
function readExtra() {
  return $$('#extraRows .extra-row').filter(r => r.querySelector('.extra-name').value.trim()).map(r => ({
    name: r.querySelector('.extra-name').value.trim(),
    value: r.querySelector('.extra-value').value,
    unit: r.querySelector('.extra-unit').value,
    section: r.querySelector('.extra-section').value || 'Experimental'
  }));
}
function precursorRow(p = {}, exclude = '') {
  const sources = state.experiments.filter(d => d.id !== exclude),
    source = sources.find(d => d.id === p.record_id);
  return `<div class="precursor-row grid">
<label>Material registrado<select class="precursor-record">
<option value="">Seleccionar…</option>${opts(sources.map(d => [d.id, d.name + ' · ' + (d.date || 'Sin fecha')]), p.record_id)}</select>
</label>
<label>Muestra de origen<select class="precursor-sample">
<option value="">Material principal</option>${opts((source?.samples || []).map(s => [s.id, s.name]), p.sample_id)}</select>
</label>
<label>Actividad de origen (opcional)<select class="precursor-event">
<option value="">Desde el material / muestra</option>${opts((source?.events || []).map(e => [e.id, (e.date || 'Sin fecha') + ' · ' + e.kind]), p.event_id)}</select>
</label>${input('', 'Papel', p.role || 'Precursor / semilla', 'text', 'class="precursor-role"')}${input('', 'Cantidad tomada', p.quantity ?? '', 'number', 'class="precursor-quantity" step="any" min="0"')}${input('', 'Unidad', p.unit || '', 'text', 'class="precursor-unit" list="flexUnits"')}<button type="button" class="remove-precursor">Quitar origen</button>
</div>`;
}
function bindPrecursors(exclude = '') {
  const host = $('#precursorRows');
  if (!host) return;
  host.querySelectorAll('.remove-precursor').forEach(b => b.onclick = () => {
    b.parentElement.remove();
    $('#dialogForm').dataset.dirty = 'true';
  });
  host.querySelectorAll('.precursor-record').forEach(el => el.onchange = () => {
    const row = el.closest('.precursor-row'),
      d = state.experiments.find(d => d.id === el.value);
    row.querySelector('.precursor-sample').innerHTML = '<option value="">Material principal</option>' + opts((d?.samples || []).map(s => [s.id, s.name]));
    row.querySelector('.precursor-event').innerHTML = '<option value="">Desde el material / muestra</option>' + opts((d?.events || []).map(e => [e.id, e.date + ' · ' + e.kind]));
  });
  $('#addPrecursor').onclick = () => {
    host.insertAdjacentHTML('beforeend', precursorRow({}, exclude));
    bindPrecursors(exclude);
    $('#dialogForm').dataset.dirty = 'true';
  };
}
function mountFlexibleForm(d) {
  const grid = $('#dialogForm > .grid');
  const anchor = grid.querySelector('.stockOnly');
  anchor.insertAdjacentHTML('beforebegin', `<section class="wide">
<h3>Identidad del material</h3>
<div class="grid">${input('material_class', 'Familia / clase de material', d.material_class || '', 'text', 'placeholder="Perovskita, core–shell, polímero, sustrato…"')}${input('lot', 'Lote interno / externo', d.lot || '')}${input('supplier', 'Proveedor / procedencia', d.supplier || '')}${input('storage', 'Almacenamiento', d.storage || '')}</div>
</section>
<section class="wide">
<h3>Precursores, semillas y materiales de origen</h3>
<p class="notice">El primer origen define la rama principal del mapa. Todos los demás se conservan en la ficha. Puedes conectar una síntesis a cualquier material registrado o a una muestra / actividad concreta.</p>
<div id="precursorRows">${(d.precursor_links || []).map(p => precursorRow(p, d.id)).join('')}</div>
<button type="button" id="addPrecursor">＋ Vincular precursor</button>
</section>` + extraEditor(d.extra_parameters || []));
  bindExtra();
  bindPrecursors(d.id);
  const extras = $('#extraRows').parentElement;
  grid.querySelector('#parameters').parentElement.insertAdjacentElement('afterend', extras);
}
function readFlexibleForm() {
  return {
    extra_parameters: readExtra(),
    precursor_links: $$('#precursorRows .precursor-row').filter(r => r.querySelector('.precursor-record').value).map(r => ({
      record_id: r.querySelector('.precursor-record').value,
      sample_id: r.querySelector('.precursor-sample').value,
      event_id: r.querySelector('.precursor-event').value,
      role: r.querySelector('.precursor-role').value,
      quantity: r.querySelector('.precursor-quantity').value,
      unit: r.querySelector('.precursor-unit').value
    }))
  };
}
