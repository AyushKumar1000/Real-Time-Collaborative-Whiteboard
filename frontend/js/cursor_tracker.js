// ============================================================
// frontend/js/cursor_tracker.js
// Real-Time Collaboration Whiteboard — Remote Cursor Rendering
// ============================================================

const CursorTracker = (() => {
  // ── State ────────────────────────────────────────────────
  const remoteCursors = new Map(); // userId → { username, color, x, y, lastUpdate }
  let lastEmitTime = 0;
  const THROTTLE_MS = 33; // ~30 events/sec

  // Cursor expiry — hide cursors after 5s of no updates
  const CURSOR_EXPIRY_MS = 5000;

  // ── Emit Local Cursor Position ──────────────────────────
  function emitMove(x, y) {
    const now = Date.now();
    if (now - lastEmitTime < THROTTLE_MS) return;
    lastEmitTime = now;

    if (typeof WS !== 'undefined') {
      WS.send({
        type: 'cursor.move',
        payload: { x: Math.round(x * 100) / 100, y: Math.round(y * 100) / 100 },
      });
    }
  }

  // ── Update Remote Cursor ────────────────────────────────
  function updateRemoteCursor(userId, username, color, x, y) {
    remoteCursors.set(userId, {
      username: username || 'Guest',
      color: color || '#888888',
      x: x || 0,
      y: y || 0,
      lastUpdate: Date.now(),
    });
  }

  // ── Remove Remote Cursor ────────────────────────────────
  function removeRemoteCursor(userId) {
    remoteCursors.delete(userId);
  }

  // ── Render Remote Cursors ───────────────────────────────
  function renderCursors(ctx, transform) {
    const now = Date.now();

    for (const [userId, cursor] of remoteCursors) {
      // Skip expired cursors
      if (now - cursor.lastUpdate > CURSOR_EXPIRY_MS) {
        remoteCursors.delete(userId);
        continue;
      }

      // Calculate screen position
      const sx = cursor.x * transform.scale + transform.x;
      const sy = cursor.y * transform.scale + transform.y;

      // Fade out near expiry
      const age = now - cursor.lastUpdate;
      const alpha = age > CURSOR_EXPIRY_MS * 0.8
        ? 1 - (age - CURSOR_EXPIRY_MS * 0.8) / (CURSOR_EXPIRY_MS * 0.2)
        : 1;

      ctx.save();
      ctx.globalAlpha = Math.max(0, alpha);

      // Draw cursor arrow
      drawCursorArrow(ctx, sx, sy, cursor.color);

      // Draw name label
      drawCursorLabel(ctx, sx, sy, cursor.username, cursor.color);

      ctx.restore();
    }
  }

  function drawCursorArrow(ctx, x, y, color) {
    ctx.save();
    ctx.fillStyle = color;
    ctx.strokeStyle = '#000';
    ctx.lineWidth = 1;

    // Cursor arrow shape
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x, y + 18);
    ctx.lineTo(x + 5.5, y + 14);
    ctx.lineTo(x + 12, y + 22);
    ctx.lineTo(x + 15, y + 20);
    ctx.lineTo(x + 8.5, y + 12);
    ctx.lineTo(x + 14, y + 10);
    ctx.closePath();

    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  function drawCursorLabel(ctx, x, y, name, color) {
    ctx.save();

    const fontSize = 11;
    ctx.font = `600 ${fontSize}px Inter, sans-serif`;
    const textWidth = ctx.measureText(name).width;
    const padding = 6;
    const labelX = x + 16;
    const labelY = y + 4;
    const labelW = textWidth + padding * 2;
    const labelH = fontSize + padding * 2;
    const radius = 4;

    // Draw rounded background
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(labelX + radius, labelY);
    ctx.lineTo(labelX + labelW - radius, labelY);
    ctx.arcTo(labelX + labelW, labelY, labelX + labelW, labelY + radius, radius);
    ctx.lineTo(labelX + labelW, labelY + labelH - radius);
    ctx.arcTo(labelX + labelW, labelY + labelH, labelX + labelW - radius, labelY + labelH, radius);
    ctx.lineTo(labelX + radius, labelY + labelH);
    ctx.arcTo(labelX, labelY + labelH, labelX, labelY + labelH - radius, radius);
    ctx.lineTo(labelX, labelY + radius);
    ctx.arcTo(labelX, labelY, labelX + radius, labelY, radius);
    ctx.closePath();
    ctx.fill();

    // Draw text
    ctx.fillStyle = '#ffffff';
    ctx.textBaseline = 'top';
    ctx.fillText(name, labelX + padding, labelY + padding);

    ctx.restore();
  }

  // ── Get Active Cursor Count ─────────────────────────────
  function getActiveCursorCount() {
    const now = Date.now();
    let count = 0;
    for (const [, cursor] of remoteCursors) {
      if (now - cursor.lastUpdate < CURSOR_EXPIRY_MS) count++;
    }
    return count;
  }

  function clear() {
    remoteCursors.clear();
  }

  return {
    emitMove,
    updateRemoteCursor,
    removeRemoteCursor,
    renderCursors,
    getActiveCursorCount,
    clear,
  };
})();
