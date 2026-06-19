// ============================================================
// frontend/js/undo_redo.js
// Real-Time Collaboration Whiteboard — Per-User Undo/Redo Stack
// ============================================================

const UndoRedo = (() => {
  // ── State ────────────────────────────────────────────────
  let undoStack = [];   // Array of actions
  let redoStack = [];
  const MAX_HISTORY = 100;

  // ── Push Action ─────────────────────────────────────────
  /**
   * Push a new action onto the undo stack.
   * Clears the redo stack (standard undo/redo behavior).
   * 
   * Action format:
   * {
   *   action: 'add' | 'delete' | 'update',
   *   element_id: string,
   *   type: string (element type, for add),
   *   data: object (element data, for add/update),
   *   previousData: object (for update - stores old data for undo),
   * }
   */
  function push(action) {
    undoStack.push(action);
    // Trim if too large
    if (undoStack.length > MAX_HISTORY) {
      undoStack.shift();
    }
    // Clear redo stack on new action
    redoStack = [];
    updateButtons();
  }

  // ── Undo ────────────────────────────────────────────────
  function undo() {
    if (undoStack.length === 0) return;

    const action = undoStack.pop();
    redoStack.push(action);
    updateButtons();

    // Apply inverse locally
    _applyInverse(action);

    // Notify server
    if (typeof WS !== 'undefined') {
      WS.send({
        type: 'undo',
        payload: {},
        vector_clock: typeof CRDTClient !== 'undefined' ? CRDTClient.increment() : {},
      });
    }
  }

  // ── Redo ────────────────────────────────────────────────
  function redo() {
    if (redoStack.length === 0) return;

    const action = redoStack.pop();
    undoStack.push(action);
    updateButtons();

    // Re-apply action locally
    _applyAction(action);

    // Notify server
    if (typeof WS !== 'undefined') {
      WS.send({
        type: 'redo',
        payload: {},
        vector_clock: typeof CRDTClient !== 'undefined' ? CRDTClient.increment() : {},
      });
    }
  }

  // ── Apply Actions ───────────────────────────────────────
  function _applyInverse(action) {
    if (typeof Canvas === 'undefined') return;

    switch (action.action) {
      case 'add':
        // Inverse of add = delete
        Canvas.removeElement(action.element_id);
        break;
      case 'delete':
        // Inverse of delete = add back
        Canvas.addElement({
          element_id: action.element_id,
          type: action.type || 'freehand',
          data: action.data || {},
        });
        break;
      case 'update':
        // Inverse of update = restore previous data
        if (action.previousData) {
          Canvas.applyRemoteUpdate(action.element_id, action.previousData);
        }
        break;
    }
  }

  function _applyAction(action) {
    if (typeof Canvas === 'undefined') return;

    switch (action.action) {
      case 'add':
        Canvas.addElement({
          element_id: action.element_id,
          type: action.type || 'freehand',
          data: action.data || {},
        });
        break;
      case 'delete':
        Canvas.removeElement(action.element_id);
        break;
      case 'update':
        Canvas.applyRemoteUpdate(action.element_id, action.data);
        break;
    }
  }

  // ── Keyboard Bindings ───────────────────────────────────
  function initKeyBindings() {
    window.addEventListener('keydown', (e) => {
      // Don't trigger in input fields
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;

      if ((e.ctrlKey || e.metaKey) && e.key === 'z' && !e.shiftKey) {
        e.preventDefault();
        undo();
      } else if ((e.ctrlKey || e.metaKey) && (e.key === 'y' || (e.key === 'z' && e.shiftKey))) {
        e.preventDefault();
        redo();
      }
    });
  }

  // ── UI ──────────────────────────────────────────────────
  function updateButtons() {
    const undoBtn = document.getElementById('undo-btn');
    const redoBtn = document.getElementById('redo-btn');

    if (undoBtn) {
      undoBtn.disabled = undoStack.length === 0;
      undoBtn.classList.toggle('disabled', undoStack.length === 0);
    }
    if (redoBtn) {
      redoBtn.disabled = redoStack.length === 0;
      redoBtn.classList.toggle('disabled', redoStack.length === 0);
    }
  }

  // ── Reset ───────────────────────────────────────────────
  function clear() {
    undoStack = [];
    redoStack = [];
    updateButtons();
  }

  // ── Info ────────────────────────────────────────────────
  function getUndoCount() { return undoStack.length; }
  function getRedoCount() { return redoStack.length; }

  return {
    push,
    undo,
    redo,
    clear,
    initKeyBindings,
    getUndoCount,
    getRedoCount,
  };
})();
