/**
 * ═══════════════════════════════════════════════════════
 * Agri-Bot Dashboard — Controls Module (controls.js)
 * D-pad (hold-to-move with auto-stop), arm sliders,
 * record/playback, harvest, sensor, pump, E-STOP,
 * and keyboard shortcuts.
 * ═══════════════════════════════════════════════════════
 */
(function () {
  'use strict';

  var recording = false;
  var activeDpadBtn = null;   // Track which dpad button is held
  var activeKeys = {};        // Track held keyboard keys

  window.Controls = {
    init: function () {
      this._bindDpad();
      this._bindSliders();
      this._bindRecPanel();
      this._bindFeatures();
      this._bindEstop();
      this._bindKeyboard();
    },

    /* ══════════════════════════════════════════════════ */
    /*  D-PAD — hold-to-move, auto-stop on release       */
    /* ══════════════════════════════════════════════════ */
    _bindDpad: function () {
      var modeManual = document.getElementById('mode-manual');
      var modeAuto   = document.getElementById('mode-auto');

      // Mode toggle
      modeManual.addEventListener('click', function () {
        modeManual.classList.add('active');
        modeAuto.classList.remove('active');
        AgriBot.sendCar('M');
        if (window.UI) UI.addLog('Mode: Manual', 'info');
      });

      modeAuto.addEventListener('click', function () {
        modeAuto.classList.add('active');
        modeManual.classList.remove('active');
        AgriBot.sendCar('U');
        if (window.UI) UI.addLog('Mode: Auto', 'info');
      });

      // D-pad directional buttons
      var dpadBtns = document.querySelectorAll('.dpad__btn');

      var startPress = function (btn, cmd, e) {
        if (e) e.preventDefault();
        // Deactivate any previously held button
        if (activeDpadBtn && activeDpadBtn !== btn) {
          activeDpadBtn.classList.remove('pressed');
        }
        activeDpadBtn = (cmd !== 'x') ? btn : null;
        btn.classList.add('pressed');
        AgriBot.sendCar(cmd);
      };

      var endPress = function (btn, cmd, e) {
        if (e) e.preventDefault();
        btn.classList.remove('pressed');
        // Auto-stop when a direction button is released
        if (cmd !== 'x' && activeDpadBtn === btn) {
          AgriBot.sendCar('x');
          activeDpadBtn = null;
        }
      };

      dpadBtns.forEach(function (btn) {
        var cmd = btn.dataset.cmd;

        // Touch events (mobile)
        btn.addEventListener('touchstart', function (e) {
          startPress(btn, cmd, e);
        }, { passive: false });

        btn.addEventListener('touchend', function (e) {
          endPress(btn, cmd, e);
        }, { passive: false });

        btn.addEventListener('touchcancel', function (e) {
          endPress(btn, cmd, e);
        }, { passive: false });

        // Mouse events (desktop)
        btn.addEventListener('mousedown', function (e) {
          startPress(btn, cmd, e);
        });
      });

      // Global mouseup catches drag-off-button releases
      document.addEventListener('mouseup', function () {
        if (activeDpadBtn) {
          activeDpadBtn.classList.remove('pressed');
          AgriBot.sendCar('x');
          activeDpadBtn = null;
        }
      });
    },

    /* ══════════════════════════════════════════════════ */
    /*  ARM SLIDERS                                      */
    /* ══════════════════════════════════════════════════ */
    _bindSliders: function () {
      var sliderIds = ['Gripper', 'Elbow', 'Shoulder', 'Base'];

      sliderIds.forEach(function (id) {
        var slider  = document.getElementById(id);
        var display = document.getElementById('v_' + id);
        if (!slider || !display) return;

        slider.addEventListener('input', function () {
          display.textContent = slider.value;
          if (AgriBot.socket) {
            AgriBot.socket.emit('move', { id: id, val: slider.value });
          }
        });
      });

      // Home / Reset
      document.getElementById('home-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('go_home');
          if (window.UI) UI.addLog('Resetting arm...', 'info');
        }
      });
    },

    /**
     * Called by app.js when the backend pushes an 'update_ui' event
     * to sync slider positions during playback / harvest / reset.
     */
    syncSlider: function (id, val) {
      var slider  = document.getElementById(id);
      var display = document.getElementById('v_' + id);
      if (slider)  slider.value = val;
      if (display) display.textContent = val;
    },

    /* ══════════════════════════════════════════════════ */
    /*  RECORD / PLAYBACK                                */
    /* ══════════════════════════════════════════════════ */
    _bindRecPanel: function () {
      var recBtn = document.getElementById('rec-btn');

      recBtn.addEventListener('click', function () {
        recording = !recording;
        if (recording) {
          recBtn.textContent = '■ STOP';
          recBtn.classList.add('recording');
          if (AgriBot.socket) AgriBot.socket.emit('rec_ctrl', 'start');
        } else {
          recBtn.textContent = '● REC';
          recBtn.classList.remove('recording');
          if (AgriBot.socket) AgriBot.socket.emit('rec_ctrl', 'stop');
        }
      });

      document.getElementById('play-once-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('play_ctrl', 'once');
          if (window.UI) UI.addLog('Playing once...', 'info');
        }
      });

      document.getElementById('play-loop-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('play_ctrl', 'loop');
          if (window.UI) UI.addLog('Looping playback...', 'info');
        }
      });

      document.getElementById('stop-play-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('play_ctrl', 'stop');
          if (window.UI) UI.addLog('Stopped playback', 'warning');
        }
      });
    },

    /* ══════════════════════════════════════════════════ */
    /*  SMART FEATURES                                   */
    /* ══════════════════════════════════════════════════ */
    _bindFeatures: function () {
      // AI Disease Scan
      document.getElementById('scan-btn').addEventListener('click', function () {
        if (window.UI) {
          UI.openScanModal();
          UI.addLog('AI Disease Scan started...', 'info');
        }
      });

      // Soil Sensor
      document.getElementById('soil-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('check_sensor');
          if (window.UI) {
            UI.addLog('Checking soil sensor...', 'info');
            UI.toast('🔍 Soil check sent', 'info');
          }
        }
      });

      // Pump ON
      document.getElementById('pump-on-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('move', { id: 'Pump', val: 1 });
          if (window.UI) UI.addLog('Pump ON 💧', 'success');
        }
      });

      // Pump OFF
      document.getElementById('pump-off-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('move', { id: 'Pump', val: 0 });
          if (window.UI) UI.addLog('Pump OFF', 'warning');
        }
      });

      // Harvest RED
      document.getElementById('harvest-red-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('harvest_request', 'RED');
          if (window.UI) UI.addLog('Harvest RED initiated 🔴', 'info');
        }
      });

      // Harvest GREEN
      document.getElementById('harvest-green-btn').addEventListener('click', function () {
        if (AgriBot.socket) {
          AgriBot.socket.emit('harvest_request', 'GREEN');
          if (window.UI) UI.addLog('Harvest GREEN initiated 🟢', 'info');
        }
      });
    },

    /* ══════════════════════════════════════════════════ */
    /*  EMERGENCY STOP                                   */
    /* ══════════════════════════════════════════════════ */
    _bindEstop: function () {
      document.getElementById('estop-btn').addEventListener('click', function () {
        // Fire via BOTH HTTP and Socket for maximum reliability
        fetch(AgriBot.baseUrl + '/estop').catch(function () {});

        if (AgriBot.socket) {
          AgriBot.socket.emit('estop');
        }

        if (window.UI) {
          UI.addLog('🛑 EMERGENCY STOP ACTIVATED', 'error');
          UI.toast('🛑 EMERGENCY STOP', 'error');
        }
      });
    },

    /* ══════════════════════════════════════════════════ */
    /*  KEYBOARD SHORTCUTS                               */
    /*  Arrow keys / WASD / Numpad → car movement        */
    /*  Hold-to-move: keydown sends, keyup stops          */
    /* ══════════════════════════════════════════════════ */
    _bindKeyboard: function () {
      var keyToCmd = {
        'ArrowUp': 'w', 'w': 'w', '8': 'w',
        'ArrowDown': 's', 's': 's', '2': 's',
        'ArrowLeft': 'a', 'a': 'a', '4': 'a',
        'ArrowRight': 'd', 'd': 'd', '6': 'd',
        'x': 'x', '5': 'x', ' ': 'x'
      };

      var directionCmds = { 'w': 1, 's': 1, 'a': 1, 'd': 1 };

      document.addEventListener('keydown', function (e) {
        // Skip when typing in form inputs
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
        if (e.repeat) return;  // Ignore auto-repeat

        var cmd = keyToCmd[e.key];
        if (!cmd) return;

        e.preventDefault();
        activeKeys[e.key] = cmd;
        AgriBot.sendCar(cmd);

        // Visual feedback on matching D-pad button
        var btn = document.querySelector('.dpad__btn[data-cmd="' + cmd + '"]');
        if (btn) btn.classList.add('pressed');
      });

      document.addEventListener('keyup', function (e) {
        var cmd = activeKeys[e.key];
        if (!cmd) return;
        delete activeKeys[e.key];

        // Auto-stop when a direction key is released
        if (directionCmds[cmd]) {
          AgriBot.sendCar('x');
        }

        // Remove visual feedback
        var btn = document.querySelector('.dpad__btn[data-cmd="' + cmd + '"]');
        if (btn) btn.classList.remove('pressed');
      });
    }
  };

})();
