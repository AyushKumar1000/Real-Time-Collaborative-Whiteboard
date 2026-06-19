// ============================================================
// frontend/js/api.js
// Real-Time Collaboration Whiteboard — REST API Fetch Wrappers
// ============================================================

const API = (() => {
  const BASE_URL = '/api/v1';

  /**
   * Get the stored JWT token from localStorage.
   * @returns {string|null}
   */
  function getToken() {
    return localStorage.getItem('wb_token');
  }

  /**
   * Build request headers with optional JWT authorization.
   * @param {boolean} includeAuth - Whether to include the Authorization header.
   * @returns {Headers}
   */
  function buildHeaders(includeAuth = true) {
    const headers = new Headers();
    headers.set('Content-Type', 'application/json');
    if (includeAuth) {
      const token = getToken();
      if (token) {
        headers.set('Authorization', `Bearer ${token}`);
      }
    }
    return headers;
  }

  /**
   * Perform a fetch request with error handling.
   * @param {string} endpoint - API endpoint (relative to BASE_URL).
   * @param {Object} options - Fetch options.
   * @returns {Promise<any>}
   */
  async function request(endpoint, options = {}) {
    const url = `${BASE_URL}${endpoint}`;
    const config = {
      headers: buildHeaders(options.auth !== false),
      ...options,
    };

    // Remove custom properties not part of fetch API
    delete config.auth;

    try {
      const response = await fetch(url, config);

      if (response.status === 204) {
        return null;
      }

      const contentType = response.headers.get('Content-Type') || '';

      if (!response.ok) {
        let errorDetail = `HTTP ${response.status}`;
        if (contentType.includes('application/json')) {
          const errorData = await response.json();
          errorDetail = errorData.detail || errorDetail;
        }
        throw new Error(errorDetail);
      }

      if (contentType.includes('application/json')) {
        return await response.json();
      }

      if (contentType.includes('image/')) {
        return await response.blob();
      }

      return await response.text();
    } catch (error) {
      console.error(`API Error [${options.method || 'GET'} ${endpoint}]:`, error.message);
      throw error;
    }
  }

  // ── Auth Endpoints ────────────────────────────────────────

  async function register(username, email, password) {
    return request('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, email, password }),
      auth: false,
    });
  }

  async function login(username, password) {
    return request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
      auth: false,
    });
  }

  async function guestLogin() {
    return request('/auth/guest', {
      method: 'POST',
      auth: false,
    });
  }

  async function getMe() {
    return request('/auth/me');
  }

  // ── Room Endpoints ────────────────────────────────────────

  async function createRoom(name, isPublic = true) {
    return request('/rooms', {
      method: 'POST',
      body: JSON.stringify({ name, is_public: isPublic }),
    });
  }

  async function listRooms() {
    return request('/rooms');
  }

  async function getRoom(roomId) {
    return request(`/rooms/${roomId}`);
  }

  async function updateRoom(roomId, data) {
    return request(`/rooms/${roomId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async function deleteRoom(roomId) {
    return request(`/rooms/${roomId}`, {
      method: 'DELETE',
    });
  }

  async function joinRoom(roomId) {
    return request(`/rooms/${roomId}/join`, {
      method: 'POST',
    });
  }

  // ── Canvas Endpoints ──────────────────────────────────────

  async function getCanvasState(roomId) {
    return request(`/canvas/${roomId}`);
  }

  async function submitSnapshot(roomId, elements) {
    return request(`/canvas/${roomId}/snapshot`, {
      method: 'POST',
      body: JSON.stringify({ elements }),
    });
  }

  // ── Export Endpoints ──────────────────────────────────────

  async function exportJSON(roomId) {
    return request(`/export/${roomId}?format=json`);
  }

  async function exportPNG(roomId) {
    return request(`/export/${roomId}?format=png`);
  }

  return {
    getToken,
    register,
    login,
    guestLogin,
    getMe,
    createRoom,
    listRooms,
    getRoom,
    updateRoom,
    deleteRoom,
    joinRoom,
    getCanvasState,
    submitSnapshot,
    exportJSON,
    exportPNG,
  };
})();
