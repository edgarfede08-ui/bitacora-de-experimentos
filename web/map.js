'use strict';

let mapOptions = {
  selected: '',
  search: '',
  mode: 'tree',
  include_files: false,
  scope: 'branch'
};
let mapRecord = null;
let mapView = null,
  mapRequest = 0,
  canvasFocus = null,
  canvasNode = null,
  canvasLayout = null,
  layoutPending = null,
  layoutSaving = false;
function renderMap() {
  $('#title').textContent = 'Mapa de síntesis';
  $('#tabs').innerHTML = '';
  $('#content').innerHTML = `<div class="canvas-shell">
   <iframe id="mapFrame" title="Lienzo Archify de síntesis" sandbox="allow-scripts" referrerpolicy="no-referrer"></iframe>
   <div class="canvas-top-left"><button id="canvasMenu" class="canvas-bubble" title="Síntesis y navegación" aria-label="Abrir lista de síntesis" aria-expanded="false">☰</button><button id="canvasAdd" class="canvas-add"><span>＋</span> Añadir</button><span id="canvasSelectionLabel" class="canvas-current"></span></div>
   <div class="canvas-top-right"><input id="canvasSearch" type="search" placeholder="Buscar en el mapa…" aria-label="Buscar en el mapa"><button id="canvasRefresh" title="Actualizar">↻</button><button id="canvasMore" title="Opciones del mapa">•••</button></div>
   <div id="canvasSearchResults" class="canvas-search-results" hidden></div>
   <div id="canvasAddMenu" class="canvas-popup add-menu" hidden></div>
   <div id="canvasMoreMenu" class="canvas-popup canvas-more" hidden><button id="canvasSaveHTML">Guardar mapa HTML</button><button id="canvasExportDiagram">Exportar timeline SVG / PDF</button><label class="check"><input id="mapFiles" type="checkbox" ${mapOptions.include_files ? 'checked' : ''}>Mostrar archivos</label><button id="canvasReset">Restablecer posiciones visuales</button><button id="canvasHelp">Ayuda y formatos</button></div>
   <section id="canvasDrawer" class="canvas-drawer" aria-label="Lista de síntesis" hidden><div class="drawer-heading"><h2>Síntesis</h2><button id="drawerClose" aria-label="Cerrar lista">×</button></div><div class="drawer-filters"><input id="drawerSearch" type="search" placeholder="Buscar síntesis…"><select id="drawerKind"><option value="syntheses">Síntesis</option><option value="precursors">Precursores</option><option value="materials">Materiales</option><option value="references">Referencias</option><option value="all">Todos los registros</option></select></div><div class="drawer-list table-scroll"><table><thead><tr><th>Registro</th><th>Fecha</th></tr></thead><tbody id="drawerRows"></tbody></table></div></section>
   <div class="canvas-tools" role="toolbar" aria-label="Herramientas de lienzo"><button id="canvasSelect" class="active" title="Selección · arrastra para seleccionar varios" aria-label="Seleccionar">↖</button><button id="canvasHand" title="Mano · arrastrar lienzo" aria-label="Mover lienzo"><svg viewBox="0 0 24 24" width="23" height="23" aria-hidden="true"><path d="M8 12V5a1.5 1.5 0 0 1 3 0v6-7a1.5 1.5 0 0 1 3 0v7-5a1.5 1.5 0 0 1 3 0v6-3a1.5 1.5 0 0 1 3 0v6c0 5-3 7-7 7-3 0-4-1-6-4l-3-4a1.5 1.5 0 0 1 2-2l2 2Z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/></svg></button></div>
   <section id="canvasDetail" class="canvas-detail" hidden></section>
   <div class="canvas-bottom-left"><span id="mapStatus" role="status">Preparando mapa Archify…</span><span class="canvas-hint">Espacio + arrastrar · botón derecho para mover</span></div>
   <div class="canvas-bottom-right"><select id="mapMode" aria-label="Vista del mapa">${opts([['tree', 'Ramas'], ['timeline', 'Por fecha']], mapOptions.mode)}</select><button id="mapMinus" aria-label="Alejar">−</button><span id="mapScale">85 %</span><button id="mapPlus" aria-label="Acercar">＋</button><button id="mapFit" title="Encajar mapa">⤢</button></div>
   <div id="canvasContext" class="canvas-popup context-menu" hidden></div>
 </div>`;
  mapView = null;
  canvasNode = null;
  $('#canvasMenu').onclick = () => {
    const drawer = $('#canvasDrawer');
    drawer.hidden = !drawer.hidden;
    $('#canvasMenu').setAttribute('aria-expanded', String(!drawer.hidden));
    if (!drawer.hidden) renderCanvasList();
  };
  $('#drawerClose').onclick = () => {
    $('#canvasDrawer').hidden = true;
    $('#canvasMenu').setAttribute('aria-expanded', 'false');
  };
  $('#drawerSearch').oninput = renderCanvasList;
  $('#drawerKind').onchange = renderCanvasList;
  $('#canvasAdd').onclick = () => {
    const menu = $('#canvasAddMenu');
    menu.hidden = !menu.hidden;
    if (!menu.hidden) renderAddMenu();
  };
  $('#canvasMore').onclick = () => $('#canvasMoreMenu').hidden = !$('#canvasMoreMenu').hidden;
  $('#canvasHelp').onclick = () => $('#help').click();
  $('#canvasRefresh').onclick = () => loadMap();
  $('#canvasSaveHTML').onclick = () => {
    if (mapView) saveBlob(new Blob([mapView.html], {
      type: 'text/html'
    }), 'Bitacora-mapa-' + today() + '.html');
  };
  $('#canvasExportDiagram').onclick = () => exportTimeline(mapRecord).catch(error);
  $('#canvasReset').onclick = () => {
    sendCanvas('reset');
    $('#canvasMoreMenu').hidden = true;
  };
  $('#mapFiles').onchange = () => {
    mapOptions.include_files = $('#mapFiles').checked;
    loadMap();
  };
  $('#mapMode').onchange = () => {
    mapOptions.mode = $('#mapMode').value;
    loadMap();
  };
  for (const [id, command] of [['mapMinus', 'out'], ['mapPlus', 'in'], ['mapFit', 'fit']]) $('#' + id).onclick = () => sendCanvas(command);
  $('#canvasSelect').onclick = () => setCanvasTool('select');
  $('#canvasHand').onclick = () => setCanvasTool('hand');
  $('#canvasSearch').oninput = searchCanvas;
  return loadMap();
}
function sendCanvas(command, extra = {}) {
  $('#mapFrame')?.contentWindow.postMessage({
    type: 'bitacora-map-command',
    command,
    ...extra
  }, '*');
}
function setCanvasTool(tool) {
  sendCanvas('tool', {
    tool
  });
  $('#canvasSelect').classList.toggle('active', tool === 'select');
  $('#canvasHand').classList.toggle('active', tool === 'hand');
}
function renderAddMenu() {
  const menu = $('#canvasAddMenu');
  menu.innerHTML = (state.activity_types || []).map(a => `<button data-add-activity="${esc(a.id)}">${esc(a.label)}</button>`).join('') + '<button data-add-activity="otro">Otro…</button>';
  menu.querySelectorAll('button').forEach(button => button.onclick = () => {
    menu.hidden = true;
    openAddActivity(button.dataset.addActivity, contextForNode(canvasNode));
  });
}
function renderCanvasList() {
  const q = $('#drawerSearch').value.toLowerCase(),
    kind = $('#drawerKind').value;
  const rows = journalRecords().filter(d => kind === 'all' || recordBelongsTo(d, kind)).filter(d => (d.name + ' ' + d.compound + ' ' + d.date).toLowerCase().includes(q)).sort((a, b) => b.date.localeCompare(a.date));
  $('#drawerRows').innerHTML = rows.map(d => `<tr data-canvas-record="${d.id}" class="${d.id === selected ? 'selected' : ''}" tabindex="0"><td><strong>${esc(d.name)}</strong><small>${d.events.length} seguimientos</small></td><td>${esc(d.date || 'Sin fecha')}</td></tr>`).join('') || '<tr><td colspan="2" class="empty">Sin coincidencias</td></tr>';
  $$('#drawerRows [data-canvas-record]').forEach(row => {
    const choose = () => {
      selected = row.dataset.canvasRecord;
      mapRecord = selected;
      canvasFocus = 'r_' + selected;
      loadMap();
      $('#canvasDrawer').hidden = true;
      $('#canvasMenu').setAttribute('aria-expanded', 'false');
    };
    row.onclick = choose;
    row.onkeydown = e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        choose();
      }
    };
  });
}
function contextForNode(node) {
  if (!node) return cur() ? {
    record_id: cur().id,
    sample_id: cur().samples[0]?.id,
    event_id: ''
  } : {};
  const d = state.experiments.find(d => d.id === node.record_id);
  if (!d) return {};
  const file = node.file_id && d.files.find(f => f.id === node.file_id);
  const e = d.events.find(e => e.id === (node.event_id || file?.event));
  return {
    record_id: d.id,
    sample_id: e?.output_sample_id || node.sample_id || e?.sample || d.samples[0]?.id,
    event_id: e && (e.output_sample_id || e.sample) === (e?.output_sample_id || node.sample_id || e?.sample) ? e.id : ''
  };
}
function showCanvasDetail(node) {
  canvasNode = node;
  selected = node.record_id;
  const d = state.experiments.find(d => d.id === node.record_id),
    e = d?.events.find(e => e.id === node.event_id);
  $('#canvasSelectionLabel').textContent = d?.name || 'Síntesis y seguimiento';
  const panel = $('#canvasDetail');
  panel.hidden = false;
  panel.innerHTML = `<div class="drawer-heading"><span class="badge">${esc(node.kind === 'record' ? node.category === 'archivo' ? 'Archivo por revisar' : node.category === 'referencia' ? 'Referencia' : 'Síntesis / material' : node.activity_type || node.kind)}</span><button id="canvasDetailClose" aria-label="Cerrar detalle">×</button></div><h2>${esc(node.title)}</h2><p class="meta">${displayDate(node.date)}</p>${node.origin_mode === 'as_received' ? '<span class="origin-badge">As received</span>' : ''}<p class="pre">${esc(node.observation || node.detail || 'Sin observaciones registradas.')}</p>${e ? `<p class="meta">${d.files.filter(f => f.event === e.id).length} archivos adjuntos</p>` : ''}<div class="detail-actions"><button class="primary" id="canvasAddFrom">＋ Añadir desde aquí</button><button id="canvasOpenRecord">Abrir seguimiento</button><button id="canvasAttach">Subir data</button><button id="canvasExtension">Crear gráfico / análisis base</button><button id="canvasOrganize">Organizar muestras y fechas</button></div>`;
  const preview = e && d.files.filter(f => f.event === e.id && f.role === 'preview').at(-1);
  if (preview) {
    panel.insertAdjacentHTML('beforeend', '<figure class="preview"><img id="canvasPreview" alt="Gráfica del seguimiento"><figcaption>Vista del notebook</figcaption></figure>');
    loadCanvasPreview(d.id, preview.id);
  }
  if (e) renderMeasurementWorkflow(panel, node, d, e);
  if (!e && node.kind === 'record' && node.protocol_media) {
    panel.insertAdjacentHTML('beforeend', `<section class="measurement-workflow"><h3>Estado de evidencia del proceso</h3><p>Estado actual: <strong>${esc(d.workflow_status || 'Sin evidencia registrada')}</strong></p><button id="recordEvidenced" class="primary">Marcar como Evidenciado</button><button id="recordEvidenceFiles">Adjuntar fotos o videos</button></section>`);
    $('#recordEvidenced').onclick=async()=>{try{await api('measurement-workflow',{experiment:d.id,record:true,action:'status',status:'Evidenciado'});state=await api('state');await loadMap();showCanvasDetail(node);}catch(err){error(err);}};
    $('#recordEvidenceFiles').onclick=()=>protocolMediaForm(d.id);
  }
  $('#canvasOrganize').onclick = () => organizeRecord(d.id);
  if (node.ticket_rows?.length) panel.insertAdjacentHTML('beforeend', ticketTable(node));
  if (node.replicates > 1) {
    panel.insertAdjacentHTML('beforeend', '<button id="canvasReplicas">Ver ' + node.replicates + ' adquisiciones</button>');
    $('#canvasReplicas').onclick = () => showReplicas(node).catch(error);
  }
  $('#canvasDetailClose').onclick = () => panel.hidden = true;
  $('#canvasAddFrom').onclick = () => openAddActivity('caracterizacion', contextForNode(node));
  $('#canvasOpenRecord').onclick = () => openCanvasRecord(node);
  $('#canvasAttach').onclick = () => node.protocol_media ? protocolMediaForm(d.id) : attachFilesForm(e?.id);
  $('#canvasExtension').hidden = !!node.protocol_media;
  if(e) {$('#canvasAttach').hidden=true;$('#canvasExtension').hidden=e.workflow_status!=='análisis en proceso';}
  $('#canvasExtension').onclick = () => extensionForm(d.id, e?.id);
}
const measurementStates = ['medido (no data attach)', 'medido (Raw Data)', 'análisis en proceso', 'analizado', 'análisis incompleta', 'no requiere análisis', 'Evidenciado'];
function renderMeasurementWorkflow(panel, node, d, e) {
  const files = d.files.filter(f => f.event === e.id);
  const rawFiles = files.filter(f => !f.role && !f.name.toLowerCase().endsWith('.nb'));
  const inferred = e.workflow_status || (rawFiles.length ? 'medido (Raw Data)' : 'medido (no data attach)');
  const statusNames = {'medido (no data attach)':'Medido · sin datos adjuntos','medido (Raw Data)':'Medido · Raw Data','análisis en proceso':'Análisis en proceso','analizado':'Analizado','análisis incompleta':'Análisis incompleta','no requiere análisis':'No requiere análisis','Evidenciado':'Evidenciado'};
  panel.insertAdjacentHTML('beforeend', `<section class="measurement-workflow"><h3>Seguimiento de la medición</h3>${node.event_ids?.length > 1 ? `<label>Adquisición<select id="workflowEvent">${node.event_ids.map(id => {const x=d.events.find(item=>item.id===id);return `<option value="${esc(id)}" ${id===e.id?'selected':''}>${esc(x?.name||x?.kind||id)} · ${esc(x?.date||'Sin fecha')}</option>`;}).join('')}</select></label>` : ''}<p>Estado actual: <strong>${esc(statusNames[inferred] || inferred)}</strong></p><label>Cambiar estado<select id="workflowStatus">${opts(measurementStates.map(s=>[s,statusNames[s]]), inferred)}</select></label><div id="workflowExtra"></div><button class="primary" id="workflowSave">Guardar estado</button><div class="detail-actions workflow-actions"><button id="workflowAddData">Añadir Raw Data</button><button id="workflowRaw" ${rawFiles.length?'':'disabled'}>Ver / localizar Raw Data</button><button id="workflowNotebook">Abrir notebook de análisis</button><button id="workflowOutput">Adjuntar resultado o evidencia</button></div>${e.workflow_status === 'analizado' ? '<div class="detail-actions"><button id="workflowAgain">Analizar nuevamente</button><button id="workflowContinue">Partir del análisis realizado</button></div>' : ''}${e.analysis_history?.length ? `<details><summary>Análisis anteriores conservados (${e.analysis_history.length})</summary><p>Los datos y archivos de análisis anteriores permanecen vinculados a sus seguimientos originales.</p></details>` : ''}</section>`);
  const eventSelect = $('#workflowEvent');
  if (eventSelect) eventSelect.onchange = () => showCanvasDetail({...node,event_id:eventSelect.value});
  const status = $('#workflowStatus'), extra = $('#workflowExtra');
  const updateExtra = () => {
    const value=status.value;
    extra.innerHTML = value === 'análisis incompleta' ? `<label>Descripción de la medición<textarea id="workflowDescription" required>${esc(e.incomplete_description||'')}</textarea></label><label>¿Por qué está incompleta?<textarea id="workflowReason" required>${esc(e.incomplete_reason||'')}</textarea></label>` : value === 'analizado' ? '<p class="notice">Puedes adjuntar la gráfica, imagen o archivo del resultado. Es opcional aquí y quedará disponible para reportes.</p>' : value === 'Evidenciado' ? '<p class="notice">Adjunta fotos o videos que documenten el proceso o la síntesis.</p>' : value === 'medido (Raw Data)' ? '<p class="notice">Añade los datos crudos para poder abrirlos y localizar su carpeta.</p>' : value === 'análisis en proceso' ? '<p class="notice">Se conservará el notebook y se habilitará acceso a la carpeta de datos.</p>' : '';
  };
  status.onchange=updateExtra; updateExtra();
  $('#workflowAddData').hidden=inferred!=='medido (no data attach)';
  $('#workflowRaw').hidden=!['medido (Raw Data)','análisis en proceso','análisis incompleta'].includes(inferred);
  $('#workflowNotebook').hidden=inferred!=='análisis en proceso';
  $('#workflowOutput').hidden=!['analizado','no requiere análisis','Evidenciado'].includes(inferred);
  $('#workflowAddData').onclick=()=>attachFilesForm(e.id,false,true);
  $('#workflowSave').onclick=async()=>{
    try {
      const body={experiment:d.id,event:e.id,status:status.value};
      if(status.value==='análisis incompleta') {body.description=$('#workflowDescription').value.trim();body.reason=$('#workflowReason').value.trim();}
      await api('measurement-workflow',body);state=await api('state');await loadMap();const n=mapView?.model.nodes.find(x=>x.record_id===d.id&&x.event_ids?.includes(e.id));if(n)showCanvasDetail({...n,event_id:e.id});
      if(status.value==='analizado'||status.value==='Evidenciado') {const attach=window.confirm(status.value==='analizado'?'¿Quieres adjuntar ahora la gráfica, imagen o archivo del resultado?':'¿Quieres adjuntar ahora fotos o videos de evidencia?');if(attach)attachFilesForm(e.id,status.value==='Evidenciado');}
    } catch(err){error(err);}
  };
  if(rawFiles.length) $('#workflowRaw').onclick=()=>openCardFiles({...node,event_ids:[e.id],data_ids:rawFiles.map(f=>f.id)},'data').catch(error);
  $('#workflowNotebook').onclick=()=>openCardFiles({...node,event_id:e.id,event_ids:[e.id]},'notebook').catch(error);
  $('#workflowOutput').onclick=()=>inferred==='Evidenciado'&&e.activity_type==='sintesis'?protocolMediaForm(d.id):attachFilesForm(e.id,inferred==='Evidenciado');
  if($('#workflowAgain')) $('#workflowAgain').onclick=()=>measurementRepeatForm(d,e);
  if($('#workflowContinue')) $('#workflowContinue').onclick=async()=>{try{await api('measurement-workflow',{experiment:d.id,event:e.id,action:'continue'});state=await api('state');await loadMap();const n=mapView?.model.nodes.find(x=>x.record_id===d.id&&x.event_ids?.includes(e.id));if(n)showCanvasDetail({...n,event_id:e.id});toast('Continuación creada; los datos anteriores siguen vinculados.');}catch(err){error(err);}};
}
function measurementRepeatForm(d,e) {
  let saved=false;
  modal(`<h2>Analizar nuevamente</h2><p>El seguimiento anterior y sus archivos se conservan. Elige cómo registrar esta nueva medición.</p><label>Tipo<select name="mode">${opts([['duplicado','Duplicado'],['triplicado','Triplicado'],['repetición por desperfecto','Repetición por desperfecto']],'duplicado')}</select></label><label>Fecha de la nueva medición<input name="date" type="date" value="${today()}" required></label><label id="repeatReasonLabel">Motivo / desperfecto<textarea name="reason" placeholder="Opcional para duplicado o triplicado"></textarea></label>`,async f=>{await api('measurement-workflow',{experiment:d.id,event:e.id,action:'repeat',mode:f.get('mode'),date:f.get('date'),reason:f.get('reason')});saved=true;},'Crear seguimiento repetido',true,async()=>{if(saved){state=await api('state');await loadMap();toast('Nueva medición creada; el análisis anterior se conserva.');}});
  const mode=$('#dialogForm [name=mode]'),reason=$('#dialogForm [name=reason]');
  mode.onchange=()=>{const required=mode.value==='repetición por desperfecto';reason.required=required;reason.placeholder=required?'Describe el desperfecto que obliga a repetir la medición.':'Opcional para duplicado o triplicado';};
}
function openCanvasRecord(node) {
  openRecord(node.record_id, 'events');
  if (node.event_id) {
    const entry = document.getElementById('event-' + node.event_id);
    if (entry) {
      entry.open = true;
      entry.scrollIntoView({
        block: 'nearest'
      });
    }
  }
}
function searchCanvas() {
  const q = $('#canvasSearch').value.toLowerCase().trim(),
    results = $('#canvasSearchResults');
  if (!q) {
    results.hidden = true;
    return;
  }
  const nodes = (mapView?.model.nodes || []).filter(n => (n.title + ' ' + n.detail + ' ' + n.date).toLowerCase().includes(q)).slice(0, 25);
  results.hidden = false;
  results.innerHTML = nodes.map(n => `<button data-focus="${n.id}"><strong>${esc(n.title)}</strong><small>${esc(n.date || 'Sin fecha')}</small></button>`).join('') || '<p>Sin coincidencias</p>';
  results.querySelectorAll('button').forEach(b => b.onclick = () => {
    results.hidden = true;
    sendCanvas('focus', {
      id: b.dataset.focus
    });
  });
}
function showCanvasContext(message) {
  const menu = $('#canvasContext'),
    node = mapView?.model.nodes.find(n => n.id === message.id);
  if (node) {
    canvasNode = node;
    selected = node.record_id;
  }
  menu.hidden = false;
  menu.style.left = Math.min(message.x, innerWidth - 245) + 'px';
  menu.style.top = Math.min(message.y, innerHeight - 270) + 'px';
  menu.innerHTML = `<small>${esc(node?.title || 'Lienzo')}</small><button data-action="add">＋ Añadir desde aquí</button>${node ? '<button data-action="open">Abrir seguimiento</button><button data-action="attach">Adjuntar archivos</button>' : ''}<button data-action="center">Centrar vista</button>`;
  menu.querySelectorAll('button').forEach(b => b.onclick = () => {
    menu.hidden = true;
    if (b.dataset.action === 'add') openAddActivity(node ? 'caracterizacion' : 'sintesis', contextForNode(node));
    if (b.dataset.action === 'open') openCanvasRecord(node);
    if (b.dataset.action === 'attach') attachFilesForm(node.event_id);
    if (b.dataset.action === 'center') sendCanvas('center', {
      id: node?.id
    });
  });
}
async function loadMap() {
  const request = ++mapRequest;
  $('#canvasRefresh').disabled = true;
  $('#mapStatus').textContent = 'Preparando mapa Archify…';
  mapOptions = {
    ...mapOptions,
    selected: mapRecord,
    journal_id: state.journals?.active,
    scope: 'branch',
    search: ''
  };
  const records = journalRecords();
  if (!records.some(r => r.id === mapRecord)) {
    const syntheses = records.filter(r => r.category === 'sintesis' && r.origin_mode !== 'as_received');
    mapRecord = [...(syntheses.length ? syntheses : records)].sort((a, b) => (b.created || '').localeCompare(a.created || '') || b.date.localeCompare(a.date) || b.id.localeCompare(a.id))[0]?.id || '';
  }
  mapOptions.selected = mapRecord;
  $('#canvasSelectionLabel').textContent = records.find(r => r.id === mapRecord)?.name || 'Añade tu primera síntesis';
  const key = 'cards-v2:' + state.journals.active + ':' + (mapRecord || 'empty') + ':' + mapOptions.mode;
  try {
    const [result, layout] = await Promise.all([api('map', mapOptions), api('canvas-layout?key=' + key)]);
    if (screen !== 'map' || request !== mapRequest) return;
    if (canvasFocus && !result.model.nodes.some(n => n.id === canvasFocus)) {
      const match = result.model.nodes.find(n => n.event_ids?.some(e => canvasFocus === 'e_' + n.record_id + '_' + e));
      if (match) canvasFocus = match.id;
    }
    mapView = {
      ...result,
      viewId: request
    };
    canvasLayout = {
      ...layout,
      key
    };
    $('#mapFrame').dataset.ready = 'false';
    $('#mapFrame').dataset.initialized = 'false';
    $('#mapFrame').srcdoc = result.html;
    $('#mapStatus').textContent = `${result.model.record_count} síntesis / materiales · ${result.model.nodes.length} tarjetas${result.model.undated ? ' · ' + result.model.undated + ' sin fecha' : ''}`;
  } catch (e) {
    if (screen === 'map' && request === mapRequest) $('#mapStatus').textContent = e.message;
  } finally {
    if (screen === 'map' && request === mapRequest) $('#canvasRefresh').disabled = false;
  }
}
async function persistCanvasLayout(payload) {
  layoutPending = {
    ...payload,
    key: canvasLayout?.key
  };
  if (layoutSaving) return;
  layoutSaving = true;
  try {
    while (layoutPending) {
      const next = layoutPending;
      layoutPending = null;
      if (!canvasLayout || next.key !== canvasLayout.key) continue;
      const saved = await api('canvas-layout', {
        ...next,
        _revision: canvasLayout._revision
      });
      if (canvasLayout?.key === next.key) canvasLayout = {
        ...saved,
        key: next.key
      };
    }
  } catch (e) {
    layoutPending = null;
    toast('No se pudo guardar la disposición: ' + e.message);
  } finally {
    layoutSaving = false;
  }
}
window.addEventListener('message', event => {
  const frame = $('#mapFrame');
  if (screen !== 'map' || !frame || event.source !== frame.contentWindow || !event.data || typeof event.data !== 'object') return;
  const m = event.data;
  if (m.type === 'bitacora-map-ready') {
    frame.dataset.ready = 'true';
    const latest = journalRecords().find(d => d.id === mapRecord);
    const requestedFocus = canvasFocus;
    sendCanvas('init', {
      viewId: mapView.viewId,
      layout: canvasFocus ? {
        ...canvasLayout,
        camera: null
      } : canvasLayout,
      focusId: canvasFocus || 'r_' + latest?.id
    });
    if (requestedFocus) sendCanvas('focus', {
      id: requestedFocus
    });
    canvasFocus = null;
  }
  if (m.type !== 'bitacora-map-ready' && m.viewId !== mapView?.viewId) return;
  if (m.type === 'bitacora-map-view-state' && Number.isFinite(m.scale)) {
    frame.dataset.scale = String(m.scale);
    if (frame.dataset.ready === 'true') frame.dataset.initialized = 'true';
    frame.dataset.camera = JSON.stringify(m.camera);
    $('#mapScale').textContent = Math.round(m.scale * 100) + ' %';
    if (Array.isArray(m.selection) && !m.selection.length) {
      canvasNode = null;
      selected = null;
      $('#canvasDetail').hidden = true;
      $('#canvasSelectionLabel').textContent = journalRecords().find(d => d.id === mapRecord)?.name || '';
    }
  }
  if (m.type === 'bitacora-map-select') {
    const node = mapView?.model.nodes.find(n => n.id === m.id);
    if (node) showCanvasDetail(node);
    $('#canvasContext').hidden = true;
    $('#canvasAddMenu').hidden = true;
    $('#canvasMoreMenu').hidden = true;
  }
  if (m.type === 'bitacora-map-action' && ['notebook', 'data', 'replicas', 'status', 'add', 'edit'].includes(m.action)) {
    const node = mapView?.model.nodes.find(n => n.id === m.id);
    if (node) {
      if(m.action==='replicas') showReplicas(node).catch(error);
      else if(m.action==='data'||m.action==='notebook') openCardFiles(node,m.action).catch(error);
      else if(m.action==='status') showCanvasDetail(node);
      else if(m.action==='add') openAddActivity('caracterizacion',contextForNode(node));
      else if(m.action==='edit') editCanvasNode(node);
    }
  }
  if (m.type === 'bitacora-map-context') showCanvasContext(m);
  if (m.type === 'bitacora-map-open') {
    const node = mapView?.model.nodes.find(n => n.id === m.id);
    if (node) openCanvasRecord(node);
  }
  if (m.type === 'bitacora-map-drop') receiveBrowserDrop(m.files || []);
  if (m.type === 'bitacora-map-layout' && canvasLayout) persistCanvasLayout(m);
  if (m.type === 'bitacora-map-dismiss') {
    $('#canvasDetail').hidden = true;
    $('#canvasContext').hidden = true;
  }
});
function editCanvasNode(node) {
  if(node.kind==='record') {const record=state.experiments.find(r=>r.id===node.record_id);if(record)experimentForm(record);return;}
  const d=state.experiments.find(r=>r.id===node.record_id),e=d?.events.find(x=>x.id===node.event_id);
  if(!d||!e)return;
  let saved=false;
  modal(`<h2>Editar seguimiento</h2><div class="grid">${input('name','Nombre de la medición',e.name||e.kind)}${input('kind','Técnica / proceso',e.kind)}${input('date','Fecha',e.date||today(),'date','required')}${text('observations','Observaciones',e.observations||e.notes||'','class="wide"')}${text('conditions','Condiciones',e.conditions||'','class="wide"')}</div>`,async f=>{await api('event-update',{experiment:d.id,event:e.id,name:f.get('name'),kind:f.get('kind'),date:f.get('date'),observations:f.get('observations'),conditions:f.get('conditions')});saved=true;},'Guardar cambios',true,async()=>{if(saved){state=await api('state');await loadMap();}});
}
async function loadCanvasPreview(record, file) {
  const img = $('#canvasPreview');
  try {
    const response = await fetch('/api/preview?experiment=' + record + '&file=' + file, {
      headers: {
        'X-Bitacora-Token': token
      }
    });
    if (!response.ok) throw Error('No se pudo cargar la gráfica.');
    const url = URL.createObjectURL(await response.blob());
    img.onload = img.onerror = () => URL.revokeObjectURL(url);
    if (document.body.contains(img)) img.src = url;else URL.revokeObjectURL(url);
  } catch (e) {
    if (img) img.alt = e.message;
  }
}
document.addEventListener('keydown', event => {
  if (screen !== 'map' || $('#modal').open) return;
  if (event.code === 'Space' && !event.target.closest?.('input,textarea,select,[contenteditable="true"]')) {
    event.preventDefault();
    sendCanvas('space', {
      pressed: true
    });
  }
  if (event.key === 'Escape') {
    for (const id of ['canvasAddMenu', 'canvasMoreMenu', 'canvasContext', 'canvasSearchResults']) if ($('#' + id)) $('#' + id).hidden = true;
  }
});
document.addEventListener('keyup', event => {
  if (screen === 'map' && event.code === 'Space') sendCanvas('space', {
    pressed: false
  });
});
async function openCardFiles(node, action) {
  const d = state.experiments.find(r => r.id === node.record_id);
  if (!d) return;
  if (action === 'notebook' && node.kind === 'event') {
    const event = d.events.find(e=>e.id===node.event_id || node.event_ids?.includes(e.id));
    const techniques = measurementTechniques(event?.kind || '');
    const nativeKind = ['XPS','SAED','TEM'].find(k=>techniques.includes(k));
    if(nativeKind) {
      if(techniques.includes('SAED')&&techniques.includes('TEM') || node.event_ids?.length>1) return laboratoryProgramForm(nativeKind,d.id,event?.id);
      await api('laboratory-program',{kind:nativeKind,experiment:d.id,event:event.id});
      state=await api('state');
      return;
    }
    const latest = d.files.filter(f => node.event_ids?.includes(f.event) && /^Extension-.*\.nb$/.test(f.name)).at(-1);
    if (latest) {
      await api('open', {
        id: d.id,
        file: latest.id,
        which: 'attachment'
      });
      return;
    }
  }
  if (action === 'notebook' && node.kind === 'event' && node.event_ids?.length && node.data_ids?.length) {
    toast('Preparando el notebook del conjunto…');
    const result = await api('collection-notebook', {
      experiment: d.id,
      events: node.event_ids
    });
    state = await api('state');
    await api('open', {
      id: d.id,
      file: result.notebook.id,
      which: 'attachment'
    });
    return;
  }
  if (node.protocol_media && action === 'data') return protocolMediaForm(d.id);
  const ids = action === 'notebook' ? node.notebook_ids : node.data_ids;
  const files = (ids || []).map(id => d.files.find(f => f.id === id)).filter(Boolean);
  if (!files.length) {
    if (action === 'notebook' && node.kind === 'event' && node.event_id && d.files.some(f=>f.event===node.event_id&&!f.role&&!/\.nb$/i.test(f.name))) return notebookForm(node.event_id);
    if (action === 'notebook' && node.kind === 'record') await api('open', {
      id: d.id,
      which: 'notebook'
    });else toast(action === 'notebook' ? 'Adjunta o genera primero un notebook para esta actividad.' : 'Adjunta primero los datos de esta actividad.');
    return;
  }
  const open = file => api('open', {
    id: d.id,
    file: file.id,
    which: action === 'notebook' ? 'attachment' : 'reveal'
  });
  if (files.length === 1) {
    await open(files[0]);
    return;
  }
  modal('<h2>' + (action === 'notebook' ? 'Notebooks de Mathematica' : 'Archivos de datos') + '</h2><p>Selecciona el archivo que deseas ' + (action === 'notebook' ? 'abrir.' : 'localizar en su carpeta.') + '</p><div class="card-file-list">' + files.map(f => '<button type="button" data-card-file="' + esc(f.id) + '">' + esc(f.name) + (f.bundle ? ' · ' + esc(f.added?.slice(0, 16) || '') + ' · ' + esc(f.bundle.slice(0, 6)) : '') + '</button>').join('') + '</div>', null, '', false);
  $$('[data-card-file]').forEach(b => b.onclick = () => open(files.find(f => f.id === b.dataset.cardFile)).catch(error));
}
function ticketTable(node) {
  return '<table class="ticket-table"><tbody>' + (node.ticket_rows || []).map(([k, v]) => '<tr><th>' + esc(k) + '</th><td>' + esc(v) + '</td></tr>').join('') + '</tbody></table>' + (node.spectral_metrics?.length ? '<details><summary>Resumen completo por serie</summary><table class="ticket-table"><thead><tr><th>Serie</th><th>Resultados estimados</th></tr></thead><tbody>' + node.spectral_metrics.map(m => '<tr><th>' + esc(m.source + ' / ' + m.series) + '</th><td>' + esc(m.peak_nm != null ? 'Máximo ' + m.peak_nm.toPrecision(4) + ' nm; FWHM ' + (m.fwhm_nm == null ? 'no resuelto' : m.fwhm_nm.toPrecision(4) + ' nm') + '; ' + m.shoulders : m.absorption_candidate_nm != null ? 'Banda candidata ' + m.absorption_candidate_nm.toPrecision(4) + ' nm · confirmar' : m.status || 'Sin banda resuelta') + '</td></tr>').join('') + '</tbody></table></details>' : '');
}
async function showReplicas(node) {
  modal('<h2>' + esc(node.title) + ' · X' + node.replicates + '</h2><p>Adquisiciones conservadas de la misma muestra, técnica y fecha. Los archivos idénticos no se cuentan como réplicas independientes.</p>' + ticketTable(node) + (node.replicate_details || []).map((r, i) => '<section class="card"><h3>Adquisición ' + (i + 1) + ' · ' + esc(r.label) + '</h3><small>' + esc(r.date.date || 'NoDate') + ' · ' + esc(r.date.basis) + '</small><p class="pre">' + esc(r.notes) + '</p><ul>' + r.files.map(f => '<li>' + esc(f.name) + '</li>').join('') + '</ul><button type="button" data-replica-open="' + esc(r.event_id) + '">Abrir seguimiento</button></section>').join(''), null, '', false);
  $$('[data-replica-open]').forEach(b => b.onclick = () => {
    $('#modal').close();
    openCanvasRecord({
      ...node,
      event_id: b.dataset.replicaOpen
    });
  });
}
async function exportTimeline(id) {
  if (!id) return;
  const result = await api('diagram-export', {
    experiment: id
  });
  await saveBlob(new Blob([result.svg], {
    type: 'image/svg+xml'
  }), 'Timeline-' + id + '.svg');
  toast('Diagrama SVG exportado. El PDF vectorial también quedó en Biblioteca/05_Diagramas.');
}
