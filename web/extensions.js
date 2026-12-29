'use strict';

let extensionCatalog = null;
async function protocolMediaForm(id) {
  const d = state.experiments.find(r => r.id === id);
  selected = id;
  const ids = new Set(d.events.filter(e => e.activity_type === 'documentacion_protocolo').map(e => e.id));
  const files = d.files.filter(f => ids.has(f.event));
  modal('<h2>Documentación del protocolo</h2><p>' + esc(d.name) + '</p><p>La información de la síntesis es suficiente. Las fotografías son opcionales.</p><div class="row"><button type="button" id="photoSynthesis">Subir imágenes de la síntesis</button><button type="button" id="photoNotebook">Subir foto de la bitácora</button><button type="button" id="protocolInfo">Ver información de la síntesis</button></div><div class="card-file-list">' + files.map(f => '<button type="button" data-protocol-file="' + f.id + '">' + esc(f.name) + '</button>').join('') + '</div>', null, '', false);
  const upload = async category => {
    try {
      const result = await api('protocol-media', {
        experiment: id,
        category
      });
      state = await api('state');
      $('#modal').close();
      attachFilesForm(result.event);
      $('#modalContent h2').textContent = category === 'sintesis' ? 'Imágenes de la síntesis' : 'Foto de la bitácora';
      $('#createAttachEvent').hidden = true;
    } catch (e) {
      error(e);
    }
  };
  $('#photoSynthesis').onclick = () => upload('sintesis');
  $('#photoNotebook').onclick = () => upload('bitacora');
  $('#protocolInfo').onclick = () => {
    $('#modal').close();
    openRecord(id, 'ficha');
  };
  $$('[data-protocol-file]').forEach(b => b.onclick = () => api('open', {
    id,
    file: b.dataset.protocolFile,
    which: 'attachment'
  }).catch(error));
}
async function extensionForm(recordId, eventId, kindChoice) {
  try {
    const d = state.experiments.find(r => r.id === recordId);
    if (!d) return;
    const events = d.events.filter(e => e.activity_type !== 'documentacion_protocolo');
    if (!events.length) {
      selected = recordId;
      characterizationForm();
      return;
    }
    const e = events.find(e => e.id === eventId) || events[0];
    selected = d.id;
    extensionCatalog = extensionCatalog || (await api('extensions'));
    const kind = kindChoice || (/PLQY/i.test(e.kind) ? 'PLQY' : /XPS/i.test(e.kind) ? 'XPS' : /SAED/i.test(e.kind) ? 'SAED' : /TEM|SEM/i.test(e.kind) ? 'TEM' : /UV/i.test(e.kind) ? 'UV-Vis' : 'PL');
    const raw = d.files.filter(f => f.event === e.id && !['notebook', 'preview', 'method', 'manifest', 'analysis', 'analysis_input', 'figure', 'report', 'collection_manifest', 'extension_manifest', 'extension_result'].includes(f.role) && !/\.(nb|wl|wls)$/i.test(f.name));
    const compatible = f => (['TEM', 'SAED'].includes(kind) ? /\.(png|jpe?g|tiff?|bmp|dm3|dm4)$/i : /\.(csv|txt|tsv|ssm|xlsx|vgd)$/i).test(f.name);
    const opts0 = extensionCatalog.defaults;
    const specific = kind === 'XPS' ? '<label>Archivo de la región a ajustar<select name="targetFile">' + opts(raw.filter(compatible).map(f => [f.id, f.name]), raw.find(f => /Pb.?4f/i.test(f.name) && compatible(f))?.id || raw.find(compatible)?.id) + '</select></label><h3>Corrección de carbono y modelo</h3><p>Estándar del laboratorio: C 1s a 284.6 eV. El corrimiento se calcula del pico medido, una vez para la misma adquisición. Los VGD espectrales adjuntos se adaptan a CSV; las imágenes VGD se conservan como adjuntos.</p><div class="grid">' + input('carbonMeasured', 'Posición medida de C 1s (eV)', '', 'number', 'step="any"') + input('carbonReference', 'Referencia C 1s (eV)', 284.6, 'number', 'step="any"') + '<label>Perfil<select name="profile">' + opts([['PseudoVoigt', 'Pseudo-Voigt'], ['Voigt', 'Voigt'], ['Gaussiano', 'Gaussiano']], 'PseudoVoigt') + '</select></label><label>Fondo<select name="background">' + opts([['Shirley', 'Shirley'], ['Lineal', 'Lineal'], ['Ninguno', 'Ninguno']], 'Shirley') + '</select></label><label>Región<select id="extensionRegion">' + opts(Object.keys(extensionCatalog.presets).map(x => [x, x]), 'Pb 4f') + '</select></label></div><label class="check"><input type="checkbox" name="carbonConfirmed">He contrastado el pico de referencia de carbono</label><label class="check"><input type="checkbox" name="alreadyCorrected">Los datos ya tienen carbon correction</label><div id="extensionComponents"></div>' : kind === 'TEM' ? '<h3>Escala y segmentación</h3><p>Analiza una imagen por ejecución para confirmar su escala. Los DM3 aportan su calibración original cuando el campo se deja vacío. El conjunto de TEM conserva todas las imágenes y análisis.</p><div class="grid">' + input('nmPerPixel', 'Escala (nm/píxel)', '', 'number', 'min="0.00000001" step="any"') + '<label>Campo<select name="field">' + opts([['Claro', 'Campo claro: partículas oscuras'], ['Oscuro', 'Campo oscuro: partículas claras']], 'Claro') + '</select></label>' + input('minArea', 'Área mínima (px²)', 15, 'number', 'min="1"') + input('cubeRatio', 'Relación largo/ancho máxima para cuadrado', 1.15, 'number', 'min="1" step="any"') + input('roi', 'ROI izquierda, arriba, ancho, alto (opcional)') + '</div>' : kind === 'SAED' ? '<h3>Panel de indexación SAED en Mathematica</h3><p>Selecciona TIFF y abre el panel. Confirma el 000, marca dos extremos de la barra e indica su longitud en nm⁻¹. Después calcula y acepta cada coincidencia PCPDF. Puedes editar y eliminar planos. Cambiar escala u origen reinicia las selecciones para mantenerlas coherentes.</p>' : kind === 'PLQY' ? '<h3>PLQY relativo · Bitacora-V2</h3><p>Referencia fijada: Rodamina B-21ago26-27ago (20 scans), excitación 400 nm, integración 13 ms, EtOH 99.98 %, según el notebook. Confirma que las adquisiciones sean comparables. Los valores heredados son editables.</p><div class="grid">' + input('phi', 'Φ de referencia', .49, 'number', 'min="0.000001" max="1" step="any"') + input('ns', 'Índice muestra', 1.375, 'number', 'step="any"') + input('nr', 'Índice referencia', 1.36, 'number', 'step="any"') + input('excitation', 'Excitación (nm)', 400, 'number', 'min="1" step="any"') + input('lo', 'Inicio de integración PL (nm)', 400, 'number') + input('hi', 'Final de integración PL (nm)', 600, 'number') + '<label>Integración<select name="integration">' + opts([['SumRange', 'SumRange de Bitacora-V2'], ['Trapecios', 'Área por trapecios']], 'SumRange') + '</select></label></div><label class="check"><input type="checkbox" name="comparable">He revisado blancos, excitación, integración y respuesta instrumental de muestra y referencia</label><p>El mapeo UV/PL se completa en el notebook generado antes del cálculo. No se emparejan diluciones por su posición en una lista.</p>' : '<p>Se detectan encabezados dobles, pares X/Y, X compartida, SSM y exportaciones estándar. El notebook conserva tus nombres de series y la receta por pasos.</p>';
    const previous = d.files.filter(f => f.event === e.id && /^Extension-.*\.nb$/.test(f.name));
    modal('<h2>Crear gráfico / análisis base</h2><div class="grid"><label>Medición<select id="extensionEvent">' + opts(events.map(e => [e.id, e.kind + ' · ' + (e.date || 'NoDate')]), e.id) + '</select></label><label>Tipo de análisis<select id="extensionKind">' + opts(extensionCatalog.types.filter(t => t !== 'FTIR').map(t => [t, t]), kind) + '</select></label>' + input('measurementDate', 'Fecha de medición', e.date || '', 'date') + '<label>Equipo<input name="instrument" list="extensionEquipmentList" value="' + esc(e.instrument || '') + '"><datalist id="extensionEquipmentList">' + extensionCatalog.equipment.map(x => '<option value="' + esc(x.name) + '"></option>').join('') + '</datalist></label><label>Perfil de importación<select name="format">' + opts([['Automatic', 'Detectar formato'], ['Pares', 'Pares X/Y'], ['Compartida', 'X compartida'], ['XPS', 'Exportación XPS BE / Corrected']], 'Automatic') + '</select></label></div>' + text('measurementConditions', 'Condiciones de medición', e.conditions || '') + '<h3>Datos originales</h3><button type="button" id="extensionUpload">＋ Subir data</button><div class="method-files">' + raw.map((f, i) => '<label class="check"><input class="extension-source" type="checkbox" value="' + f.id + '" ' + (compatible(f) && (!['TEM', 'SAED'].includes(kind) || i === raw.findIndex(compatible)) ? 'checked' : '') + ' ' + (!compatible(f) ? 'disabled' : '') + '>' + esc(f.name) + (!compatible(f) ? ' · requiere exportación compatible' : '') + '</label>').join('') + '</div>' + specific + '<h3>Acción</h3><label>Preparar o calcular<select name="action">' + opts([['prepare', 'Preparar análisis editable por pasos'], ...(!['SAED', 'PLQY'].includes(kind) ? [['run', 'Calcular análisis base ahora con Wolfram']] : [])], 'prepare') + '</select></label><p>Preparar conserva la receta para ajustes finos. Los resultados se incorporan al seguimiento al calcular o recogerlos desde Mathematica.</p>' + previous.map(f => '<div class="row"><button type="button" data-extension-open="' + f.id + '">Abrir ' + esc(f.name) + '</button><button type="button" data-extension-collect="' + f.id + '">Recoger resultados de Mathematica</button></div>').join(''), async form => {
      const sources = $$('.extension-source:checked').map(b => b.value);
      if (!sources.length) throw Error('Sube o selecciona los datos compatibles de esta medición.');
      if ((kind === 'SAED' || kind === 'TEM' && form.get('action') === 'run') && sources.length !== 1) throw Error('Selecciona una imagen para verificar su calibración.');
      const options = {
        Formato: form.get('format')
      };
      if (kind === 'XPS') Object.assign(options, {
        ReferenciaCarbono: Number(form.get('carbonReference')),
        PicoCarbonoMedido: form.has('alreadyCorrected') ? Number(form.get('carbonReference')) : form.get('carbonMeasured') === '' ? null : Number(form.get('carbonMeasured')),
        CarbonoConfirmado: form.has('carbonConfirmed'),
        YaCorregido: form.has('alreadyCorrected'),
        Perfil: form.get('profile'),
        Fondo: form.get('background')
      });
      if (kind === 'TEM') {
        Object.assign(options, {
          NmPorPixel: Number(form.get('nmPerPixel')),
          Campo: form.get('field'),
          AreaMin: Number(form.get('minArea')),
          RatioCubo: Number(form.get('cubeRatio'))
        });
        if (form.get('roi').trim()) options.ROI = form.get('roi').split(/[,;\s]+/).map(Number);
      }
      if (kind === 'PLQY') Object.assign(options, {
        PhiReferencia: Number(form.get('phi')),
        IndiceMuestra: Number(form.get('ns')),
        IndiceReferencia: Number(form.get('nr')),
        ExcitacionNm: Number(form.get('excitation')),
        RangoPL: [Number(form.get('lo')), Number(form.get('hi'))],
        Integracion: form.get('integration'),
        CondicionesComparables: form.has('comparable')
      });
      const components = $$('.extension-component').filter(row => row.querySelector('.extension-component-selected').checked).map(row => Object.fromEntries([...row.querySelectorAll('[data-component]')].map(el => [el.dataset.component, el.type === 'number' ? Number(el.value) : el.value])));
      let equipmentId = '', equipmentIds = [];
      if (e.equipment_ids?.length && form.get('instrument').trim() === (e.instrument || '').trim()) {
        equipmentIds = [...e.equipment_ids];equipmentId=equipmentIds[0];
      } else if (form.get('instrument').trim()) {
        const saved = await api('equipment', {
          name: form.get('instrument').trim(),
          profile: form.get('format')
        });
        equipmentId = saved.id;equipmentIds=[saved.id];
      }
      const result = await api(form.get('action') === 'run' ? 'extension-run' : 'extension-prepare', {
        experiment: d.id,
        event: e.id,
        kind,
        files: sources,
        options,
        components,
        target_file: form.get('targetFile'),
        metadata: {
          date: form.get('measurementDate'),
          instrument: form.get('instrument'),
          conditions: form.get('measurementConditions'),
          equipment_id: equipmentId,
          equipment_ids: equipmentIds
        }
      });
      if (state.desktop) await api('open', {
        id: d.id,
        file: result.notebook.id,
        which: 'attachment'
      });
      extensionCatalog = null;
    }, 'Crear y abrir en Mathematica');
    $('#extensionEvent').onchange = () => {
      const id = $('#extensionEvent').value;
      $('#modal').close();
      extensionForm(d.id, id, kind);
    };
    $('#extensionKind').onchange = () => {
      const type = $('#extensionKind').value;
      $('#modal').close();
      extensionForm(d.id, e.id, type);
    };
    $('#extensionUpload').onclick = () => {
      $('#modal').close();
      attachFilesForm(e.id);
    };
    if (kind === 'XPS') {
      const paint = () => {
        $('#extensionComponents').innerHTML = '<p>Selecciona sólo los componentes respaldados por tus datos. Las energías son rangos iniciales editables, no asignaciones automáticas.</p>' + extensionCatalog.presets[$('#extensionRegion').value].map((c, i) => '<fieldset class="extension-component"><legend><label class="check"><input class="extension-component-selected" type="checkbox" ' + (i === 0 ? 'checked' : '') + '>' + esc(c.Nombre) + '</label></legend><input type="hidden" data-component="Nombre" value="' + esc(c.Nombre) + '"><div class="grid">' + Object.entries(c).filter(([k]) => k !== 'Nombre').map(([k, v]) => '<label>' + esc({
          CentroMin: 'Centro mín. eV',
          CentroMax: 'Centro máx. eV',
          Separacion: 'Separación eV',
          Ratio: 'Área débil/fuerte',
          FWHM: 'FWHM inicial',
          FWHMMin: 'FWHM mín.',
          FWHMMax: 'FWHM máx.'
        }[k]) + '<input type="number" step="any" data-component="' + k + '" value="' + v + '"></label>').join('') + '</div></fieldset>').join('');
      };
      $('#extensionRegion').onchange = paint;
      paint();
    }
    $$('[data-extension-open]').forEach(b => b.onclick = () => api('open', {
      id: d.id,
      file: b.dataset.extensionOpen,
      which: 'attachment'
    }).catch(error));
    $$('[data-extension-collect]').forEach(b => b.onclick = async () => {
      try {
        b.disabled = true;
        const result = await api('extension-collect', {
          experiment: d.id,
          notebook: b.dataset.extensionCollect
        });
        $('#modal').close();
        await refresh();
        toast(result.files.length + ' resultados recogidos.');
      } catch (err) {
        error(err);
        b.disabled = false;
      }
    });
  } catch (e) {
    error(e);
  }
}
function laboratoryHubHTML() {
  return '<section class="laboratory-hub" aria-label="Programas de análisis">' + [['XPS', 'Survey / Deconvolución XPS', 'Gráfica preliminar, picos editables y centros ±0.2 eV. Ajuste por región disponible.', 'Abrir programa XPS'], ['SAED', 'TEM / SAED · Anillos y puntos', 'Selecciona 000 y los anillos; compara planos PCPDF, acepta, edita y exporta.', 'Abrir selector de anillos'], ['TEM', 'TEM · Tamaño de partículas', 'Escala, región de imagen, esquinas, histogramas y dimensiones proyectadas.', 'Abrir análisis TEM']].map(([kind, title, description, label]) => '<article class="card laboratory-card"><h2>' + title + '</h2><p>' + description + '</p><button type="button" class="primary" data-laboratory="' + kind + '">' + label + '</button></article>').join('') + '</section><p class="meta">Estos programas abren una ventana de Mathematica. Pulsa «Iniciar» y luego «Cargar panel». También puedes abrirlos sin una síntesis seleccionada.</p>';
}
function bindLaboratoryButtons() {
  $$('[data-laboratory]').forEach(b => b.onclick = () => laboratoryProgramForm(b.dataset.laboratory));
}
function laboratoryEvents(record, kind) {
  return record.events.filter(e => measurementTechniques(e.kind).includes(kind) && e.activity_type !== 'documentacion_protocolo' && record._organization?.sample_rules?.[e.sample]?.status !== 'unassigned' && record._organization?.event_rules?.[e.id]?.status !== 'unassigned');
}
function renderSaedMethods() {
  $('#content').innerHTML = laboratoryHubHTML() + '<section class="card"><h2>Seleccionar anillos de difracción TEM / SAED</h2><ol><li>Abre «Selector de anillos» y escoge la síntesis y su medición SAED.</li><li>En Mathematica pulsa «Iniciar selección de anillos y puntos» y «Cargar panel».</li><li>Pulsa «Definir 000», marca el centro y confirma la escala.</li><li>Pulsa «Seleccionar anillo / punto», haz clic: el círculo aparece de inmediato. Para un ajuste usa «Seleccionar N puntos» y elige centro fijo o libre; «Calcular» actualiza las coincidencias.</li><li>Escoge una coincidencia PCPDF y pulsa «Aceptar plano». Repite, edita o elimina los planos.</li><li>Guarda tabla e imagen; vuelve aquí y pulsa «Recoger resultados».</li></ol><p>En la síntesis del 23 de julio el patrón es CsPbBr3-TMS-23-07-26_SAED_1.dm3. Se prepara su TIFF calibrado automáticamente; el original se conserva.</p></section>';
  bindLaboratoryButtons();
}
async function laboratoryProgramForm(kind, preferredRecord = '', preferredEvent = '') {
  const records = journalRecords();
  const candidates = records.filter(r => laboratoryEvents(r, kind).length);
  const wanted = preferredRecord || methodRecord || selected || mapRecord;
  const initial = candidates.find(r => r.id === wanted) || candidates[0];
  const help = kind === 'XPS' ? 'Puedes abrir el programa aunque aún no hayas adjuntado CSV. Dentro de Mathematica selecciona C1s y las regiones exportadas; los VGD registrados se adaptan a CSV conservando sus cuentas originales. Todos los componentes y cotas se ajustan en el panel.' : kind === 'SAED' ? 'Este es el programa donde haces clic sobre los anillos o puntos de difracción. Confirma 000, escala y cada plano; las coincidencias se calculan con tu tabla PCPDF.' : 'El panel mide esquinas y dimensiones de las partículas. Confirma escala, campo claro/oscuro y segmentación.';
  modal('<h2>' + {
    XPS: 'Programa de deconvolución XPS',
    SAED: 'Programa TEM / SAED · Anillos y puntos',
    TEM: 'Programa TEM · Tamaños'
  }[kind] + '</h2><p>' + help + '</p><label>Síntesis / material<select id="laboratoryRecord"><option value="">Sin vincular · programa independiente</option>' + opts(records.map(r => [r.id, r.name]), initial?.id || '') + '</select></label><label>Medición<select id="laboratoryEvent"></select></label><div id="laboratorySource"></div><p class="notice">Se abrirá en Mathematica. Pulsa el botón grande «Iniciar» y después «Cargar panel»; no necesitas evaluar las celdas de la receta.</p><div id="laboratorySaved"></div>', async form => {
    const rid = $('#laboratoryRecord').value,
      eid = $('#laboratoryEvent').value;
    if (rid && !eid) throw Error('Registra una caracterización de ' + kind + ' en esa síntesis, o elige «Sin vincular».');
    const response = await api('laboratory-program', {
      kind,
      experiment: rid || null,
      event: eid || null,
      file: $('#laboratoryFile')?.value || null
    });
    if(response.omitted?.length) toast(response.omitted.length+' imágenes VGD conservadas como adjuntos; los espectros sí se cargaron.');
    if (response.mode === 'standalone') toast('Programa independiente abierto. Sus resultados se guardan en Biblioteca/06_Programas.');
    extensionCatalog = null;
  }, 'Abrir programa en Mathematica');
  const paint = () => {
    const rid = $('#laboratoryRecord').value,
      d = records.find(r => r.id === rid),
      events = d ? laboratoryEvents(d, kind) : [];
    $('#laboratoryEvent').innerHTML = events.length ? opts(events.map(e => [e.id, (d._organization?.sample_rules?.[e.sample]?.label || d.samples.find(s => s.id === e.sample)?.name || '') + ' · ' + (e.date || 'NoDate')]), preferredEvent) : '<option value="">' + (d ? 'Sin seguimiento ' + kind : 'Programa independiente') + '</option>';
    const files = () => {
      const eid = $('#laboratoryEvent').value;
      const raw = (d?.files || []).filter(f => f.event === eid && !['preview', 'notebook', 'method', 'manifest', 'analysis', 'analysis_input', 'figure', 'report', 'collection_manifest', 'extension_manifest', 'extension_result', 'ticket'].includes(f.role));
      $('#laboratorySource').innerHTML = kind === 'SAED' ? '<label>Patrón de difracción<select id="laboratoryFile"><option value="">Detectar por calibración DM3 / primera imagen compatible</option>' + opts(raw.filter(f => /\.(dm[34]|tiff?|png|jpe?g|bmp)$/i.test(f.name)).map(f => [f.id, f.name])) + '</select></label><p>Si es DM3, se conserva su calibración y se adapta a TIFF para Mathematica.</p>' : '<h3>Archivos de esta medición</h3>' + (raw.length ? '<ul>' + raw.map(f=>'<li>'+esc(f.name)+(/\.(vgd)$/i.test(f.name)?' · lector VGD (los espectros se adaptan a CSV)':'')+'</li>').join('')+'</ul>' : '<p>No hay fuentes adjuntas en este seguimiento.</p>') + '<button type="button" id="laboratoryUpload">＋ Adjuntar datos a esta medición</button>';
      $('#laboratoryUpload')?.addEventListener('click',()=>{selected=rid;$('#modal').close();attachFilesForm(eid);});
      const saved = (d?.files || []).filter(f => f.event === eid && f.name === 'Extension-' + kind + '.nb' && f.original === 'Programa interactivo Wolfram').slice(-3).reverse();
      $('#laboratorySaved').innerHTML = saved.length ? '<h3>Programas y resultados de esta medición</h3>' + saved.map((f,i) => '<div class="row"><button type="button" data-lab-open="' + f.id + '">' + (i===0?'Programa más reciente':'Versión anterior') + ' · ' + esc(f.added?.slice(0,16) || '') + '</button><button type="button" data-lab-collect="' + f.id + '">Recoger resultados</button></div>').join('') : !rid ? '<p>Modo independiente: los resultados no se asignan a una síntesis. Para conservarlos ligados al timeline, elige una medición antes de abrir.</p>' : '<p>Al guardar en Mathematica, vuelve a este botón para recoger los resultados y las fuentes seleccionadas.</p>';
      $$('[data-lab-open]').forEach(b => b.onclick = () => api('open', {
        id: rid,
        file: b.dataset.labOpen,
        which: 'attachment'
      }).catch(error));
      $$('[data-lab-collect]').forEach(b => b.onclick = async () => {
        try {
          b.disabled = true;
          const r = await api('extension-collect', {
            experiment: rid,
            notebook: b.dataset.labCollect
          });
          $('#modal').close();
          await refresh();
          toast(r.files.length + ' archivos incorporados al seguimiento.');
        } catch (e) {
          error(e);
          b.disabled = false;
        }
      });
    };
    $('#laboratoryEvent').onchange = files;
    files();
  };
  $('#laboratoryRecord').onchange = paint;
  paint();
}
