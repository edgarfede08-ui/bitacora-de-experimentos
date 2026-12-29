'use strict';

function tagControl(d, target, itemId = '', tags = []) {
  return `<div class="tag-control">${tags.map(tag => `<span class="tag-chip">#${esc(tag)}</span>`).join('')}<button type="button" class="small edit-tags" data-target="${target}" data-id="${esc(itemId)}" data-tags="${esc(tags.join(', '))}">${tags.length ? 'Editar etiquetas' : '+ Etiquetas'}</button></div>`;
}
function bindTagControls(d) {
  $$('.edit-tags').forEach(button => button.onclick = () => modal(`<h2>Etiquetas</h2><p>Separa cada etiqueta con una coma. Las etiquetas ayudan a filtrar y agrupar; no cambian la identidad ni la genealogía de la muestra.</p><label>Etiquetas<input name="tags" value="${esc(button.dataset.tags)}" maxlength="660" placeholder="lavada, TEM, seguimiento"></label><small>Hasta 20 etiquetas; máximo 32 caracteres cada una.</small>`, async values => {
    const tags = String(values.get('tags') || '').split(',').map(x => x.trim()).filter(Boolean);
    await api('tags', { experiment: d.id, target: button.dataset.target, id: button.dataset.id, tags });
  }, 'Guardar etiquetas'));
}

