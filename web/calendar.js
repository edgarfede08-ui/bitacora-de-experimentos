'use strict';

let calendarMonth = today().slice(0, 7),
  calendarDay = today(),
  calendarFilter = 'all';
function calendarEntries() {
  const entries = [];
  for (const d of journalRecords()) {
    entries.push({
      id: 'r_' + d.id,
      record: d.id,
      date: d.date,
      title: d.name,
      kind: d.origin_mode === 'as_received' ? 'Material recibido' : d.category === 'archivo' ? 'Archivo' : 'Síntesis',
      note: d.observations || d.notes || ''
    });
    for (const e of d.events) {
      const rule = d._organization?.event_rules?.[e.id] || {},
        sid = rule.sample || e.sample;
      if (rule.status === 'unassigned' || d._organization?.sample_rules?.[sid]?.status === 'unassigned') continue;
      const g = d._measurements?.find(g => g.event_ids.includes(e.id));
      if (g && g.event_ids[0] !== e.id) continue;
      entries.push({
        id: 'e_' + d.id + '_' + e.id,
        record: d.id,
        event: e.id,
        date: g?.date || e.date,
        title: g ? g.title + (g.replicates > 1 ? ' · X' + g.replicates : '') : e.name || e.kind,
        kind: e.activity_type === 'purificacion' ? 'Purificación' : e.activity_type === 'preparacion_muestra' ? 'Preparación' : e.kind,
        note: (g && !g.date_confirmed ? 'Fecha sugerida: ' + g.date_basis + ' · confirmar.\n' : '') + (e.observations || e.notes || ''),
        sample: sampleName(d, g?.sample_id || sid)
      });
    }
  }
  return entries.filter(e => calendarFilter === 'all' || (calendarFilter === 'synthesis' ? !e.event : !!e.event)).sort((a, b) => a.date.localeCompare(b.date) || a.title.localeCompare(b.title, 'es'));
}
function renderCalendar() {
  configurationHeader('Calendario', 'Registro de síntesis y actividades según su fecha experimental.');
  $('#tabs').innerHTML = '';
  const entries = calendarEntries(),
    [year, month] = calendarMonth.split('-').map(Number),
    offset = (new Date(year, month - 1, 1).getDay() + 6) % 7,
    days = new Date(year, month, 0).getDate();
  if (!calendarDay.startsWith(calendarMonth)) calendarDay = calendarMonth + '-01';
  const cells = [];
  for (let i = 0; i < offset; i++) cells.push('<div class="calendar-blank"></div>');
  for (let day = 1; day <= days; day++) {
    const date = calendarMonth + '-' + String(day).padStart(2, '0'),
      items = entries.filter(e => e.date === date);
    cells.push('<button class="calendar-cell ' + (date === calendarDay ? 'selected ' : '') + (date === today() ? 'today' : '') + '" data-day="' + date + '"><strong>' + day + '</strong>' + items.slice(0, 3).map(e => '<span class="calendar-item">' + esc(e.kind) + ' · ' + esc(e.title) + '</span>').join('') + (items.length > 3 ? '<small>＋ ' + (items.length - 3) + ' más</small>' : '') + '</button>');
  }
  $('#content').innerHTML = '<div class="calendar-toolbar"><button id="calendarPrev" aria-label="Mes anterior">‹</button><input type="month" id="calendarMonth" value="' + calendarMonth + '" min="1900-01" max="2200-12"><button id="calendarNext" aria-label="Mes siguiente">›</button><button id="calendarToday">Hoy</button><select id="calendarFilter">' + opts([['all', 'Todas las actividades'], ['synthesis', 'Sólo síntesis / registros'], ['events', 'Sólo seguimientos']], calendarFilter) + '</select></div><div class="calendar-layout"><section class="card calendar-board"><div class="calendar-week">' + ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'].map(d => '<span>' + d + '</span>').join('') + '</div><div class="calendar-grid">' + cells.join('') + '</div><p class="meta">' + entries.filter(e => !e.date).length + ' registros o actividades sin fecha ubicable. Las fechas sugeridas se señalan en el detalle.</p></section><aside class="card calendar-agenda" id="calendarAgenda"></aside></div>';
  const shift = n => {
    const next = new Date(year, month - 1 + n, 1);
    calendarMonth = next.getFullYear() + '-' + String(next.getMonth() + 1).padStart(2, '0');
    renderCalendar();
  };
  $('#calendarPrev').onclick = () => shift(-1);
  $('#calendarNext').onclick = () => shift(1);
  $('#calendarToday').onclick = () => {
    calendarMonth = today().slice(0, 7);
    calendarDay = today();
    renderCalendar();
  };
  $('#calendarMonth').onchange = e => {
    if (/^\d{4}-\d{2}$/.test(e.target.value)) {
      calendarMonth = e.target.value;
      renderCalendar();
    }
  };
  $('#calendarFilter').onchange = e => {
    calendarFilter = e.target.value;
    renderCalendar();
  };
  $$('[data-day]').forEach(b => b.onclick = () => {
    calendarDay = b.dataset.day;
    renderCalendar();
  });
  renderCalendarAgenda();
}
function renderCalendarAgenda() {
  const entries = calendarEntries().filter(e => e.date === calendarDay);
  $('#calendarAgenda').innerHTML = '<h2>' + displayDate(calendarDay) + '</h2><button id="calendarAdd" class="primary">＋ Registrar actividad en esta fecha</button><div class="agenda-list">' + (entries.map(e => '<button data-agenda="' + esc(e.id) + '"><span class="badge">' + esc(e.kind) + '</span><strong>' + esc(e.title) + '</strong>' + (e.sample ? '<small>' + esc(e.sample) + '</small>' : '') + '<p>' + esc(e.note || 'Sin observaciones') + '</p></button>').join('') || '<p class="empty">No hay actividades registradas para este día.</p>') + '</div>';
  $('#calendarAdd').onclick = () => openAddActivity('sintesis', {
    date: calendarDay
  });
  $$('[data-agenda]').forEach(b => b.onclick = () => {
    const e = entries.find(e => e.id === b.dataset.agenda);
    openRecord(e.record, 'events');
    if (e.event) {
      const row = document.getElementById('event-' + e.event);
      if (row) {
        row.open = true;
        row.scrollIntoView({
          block: 'nearest'
        });
      }
    }
  });
}
