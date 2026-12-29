'use strict';

let pendingAttachments = null,
  lastNativeDrop = 0;
function characterizationForm(attach = false, initial = {}) {
  const d = cur();
  if (!d) return;
  openAddActivity('caracterizacion', {
    record_id: d.id,
    sample_id: initial.sample || d.samples[0].id,
    event_id: initial.id || '',
    kind: initial.kind,
    attach_after: attach
  });
}
async function openMeasurementWorkflow(d,e) {
  if(!e)return;
  mapRecord=d.id;screen='map';mapOptions.mode='tree';mapOptions.scope='branch';canvasFocus='e_'+d.id+'_'+e.id;
  await renderMap();
  const node=mapView?.model.nodes.find(n=>n.record_id===d.id&&n.event_ids?.includes(e.id));
  if(node)showCanvasDetail({...node,event_id:e.id});
}
function renderCharacterizations() {
  const d = cur();
  const events = [...d.events].sort((a, b) => (a.date || '9999').localeCompare(b.date || '9999') || (a.created || '').localeCompare(b.created || ''));
  let day = null;
  const entries = events.map(e => {
    const files = d.files.filter(f => f.event === e.id);
    const data = files.filter(f => !f.role && !/\.nb$/i.test(f.name));
    const notebooks = files.filter(f => /\.nb$/i.test(f.name));
    const originalFiles = files.filter(f => !f.role || f.role === 'notebook');
    const generatedFiles = files.filter(f => f.role && f.role !== 'notebook' && f.role !== 'preview');
    const preview = files.filter(f => f.role === 'preview').at(-1);
    const heading = day !== e.date ? `<h3 class="timeline-day">${displayDate(e.date)}</h3>` : '';
    day = e.date;
    const status = e.workflow_status || (data.length ? 'Medido · Raw Data' : 'Medido · sin datos');
    return `${heading}<details class="timeline-entry" id="event-${e.id}" data-event-id="${e.id}">
      <summary>
<span class="timeline-dot">
</span>
<strong>${esc(e.kind)}</strong>
<span class="timeline-sample">${esc(sampleName(d, e.sample))}</span>
<span class="file-state ${e.workflow_status === 'analizado' ? 'complete' : ''}">${esc(status)}</span>
<span class="timeline-file-count">${files.length} archivos</span>
</summary>
      <div class="entry-body">
        ${e.conditions ? `<p class="pre">${esc(e.conditions)}</p>` : ''}${e.notes ? `<p class="pre">${esc(e.notes)}</p>` : ''}
        ${tagControl(d, 'event', e.id, e.tags || [])}
        <p class="meta">${[e.instrument, e.operator, e.temperature !== '' && e.temperature != null ? e.temperature + ' °C' : '', e.excitation ? e.excitation + ' nm' : '', e.laser_source, e.laser_power ? e.laser_power + ' ' + e.laser_power_unit : '', e.laser_pulses, e.elapsed].filter(Boolean).map(esc).join(' · ')}</p>
        ${e.extra_parameters?.length ? `<div class="parameter-chips">${e.extra_parameters.map(p => `<span>${esc(p.name)}: ${esc(p.value)} ${esc(p.unit)}</span>`).join('')}</div>` : ''}
        <div class="row entry-actions">
<button class="eventFiles" data-event="${e.id}">Adjuntar archivos</button>
<button data-workflow-open="${e.id}">Cambiar estado</button>
<button title="Añadir seguimiento" aria-label="Añadir seguimiento" data-add-followup="${e.id}">＋</button>
<button title="Editar este seguimiento" aria-label="Editar este seguimiento" data-edit-followup="${e.id}">✎</button>
</div>
        <div class="attachment-chips">${originalFiles.map(f => `<button class="small open-attached" data-file="${f.id}" data-event="${e.id}">${esc(f.name)}</button>`).join('')}</div>
        ${files.some(f => /\.dm[34]$/i.test(f.name)) ? `<section class="tem-selection" data-tem-event="${e.id}" aria-label="Vista de imágenes TEM"><div class="tem-placeholder">Selecciona una imagen DM3 para ver su miniatura y acciones.</div></section>` : ''}
        ${preview ? `<figure class="preview">
<img alt="Gráfica de ${esc(e.kind)}" data-preview="${preview.id}">
<figcaption>${preview.preview_engine === 'wolfram' ? 'Gráfica del notebook · Wolfram' : 'Vista previa alternativa de los mismos datos'}</figcaption>
<label class="export-figure">Guardar gráfica como<select data-event-export="${preview.id}"><option value="">JPG, PNG, SVG o PDF…</option><option value="jpg">JPG</option><option value="png">PNG</option><option value="svg">SVG</option><option value="pdf">PDF</option></select></label>
</figure>` : ''}
        ${e.analyses?.map(a => `<p class="analysis-result">PLQY: <strong>${Number(a.result.percent).toFixed(2)} %</strong> · ${esc(a.input.source)}</p>`).join('') || ''}
        ${generatedFiles.length ? `<details class="trace-details">
<summary>Método y trazabilidad</summary>
<div class="attachment-chips">${generatedFiles.map(f => `<button class="small open-attached" data-file="${f.id}">${esc(f.name)}</button>`).join('')}</div>
</details>` : ''}
      </div>
</details>`;
  }).join('');
  viewHost().innerHTML = `<div class="timeline-list" data-timeline-record="${d.id}">
    <div class="timeline-origin">
<span class="timeline-dot">
</span>
<strong>${registryKind === 'precursors' ? 'Preparación del precursor' : 'Registro de síntesis'}</strong>
<span>${displayDate(d.date)}</span>${d.conditions ? `<p>${esc(d.conditions.length > 180 ? d.conditions.slice(0, 180) + '…' : d.conditions)}</p>` : ''}</div>
    ${entries || '<p class="empty">Sin seguimientos. Usa «Añadir seguimiento» para registrar la primera actividad.</p>'}
  </div>`;
  $$('.eventFiles').forEach(button => button.onclick = () => attachFilesForm(button.dataset.event));
  $$('[data-workflow-open]').forEach(button => button.onclick = () => openMeasurementWorkflow(d, d.events.find(e => e.id === button.dataset.workflowOpen)));
  $$('[data-add-followup]').forEach(button => button.onclick = () => characterizationForm(false, d.events.find(e => e.id === button.dataset.addFollowup)));
  $$('[data-edit-followup]').forEach(button => button.onclick = () => editCanvasNode({kind:'event',record_id:d.id,event_id:button.dataset.editFollowup}));
  $$('.open-attached').forEach(button => button.onclick = () => {
    const file = d.files.find(f => f.id === button.dataset.file);
    if (/\.dm[34]$/i.test(file?.name || '')) showTEMSelection(d, button.dataset.event, file);
    else openAttachment(d.id, button.dataset.file);
  });
  $$('[data-event-export]').forEach(select => select.onchange = () => {
    if (select.value) exportFigure(d, d.files.find(f => f.id === select.dataset.eventExport), select.value);
    select.value = '';
  });
  bindTagControls(d);
  $$('.timeline-entry').forEach(details => details.addEventListener('toggle', () => {
    if (details.open) loadPreviews(d);
  }));
}
async function showTEMSelection(d, eventId, file) {
  const host = document.querySelector(`[data-tem-event="${eventId}"]`);
  if (!host) return;
  const event = d.events.find(e => e.id === eventId);
  const figure = d.files.filter(f => f.event === eventId && f.role === 'preview').at(-1);
  host.innerHTML = `<div class="tem-detail"><div class="tem-image" aria-busy="true">Cargando miniatura…</div><div class="tem-info"><strong>${esc(file.name)}</strong><small>${esc(sampleName(d, event?.sample))} · ${displayDate(event?.date)}</small><div class="row"><button data-tem-open>Gwyddion</button><button data-tem-wolfram>Tratamiento Wolfram</button><button data-tem-reveal>Ubicación</button><button data-tem-report class="primary">Usar en reporte</button></div>${figure ? '<label>Exportar gráfica<select data-tem-export><option value="">Formato…</option><option>jpg</option><option>png</option><option>svg</option><option>pdf</option></select></label>' : '<small>Genera una gráfica para habilitar exportación JPG, PNG, SVG o PDF.</small>'}</div></div>`;
  const image = host.querySelector('.tem-image');
  try {
    const response = await fetch('/api/dm3-preview?experiment=' + encodeURIComponent(d.id) + '&file=' + encodeURIComponent(file.id), { headers: { 'X-Bitacora-Token': token } });
    if (!response.ok) throw Error((await response.json()).error || 'No se pudo preparar la miniatura.');
    image.innerHTML = `<img alt="Miniatura de ${esc(file.name)}">`;
    image.querySelector('img').src = URL.createObjectURL(await response.blob());
    image.removeAttribute('aria-busy');
  } catch (e) { image.textContent = e.message; }
  host.querySelector('[data-tem-open]').onclick = () => api('open-gwyddion', { id: d.id, file: file.id }).catch(error);
  host.querySelector('[data-tem-wolfram]').onclick = () => {
    api('open', { id: d.id, which: 'notebook' }).then(() => toast('Notebook del experimento abierto; trabaja en la sección TEM / SAED y conserva el vínculo con esta medición.')).catch(error);
  };
  host.querySelector('[data-tem-reveal]').onclick = () => api('open', { id: d.id, which: 'reveal', file: file.id }).catch(error);
  host.querySelector('[data-tem-report]').onclick = () => { screen = 'reports'; render(); };
  if (figure) host.querySelector('[data-tem-export]').onchange = e => {
    const format = e.target.value;
    if (format) exportFigure(d, figure, format);
    e.target.value = '';
  };
}
async function exportFigure(d, file, format) {
  try {
    const response = await fetch('/api/figure-export?experiment=' + encodeURIComponent(d.id) + '&file=' + encodeURIComponent(file.id) + '&format=' + format, { headers: { 'X-Bitacora-Token': token } });
    if (!response.ok) throw Error((await response.json()).error || 'No se pudo exportar la gráfica.');
    await saveBlob(await response.blob(), file.name.replace(/\.[^.]+$/, '') + '.' + format);
  } catch (e) { error(e); }
}
function eventOpts(value) {
  return opts(cur().events.map(e => [e.id, `${e.date || 'Sin fecha'} · ${e.kind} · ${sampleName(cur(), e.sample)}`]), value);
}
async function openAttachment(experiment, file) {
  try {
    if (state.desktop) {
      await api('open', {
        id: experiment,
        which: 'attachment',
        file
      });
      if (/\.nb$/i.test(state.experiments.find(d => d.id === experiment)?.files.find(f => f.id === file)?.name || '')) toast('Notebook abierto como copia editable. Adjunta tu versión editada para registrarla.');
    } else await download('download?experiment=' + experiment + '&file=' + file, state.experiments.find(d => d.id === experiment).files.find(f => f.id === file).name);
  } catch (e) {
    error(e);
  }
}
function notebookForm(event) {
  const d = cur(),
    e = d.events.find(e => e.id === event),
    files = d.files.filter(f => f.event === event && !f.role && /\.(txt|csv|tsv|xlsx|ssm)$/i.test(f.name));
  if (!files.length) {
    toast('Adjunta primero una tabla de datos; consulta Ayuda / Formatos.');
    attachFilesForm(event);
    return;
  }
  modal(`<h2>Notebook estándar · ${esc(e.kind)}</h2>
<p>Selecciona datos de esta caracterización. Todas las series se grafican juntas; las cabeceras se utilizan como leyendas.</p>${files.map(f => `<label class="check">
<input type="checkbox" name="sources" value="${f.id}" checked>${esc(f.name)}</label>`).join('')}<div class="grid topgap">
<label>Formato de columnas<select name="layout">
<option value="shared">X compartida · x,A,B,N</option>
<option value="pairs">Pares · A_x,A_y,B_x,B_y</option>
</select>
</label>${input('sheet', 'Hoja XLSX (vacío = primera)')}${input('x_label', 'Etiqueta X', e.kind === 'PLQY' ? 'Absorbancia en λexc' : ['UV-Vis', 'PL coloide'].includes(e.kind) ? 'Longitud de onda (nm)' : 'X (unidad)')}${input('y_label', 'Etiqueta Y', e.kind === 'UV-Vis' ? 'Absorbancia' : e.kind === 'PLQY' ? 'PL integrada (señal·nm)' : e.kind === 'PL coloide' ? 'Intensidad PL (u. a.)' : 'Señal (unidad)')}</div>
<p class="notice">Frame → True, marco y escalas negros, etiquetas negras en negrita, leyenda a la derecha y arriba. No se suaviza ni normaliza. Para XPS u otra técnica cambia las etiquetas y unidades. PLQY: esta gráfica muestra los pares; el cálculo con Rodamina B sigue en PLQY.</p>
<p>Se conservará cada versión; el notebook contiene los datos y el código, sin depender de rutas externas.</p>
<button type="button" id="nbHelp">Ver formatos y ejemplos</button>
<p id="nbProgress" role="status">
</p>`, async f => {
    $('#nbProgress').textContent = 'Generando notebook e imagen en Wolfram…';
    const out = await api('notebook', {
      experiment: d.id,
      event,
      files: f.getAll('sources'),
      layout: f.get('layout'),
      sheet: f.get('sheet'),
      x_label: f.get('x_label'),
      y_label: f.get('y_label')
    });
    tab = 'events';
    if (screen === 'map') canvasFocus = 'e_' + d.id + '_' + event;
    toast(out.note);
  }, 'Generar notebook y vista previa');
  $('#nbHelp').onclick = () => {
    $('#modal').close();
    renderHelp();
  };
}
function attachFilesForm(event, mediaOnly = false, markRaw = false) {
  const d = cur();
  if (d && pendingAttachments && !pendingAttachments.record) pendingAttachments.record = d.id;
  if (!d) {
    toast('Selecciona o crea un material para adjuntar los archivos.');
    return;
  }
  if (!d.events.length) {
    characterizationForm(true);
    return;
  }
  let pending = pendingAttachments?.record === d.id ? pendingAttachments : null;
  let grant = pending?.grant || null,
    files = pending?.files || [];
  modal(`<h2>${mediaOnly ? 'Adjuntar evidencia visual' : 'Adjuntar archivos al seguimiento'}</h2>
<label>Seguimiento de destino<select name="event">${eventOpts(event)}</select>
</label>
<button type="button" id="createAttachEvent" class="topgap">＋ Crear otra caracterización</button>
<p>${mediaOnly ? 'Adjunta fotos o videos del proceso; se copian y quedan vinculados a este seguimiento.' : 'Se copian los originales y se verifica su integridad. Puedes adjuntar datos, imágenes e informes.'}</p>
<div class="dropzone">
<strong>Arrastra archivos a esta ventana</strong>
<p>o utiliza el botón para buscarlos en tu computadora.</p>${state.desktop ? '<button type="button" id="chooseNative" class="primary">📎 Seleccionar archivos…</button>' : '<input name="uploads" type="file" multiple>'}<p class="pre" id="selectedNative">${esc(pending?.names?.join('\n') || files.map(f => f.name).join('\n') || 'Sin archivos seleccionados.')}</p>
</div>`, async f => {
    const names = grant ? (pendingAttachments?.names || []) : (files.length ? files.map(file=>file.name) : Array.from($('[name=uploads]')?.files || []).map(file=>file.name));
    if(mediaOnly && (!names.length || names.some(name=>! /\.(png|jpe?g|gif|webp|tif?f|bmp|mp4|mov|avi|mkv|webm)$/i.test(name)))) throw Error('Para evidencia selecciona únicamente fotos o videos.');
    if (grant) await (await desktopAPI()).import_selected(d.id, f.get('event'), grant);else {
      if (!files.length) files = Array.from($('[name=uploads]')?.files || []);
      if (!files.length) throw Error('Pulsa Seleccionar archivos o arrástralos a esta ventana.');
      if (files.reduce((n, f) => n + f.size, 0) > 32 * 1024 * 1024) throw Error('Para archivos grandes utiliza Seleccionar archivos en la app de escritorio.');
      const encoded = [];
      for (const file of files) {
        const content = await new Promise((resolve, reject) => {
          const r = new FileReader();
          r.onload = () => resolve(r.result.split(',')[1]);
          r.onerror = () => reject(Error('No se pudo leer ' + file.name));
          r.readAsDataURL(file);
        });
        encoded.push({
          name: file.name,
          content
        });
      }
      await api('upload-batch', {
        experiment: d.id,
        event: f.get('event'),
        files: encoded
      });
    }
    if(markRaw) await api('measurement-workflow',{experiment:d.id,event:f.get('event'),status:'medido (Raw Data)'});
    pendingAttachments = null;
    tab = 'events';
    if (screen === 'map') canvasFocus = 'e_' + d.id + '_' + f.get('event');
  }, 'Copiar y registrar');
  $('#createAttachEvent').onclick = () => {
    $('#modal').close();
    characterizationForm(true);
  };
  if ($('#chooseNative')) $('#chooseNative').onclick = async () => {
    const b = $('#chooseNative');
    b.disabled = true;
    try {
      const chosen = await (await desktopAPI()).choose_files();
      if (!chosen.cancelled) {
        grant = chosen.grant;
        files = [];
        pendingAttachments = {
          ...chosen,
          record: d.id
        };
        $('#selectedNative').textContent = chosen.names.join('\n');
        $('#dialogForm').dataset.dirty = 'true';
      }
    } catch (e) {
      error(e);
    } finally {
      b.disabled = false;
    }
  };
  window.acceptDropIntoModal = payload => {
    grant = payload.grant || null;
    files = payload.files || [];
    $('#selectedNative').textContent = (payload.names || files.map(f => f.name)).join('\n');
    $('#dialogForm').dataset.dirty = 'true';
  };
}
function queueAttachments(payload) {
  if (!payload.grant && !payload.files?.length) {
    toast('Arrastra archivos locales o pulsa Adjuntar archivos.');
    return;
  }
  pendingAttachments = {
    ...payload,
    record: cur()?.id
  };
  if ($('#modal').open && $('#selectedNative') && window.acceptDropIntoModal) {
    window.acceptDropIntoModal(payload);
    return;
  }
  if (window.hasUnsavedChanges() || $('#modal').open) {
    toast('Archivos preparados. Guarda o cancela el formulario y pulsa Adjuntar archivos.');
    return;
  }
  attachFilesForm();
}
// Entrada del puente GTK: conserva la selección nativa sin exponer rutas al JavaScript.
function receiveNativeDrop(payload) {
  lastNativeDrop = Date.now();
  queueAttachments(payload);
}
function receiveBrowserDrop(files) {
  const at = Date.now();
  setTimeout(() => {
    if (lastNativeDrop >= at - 250) return;
    queueAttachments({
      files: Array.from(files)
    });
  }, state?.desktop ? 500 : 0);
}
async function loadPreviews(d) {
  for (const img of viewHost().querySelectorAll('img[data-preview]')) {
    if (!img.closest('.timeline-entry')?.open || img.dataset.loading) continue;
    img.dataset.loading = 'true';
    try {
      const r = await fetch('/api/preview?experiment=' + d.id + '&file=' + img.dataset.preview, {
        headers: {
          'X-Bitacora-Token': token
        }
      });
      if (!r.ok) throw Error('No se pudo cargar la gráfica.');
      const url = URL.createObjectURL(await r.blob());
      img.onload = img.onerror = () => URL.revokeObjectURL(url);
      if (document.body.contains(img)) img.src = url;else URL.revokeObjectURL(url);
    } catch (e) {
      img.alt = e.message;
    }
  }
}
for (const type of ['dragover', 'drop']) document.addEventListener(type, event => {
  event.preventDefault();
  if (type === 'drop') receiveBrowserDrop(event.dataTransfer?.files || []);
}, true);
