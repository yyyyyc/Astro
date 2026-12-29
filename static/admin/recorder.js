/* Admin recorder: record a video from the camera, with a teleprompter, a background, branding and a few helpers
 * (trim, sound clean-up, mic meter, framing guide, shortcuts, download).
 *
 * Used by admin_moon_forecasts.html, admin_text_forecasts.html (square) and admin_general_videos.html (any shape):
 *   AdminRecorder.open({ title, brandTitle, getText, shape, onAccept(blob, fileName, seconds, extra) })
 * shape = 'square' (720×720, the default), 'portrait' (9:16, 720×1280) or 'landscape' (16:9, 1280×720).
 * extra = { trim_start?, trim_end?, clean_audio } for the finish route. onAccept returns false to keep the
 * dialog open (e.g. the replace confirmation was cancelled).
 *
 * With a background or branding on, the picture is drawn into a canvas of the shape's size
 * (static/admin/recorder-fx.js) and that canvas is recorded: the preview is what is saved. With everything off,
 * or in a browser that cannot record a canvas, the camera is recorded as it comes and the server cuts the same
 * centre part out (fit="crop").
 * The teleprompter, framing guide and mic meter are page UI: they are never in the video.
 * Settings are kept in localStorage (astroAdminPrompter; your background image and logo in their own keys).
 */
