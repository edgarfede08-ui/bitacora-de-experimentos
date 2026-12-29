'use strict';

let methodKind = 'uv',
  methodRecord = '',
  methodEvent = '',
  methodLast = null,
  methodCatalog = null,
  methodBusy = false,
  methodGeneration = 0,
  methodHistory = [],
  methodTable = null,
  particleInfo = null,
  particleMarkScale = false;
const methodRaw = f => !['preview', 'notebook', 'method', 'manifest', 'analysis', 'analysis_input', 'figure', 'report'].includes(f.role);
async function renderMethods() {
  const generation = ++methodGeneration;
  configurationHeader('Métodos', 'Laboratorio de análisis: motores independientes integrados en la bitácora.');
  $('#tabs').innerHTML = '';
  $('#content').innerHTML = '<p class="notice">Cargando métodos…</p>';
  try {
    methodCatalog = methodCatalog || (await api('methods'));
    if (screen !== 'methods' || generation !== methodGeneration) return;
    $('#tabs').innerHTML = [...methodCatalog.methods, {
      id: "saed",
      label: "SAED · Anillos y puntos"
    }].map(m => '<button data-method="' + m.id + '" class="' + (methodKind === m.id ? 'active' : '') + '">' + esc(m.label) + '</button>').join('');
    $$('[data-method]').forEach(b => b.onclick = () => {
      if (!allowNavigation()) return;
      methodKind = b.dataset.method;
      methodLast = null;
      renderMethods();
    });
    if (methodKind === 'saed') {
      renderSaedMethods();
      return;
    }
    const records = journalRecords();
    if (!records.some(r => r.id === methodRecord)) methodRecord = records.some(r => r.id === selected) ? selected : records.some(r => r.id === mapRecord) ? mapRecord : records[0]?.id || '';
    const d = records.find(r => r.id === methodRecord);
    if (!d?.events.some(e => e.id === methodEvent)) methodEvent = d?.events.at(-1)?.id || '';
    $('#content').innerHTML = laboratoryHubHTML() + '<div class="method-intro"><p>' + esc({
      uv: 'Superpone adquisiciones y réplicas conservando los encabezados. Sin normalización por defecto.',
      pl: 'PL estándar con curvas separadas y transformaciones explícitas.',
      plqy: 'Muestra y Rodamina B mediante diluciones. Declara Φ de referencia, solventes, condiciones y fuente.',
      particles: 'Segmentación con comandos Wolfram. Calibra la escala y selecciona una ROI sin texto ni barra de escala.',
      xps: 'Ajuste restringido para PbS QDs, CsPbBr3 y CsPbBr3/PbS. Los componentes son hipótesis revisables, no identificaciones automáticas.',
      ftir: 'Absorbancia o transmitancia declaradas, línea base y bandas candidatas sin asignación automática.'
    }[methodKind]) + '</p><button id="methodReferences">Fuentes y criterios</button></div><form id="methodForm"><div class="card"><h2>1. Datos y destino</h2><div class="grid three"><label>Síntesis / material<select id="methodRecord">' + opts(records.map(r => [r.id, r.name]), methodRecord) + '</select></label><label>Caracterización / seguimiento<select id="methodEvent"></select></label><button type="button" id="methodAttach">＋ Adjuntar datos</button></div><div id="methodFiles" class="method-files"></div><p id="methodFormat" class="meta"></p></div><div class="card"><h2>2. Parámetros del método</h2><div id="methodParameters"></div></div><div class="method-run"><button id="methodRun" class="primary" ' + (methodBusy ? 'disabled' : '') + '>Ejecutar método y guardar paquete</button><span id="methodProgress" role="status">' + (methodBusy ? 'El motor sigue trabajando. Puedes consultar otros apartados.' : 'Se conservarán fuentes, parámetros, tablas, gráfica, notebook y versión del motor.') + '</span></div><div id="methodError" class="error" hidden></div></form><section id="methodHistory" class="card"><h2>Análisis guardados de este seguimiento</h2><div id="methodHistoryContent"></div></section><section id="methodResult"></section>';
    bindLaboratoryButtons();
    $('#methodRecord').onchange = e => {
      methodRecord = e.target.value;
      methodEvent = '';
      renderMethodSources();
    };
    $('#methodEvent').onchange = e => {
      methodEvent = e.target.value;
      renderMethodFiles();
    };
    $('#methodAttach').onclick = () => {
      selected = methodRecord;
      if (!methodEvent) {
        toast('Registra primero una caracterización o actividad para adjuntar los datos.');
        return;
      }
      attachFilesForm(methodEvent);
    };
    $('#methodReferences').insertAdjacentHTML('beforebegin', '<button id="nativeExtension">Extensión Wolfram · XPS / TEM / SAED / óptica</button>');
    $('#nativeExtension').onclick = () => extensionForm(methodRecord, methodEvent);
    $('#methodReferences').onclick = methodReferenceDialog;
    $('#methodParameters').innerHTML = methodParameterHTML();
    renderMethodSources();
    bindMethodParameters();
    $('#methodForm').onsubmit = runMethod;
    if (methodBusy) $('#methodForm').querySelectorAll('fieldset,input,select,textarea,button').forEach(e => e.disabled = true);
    if (methodLast?.kind === methodKind && methodLast?.event === methodEvent && journalRecords().some(r => r.id === methodLast.experiment)) renderMethodResult();
  } catch (e) {
    if (screen === 'methods' && generation === methodGeneration) $('#content').innerHTML = '<p class="error">' + esc(e.message) + '</p>';
  }
}
function renderMethodSources() {
  const d = journalRecords().find(r => r.id === methodRecord);
  selected = d?.id || null;
  if (!d?.events.some(e => e.id === methodEvent)) methodEvent = d?.events.at(-1)?.id || '';
  $('#methodEvent').innerHTML = '<option value="">Seleccionar seguimiento…</option>' + opts((d?.events || []).map(e => [e.id, (e.date || 'Sin fecha') + ' · ' + e.kind + (e.name ? ' · ' + e.name : '')]), methodEvent);
  renderMethodFiles();
}
function renderMethodFiles() {
  methodTable = null;
  particleInfo = null;
  const d = journalRecords().find(r => r.id === methodRecord),
    images = ['png', 'jpg', 'jpeg', 'tif', 'tiff', 'bmp'];
  const files = (d?.files || []).filter(f => f.event === methodEvent && methodRaw(f)).filter(f => methodKind === 'particles' ? images.includes(f.name.split('.').at(-1).toLowerCase()) : ['csv', 'txt', 'tsv', 'xlsx', 'ssm'].includes(f.name.split('.').at(-1).toLowerCase()));
  $('#methodFiles').innerHTML = files.map((f, i) => '<label class="check"><input class="method-source" type="' + (['uv', 'pl'].includes(methodKind) ? 'checkbox' : 'radio') + '" name="source_file" value="' + f.id + '" ' + (i === 0 ? 'checked' : '') + '>' + esc(f.name) + '</label>').join('') || '<p class="empty">No hay archivos compatibles en este seguimiento. Usa «Adjuntar datos».</p>';
  $('#methodFormat').textContent = methodKind === 'particles' ? 'Imagen 2D PNG, JPEG o TIFF de un solo plano. La escala se declara en nm/píxel.' : 'Tabla desde la primera fila: x,A,B…; o pares A_x,A_y,B_x,B_y. Sin títulos, unidades o fórmulas en las celdas numéricas. Consulta Ayuda y formatos.';
  $$('.method-source').forEach(el => el.onchange = loadMethodSource);
  loadMethodSource();
  loadMethodHistory();
}
async function loadMethodSource() {
  const id = $('.method-source:checked')?.value;
  if (!id) return;
  const rid = methodRecord;
  try {
    if (methodKind === 'particles') {
      const info = await api('image-info?experiment=' + rid + '&file=' + id);
      if (methodRecord !== rid || $('.method-source:checked')?.value !== id || screen !== 'methods') return;
      particleInfo = info;
      for (const [name, value] of Object.entries({
        roi_left: 0,
        roi_top: 0,
        roi_width: info.width,
        roi_height: info.height
      })) $('#methodForm [name="opt_' + name + '"]').value = value;
      await methodImage($('#particleImage'), rid, id);
      bindParticleROI();
    } else {
      const data = await api('standard-preview', {
        experiment: rid,
        file: id,
        layout: $('#methodForm [name=opt_layout]')?.value || 'shared',
        sheet: $('#methodForm [name=opt_sheet]')?.value || ''
      });
      if (methodRecord !== rid || $('.method-source:checked')?.value !== id || screen !== 'methods') return;
      methodTable = data;
      const select = $('#methodForm [name=opt_series_index]');
      if (select) select.innerHTML = opts(data.map((s, i) => [String(i), s.label]), '0');
    }
  } catch (e) {
    if (screen === 'methods' && $('#methodFormat')) $('#methodFormat').textContent = e.message;
  }
}
const methodInput = (name, label, value = '', type = 'number', attrs = '') => input('opt_' + name, label, value, type, attrs + (type === 'number' && !attrs.includes('step=') ? ' step="any"' : ''));
function methodParameterHTML() {
  const common = '<div class="grid three">' + methodInput('title', 'Título opcional', '', 'text') + methodInput('x_label', 'Etiqueta del eje X (opcional)', '', 'text') + methodInput('y_label', 'Etiqueta del eje Y (opcional)', '', 'text') + '</div><label class="check"><input name="opt_evaluate_wolfram" type="checkbox" checked>Evaluar el notebook con Wolfram y exportar su imagen (si falla se identifica la figura Python)</label>';
  const table = methodKind === 'particles' ? '' : '<div class="grid three"><label>Formato de tabla<select name="opt_layout">' + opts([['shared', 'X compartida: x,A,B…'], ['pairs', 'Pares: A_x,A_y,B_x,B_y']], 'shared') + '</select></label>' + methodInput('sheet', 'Hoja XLSX (vacío = primera)', '', 'text') + (['xps', 'ftir'].includes(methodKind) ? '<label>Serie a analizar<select name="opt_series_index"><option value="0">Primera serie</option></select></label>' : '') + '</div>';
  let html = '';
  if (['uv', 'pl'].includes(methodKind)) html = '<div class="grid three"><label>Normalización<select name="opt_normalization">' + opts([['none', 'Ninguna'], ['max', 'Por máximo'], ['area', 'Por área']], 'none') + '</select></label>' + methodInput('lo', 'X mínima (opcional)') + methodInput('hi', 'X máxima (opcional)') + '</div>' + text('opt_labels', 'Nombres de series (opcional; uno por línea)');
  if (methodKind === 'plqy') html = '<p class="notice">Exactamente dos series: muestra primero y Rodamina B después. Usa al menos tres diluciones por serie con 0 &lt; A ≤ 0.10 en λexc; áreas PL corregidas por blanco. No hay un Φ universal para Rodamina B.</p><div class="grid three">' + methodInput('phi_reference', 'Φ de Rodamina B (fracción 0–1)', '', 'number', 'required min="0.000001" max="1" step="any"') + methodInput('n_sample', 'Índice de refracción de la muestra', '', 'number', 'required min="0.01" step="any"') + methodInput('n_reference', 'Índice de refracción de la referencia', '', 'number', 'required min="0.01" step="any"') + '</div>' + text('opt_reference_source', 'Fuente de Φ: referencia, solvente y temperatura', '', 'class="wide" required') + text('opt_conditions', 'Condiciones: λexc, solventes, detector, rendijas y corrección espectral', '', 'class="wide" required');
  if (methodKind === 'xps') html = '<div class="grid three"><label>Material propuesto<select name="opt_material">' + opts(Object.keys(methodCatalog.materials).map(k => [k, k]), 'CsPbBr3/PbS') + '</select></label><label>Región<select name="opt_region" id="xpsRegion">' + opts(Object.keys(methodCatalog.regions).map(k => [k, k]), 'Pb 4f') + '</select></label><label>Perfil<select name="opt_shape">' + opts([['voigt', 'Voigt (convolución real)'], ['pseudo_voigt', 'Pseudo-Voigt (suma)'], ['gaussian', 'Gaussiano'], ['lorentzian', 'Lorentziano']], 'voigt') + '</select></label><label>Fondo<select name="opt_background">' + opts([['shirley', 'Shirley iterativo fijo'], ['linear', 'Lineal entre extremos'], ['none', 'Ninguno (datos ya corregidos)']], 'shirley') + '</select></label><label>Señal<select name="opt_intensity_unit">' + opts([['cps', 'CPS'], ['counts', 'Cuentas sin normalizar'], ['arb', 'Unidades arbitrarias']], 'cps') + '</select></label><label>Pesos<select name="opt_weighting">' + opts([['uniform', 'Uniformes'], ['poisson', 'Poisson (sólo cuentas)']], 'uniform') + '</select></label>' + methodInput('lo', 'BE mínima (eV)', 134) + methodInput('hi', 'BE máxima (eV)', 147) + methodInput('energy_shift', 'Corrección de energía (eV)', 0, 'number', 'step="any"') + methodInput('instrument_fwhm', 'Cota instrumental FWHM (eV; 0 = no declarada)', 0, 'number', 'min="0" step="any"') + methodInput('endpoint_points', 'Puntos promediados por extremo', 3, 'number', 'min="1" max="30"') + methodInput('starts', 'Arranques de optimización', 6, 'number', 'min="1" max="20"') + '<label>Pérdida<select name="opt_loss">' + opts([['linear', 'Mínimos cuadrados'], ['soft_l1', 'Soft L1 (robusta)'], ['huber', 'Huber (robusta)']], 'linear') + '</select></label>' + methodInput('f_scale', 'Escala residual para pérdida robusta', 1, 'number', 'min="0.000001" step="any"') + methodInput('bootstrap', 'Réplicas bootstrap (0 = desactivado)', 0, 'number', 'min="0" max="40"') + '</div>' + text('opt_calibration_note', 'Calibración de energía, instrumento y referencia utilizada', '', 'class="wide" required') + '<p class="notice">Los dobletes comparten FWHM y mezcla; la razón es de áreas débil/fuerte. Los centros iniciales y cotas necesitan justificación experimental. No se fija C 1s ni un FWHM universal. Pb⁰ sólo se añade si lo propones explícitamente.</p><div id="xpsComponents"></div><button id="xpsAddComponent" type="button">＋ Componente químico / doblete</button><button id="xpsEstimate" type="button">Estimar primer centro desde el máximo</button>';
  if (methodKind === 'ftir') html = '<div class="grid three"><label>Señal original<select name="opt_signal_unit">' + opts([['absorbance', 'Absorbancia'], ['percent_transmittance', 'Transmitancia (%)'], ['transmittance', 'Transmitancia (fracción)']], 'absorbance') + '</select></label><label>Línea base<select name="opt_baseline">' + opts([['none', 'Ninguna'], ['linear', 'Lineal'], ['als', 'ALS asimétrico']], 'none') + '</select></label>' + methodInput('lo', 'Número de onda mínimo (cm⁻¹)') + methodInput('hi', 'Número de onda máximo (cm⁻¹)') + methodInput('lambda', 'Suavidad ALS (λ)', 1000000, 'number', 'min="1" step="any"') + methodInput('asymmetry', 'Asimetría ALS (p)', .01, 'number', 'min="0.00001" max="0.49" step="any"') + methodInput('prominence', 'Prominencia mínima (vacío = estimada)') + methodInput('min_distance', 'Distancia entre bandas (cm⁻¹)', 5, 'number', 'min="0" step="any"') + methodInput('smooth_window', 'Ventana Savitzky–Golay para detección (0 = ninguna)', 0, 'number', 'min="0" max="501"') + '</div><p class="meta">Se conserva la señal original. Savitzky–Golay afecta sólo la detección de bandas. Las anchuras son a media prominencia, no FWHM de una deconvolución.</p>';
  if (methodKind === 'particles') html = '<div class="particle-layout"><div><div class="row"><button type="button" id="particleScale">Marcar barra de escala</button><small>Arrastra para delimitar la ROI; excluye barra y texto.</small></div><div id="particleStage"><img id="particleImage" alt="Imagen original para seleccionar ROI"><div id="particleROI"></div><div id="particleScaleLine"></div></div></div><div><div class="grid">' + methodInput('scale_nm', 'Longitud indicada por la barra (nm)', '', 'number', 'min="0.000001" step="any"') + methodInput('scale_pixels', 'Longitud de la barra (píxeles)', '', 'number', 'min="0.000001" step="any"') + methodInput('nm_per_pixel', 'Escala (nm/píxel)', '', 'number', 'required min="0.000001" step="any"') + '<label>Partículas<select name="opt_polarity">' + opts([['dark', 'Oscuras sobre fondo claro'], ['bright', 'Claras sobre fondo oscuro']], 'dark') + '</select></label>' + methodInput('roi_left', 'ROI: izquierda (px)', 0) + methodInput('roi_top', 'ROI: arriba (px)', 0) + methodInput('roi_width', 'ROI: ancho (px)') + methodInput('roi_height', 'ROI: alto (px)') + methodInput('min_area', 'Área mínima (px²)', 10) + methodInput('max_area', 'Área máxima (vacío = toda la ROI)') + methodInput('blur_sigma', 'Filtro Gaussiano (σ px; 0 = ninguno)', .8, 'number', 'min="0" max="5" step="any"') + '<label>Umbral<select name="threshold_mode"><option value="auto">Otsu automático</option><option value="manual">Manual</option></select></label>' + methodInput('threshold', 'Umbral manual (0–1)', .5, 'number', 'min="0" max="1" step="any"') + methodInput('min_circularity', 'Circularidad mínima (0 = sin filtro)', 0, 'number', 'min="0" max="1" step="any"') + '</div><label class="check"><input name="opt_exclude_border" type="checkbox" checked>Excluir objetos que tocan el borde</label><label class="check"><input name="opt_watershed" type="checkbox">Separar objetos unidos mediante watershed (revisar sobresegmentación)</label>' + methodInput('watershed_tolerance', 'Tolerancia de marcadores watershed', .5, 'number', 'min="0" step="any"') + methodInput('exclude_ids', 'Excluir IDs de objetos (separados por coma)', '', 'text') + '</div></div>' + text('opt_calibration_note', 'Origen de la calibración y notas de selección de imagen', '', 'class="wide" required');
  return table + html + '<hr>' + common;
}
function bindMethodParameters() {
  for (const el of $$('#methodForm [name=opt_layout],#methodForm [name=opt_sheet]')) el.onchange = loadMethodSource;
  if (methodKind === 'xps') {
    addXpsComponent();
    $('#xpsAddComponent').onclick = () => addXpsComponent();
    $('#xpsRegion').onchange = () => {
      const r = methodCatalog.regions[$('#xpsRegion').value];
      $('[name=opt_lo]').value = r.window[0];
      $('[name=opt_hi]').value = r.window[1];
      $('#xpsComponents').innerHTML = '';
      addXpsComponent();
    };
    $('#xpsEstimate').onclick = () => {
      if (!methodTable) {
        toast('Selecciona primero un archivo con formato válido.');
        return;
      }
      const points = methodTable[Number($('[name=opt_series_index]').value)]?.points || [],
        lo = Number($('[name=opt_lo]').value),
        hi = Number($('[name=opt_hi]').value),
        shift = Number($('[name=opt_energy_shift]').value),
        split = methodCatalog.regions[$('#xpsRegion').value].split;
      const included = points.filter(p => p[0] + shift >= lo && p[0] + shift <= hi - split);
      if (!included.length) return;
      const peak = included.reduce((a, b) => b[1] > a[1] ? b : a);
      $('#xpsComponents [data-c=center]').value = peak[0] + shift;
    };
  }
  if (methodKind === 'particles') {
    $('#particleScale').onclick = () => {
      particleMarkScale = !particleMarkScale;
      $('#particleScale').classList.toggle('active', particleMarkScale);
    };
    for (const name of ['scale_nm', 'scale_pixels']) $('[name=opt_' + name + ']').oninput = () => {
      const nm = Number($('[name=opt_scale_nm]').value),
        px = Number($('[name=opt_scale_pixels]').value);
      if (nm > 0 && px > 0) $('[name=opt_nm_per_pixel]').value = nm / px;
    };
  }
}
function addXpsComponent() {
  if ($$('.xps-component').length >= 6) {
    toast('Máximo seis componentes químicos por región.');
    return;
  }
  const region = methodCatalog.regions[$('#xpsRegion').value],
    div = document.createElement('details');
  div.className = 'xps-component';
  div.open = true;
  const f = (key, label, val = '', required = false) => '<label>' + label + '<input data-c="' + key + '" value="' + val + '" type="' + (['label', 'reference'].includes(key) ? 'text' : 'number') + '" step="any" ' + (required ? 'required' : '') + '></label>';
  div.innerHTML = '<summary>Componente químico ' + ($$('.xps-component').length + 1) + '</summary><div class="grid three">' + f('label', 'Nombre / fase propuesta', 'Componente ' + ($$('.xps-component').length + 1), true) + f('center', 'Centro inicial fuerte (eV)', '', true) + f('center_min', 'Centro mínimo (vacío = inicial − 0.6)') + f('center_max', 'Centro máximo (vacío = inicial + 0.6)') + f('fwhm', 'FWHM inicial (eV)', 1) + f('fwhm_min', 'FWHM mínima (eV)', .2) + f('fwhm_max', 'FWHM máxima (eV)', 2.5) + f('eta', 'η de forma (0–1; ver criterios)', .3) + f('split', 'Separación del doblete (eV)', region.split) + f('ratio', 'Área débil / fuerte', region.ratio) + f('reference', 'Referencia del componente (opcional)') + '</div><button type="button" class="remove-component">Quitar componente</button>';
  $('#xpsComponents').append(div);
  div.querySelector('.remove-component').onclick = () => div.remove();
}
function bindParticleROI() {
  const image = $('#particleImage'),
    stage = $('#particleStage');
  let start = null;
  if (!image || !particleInfo) return;
  const point = e => {
    const r = image.getBoundingClientRect();
    return {
      x: Math.max(0, Math.min(particleInfo.width, Math.round((e.clientX - r.left) / r.width * particleInfo.width))),
      y: Math.max(0, Math.min(particleInfo.height, Math.round((e.clientY - r.top) / r.height * particleInfo.height)))
    };
  };
  image.onpointerdown = e => {
    start = point(e);
    image.setPointerCapture(e.pointerId);
    e.preventDefault();
  };
  image.onpointermove = e => {
    if (!start) return;
    const end = point(e),
      left = Math.min(start.x, end.x),
      top = Math.min(start.y, end.y),
      width = Math.abs(end.x - start.x),
      height = Math.abs(end.y - start.y),
      box = $('#particleROI');
    if (particleMarkScale) {
      const line = $('#particleScaleLine');
      const r = image.getBoundingClientRect(),
        dx = (end.x - start.x) / particleInfo.width * r.width,
        dy = (end.y - start.y) / particleInfo.height * r.height;
      line.style.cssText = 'display:block;left:' + start.x / particleInfo.width * 100 + '%;top:' + start.y / particleInfo.height * 100 + '%;width:' + Math.hypot(dx, dy) + 'px;transform:rotate(' + Math.atan2(dy, dx) + 'rad)';
      return;
    }
    box.style.cssText = 'display:block;left:' + left / particleInfo.width * 100 + '%;top:' + top / particleInfo.height * 100 + '%;width:' + width / particleInfo.width * 100 + '%;height:' + height / particleInfo.height * 100 + '%';
  };
  image.onpointerup = e => {
    if (!start) return;
    const end = point(e);
    if (particleMarkScale) {
      $('[name=opt_scale_pixels]').value = Math.hypot(end.x - start.x, end.y - start.y).toFixed(4);
      $('[name=opt_scale_pixels]').dispatchEvent(new Event('input'));
      particleMarkScale = false;
      $('#particleScale').classList.remove('active');
    } else {
      const roi = {
        roi_left: Math.min(start.x, end.x),
        roi_top: Math.min(start.y, end.y),
        roi_width: Math.abs(end.x - start.x),
        roi_height: Math.abs(end.y - start.y)
      };
      if (roi.roi_width >= 5 && roi.roi_height >= 5) for (const [k, v] of Object.entries(roi)) $('[name=opt_' + k + ']').value = v;
    }
    $('#methodForm').dataset.dirty = 'true';
    start = null;
  };
  for (const name of ['roi_left', 'roi_top', 'roi_width', 'roi_height']) $('[name=opt_' + name + ']').addEventListener('input', () => {
    const values = Object.fromEntries(['roi_left', 'roi_top', 'roi_width', 'roi_height'].map(k => [k, Number($('[name=opt_' + k + ']').value)]));
    const box = $('#particleROI');
    if (values.roi_width < 5 || values.roi_height < 5 || values.roi_left < 0 || values.roi_top < 0 || values.roi_left + values.roi_width > particleInfo.width || values.roi_top + values.roi_height > particleInfo.height) {
      box.style.display = 'none';
      return;
    }
    box.style.cssText = 'display:block;left:' + values.roi_left / particleInfo.width * 100 + '%;top:' + values.roi_top / particleInfo.height * 100 + '%;width:' + values.roi_width / particleInfo.width * 100 + '%;height:' + values.roi_height / particleInfo.height * 100 + '%';
  });
  image.onpointercancel = () => start = null;
}
async function runMethod(event) {
  event.preventDefault();
  if (methodBusy) return;
  const form = $('#methodForm'),
    options = {},
    files = $$('.method-source:checked').map(e => e.value),
    rid = methodRecord,
    eid = methodEvent,
    kind = methodKind;
  if (!files.length || !eid) {
    toast('Selecciona seguimiento y datos originales.');
    return;
  }
  for (const el of form.querySelectorAll('[name^=opt_]')) {
    const key = el.name.slice(4);
    if (el.type === 'checkbox') options[key] = el.checked;else if (el.value.trim() !== '') options[key] = el.type === 'number' ? Number(el.value) : el.value.trim();
  }
  if (options.labels) options.labels = options.labels.split('\n').map(s => s.trim()).filter(Boolean);
  if (kind === 'particles') {
    options.threshold = $('[name=threshold_mode]').value === 'auto' ? 'auto' : Number(options.threshold);
    options.exclude_ids = (options.exclude_ids || '').split(',').filter(s => s.trim()).map(s => Number(s.trim()));
    delete options.scale_nm;
    delete options.scale_pixels;
  }
  if (kind === 'xps') options.components = $$('.xps-component').map(row => {
    const c = {};
    row.querySelectorAll('[data-c]').forEach(el => {
      if (el.value.trim() !== '') c[el.dataset.c] = el.type === 'number' ? Number(el.value) : el.value.trim();
    });
    return c;
  });
  methodBusy = true;
  form.querySelectorAll('input,select,textarea,button').forEach(e => e.disabled = true);
  $('#methodProgress').textContent = 'Procesando en un motor separado; el cierre se habilita al terminar. XPS con bootstrap o Wolfram puede tardar unos minutos.';
  $('#methodError').hidden = true;
  try {
    const result = await api('method-run', {
      experiment: rid,
      event: eid,
      kind,
      files,
      options
    });
    methodLast = {
      ...result,
      experiment: rid,
      event: eid,
      kind
    };
    if (screen === 'methods' && $('#methodForm') && methodKind === kind && methodRecord === rid && methodEvent === eid) delete $('#methodForm').dataset.dirty;
    state = await api('state');
    toast('Paquete de análisis guardado con sus fuentes.');
  } catch (err) {
    if (screen === 'methods' && $('#methodError') && methodKind === kind) {
      $('#methodError').hidden = false;
      $('#methodError').textContent = err.message;
    } else error(err);
  } finally {
    methodBusy = false;
    if (screen === 'methods' && $('#methodForm')) {
      $('#methodForm').querySelectorAll('input,select,textarea,button').forEach(e => e.disabled = false);
      $('#methodProgress').textContent = 'Motor disponible.';
      if (methodLast?.kind === methodKind && methodLast?.experiment === methodRecord && methodLast?.event === methodEvent) renderMethodResult();
      loadMethodHistory();
    }
  }
}
function renderMethodResult() {
  const result = methodLast,
    summary = result.summary,
    host = $('#methodResult');
  if (!host) return;
  const details = summary.components ? '<div class="table-scroll"><table><thead><tr><th>Componente</th><th>BE (eV)</th><th>FWHM (eV)</th><th>Área</th><th>Fracción de área</th></tr></thead><tbody>' + summary.components.map(c => '<tr><td>' + esc(c.label) + '</td><td>' + c.center.toFixed(4) + '</td><td>' + c.fwhm.toFixed(4) + '</td><td>' + c.area.toPrecision(5) + '</td><td>' + c.area_fraction.toFixed(4) + '</td></tr>').join('') + '</tbody></table></div><p class="meta">RMSE ' + summary.metrics.rmse.toPrecision(4) + ' · R² ' + summary.metrics.r2.toFixed(5) + ' · rango del Jacobiano ' + summary.metrics.jacobian_rank + '/' + summary.metrics.free_parameters + '</p>' : summary.quantum_yield ? '<h3>PLQY relativo: ' + summary.quantum_yield.percent.toFixed(3) + ' %</h3><p>Error de ajuste solamente: ' + (100 * summary.quantum_yield.fit_se_only).toFixed(3) + ' puntos porcentuales.</p>' : summary.accepted ? '<p><strong>' + summary.accepted + ' objetos aceptados</strong> · mediana ' + summary.median_nm.toFixed(3) + ' nm · media ' + summary.mean_nm.toFixed(3) + ' nm</p>' : summary.bands ? '<p>' + summary.bands.length + ' bandas candidatas. Tabla completa en Bandas.csv.</p>' : '';
  host.innerHTML = '<div class="card"><div class="row between"><h2>Resultado guardado</h2><div><button id="methodWorkflow">Estado de la medición</button><button id="methodOpenData">Ver resultados en carpeta</button><button id="methodReproduction">Ver motor reproducible</button></div></div>' + '<p class="meta">' + esc([result.context?.record_name, result.context?.event_kind, result.context?.event_date].filter(Boolean).join(' · ')) + '</p>' + details + (summary.warnings || []).map(w => '<p class="notice">' + esc(w) + '</p>').join('') + '<p class="meta">' + esc(result.rendering.note) + '</p><figure class="method-result-figure"><img id="methodPreview" alt="Gráfica del método"></figure>' + (result.kind === 'particles' ? '<div class="two"><figure><img id="methodSegmentation" alt="Partículas aceptadas y numeradas"><figcaption>Superposición de objetos aceptados</figcaption></figure><figure><img id="methodMask" alt="Segmentación completa"><figcaption>Máscara / etiquetas antes del filtro</figcaption></figure></div>' : '') + '</div>';
  const open = (f, which = 'attachment') => f ? api('open', {
    id: result.experiment,
    file: f.id,
    which
  }).catch(error) : toast('Archivo no disponible.');
  $('#methodWorkflow').onclick = () => {const record=state.experiments.find(r=>r.id===result.experiment),event=record?.events.find(e=>e.id===methodEvent);if(record&&event)openMeasurementWorkflow(record,event);};
  $('#methodOpenData').onclick = () => open(result.files.find(f => f.role === 'notebook'), 'working-folder');
  $('#methodReproduction').onclick = () => open(result.files.find(f => f.role === 'notebook'), 'working-folder');
  const preview = result.files.find(f => f.role === 'preview');
  if (preview) methodImage($('#methodPreview'), result.experiment, preview.id, true).catch(error);
  if (result.kind === 'particles') for (const [id, name] of [['methodSegmentation', 'Segmentacion.png'], ['methodMask', 'Mascara.png']]) {
    const file = result.files.find(f => f.name === name);
    if (file) methodImage($('#' + id), result.experiment, file.id).catch(error);
  }
}
async function methodImage(img, record, file, preview = false) {
  const response = await fetch('/api/' + (preview ? 'preview' : 'image') + '?experiment=' + record + '&file=' + file, {
    headers: {
      'X-Bitacora-Token': token
    }
  });
  if (!response.ok) {
    const msg = await response.json();
    throw Error(msg.error);
  }
  const url = URL.createObjectURL(await response.blob());
  img.onload = img.onerror = () => URL.revokeObjectURL(url);
  if (document.body.contains(img)) img.src = url;else URL.revokeObjectURL(url);
}
function methodReferenceDialog() {
  modal('<h2>Fuentes y criterios</h2><p>Las restricciones son editables. La base NIST se consulta mediante su enlace; no se replica ni se afirma que cada energía proceda de una descarga de esa base.</p>' + methodCatalog.references.map(r => '<div class="reference-row"><strong>' + esc(r.title) + '</strong><p>' + esc(r.use) + '</p><button type="button" data-reference="' + r.id + '">Abrir fuente</button></div>').join(''), null, '', false);
  $$('[data-reference]').forEach(b => b.onclick = () => api('reference', {
    id: b.dataset.reference
  }).catch(error));
}
async function loadMethodHistory() {
  const rid = methodRecord,
    eid = methodEvent,
    kind = methodKind,
    host = $('#methodHistoryContent');
  if (!host) return;
  if (!rid || !eid) {
    host.innerHTML = '<p class="meta">Selecciona un seguimiento para consultar sus versiones.</p>';
    return;
  }
  try {
    const entries = await api('method-history?experiment=' + rid + '&event=' + eid);
    if (screen !== 'methods' || rid !== methodRecord || eid !== methodEvent || kind !== methodKind) return;
    methodHistory = entries.filter(m => m.kind === kind);
    host.innerHTML = methodHistory.length ? '<div class="row"><select id="methodHistorySelect">' + opts(methodHistory.map((m, i) => [String(i), m.created.slice(0, 19).replace('T', ' ') + ' · ' + (m.options.title || methodCatalog.methods.find(t => t.id === kind)?.label || kind)]), '0') + '</select><button type="button" id="methodHistoryShow">Ver resultado</button><button type="button" id="methodHistoryLoad">Cargar parámetros y fuentes</button></div>' : '<p class="meta">Aún no hay versiones de este método. Cada ejecución se conserva por separado.</p>';
    if ($('#methodHistoryShow')) $('#methodHistoryShow').onclick = () => {
      methodLast = methodHistory[Number($('#methodHistorySelect').value)];
      renderMethodResult();
      $('#methodResult').scrollIntoView({
        block: 'start'
      });
    };
    if ($('#methodHistoryLoad')) $('#methodHistoryLoad').onclick = () => loadMethodParameters(methodHistory[Number($('#methodHistorySelect').value)]).catch(error);
  } catch (e) {
    if (document.body.contains(host)) host.textContent = e.message;
  }
}
async function loadMethodParameters(saved) {
  if (methodBusy) return;
  const sourceIds = saved.sources.map(s => s.id);
  $$('.method-source').forEach(el => el.checked = sourceIds.includes(el.value));
  for (const key of ['layout', 'sheet']) {
    const el = $('[name=opt_' + key + ']');
    if (el && saved.options[key] !== undefined) el.value = saved.options[key];
  }
  await loadMethodSource();
  for (const [key, val] of Object.entries(saved.options)) {
    const el = $('[name="opt_' + key + '"]');
    if (!el) continue;
    if (el.type === 'checkbox') el.checked = !!val;else if (key === 'labels') el.value = val.join('\n');else if (key === 'exclude_ids') el.value = val.join(', ');else if (typeof val !== 'object') el.value = val;
  }
  if (saved.kind === 'xps') {
    $('#xpsComponents').innerHTML = '';
    for (const component of saved.options.components) {
      addXpsComponent();
      const row = $$('.xps-component').at(-1);
      for (const [key, val] of Object.entries(component)) {
        const el = row.querySelector('[data-c="' + key + '"]');
        if (el) el.value = val;
      }
    }
  }
  if (saved.kind === 'particles') {
    $('[name=threshold_mode]').value = saved.options.threshold === 'auto' ? 'auto' : 'manual';
    $('[name=opt_roi_width]').dispatchEvent(new Event('input', {
      bubbles: true
    }));
  }
  $('#methodForm').dataset.dirty = 'true';
  toast('Parámetros y fuentes cargados. Revísalos antes de ejecutar una nueva versión.');
  $('#methodParameters').scrollIntoView({
    block: 'start'
  });
}
