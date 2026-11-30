/**
 * ═══════════════════════════════════════════════════════
 * Agri-Bot Dashboard — Camera Module (camera.js)
 * MJPEG feed management, fullscreen toggle, snapshot
 * download, and loading state.
 * ═══════════════════════════════════════════════════════
 */
(function () {
  'use strict';

  window.Camera = {
    els: {},

    init: function () {
      this.els = {
        feed:          document.getElementById('camera-feed'),
        viewport:      document.getElementById('camera-viewport'),
        loading:       document.getElementById('camera-loading'),
        badge:         document.getElementById('camera-badge'),
        snapshotBtn:   document.getElementById('snapshot-btn'),
        fullscreenBtn: document.getElementById('fullscreen-btn')
      };

      this.updateFeedSrc();
      this._bindEvents();
    },

    _bindEvents: function () {
      var self = this;

      // Hide loading overlay once the MJPEG stream starts rendering
      this.els.feed.addEventListener('load', function () {
        self.els.loading.classList.add('hidden');
        self.els.badge.textContent = '● LIVE';
        self.els.badge.classList.remove('offline');
      });

      // Show loading overlay if the stream breaks
      this.els.feed.addEventListener('error', function () {
        self.els.loading.classList.remove('hidden');
        self.els.badge.textContent = '● OFFLINE';
        self.els.badge.classList.add('offline');

        // Auto-retry after a few seconds
        setTimeout(function () { self.updateFeedSrc(); }, 4000);
      });

      this.els.snapshotBtn.addEventListener('click', function () {
        self.takeSnapshot();
      });

      this.els.fullscreenBtn.addEventListener('click', function () {
        self.toggleFullscreen();
      });
    },

    /**
     * Point the <img> at the backend's MJPEG endpoint.
     * Appending a cache-buster ensures the browser doesn't
     * serve a stale frame from cache on reconnect.
     */
    updateFeedSrc: function () {
      var src = AgriBot.baseUrl + '/video_feed?t=' + Date.now();
      this.els.feed.src = src;
      this.els.loading.classList.remove('hidden');
    },

    /**
     * Download a high-quality snapshot from the /snapshot
     * endpoint as a JPEG file.
     */
    takeSnapshot: function () {
      var url = AgriBot.baseUrl + '/snapshot';
      fetch(url)
        .then(function (r) {
          if (!r.ok) throw new Error('Snapshot failed');
          return r.blob();
        })
        .then(function (blob) {
          var a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          var ts = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
          a.download = 'agribot-snapshot-' + ts + '.jpg';
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(a.href);
          if (window.UI) {
            UI.toast('📸 Snapshot saved!', 'success');
            UI.addLog('Snapshot taken', 'success');
          }
        })
        .catch(function () {
          if (window.UI) {
            UI.toast('Failed to take snapshot', 'error');
          }
        });
    },

    /**
     * Toggle fullscreen on the camera viewport element.
     * Uses the Fullscreen API with vendor-prefixed fallbacks.
     */
    toggleFullscreen: function () {
      var vp = this.els.viewport;

      if (!document.fullscreenElement && !document.webkitFullscreenElement) {
        if (vp.requestFullscreen) {
          vp.requestFullscreen();
        } else if (vp.webkitRequestFullscreen) {
          vp.webkitRequestFullscreen();
        }
      } else {
        if (document.exitFullscreen) {
          document.exitFullscreen();
        } else if (document.webkitExitFullscreen) {
          document.webkitExitFullscreen();
        }
      }
    }
  };

})();
