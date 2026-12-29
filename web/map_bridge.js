'use strict';

(function () {
  const data = JSON.parse(document.getElementById('mapData').textContent);
  const viewport = document.getElementById('canvasViewport'),
    world = document.getElementById('canvasWorld'),
    svg = world.querySelector('svg');
  svg.style.width = svg.viewBox.baseVal.width + 'px';
  svg.style.height = svg.viewBox.baseVal.height + 'px';
  const originals = Array.from(svg.querySelectorAll('[data-node-id]'));
  const nodes = new Map();
  const cardLayer = document.createElement('div');
  cardLayer.id = 'cardLayer';
  world.append(cardLayer);
  const selected = new Set(),
    collapsed = new Set();
  let positions = {},
    camera = {
      x: 100,
      y: 100,
      scale: .85
    },
    tool = 'select',
    space = false,
    gesture = null,
    saveTimer,
    lastDrag = 0,
    viewId = null;
  const bounds = new Map();
  const meta = new Map(data.nodes.map(n => [n.id, n]));
  for (const original of originals) {
    const id = original.dataset.nodeId;
    let node = original;
    if (nodes.has(id)) throw Error('Archify devolvió un identificador repetido: ' + id);
    let rect = node.querySelector('rect.c-mask') || node.querySelector('rect');
    let b = rect ? {
      x: Number(rect.getAttribute('x')) || 0,
      y: Number(rect.getAttribute('y')) || 0,
      width: Number(rect.getAttribute('width')) || 100,
      height: Number(rect.getAttribute('height')) || 50
    } : node.getBBox();
    bounds.set(id, b);
    node.setAttribute('tabindex', '0');
    const item = meta.get(id);
    if (data.scope === 'branch' && item) {
      node = document.createElement('div');
      node.className = 'node-card';
      node.dataset.nodeId = id;
      node.dataset.treeAncestors = original.dataset.treeAncestors || '';
      node.tabIndex = 0;
      Object.assign(node.style, {
        left: b.x + 'px',
        top: b.y + 'px',
        width: b.width + 'px',
        height: b.height + 'px'
      });
      cardLayer.append(node);
      original.remove();
      makeCard(node, item);
    }
    nodes.set(id, node);
  }
  function makeCard(node, item) {
    // Archify owns geometry, hierarchy and edges; this is the card content.
    node.replaceChildren();
    node.setAttribute('aria-label', item.title);
    // Las tarjetas viven en HTML: evita los repintados fantasma de foreignObject en WebKit.
    const card = document.createElementNS('http://www.w3.org/1999/xhtml', 'div');
    card.className = 'experiment-card';
    const colors = data.journal?.palette || ['#1d5637', '#6ca478', '#36754d', '#acd0a8', '#547b52'];
    const index = item.kind === 'record' ? 0 : {
      'caracterizacion': 1,
      'purificacion': 2,
      'preparacion_muestra': 3
    }[item.activity_type] ?? 4;
    card.style.setProperty('--card-accent', colors[index % colors.length]);
    card.draggable = false;
    card.innerHTML = '<div class="card-heading"><span></span><time></time></div><div class="card-title"></div><div class="card-technique"></div><div class="card-ticket"></div><div class="card-actions"><button class="card-action card-status" data-action="status" title="Abrir seguimiento de medición">Estado</button><button class="card-action card-add" data-action="add" title="Añadir seguimiento">＋</button><button class="card-action card-edit" data-action="edit" title="Editar este registro">✎</button><button class="card-action card-data" data-action="data" title="Localizar archivos de datos">Data</button><button class="card-action card-note" data-action="note" title="Mostrar u ocultar observaciones" aria-expanded="false"><span aria-hidden="true">▤</span> +</button></div><div class="card-caption"></div>';
    card.querySelector('.card-heading span').textContent = item.card_label || item.kind;
    card.querySelector('time').textContent = item.date ? item.date.split('-').reverse().join('-') : 'Fecha por confirmar';
    card.querySelector('.card-title').textContent = item.title;
    card.querySelector('.card-title').title = item.title;
    card.querySelector('.card-technique').textContent = item.heading && item.heading !== item.title ? item.heading : '';
    card.querySelector('.card-caption').textContent = item.caption || (item.origin_mode === 'as_received' ? 'As received' : '');
    card.querySelector('.card-caption').title = item.caption || '';
    const statusLabel = {'medido (no data attach)':'Medido · sin datos','medido (Raw Data)':'Medido · Raw Data','análisis en proceso':'En análisis','analizado':'Analizado','análisis incompleta':'Incompleto','no requiere análisis':'Sin análisis','Evidenciado':'Evidenciado','Estados mixtos':'Estados mixtos'};
    const statusButton = card.querySelector('.card-status');
    statusButton.textContent = statusLabel[item.workflow_status] || (item.protocol_media ? 'Evidencia' : 'Estado');
    statusButton.disabled = !item.event_id && !item.protocol_media;
    card.querySelector('.card-edit').hidden = item.kind !== 'record' && !item.event_id;
    if (item.protocol_media) card.querySelector('.card-data').title = 'Fotos o videos de síntesis y bitácora';
    card.querySelector('.card-data').disabled = !item.protocol_media && !item.data_ids?.length;
    card.querySelector('.card-note').disabled = !item.observation && !item.ticket_rows?.length;
    const ticket = card.querySelector('.card-ticket');
    const useful = (item.ticket_rows || []).filter(r => !['Muestra', 'Medición', 'Fecha', 'Procedencia de fecha', 'Protocolo', 'Condiciones'].includes(r[0]));
    const priority = ['PLQY calculado', 'Tamaño 2D', 'Máximo PL', 'FWHM estimado', 'Banda UV-Vis candidata', 'Imágenes', 'Regiones / elementos', 'Survey', 'Diluciones identificadas'];
    useful.sort((a, b) => (priority.includes(a[0]) ? priority.indexOf(a[0]) : 100) - (priority.includes(b[0]) ? priority.indexOf(b[0]) : 100));
    for (const row of useful.slice(0, 2)) {
      const tr = document.createElement('div'),
        name = document.createElement('span'),
        value = document.createElement('strong');
      name.textContent = row[0];
      const full = String(row[1]);
      name.title = String(row[0]);
      value.title = full;
      tr.setAttribute('aria-label', String(row[0]) + ': ' + full);
      if (row[0] === 'Regiones / elementos') {
        const elements = [...new Set(full.split(',').map(part => part.trim().match(/^([A-Z][a-z]?)/)?.[1]).filter(Boolean))];
        value.textContent = elements.length ? elements.join(', ') : full;
      } else value.textContent = full;
      tr.append(name, value);
      ticket.append(tr);
    }
    if (item.replicates > 1) {
      const badge = document.createElement('button');
      badge.className = 'card-action replicate-badge';
      badge.textContent = 'X' + item.replicates;
      badge.title = 'Ver adquisiciones y réplicas';
      badge.dataset.action = 'replicas';
      badge.onclick = e => {
        e.stopPropagation();
        emit('bitacora-map-action', {
          id: item.id,
          action: 'replicas'
        });
      };
      node.append(badge);
    }
    card.querySelectorAll('button').forEach(button => button.onclick = event => {
      event.stopPropagation();
      if (button.dataset.action === 'note') toggleNote(item, button);else emit('bitacora-map-action', {
        id: item.id,
        action: button.dataset.action
      });
    });
    node.append(card);
  }
  let notePopup = null,
    noteButton = null;
  function closeNote() {
    notePopup?.remove();
    notePopup = null;
    if (noteButton) {
      noteButton.setAttribute('aria-expanded', 'false');
      noteButton.lastChild.textContent = ' +';
    }
    noteButton = null;
  }
  function toggleNote(item, button) {
    const open = noteButton === button;
    closeNote();
    if (open) return;
    noteButton = button;
    button.setAttribute('aria-expanded', 'true');
    button.lastChild.textContent = ' −';
    const popup = document.createElement('section');
    popup.className = 'note-popup';
    popup.setAttribute('role', 'dialog');
    popup.setAttribute('aria-label', 'Observaciones');
    const header = document.createElement('header'),
      title = document.createElement('strong'),
      close = document.createElement('button'),
      text = document.createElement('div');
    text.className = 'note-content';
    popup.lang = 'es';
    title.textContent = 'Resumen y observaciones';
    close.textContent = '−';
    close.title = 'Ocultar nota';
    close.onclick = closeNote;
    if (item.ticket_rows?.length) {
      const table = document.createElement('table');
      table.className = 'ticket-table';
      for (const row of item.ticket_rows) {
        const tr = document.createElement('tr');
        for (const value of row) {
          const td = document.createElement('td');
          td.textContent = String(value);
          tr.append(td);
        }
        table.append(tr);
      }
      text.append(table);
    }
    if (item.observation) {
      const observation = document.createElement('p');
      observation.textContent = item.observation;
      text.append(observation);
    }
    if (item.spectral_metrics?.length) {
      const more = document.createElement('p');
      more.textContent = 'Resumen exploratorio; las series y el método completo están en el notebook del conjunto.';
      text.append(more);
    }
    header.append(title, close);
    popup.append(header, text);
    document.body.append(popup);
    notePopup = popup;
    const rect = button.getBoundingClientRect();
    const size = popup.getBoundingClientRect();
    popup.style.left = Math.max(10, Math.min(innerWidth - size.width - 10, rect.left)) + 'px';
    const desired = rect.bottom + 10 + size.height <= innerHeight - 10 ? rect.bottom + 10 : rect.top - size.height - 10;
    popup.style.top = Math.max(10, Math.min(innerHeight - size.height - 10, desired)) + 'px';
  }
  if (data.journal) {
    document.documentElement.style.setProperty('--board-background', data.journal.background);
    document.documentElement.dataset.cardStyle = data.journal.card_style;
  }
  const edges = Array.from(svg.querySelectorAll('[data-edge-from][data-edge-to]')).map(el => {
    const points = (el.dataset.compositionPoints || '').split(';').map(p => p.split(',').map(Number));
    return {
      el,
      from: el.dataset.edgeFrom,
      to: el.dataset.edgeTo,
      points,
      original: el.getAttribute('d')
    };
  });
  function emit(type, extra = {}) {
    if (parent !== window) parent.postMessage({
      type,
      viewId,
      ...extra
    }, '*');
  }
  function report() {
    emit('bitacora-map-view-state', {
      scale: camera.scale,
      camera,
      selection: Array.from(selected)
    });
    viewport.dataset.camera = JSON.stringify(camera);
  }
  function apply() {
    world.style.transform = `translate(${camera.x}px,${camera.y}px) scale(${camera.scale})`;
    viewport.style.backgroundPosition = `${camera.x}px ${camera.y}px`;
    viewport.style.backgroundSize = `${22 * camera.scale}px ${22 * camera.scale}px`;
    report();
  }
  function saveSoon() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => emit('bitacora-map-layout', {
      positions,
      camera
    }), 250);
  }
  function offset(id) {
    return positions[id] || {
      x: 0,
      y: 0
    };
  }
  function updatePositions() {
    for (const [id, node] of nodes) {
      const p = offset(id);
      if (node.classList.contains('node-card')) {
        const b = bounds.get(id);
        node.style.left = b.x + p.x + 'px';
        node.style.top = b.y + p.y + 'px';
      } else node.setAttribute('transform', `translate(${p.x},${p.y})`);
      svg.querySelectorAll('[data-tree-toggle]').forEach(t => {
        if (t.getAttribute('data-tree-toggle') === id) t.setAttribute('transform', `translate(${p.x},${p.y})`);
      });
    }
    for (const edge of edges) {
      if (edge.points.length < 2 || !edge.points.every(p => p.length === 2 && p.every(Number.isFinite))) continue;
      const a = offset(edge.from),
        b = offset(edge.to),
        first = edge.points[0],
        last = edge.points.at(-1),
        x1 = first[0] + a.x,
        y1 = first[1] + a.y,
        x2 = last[0] + b.x,
        y2 = last[1] + b.y;
      if (!a.x && !a.y && !b.x && !b.y) {
        edge.el.setAttribute('d', edge.original);
        continue;
      }
      const mid = (x1 + x2) / 2;
      edge.el.setAttribute('d', `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`);
    }
  }
  function choose(id, multiple = false) {
    if (!multiple) selected.clear();
    if (id && nodes.has(id)) {
      if (multiple && selected.has(id)) selected.delete(id);else selected.add(id);
    }
    nodes.forEach((el, key) => el.classList.toggle('tree-selected', selected.has(key)));
    if (id) emit('bitacora-map-select', {
      id,
      selection: Array.from(selected)
    });
    report();
  }
  function focus(id) {
    const b = bounds.get(id);
    if (!b) return;
    const p = offset(id);
    camera.x = meta.get(id)?.kind === 'record' && !meta.get(id)?.parent ? Math.max(85, innerWidth * .08) - (b.x + p.x) * camera.scale : innerWidth * .38 - (b.x + p.x + b.width / 2) * camera.scale;
    camera.y = innerHeight * .48 - (b.y + p.y + b.height / 2) * camera.scale;
    apply();
  }
  function zoom(factor, x = innerWidth / 2, y = innerHeight / 2) {
    const previous = camera.scale;
    camera.scale = Math.max(.05, Math.min(4, previous * factor));
    camera.x = x - (x - camera.x) * camera.scale / previous;
    camera.y = y - (y - camera.y) * camera.scale / previous;
    apply();
    saveSoon();
  }
  function fit() {
    const visible = Array.from(bounds).filter(([id]) => !nodes.get(id).hasAttribute('data-tree-hidden')).map(([id, b]) => ({
      ...b,
      x: b.x + offset(id).x,
      y: b.y + offset(id).y
    }));
    if (!visible.length) return;
    const x = Math.min(...visible.map(b => b.x)),
      y = Math.min(...visible.map(b => b.y));
    const b = {
      x,
      y,
      width: Math.max(...visible.map(b => b.x + b.width)) - x,
      height: Math.max(...visible.map(b => b.y + b.height)) - y
    };
    camera.scale = Math.max(.05, Math.min(1.2, (innerWidth - 130) / b.width, (innerHeight - 180) / b.height));
    camera.x = (innerWidth - b.width * camera.scale) / 2 - b.x * camera.scale;
    camera.y = (innerHeight - b.height * camera.scale) / 2 - b.y * camera.scale;
    apply();
    saveSoon();
  }
  function fold(id) {
    if (collapsed.has(id)) collapsed.delete(id);else collapsed.add(id);
    world.querySelectorAll('[data-tree-ancestors]').forEach(el => {
      const hidden = (el.getAttribute('data-tree-ancestors') || '').split(' ').some(id => collapsed.has(id));
      el.toggleAttribute('data-tree-hidden', hidden);
    });
    svg.querySelectorAll('[data-tree-toggle]').forEach(el => el.setAttribute('aria-expanded', String(!collapsed.has(el.getAttribute('data-tree-toggle')))));
  }
  function down(event) {
    if (event.target.closest('.card-action') || event.target.closest('.note-popup')) return;
    closeNote();
    if (event.button !== 0 && event.button !== 1 && event.button !== 2) return;
    const toggle = event.target.closest('[data-tree-toggle]');
    if (toggle && event.button === 0 && !space && tool === 'select') {
      fold(toggle.getAttribute('data-tree-toggle'));
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    const node = event.target.closest('[data-node-id]'),
      id = node?.dataset.nodeId;
    const pan = event.button !== 0 || space || tool === 'hand';
    gesture = {
      kind: pan ? 'pan' : id ? 'node' : 'box',
      id,
      startX: event.clientX,
      startY: event.clientY,
      camera: {
        ...camera
      },
      initial: structuredClone(positions),
      moved: false,
      multiple: event.shiftKey || event.ctrlKey || event.metaKey
    };
    if (!pan && id && !selected.has(id)) {
      choose(id, gesture.multiple);
      gesture.justSelected = true;
    }
    if (!pan && !id && !gesture.multiple) choose(null);
    if (gesture.kind === 'box') {
      const box = document.createElement('div');
      box.className = 'selection-box';
      viewport.append(box);
      gesture.box = box;
    }
    if (pan) viewport.classList.add('panning');
    if (gesture.kind === 'node') for (const sid of selected) nodes.get(sid)?.classList.add('dragging');
    try {
      viewport.setPointerCapture(event.pointerId);
    } catch {}
    event.preventDefault();
    event.stopImmediatePropagation();
  }
  function move(event) {
    if (!gesture) return;
    const dx = event.clientX - gesture.startX,
      dy = event.clientY - gesture.startY;
    if (Math.abs(dx) + Math.abs(dy) > 4) gesture.moved = true;
    if (gesture.kind === 'pan') {
      camera.x = gesture.camera.x + dx;
      camera.y = gesture.camera.y + dy;
      apply();
    }
    if (gesture.kind === 'node' && gesture.moved) {
      for (const id of selected) {
        const p = gesture.initial[id] || {
          x: 0,
          y: 0
        };
        positions[id] = {
          x: p.x + dx / camera.scale,
          y: p.y + dy / camera.scale
        };
      }
      updatePositions();
    }
    if (gesture.kind === 'box') {
      Object.assign(gesture.box.style, {
        left: Math.min(gesture.startX, event.clientX) + 'px',
        top: Math.min(gesture.startY, event.clientY) + 'px',
        width: Math.abs(dx) + 'px',
        height: Math.abs(dy) + 'px'
      });
    }
    event.preventDefault();
    event.stopImmediatePropagation();
  }
  function up(event) {
    if (!gesture) return;
    const g = gesture;
    if (g.kind === 'box' && g.moved) {
      const r = g.box.getBoundingClientRect();
      for (const [id, node] of nodes) {
        if (node.hasAttribute('data-tree-hidden')) continue;
        const b = node.getBoundingClientRect();
        if (b.right >= r.left && b.left <= r.right && b.bottom >= r.top && b.top <= r.bottom) selected.add(id);
      }
      nodes.forEach((el, id) => el.classList.toggle('tree-selected', selected.has(id)));
      report();
    }
    g.box?.remove();
    viewport.classList.remove('panning');
    nodes.forEach(node => node.classList.remove('dragging'));
    gesture = null;
    if (g.moved) {
      lastDrag = Date.now();
      saveSoon();
    } else if (g.kind === 'node' && g.id && !g.justSelected) choose(g.id, g.multiple);
    event.preventDefault();
    event.stopImmediatePropagation();
  }
  viewport.addEventListener('dragstart', e => {
    if (e.target.closest('[data-node-id]')) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }, true);
  viewport.addEventListener('pointerdown', down);
  viewport.addEventListener('pointermove', move);
  viewport.addEventListener('pointerup', up);
  viewport.addEventListener('pointercancel', up);
  viewport.addEventListener('wheel', e => {
    closeNote();
    e.preventDefault();
    if (e.ctrlKey || e.metaKey) zoom(Math.exp(-e.deltaY * .003), e.clientX, e.clientY);else {
      camera.x -= e.deltaX || (e.shiftKey ? e.deltaY : 0);
      camera.y -= e.shiftKey ? 0 : e.deltaY;
      apply();
      saveSoon();
    }
  }, {
    passive: false
  });
  viewport.addEventListener('contextmenu', e => {
    e.preventDefault();
    if (Date.now() - lastDrag < 400) return;
    const n = e.target.closest('[data-node-id]');
    if (n) choose(n.dataset.nodeId);else choose(null);
    emit('bitacora-map-context', {
      id: n?.dataset.nodeId || null,
      x: e.clientX,
      y: e.clientY
    });
  });
  viewport.addEventListener('dblclick', e => {
    if (e.target.closest('.card-action')) return;
    const n = e.target.closest('[data-node-id]');
    if (n) emit('bitacora-map-open', {
      id: n.dataset.nodeId
    });
  });
  window.addEventListener('keydown', e => {
    if (e.code === 'Space') {
      space = true;
      viewport.classList.add('hand');
      e.preventDefault();
    }
    if (e.target.closest?.('.card-action') && ['Enter', ' '].includes(e.key)) return;
    if (e.key === 'Escape') {
      closeNote();
      choose(null);
      emit('bitacora-map-dismiss');
    }
    if (e.key === 'Enter' && selected.size === 1) emit('bitacora-map-open', {
      id: Array.from(selected)[0]
    });
    if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) {
      e.preventDefault();
      camera.x += e.key === 'ArrowLeft' ? 60 : e.key === 'ArrowRight' ? -60 : 0;
      camera.y += e.key === 'ArrowUp' ? 60 : e.key === 'ArrowDown' ? -60 : 0;
      apply();
      saveSoon();
    }
  });
  window.addEventListener('keyup', e => {
    if (e.code === 'Space') {
      space = false;
      viewport.classList.toggle('hand', tool === 'hand');
    }
  });
  window.addEventListener('blur', () => {
    space = false;
    gesture?.box?.remove();
    gesture = null;
    viewport.classList.remove('panning');
  });
  window.addEventListener('message', e => {
    if (e.source !== parent || e.data?.type !== 'bitacora-map-command') return;
    const {
      command
    } = e.data;
    if (command === 'in') zoom(1.25);else if (command === 'out') zoom(.8);else if (command === 'fit') fit();else if (command === 'center') focus(e.data.id || Array.from(selected)[0] || data.nodes.find(n => n.kind === 'record')?.id || 'biblioteca');else if (command === 'tool' && ['select', 'hand'].includes(e.data.tool)) {
      tool = e.data.tool;
      viewport.classList.toggle('hand', tool === 'hand');
    } else if (command === 'focus' && nodes.has(e.data.id)) {
      choose(e.data.id);
      focus(e.data.id);
      saveSoon();
    } else if (command === 'reset') {
      positions = {};
      updatePositions();
      focus(data.nodes.find(n => n.kind === 'record')?.id);
      saveSoon();
    } else if (command === 'init') {
      viewId = e.data.viewId;
      closeNote();
      positions = e.data.layout?.positions || {};
      updatePositions();
      if (e.data.layout?.camera) {
        camera = {
          ...e.data.layout.camera
        };
        apply();
      } else if (e.data.focusId && nodes.has(e.data.focusId)) focus(e.data.focusId);else fit();
    }
  });
  for (const type of ['dragover', 'drop']) document.addEventListener(type, e => {
    e.preventDefault();
    if (type === 'drop') emit('bitacora-map-drop', {
      files: Array.from(e.dataTransfer?.files || [])
    });
  }, true);
  // This API is used only by the application's own WebKit integration checks.
  window.canvasState = () => ({
    camera: {
      ...camera
    },
    positions: structuredClone(positions),
    selection: Array.from(selected),
    nodes: nodes.size
  });
  apply();
  requestAnimationFrame(() => emit('bitacora-map-ready', {
    svgCount: 1
  }));
})();
