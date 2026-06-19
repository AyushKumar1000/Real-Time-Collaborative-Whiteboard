// ============================================================
// frontend/js/canvas.js
// Real-Time Collaboration Whiteboard — Canvas Rendering Engine
// ============================================================

const Canvas = (() => {
  // ── State ────────────────────────────────────────────────
  let canvas = null;
  let ctx = null;
  let elements = new Map();   // element_id → element object
  let isDrawing = false;
  let isDragging = false;
  let currentElement = null;
  let selectedElement = null;
  let dragOffset = { x: 0, y: 0 };

  // Transform state (pan & zoom)
  let transform = { x: 0, y: 0, scale: 1 };
  let isPanning = false;
  let panStart = { x: 0, y: 0 };

  // Animation frame
  let animFrameId = null;

  // ── Initialization ──────────────────────────────────────
  function init(canvasElement) {
    canvas = canvasElement;
    ctx = canvas.getContext('2d');

    // Use ResizeObserver for robust layout-aware resizing
    const resizeObserver = new ResizeObserver(() => {
      resizeCanvas();
    });
    resizeObserver.observe(canvas.parentElement || canvas);
    canvas._resizeObserver = resizeObserver;

    resizeCanvas();
    attachEventListeners();
    startRenderLoop();
    return canvas;
  }

  function resizeCanvas() {
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = canvas.offsetHeight * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  // ── Event Listeners ─────────────────────────────────────
  function attachEventListeners() {
    canvas.addEventListener('mousedown', handleMouseDown);
    canvas.addEventListener('mousemove', handleMouseMove);
    canvas.addEventListener('mouseup', handleMouseUp);
    canvas.addEventListener('mouseleave', handleMouseUp);
    canvas.addEventListener('wheel', handleWheel, { passive: false });

    // Touch events for mobile
    canvas.addEventListener('touchstart', handleTouchStart, { passive: false });
    canvas.addEventListener('touchmove', handleTouchMove, { passive: false });
    canvas.addEventListener('touchend', handleTouchEnd);

    window.addEventListener('resize', resizeCanvas);
    window.addEventListener('keydown', handleKeyDown);
  }

  function destroy() {
    if (animFrameId) cancelAnimationFrame(animFrameId);
    if (canvas && canvas._resizeObserver) {
      canvas._resizeObserver.disconnect();
      delete canvas._resizeObserver;
    }
    canvas.removeEventListener('mousedown', handleMouseDown);
    canvas.removeEventListener('mousemove', handleMouseMove);
    canvas.removeEventListener('mouseup', handleMouseUp);
    canvas.removeEventListener('mouseleave', handleMouseUp);
    canvas.removeEventListener('wheel', handleWheel);
    canvas.removeEventListener('touchstart', handleTouchStart);
    canvas.removeEventListener('touchmove', handleTouchMove);
    canvas.removeEventListener('touchend', handleTouchEnd);
    window.removeEventListener('resize', resizeCanvas);
    window.removeEventListener('keydown', handleKeyDown);
  }

  // ── Coordinate Conversion ───────────────────────────────
  function screenToCanvas(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: (clientX - rect.left - transform.x) / transform.scale,
      y: (clientY - rect.top - transform.y) / transform.scale,
    };
  }

  // ── Mouse Handlers ──────────────────────────────────────
  function handleMouseDown(e) {
    if (e.button === 1) {
      // Middle mouse → pan
      isPanning = true;
      panStart = { x: e.clientX - transform.x, y: e.clientY - transform.y };
      canvas.style.cursor = 'grabbing';
      return;
    }

    const tool = Toolbar.getActiveTool();
    const pos = screenToCanvas(e.clientX, e.clientY);

    // Emit cursor position
    if (typeof CursorTracker !== 'undefined') {
      CursorTracker.emitMove(pos.x, pos.y);
    }

    if (tool === 'pan') {
      isPanning = true;
      panStart = { x: e.clientX - transform.x, y: e.clientY - transform.y };
      canvas.style.cursor = 'grabbing';
      return;
    }

    if (tool === 'select') {
      const hit = hitTest(pos.x, pos.y);
      if (hit) {
        selectedElement = hit;
        isDragging = true;
        dragOffset = {
          x: pos.x - (hit.data.x || hit.data.x1 || 0),
          y: pos.y - (hit.data.y || hit.data.y1 || 0),
        };
        canvas.style.cursor = 'move';
      } else {
        selectedElement = null;
      }
      return;
    }

    if (tool === 'eraser') {
      const hit = hitTest(pos.x, pos.y);
      if (hit) {
        deleteElement(hit.element_id);
      }
      return;
    }

    // Drawing tools
    isDrawing = true;
    const style = Toolbar.getStyle();
    const elementId = generateElementId();

    currentElement = {
      element_id: elementId,
      type: tool,
      data: buildInitialData(tool, pos, style),
    };
  }

  function handleMouseMove(e) {
    const pos = screenToCanvas(e.clientX, e.clientY);

    // Emit cursor position
    if (typeof CursorTracker !== 'undefined') {
      CursorTracker.emitMove(pos.x, pos.y);
    }

    if (isPanning) {
      transform.x = e.clientX - panStart.x;
      transform.y = e.clientY - panStart.y;
      return;
    }

    if (isDragging && selectedElement) {
      const newX = pos.x - dragOffset.x;
      const newY = pos.y - dragOffset.y;
      moveElement(selectedElement, newX, newY);
      return;
    }

    if (!isDrawing || !currentElement) return;

    updateCurrentElement(pos);
  }

  function handleMouseUp(e) {
    if (isPanning) {
      isPanning = false;
      canvas.style.cursor = Toolbar.getActiveTool() === 'pan' ? 'grab' : 'crosshair';
      return;
    }

    if (isDragging && selectedElement) {
      isDragging = false;
      canvas.style.cursor = 'default';
      // Send update over WS
      if (typeof WS !== 'undefined') {
        WS.send({
          type: 'draw.update',
          payload: {
            element_id: selectedElement.element_id,
            data: selectedElement.data,
          },
          vector_clock: typeof CRDTClient !== 'undefined' ? CRDTClient.getClock() : {},
        });
      }
      return;
    }

    if (isDrawing && currentElement) {
      isDrawing = false;
      // Finalize element
      elements.set(currentElement.element_id, { ...currentElement });

      // Send via WebSocket
      if (typeof WS !== 'undefined') {
        const clock = typeof CRDTClient !== 'undefined' ? CRDTClient.increment() : {};
        WS.send({
          type: 'draw.add',
          payload: {
            element_id: currentElement.element_id,
            type: currentElement.type,
            data: currentElement.data,
          },
          vector_clock: clock,
        });
      }

      // Push to undo stack
      if (typeof UndoRedo !== 'undefined') {
        UndoRedo.push({
          action: 'add',
          element_id: currentElement.element_id,
          data: { ...currentElement.data },
          type: currentElement.type,
        });
      }

      currentElement = null;
    }
  }

  // ── Touch Handlers ──────────────────────────────────────
  function handleTouchStart(e) {
    e.preventDefault();
    const touch = e.touches[0];
    handleMouseDown({ clientX: touch.clientX, clientY: touch.clientY, button: 0, preventDefault: () => {} });
  }

  function handleTouchMove(e) {
    e.preventDefault();
    const touch = e.touches[0];
    handleMouseMove({ clientX: touch.clientX, clientY: touch.clientY });
  }

  function handleTouchEnd(e) {
    handleMouseUp({});
  }

  // ── Wheel (Zoom) ────────────────────────────────────────
  function handleWheel(e) {
    e.preventDefault();
    const zoomFactor = e.deltaY > 0 ? 0.92 : 1.08;
    const rect = canvas.getBoundingClientRect();
    const cx = e.clientX - rect.left;
    const cy = e.clientY - rect.top;

    // Zoom toward cursor
    transform.x = cx - (cx - transform.x) * zoomFactor;
    transform.y = cy - (cy - transform.y) * zoomFactor;
    transform.scale *= zoomFactor;

    // Clamp scale
    transform.scale = Math.max(0.1, Math.min(5, transform.scale));
  }

  // ── Keyboard Shortcuts ──────────────────────────────────
  function handleKeyDown(e) {
    if (e.key === 'Delete' || e.key === 'Backspace') {
      if (selectedElement) {
        deleteElement(selectedElement.element_id);
        selectedElement = null;
      }
    }
  }

  // ── Element Data Builders ───────────────────────────────
  function buildInitialData(tool, pos, style) {
    const base = {
      strokeColor: style.strokeColor,
      strokeWidth: style.strokeWidth,
      fill: style.fill ? style.fillColor : 'transparent',
      opacity: style.opacity || 1,
    };

    switch (tool) {
      case 'freehand':
        return { ...base, points: [{ x: pos.x, y: pos.y }] };
      case 'rect':
        return { ...base, x: pos.x, y: pos.y, width: 0, height: 0 };
      case 'circle':
        return { ...base, cx: pos.x, cy: pos.y, radius: 0 };
      case 'line':
        return { ...base, x1: pos.x, y1: pos.y, x2: pos.x, y2: pos.y };
      case 'text':
        return { ...base, x: pos.x, y: pos.y, text: '', fontSize: style.fontSize || 18 };
      default:
        return { ...base, points: [{ x: pos.x, y: pos.y }] };
    }
  }

  function updateCurrentElement(pos) {
    if (!currentElement) return;
    const d = currentElement.data;

    switch (currentElement.type) {
      case 'freehand':
        d.points.push({ x: pos.x, y: pos.y });
        break;
      case 'rect':
        d.width = pos.x - d.x;
        d.height = pos.y - d.y;
        break;
      case 'circle':
        const dx = pos.x - d.cx;
        const dy = pos.y - d.cy;
        d.radius = Math.sqrt(dx * dx + dy * dy);
        break;
      case 'line':
        d.x2 = pos.x;
        d.y2 = pos.y;
        break;
    }
  }

  // ── Hit Testing ─────────────────────────────────────────
  function hitTest(x, y) {
    const tolerance = 8;
    // Iterate in reverse (top elements first)
    const entries = Array.from(elements.entries()).reverse();
    for (const [id, el] of entries) {
      if (el.data.is_deleted) continue;
      const d = el.data;

      switch (el.type) {
        case 'freehand': {
          if (d.points) {
            for (const pt of d.points) {
              if (Math.abs(pt.x - x) < tolerance && Math.abs(pt.y - y) < tolerance) {
                return el;
              }
            }
          }
          break;
        }
        case 'rect': {
          const rx = Math.min(d.x, d.x + d.width);
          const ry = Math.min(d.y, d.y + d.height);
          const rw = Math.abs(d.width);
          const rh = Math.abs(d.height);
          if (x >= rx - tolerance && x <= rx + rw + tolerance &&
              y >= ry - tolerance && y <= ry + rh + tolerance) {
            return el;
          }
          break;
        }
        case 'circle': {
          const dist = Math.sqrt((x - d.cx) ** 2 + (y - d.cy) ** 2);
          if (Math.abs(dist - d.radius) < tolerance || dist < d.radius) {
            return el;
          }
          break;
        }
        case 'line': {
          const lineLen = Math.sqrt((d.x2 - d.x1) ** 2 + (d.y2 - d.y1) ** 2);
          if (lineLen === 0) break;
          const t = Math.max(0, Math.min(1,
            ((x - d.x1) * (d.x2 - d.x1) + (y - d.y1) * (d.y2 - d.y1)) / (lineLen * lineLen)
          ));
          const projX = d.x1 + t * (d.x2 - d.x1);
          const projY = d.y1 + t * (d.y2 - d.y1);
          const distToLine = Math.sqrt((x - projX) ** 2 + (y - projY) ** 2);
          if (distToLine < tolerance) return el;
          break;
        }
        case 'text': {
          const tw = (d.text || '').length * (d.fontSize || 18) * 0.6;
          const th = (d.fontSize || 18) * 1.2;
          if (x >= d.x - tolerance && x <= d.x + tw + tolerance &&
              y >= d.y - th && y <= d.y + tolerance) {
            return el;
          }
          break;
        }
      }
    }
    return null;
  }

  // ── Element Mutation ────────────────────────────────────
  function moveElement(el, newX, newY) {
    const d = el.data;
    switch (el.type) {
      case 'freehand': {
        const dx = newX - (d.points[0]?.x || 0);
        const dy = newY - (d.points[0]?.y || 0);
        d.points = d.points.map(p => ({ x: p.x + dx, y: p.y + dy }));
        break;
      }
      case 'rect':
        d.x = newX;
        d.y = newY;
        break;
      case 'circle':
        d.cx = newX;
        d.cy = newY;
        break;
      case 'line': {
        const dx = newX - d.x1;
        const dy = newY - d.y1;
        d.x1 += dx; d.y1 += dy;
        d.x2 += dx; d.y2 += dy;
        break;
      }
      case 'text':
        d.x = newX;
        d.y = newY;
        break;
    }
    elements.set(el.element_id, el);
  }

  function deleteElement(elementId) {
    elements.delete(elementId);
    if (typeof WS !== 'undefined') {
      WS.send({
        type: 'draw.delete',
        payload: { element_id: elementId },
        vector_clock: typeof CRDTClient !== 'undefined' ? CRDTClient.increment() : {},
      });
    }
    if (typeof UndoRedo !== 'undefined') {
      UndoRedo.push({ action: 'delete', element_id: elementId });
    }
  }

  // ── Render Loop ─────────────────────────────────────────
  function startRenderLoop() {
    function frame() {
      render();
      animFrameId = requestAnimationFrame(frame);
    }
    animFrameId = requestAnimationFrame(frame);
  }

  function render() {
    if (!ctx || !canvas) return;
    const w = canvas.offsetWidth;
    const h = canvas.offsetHeight;

    // Clear
    ctx.clearRect(0, 0, w, h);

    // Apply transform
    ctx.save();
    ctx.translate(transform.x, transform.y);
    ctx.scale(transform.scale, transform.scale);

    // Draw grid
    drawGrid(w, h);

    // Draw all elements
    for (const [id, el] of elements) {
      drawElement(el);
    }

    // Draw current element being drawn
    if (currentElement) {
      drawElement(currentElement);
    }

    // Draw selection handles
    if (selectedElement && elements.has(selectedElement.element_id)) {
      drawSelectionBox(selectedElement);
    }

    ctx.restore();

    // Draw remote cursors (not affected by transform — drawn in screen space)
    if (typeof CursorTracker !== 'undefined') {
      CursorTracker.renderCursors(ctx, transform);
    }
  }

  // ── Grid Drawing ────────────────────────────────────────
  function drawGrid(w, h) {
    const gridSize = 40;
    ctx.save();
    ctx.strokeStyle = 'rgba(255,255,255,0.03)';
    ctx.lineWidth = 1;

    const startX = Math.floor(-transform.x / transform.scale / gridSize) * gridSize;
    const startY = Math.floor(-transform.y / transform.scale / gridSize) * gridSize;
    const endX = startX + w / transform.scale + gridSize * 2;
    const endY = startY + h / transform.scale + gridSize * 2;

    ctx.beginPath();
    for (let x = startX; x < endX; x += gridSize) {
      ctx.moveTo(x, startY);
      ctx.lineTo(x, endY);
    }
    for (let y = startY; y < endY; y += gridSize) {
      ctx.moveTo(startX, y);
      ctx.lineTo(endX, y);
    }
    ctx.stroke();
    ctx.restore();
  }

  // ── Element Drawing ─────────────────────────────────────
  function drawElement(el) {
    if (!el || !el.data) return;
    const d = el.data;

    ctx.save();
    ctx.globalAlpha = d.opacity || 1;
    ctx.strokeStyle = d.strokeColor || '#ffffff';
    ctx.lineWidth = d.strokeWidth || 2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    const fillColor = d.fill && d.fill !== 'transparent' ? d.fill : null;

    switch (el.type) {
      case 'freehand':
        drawFreehand(d);
        break;
      case 'rect':
        drawRect(d, fillColor);
        break;
      case 'circle':
        drawCircle(d, fillColor);
        break;
      case 'line':
        drawLine(d);
        break;
      case 'text':
        drawText(d);
        break;
    }

    ctx.restore();
  }

  function drawFreehand(d) {
    if (!d.points || d.points.length < 2) return;
    ctx.beginPath();
    ctx.moveTo(d.points[0].x, d.points[0].y);

    // Use quadratic curves for smooth lines
    for (let i = 1; i < d.points.length - 1; i++) {
      const mx = (d.points[i].x + d.points[i + 1].x) / 2;
      const my = (d.points[i].y + d.points[i + 1].y) / 2;
      ctx.quadraticCurveTo(d.points[i].x, d.points[i].y, mx, my);
    }
    const last = d.points[d.points.length - 1];
    ctx.lineTo(last.x, last.y);
    ctx.stroke();
  }

  function drawRect(d, fillColor) {
    if (fillColor) {
      ctx.fillStyle = fillColor;
      ctx.fillRect(d.x, d.y, d.width, d.height);
    }
    ctx.strokeRect(d.x, d.y, d.width, d.height);
  }

  function drawCircle(d, fillColor) {
    ctx.beginPath();
    ctx.arc(d.cx, d.cy, Math.abs(d.radius || 0), 0, Math.PI * 2);
    if (fillColor) {
      ctx.fillStyle = fillColor;
      ctx.fill();
    }
    ctx.stroke();
  }

  function drawLine(d) {
    ctx.beginPath();
    ctx.moveTo(d.x1, d.y1);
    ctx.lineTo(d.x2, d.y2);
    ctx.stroke();
  }

  function drawText(d) {
    ctx.font = `${d.fontSize || 18}px Inter, sans-serif`;
    ctx.fillStyle = d.strokeColor || '#ffffff';
    ctx.fillText(d.text || '', d.x, d.y);
  }

  // ── Selection Box ───────────────────────────────────────
  function drawSelectionBox(el) {
    const bounds = getElementBounds(el);
    if (!bounds) return;

    ctx.save();
    ctx.strokeStyle = '#7c3aed';
    ctx.lineWidth = 2 / transform.scale;
    ctx.setLineDash([6 / transform.scale, 4 / transform.scale]);
    ctx.strokeRect(bounds.x - 4, bounds.y - 4, bounds.w + 8, bounds.h + 8);

    // Corner handles
    const hs = 6 / transform.scale;
    ctx.fillStyle = '#7c3aed';
    ctx.setLineDash([]);
    const corners = [
      [bounds.x - 4, bounds.y - 4],
      [bounds.x + bounds.w + 4 - hs, bounds.y - 4],
      [bounds.x - 4, bounds.y + bounds.h + 4 - hs],
      [bounds.x + bounds.w + 4 - hs, bounds.y + bounds.h + 4 - hs],
    ];
    for (const [cx, cy] of corners) {
      ctx.fillRect(cx, cy, hs, hs);
    }
    ctx.restore();
  }

  function getElementBounds(el) {
    const d = el.data;
    switch (el.type) {
      case 'freehand': {
        if (!d.points || d.points.length === 0) return null;
        let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
        for (const p of d.points) {
          if (p.x < minX) minX = p.x;
          if (p.y < minY) minY = p.y;
          if (p.x > maxX) maxX = p.x;
          if (p.y > maxY) maxY = p.y;
        }
        return { x: minX, y: minY, w: maxX - minX, h: maxY - minY };
      }
      case 'rect':
        return { x: Math.min(d.x, d.x + d.width), y: Math.min(d.y, d.y + d.height), w: Math.abs(d.width), h: Math.abs(d.height) };
      case 'circle':
        return { x: d.cx - d.radius, y: d.cy - d.radius, w: d.radius * 2, h: d.radius * 2 };
      case 'line': {
        const x = Math.min(d.x1, d.x2);
        const y = Math.min(d.y1, d.y2);
        return { x, y, w: Math.abs(d.x2 - d.x1), h: Math.abs(d.y2 - d.y1) };
      }
      case 'text': {
        const tw = (d.text || '').length * (d.fontSize || 18) * 0.6;
        return { x: d.x, y: d.y - (d.fontSize || 18), w: tw, h: (d.fontSize || 18) * 1.2 };
      }
      default:
        return null;
    }
  }

  // ── Remote Event Application ────────────────────────────
  function applyRemoteAdd(element) {
    elements.set(element.element_id, {
      element_id: element.element_id,
      type: element.type,
      data: element.data,
    });
  }

  function applyRemoteUpdate(elementId, newData) {
    const el = elements.get(elementId);
    if (el) {
      el.data = { ...el.data, ...newData };
      elements.set(elementId, el);
    }
  }

  function applyRemoteDelete(elementId) {
    elements.delete(elementId);
    if (selectedElement && selectedElement.element_id === elementId) {
      selectedElement = null;
    }
  }

  function applyRemoteClear() {
    elements.clear();
    selectedElement = null;
    currentElement = null;
  }

  // ── Sync (full canvas state from server) ────────────────
  function syncState(serverElements) {
    elements.clear();
    if (Array.isArray(serverElements)) {
      for (const el of serverElements) {
        if (!el.is_deleted) {
          elements.set(el.element_id, {
            element_id: el.element_id,
            type: el.type,
            data: el.data || {},
          });
        }
      }
    }
  }

  // ── Text Tool ───────────────────────────────────────────
  function promptText(x, y) {
    const input = document.createElement('input');
    input.type = 'text';
    input.className = 'canvas-text-input';
    input.style.cssText = `
      position: absolute;
      left: ${x * transform.scale + transform.x + canvas.offsetLeft}px;
      top: ${y * transform.scale + transform.y + canvas.offsetTop}px;
      font-size: ${(Toolbar.getStyle().fontSize || 18) * transform.scale}px;
      font-family: Inter, sans-serif;
      color: ${Toolbar.getStyle().strokeColor};
      background: transparent;
      border: 1px dashed var(--accent-primary);
      outline: none;
      padding: 2px 4px;
      z-index: 100;
    `;
    canvas.parentElement.appendChild(input);
    input.focus();

    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        const text = input.value.trim();
        if (text) {
          const style = Toolbar.getStyle();
          const elementId = generateElementId();
          const element = {
            element_id: elementId,
            type: 'text',
            data: {
              x, y,
              text,
              fontSize: style.fontSize || 18,
              strokeColor: style.strokeColor,
              strokeWidth: style.strokeWidth,
              fill: 'transparent',
              opacity: 1,
            },
          };
          elements.set(elementId, element);

          if (typeof WS !== 'undefined') {
            const clock = typeof CRDTClient !== 'undefined' ? CRDTClient.increment() : {};
            WS.send({
              type: 'draw.add',
              payload: { element_id: elementId, type: 'text', data: element.data },
              vector_clock: clock,
            });
          }
          if (typeof UndoRedo !== 'undefined') {
            UndoRedo.push({ action: 'add', element_id: elementId, data: element.data, type: 'text' });
          }
        }
        input.remove();
      } else if (e.key === 'Escape') {
        input.remove();
      }
    });

    input.addEventListener('blur', () => {
      setTimeout(() => { if (input.parentElement) input.remove(); }, 200);
    });
  }

  // ── Utilities ───────────────────────────────────────────
  function generateElementId() {
    return 'el_' + Date.now().toString(36) + '_' + Math.random().toString(36).substring(2, 8);
  }

  function getElements() {
    return elements;
  }

  function getElementById(id) {
    return elements.get(id);
  }

  function clearCanvas() {
    elements.clear();
    selectedElement = null;
    currentElement = null;
    if (typeof WS !== 'undefined') {
      WS.send({
        type: 'draw.clear',
        payload: {},
        vector_clock: typeof CRDTClient !== 'undefined' ? CRDTClient.increment() : {},
      });
    }
  }

  function resetView() {
    transform = { x: 0, y: 0, scale: 1 };
  }

  function getTransform() {
    return { ...transform };
  }

  return {
    init,
    destroy,
    render,
    getElements,
    getElementById,
    clearCanvas,
    resetView,
    getTransform,
    promptText,
    screenToCanvas,
    // Remote operations
    applyRemoteAdd,
    applyRemoteUpdate,
    applyRemoteDelete,
    applyRemoteClear,
    syncState,
    // For undo/redo
    addElement: (el) => elements.set(el.element_id, el),
    removeElement: (id) => elements.delete(id),
  };
})();
