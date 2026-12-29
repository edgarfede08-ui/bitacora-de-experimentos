'use strict';

let screen = 'map';
let registryKind = 'syntheses';
let registryQuery = '';
let registryStatus = '';
let registryDescending = true;
let splitObserver = null;
const registrySections = {
  syntheses: {
    title: 'Síntesis',
    button: 'Nueva síntesis',
    type: 'general'
  },
  precursors: {
    title: 'Precursores',
    button: 'Nuevo precursor',
    type: 'precursor'
  },
  materials: {
    title: 'Materiales',
    button: 'Nuevo material',
    type: 'preparacion'
  },
  references: {
    title: 'Referencias',
    button: 'Nueva referencia',
    type: 'reference'
  },
  history: {
    title: 'Históricos',
    button: 'Nuevo registro',
    type: 'general'
  }
};
function viewHost() {
  return screen === 'registry' && $('#recordContent') ? $('#recordContent') : $('#content');
}
function allowNavigation() {
  return !window.hasUnsavedChanges() || confirm('Hay cambios sin guardar. ¿Deseas descartarlos?');
}
function recordBelongsTo(d, kind) {
  if (kind === 'precursors') return ['precursor', 'cs_oleato'].includes(d.synthesis_type);
  if (kind === 'materials') return d.category === 'sintesis' && d.synthesis_type === 'preparacion';
  if (kind === 'references') return d.category === 'referencia';
  if (kind === 'history') return d.category === 'archivo';
  return d.category === 'sintesis' && !['precursor', 'preparacion'].includes(d.synthesis_type);
}
function sectionForRecord(d) {
  if (recordBelongsTo(d, registryKind)) return registryKind;
  return Object.keys(registrySections).find(kind => recordBelongsTo(d, kind)) || 'history';
}
function renderSectionTabs() {
  document.documentElement.style.setProperty('--accent', activeJournal()?.palette[0] || '#1d5637');
  const active = screen === 'map' ? 'map' : screen === 'registry' ? 'registry' : ['help', 'calendar', 'methods', 'reports', 'pending'].includes(screen) ? screen : configurationTab === 'templates' ? 'templates' : 'settings';
  $('#sectionTabs').innerHTML = '<select id="journalPicker" aria-label="Bitácora activa">' + opts((state.journals?.entries || []).map(j => [j.id, j.name]), state.journals?.active) + '</select><div role="tablist">' + [['map', 'Mapa'], ['registry', 'Lista y seguimiento'], ['calendar', 'Calendario'], ['pending', 'Pendientes'], ['methods', 'Métodos'], ['reports', 'Reportes'], ['templates', 'Plantillas'], ['settings', 'Configuración'], ['help', 'Ayuda y formatos']].map(([id, label]) => `<button role="tab" aria-selected="${active === id}" data-main-tab="${id}" class="${active === id ? 'active' : ''}">${label}</button>`).join('') + '</div>';
  $$('[data-main-tab]').forEach(button => button.onclick = () => {
    if (!allowNavigation()) return;
    const target = button.dataset.mainTab;
    if (target === 'registry') {
      openSection('syntheses');
      return;
    }
    screen = target === 'settings' || target === 'templates' ? 'configuration' : target;
    if (target === 'templates') configurationTab = 'templates';
    if (target === 'settings' && configurationTab === 'templates') configurationTab = 'journals';
    render();
  });
  $('#journalPicker').onchange = async e => {
    if (!allowNavigation()) {
      renderSectionTabs();
      return;
    }
    try {
      await api('journal', {
        action: 'activate',
        id: e.target.value
      });
      selected = null;
      mapRecord = null;
      canvasFocus = null;
      canvasLayout = null;
      await refresh();
    } catch (err) {
      error(err);
      renderSectionTabs();
    }
  };
}
function renderNavigation() {
  renderSectionTabs();
  $$('[data-section]').forEach(button => {
    button.classList.toggle('active', screen === 'registry' && registryKind === button.dataset.section);
    button.setAttribute('aria-current', screen === 'registry' && registryKind === button.dataset.section ? 'page' : 'false');
  });
  $('#settings').classList.toggle('active', screen === 'configuration');
  $('#help').classList.toggle('active', screen === 'help');
}
function openSection(kind) {
  if (!allowNavigation()) return;
  registryKind = kind;
  registryQuery = '';
  registryStatus = '';
  selected = null;
  tab = 'events';
  screen = 'registry';
  render();
}
function openRecord(id, panel = 'events') {
  if (!allowNavigation()) return;
  const d = state.experiments.find(d => d.id === id);
  if (!d) return;
  registryKind = sectionForRecord(d);
  registryQuery = '';
  registryStatus = '';
  selected = id;
  tab = panel;
  chartSeries = [];
  qyResult = null;
  screen = 'registry';
  render();
}
function render() {
  splitObserver?.disconnect();
  splitObserver = null;
  if (screen === 'record') {
    screen = 'registry';
    if (cur()) {
      registryKind = sectionForRecord(cur());
      if (!filteredRegistryRecords().some(d => d.id === selected)) {
        registryQuery = '';
        registryStatus = '';
      }
    }
  }
  document.body.classList.toggle('map-active', screen === 'map');
  document.body.classList.toggle('canvas-active', screen === 'map');
  document.body.classList.toggle('registry-active', screen === 'registry');
  renderNavigation();
  if (screen === 'calendar') return renderCalendar();
  if (screen === 'methods') return renderMethods();
  if (screen === 'reports') return renderReports();
  if (screen === 'pending') return renderPending();
  if (screen === 'configuration') return renderSettings();
  if (screen === 'help') return renderHelp();
  if (screen === 'map') return renderMap();
  renderRegistry();
}
function filteredRegistryRecords() {
  const terms = registryQuery.trim().toLocaleLowerCase('es').split(/\s+/).filter(Boolean);
  return journalRecords().filter(d => recordBelongsTo(d, registryKind)).filter(d => !registryStatus || d.status === registryStatus).filter(d => terms.every(term => JSON.stringify(d).toLocaleLowerCase('es').includes(term))).sort((a, b) => {
    const dates = (a.date || '').localeCompare(b.date || '');
    return (registryDescending ? -dates : dates) || a.name.localeCompare(b.name, 'es');
  });
}
function renderRegistry() {
  const section = registrySections[registryKind];
  $('#title').textContent = section.title;
  $('#subtitle').textContent = 'Selecciona una fila para consultar su línea de tiempo.';
  $('#crumb').textContent = 'LABORATORIO / ' + section.title.toLocaleUpperCase('es');
  $('#headerActions').innerHTML = '';
  $('#tabs').innerHTML = '';
  $('#content').innerHTML = `
    <div class="workbench-toolbar"><select id="registryKind" aria-label="Tipo de registro">${opts(Object.entries(registrySections).map(([id, s]) => [id, s.title]), registryKind)}</select>
      <button id="new" class="primary">${section.button}</button>
      <button id="edit" disabled>Editar</button>
      <button id="attachHeader" disabled>Adjuntar archivos</button>
      <button id="map" disabled>Mapa de la selección</button>
      <button id="refresh" title="Actualizar · F5">Actualizar</button>
      <input id="registrySearch" type="search" aria-label="Buscar en ${section.title.toLowerCase()}" placeholder="Buscar…" value="${esc(registryQuery)}">
      <label class="inline-label">Estado<select id="registryStatus">
<option value="">Todos</option>${opts([...new Set(state.experiments.filter(d => recordBelongsTo(d, registryKind)).map(d => d.status))].sort().map(s => [s, s]), registryStatus)}</select>
</label>
    </div>
    <div class="workbench-split" id="workbenchSplit">
      <section class="registry-table" aria-label="Lista de ${section.title.toLowerCase()}">
        <div class="table-scroll">
<table id="synthesisTable">
<thead>
<tr>
          <th scope="col">${registryKind === 'syntheses' ? 'Síntesis' : 'Registro'}</th>
          <th scope="col" aria-sort="${registryDescending ? 'descending' : 'ascending'}">
<button id="sortDate">Fecha ${registryDescending ? '↓' : '↑'}</button>
</th>
          <th scope="col">Material</th>
<th scope="col">Parámetro principal</th>
<th scope="col">Estado</th>
<th scope="col">Seguimientos</th>
        </tr>
</thead>
<tbody id="registryRows">
</tbody>
</table>
</div>
        <div id="registryCount" class="table-status" role="status">
</div>
      </section>
      <div id="splitter" class="splitter" role="separator" aria-label="Ajustar tamaño de lista y seguimiento" aria-orientation="horizontal" tabindex="0">
</div>
      <section class="record-pane" id="recordPane" aria-label="Seguimiento de la selección">
</section>
    </div>`;
  $('#new').onclick = () => {
    if (!allowNavigation()) return;
    if (section.type === 'reference') {
      newMaterial('general');
      $('[name=category]').value = 'referencia';
      $('[name=category]').dispatchEvent(new Event('change'));
    } else newMaterial(section.type);
  };
  $('#edit').onclick = () => {
    if (cur() && allowNavigation()) experimentForm(cur());
  };
  $('#attachHeader').onclick = () => {
    if (cur() && allowNavigation()) attachFilesForm();
  };
  $('#registryKind').onchange = e => openSection(e.target.value);
  $('#map').onclick = openSelectedMap;
  $('#refresh').onclick = () => {
    if (allowNavigation()) refresh().catch(error);
  };
  $('#registrySearch').oninput = event => {
    registryQuery = event.target.value;
    updateRegistryRows();
  };
  $('#registryStatus').onchange = event => {
    registryStatus = event.target.value;
    updateRegistryRows();
  };
  $('#sortDate').onclick = () => {
    registryDescending = !registryDescending;
    $('#sortDate').textContent = 'Fecha ' + (registryDescending ? '↓' : '↑');
    $('#sortDate').closest('th').setAttribute('aria-sort', registryDescending ? 'descending' : 'ascending');
    updateRegistryRows();
  };
  updateRegistryRows(false);
  $('#registryRows .selected')?.scrollIntoView({
    block: 'nearest'
  });
  renderRecordPane();
  bindSplitter();
}
function updateRegistryRows(checkSelection = true) {
  const records = filteredRegistryRecords();
  $('#registryRows').innerHTML = records.map(d => `
    <tr data-record="${d.id}" aria-selected="${d.id === selected}" tabindex="0" class="${d.id === selected ? 'selected' : ''}">
      <td title="${esc(d.name)}">
<strong>${esc(d.name)}</strong>
</td>
      <td>${esc(d.date || 'Sin fecha')}</td>
<td>${esc(d.compound || d.material_class || '—')}</td>
      <td>${esc(d.main_parameter || '—')}</td>
<td>
<span class="status-label">${esc(d.status || '—')}</span>
</td>
<td>${d.events.length}</td>
    </tr>`).join('');
  $('#registryCount').textContent = records.length + (records.length === 1 ? ' registro' : ' registros');
  if (!records.length) $('#registryRows').innerHTML = '<tr><td colspan="6" class="empty">No hay coincidencias.</td></tr>';
  $$('#registryRows [data-record]').forEach(row => {
    row.onclick = () => selectSynthesis(row.dataset.record);
    row.ondblclick = () => {
      if (cur()?.id === row.dataset.record && allowNavigation()) experimentForm(cur());
    };
    row.onkeydown = event => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        selectSynthesis(row.dataset.record);
      }
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        const next = event.key === 'ArrowDown' ? row.nextElementSibling : row.previousElementSibling;
        if (next?.dataset.record && selectSynthesis(next.dataset.record)) {
          next.focus();
          next.scrollIntoView({
            block: 'nearest'
          });
        }
      }
    };
  });
  if (checkSelection && selected && !records.some(d => d.id === selected) && !window.hasUnsavedChanges()) {
    selected = null;
    tab = 'events';
    renderRecordPane();
  }
  updateSelectionActions();
}
function selectSynthesis(id) {
  if (!allowNavigation()) return false;
  selected = id;
  tab = 'events';
  chartSeries = [];
  qyResult = null;
  $$('#registryRows [data-record]').forEach(row => {
    row.classList.toggle('selected', row.dataset.record === id);
    row.setAttribute('aria-selected', String(row.dataset.record === id));
  });
  renderRecordPane();
  updateSelectionActions();
  return true;
}
function updateSelectionActions() {
  for (const id of ['edit', 'attachHeader', 'map']) if ($('#' + id)) $('#' + id).disabled = !cur();
}
function renderRecordPane() {
  const d = cur();
  const pane = $('#recordPane');
  if (!d) {
    pane.innerHTML = '<div class="selection-empty"><strong>Selecciona una síntesis</strong><p>Su línea de tiempo aparecerá aquí.</p></div>';
    return;
  }
  pane.innerHTML = `
    <div class="record-heading">
<div>
<h2>${esc(d.name)}</h2>
<p>${esc(d.date || 'Fecha por confirmar')} · ${esc(d.compound || d.material_class || 'Material')} · ${d.events.length} seguimientos</p>
</div>
<button id="addEvent" class="primary">Añadir seguimiento</button>
</div>
    <div class="record-navigation">
<nav id="recordTabs" aria-label="Detalle de la selección">
      ${[['events', 'Línea de tiempo'], ['ficha', 'Ficha'], ['files', 'Archivos']].map(([id, label]) => `<button data-tab="${id}" class="${tab === id ? 'active' : ''}">${label}</button>`).join('')}
      <details class="tools-menu" id="recordTools">
<summary>Herramientas</summary>
<div class="tools-popover">${[['samples', 'Muestras y derivados'], ['plots', 'UV-Vis / PL'], ['qy', 'PLQY'], ['wolfram', 'Wolfram / exportar']].map(([id, label]) => `<button data-tab="${id}" class="${tab === id ? 'active' : ''}">${label}</button>`).join('')}<button id="organizeRecord">Organizar muestras y fechas</button><button id="folder">Abrir carpeta</button>
</div>
</details>
    </nav>
<span class="selection-note">Sólo esta ${registryKind === 'syntheses' ? 'síntesis' : 'selección'}</span>
</div>
    <div id="recordContent" data-record="${d.id}">
</div>`;
  $('#addEvent').onclick = () => {
    if (allowNavigation()) characterizationForm();
  };
  $('#organizeRecord').onclick = () => organizeRecord(d.id);
  $('#folder').onclick = () => api('open', {
    id: d.id,
    which: 'folder'
  }).catch(error);
  $$('#recordTabs [data-tab]').forEach(button => button.onclick = () => {
    if (!allowNavigation()) return;
    tab = button.dataset.tab;
    renderRecordPane();
  });
  ({
    events: renderCharacterizations,
    ficha: renderFicha,
    files: renderFiles,
    samples: renderSamples,
    plots: renderPlots,
    qy: renderQy,
    wolfram: renderWolfram
  }[tab] || renderCharacterizations)();
}
function openSelectedMap() {
  if (!allowNavigation()) return;
  mapRecord = cur()?.id || mapRecord;
  canvasFocus = cur() ? 'r_' + cur().id : null;
  mapOptions = {
    selected: '',
    search: '',
    mode: 'tree',
    include_files: false,
    scope: 'branch'
  };
  screen = 'map';
  render();
}
function bindSplitter() {
  const split = $('#workbenchSplit');
  const divider = $('#splitter');
  splitObserver?.disconnect();
  let preferredHeight = Number(sessionStorage.getItem('registryHeight')) || 280;
  let topHeight = preferredHeight;
  const setHeight = (height, persist = false) => {
    topHeight = Math.max(110, Math.min(height, Math.max(110, split.clientHeight - 190)));
    split.style.setProperty('--list-height', topHeight + 'px');
    if (persist) {
      preferredHeight = topHeight;
      sessionStorage.setItem('registryHeight', String(topHeight));
    }
  };
  setHeight(preferredHeight);
  splitObserver = new ResizeObserver(() => setHeight(preferredHeight));
  splitObserver.observe(split);
  divider.onpointerdown = event => {
    divider.setPointerCapture(event.pointerId);
    divider.classList.add('dragging');
    const start = event.clientY,
      initial = topHeight;
    divider.onpointermove = move => setHeight(initial + move.clientY - start, true);
    divider.onpointercancel = divider.onpointerup = () => {
      divider.onpointermove = null;
      divider.classList.remove('dragging');
    };
  };
  divider.onkeydown = event => {
    if (['ArrowUp', 'ArrowDown'].includes(event.key)) {
      event.preventDefault();
      setHeight(topHeight + (event.key === 'ArrowDown' ? 25 : -25), true);
    }
  };
}
window.hasUnsavedChanges = () => $$('form').some(form => form.dataset.dirty === 'true' && (!form.closest('dialog') || form.closest('dialog').open));
document.addEventListener('input', event => {
  const form = event.target.closest('form');
  if (form) form.dataset.dirty = 'true';
});
let lastNativeDirty = null;
new MutationObserver(() => {
  const dirty = window.hasUnsavedChanges();
  if (window.pywebview?.api && dirty !== lastNativeDirty) {
    lastNativeDirty = dirty;
    window.pywebview.api.set_dirty(dirty).catch(error);
  }
}).observe(document.body, {
  subtree: true,
  childList: true,
  attributes: true,
  attributeFilter: ['data-dirty', 'open']
});
$$('[data-section]').forEach(button => button.onclick = () => openSection(button.dataset.section));
$('.brand').onclick = event => {
  event.preventDefault();
  openSection('syntheses');
};
$('#settings').onclick = () => {
  if (allowNavigation()) {
    screen = 'configuration';
    render();
  }
};
$('#help').onclick = () => {
  if (allowNavigation()) {
    screen = 'help';
    render();
  }
};
$('#backup').onclick = async () => {
  try {
    const result = await api('backup', {});
    toast('Respaldo del catálogo: ' + result.path);
  } catch (e) {
    error(e);
  }
};
$('#stop').onclick = async () => {
  try {
    if (state.desktop) {
      await (await desktopAPI()).close();
      return;
    }
    if (!allowNavigation()) return;
    await api('stop', {});
    $('#content').innerHTML = '<div class="empty">Programa cerrado. Abre Bitácora de experimentos para continuar.</div>';
  } catch (e) {
    error(e);
  }
};
document.addEventListener('keydown', event => {
  if (event.key === 'F5') {
    event.preventDefault();
    if ($('#modal').open) {
      toast('Guarda o cancela el formulario antes de actualizar.');
      return;
    }
    if (allowNavigation()) refresh().catch(error);
  }
});
refresh().catch(error);
$('#canvasHome').onclick = () => {
  if (allowNavigation()) {
    screen = 'map';
    mapOptions.scope = 'branch';
    render();
  }
};
