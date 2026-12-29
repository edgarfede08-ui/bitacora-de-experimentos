'use strict';

async function organizeRecord(id) {
  try {
    const d = state.experiments.find(r => r.id === id),
      config = await api('organization?id=' + id);
    if (!d) return;
    const sampleOptions = [['', 'Sin cambio'], ...d.samples.map(s => [s.id, s.name])];
    modal('<h2>Organizar muestras y mediciones</h2><p>' + esc(d.name) + '</p><p>Protocolo → productos obtenidos → lavados / preparaciones → caracterizaciones. «Equivalente a» reúne etiquetas del mismo material; «Por revisar» aparta una asociación sin borrar archivos.</p>' + input('expected_washes', 'Número previsto de lavados (opcional)', config.expected_washes ?? '', 'number', 'min="0" max="100"') + '<h3>Muestras</h3>' + d.samples.map(s => {
      const r = config.sample_rules[s.id] || {};
      return '<fieldset data-organize-sample="' + s.id + '"><legend>' + esc(s.name) + '</legend><div class="grid">' + input('label-' + s.id, 'Etiqueta visible', r.label || s.name) + '<label>Tipo<select name="role-' + s.id + '">' + opts([['product', 'Producto / madre'], ['wash', 'Lavado'], ['preparation', 'Preparación'], ['mother_alias', 'Otra etiqueta de la madre'], ['unconfirmed', 'Lavado / réplica por confirmar']], r.role || (d.events.some(e => e.output_sample_id === s.id && e.activity_type === 'purificacion') ? 'wash' : s.parent ? 'preparation' : 'product')) + '</select></label><label>Origen<select name="parent-' + s.id + '">' + opts([['', 'Protocolo de síntesis'], ...sampleOptions.slice(1).filter(([sid]) => sid !== s.id)], r.parent ?? s.parent ?? '') + '</select></label><label>Equivalente a<select name="canonical-' + s.id + '">' + opts([['', 'Muestra distinta'], ...sampleOptions.slice(1).filter(([sid]) => sid !== s.id)], r.canonical || '') + '</select></label><label>Asociación<select name="status-' + s.id + '">' + opts([['active', 'Confirmada / activa'], ['unassigned', 'Por revisar · fuera de ramas activas']], r.status || 'active') + '</select></label>' + input('reason-' + s.id, 'Nota de origen', r.reason || '') + '</div></fieldset>';
    }).join('') + '<h3>Mediciones</h3><p>Una fecha sugerida por el nombre no equivale a una fecha confirmada. Sin dato coherente se conserva NoDate.</p>' + d.events.map(e => {
      const r = config.event_rules[e.id] || {},
        g = d._measurements?.find(g => g.event_ids.includes(e.id));
      return '<fieldset data-organize-event="' + e.id + '"><legend>' + esc(e.kind) + ' · ' + esc(e.id) + '</legend><small>' + esc(g ? g.title + ' · ' + g.date_basis : e.date || 'NoDate') + '</small><div class="grid"><label>Muestra<select name="sample-' + e.id + '">' + opts(sampleOptions.slice(1), r.sample || e.sample) + '</select></label>' + input('date-' + e.id, 'Fecha de medición', r.date || e.date || '', 'date') + '<label class="check"><input type="checkbox" name="confirmed-' + e.id + '" ' + (r.date_confirmed ?? !!e.date ? 'checked' : '') + '>Fecha contrastada con el registro de adquisición</label><label>Asociación<select name="eventstatus-' + e.id + '">' + opts([['active', 'Activa'], ['unassigned', 'Por revisar']], r.status || 'active') + '</select></label>' + input('note-' + e.id, 'Nota de revisión', r.note || '') + '</div>' + (g?.date && !e.date ? '<button type="button" data-date-candidate="' + e.id + '" data-date="' + esc(g.date) + '">Usar sugerencia ' + esc(g.date) + ' (pendiente de confirmar)</button>' : '') + '</fieldset>';
    }).join(''), async f => {
      const sr = {},
        er = {};
      for (const s of d.samples) sr[s.id] = Object.fromEntries(['label', 'role', 'parent', 'canonical', 'status', 'reason'].map(k => [k, f.get(k + '-' + s.id)]));
      for (const e of d.events) er[e.id] = {
        sample: f.get('sample-' + e.id),
        date: f.get('date-' + e.id),
        date_confirmed: f.has('confirmed-' + e.id),
        status: f.get('eventstatus-' + e.id),
        note: f.get('note-' + e.id)
      };
      await api('organization', {
        id,
        _revision: config._revision,
        sample_rules: sr,
        event_rules: er,
        expected_washes: f.get('expected_washes') === '' ? null : Number(f.get('expected_washes'))
      });
    });
    $$('[data-date-candidate]').forEach(b => b.onclick = () => {
      $('[name="date-' + b.dataset.dateCandidate + '"]').value = b.dataset.date;
      $('[name="confirmed-' + b.dataset.dateCandidate + '"]').checked = false;
      $('#dialogForm').dataset.dirty = 'true';
    });
  } catch (e) {
    error(e);
  }
}
