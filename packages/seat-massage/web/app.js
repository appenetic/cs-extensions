(function () {
  'use strict';
  // The massage app's page: it shows the service's state, read every second
  // while the page is visible, and sends what is tapped. Nothing runs while
  // the window is closed.
  var T = {
    de: {
      title: 'Massage', mode: 'Modus', wave: 'Welle', roll: 'Rollen', knead: 'Kneten',
      strength: 'Stärke', speed: 'Tempo', start: 'Start', stop: 'Stopp', back: 'Wird zurückgestellt …',
      strengths: ['Leicht', 'Mittel', 'Fest'], speeds: ['Langsam', 'Mittel', 'Schnell'],
      foot: 'Lordose des Fahrersitzes · höchstens 15 Minuten',
      ready: 'Bereit', running: 'Läuft', restoring: 'Lordose wird zurückgestellt', unsupported: 'Keine verstellbare Lordose',
      offline: 'Keine Verbindung zum Dienst',
      notes: {
        done: 'Fertig. Die Lordose ist wieder wie vorher.',
        stopped: 'Gestoppt. Die Lordose ist wieder wie vorher.',
        notback: 'Die Lordose kam nicht ganz zurück. Bitte mit dem Lordosenschalter am Sitz nachstellen.',
        noanswer: 'Die Lordose reagiert gerade nicht. Vielleicht lässt das Auto sie während der Fahrt nicht verstellen.',
        nolumbar: 'Das Auto meldet keine Lordose am Fahrersitz.',
        failed: 'Die Lordose ließ sich nicht ansteuern. Bitte noch einmal versuchen.',
        shutdown: 'Der Dienst wurde beendet.',
        stuck: 'Die Lordose blieb nicht im Bereich, deshalb früher beendet. Sie ist wieder wie vorher.',
        adjusting: 'Gestoppt: Der Sitz wird verstellt.',
        profile: 'Gestoppt: Ein Fahrerprofil stellt den Sitz ein.',
        left: 'Gestoppt: Niemand mehr auf dem Fahrersitz.'
      }
    },
    en: {
      title: 'Massage', mode: 'Mode', wave: 'Wave', roll: 'Roll', knead: 'Knead',
      strength: 'Strength', speed: 'Speed', start: 'Start', stop: 'Stop', back: 'Putting back …',
      strengths: ['Light', 'Medium', 'Firm'], speeds: ['Slow', 'Medium', 'Fast'],
      foot: 'Driver seat lumbar · 15 minutes at most',
      ready: 'Ready', running: 'Running', restoring: 'Putting the lumbar back', unsupported: 'No adjustable lumbar',
      offline: 'No connection to the service',
      notes: {
        done: 'Done. The lumbar is back where it was.',
        stopped: 'Stopped. The lumbar is back where it was.',
        notback: 'The lumbar did not get all the way back. Please adjust it with the lumbar switch on the seat.',
        noanswer: 'The lumbar does not respond right now. The car may not allow it while driving.',
        nolumbar: 'The car reports no lumbar on the driver seat.',
        failed: 'The lumbar could not be driven. Please try again.',
        shutdown: 'The service stopped.',
        stuck: 'The lumbar would not stay in range, so the massage ended early. It is back where it was.',
        adjusting: 'Stopped: the seat is being adjusted.',
        profile: 'Stopped: a driver profile is moving the seat.',
        left: 'Stopped: nobody is in the driver seat anymore.'
      }
    }
  };
  var body = document.body;
  var state = null;
  var lang = 'de';
  var busy = false;
  var timer = null;

  function $(id) { return document.getElementById(id); }
  function all(sel) { return [].slice.call(document.querySelectorAll(sel)); }

  function words() { return T[lang] || T.de; }

  function translate() {
    var w = words();
    document.documentElement.lang = lang;
    all('[data-t]').forEach(function (el) {
      var k = el.getAttribute('data-t');
      if (typeof w[k] === 'string') el.textContent = w[k];
    });
  }

  function clock(s) {
    var m = Math.floor(s / 60), r = s % 60;
    return m + ':' + (r < 10 ? '0' : '') + r;
  }

  function render() {
    var w = words();
    if (!state) {
      $('status').textContent = w.offline;
      return;
    }
    if (state.lang && state.lang !== lang) {
      lang = state.lang;
      translate();
    }
    w = words();
    var c = state.choice || { mode: 0, strength: 1, speed: 1 };
    body.setAttribute('data-phase', state.phase);
    body.setAttribute('data-mode', String(c.mode));
    body.setAttribute('data-move', state.move || '');
    all('.tile').forEach(function (b) { b.setAttribute('aria-checked', String(+b.getAttribute('data-mode') === c.mode)); });
    all('[data-strength]').forEach(function (b) { b.setAttribute('aria-checked', String(+b.getAttribute('data-strength') === c.strength)); });
    all('[data-speed]').forEach(function (b) { b.setAttribute('aria-checked', String(+b.getAttribute('data-speed') === c.speed)); });
    $('strength-name').textContent = w.strengths[c.strength];
    $('speed-name').textContent = w.speeds[c.speed];
    var go = $('go');
    var status = $('status');
    if (!state.supported) {
      status.textContent = w.unsupported;
      go.textContent = w.start;
      go.disabled = true;
    } else if (state.phase === 'running') {
      status.textContent = w.running;
      go.textContent = w.stop;
      go.disabled = false;
    } else if (state.phase === 'restoring') {
      status.textContent = w.restoring;
      go.textContent = w.back;
      go.disabled = true;
    } else {
      status.textContent = w.ready;
      go.textContent = w.start;
      go.disabled = false;
    }
    $('timer').textContent = state.phase === 'running' ? clock(state.remaining) : '';
    var note = $('note');
    var text = state.phase === 'idle' && state.note ? (w.notes[state.note] || '') : '';
    note.textContent = text;
    note.className = 'note' + (/^(notback|noanswer|failed|nolumbar)$/.test(state.note || '') ? ' warn' : '');
    $('version').textContent = state.version || '';
  }

  function send(path, data) {
    busy = true;
    return fetch(path, {
      method: 'POST', cache: 'no-store',
      headers: { 'X-Massage': '1', 'Content-Type': 'application/json' },
      body: data ? JSON.stringify(data) : '{}'
    }).then(function (r) {
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    }).then(function (s) { state = s; render(); })
      .catch(function () { /* the next poll shows the truth */ })
      .then(function () { busy = false; });
  }

  function choice(patch) {
    var c = state && state.choice ? state.choice : { mode: 0, strength: 1, speed: 1 };
    var next = { mode: c.mode, strength: c.strength, speed: c.speed };
    Object.keys(patch).forEach(function (k) { next[k] = patch[k]; });
    if (state) { state.choice = next; render(); }
    return send('/api/choice', next);
  }

  function poll() {
    if (busy) return;
    fetch('/api/state', { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then(function (s) { state = s; render(); })
      .catch(function () { state = null; render(); });
  }

  function schedule() {
    clearInterval(timer);
    timer = null;
    if (document.visibilityState === 'visible') {
      poll();
      timer = setInterval(poll, 1000);
    }
  }

  all('.tile').forEach(function (b) {
    b.addEventListener('click', function () { choice({ mode: +b.getAttribute('data-mode') }); });
  });
  all('[data-strength]').forEach(function (b) {
    b.addEventListener('click', function () { choice({ strength: +b.getAttribute('data-strength') }); });
  });
  all('[data-speed]').forEach(function (b) {
    b.addEventListener('click', function () { choice({ speed: +b.getAttribute('data-speed') }); });
  });
  $('go').addEventListener('click', function () {
    if (!state || !state.supported) return;
    if (state.phase === 'running') {
      send('/api/stop');
    } else if (state.phase === 'idle') {
      send('/api/start', state.choice);
    }
  });
  document.addEventListener('visibilitychange', schedule);
  translate();
  schedule();
})();