(function () {
  'use strict';
  const MAX_SECONDS = 180;
  const VIDEO_BITRATE = 2500000;  // the server re-encodes to 720×720 anyway; keeps a 3-minute take ≈ 55 MB
  const SETTINGS_KEY = 'astroAdminPrompter';
  const BG_KEY = 'astroAdminBg', LOGO_KEY = 'astroAdminLogo';
  const DEFAULTS = {
    on: true, speed: 3, size: 30, line: true,                                         // teleprompter
    bg: 'none', blur: 5, edge: 4, img: 'night', key: 'green', tol: 50,                 // background
    logo: true, logoCorner: 'tr', logoSize: 14, addr: false, addrText: 'astrooutlook.com', title: false, titleSec: 5,  // branding
    guide: true, clean: true, meter: true,                                             // helpers
  };
  const READING_LINE = 0.3;  // the reading line, as a fraction of the teleprompter band's height
  const SILENT_DB = -55, SILENT_MS = 4000;
  const FX = window.AdminRecorderFx;
  const SHAPES = {
    square: { w: 720, h: 720, name: 'square' },
    portrait: { w: 720, h: 1280, name: '9:16 frame' },
    landscape: { w: 1280, h: 720, name: '16:9 frame' },
  };

  function loadSettings() {
    try { return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}') }; }
    catch (e) { return { ...DEFAULTS }; }
  }
  function saveSettings() {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); } catch (e) { /* private mode */ }
  }
  function store(key, value) {
    try { if (value) localStorage.setItem(key, value); else localStorage.removeItem(key); return true; }
    catch (e) { return false; }
  }

  function supportProblem() {
    if (!window.isSecureContext) return 'The camera only works on an HTTPS page (or on localhost).';
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return 'This browser cannot use the camera here.';
    if (typeof MediaRecorder === 'undefined') return 'This browser cannot record video. Upload a video file instead.';
    return '';
  }

  // WebM (Chrome, Android, Firefox) or MP4 (Safari, iPhone); the server's ffmpeg reads both
  function pickMime(withAudio) {
    const list = withAudio
      ? ['video/webm;codecs=vp8,opus', 'video/webm;codecs=vp9,opus', 'video/webm', 'video/mp4;codecs=avc1,mp4a.40.2', 'video/mp4']
      : ['video/webm;codecs=vp8', 'video/webm;codecs=vp9', 'video/webm', 'video/mp4;codecs=avc1', 'video/mp4'];
    if (!MediaRecorder.isTypeSupported) return '';
    return list.find(t => MediaRecorder.isTypeSupported(t)) || '';
  }

  function cameraError(err) {
    const n = err && err.name;
    if (n === 'NotAllowedError' || n === 'SecurityError')
      return 'Camera permission was refused. Allow the camera (and microphone) for this site in the browser settings, then press Retry.';
    if (n === 'NotFoundError' || n === 'OverconstrainedError') return 'No camera was found.';
    if (n === 'NotReadableError') return 'The camera is in use by another app. Close it, then press Retry.';
    return 'The camera could not be started' + (err && err.message ? `: ${err.message}` : '.');
  }

  const fmt = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const fmt1 = s => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`;

  const HTML = `
    <div class="rec-dialog" role="dialog" aria-modal="true" aria-labelledby="rec-title">
      <header class="rec-head"><h2 id="rec-title" data-r="title"></h2>
        <button type="button" class="secondary rec-x" data-r="close" aria-label="Close">&#10005;</button></header>
      <div class="rec-stage" data-r="stage">
        <video data-r="live" muted playsinline autoplay></video>
        <video data-r="review" playsinline controls hidden></video>
        <svg class="rec-guide" data-r="guide" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <ellipse cx="50" cy="50" rx="19" ry="26"></ellipse>
          <line x1="22" y1="43" x2="78" y2="43"></line>
          <line x1="33.3" y1="0" x2="33.3" y2="100" class="rec-third"></line><line x1="66.6" y1="0" x2="66.6" y2="100" class="rec-third"></line>
        </svg>
        <div class="rec-prompter" data-r="prompter" title="Drag to move the text; while recording, tap to pause or go on">
          <div class="rec-line" data-r="line"></div>
          <div class="rec-text" data-r="ptext" dir="auto"></div>
          <div class="rec-paused" data-r="paused" hidden>Text paused · tap to go on</div>
        </div>
        <div class="rec-meter" data-r="meter" hidden title="Microphone level"><div data-r="meterfill"></div></div>
        <div class="rec-warn" data-r="silent" hidden>No sound from the microphone</div>
        <div class="rec-count" data-r="count" hidden></div>
        <div class="rec-badge" data-r="badge" hidden><span class="rec-dot"></span><span data-r="time">0:00</span> / ${fmt(MAX_SECONDS)}</div>
        <div class="rec-msg" data-r="msg" hidden><p data-r="msgtext"></p>
          <button type="button" class="secondary" data-r="retry" hidden>Retry</button></div>
      </div>
      <div class="rec-row" data-r="row-ready">
        <button type="button" class="rec-red" data-r="record" disabled>&#9679; Record</button>
        <button type="button" class="secondary" data-r="switch" hidden>Switch camera</button>
        <label class="rec-check"><input type="checkbox" data-r="mute"> Mute (no sound)</label>
        <span class="rec-info" data-r="hint"></span>
      </div>
      <div class="rec-row" data-r="row-recording" hidden>
        <button type="button" class="rec-red" data-r="stop">&#9632; Stop</button>
        <button type="button" class="secondary" data-r="pausetext">Pause text</button>
      </div>
      <div data-r="row-review" hidden>
        <div class="rec-trim">
          <span class="rec-trim-head">Trim</span>
          <label>Start <input type="range" min="0" step="0.1" value="0" data-r="tstart"> <output data-r="tstart-out">0:00.0</output></label>
          <label>End <input type="range" min="0" step="0.1" value="0" data-r="tend"> <output data-r="tend-out">0:00.0</output></label>
          <button type="button" class="secondary" data-r="tplay">&#9654; Play trimmed</button>
        </div>
        <div class="rec-row">
          <button type="button" data-r="accept">Accept and upload</button>
          <button type="button" class="secondary" data-r="retake">Retake</button>
          <a class="rec-link" data-r="download" download>Download</a>
          <span class="rec-info" data-r="info"></span>
        </div>
      </div>
      <div class="rec-settings">
        <label class="rec-check"><input type="checkbox" data-r="on"> Teleprompter</label>
        <label>Speed <input type="range" min="1" max="10" step="0.5" data-r="speed"> <output data-r="speed-out"></output></label>
        <label>Text size <input type="range" min="18" max="60" step="2" data-r="size"> <output data-r="size-out"></output></label>
        <label class="rec-check"><input type="checkbox" data-r="line-on"> Reading line</label>
        <button type="button" class="secondary" data-r="edit">Edit text</button>
      </div>
      <div class="rec-editor" data-r="editor" hidden>
        <textarea data-r="etext" dir="auto" aria-label="Teleprompter text"></textarea>
        <div class="rec-info">Only for this recording: the saved forecast text is not changed.</div>
      </div>
      <div class="rec-nofx rec-info" data-r="nofx" hidden>This browser cannot add a background or branding: the video
        is recorded as the camera gives it.</div>
      <details class="rec-sec" data-r="sec-bg">
        <summary>Background <span class="rec-sum" data-r="sum-bg"></span></summary>
        <div class="rec-opts">
          <label>Background <select data-r="bg">
            <option value="none">None (the room)</option><option value="blur">Blur the room</option>
            <option value="image">Image</option><option value="green">Green screen (cloth behind you)</option></select></label>
          <label data-r="row-blur">Blur <input type="range" min="1" max="10" step="1" data-r="blur"> <output data-r="blur-out"></output></label>
          <label data-r="row-edge">Edge softness <input type="range" min="0" max="10" step="1" data-r="edge"> <output data-r="edge-out"></output></label>
          <span data-r="row-key"><label>Screen colour <select data-r="key"><option value="green">Green</option><option value="blue">Blue</option></select></label>
            <label>Tolerance <input type="range" min="0" max="100" step="5" data-r="tol"> <output data-r="tol-out"></output></label></span>
        </div>
        <div class="rec-thumbs" data-r="row-img">
          <div data-r="thumbs"></div>
          <button type="button" class="secondary" data-r="bgup">Upload image…</button>
          <button type="button" class="secondary" data-r="bgdel" hidden>Remove my image</button>
          <input type="file" accept="image/*" data-r="bgfile" hidden>
        </div>
        <div class="rec-info" data-r="bgstatus"></div>
      </details>
      <details class="rec-sec" data-r="sec-brand">
        <summary>Branding <span class="rec-sum" data-r="sum-brand"></span></summary>
        <div class="rec-opts">
          <label class="rec-check"><input type="checkbox" data-r="logo"> Logo</label>
          <label>Corner <select data-r="logoCorner"><option value="tl">Top left</option><option value="tr">Top right</option>
            <option value="bl">Bottom left</option><option value="br">Bottom right</option></select></label>
          <label>Size <input type="range" min="6" max="30" step="1" data-r="logoSize"> <output data-r="logoSize-out"></output></label>
          <button type="button" class="secondary" data-r="logoup">Replace logo…</button>
          <button type="button" class="secondary" data-r="logodel" hidden>Default logo</button>
          <input type="file" accept="image/*" data-r="logofile" hidden>
        </div>
        <div class="rec-opts">
          <label class="rec-check"><input type="checkbox" data-r="addr"> Site address</label>
          <input type="text" data-r="addrText" maxlength="60" aria-label="Site address text">
        </div>
        <div class="rec-opts">
          <label class="rec-check"><input type="checkbox" data-r="titleOn"> Title</label>
          <input type="text" data-r="titleText" maxlength="80" dir="auto" aria-label="Title text">
          <label>for <input type="range" min="2" max="15" step="1" data-r="titleSec"> <output data-r="titleSec-out"></output></label>
        </div>
        <div class="rec-info">The title text is for this recording only; the other settings are remembered in this browser.</div>
      </details>
      <details class="rec-sec" data-r="sec-more">
        <summary>More <span class="rec-sum" data-r="sum-more"></span></summary>
        <div class="rec-opts">
          <label class="rec-check"><input type="checkbox" data-r="guide-on"> Framing guide</label>
          <label class="rec-check"><input type="checkbox" data-r="meter-on"> Mic level meter</label>
          <label class="rec-check"><input type="checkbox" data-r="clean"> Sound clean-up (less noise, even loudness)</label>
        </div>
        <div class="rec-info">Keys: <b>Space</b> record / stop · <b>&uarr; &darr;</b> text speed · <b>P</b> pause the text · <b>Esc</b> close</div>
      </details>
    </div>`;

  let root = null, el = {};
  let opts = null, isOpen = false, state = 'idle';  // idle | ready | countdown | recording | review | error
  let settings = loadSettings();
  let stream = null, facing = 'user', noMic = false, cameraToken = 0, frontCamera = true;
  let recorder = null, chunks = [], t0 = 0, timer = null, discarding = false, stoppedAtMax = false, recStream = null;
  let recorded = null;  // { blob, seconds, url, ext, name, withAudio }
  let countdownTimer = null;
  let pos = 0, running = false, paused = false, lastTick = 0, raf = 0;
  let fx = null, canvasTake = false, examples = {}, customBg = null, customLogo = null;
  let actx = null, analyser = null, meterSrc = null, meterBuf = null, meterRaf = 0, silentSince = 0;
  let trim = { start: 0, end: 0, max: 0 };
  let shape = 'square';

  function build() {
    root = document.createElement('div');
    root.className = 'rec-backdrop';
    root.hidden = true;
    root.innerHTML = HTML;
    document.body.appendChild(root);
    root.querySelectorAll('[data-r]').forEach(n => { el[n.dataset.r] = n; });

    if (FX && FX.supported()) {
      fx = FX.create();
      fx.setVideo(el.live);
      el.live.after(fx.view);
      fx.onStatus(() => { updateFxStatus(); if (isOpen) setState(state); });
      fx.setTitleAlpha(titleAlpha);
      buildThumbs();
    }

    el.close.addEventListener('click', () => close(false));
    el.retry.addEventListener('click', () => startCamera());
    el.record.addEventListener('click', countdown);
    el.stop.addEventListener('click', stopRecording);
    el.switch.addEventListener('click', () => { facing = facing === 'user' ? 'environment' : 'user'; startCamera(); });
    el.retake.addEventListener('click', retake);
    el.accept.addEventListener('click', accept);
    el.pausetext.addEventListener('click', togglePause);
    el.edit.addEventListener('click', () => {
      el.editor.hidden = !el.editor.hidden;
      el.edit.textContent = el.editor.hidden ? 'Edit text' : 'Hide text editor';
    });
    el.etext.addEventListener('input', () => setPrompterText(el.etext.value));
    el.mute.addEventListener('change', updateMeter);

    el.on.addEventListener('change', () => { settings.on = el.on.checked; saveSettings(); applySettings(); });
    el['line-on'].addEventListener('change', () => { settings.line = el['line-on'].checked; saveSettings(); applySettings(); });
    el.speed.addEventListener('input', () => { settings.speed = +el.speed.value; saveSettings(); applySettings(); });
    el.size.addEventListener('input', () => {
      const old = settings.size;
      settings.size = +el.size.value;
      pos = pos * settings.size / old;  // keep the same place in the text
      saveSettings(); applySettings();
    });

    // Background, branding and helper settings: each change is saved and shown at once
    const bind = (name, key, kind) => el[name].addEventListener(kind === 'check' ? 'change' : 'input', () => {
      const v = el[name];
      settings[key] = kind === 'check' ? v.checked : kind === 'num' ? +v.value : v.value;
      saveSettings(); applySettings();
    });
    bind('bg', 'bg', 'text'); bind('blur', 'blur', 'num'); bind('edge', 'edge', 'num'); bind('key', 'key', 'text');
    bind('tol', 'tol', 'num'); bind('logo', 'logo', 'check'); bind('logoCorner', 'logoCorner', 'text');
    bind('logoSize', 'logoSize', 'num'); bind('addr', 'addr', 'check'); bind('addrText', 'addrText', 'text');
    bind('titleOn', 'title', 'check'); bind('titleSec', 'titleSec', 'num'); bind('guide-on', 'guide', 'check');
    bind('meter-on', 'meter', 'check'); bind('clean', 'clean', 'check');
    el.bg.addEventListener('change', () => el.bg.dispatchEvent(new Event('input')));
    el.key.addEventListener('change', () => el.key.dispatchEvent(new Event('input')));
    el.logoCorner.addEventListener('change', () => el.logoCorner.dispatchEvent(new Event('input')));
    el.titleText.addEventListener('input', applySettings);  // this recording only: not saved

    el.bgup.addEventListener('click', () => el.bgfile.click());
    el.bgfile.addEventListener('change', () => useImageFile(el.bgfile, 'bg'));
    el.bgdel.addEventListener('click', () => { customBg = null; store(BG_KEY, ''); if (settings.img === 'custom') settings.img = 'night'; saveSettings(); buildThumbs(); applySettings(); });
    el.logoup.addEventListener('click', () => el.logofile.click());
    el.logofile.addEventListener('change', () => useImageFile(el.logofile, 'logo'));
    el.logodel.addEventListener('click', () => { customLogo = null; store(LOGO_KEY, ''); applySettings(); });

    // Trim on the review screen
    el.tstart.addEventListener('input', () => setTrim(+el.tstart.value, trim.end, 'start'));
    el.tend.addEventListener('input', () => setTrim(trim.start, +el.tend.value, 'end'));
    el.tplay.addEventListener('click', () => { el.review.currentTime = trim.start; el.review.play(); });
    el.review.addEventListener('timeupdate', () => {
      if (state === 'review' && !el.review.paused && el.review.currentTime >= trim.end - 0.05 && trim.end < trim.max - 0.05) el.review.pause();
    });
    el.review.addEventListener('loadedmetadata', fixReviewDuration);

    // Drag the text to move it; while recording a tap (no drag) pauses / resumes the scrolling
    let drag = null;
    el.prompter.addEventListener('pointerdown', e => {
      if (state === 'review') return;
      drag = { y: e.clientY, pos, moved: false };
      el.prompter.setPointerCapture(e.pointerId);
    });
    el.prompter.addEventListener('pointermove', e => {
      if (!drag) return;
      const dy = e.clientY - drag.y;
      if (Math.abs(dy) > 6) drag.moved = true;
      if (drag.moved) { pos = clampPos(drag.pos - dy); render(); }
    });
    const endDrag = () => {
      if (drag && !drag.moved && state === 'recording') togglePause();
      drag = null;
    };
    el.prompter.addEventListener('pointerup', endDrag);
    el.prompter.addEventListener('pointercancel', () => { drag = null; });
    el.prompter.addEventListener('wheel', e => {
      if (state === 'review') return;
      e.preventDefault();
      pos = clampPos(pos + e.deltaY);
      render();
    }, { passive: false });

    document.addEventListener('keydown', onKey, true);
    document.addEventListener('keyup', e => {
      if (isOpen && e.code === 'Space' && !isTyping(e.target)) e.preventDefault();  // no button "click" on Space
    }, true);
    window.addEventListener('beforeunload', e => {
      if (isOpen && (state === 'recording' || recorded)) { e.preventDefault(); e.returnValue = ''; }
    });
    window.addEventListener('resize', render);
  }

  // ── Keyboard (laptop) ──
  const isTyping = t => !!t && (t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.tagName === 'INPUT' || t.isContentEditable);
  function onKey(e) {
    if (!isOpen) return;
    if (e.key === 'Escape') { e.preventDefault(); close(false); return; }
    if (isTyping(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.code === 'Space') {
      e.preventDefault();
      if (e.repeat) return;
      if (state === 'ready') countdown();
      else if (state === 'countdown') cancelCountdown();
      else if (state === 'recording') stopRecording();
      else if (state === 'review') { if (el.review.paused) el.review.play(); else el.review.pause(); }
    } else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
      e.preventDefault();
      settings.speed = Math.min(10, Math.max(1, settings.speed + (e.key === 'ArrowUp' ? 0.5 : -0.5)));
      saveSettings(); applySettings();
    } else if (e.code === 'KeyP') {
      e.preventDefault();
      togglePause();
    }
  }

  // ── Dialog ──
  function open(options) {
    if (isOpen) return;
    if (!root) build();
    opts = options;
    isOpen = true;
    setShape(SHAPES[options.shape] ? options.shape : 'square');
    settings = loadSettings();
    el.title.textContent = options.title || 'Record video';
    const text = (options.getText ? options.getText() : '') || '';
    el.etext.value = text;
    setPrompterText(text);
    el.titleText.value = options.brandTitle || '';
    el.editor.hidden = true;
    el.edit.textContent = 'Edit text';
    el.mute.checked = false;
    el.mute.disabled = false;
    noMic = false;
    facing = 'user';
    recorded = null;
    stoppedAtMax = false;
    // The microphone meter needs an AudioContext started from this click (Safari / iPhone)
    try {
      if (!actx) { const AC = window.AudioContext || window.webkitAudioContext; if (AC) actx = new AC(); }
      if (actx && actx.state === 'suspended') actx.resume();
    } catch (e) { actx = null; }
    loadStoredImages();
    showStage('live');
    applySettings();
    resetScroll();
    root.hidden = false;
    document.documentElement.classList.add('rec-open');
    render();
    el.close.focus();
    const problem = supportProblem();
    if (problem) { setState('error'); showMsg(problem, false); return; }
    startCamera();
  }

  function close(force) {
    if (!isOpen) return;
    if (!force && (state === 'recording' || recorded) && !confirm('Discard recording?')) return;
    clearTimeout(countdownTimer);
    if (recorder && recorder.state !== 'inactive') { discarding = true; recorder.stop(); }
    clearInterval(timer);
    stopScroll();
    stopCamera();
    clearRecorded();
    root.hidden = true;
    document.documentElement.classList.remove('rec-open');
    isOpen = false;
    state = 'idle';
    opts = null;
  }

  function segmenterLoading() {
    return !!(fx && fx.needsSegmenter() && fx.segmenterState().state === 'loading');
  }

  function setState(s) {
    state = s;
    const busy = s === 'recording' || s === 'countdown';
    el['row-ready'].hidden = !(s === 'ready' || s === 'countdown' || s === 'error' || s === 'idle');
    el['row-recording'].hidden = s !== 'recording';
    el['row-review'].hidden = s !== 'review';
    el.record.disabled = s !== 'ready' || segmenterLoading();
    el.switch.disabled = s !== 'ready';
    el.mute.disabled = noMic || s !== 'ready';
    el.edit.disabled = busy;
    el.badge.hidden = s !== 'recording';
    el.prompter.hidden = !settings.on || s === 'review';
    // Background and branding are fixed for the take once it starts
    [el['sec-bg'], el['sec-brand']].forEach(sec => sec.querySelectorAll('input, select, button').forEach(n => { n.disabled = busy; }));
    updateView();
    updateMeter();
    render();  // a hidden band has no height: place the text again once it is shown
  }

  // The stage, the effects canvas and the framing guide take the video's shape
  function setShape(name) {
    shape = name;
    const { w, h } = SHAPES[name];
    el.stage.style.setProperty('--rec-ar', `${w} / ${h}`);
    el.stage.style.setProperty('--rec-r', String(w / h));
    if (fx) fx.setSize(w, h);
    // The guide is drawn in % of the stage (stretched): keep the face oval and eye line the same size in pixels
    // as in the square, a little higher in 9:16 (the usual head room)
    const ell = el.guide.querySelector('ellipse'), eye = el.guide.querySelector('line');
    const cy = name === 'portrait' ? 42 : 50;
    ell.setAttribute('rx', (19 * 720 / w).toFixed(2));
    ell.setAttribute('ry', (26 * 720 / h).toFixed(2));
    ell.setAttribute('cy', cy);
    const half = 28 * 720 / w, eyeY = (cy - 7 * 720 / h).toFixed(2);
    eye.setAttribute('x1', (50 - half).toFixed(2)); eye.setAttribute('x2', (50 + half).toFixed(2));
    eye.setAttribute('y1', eyeY); eye.setAttribute('y2', eyeY);
  }

  function showStage(which) {
    el.live.hidden = which !== 'live';
    el.review.hidden = which !== 'review';
    updateView();
  }

  function showMsg(text, retry) {
    el.msgtext.textContent = text;
    el.retry.hidden = !retry;
    el.msg.hidden = false;
  }
  function hideMsg() { el.msg.hidden = true; }

  // ── Camera ──
  async function startCamera() {
    stopCamera();
    const token = ++cameraToken;
    setState('idle');
    showMsg('Starting the camera…', false);
    const video = { facingMode: facing, width: { ideal: 1280 }, height: { ideal: 720 } };
    let s = null;
    try {
      s = await navigator.mediaDevices.getUserMedia({ video, audio: true });
      noMic = false;
    } catch (err) {
      // No microphone (or it was refused): try the camera alone, recorded without sound
      try {
        s = await navigator.mediaDevices.getUserMedia({ video, audio: false });
        noMic = true;
      } catch (err2) {
        if (token !== cameraToken || !isOpen) return;
        setState('error');
        showMsg(cameraError(err2), true);
        return;
      }
    }
    if (token !== cameraToken || !isOpen) { s.getTracks().forEach(t => t.stop()); return; }
    stream = s;
    el.live.srcObject = s;
    const track = s.getVideoTracks()[0];
    const actual = track && track.getSettings ? track.getSettings().facingMode : '';
    // A laptop webcam reports no facingMode: it faces the user, so mirror it like the front camera
    frontCamera = actual ? actual === 'user' : facing === 'user';
    el.live.classList.toggle('rec-mirror', frontCamera);
    if (fx) { fx.setMirror(frontCamera); fx.start(); }
    if (noMic) el.mute.checked = true;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      el.switch.hidden = devices.filter(d => d.kind === 'videoinput').length < 2;
    } catch (e) { el.switch.hidden = true; }
    hideMsg();
    startMeter();
    setState('ready');
  }

  function stopCamera() {
    cameraToken++;
    stopMeter();
    if (fx) fx.stop();
    if (stream) stream.getTracks().forEach(t => t.stop());
    stream = null;
    if (el.live) el.live.srcObject = null;
  }

  // Show the effects canvas (what will be saved) when a background or branding is on, else the camera itself
  function useCanvas() { return !!(fx && fx.needsCanvas()); }
  function updateView() {
    if (!el.live) return;
    const live = !el.live.hidden && state !== 'review';
    if (fx) fx.view.hidden = !(live && useCanvas());
    // An <svg> has no .hidden property: set the attribute itself
    el.guide.toggleAttribute('hidden', !(live && settings.guide && (state === 'ready' || state === 'countdown' || state === 'recording')));
    el.hint.textContent = noMic ? 'No microphone: the video is recorded without sound.'
      : `Up to ${fmt(MAX_SECONDS)}. The ${SHAPES[shape].name} shows what is saved.`;
  }

  // ── Microphone meter + "no sound" warning ──
  function startMeter() {
    stopMeter();
    if (!actx || !stream || !stream.getAudioTracks().length) return;
    try {
      meterSrc = actx.createMediaStreamSource(new MediaStream(stream.getAudioTracks()));
      analyser = actx.createAnalyser();
      analyser.fftSize = 1024;
      meterSrc.connect(analyser);
      meterBuf = new Float32Array(analyser.fftSize);
      if (actx.state === 'suspended') actx.resume();
    } catch (e) { analyser = null; return; }
    silentSince = performance.now();
    const loop = () => {
      if (!analyser) return;
      analyser.getFloatTimeDomainData(meterBuf);
      let sum = 0;
      for (let i = 0; i < meterBuf.length; i++) sum += meterBuf[i] * meterBuf[i];
      const db = 20 * Math.log10(Math.sqrt(sum / meterBuf.length) || 1e-8);
      el.meterfill.style.height = `${Math.max(0, Math.min(100, (db + 60) / 60 * 100))}%`;
      el.meterfill.classList.toggle('rec-loud', db > -6);
      const now = performance.now();
      if (db > SILENT_DB) silentSince = now;
      const listening = !el.mute.checked && (state === 'ready' || state === 'recording');
      el.silent.hidden = !(listening && now - silentSince > SILENT_MS);
      meterRaf = requestAnimationFrame(loop);
    };
    meterRaf = requestAnimationFrame(loop);
  }
  function stopMeter() {
    cancelAnimationFrame(meterRaf);
    if (meterSrc) { try { meterSrc.disconnect(); } catch (e) { /* gone */ } }
    meterSrc = analyser = null;
    if (el.silent) el.silent.hidden = true;
  }
  function updateMeter() {
    if (!el.meter) return;
    el.meter.hidden = !(settings.meter && analyser && state !== 'review');
    el.meter.classList.toggle('rec-muted', el.mute.checked);
    if (el.mute.checked || state === 'review') el.silent.hidden = true;
    silentSince = performance.now();
  }

  // ── Recording ──
  function countdown() {
    if (state !== 'ready' || segmenterLoading()) return;
    setState('countdown');
    resetScroll();
    let n = 3;
    el.count.hidden = false;
    const step = () => {
      if (n === 0) { el.count.hidden = true; startRecording(); return; }
      el.count.textContent = n--;
      countdownTimer = setTimeout(step, 1000);
    };
    step();
  }
  function cancelCountdown() {
    clearTimeout(countdownTimer);
    el.count.hidden = true;
    setState('ready');
  }

  function startRecording() {
    if (!isOpen || !stream) return;
    const withAudio = !el.mute.checked && stream.getAudioTracks().length > 0;
    canvasTake = useCanvas();
    const videoTracks = canvasTake ? (recStream = fx.stream(30)).getVideoTracks() : stream.getVideoTracks();
    const tracks = withAudio ? [...videoTracks, ...stream.getAudioTracks()] : videoTracks;
    const mime = pickMime(withAudio);
    const options = { videoBitsPerSecond: VIDEO_BITRATE };
    if (mime) options.mimeType = mime;
    if (withAudio) options.audioBitsPerSecond = 128000;
    try {
      recorder = new MediaRecorder(new MediaStream(tracks), options);
    } catch (err) {
      stopRecStream();
      setState('ready');
      showMsg(`Recording could not start: ${err.message}`, false);
      setTimeout(hideMsg, 4000);
      return;
    }
    recorder._withAudio = withAudio;
    chunks = [];
    discarding = false;
    stoppedAtMax = false;
    recorder.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
    recorder.onstop = onRecorderStop;
    recorder.start(1000);
    t0 = performance.now();
    el.time.textContent = '0:00';
    timer = setInterval(() => {
      const s = (performance.now() - t0) / 1000;
      el.time.textContent = fmt(s);
      if (s >= MAX_SECONDS) { stoppedAtMax = true; stopRecording(); }
    }, 250);
    setState('recording');
    startScroll();
  }

  function stopRecStream() {
    if (recStream) recStream.getTracks().forEach(t => t.stop());
    recStream = null;
  }

  function stopRecording() {
    if (state !== 'recording' || !recorder) return;
    clearInterval(timer);
    stopScroll();
    recorder._seconds = Math.min(MAX_SECONDS, (performance.now() - t0) / 1000);
    recorder.stop();
  }

  // The title shows in full for its seconds, then fades; before recording it shows, so you can see it
  function titleAlpha() {
    if (state !== 'recording') return 1;
    const s = (performance.now() - t0) / 1000;
    return s < settings.titleSec ? 1 : Math.max(0, 1 - (s - settings.titleSec) / 0.6);
  }

  function onRecorderStop() {
    const rec = recorder;
    recorder = null;
    stopRecStream();
    if (discarding || !isOpen) { chunks = []; return; }
    const type = rec.mimeType || 'video/webm';
    const blob = new Blob(chunks, { type });
    chunks = [];
    stopCamera();  // the camera light goes off while you review; Retake starts it again
    const url = URL.createObjectURL(blob);
    const ext = type.includes('mp4') ? 'mp4' : 'webm';
    const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '');
    recorded = { blob, seconds: rec._seconds || 0, url, ext, name: `recording-${stamp}.${ext}`, withAudio: rec._withAudio };
    el.review.src = url;
    el.download.href = url;
    el.download.download = recorded.name;
    trim = { start: 0, end: recorded.seconds, max: recorded.seconds };
    el.tstart.max = el.tend.max = recorded.seconds.toFixed(1);
    setTrim(0, recorded.seconds);
    showStage('review');
    setState('review');
  }

  // A browser-recorded WebM often says it has no length (Infinity): seek to the end once to learn it
  function fixReviewDuration() {
    const v = el.review;
    if (isFinite(v.duration)) { setTrimMax(v.duration); return; }
    const done = () => {
      v.removeEventListener('durationchange', done);
      if (isFinite(v.duration)) { setTrimMax(v.duration); v.currentTime = trim.start; }
    };
    v.addEventListener('durationchange', done);
    v.currentTime = 1e101;
  }
  function setTrimMax(d) {
    if (!recorded || !(d > 0)) return;
    const atEnd = trim.end >= trim.max - 0.05;
    trim.max = Math.min(d, MAX_SECONDS + 1);
    el.tstart.max = el.tend.max = trim.max.toFixed(1);
    setTrim(trim.start, atEnd ? trim.max : trim.end);
  }

  function setTrim(start, end, moved) {
    const gap = Math.min(1, trim.max);
    start = Math.max(0, Math.min(start, trim.max));
    end = Math.max(0, Math.min(end, trim.max));
    if (end - start < gap) { if (moved === 'start') start = Math.max(0, end - gap); else end = Math.min(trim.max, start + gap); }
    trim.start = start; trim.end = end;
    el.tstart.value = start; el.tend.value = end;
    el['tstart-out'].textContent = fmt1(start);
    el['tend-out'].textContent = fmt1(end);
    if (moved && !el.review.hidden) { el.review.pause(); el.review.currentTime = moved === 'start' ? start : end; }
    if (!recorded) return;
    const cut = trimmed();
    el.info.textContent = `${fmt(cut ? trim.end - trim.start : recorded.seconds)}`
      + (cut ? ` (cut from ${fmt(trim.max)})` : '')
      + ` · ${(recorded.blob.size / 1048576).toFixed(1)} MB`
      + (stoppedAtMax ? ` · stopped at ${fmt(MAX_SECONDS)} (the maximum)` : '');
  }
  const trimmed = () => trim.start > 0.05 || trim.end < trim.max - 0.05;

  function clearRecorded() {
    if (recorded) URL.revokeObjectURL(recorded.url);
    recorded = null;
    if (el.review) { el.review.pause(); el.review.removeAttribute('src'); el.review.load(); }
    if (el.download) el.download.removeAttribute('href');
  }

  function retake() {
    if (state !== 'review') return;
    clearRecorded();
    showStage('live');
    resetScroll();
    startCamera();
  }

  function accept() {
    if (state !== 'review' || !recorded) return;
    el.review.pause();
    const extra = { clean_audio: !!(settings.clean && recorded.withAudio) };
    if (trimmed()) {
      if (trim.start > 0.05) extra.trim_start = Math.round(trim.start * 10) / 10;
      if (trim.end < trim.max - 0.05) extra.trim_end = Math.round(trim.end * 10) / 10;
    }
    const ok = opts.onAccept(recorded.blob, recorded.name, Math.round(recorded.seconds * 10) / 10, extra);
    if (ok === false) return;
    close(true);
  }

  // ── Background images and logo ──
  // An example background at the recorded size (thumbnails use the square one)
  function exampleCanvas(id, which) {
    const { w, h } = SHAPES[which || shape];
    const key = `${id}:${w}x${h}`;
    if (!examples[key]) examples[key] = FX.paintExample(id, w, h);
    return examples[key];
  }

  function buildThumbs() {
    if (!fx) return;
    el.thumbs.textContent = '';
    const items = FX.EXAMPLES.map(e => ({ id: e.id, name: e.name, canvas: () => exampleCanvas(e.id, 'square') }));
    if (customBg) items.push({ id: 'custom', name: 'My image', canvas: () => customBg });
    items.forEach(item => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'rec-thumb';
      b.dataset.img = item.id;
      b.title = item.name;
      const c = document.createElement('canvas');
      c.width = c.height = 64;
      FX.drawCover(c.getContext('2d'), item.canvas(), 64, 64);
      const label = document.createElement('span');
      label.textContent = item.name;
      b.append(c, label);
      b.addEventListener('click', () => { settings.img = item.id; saveSettings(); applySettings(); });
      el.thumbs.appendChild(b);
    });
    el.bgdel.hidden = !customBg;
  }

  function dataUrlToCanvas(url) {
    return new Promise(ok => {
      const img = new Image();
      img.onload = () => {
        const c = document.createElement('canvas');
        c.width = img.naturalWidth; c.height = img.naturalHeight;
        c.getContext('2d').drawImage(img, 0, 0);
        ok(c);
      };
      img.onerror = () => ok(null);
      img.src = url;
    });
  }

  let storedLoaded = false;
  async function loadStoredImages() {
    if (!fx || storedLoaded) return;
    storedLoaded = true;
    let bg = null, logo = null;
    try { bg = localStorage.getItem(BG_KEY); logo = localStorage.getItem(LOGO_KEY); } catch (e) { /* private mode */ }
    if (bg) customBg = await dataUrlToCanvas(bg);
    if (logo) customLogo = await dataUrlToCanvas(logo);
    buildThumbs();
    if (isOpen) applySettings();
  }

  async function useImageFile(input, what) {
    const file = input.files[0];
    input.value = '';
    if (!file || !fx) return;
    try {
      if (what === 'bg') {
        // Kept whole (up to 1280 px), so it can fill any of the shapes; the compositor cuts it to the shape
        customBg = await FX.fileToCanvas(file, 1280, false);
        const kept = store(BG_KEY, customBg.toDataURL('image/jpeg', 0.85));
        settings.img = 'custom';
        if (settings.bg !== 'image' && settings.bg !== 'green') settings.bg = 'image';
        saveSettings(); buildThumbs();
        el.bgstatus.textContent = kept ? '' : 'Your image is used now, but this browser could not keep it for next time.';
      } else {
        customLogo = await FX.fileToCanvas(file, 256, false);
        const kept = store(LOGO_KEY, customLogo.toDataURL('image/png'));
        settings.logo = true;
        saveSettings();
        if (!kept) el.bgstatus.textContent = 'Your logo is used now, but this browser could not keep it for next time.';
      }
      applySettings();
    } catch (e) {
      alert('That file could not be read as an image.');
    }
  }

  function updateFxStatus() {
    if (!fx) return;
    const seg = fx.segmenterState();
    let msg = '';
    if (settings.bg === 'blur' || settings.bg === 'image') {
      if (seg.state === 'loading') msg = 'Loading the person cut-out (about 14 MB the first time)…';
      else if (seg.state === 'failed') msg = `The person cut-out could not start (${seg.error}). The room is shown as it is; choose None or Green screen.`;
      else if (seg.state === 'ready') msg = 'Good light and a plain wall behind you give the cleanest edges.';
    } else if (settings.bg === 'green') {
      msg = 'Hang a green (or blue) cloth behind you, light it evenly, and raise the tolerance until it is gone.';
    }
    el.bgstatus.textContent = msg;
  }

  // ── Settings → controls and effects ──
  function applySettings() {
    el.on.checked = settings.on;
    el['line-on'].checked = settings.line;
    el.speed.value = settings.speed;
    el.size.value = settings.size;
    el['speed-out'].textContent = settings.speed;
    el['size-out'].textContent = `${settings.size}px`;
    el.ptext.style.fontSize = `${settings.size}px`;
    el.prompter.hidden = !settings.on || state === 'review';
    el.line.hidden = !settings.line;

    el['guide-on'].checked = settings.guide;
    el['meter-on'].checked = settings.meter;
    el.clean.checked = settings.clean;
    el['sum-more'].textContent = [settings.guide && 'guide', settings.meter && 'meter', settings.clean && 'sound clean-up'].filter(Boolean).join(' · ');

    el.nofx.hidden = !!fx;
    el['sec-bg'].hidden = el['sec-brand'].hidden = !fx;
    if (fx) {
      const bg = settings.bg;
      el.bg.value = bg;
      el.blur.value = settings.blur; el['blur-out'].textContent = settings.blur;
      el.edge.value = settings.edge; el['edge-out'].textContent = settings.edge;
      el.key.value = settings.key;
      el.tol.value = settings.tol; el['tol-out'].textContent = settings.tol;
      el['row-blur'].hidden = bg !== 'blur';
      el['row-edge'].hidden = bg === 'none';
      el['row-key'].hidden = bg !== 'green';
      el['row-img'].hidden = !(bg === 'image' || bg === 'green');
      const img = settings.img === 'custom' && !customBg ? 'night' : settings.img;  // your image may still be loading
      el.thumbs.querySelectorAll('.rec-thumb').forEach(b => b.classList.toggle('rec-on', b.dataset.img === img));
      const imgName = img === 'custom' ? 'my image' : (FX.EXAMPLES.find(e => e.id === img) || {}).name;
      el['sum-bg'].textContent = { none: 'none', blur: 'blur', image: imgName, green: `green screen · ${imgName}` }[bg] || '';

      el.logo.checked = settings.logo;
      el.logoCorner.value = settings.logoCorner;
      el.logoSize.value = settings.logoSize; el['logoSize-out'].textContent = `${settings.logoSize}%`;
      el.logodel.hidden = !customLogo;
      el.addr.checked = settings.addr;
      if (document.activeElement !== el.addrText) el.addrText.value = settings.addrText;
      el.titleOn.checked = settings.title;
      el.titleSec.value = settings.titleSec; el['titleSec-out'].textContent = `${settings.titleSec} s`;
      el['sum-brand'].textContent = [settings.logo && 'logo', settings.addr && 'address', settings.title && 'title'].filter(Boolean).join(' · ') || 'off';

      fx.setBackground(img === 'custom' ? customBg : exampleCanvas(img));
      fx.setLogo(customLogo);
      fx.set({
        bg, blur: settings.blur, edge: settings.edge, key: settings.key, tol: settings.tol,
        logo: settings.logo, logoCorner: settings.logoCorner, logoSize: settings.logoSize,
        addr: settings.addr, addrText: settings.addrText, title: settings.title, titleText: el.titleText.value,
      });
      updateFxStatus();
    }
    if (isOpen) { setState(state); return; }
    render();
  }

  // ── Teleprompter ──
  function setPrompterText(text) {
    el.ptext.textContent = text.trim() ? text : 'No text on this card. Press "Edit text" to type one for this recording.';
    el.ptext.classList.toggle('rec-empty', !text.trim());
    render();
  }

  const lineHeight = () => settings.size * 1.5;
  function clampPos(p) {
    const max = Math.max(0, el.ptext.scrollHeight - lineHeight());
    return Math.min(Math.max(0, p), max);
  }

  // The text's first line starts on the reading line and moves up from there
  function render() {
    if (!el.prompter) return;
    const lineY = el.prompter.clientHeight * READING_LINE;
    const lh = lineHeight();
    el.line.style.top = `${lineY - lh / 2}px`;
    el.line.style.height = `${lh}px`;
    el.ptext.style.transform = `translateY(${lineY - lh / 2 - pos}px)`;
  }

  function resetScroll() { stopScroll(); pos = 0; paused = false; el.paused.hidden = true; el.pausetext.textContent = 'Pause text'; render(); }
  function startScroll() { running = true; paused = false; lastTick = performance.now(); raf = requestAnimationFrame(tick); }
  function stopScroll() { running = false; cancelAnimationFrame(raf); }

  function tick(now) {
    if (!running) return;
    const dt = Math.min(0.1, (now - lastTick) / 1000);
    lastTick = now;
    if (!paused) {
      // Speed 1–10 = 0.1–1 lines a second (about 3 = normal speech)
      pos = clampPos(pos + settings.speed * 0.1 * lineHeight() * dt);
      render();
    }
    raf = requestAnimationFrame(tick);
  }

  function togglePause() {
    if (state !== 'recording') return;
    paused = !paused;
    el.paused.hidden = !paused;
    el.pausetext.textContent = paused ? 'Go on with text' : 'Pause text';
  }

  window.AdminRecorder = { open, supportProblem };
})();
