'use strict';

const $ = s => document.querySelector(s),
  $$ = s => [...document.querySelectorAll(s)];
const token = $('meta[name=token]').content;
let state,
  selected = null,
  tab = 'events',
  chartSeries = [],
  qyResult = null;
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
})[c]);
const today = () => {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Mexico_City',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).formatToParts(new Date());
  const v = k => parts.find(p => p.type === k).value;
  return `${v('year')}-${v('month')}-${v('day')}`;
};
const journalRecords = () => (state?.experiments || []).filter(r => !state.journals || state.journals.members[r.id] === state.journals.active);
const activeJournal = () => state?.journals?.entries.find(j => j.id === state.journals.active);
const cur = () => state?.experiments.find(x => x.id === selected);
const sampleName = (d, id) => d.samples.find(s => s.id === id)?.name || id;
async function api(path, data) {
  let r = await fetch('/api/' + path, {
    method: data ? 'POST' : 'GET',
    headers: {
      'Content-Type': 'application/json',
      'X-Bitacora-Token': token
    },
    body: data ? JSON.stringify(data) : undefined
  });
  let out = await r.json();
  if (!r.ok) throw Error(out.error);
  return out;
}
function toast(s) {
  $('#toast').textContent = s;
  $('#toast').style.display = 'block';
  setTimeout(() => $('#toast').style.display = 'none', 6000);
}
function error(e) {
  toast(e.message || String(e));
}
async function refresh() {
  state = await api('state');
  if (state.desktop) {
    document.body.classList.add('desktop');
  }
  if (state.warnings?.length) toast('Ficha guardada; hay exportaciones pendientes. Consulta el registro de errores.');
  render();
}
function modal(html, submit, label = 'Guardar', reload = true, afterSave = null) {
  $('#modalContent').innerHTML = '<form id="dialogForm">' + html + '<div id="formError"></div><div class="actions"><button type="button" id="cancel">Cancelar</button>' + (submit ? `<button class="primary" type="submit">${esc(label)}</button>` : '') + '</div></form>';
  $('#cancel').onclick = () => $('#modal').close();
  $('#dialogForm').onsubmit = async e => {
    e.preventDefault();
    if (e.target.dataset.saving === 'true') return;
    e.target.dataset.saving = 'true';
    const values = new FormData(e.target),
      controls = [...e.target.elements].map(el => [el, el.disabled]);
    try {
      controls.forEach(([el]) => el.disabled = true);
      await submit(values);
      if (reload) {
        try {
          await refresh();
        } catch (err) {
          $('#modal').close();
          toast('Guardado. No se pudo recargar la vista: ' + err.message);
          return;
        }
      }
      $('#modal').close();
      toast(reload ? 'Registro guardado.' : 'Listo.');
      if (afterSave) afterSave();
    } catch (err) {
      $('#formError').innerHTML = '<div class="error">' + esc(err.message) + '</div>';
    } finally {
      e.target.dataset.saving = 'false';
      controls.forEach(([el, wasDisabled]) => el.disabled = wasDisabled);
    }
  };
  $('#modal').showModal();
}
const input = (name, label, value = '', type = 'text', attrs = '') => `<label>${label}<input name="${name}" type="${type}" value="${esc(value)}" ${attrs}>
</label>`;
const text = (name, label, value = '', attrs = '') => `<label ${attrs}>${label}<textarea name="${name}" ${attrs.includes('required') ? 'required' : ''}>${esc(value)}</textarea>
</label>`;
const opts = (items, value) => items.map(([id, label]) => `<option value="${esc(id)}" ${id === value ? 'selected' : ''}>${esc(label)}</option>`).join('');
const isCsStock = d => d?.category === 'sintesis' && d.synthesis_type === 'cs_oleato';
async function download(path, name) {
  try {
    if (state.desktop) {
      const native = await desktopAPI(),
        q = new URLSearchParams(path.split('?')[1]);
      const result = path.startsWith('download?') ? await native.export_attachment(q.get('experiment'), q.get('file')) : await native.export_record(q.get('id'), q.get('which'));
      if (result.path) toast('Copia guardada: ' + result.path);
      return;
    }
    let r = await fetch('/api/' + path, {
      headers: {
        'X-Bitacora-Token': token
      }
    });
    if (!r.ok) throw Error('No se pudo descargar');
    await saveBlob(await r.blob(), name);
  } catch (e) {
    error(e);
  }
}
async function saveBlob(blob, name) {
  try {
    if (state.desktop) {
      const native = await desktopAPI();
      const content = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.onerror = () => reject(Error('No se pudo preparar el archivo.'));
        reader.readAsDataURL(blob);
      });
      const result = await native.save_bytes(name, content);
      if (result.path) toast('Archivo guardado: ' + result.path);
      return;
    }
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  } catch (e) {
    error(e);
  }
}
async function desktopAPI() {
  if (window.pywebview?.api) return window.pywebview.api;
  throw Error('La ventana todavía está cargando. Intenta de nuevo en unos segundos.');
}
function displayDate(value) {
  if (!value) return 'Fecha por confirmar';
  const date = new Date(value + 'T12:00:00');
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat('es-MX', {
    day: '2-digit',
    month: 'short',
    year: 'numeric'
  }).format(date);
}