function reportedCard(d) {
  const sources = d.source_entries || [],
    r = d.reported_characterizations;
  if (!sources.length && !r) return '';
  return `<div class="card" id="reportedData">
<h2>Datos de la tabla histórica</h2>${r ? `<div class="values">${[['Absorción (nm, texto original)', r.absorption], ['Emisión (texto original)', r.emission], ['FWHM (columna FHWM)', r.fwhm], ['PLQY reportado (%)', r.plqy_percent]].map(([label, value]) => `<div class="value">
<small>${label}</small>
<strong>${esc(value === '' || value === null ? 'Sin dato' : value)}</strong>
</div>`).join('')}</div>
<p class="notice">${esc(r.verification)} Fecha de caracterización sin proporcionar. No se generaron curvas ni ajustes a partir de estos valores.</p>
<p class="meta">Casillas en la tabla: ${Object.entries(r.source_flags).map(([key, value]) => esc(key) + ': ' + (value ? 'TRUE' : 'FALSE')).join(' · ')}</p>` : ''}<details>
<summary>Etiquetas originales y procedencia</summary>
<p class="pre">${esc((d.aliases || []).join('\n'))}</p>${sources.map(s => `<p class="meta pre">${esc(s.source_path)} · fila ${s.row}\nSHA-256: ${esc(s.source_sha256)}</p>`).join('')}</details>
</div>`;
}
function renderFicha() {
  const d = cur();
  viewHost().innerHTML = genealogyCard(d) + csOleateCard(d) + reportedCard(d) + (d.status === 'Por revisar' ? `<div class="warning">
<strong>Datos por revisar.</strong> ${esc(d.review || 'Los nombres y rutas dan indicios; confirma condiciones y asociaciones antes de interpretar los datos.')}</div>` : '') + `<div class="two">
<section>
<div class="card">
<div class="row between">
<h2>Condiciones de síntesis</h2>
<span class="badge">${esc(d.status)}</span>
${tagControl(d, 'record', d.id, d.tags || [])}
</div>
<div class="values">${Object.entries(state.parameters).filter(([k]) => d.parameters?.[k] !== undefined).map(([k, l]) => `<div class="value">
<small>${esc(l)}</small>
<strong>${esc(d.parameters?.[k] ?? 'Sin registrar')}</strong>
</div>`).join('')}</div>
<p class="pre">${esc(d.conditions || 'Sin condiciones adicionales registradas.')}</p>${d.wash ? `<div class="warning">Lavado: ${esc(d.solvent)} : ${esc(d.antisolvent)} · ${esc(d.ratio || 'Proporción por registrar')}</div>` : ''}<div class="pre">${esc(d.custom || '')}</div>
</div>
<div class="card">
<h3>Notas y observaciones</h3>
<div class="pre">${esc(d.notes || 'Sin notas.')}</div>
<p class="pre">${esc(d.observations || '')}</p>
<h3>Cambios</h3>
<div class="pre">${esc(d.changes || 'Sin cambios registrados.')}</div>
</div>
</section>
<section>
<div class="card">
<h2>Recursos y material base</h2>
<span class="badge">${d.resources_confirmed ? 'Confirmados como utilizados' : 'Lista pendiente de verificar'}</span>
<p class="pre">${esc(d.resources || 'Sin recursos registrados.')}</p>${materialTable(d)}<h3 class="topgap">Cristalería / material base</h3>
<p class="pre">${esc(d.glassware || 'Sin cristalería registrada.')}</p>
<button id="saveSetup">Guardar ficha como montaje base</button>
</div>
<div class="card">
<h3>Cadena de la muestra</h3>
<p>${isCsStock(d) ? 'Cs-oleato → síntesis de nanopartículas → alícuotas / películas → caracterizaciones.' : d.synthesis_type === 'preparacion' ? 'Reactivo o material preparado → uso posterior documentado en las condiciones de cada experimento.' : 'Cs-oleato → coloide → alícuotas / rejillas TEM / películas → caracterizaciones fechadas.'}</p>
<p class="notice">Cada muestra conserva el vínculo con su origen. Las mediciones posteriores se añaden como seguimiento; la fecha de síntesis permanece en la ficha.</p>
<div class="meta pre">${esc(d.folder)}</div>
</div>
</section>
</div>`;
  $('#saveSetup').onclick = () => setupForm(d);
  bindTagControls(d);
  bindLineage(d);
  bindGenealogy(d);
}
function csOleateCard(d) {
  const info = d.cs_oleate;
  if (!info) return '';
  if (info.role === 'stock') return `<div class="card">
<h2>Solución madre de Cs-oleato · lote de ${esc(info.batch_volume_ml)} mL</h2>
<div class="values">
<div class="value">
<small>Consumo cuantificado</small>
<strong>${esc(Number(info.recorded_used_ml.toFixed(6)))} mL</strong>
</div>
<div class="value">
<small>Balance según registros</small>
<strong>${esc(Number(info.balance_ml.toFixed(6)))} mL</strong>
</div>
<div class="value">
<small>Síntesis vinculadas</small>
<strong>${info.uses.length}</strong>
</div>
</div>
<p class="${info.unquantified_uses ? 'warning' : 'notice'}">${info.unquantified_uses ? `${info.unquantified_uses} uso(s) sin volumen: el balance es un máximo pendiente de confirmar. ` : ''}No incluye pérdidas ni otros usos sin registrar.</p>
<h3>Síntesis que utilizaron este lote</h3>${info.uses.length ? `<div class="table-scroll">
<table>
<thead>
<tr>
<th>Síntesis</th>
<th>Fecha</th>
<th>Volumen tomado</th>
</tr>
</thead>
<tbody>${info.uses.map(x => `<tr>
<td>
<button class="small lineageJump" data-id="${esc(x.id)}">${esc(x.name)}</button>
</td>
<td>${esc(x.date)}</td>
<td>${x.volume_ml === null ? 'Por confirmar' : esc(x.volume_ml) + ' mL'}</td>
</tr>`).join('')}</tbody>
</table>
</div>` : '<p>Sin consumos registrados. Vincula este lote desde Editar ficha en cada síntesis de nanopartículas.</p>'}<button id="newFromBatch" class="primary topgap">＋ Síntesis con este lote</button>
</div>`;
  return `<div class="card">
<h2>Cs-oleato utilizado</h2>${info.batch ? `<button class="lineageJump" data-id="${esc(info.batch.id)}">${esc(info.batch.name)}</button>
<p class="meta">Preparado: ${esc(info.batch.date)} · ID ${esc(info.batch.id)}</p>` : '<p class="warning">Lote de Cs-oleato por confirmar. Vincúlalo desde Editar ficha.</p>'}<p>Volumen tomado: <strong>${info.volume_ml === null ? 'Por confirmar' : esc(info.volume_ml) + ' mL'}</strong>
</p>
<p class="notice">Cs-oleato → síntesis de nanopartículas → muestras derivadas → caracterizaciones.</p>
</div>`;
}
function bindLineage(d) {
  $$('.lineageJump').forEach(b => b.onclick = () => {
    if (!allowNavigation()) return;
    openRecord(b.dataset.id, 'events');
  });
  if ($('#newFromBatch')) $('#newFromBatch').onclick = () => openAddActivity('sintesis', {
    synthesis_type: 'nanoparticulas',
    compound: 'CsPbBr3',
    record_id: d.id,
    sample_id: d.samples[0].id
  });
}
function renderSamples() {
  const d = cur();
  viewHost().innerHTML = `<div class="card">
<div class="row between">
<h2>Muestras y derivados</h2>
<button class="primary" id="derive">＋ Crear muestra derivada</button>
</div>
<p class="notice">Registra una película o rejilla antes de añadir sus mediciones. Las alícuotas y lavados también pueden tener identidad propia.</p>
<div class="table-scroll">
<table>
<thead>
<tr>
<th>Muestra</th>
<th>Tipo</th>
<th>Origen</th>
<th>Preparación</th>
<th>Condiciones</th>
</tr>
</thead>
<tbody>${d.samples.map(s => `<tr>
<td>
<strong>${esc(s.name)}</strong>${tagControl(d, 'sample', s.id, s.tags || [])}
<div class="meta">${s.id}</div>
</td>
<td>${esc(s.kind)}</td>
<td>${s.parent ? esc(sampleName(d, s.parent)) : 'Síntesis / registro principal'}</td>
<td>${esc(s.date || 'Por confirmar')}</td>
<td class="pre">${esc(s.conditions || '')}<br>${esc(s.notes || '')}</td>
</tr>`).join('')}</tbody>
</table>
</div>
</div>`;
  $('#derive').onclick = () => openAddActivity('preparacion_muestra', {
    record_id: d.id,
    sample_id: d.samples[0].id
  });
  bindTagControls(d);
}
function renderFiles() {
  const d = cur();
  viewHost().innerHTML = `<div class="card">
<div class="row between">
<h2>Archivos originales</h2>
<div class="row"><button id="wolframImports">Import para Wolfram</button><button id="upload" class="primary">＋ Añadir archivos</button></div>
</div>
<p class="notice">Las copias de trabajo están dentro de Biblioteca. La columna Origen permite rastrear el archivo anterior.</p>
<div class="table-scroll">
<table>
<thead>
<tr>
<th>Archivo</th>
<th>Seguimiento</th>
<th>Origen / integridad</th>
<th>
</th>
</tr>
</thead>
<tbody>${d.files.map(f => `<tr>
<td>${esc(f.name)}<div class="meta">${(f.bytes / 1024).toFixed(1)} KB · ${f.id}</div>${tagControl(d, 'file', f.id, f.tags || [])}
</td>
<td>${esc(d.events.find(e => e.id === f.event)?.kind)}</td>
<td class="meta">${esc(f.original || 'Carga GUI')}<details>
<summary>SHA-256 y ruta</summary>${f.sha256}<br>${esc(f.path)}</details>
</td>
<td>
<button class="small download" data-file="${f.id}">Abrir / descargar</button>
</td>
</tr>`).join('')}</tbody>
</table>
</div>
</div>`;
  $('#upload').onclick = () => attachFilesForm();
  $('#wolframImports').onclick = () => importBlocksForm(d);
  $$('.download').forEach(b => b.onclick = () => download('download?experiment=' + d.id + '&file=' + b.dataset.file, d.files.find(f => f.id === b.dataset.file).name));
  bindTagControls(d);
}
function importBlocksForm(d) {
  const sources = d.files.filter(f => (!f.role || f.role === 'notebook') && !/\.(nb|wl|wls)$/i.test(f.name)),
    checks = sources.map(f => `<label class="check"><input type="checkbox" data-import-file="${f.id}">${esc(f.name)} · ${esc(d.events.find(e => e.id === f.event)?.kind || 'Sin técnica')}</label>`).join('');
  modal(`<h2>Bloques Import para Wolfram</h2><p>Selecciona sólo los archivos que vas a usar. Se agrupan por técnica y fecha; no se reasignan a otra muestra.</p><div class="import-picker">${checks || '<p class="empty">Este registro aún no tiene archivos fuente.</p>'}</div><label>Vista previa<textarea id="importPreview" readonly rows="10" placeholder="Selecciona archivos para preparar el bloque."></textarea></label><p id="importStatus" role="status"></p>`, async () => {
    const textValue = $('#importPreview').value;
    if (!textValue) throw Error('Selecciona al menos un archivo.');
    try { await navigator.clipboard.writeText(textValue); }
    catch (_) { const field = $('#importPreview'); field.focus(); field.select(); document.execCommand('copy'); }
  }, 'Copiar bloque', false);
  const makeBlocks = () => {
    const groups = new Map();
    $$('[data-import-file]:checked').forEach(box => {
      const file = sources.find(f => f.id === box.dataset.importFile), event = d.events.find(e => e.id === file.event);
      if (!file || !event) return;
      const kindNames = { 'UV-Vis': 'UVVis', 'PL coloide': 'PL', 'PL película': 'PL', 'PLQY': 'PLQY', 'FTIR': 'FTIR', 'XPS': 'XPS', 'TEM': 'TEM', 'SAED': 'SAED', 'SEM': 'SEM', 'EDS': 'EDS' };
      const technique = kindNames[event.kind] || String(event.kind).replace(/[^A-Za-z0-9]/g, '') || 'Datos';
      const parts = (event.date || '').split('-'), month = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'][Number(parts[1]) - 1];
      const date = parts.length === 3 && month ? `${parts[2]}${month}${parts[0].slice(-2)}` : 'sinFecha';
      const key = technique + date;
      if (!groups.has(key)) groups.set(key, []);
      const path = state.root + '/' + d.folder + '/' + file.path;
      const note = event.kind === 'UV-Vis' ? String(event.notes || event.conditions || file.name).replace(/[\r\n]+/g, ' ').replace(/\*\)/g, '* )') : '';
      groups.get(key).push(`${note ? `(* ${note} *)\n` : ''}  Import[${JSON.stringify(path)}]`);
    });
    $('#importPreview').value = [...groups].map(([name, lines]) => `${name} = {\n${lines.join(',\n')}\n};`).join('\n\n');
    $('#importStatus').textContent = groups.size + ' grupo(s) · ' + $$('[data-import-file]:checked').length + ' archivo(s)';
  };
  $$('[data-import-file]').forEach(box => box.onchange = makeBlocks);
}
function renderWolfram() {
  const d = cur();
  viewHost().innerHTML = `<div class="two">
<div class="card">
<h2>Un notebook por experimento</h2>
<p>Abre <strong>Seguimiento.nb</strong> desde la carpeta indicada y evalúa la primera celda. La ficha y los seguimientos se cargan desde <code>experimento.json</code>.</p>
<p class="pre">${esc(state.root + '/' + d.folder + '/wolfram/Seguimiento.nb')}</p>
<p>Escribe tu análisis en <strong>analisis.wl</strong>. El organizador conserva ese archivo y tu notebook cuando añades seguimientos.</p>
<div class="row">
<button class="primary" id="openNotebook">Abrir notebook en Mathematica</button>
<button data-export="json">Exportar ficha JSON</button>
<button data-export="md">Exportar registro</button>
</div>
<p class="notice">El notebook depende de las rutas relativas de Biblioteca: ábrelo desde su carpeta, o copia toda Biblioteca. Descargar sólo el notebook no incluye los datos.</p>
</div>
<div class="card">
<h2>Funciones comunes</h2>
<div class="pre">DataSelectCol[data, colλ, colSeñal]\nImportSpectrum[ruta, colλ, colSeñal]\nSumRange[datos, λmin, λmax, blanco]\nPLQYcalc[paresX, paresR, Φref, nX, nRef]\nNormalizeSpectrum[datos]\nuvSingleFormat / plSingleFormat\nFitPLQY[pares]\ncsOleato (* lote / usos registrados *)</div>
<p class="notice">Se mantienen nombres y secciones de tus notebooks: Formatos, Funciones, UV-Vis, PL y PLQY. SumRange integra por trapecios, incluyendo Δλ; los valores antiguos calculados por suma no se modifican.</p>
</div>
</div>
<div class="card">
<h3>Historial del registro</h3>
<div id="history">Cargando…</div>
</div>`;
  $('#openNotebook').onclick = () => api('open', {
    id: d.id,
    which: 'notebook'
  }).catch(error);
  $$('[data-export]').forEach(b => b.onclick = () => download('export?id=' + d.id + '&which=' + b.dataset.export, d.name + (b.dataset.export === 'json' ? '.json' : '.md')));
  api('history?id=' + d.id).then(h => {
    if (tab !== 'wolfram' || cur()?.id !== d.id || !$('#history')) return;
    $('#history').innerHTML = '<div class="pre">' + h.slice(0, 30).map(x => esc(x.date + ' · ' + x.action)).join('\n') + '</div>';
  }).catch(error);
}
function genealogyCard(d) {
  const origins = d.precursor_links || [],
    children = state.experiments.filter(r => (r.precursor_links || []).some(p => p.record_id === d.id));
  return `<div class="card">
<div class="row between">
<h2>Genealogía del material</h2>
<button class="primary" id="newChild">＋ Síntesis a partir de este material</button>
</div>
<p class="meta">${esc(d.material_class || 'Clase por registrar')} · Lote: ${esc(d.lot || '—')} · ${esc(d.storage || '')}</p>${origins.length ? origins.map(p => `<p>← <button class="genealogy-jump" data-id="${esc(p.record_id)}">${esc(state.experiments.find(r => r.id === p.record_id)?.name || p.record_id)}</button> ${esc(p.role)} · ${esc(p.quantity ?? 'Cantidad sin registrar')} ${esc(p.unit)}</p>`).join('') : '<p class="notice">Sin otros precursores vinculados. Añádelos desde Editar ficha.</p>'}${children.map(c => `<p>→ <button class="genealogy-jump" data-id="${esc(c.id)}">${esc(c.name)}</button> · ${esc(c.date)}</p>`).join('')}${d.extra_parameters?.length ? `<h3>Parámetros adicionales</h3>
<table>
<tr>
<th>Sección</th>
<th>Parámetro</th>
<th>Valor</th>
<th>Unidad</th>
</tr>${d.extra_parameters.map(p => `<tr>
<td>${esc(p.section)}</td>
<td>${esc(p.name)}</td>
<td>${esc(p.value)}</td>
<td>${esc(p.unit)}</td>
</tr>`).join('')}</table>` : ''}</div>`;
}
function bindGenealogy(d) {
  if ($('#newChild')) $('#newChild').onclick = () => newMaterial('general', d);
  $$('.genealogy-jump').forEach(b => b.onclick = () => {
    if (!allowNavigation()) return;
    openRecord(b.dataset.id, 'events');
  });
}
