/**
 * ═══════════════════════════════════════════════════════
 * Agri-Bot Dashboard — UI Module (ui.js)
 * Status log, modals (scan result + settings),
 * toast notifications, and connection indicator.
 * ═══════════════════════════════════════════════════════
 */
(function () {
  'use strict';

  var MAX_LOG_ENTRIES = 150;
  var logCount = 0;

  window.UI = {
    els: {},

    init: function () {
      // Cache DOM references
      this.els = {
        connDot:          document.getElementById('conn-dot'),
        connText:         document.getElementById('conn-text'),
        statusLog:        document.getElementById('status-log'),
        clearLogBtn:      document.getElementById('clear-log-btn'),
        settingsBtn:      document.getElementById('settings-btn'),
        settingsModal:    document.getElementById('settings-modal'),
        closeSettingsBtn: document.getElementById('close-settings-btn'),
        saveSettingsBtn:  document.getElementById('save-settings-btn'),
        resetSettingsBtn: document.getElementById('reset-settings-btn'),
        piUrl:            document.getElementById('pi-url'),
        scanModal:        document.getElementById('scan-modal'),
        closeScanBtn:     document.getElementById('close-scan-btn'),
        scanLoading:      document.getElementById('scan-loading'),
        scanResult:       document.getElementById('scan-result'),
        diseaseName:      document.getElementById('disease-name'),
        accuracyFill:     document.getElementById('accuracy-fill'),
        accuracyVal:      document.getElementById('accuracy-val'),
        diseaseCause:     document.getElementById('disease-cause'),
        diseaseSol:       document.getElementById('disease-sol'),
        diseaseLink:      document.getElementById('disease-link'),
        toastContainer:   document.getElementById('toast-container'),
        arduinoStatus:    document.getElementById('arduino-status-dot'),
        cameraStatus:     document.getElementById('camera-status-dot'),
        modelStatus:      document.getElementById('model-status-dot')
      };

      this._bindEvents();

      // Pre-fill saved URL in settings
      var saved = localStorage.getItem('agribot-url');
      if (saved && this.els.piUrl) {
        this.els.piUrl.value = saved;
      }
    },

    /* ────────────────────────────────────────────────── */
    /*  Event bindings                                    */
    /* ────────────────────────────────────────────────── */
    _bindEvents: function () {
      var self = this;

      // Settings modal
      this.els.settingsBtn.addEventListener('click', function () { self.openSettings(); });
      this.els.closeSettingsBtn.addEventListener('click', function () { self.closeSettings(); });
      this.els.saveSettingsBtn.addEventListener('click', function () { self._saveSettings(); });
      this.els.resetSettingsBtn.addEventListener('click', function () { self._resetSettings(); });
      this.els.settingsModal.addEventListener('click', function (e) {
        if (e.target === self.els.settingsModal) self.closeSettings();
      });

      // Scan modal
      this.els.closeScanBtn.addEventListener('click', function () { self.closeScanModal(); });
      this.els.scanModal.addEventListener('click', function (e) {
        if (e.target === self.els.scanModal) self.closeScanModal();
      });

      // Clear log
      this.els.clearLogBtn.addEventListener('click', function () { self.clearLog(); });

      // Escape key closes any open modal
      document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
          self.closeSettings();
          self.closeScanModal();
        }
      });
    },

    /* ────────────────────────────────────────────────── */
    /*  Connection indicator                              */
    /* ────────────────────────────────────────────────── */
    setConnection: function (connected) {
      if (connected) {
        this.els.connDot.classList.add('connected');
        this.els.connText.textContent = 'Connected';
      } else {
        this.els.connDot.classList.remove('connected');
        this.els.connText.textContent = 'Disconnected';
      }
    },

    /* ────────────────────────────────────────────────── */
    /*  Status log                                        */
    /* ────────────────────────────────────────────────── */
    addLog: function (msg, type) {
      type = type || 'info';
      var now = new Date();
      var time = now.toTimeString().slice(0, 8);

      var entry = document.createElement('div');
      entry.className = 'log-entry log-entry--' + type;
      entry.innerHTML =
        '<span class="log-entry__time">' + time + '</span>' +
        '<span class="log-entry__msg">' + this._escapeHtml(msg) + '</span>';

      this.els.statusLog.appendChild(entry);
      this.els.statusLog.scrollTop = this.els.statusLog.scrollHeight;

      // Prune oldest entries to keep memory bounded
      logCount++;
      if (logCount > MAX_LOG_ENTRIES) {
        var first = this.els.statusLog.firstElementChild;
        if (first) this.els.statusLog.removeChild(first);
      }
    },

    clearLog: function () {
      this.els.statusLog.innerHTML = '';
      logCount = 0;
      this.addLog('Log cleared', 'info');
    },

    /* ────────────────────────────────────────────────── */
    /*  AI Scan modal                                     */
    /* ────────────────────────────────────────────────── */
    openScanModal: function () {
      var self = this;
      this.els.scanModal.classList.remove('hidden');
      this.els.scanLoading.classList.remove('hidden');
      this.els.scanResult.classList.add('hidden');

      fetch(AgriBot.baseUrl + '/predict')
        .then(function (r) { return r.json(); })
        .then(function (data) {
          self.els.scanLoading.classList.add('hidden');
          self.els.scanResult.classList.remove('hidden');

          self.els.diseaseName.textContent = data.name;
          self.els.accuracyVal.textContent  = data.accuracy;
          self.els.diseaseCause.textContent = data.cause;
          self.els.diseaseSol.textContent   = data.sol;
          self.els.diseaseLink.href = AgriBot.baseUrl + '/' + data.link;

          // Animate accuracy bar
          requestAnimationFrame(function () {
            self.els.accuracyFill.style.width = data.accuracy + '%';
          });

          if (data.action === 'Spray') {
            self.els.diseaseName.classList.add('diseased');
            self.els.accuracyFill.style.background =
              'linear-gradient(90deg, #ef4444, #f59e0b)';
            self.toast('⚠️ Disease detected! Spray triggered.', 'warning');
          } else {
            self.els.diseaseName.classList.remove('diseased');
            self.els.accuracyFill.style.background =
              'linear-gradient(90deg, #10b981, #06b6d4)';
          }
        })
        .catch(function () {
          self.els.scanLoading.classList.add('hidden');
          self.els.scanResult.classList.remove('hidden');
          self.els.diseaseName.textContent = 'Error — could not scan';
          self.els.diseaseName.classList.add('diseased');
          self.toast('AI Scan failed. Check connection.', 'error');
        });
    },

    closeScanModal: function () {
      this.els.scanModal.classList.add('hidden');
      // Reset accuracy bar for next open
      this.els.accuracyFill.style.width = '0%';
    },

    /* ────────────────────────────────────────────────── */
    /*  Settings modal                                    */
    /* ────────────────────────────────────────────────── */
    openSettings: function () {
      this.els.settingsModal.classList.remove('hidden');
      AgriBot.fetchStatus();
    },

    closeSettings: function () {
      this.els.settingsModal.classList.add('hidden');
    },

    _saveSettings: function () {
      var url = this.els.piUrl.value.trim();
      AgriBot.setUrl(url);
      this.closeSettings();
      this.toast('Settings saved — reconnecting...', 'success');
    },

    _resetSettings: function () {
      this.els.piUrl.value = '';
      AgriBot.setUrl('');
      this.closeSettings();
      this.toast('Reset to default origin.', 'success');
    },

    /* ────────────────────────────────────────────────── */
    /*  System status dots (settings modal)               */
    /* ────────────────────────────────────────────────── */
    updateSystemStatus: function (data) {
      this._setDot(this.els.arduinoStatus, data.arduino);
      this._setDot(this.els.cameraStatus,  data.camera);
      this._setDot(this.els.modelStatus,   data.model);
    },

    _setDot: function (el, online) {
      if (!el) return;
      el.className = 'status-item__dot ' + (online ? 'online' : 'offline');
    },

    /* ────────────────────────────────────────────────── */
    /*  Toast notifications                               */
    /* ────────────────────────────────────────────────── */
    toast: function (msg, type) {
      type = type || 'info';
      var el = document.createElement('div');
      el.className = 'toast toast--' + type;
      el.textContent = msg;
      this.els.toastContainer.appendChild(el);

      setTimeout(function () {
        el.classList.add('removing');
        setTimeout(function () { el.remove(); }, 300);
      }, 3500);
    },

    /* ────────────────────────────────────────────────── */
    /*  Helpers                                           */
    /* ────────────────────────────────────────────────── */
    _escapeHtml: function (str) {
      var div = document.createElement('div');
      div.textContent = str;
      return div.innerHTML;
    }
  };

})();
