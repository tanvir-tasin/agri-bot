/**
 * ═══════════════════════════════════════════════════════
 * Agri-Bot Dashboard — Main Application Module (app.js)
 * Handles SocketIO connection lifecycle, settings
 * persistence, and bootstraps all sub-modules.
 * ═══════════════════════════════════════════════════════
 */
(function () {
  'use strict';

  window.AgriBot = {
    socket: null,
    connected: false,
    baseUrl: window.location.origin,

    /**
     * Bootstrap the entire application.
     * Called once when the DOM is ready.
     */
    init: function () {
      // Restore saved backend URL from localStorage
      var saved = localStorage.getItem('agribot-url');
      if (saved) {
        this.baseUrl = saved;
      }

      // Connect SocketIO
      this.connect();

      // Initialize sub-modules (defined in their own files)
      if (window.UI)       UI.init();
      if (window.Camera)   Camera.init();
      if (window.Controls) Controls.init();

      // Pull initial system status
      this.fetchStatus();
    },

    /**
     * Establish (or re-establish) the Socket.IO connection.
     */
    connect: function () {
      // Tear down any existing connection
      if (this.socket) {
        this.socket.disconnect();
      }

      this.socket = io(this.baseUrl, {
        reconnection: true,
        reconnectionDelay: 1000,
        reconnectionDelayMax: 5000,
        reconnectionAttempts: Infinity,
        transports: ['websocket', 'polling']
      });

      var self = this;

      this.socket.on('connect', function () {
        self.connected = true;
        if (window.UI) {
          UI.setConnection(true);
          UI.addLog('Connected to Agri-Bot ✅', 'success');
        }
        self.fetchStatus();
      });

      this.socket.on('disconnect', function (reason) {
        self.connected = false;
        if (window.UI) {
          UI.setConnection(false);
          UI.addLog('Disconnected: ' + reason, 'error');
        }
      });

      this.socket.on('connect_error', function () {
        self.connected = false;
        if (window.UI) {
          UI.setConnection(false);
        }
      });

      // Backend pushes status text updates on this event
      this.socket.on('status_msg', function (msg) {
        if (window.UI) {
          UI.addLog(msg, 'info');
        }
      });

      // Backend syncs slider positions (during playback, harvest, reset)
      this.socket.on('update_ui', function (data) {
        if (window.Controls) {
          Controls.syncSlider(data.id, data.val);
        }
      });
    },

    /**
     * Send a car movement command via HTTP GET.
     * Uses fire-and-forget — no need to await response.
     */
    sendCar: function (cmd) {
      fetch(this.baseUrl + '/command?cmd=' + encodeURIComponent(cmd))
        .catch(function () { /* silent — network may be flaky */ });
    },

    /**
     * Fetch hardware status from the backend.
     */
    fetchStatus: function () {
      fetch(this.baseUrl + '/status')
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (window.UI) UI.updateSystemStatus(data);
        })
        .catch(function () { /* backend might not support /status yet */ });
    },

    /**
     * Update the backend URL and reconnect.
     * Pass empty string or null to reset to page origin.
     */
    setUrl: function (url) {
      if (url) {
        this.baseUrl = url;
        localStorage.setItem('agribot-url', url);
      } else {
        this.baseUrl = window.location.origin;
        localStorage.removeItem('agribot-url');
      }
      this.connect();
      if (window.Camera) Camera.updateFeedSrc();
    }
  };

  // ── Boot ──
  document.addEventListener('DOMContentLoaded', function () {
    AgriBot.init();
  });

})();
