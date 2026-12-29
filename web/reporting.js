'use strict';

let reportBusy = false,
  reportRequest = 0;
async function renderReports() {
  const request = ++reportRequest;
  configurationHeader('Reportes', 'El paquete conserva las figuras y los notebooks editables que las generaron.');
  $('#tabs').innerHTML = '';
  const records = journalRecords(),
    defaultRecord = records.some(r => r.id === selected) ? selected : mapRecord;
  const figureChoices = (d, e) => {
    const figures = d.files.filter(f => f.event === e.id && (f.role === 'preview' || f.role === 'figure' && /\.(png|jpe?g|tiff?|bmp)$/i.test(f.name) || !f.role && /\.(png|jpe?g|tiff?|bmp)$/i.test(f.name))),
      latest = figures.filter(f => f.role === 'preview').at(-1);
    return figures.map(f => '<label class="check report-figure"><input type="checkbox" data-report-figure="' + f.id + '" data-record="' + d.id + '" data-event="' + e.id + '" ' + (d.id === defaultRecord && (f.id === latest?.id || !latest && f.role === 'figure') ? 'checked' : '') + ' data-default="' + (f.id === latest?.id || !latest && f.role === 'figure') + '"><span>' + esc(f.name) + (f.bundle ? ' · paquete ' + esc(f.bundle) : '') + '</span></label><div class="report-thumb" data-report-thumb="' + f.id + '" data-record="' + d.id + '">Vista previa pendiente</div>').join('') || '<small>Sin figuras adjuntas; el seguimiento puede incluirse como texto.</small>';
  };
  const activeEvents = d => d.events.filter(e => {
    const r = d._organization?.event_rules?.[e.id] || {},
      sid = r.sample || e.sample;
    return r.status !== 'unassigned' && d._organization?.sample_rules?.[sid]?.status !== 'unassigned';
  });
  const eventInfo = (d, e) => d._measurements?.find(g => g.event_ids.includes(e.id));
  const list = records.map(d => '<details class="report-record" data-report-block="' + d.id + '" ' + (d.id === defaultRecord ? 'open' : '') + '><summary><label class="check"><input type="checkbox" data-report-record="' + d.id + '" ' + (d.id === defaultRecord ? 'checked' : '') + '><strong>' + esc(d.name) + '</strong><small>' + esc(d.date || 'Sin fecha') + '</small></label></summary><div class="report-events" ' + (d.id === defaultRecord ? '' : 'hidden') + '>' + activeEvents(d).map(e => '<section class="report-event" data-report-event-block="' + e.id + '"><label class="check"><input type="checkbox" data-report-event="' + e.id + '" data-record="' + d.id + '" ' + (d.id === defaultRecord ? 'checked' : '') + '>' + esc(eventInfo(d, e)?.title || e.kind + ' · ' + (e.date || 'NoDate')) + '</label><div class="report-figures">' + figureChoices(d, e) + '</div></section>').join('') + '</div></details>').join('');
  $('#content').innerHTML = '<form id="reportForm" class="reports-layout"><section class="card reports-selection"><h2>Selección de registros y figuras</h2><p>Las asociaciones por revisar se apartan de la selección. Filtrar conserva tu selección; consulta el contador antes de generar.</p><div class="report-records">' + list + '</div></section><aside class="reports-controls"><section class="card"><h2>Reporte</h2>' + '<label>Formato<select name="layout">' + opts([['slides', 'Bitácora en diapositivas PDF · verde'], ['document', 'Documento LaTeX tradicional']], 'slides') + '</select></label>' + input('title', 'Título', 'Reporte experimental · ' + (activeJournal()?.name || ''), 'text', 'required maxlength="200"') + input('author', 'Autor (opcional)', '', 'text', 'maxlength="200"') + '<label>Buscar<input type="search" id="reportSearch" placeholder="Síntesis, muestra o técnica…"></label><label>Material<select id="reportMaterial">' + opts([['', 'Todos'], ...[...new Set(records.map(d => d.compound || d.material_class || 'Sin material'))].sort().map(m => [m, m])], '') + '</select></label><label>Caracterización<select id="reportTechnique">' + opts([['', 'Todas'], ...[...new Set(records.flatMap(d => activeEvents(d).map(e => eventInfo(d, e)?.kind || e.kind)))].sort().map(t => [t, t])], '') + '</select></label><label>Filtrar fecha de<select id="reportDateBasis">' + opts([['synthesis', 'Síntesis / registro'], ['measurement', 'Medición (fechas sugeridas incluidas)']], 'synthesis') + '</select></label><div class="grid">' + input('from', 'Desde', '', 'date', 'id="reportFrom"') + input('to', 'Hasta', '', 'date', 'id="reportTo"') + '</div><div class="row"><button type="button" id="reportSelectAll">Seleccionar visibles</button><button type="button" id="reportSelectNone">Quitar selección</button></div><p id="reportSelectionCount" role="status"></p><div class="method-run"><button id="reportGenerate" class="primary" ' + (reportBusy ? 'disabled' : '') + '>Generar PDF y fuentes</button><span id="reportProgress">' + (reportBusy ? 'El reporte sigue compilándose.' : 'Se guardarán el PDF, la fuente .tex y las figuras seleccionadas.') + '</span></div><p class="error" id="reportError" hidden></p></section><section class="card"><h2>Reportes generados</h2><div id="reportHistory">Cargando…</div></section></aside></form>';
  const countSelection = () => {
    const selectedBoxes = $$('[data-report-record]:checked'),
      hidden = selectedBoxes.filter(b => b.closest('.report-record').hidden).length;
    const hiddenEvents = $$('[data-report-event]:checked').filter(b => b.closest('.report-record').hidden || b.closest('.report-event').hidden).length;
    $('#reportSelectionCount').textContent = selectedBoxes.length + ' registros y ' + $$('[data-report-event]:checked').length + ' actividades seleccionadas' + (hidden || hiddenEvents ? ' · fuera del filtro: ' + hidden + ' registros / ' + hiddenEvents + ' actividades' : '');
  };
  const filter = () => {
    const q = $('#reportSearch').value.toLocaleLowerCase('es'),
      material = $('#reportMaterial').value,
      tech = $('#reportTechnique').value,
      from = $('#reportFrom').value,
      to = $('#reportTo').value,
      byMeasurement = $('#reportDateBasis').value === 'measurement';
    const dateOK = value => !from && !to || !!value && (!from || value >= from) && (!to || value <= to);
    for (const d of records) {
      const block = $('[data-report-block="' + d.id + '"]');
      const recordMatch = (d.name + ' ' + (d.compound || '')).toLocaleLowerCase('es').includes(q);
      let visibleEvents = 0;
      for (const e of activeEvents(d)) {
        const info = eventInfo(d, e),
          row = block.querySelector('[data-report-event-block="' + e.id + '"]');
        const match = (!tech || tech === (info?.kind || e.kind)) && (!byMeasurement || dateOK(info?.date || e.date)) && (recordMatch || JSON.stringify(e).toLocaleLowerCase('es').includes(q));
        row.hidden = !match;
        if (match) visibleEvents++;
      }
      block.hidden = !!material && material !== (d.compound || d.material_class || 'Sin material') || !byMeasurement && !dateOK(d.date) || !recordMatch && !visibleEvents || !!tech && !visibleEvents || byMeasurement && (!!from || !!to) && !visibleEvents;
    }
    countSelection();
  };
  for (const id of ['reportSearch', 'reportMaterial', 'reportTechnique', 'reportDateBasis', 'reportFrom', 'reportTo']) $('#' + id).oninput = filter;
  $('#reportForm').addEventListener('change', countSelection);
  $$('[data-report-record]').forEach(box => box.onchange = () => {
    const block = box.closest('.report-record');
    block.querySelector('.report-events').hidden = !box.checked;
    block.querySelectorAll('[data-report-event]').forEach(b => b.checked = box.checked);
    block.querySelectorAll('[data-report-figure]').forEach(b => b.checked = box.checked && b.dataset.default === 'true');
  });
  $$('[data-report-event]').forEach(box => box.onchange = () => box.closest('.report-event').querySelectorAll('[data-report-figure]').forEach(b => b.checked = box.checked && b.dataset.default === 'true'));
  $$('[data-report-figure]').forEach(box => box.onchange = () => {
    if (box.checked) {
      box.closest('.report-event').querySelector('[data-report-event]').checked = true;
      box.closest('.report-record').querySelector('[data-report-record]').checked = true;
    }
  });
  $('#reportSelectAll').onclick = () => {
    $$('[data-report-record]').filter(b => !b.closest('.report-record').hidden).forEach(b => {
      b.checked = true;
      b.closest('.report-record').querySelector('.report-events').hidden = false;
      b.closest('.report-record').querySelectorAll('.report-event:not([hidden]) [data-report-event]').forEach(e => {
        e.checked = true;
        e.dispatchEvent(new Event('change'));
      });
    });
    countSelection();
  };
  $('#reportSelectNone').onclick = () => $$('[data-report-record]').forEach(b => {
    b.checked = false;
    b.dispatchEvent(new Event('change'));
    countSelection();
  });
  filter();
  const loadReportThumb = async thumb => {
    if (thumb.dataset.loaded || !thumb.closest('.report-record')?.open) return;
    thumb.dataset.loaded = 'true';
    const record = records.find(d => d.id === thumb.dataset.record), file = record?.files.find(f => f.id === thumb.dataset.reportThumb);
    if (!record || !file) return;
    try {
      const route = file.role === 'preview' ? 'preview' : 'image';
      const response = await fetch('/api/' + route + '?experiment=' + encodeURIComponent(record.id) + '&file=' + encodeURIComponent(file.id), { headers: { 'X-Bitacora-Token': token } });
      if (!response.ok) throw Error('Vista previa no disponible');
      thumb.innerHTML = '<img loading="lazy" alt="Vista previa de ' + esc(file.name) + '">';
      thumb.querySelector('img').src = URL.createObjectURL(await response.blob());
    } catch (_) { thumb.textContent = 'Vista previa no disponible'; }
  };
  const reportThumbObserver = window.IntersectionObserver ? new IntersectionObserver(entries => entries.forEach(entry => {
    if (entry.isIntersecting) { reportThumbObserver.unobserve(entry.target); loadReportThumb(entry.target); }
  }), { rootMargin: '160px' }) : null;
  $$('[data-report-thumb]').filter(thumb => thumb.closest('.report-record')?.open).forEach(thumb => reportThumbObserver ? reportThumbObserver.observe(thumb) : loadReportThumb(thumb));
  $$('.report-record').forEach(block => block.addEventListener('toggle', () => {
    if (block.open) block.querySelectorAll('[data-report-thumb]').forEach(thumb => reportThumbObserver ? reportThumbObserver.observe(thumb) : loadReportThumb(thumb));
  }));
  $('#reportForm').onsubmit = async event => {
    event.preventDefault();
    if (reportBusy) return;
    const form = event.currentTarget,
      values = new FormData(form),
      payload = {
        journal_id: state.journals.active,
        title: values.get('title'),
        author: values.get('author'),
        layout: values.get('layout'),
        records: $$('[data-report-record]:checked').map(b => b.dataset.reportRecord),
        events: $$('[data-report-event]:checked').filter(b => b.closest('.report-record').querySelector('[data-report-record]').checked).map(b => ({
          record_id: b.dataset.record,
          event_id: b.dataset.reportEvent
        })),
        figures: $$('[data-report-figure]:checked').filter(b => b.closest('.report-record').querySelector('[data-report-record]').checked && b.closest('.report-event').querySelector('[data-report-event]').checked).map(b => ({
          record_id: b.dataset.record,
          file_id: b.dataset.reportFigure
        }))
      };
    if (!payload.records.length) {
      toast('Selecciona al menos una síntesis o registro.');
      return;
    }
    reportBusy = true;
    $('#reportGenerate').disabled = true;
    $('#reportError').hidden = true;
    $('#reportProgress').textContent = 'Preparando figuras y compilando LaTeX. El PDF puede tardar unos minutos.';
    try {
      await api('report', payload);
      if (screen === 'reports') {
        delete $('#reportForm').dataset.dirty;
        await loadReportHistory();
        $('#reportProgress').textContent = 'PDF y fuente LaTeX guardados.';
      }
      toast('Reporte generado.');
    } catch (e) {
      if (screen === 'reports') {
        $('#reportError').textContent = e.message;
        $('#reportError').hidden = false;
      } else error(e);
    } finally {
      reportBusy = false;
      if (screen === 'reports') $('#reportGenerate').disabled = false;
    }
  };
  try {
    await loadReportHistory(request);
  } catch (e) {
    if (screen === 'reports' && request === reportRequest) $('#reportHistory').textContent = e.message;
  }
}
async function loadReportHistory(request = reportRequest) {
  const reports = await api('reports');
  if (screen !== 'reports' || request !== reportRequest) return;
  $('#reportHistory').innerHTML = reports.map(r => {
    const updateable=(r.figures||[]).some(f=>f.notebook_outputs?.length);
    return '<div class="report-history-row"><div><strong>' + esc(r.title) + '</strong><small>' + esc((r.updated_at||r.created).slice(0, 10)) + ' · ' + r.records.length + ' registros · ' + r.events.length + ' seguimientos · ' + (r.notebooks?.length||0) + ' notebooks</small></div><button data-report-open="' + r.id + '" data-which="pdf">Abrir PDF</button><button data-report-open="' + r.id + '" data-which="tex">Abrir .tex</button><button data-report-open="' + r.id + '" data-which="folder">Ver carpeta</button><button data-report-open="' + r.id + '" data-which="notebooks" ' + (r.notebooks?.length?'':'disabled') + '>Abrir notebooks</button><button data-report-update="' + r.id + '" ' + (updateable?'':'disabled title="Este reporte no tiene notebooks con figuras exportables"') + '>Actualizar gráficos</button><button data-report-export="' + r.id + '">Exportar ZIP</button></div>';
  }).join('') || '<p class="empty">Aún no hay reportes en esta bitácora.</p>';
  $$('[data-report-open]').forEach(b => b.onclick = () => api('open-report', {
    id: b.dataset.reportOpen,
    which: b.dataset.which
  }).catch(error));
  $$('[data-report-update]').forEach(b => b.onclick = () => {const report=reports.find(r=>r.id===b.dataset.reportUpdate);if(report)updateReportFiguresDialog(report);});
  $$('[data-report-export]').forEach(b => b.onclick = async () => {
    try {
      const response = await fetch('/api/report-file?id=' + b.dataset.reportExport + '&which=zip', {
        headers: {
          'X-Bitacora-Token': token
        }
      });
      if (!response.ok) throw Error((await response.json()).error);
      await saveBlob(await response.blob(), 'Reporte-' + b.dataset.reportExport + '.zip');
    } catch (e) {
      error(e);
    }
  });
}
function updateReportFiguresDialog(report) {
  const candidates=(report.figures||[]).filter(f=>f.notebook_outputs?.length);
  const rows=candidates.map(f=>{
    const d=state.experiments.find(x=>x.id===f.record_id),e=d?.events.find(x=>x.id===f.event_id);
    const label=[d?.name,e?.kind,e?.date,f.name].filter(Boolean).join(' · ');
    return `<section class="report-update-figure"><label class="check"><input type="checkbox" data-update-figure="${esc(f.file_id)}">${esc(label)}</label><label>Notebook y gráfico exportado<select data-update-output="${esc(f.file_id)}">${f.notebook_outputs.map(o=>`<option value="${esc(o.path)}">${esc(o.notebook)} · salida ${o.output_index}</option>`).join('')}</select></label></section>`;
  }).join('');
  modal(`<h2>Actualizar gráficos del reporte</h2><p>Abre la carpeta de notebooks, modifica el gráfico en Mathematica, evalúa esa celda y después ejecuta la celda de exportación que aparece justo debajo de la gráfica.</p><label class="check report-update-confirm"><input type="checkbox" name="confirm_modified" required>Confirmo que esta acción solo aplica porque modifiqué uno o más gráficos de los que se trabajaron.</label><div class="report-update-list">${rows}</div>`,async form=>{
    const updates=$$('[data-update-figure]:checked').map(box=>({file_id:box.dataset.updateFigure,output_path:$$('[data-update-output]').find(select=>select.dataset.updateOutput===box.dataset.updateFigure)?.value}));
    if(!form.has('confirm_modified'))throw Error('Confirma el uso de actualización para gráficos modificados.');
    if(!updates.length)throw Error('Selecciona al menos una figura que hayas modificado.');
    reportBusy=true;
    try {await api('report-update-figures',{report_id:report.id,confirmed:true,updates});}
    finally {reportBusy=false;}
  },'Actualizar PDF y figuras',false,async()=>{await loadReportHistory();toast('Gráficos y PDF actualizados; la versión anterior quedó guardada en figuras/versiones.');});
}
