// ============================================================
// frontend/js/toolbar.js
// Real-Time Collaboration Whiteboard — Toolbar State Management
// ============================================================

const Toolbar = (() => {
  // ── State ────────────────────────────────────────────────
  let activeTool = 'freehand';
  let style = {
    strokeColor: '#ffffff',
    strokeWidth: 3,
    fill: false,
    fillColor: '#7c3aed',
    opacity: 1,
    fontSize: 18,
  };

  // Tool definitions with icons (SVG paths)
  const TOOLS = [
    { id: 'select', label: 'Select', icon: '⇲', shortcut: 'V' },
    { id: 'freehand', label: 'Pencil', icon: '✏️', shortcut: 'P' },
    { id: 'rect', label: 'Rectangle', icon: '▭', shortcut: 'R' },
    { id: 'circle', label: 'Circle', icon: '○', shortcut: 'C' },
    { id: 'line', label: 'Line', icon: '╱', shortcut: 'L' },
    { id: 'text', label: 'Text', icon: 'T', shortcut: 'T' },
    { id: 'eraser', label: 'Eraser', icon: '⌫', shortcut: 'E' },
    { id: 'pan', label: 'Pan', icon: '✋', shortcut: 'H' },
  ];

  // Preset colors for the palette
  const COLOR_PALETTE = [
    '#ffffff', '#f87171', '#fb923c', '#facc15', '#4ade80',
    '#22d3ee', '#60a5fa', '#a78bfa', '#f472b6', '#94a3b8',
    '#7c3aed', '#10b981', '#f59e0b', '#ef4444', '#3b82f6',
  ];

  // ── Initialization ──────────────────────────────────────
  function init() {
    renderToolbar();
    renderStylePanel();
    attachKeyboardShortcuts();
  }

  function renderToolbar() {
    const toolbar = document.getElementById('drawing-toolbar');
    if (!toolbar) return;

    toolbar.innerHTML = '';

    // Tool buttons
    const toolGroup = document.createElement('div');
    toolGroup.className = 'toolbar-group';

    TOOLS.forEach((tool) => {
      const btn = document.createElement('button');
      btn.className = `tool-btn ${tool.id === activeTool ? 'active' : ''}`;
      btn.id = `tool-${tool.id}`;
      btn.innerHTML = `<span class="tool-icon">${tool.icon}</span>`;
      btn.title = `${tool.label} (${tool.shortcut})`;
      btn.setAttribute('data-tooltip', `${tool.label} (${tool.shortcut})`);

      btn.addEventListener('click', () => {
        setActiveTool(tool.id);
      });

      toolGroup.appendChild(btn);
    });

    toolbar.appendChild(toolGroup);

    // Separator
    const sep1 = document.createElement('div');
    sep1.className = 'toolbar-divider';
    toolbar.appendChild(sep1);

    // Undo / Redo buttons
    const undoGroup = document.createElement('div');
    undoGroup.className = 'toolbar-group';

    const undoBtn = document.createElement('button');
    undoBtn.className = 'tool-btn';
    undoBtn.id = 'undo-btn';
    undoBtn.innerHTML = '<span class="tool-icon">↩</span>';
    undoBtn.title = 'Undo (Ctrl+Z)';
    undoBtn.addEventListener('click', () => {
      if (typeof UndoRedo !== 'undefined') UndoRedo.undo();
    });

    const redoBtn = document.createElement('button');
    redoBtn.className = 'tool-btn';
    redoBtn.id = 'redo-btn';
    redoBtn.innerHTML = '<span class="tool-icon">↪</span>';
    redoBtn.title = 'Redo (Ctrl+Y)';
    redoBtn.addEventListener('click', () => {
      if (typeof UndoRedo !== 'undefined') UndoRedo.redo();
    });

    undoGroup.appendChild(undoBtn);
    undoGroup.appendChild(redoBtn);
    toolbar.appendChild(undoGroup);

    // Separator
    const sep2 = document.createElement('div');
    sep2.className = 'toolbar-divider';
    toolbar.appendChild(sep2);

    // Clear canvas button
    const clearBtn = document.createElement('button');
    clearBtn.className = 'tool-btn tool-btn-danger';
    clearBtn.id = 'clear-canvas-btn';
    clearBtn.innerHTML = '<span class="tool-icon">🗑</span>';
    clearBtn.title = 'Clear Canvas';
    clearBtn.addEventListener('click', () => {
      if (confirm('Are you sure you want to clear the entire canvas?')) {
        if (typeof Canvas !== 'undefined') Canvas.clearCanvas();
      }
    });
    toolbar.appendChild(clearBtn);

    // Separator
    const sep3 = document.createElement('div');
    sep3.className = 'toolbar-divider';
    toolbar.appendChild(sep3);

    // Reset view button
    const resetBtn = document.createElement('button');
    resetBtn.className = 'tool-btn';
    resetBtn.id = 'reset-view-btn';
    resetBtn.innerHTML = '<span class="tool-icon">⊙</span>';
    resetBtn.title = 'Reset View';
    resetBtn.addEventListener('click', () => {
      if (typeof Canvas !== 'undefined') Canvas.resetView();
    });
    toolbar.appendChild(resetBtn);
  }

  function renderStylePanel() {
    const panel = document.getElementById('style-panel');
    if (!panel) return;

    panel.innerHTML = '';

    // ── Color Palette ─────────────────────────────────────
    const colorSection = document.createElement('div');
    colorSection.className = 'style-section';

    const colorLabel = document.createElement('div');
    colorLabel.className = 'style-label';
    colorLabel.textContent = 'Stroke Color';
    colorSection.appendChild(colorLabel);

    const colorGrid = document.createElement('div');
    colorGrid.className = 'color-palette';

    COLOR_PALETTE.forEach((color) => {
      const swatch = document.createElement('button');
      swatch.className = `color-swatch ${color === style.strokeColor ? 'active' : ''}`;
      swatch.style.background = color;
      swatch.addEventListener('click', () => {
        style.strokeColor = color;
        document.querySelectorAll('.color-swatch').forEach(s => s.classList.remove('active'));
        swatch.classList.add('active');
        // Update custom color input
        const customInput = document.getElementById('custom-color');
        if (customInput) customInput.value = color;
      });
      colorGrid.appendChild(swatch);
    });

    // Custom color picker
    const customColor = document.createElement('input');
    customColor.type = 'color';
    customColor.id = 'custom-color';
    customColor.className = 'color-swatch custom-color';
    customColor.value = style.strokeColor;
    customColor.title = 'Custom Color';
    customColor.addEventListener('input', (e) => {
      style.strokeColor = e.target.value;
      document.querySelectorAll('.color-swatch').forEach(s => s.classList.remove('active'));
    });
    colorGrid.appendChild(customColor);

    colorSection.appendChild(colorGrid);
    panel.appendChild(colorSection);

    // ── Stroke Width ──────────────────────────────────────
    const widthSection = document.createElement('div');
    widthSection.className = 'style-section';

    const widthLabel = document.createElement('div');
    widthLabel.className = 'style-label';
    widthLabel.textContent = `Stroke Width: ${style.strokeWidth}px`;

    const widthSlider = document.createElement('input');
    widthSlider.type = 'range';
    widthSlider.id = 'stroke-width';
    widthSlider.className = 'style-slider';
    widthSlider.min = '1';
    widthSlider.max = '30';
    widthSlider.value = style.strokeWidth;
    widthSlider.addEventListener('input', (e) => {
      style.strokeWidth = parseInt(e.target.value, 10);
      widthLabel.textContent = `Stroke Width: ${style.strokeWidth}px`;
    });

    widthSection.appendChild(widthLabel);
    widthSection.appendChild(widthSlider);
    panel.appendChild(widthSection);

    // ── Fill Toggle ───────────────────────────────────────
    const fillSection = document.createElement('div');
    fillSection.className = 'style-section';

    const fillToggle = document.createElement('label');
    fillToggle.className = 'fill-toggle';
    fillToggle.innerHTML = `
      <input type="checkbox" id="fill-toggle" ${style.fill ? 'checked' : ''}>
      <span class="toggle-track"><span class="toggle-thumb"></span></span>
      <span class="toggle-label">Fill Shapes</span>
    `;

    const fillCheckbox = fillToggle.querySelector('input');
    fillCheckbox.addEventListener('change', (e) => {
      style.fill = e.target.checked;
      fillColorPicker.style.display = style.fill ? 'block' : 'none';
    });

    fillSection.appendChild(fillToggle);

    // Fill color picker
    const fillColorPicker = document.createElement('div');
    fillColorPicker.className = 'fill-color-row';
    fillColorPicker.style.display = style.fill ? 'block' : 'none';
    fillColorPicker.innerHTML = `
      <label class="style-label" style="margin-top:8px">Fill Color</label>
      <input type="color" id="fill-color" class="color-swatch custom-color" value="${style.fillColor}">
    `;
    fillColorPicker.querySelector('#fill-color').addEventListener('input', (e) => {
      style.fillColor = e.target.value;
    });

    fillSection.appendChild(fillColorPicker);
    panel.appendChild(fillSection);

    // ── Opacity ───────────────────────────────────────────
    const opacitySection = document.createElement('div');
    opacitySection.className = 'style-section';

    const opacityLabel = document.createElement('div');
    opacityLabel.className = 'style-label';
    opacityLabel.textContent = `Opacity: ${Math.round(style.opacity * 100)}%`;

    const opacitySlider = document.createElement('input');
    opacitySlider.type = 'range';
    opacitySlider.id = 'opacity-slider';
    opacitySlider.className = 'style-slider';
    opacitySlider.min = '10';
    opacitySlider.max = '100';
    opacitySlider.value = Math.round(style.opacity * 100);
    opacitySlider.addEventListener('input', (e) => {
      style.opacity = parseInt(e.target.value, 10) / 100;
      opacityLabel.textContent = `Opacity: ${e.target.value}%`;
    });

    opacitySection.appendChild(opacityLabel);
    opacitySection.appendChild(opacitySlider);
    panel.appendChild(opacitySection);
  }

  // ── Tool Management ─────────────────────────────────────
  function setActiveTool(toolId) {
    activeTool = toolId;

    // Update button states
    document.querySelectorAll('.tool-btn').forEach((btn) => {
      btn.classList.remove('active');
    });
    const activeBtn = document.getElementById(`tool-${toolId}`);
    if (activeBtn) activeBtn.classList.add('active');

    // Update cursor
    const canvasEl = document.getElementById('whiteboard-canvas');
    if (canvasEl) {
      switch (toolId) {
        case 'select':
          canvasEl.style.cursor = 'default';
          break;
        case 'pan':
          canvasEl.style.cursor = 'grab';
          break;
        case 'eraser':
          canvasEl.style.cursor = 'crosshair';
          break;
        case 'text':
          canvasEl.style.cursor = 'text';
          break;
        default:
          canvasEl.style.cursor = 'crosshair';
      }
    }

    // Handle text tool click on canvas
    if (toolId === 'text') {
      const canvasEl = document.getElementById('whiteboard-canvas');
      if (canvasEl) {
        canvasEl.onclick = (e) => {
          if (activeTool === 'text' && typeof Canvas !== 'undefined') {
            const pos = Canvas.screenToCanvas(e.clientX, e.clientY);
            Canvas.promptText(pos.x, pos.y);
          }
        };
      }
    } else {
      const canvasEl = document.getElementById('whiteboard-canvas');
      if (canvasEl) canvasEl.onclick = null;
    }
  }

  function getActiveTool() {
    return activeTool;
  }

  function getStyle() {
    return { ...style };
  }

  // ── Keyboard Shortcuts ──────────────────────────────────
  function attachKeyboardShortcuts() {
    window.addEventListener('keydown', (e) => {
      // Don't trigger shortcuts when typing in inputs
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;

      const key = e.key.toUpperCase();
      const tool = TOOLS.find(t => t.shortcut === key);
      if (tool) {
        e.preventDefault();
        setActiveTool(tool.id);
      }
    });
  }

  return {
    init,
    getActiveTool,
    getStyle,
    setActiveTool,
  };
})();
