'use strict';

const colors = ['#24664e', '#ba783c', '#427a9d', '#976aab', '#c14f64', '#637a39', '#6963af'];
function spectralFiles(d) {
  return d.files.filter(f => /\.(csv|ssm|txt|tsv)$/i.test(f.name));
}
function chart(series, xLabel = 'Longitud de onda (nm)', yLabel = 'Señal', normalize = false, mode = 'uv') {
  if (!series.length) return '<div class="empty">Selecciona un archivo y añade una serie para visualizarla.</div>';
  const style = state?.configuration?.plot_styles?.[mode] || {},
    palette = style.colors || colors,
    font = style.font_size || 13,
    width = style.line_width || 2,
    legend = style.legend !== false;
  xLabel = style.x_label || xLabel;
  yLabel = normalize ? 'Intensidad normalizada (u. a.)' : style.y_label || yLabel;
  let prepared = series.map(s => ({
    ...s,
    points: s.points.map(p => [p[0], p[1]])
  }));
  if (normalize) prepared.forEach(s => {
    const m = s.points.reduce((v, p) => Math.max(v, p[1]), -Infinity);
    if (m > 0) s.points = s.points.map(([x, y]) => [x, y / m]);
  });
  let x0 = Infinity,
    x1 = -Infinity,
    y0 = Infinity,
    y1 = -Infinity;
  for (const s of prepared) for (const [x, y] of s.points) {
    x0 = Math.min(x0, x);
    x1 = Math.max(x1, x);
    y0 = Math.min(y0, y);
    y1 = Math.max(y1, y);
  }
  if (x0 === x1) x1 = x0 + 1;
  if (y1 <= y0) y1 = y0 + 1;
  const left = Math.max(90, font * 6),
    right = legend ? 620 : 850,
    top = 45,
    bottom = 365,
    height = Math.max(465, legend ? 80 + series.length * 25 : 0),
    X = x => left + (x - x0) / (x1 - x0) * (right - left),
    Y = y => bottom - (y - y0) / (y1 - y0) * (bottom - top),
    color = (s, i) => s.color || palette[i % palette.length];
  let svg = `<svg class="chart" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 ${height}" role="img" aria-label="${esc(yLabel)} en función de ${esc(xLabel)}">
<rect width="1000" height="${height}" fill="${esc(style.background || '#ffffff')}"/>${style.title ? `<text x="${(left + right) / 2}" y="23" text-anchor="middle" font-size="${font + 2}" fill="black" font-weight="bold">${esc(style.title)}</text>` : ''}<rect x="${left}" y="${top}" width="${right - left}" height="${bottom - top}" fill="none" stroke="black" stroke-width="1.5"/>`;
  for (let i = 0; i <= 5; i++) {
    const x = x0 + (x1 - x0) * i / 5,
      y = y0 + (y1 - y0) * i / 5;
    svg += `<path d="M${X(x)} ${bottom}v-6 M${X(x)} ${top}v6 M${left} ${Y(y)}h6 M${right} ${Y(y)}h-6" stroke="black"/>
<text x="${X(x)}" y="${bottom + font + 9}" text-anchor="middle" font-size="${font - 2}" fill="black">${Math.abs(x1 - x0) < 1 ? x.toPrecision(3) : x.toFixed(1)}</text>
<text x="${left - 12}" y="${Y(y) + 4}" text-anchor="end" font-size="${font - 2}" fill="black">${y.toPrecision(3)}</text>`;
  }
  prepared.forEach((s, i) => {
    if (s.scatter) svg += s.points.map(([x, y]) => `<circle cx="${X(x)}" cy="${Y(y)}" r="4" fill="${esc(color(s, i))}"/>`).join('');else svg += `<polyline points="${s.points.map(([x, y]) => X(x).toFixed(2) + ',' + Y(y).toFixed(2)).join(' ')}" fill="none" stroke="${esc(color(s, i))}" stroke-width="${width}"/>`;
  });
  svg += `<text x="${(left + right) / 2}" y="${bottom + font * 3 + 14}" text-anchor="middle" font-size="${font}" fill="black" font-weight="bold">${esc(xLabel)}</text>
<text transform="translate(22 ${(top + bottom) / 2}) rotate(-90)" text-anchor="middle" font-size="${font}" fill="black" font-weight="bold">${esc(yLabel)}</text>${legend ? series.map((s, i) => `<path d="M650 ${top + 15 + i * 25}h22" stroke="${esc(color(s, i))}" stroke-width="${width}"/>
<text x="680" y="${top + 20 + i * 25}" font-size="${font}" fill="black">${esc(s.label)}</text>`).join('') : ''}</svg>`;
  return svg;
}
function renderPlots() {
  const d = cur();
  viewHost().innerHTML = `<div class="card">
<button id="attachPlot" class="primary">📎 Adjuntar datos</button>
<h2>UV-Vis y PL · vista rápida</h2>
<div class="grid three">
<label>Archivo<select id="plotFile">
<option value="">Seleccionar…</option>${opts(spectralFiles(d).map(f => [f.id, f.name]))}</select>
</label>
<label>Serie / par de columnas<select id="plotColumn">
</select>
</label>
<label>Tipo de señal<select id="plotType">
<option value="uv">UV-Vis · absorbancia</option>
<option value="pl">PL · intensidad</option>
</select>
</label>
</div>
<div class="row topgap">
<button id="plotAdd" class="primary">Añadir a la gráfica</button>
<button id="plotClear">Limpiar</button>
<label class="check">
<input id="norm" type="checkbox">Normalizar sólo para comparar forma</label>
<button id="svg">Exportar SVG</button>
</div>
<p class="notice">Se muestran datos originales, sin suavizado. Las series quedan ordenadas por longitud de onda. Para comparaciones cuantitativas usa condiciones instrumentales iguales y registra el blanco.</p>
<div id="plot">
</div>
<div id="seriesStyles">
</div>
<details>
<summary>Leer absorbancia o integrar una serie</summary>
<div class="grid three">${input('exc', 'λ excitación (nm)', '', 'number', 'id="exc" step="any"')}${input('lo', 'Límite inferior (nm)', 480, 'number', 'id="lo" step="any"')}${input('hi', 'Límite superior (nm)', 600, 'number', 'id="hi" step="any"')}${input('base', 'Blanco constante (señal)', 0, 'number', 'id="base" step="any"')}</div>
<button id="integrate" class="topgap">Calcular sobre la serie seleccionada</button>
<p id="integrated">
</p>
<p class="notice">El blanco constante se resta antes de integrar por trapecios. Para un blanco espectral variable, corrige la curva en Mathematica antes de usar el área. La normalización visual no interviene en este cálculo.</p>
</details>
</div>`;
  $('#attachPlot').onclick = () => attachFilesForm();
  let available = [],
    spectrumRequest = 0;
  $('#plotFile').onchange = async () => {
    const request = ++spectrumRequest,
      file = $('#plotFile').value;
    available = [];
    $('#plotColumn').innerHTML = '';
    if (!file) return;
    try {
      const loaded = await api('spectrum?experiment=' + d.id + '&file=' + file);
      if (request !== spectrumRequest || cur()?.id !== d.id || tab !== 'plots') return;
      available = loaded;
      $('#plotColumn').innerHTML = opts(available.map(s => [String(s.column), `${s.label} · columnas ${s.column},${s.column + 1}`]));
    } catch (e) {
      if (request === spectrumRequest) error(e);
    }
  };
  const draw = () => {
    $('#plot').innerHTML = chart(chartSeries, 'Longitud de onda (nm)', $('#plotType').value === 'uv' ? 'Absorbancia (adimensional)' : 'Intensidad PL (u. a.)', $('#norm').checked, $('#plotType').value);
    drawSeriesEditors(draw);
  };
  draw();
  $('#plotAdd').onclick = () => {
    const s = available.find(s => s.column === Number($('#plotColumn').value));
    if (!s) {
      toast('Selecciona primero un archivo.');
      return;
    }
    const styleKey = d.id + '|' + $('#plotFile').value + '|' + s.column,
      override = state.configuration.series_styles?.[styleKey] || {};
    chartSeries.push({
      ...s,
      style_key: styleKey,
      label: override.label || d.files.find(f => f.id === $('#plotFile').value).name + ' · ' + s.label,
      color: override.color
    });
    draw();
  };
  $('#norm').onchange = draw;
  $('#plotType').onchange = () => {
    chartSeries = [];
    draw();
  };
  $('#plotClear').onclick = () => {
    chartSeries = [];
    draw();
  };
  $('#svg').onclick = () => {
    const svg = $('#plot svg');
    if (svg) saveBlob(new Blob([svg.outerHTML], {
      type: 'image/svg+xml'
    }), d.name + '-espectros.svg');
  };
  $('#integrate').onclick = async () => {
    try {
      const r = await api('integrate', {
        experiment: d.id,
        file: $('#plotFile').value,
        column: $('#plotColumn').value,
        lo: $('#lo').value,
        hi: $('#hi').value,
        baseline: $('#base').value,
        excitation: $('#exc').value
      });
      $('#integrated').textContent = `Área = ${r.area.toPrecision(8)} (señal·nm)${r.absorbance !== null ? ' · A(λexc) = ' + r.absorbance.toPrecision(6) : ''}`;
    } catch (e) {
      error(e);
    }
  };
}
function qyRow(role, i) {
  const d = cur(),
    candidates = role === 'sample' ? [d] : state.experiments.filter(x => x.id !== d.id);
  return `<div class="card qyitem" data-role="${role}" style="padding:12px;margin-bottom:10px">
<div class="grid three">${input('dilution', 'Dilución / etiqueta', (role === 'sample' ? 'D' : 'RB') + (i + 1))}${input('a', 'A(λexc)', '', 'number', 'step="any" min="0" max="0.1"')}${input('area', 'Área corregida (o usar archivo)', '', 'number', 'step="any"')}<label class="wide">Archivo PL (opcional si el área es manual)<select name="pl_file">
<option value="">Área manual</option>${candidates.map(x => spectralFiles(x).map(f => `<option value="${x.id}|${f.id}">${esc(x.name)} / ${esc(f.name)}</option>`).join('')).join('')}</select>
</label>${input('column', 'Columna λ (intensidad = λ+1)', 1, 'number', 'min="1" step="1"')}${input('baseline', 'Blanco constante', 0, 'number', 'step="any"')}<button type="button" class="small uvpick">Tomar A desde UV-Vis</button>
</div>
<div class="meta uvtrace">
</div>
<button type="button" class="small remove topgap">Quitar dilución</button>
</div>`;
}
function bindQyRows() {
  $$('.qyitem').forEach(row => {
    row.querySelector('.remove').onclick = () => row.remove();
    row.querySelector('.uvpick').onclick = () => uvPicker(row);
  });
}
function uvPicker(row) {
  const files = state.experiments.flatMap(d => spectralFiles(d).filter(f => /\.(csv|txt|tsv)$/i.test(f.name)).map(f => [d.id + '|' + f.id, d.name + ' / ' + f.name]));
  modal(`<h2>Absorbancia de esta dilución</h2>
<p>Selecciona el par de columnas de esa misma dilución y el blanco ya corregido.</p>
<label>Archivo UV-Vis<select name="file">${opts(files)}</select>
</label>
<div class="grid">${input('column', 'Columna λ (Abs = λ+1)', 3, 'number', 'required min="1" step="1"')}${input('excitation', 'Longitud de excitación (nm)', $('#qyExc').value, 'number', 'required step="any" min="1"')}</div>`, async f => {
    const [experiment, file] = f.get('file').split('|');
    const series = await api('spectrum?experiment=' + experiment + '&file=' + file);
    const s = series.find(s => s.column === Number(f.get('column')));
    if (!s) throw Error('Ese par de columnas no contiene un espectro.');
    const x = Number(f.get('excitation')),
      p = s.points;
    if (x < p[0][0] || x > p.at(-1)[0]) throw Error('Excitación fuera del rango UV-Vis.');
    let y;
    for (let i = 0; i < p.length; i++) {
      if (p[i][0] === x) {
        y = p[i][1];
        break;
      }
      if (p[i][0] > x) {
        const a = p[i - 1],
          b = p[i];
        y = a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]);
        break;
      }
    }
    row.querySelector('[name=a]').value = y;
    row.closest('form').dataset.dirty = 'true';
    row.dataset.uv = JSON.stringify({
      experiment,
      file,
      column: Number(f.get('column')),
      excitation: x
    });
    row.querySelector('.uvtrace').textContent = 'A tomada de UV-Vis · ' + s.label + ' · ' + x + ' nm';
  }, 'Usar absorbancia', false);
}
function renderQy() {
  const d = cur();
  viewHost().innerHTML = `<div class="warning">PLQY relativo con Rodamina B. El valor Φref = 0.49 y los índices 1.375 / 1.36 aparecen en tu bitácora anterior; confirma su validez para el solvente, temperatura y referencia de esta medición. No se aplican automáticamente.</div>
<form id="qyForm">
<div class="card">
<h2>Referencia y condiciones</h2>
<div class="grid three">${input('phi', 'Φ referencia (fracción)', '', 'number', 'required step="any" min="0.000001" max="1" placeholder="Ej. 0.49, por verificar"')}${input('nx', 'n solvente analito', '', 'number', 'required step="any" min="0.000001" placeholder="Ej. 1.375"')}${input('ns', 'n solvente referencia', '', 'number', 'required step="any" min="0.000001" placeholder="Ej. 1.36"')}${input('excitation', 'Excitación común (nm)', '', 'number', 'id="qyExc" required step="any" min="1"')}${input('source', 'Fuente / justificación de Φref', '', 'text', 'required placeholder="DOI, certificado o protocolo validado"')}${input('reference_id', 'Lote / ID referencia Rodamina B', '', 'text', 'required')}${text('conditions', 'Solventes, temperatura, instrumento, integración, rendijas, corrección espectral y blanco', '', 'class="wide" required')}<label class="check wide">
<input type="checkbox" name="confirmed" required>Confirmo PL corregida por respuesta instrumental, unidades proporcionales a fotones y condiciones de adquisición comparables; los blancos están descontados.</label>
</div>
</div>
<div class="two">${['sample', 'reference'].map(role => `<div class="card">
<h2>${role === 'sample' ? 'Analito · CsPbBr₃' : 'Referencia · Rodamina B'}</h2>
<div class="grid">${input(role + '_lo', 'Inicio de emisión (nm)', '', 'number', 'step="any" placeholder="Si integras archivos"')}${input(role + '_hi', 'Fin de emisión (nm)', '', 'number', 'step="any"')}</div>
<p class="notice">Por fila: A en λexc y área integrada, o archivo PL. Deja vacías las filas sin usar. Mínimo 3 diluciones; se recomiendan 5.</p>
<div id="${role}Rows">${[0, 1, 2, 3, 4].map(i => qyRow(role, i)).join('')}</div>
<button type="button" data-role="${role}" class="addQy">＋ Dilución</button>
</div>`).join('')}</div>
<div class="card">
<div class="grid">
<label>Guardar en seguimiento PLQY<select name="event">
<option value="">Sólo calcular</option>${opts(d.events.filter(e => e.kind === 'PLQY').map(e => [e.id, (e.date || 'Sin fecha') + ' · ' + e.id]))}</select>
</label>
<div class="row">
<button class="primary" type="submit">Calcular PLQY</button>
</div>
</div>
<div id="qyError">
</div>
<div id="qyResult" class="topgap">
</div>
</div>
</form>`;
  bindQyRows();
  $$('.addQy').forEach(b => b.onclick = () => {
    $('#' + b.dataset.role + 'Rows').insertAdjacentHTML('beforeend', qyRow(b.dataset.role, $$('.qyitem').length));
    bindQyRows();
  });
  $('#qyForm').onsubmit = async e => {
    e.preventDefault();
    if (e.target.dataset.saving === 'true') return;
    e.target.dataset.saving = 'true';
    const submitButton = e.submitter;
    if (submitButton) submitButton.disabled = true;
    try {
      const form = new FormData(e.target),
        payload = Object.fromEntries(form);
      payload.confirmed = form.has('confirmed');
      payload.experiment = d.id;
      payload.save = !!payload.event;
      for (const role of ['sample', 'reference']) {
        payload[role] = $$(`.qyitem[data-role=${role}]`).map(row => {
          let r = {};
          for (const el of row.querySelectorAll('input,select')) r[el.name] = el.value;
          if (!r.a && !r.area && !r.pl_file) return null;
          const [experiment, pl_file] = (r.pl_file || '').split('|');
          r.experiment = experiment || d.id;
          r.pl_file = pl_file || '';
          r.lo = form.get(role + '_lo');
          r.hi = form.get(role + '_hi');
          if (row.dataset.uv) r.uv_source = JSON.parse(row.dataset.uv);
          return r;
        }).filter(Boolean);
      }
      const out = await api('qy', payload);
      qyResult = {
        input: payload,
        result: out
      };
      $('#qyError').innerHTML = '';
      $('#qyResult').innerHTML = `<div class="result">
<strong>${out.percent.toFixed(2)} %</strong>
<p>Φ = Φref × (m analito / m referencia) × (n analito / n referencia)²</p>
<p class="meta">Error estándar sólo del ajuste: ± ${(out.fit_se_only * 100).toFixed(2)} puntos porcentuales. No incluye incertidumbre de Φref, índices, blanco o calibración.</p>
</div>
<table>
<thead>
<tr>
<th>Serie</th>
<th>Pendiente</th>
<th>Intercepto</th>
<th>R²</th>
<th>n</th>
</tr>
</thead>
<tbody>${['sample', 'reference'].map(k => `<tr>
<td>${k === 'sample' ? 'Analito' : 'Rodamina B'}</td>
<td>${out[k].slope.toPrecision(6)}</td>
<td>${out[k].intercept.toPrecision(5)}</td>
<td>${out[k].r2.toFixed(6)}</td>
<td>${out[k].n}</td>
</tr>`).join('')}</tbody>
</table>${out.warnings.map(w => '<p class="warning">' + esc(w) + '</p>').join('')}<div id="qyChart">
</div>
<div class="row">
<button type="button" id="qyExport">Exportar resultado JSON</button>
<button type="button" id="qySvg">Exportar gráfica SVG</button>
</div>
<p class="meta">${payload.save ? 'Guardado con trazabilidad en el seguimiento seleccionado.' : 'Cálculo temporal: selecciona un seguimiento PLQY para guardarlo.'}</p>`;
      const traces = out.trace || [];
      if (traces.length) {
        const observed = ['sample', 'reference'].map(role => ({
          label: role === 'sample' ? 'Analito · diluciones' : 'Rodamina B · diluciones',
          scatter: true,
          points: traces.filter(r => r.role === role).map(r => [Number(r.a), r.computed_area]).sort((a, b) => a[0] - b[0])
        }));
        const fitted = observed.map((s, i) => {
          const fit = out[i === 0 ? 'sample' : 'reference'];
          return {
            label: (i === 0 ? 'Analito' : 'Rodamina B') + ' · ajuste R²=' + fit.r2.toFixed(4),
            points: [s.points[0][0], s.points.at(-1)[0]].map(x => [x, fit.intercept + fit.slope * x])
          };
        });
        $('#qyChart').innerHTML = chart([...observed, ...fitted], 'Absorbancia en λexc', 'PL integrada (señal·nm)', false, 'qy');
      }
      $('#qySvg').onclick = () => {
        const svg = $('#qyChart svg');
        if (svg) saveBlob(new Blob([svg.outerHTML], {
          type: 'image/svg+xml'
        }), d.name + '-PLQY.svg');
      };
      $('#qyExport').onclick = () => saveBlob(new Blob([JSON.stringify(qyResult, null, 2)], {
        type: 'application/json'
      }), d.name + '-PLQY.json');
      if (payload.save) {
        state = await api('state');
        $('#qyForm').dataset.dirty = 'false';
      }
    } catch (err) {
      $('#qyError').innerHTML = '<div class="error">' + esc(err.message) + '</div>';
    } finally {
      e.target.dataset.saving = 'false';
      if (submitButton) submitButton.disabled = false;
    }
  };
}
function drawSeriesEditors(draw) {
  const host = $('#seriesStyles');
  if (!host) return;
  const palette = state.configuration.plot_styles[$('#plotType').value].colors;
  host.innerHTML = chartSeries.length ? `<details open>
<summary>Nombres y colores de las series</summary>${chartSeries.map((s, i) => `<div class="grid series-style">${input('seriesLabel' + i, 'Nombre de la serie', s.label, 'text', `data-series-label="${i}"`)}${input('seriesColor' + i, 'Color', s.color || palette[i % palette.length], 'color', `data-series-color="${i}"`)}</div>`).join('')}<button id="saveSeriesStyles" class="topgap">Guardar nombres y colores</button>
</details>` : '';
  host.querySelectorAll('[data-series-label]').forEach(el => el.oninput = () => {
    chartSeries[Number(el.dataset.seriesLabel)].label = el.value;
    $('#plot').innerHTML = chart(chartSeries, undefined, undefined, $('#norm').checked, $('#plotType').value);
  });
  host.querySelectorAll('[data-series-color]').forEach(el => el.oninput = () => {
    chartSeries[Number(el.dataset.seriesColor)].color = el.value;
    $('#plot').innerHTML = chart(chartSeries, undefined, undefined, $('#norm').checked, $('#plotType').value);
  });
  if ($('#saveSeriesStyles')) $('#saveSeriesStyles').onclick = async () => {
    try {
      const styles = {
        ...(state.configuration.series_styles || {})
      };
      chartSeries.forEach((s, i) => {
        if (s.style_key) styles[s.style_key] = {
          label: s.label,
          color: s.color || palette[i % palette.length]
        };
      });
      await saveSettings({
        series_styles: styles
      });
      state = await api('state');
      toast('Nombres y colores guardados.');
    } catch (err) {
      error(err);
    }
  };
}
