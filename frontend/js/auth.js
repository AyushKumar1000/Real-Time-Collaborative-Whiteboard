// ============================================================
// frontend/js/auth.js
// Real-Time Collaboration Whiteboard — Auth & Session Management
// ============================================================

const Auth = (() => {
  const TOKEN_KEY = 'wb_token';
  const USER_KEY = 'wb_user';

  /**
   * Store auth credentials in localStorage.
   */
  function saveSession(token, user) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  /**
   * Clear stored auth credentials.
   */
  function clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }

  /**
   * Get the current token.
   */
  function getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  /**
   * Get the current user object.
   */
  function getUser() {
    const raw = localStorage.getItem(USER_KEY);
    if (raw) {
      try {
        return JSON.parse(raw);
      } catch {
        return null;
      }
    }
    return null;
  }

  /**
   * Check if user is authenticated.
   */
  function isAuthenticated() {
    return !!getToken();
  }

  /**
   * Handle login form submission.
   */
  async function handleLogin(username, password) {
    const data = await API.login(username, password);
    saveSession(data.access_token, data.user);
    return data.user;
  }

  /**
   * Handle registration form submission.
   */
  async function handleRegister(username, email, password) {
    const data = await API.register(username, email, password);
    saveSession(data.access_token, data.user);
    return data.user;
  }

  /**
   * Handle guest login.
   */
  async function handleGuestLogin() {
    const data = await API.guestLogin();
    saveSession(data.access_token, data.user);
    return data.user;
  }

  /**
   * Logout and redirect to home.
   */
  function logout() {
    clearSession();
    window.location.href = '/static/index.html';
  }

  /**
   * Initialize auth forms on the index page.
   */
  function initAuthForms() {
    // ── Tab switching ─────────────────────────────────────
    const loginTab = document.getElementById('login-tab');
    const registerTab = document.getElementById('register-tab');
    const loginForm = document.getElementById('login-form');
    const registerForm = document.getElementById('register-form');

    if (loginTab && registerTab) {
      loginTab.addEventListener('click', () => {
        loginTab.classList.add('active');
        registerTab.classList.remove('active');
        loginForm.classList.remove('hidden');
        registerForm.classList.add('hidden');
        clearError();
      });

      registerTab.addEventListener('click', () => {
        registerTab.classList.add('active');
        loginTab.classList.remove('active');
        registerForm.classList.remove('hidden');
        loginForm.classList.add('hidden');
        clearError();
      });
    }

    // ── Login form ────────────────────────────────────────
    if (loginForm) {
      loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('login-username').value.trim();
        const password = document.getElementById('login-password').value;

        if (!username || !password) {
          showError('Please fill in all fields');
          return;
        }

        try {
          setLoading(true);
          await handleLogin(username, password);
          showDashboard();
        } catch (err) {
          showError(err.message);
        } finally {
          setLoading(false);
        }
      });
    }

    // ── Register form ─────────────────────────────────────
    if (registerForm) {
      registerForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('register-username').value.trim();
        const email = document.getElementById('register-email').value.trim();
        const password = document.getElementById('register-password').value;

        if (!username || !email || !password) {
          showError('Please fill in all fields');
          return;
        }

        if (password.length < 6) {
          showError('Password must be at least 6 characters');
          return;
        }

        try {
          setLoading(true);
          await handleRegister(username, email, password);
          showDashboard();
        } catch (err) {
          showError(err.message);
        } finally {
          setLoading(false);
        }
      });
    }

    // ── Guest button ──────────────────────────────────────
    const guestBtn = document.getElementById('guest-btn');
    if (guestBtn) {
      guestBtn.addEventListener('click', async () => {
        try {
          setLoading(true);
          await handleGuestLogin();
          showDashboard();
        } catch (err) {
          showError(err.message);
        } finally {
          setLoading(false);
        }
      });
    }
  }

  function showError(message) {
    const errorEl = document.getElementById('auth-error');
    if (errorEl) {
      errorEl.textContent = message;
      errorEl.classList.remove('hidden');
    }
  }

  function clearError() {
    const errorEl = document.getElementById('auth-error');
    if (errorEl) {
      errorEl.textContent = '';
      errorEl.classList.add('hidden');
    }
  }

  function setLoading(loading) {
    const buttons = document.querySelectorAll('.auth-form .btn-primary');
    buttons.forEach((btn) => {
      btn.disabled = loading;
      if (loading) {
        btn.dataset.originalText = btn.textContent;
        btn.innerHTML = '<span class="loading-spinner"></span>';
      } else if (btn.dataset.originalText) {
        btn.textContent = btn.dataset.originalText;
      }
    });
  }

  function showDashboard() {
    const authSection = document.getElementById('auth-section');
    const dashboardSection = document.getElementById('dashboard-section');
    if (authSection) authSection.classList.add('hidden');
    if (dashboardSection) {
      dashboardSection.classList.remove('hidden');
      if (typeof Dashboard !== 'undefined') {
        Dashboard.init();
      }
    }
  }

  return {
    getToken,
    getUser,
    isAuthenticated,
    handleLogin,
    handleRegister,
    handleGuestLogin,
    logout,
    initAuthForms,
    showDashboard,
    saveSession,
  };
})();
