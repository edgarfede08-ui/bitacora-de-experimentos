'use strict';

let pendingRequest = 0;
async function renderPending() {
  const request = ++pendingRequest;
  configurationHeader('Pendientes', 'Pasos concretos para completar datos, experimentos y documentos.');
  $('#tabs').innerHTML = '';
  $('#content').innerHTML = '<div class="row"><button id="pendingNew" class="primary">＋ Nuevo pendiente</button><input id="pendingSearch" type="search" placeholder="Buscar pendiente o muestra…" aria-label="Buscar pendiente"><select id="pendingStatus">' + opts([['open', 'Por resolver'], ['all', 'Todos'], ['done', 'Resueltos'], ['dismissed', 'No aplica'], ['blocked', 'En espera']], 'open') + '</select><select id="pendingCategory">' + opts([['', 'Todos los tipos'], ['datos', 'Datos'], ['experimento', 'Experimentos'], ['documento', 'Documentos'], ['fecha', 'Fechas'], ['notebook', 'Notebooks'], ['otro', 'Otros']], '') + '</select></div><p id="pendingCount" role="status">Cargando…</p><div id="pendingList" class="pending-list"></div>';
  $('#pendingNew').onclick = () => pendingForm();
  for (const id of ['pendingSearch', 'pendingStatus', 'pendingCategory']) $('#' + id).disabled = true;
  try {
    const items = await api('pending');
    if (screen !== 'pending' || request !== pendingRequest) return;
    const paint = () => {
      const query = $('#pendingSearch').value.toLocaleLowerCase('es'),
        status = $('#pendingStatus').value,
        category = $('#pendingCategory').value;
      const shown = items.filter(p => (status === 'all' || (status === 'open' ? ['open', 'blocked'].includes(p.status) : p.status === status)) && (!category || p.category === category) && JSON.stringify(p).toLocaleLowerCase('es').includes(query));
      $('#pendingCount').textContent = shown.length + ' pendientes · ' + items.filter(p => ['open', 'blocked'].includes(p.status)).length + ' por resolver';
      $('#pendingList').innerHTML = shown.map(p => '<details class="card pending-item" data-pending="' + esc(p.id) + '"><summary><strong>' + esc(p.title) + '</strong><span class="badge">' + esc(p.category) + '</span><small>' + esc(p.record_name || state.experiments.find(d => d.id === p.record_id)?.name || 'General') + (p.due ? ' · ' + esc(p.due) : '') + '</small></summary><p>' + esc(p.reason) + '</p><ol>' + p.steps.map(s => '<li>' + esc(s) + '</li>').join('') + '</ol>' + (p.resolution ? '<p class="pre">Resolución: ' + esc(p.resolution) + '</p>' : '') + '<div class="row"><button data-pending-action="' + esc(p.id) + '">' + esc({
        organize: 'Organizar / confirmar datos',
        record: 'Abrir ficha',
        attach: 'Adjuntar archivos',
        collection: 'Generar notebook del conjunto',
        add: 'Registrar actividad',
        manual: 'Abrir registro relacionado',
        method_plqy: 'Completar en Métodos → PLQY'
      }[p.action] || 'Abrir registro') + '</button>' + (!p.automatic ? '<button data-pending-edit="' + esc(p.id) + '">Editar pendiente</button>' : '') + '<button data-pending-resolve="' + esc(p.id) + '">Actualizar estado</button></div></details>').join('') || '<p class="empty">No hay pendientes con estos filtros.</p>';
      $$('[data-pending-action]').forEach(b => b.onclick = async () => {
        const p = items.find(p => p.id === b.dataset.pendingAction);
        selected = p.record_id || selected;
        try {
          if (p.action === 'method_plqy') {
            methodRecord = p.record_id;
            methodEvent = p.event_id;
            methodKind = 'plqy';
            methodLast = null;
            screen = 'methods';
            render();
            return;
          }
          if (p.action === 'organize') return organizeRecord(p.record_id);
          if (p.action === 'attach') return attachFilesForm(p.event_id);
          if (p.action === 'add') return openAddActivity('caracterizacion', {
            record_id: p.record_id,
            sample_id: cur()?.samples[0]?.id
          });
          if (p.action === 'collection') {
            b.disabled = true;
            b.textContent = 'Preparando conjunto…';
            await api('collection-notebook', {
              experiment: p.record_id,
              events: [p.event_id]
            });
            await refresh();
            return;
          }
          if (p.record_id) openRecord(p.record_id, 'ficha');else toast('Este pendiente es general; consulta sus pasos o añade un registro.');
        } catch (e) {
          error(e);
          b.disabled = false;
        }
      });
      $$('[data-pending-edit]').forEach(b => b.onclick = () => pendingForm(items.find(p => p.id === b.dataset.pendingEdit)));
      $$('[data-pending-resolve]').forEach(b => b.onclick = () => {
        const p = items.find(p => p.id === b.dataset.pendingResolve);
        modal('<h2>' + esc(p.title) + '</h2><label>Estado<select name="status">' + opts([['open', 'Por resolver'], ['blocked', 'En espera'], ['done', 'Resuelto'], ['dismissed', 'No aplica']], p.status) + '</select></label>' + text('resolution', 'Qué resolviste, qué falta o por qué no aplica', p.resolution || ''), async f => api('pending', {
          action: 'resolve',
          id: p.id,
          status: f.get('status'),
          resolution: f.get('resolution')
        }));
      });
    };
    for (const id of ['pendingSearch', 'pendingStatus', 'pendingCategory']) $('#' + id).oninput = paint;
    paint();
    for (const id of ['pendingSearch', 'pendingStatus', 'pendingCategory']) $('#' + id).disabled = false;
  } catch (e) {
    if (screen === 'pending') $('#pendingList').textContent = e.message;
  }
}
function pendingForm(p = {}) {
  modal('<h2>' + (p.id ? 'Editar pendiente' : 'Nuevo pendiente') + '</h2>' + input('title', 'Qué necesitas resolver', p.title || '', 'text', 'required maxlength="200"') + '<div class="grid"><label>Tipo<select name="category">' + opts([['datos', 'Faltan datos'], ['experimento', 'Falta un experimento'], ['documento', 'Revisar / corregir documento'], ['otro', 'Otro']], p.category || 'datos') + '</select></label><label>Registro relacionado<select name="record_id">' + opts([['', 'General'], ...journalRecords().map(d => [d.id, d.name])], p.record_id || selected || '') + '</select></label>' + input('due', 'Fecha prevista (opcional)', p.due || '', 'date') + '</div>' + text('reason', 'Contexto o dato que falta', p.reason || '') + text('steps', 'Pasos para resolverlo (uno por línea)', (p.steps || []).join('\n'), 'required'), async f => api('pending', {
    id: p.id,
    title: f.get('title'),
    category: f.get('category'),
    record_id: f.get('record_id'),
    due: f.get('due'),
    reason: f.get('reason'),
    steps: f.get('steps').split('\n').map(s => s.trim()).filter(Boolean)
  }));
}
