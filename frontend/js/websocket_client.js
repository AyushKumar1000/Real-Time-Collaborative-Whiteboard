// ============================================================
// frontend/js/websocket_client.js
// Real-Time Collaboration Whiteboard — WebSocket Client
// ============================================================

const WS = (() => {
  // ── State ────────────────────────────────────────────────
  let socket = null;
  let roomId = null;
  let reconnectAttempts = 0;
  let reconnectTimer = null;
  let isConnected = false;
  let messageQueue = [];  // queue messages during reconnection

  const MAX_RECONNECT = 5;
  const BASE_DELAY = 1000;  // 1s base for exponential backoff

  // ── Connect ─────────────────────────────────────────────
  function connect(targetRoomId) {
    roomId = targetRoomId;
    reconnectAttempts = 0;
    _connect();
  }

  function _connect() {
    const token = Auth.getToken() || '';
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/${roomId}?token=${encodeURIComponent(token)}`;

    if (socket) {
      try { socket.close(); } catch (_) {}
    }

    socket = new WebSocket(wsUrl);

    socket.onopen = _handleOpen;
    socket.onmessage = _handleMessage;
    socket.onclose = _handleClose;
    socket.onerror = _handleError;
  }

  // ── Event Handlers ──────────────────────────────────────
  function _handleOpen() {
    console.log('[WS] Connected to room:', roomId);
    isConnected = true;
    reconnectAttempts = 0;
    updateConnectionStatus('connected');

    // Flush queued messages
    while (messageQueue.length > 0) {
      const msg = messageQueue.shift();
      _sendRaw(msg);
    }
  }

  function _handleMessage(event) {
    try {
      const data = JSON.parse(event.data);
      _routeMessage(data);
    } catch (e) {
      console.error('[WS] Failed to parse message:', e);
    }
  }

  function _handleClose(event) {
    console.log('[WS] Disconnected:', event.code, event.reason);
    isConnected = false;
    updateConnectionStatus('disconnected');

    // Attempt reconnection with exponential backoff
    if (reconnectAttempts < MAX_RECONNECT) {
      const delay = BASE_DELAY * Math.pow(2, reconnectAttempts);
      reconnectAttempts++;
      updateConnectionStatus('reconnecting');
      console.log(`[WS] Reconnecting in ${delay}ms (attempt ${reconnectAttempts}/${MAX_RECONNECT})...`);
      reconnectTimer = setTimeout(_connect, delay);
    } else {
      console.error('[WS] Max reconnection attempts reached.');
      updateConnectionStatus('failed');
      showToast('Connection lost. Please refresh the page.', 'error');
    }
  }

  function _handleError(error) {
    console.error('[WS] Error:', error);
  }

  // ── Message Router ──────────────────────────────────────
  function _routeMessage(data) {
    const type = data.type || '';
    const payload = data.payload || {};
    const vectorClock = data.vector_clock || {};

    switch (type) {
      case 'canvas.sync':
        // Full canvas state received on join
        if (typeof Canvas !== 'undefined') {
          Canvas.syncState(payload.elements || []);
        }
        if (typeof CRDTClient !== 'undefined' && vectorClock) {
          CRDTClient.merge(vectorClock);
        }
        break;

      case 'draw.add':
        if (typeof Canvas !== 'undefined') {
          Canvas.applyRemoteAdd({
            element_id: payload.element_id,
            type: payload.type,
            data: payload.data,
          });
        }
        if (typeof CRDTClient !== 'undefined' && vectorClock) {
          CRDTClient.merge(vectorClock);
        }
        break;

      case 'draw.update':
        if (typeof Canvas !== 'undefined') {
          Canvas.applyRemoteUpdate(payload.element_id, payload.data);
        }
        if (typeof CRDTClient !== 'undefined' && vectorClock) {
          CRDTClient.merge(vectorClock);
        }
        break;

      case 'draw.delete':
        if (typeof Canvas !== 'undefined') {
          Canvas.applyRemoteDelete(payload.element_id);
        }
        if (typeof CRDTClient !== 'undefined' && vectorClock) {
          CRDTClient.merge(vectorClock);
        }
        break;

      case 'draw.clear':
        if (typeof Canvas !== 'undefined') {
          Canvas.applyRemoteClear();
        }
        break;

      case 'cursor.move':
        if (typeof CursorTracker !== 'undefined') {
          CursorTracker.updateRemoteCursor(
            payload.user_id,
            payload.username,
            payload.color,
            payload.x,
            payload.y
          );
        }
        break;

      case 'user.join':
        addUserToSidebar(payload);
        showToast(`${payload.username || 'Someone'} joined the room`, 'info');
        break;

      case 'user.leave':
        removeUserFromSidebar(payload.user_id);
        if (typeof CursorTracker !== 'undefined') {
          CursorTracker.removeRemoteCursor(payload.user_id);
        }
        showToast(`${payload.username || 'Someone'} left the room`, 'info');
        break;

      case 'undo':
      case 'redo':
        // Remote undo/redo — re-sync canvas state
        if (payload.inverse_event) {
          _applyUndoRedo(payload.inverse_event);
        }
        break;

      case 'room.users':
        // Full user list update
        updateUserList(payload.users || []);
        break;

      default:
        console.log('[WS] Unknown message type:', type, data);
    }
  }

  function _applyUndoRedo(event) {
    const op = event.operation;
    const elementId = event.element_id;
    const eventData = event.payload || {};

    if (typeof Canvas === 'undefined') return;

    switch (op) {
      case 'add':
        Canvas.applyRemoteAdd({
          element_id: elementId,
          type: eventData.type || 'freehand',
          data: eventData.data || {},
        });
        break;
      case 'delete':
        Canvas.applyRemoteDelete(elementId);
        break;
      case 'update':
        Canvas.applyRemoteUpdate(elementId, eventData.data || {});
        break;
    }
  }

  // ── Send ────────────────────────────────────────────────
  function send(data) {
    if (isConnected && socket && socket.readyState === WebSocket.OPEN) {
      _sendRaw(data);
    } else {
      // Queue during disconnect
      messageQueue.push(data);
    }
  }

  function _sendRaw(data) {
    try {
      socket.send(JSON.stringify(data));
    } catch (e) {
      console.error('[WS] Send error:', e);
      messageQueue.push(data);
    }
  }

  // ── Disconnect ──────────────────────────────────────────
  function disconnect() {
    if (reconnectTimer) clearTimeout(reconnectTimer);
    reconnectAttempts = MAX_RECONNECT; // prevent reconnect
    if (socket) {
      try { socket.close(1000, 'User left'); } catch (_) {}
      socket = null;
    }
    isConnected = false;
  }

  // ── UI Helpers ──────────────────────────────────────────
  function updateConnectionStatus(status) {
    const indicator = document.getElementById('connection-status');
    if (!indicator) return;

    indicator.className = 'connection-status';
    switch (status) {
      case 'connected':
        indicator.classList.add('connected');
        indicator.title = 'Connected';
        break;
      case 'disconnected':
        indicator.classList.add('disconnected');
        indicator.title = 'Disconnected';
        break;
      case 'reconnecting':
        indicator.classList.add('reconnecting');
        indicator.title = 'Reconnecting...';
        break;
      case 'failed':
        indicator.classList.add('failed');
        indicator.title = 'Connection failed';
        break;
    }
  }

  function addUserToSidebar(user) {
    const list = document.getElementById('users-list');
    if (!list) return;

    // Check if already exists
    if (document.getElementById(`user-${user.user_id}`)) return;

    const li = document.createElement('li');
    li.className = 'user-item';
    li.id = `user-${user.user_id}`;
    li.innerHTML = `
      <span class="user-dot" style="background-color: ${user.color || user.avatar_color || '#888'}"></span>
      <span class="user-name">${user.username || 'Guest'}</span>
    `;
    list.appendChild(li);
  }

  function removeUserFromSidebar(userId) {
    const el = document.getElementById(`user-${userId}`);
    if (el) el.remove();
  }

  function updateUserList(users) {
    const list = document.getElementById('users-list');
    if (!list) return;
    list.innerHTML = '';
    users.forEach((u) => addUserToSidebar(u));
  }

  function showToast(message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
      if (toast.parentElement) toast.remove();
    }, 3000);
  }

  return {
    connect,
    disconnect,
    send,
    showToast,
    get isConnected() { return isConnected; },
  };
})();
