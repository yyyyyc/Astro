/* Admin recorder: record a square forecast video from the camera, with a teleprompter.
 *
 * Used by admin_moon_forecasts.html and admin_text_forecasts.html:
 *   AdminRecorder.open({ title, getText, onAccept(blob, fileName, seconds) })
 * onAccept returns false to keep the dialog open (e.g. the replace confirmation was cancelled).
 *
 * The camera picture is recorded as it comes (16:9 / 4:3); the preview shows the centre square, which is
 * what the server keeps (compress(fit="crop")). The teleprompter is page UI over the preview: it is never
 * in the recording. Its settings (on/off, speed, text size, reading line) are kept in localStorage.
 */
(function () {
  'use strict';
  const MAX_SECONDS = 180;
  const VIDEO_BITRATE = 2500000;  // the server re-encodes to 720×720 anyway; keeps a 3-minute take ≈ 55 MB
  const SETTINGS_KEY = 'astroAdminPrompter';
  const DEFAULTS = { on: true, speed: 3, size: 30, line: true };
  const READING_LINE = 0.3;  // the reading line, as a fraction of the teleprompter band's height

  function loadSettings() {
    try { return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}') }; }
    catch (e) { return { ...DEFAULTS }; }
  }
  function saveSettings() {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); } catch (e) { /* private mode */ }
  }

  function supportProblem() {
    if (!window.isSecureContext) return 'The camera only works on an HTTPS page (or on localhost).';
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return 'This browser cannot use the camera here.';
    if (typeof MediaRecorder === 'undefined') return 'This browser cannot record video. Use "Upload square video" instead.';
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

  const HTML = `
    <div class="rec-dialog" role="dialog" aria-modal="true" aria-labelledby="rec-title">
      <header class="rec-head"><h2 id="rec-title" data-r="title"></h2>
        <button type="button" class="secondary rec-x" data-r="close" aria-label="Close">&#10005;</button></header>
      <div class="rec-stage" data-r="stage">
        <video data-r="live" muted playsinline autoplay></video>
        <video data-r="review" playsinline controls hidden></video>
        <div class="rec-prompter" data-r="prompter" title="Drag to move the text; while recording, tap to pause or go on">
          <div class="rec-line" data-r="line"></div>
          <div class="rec-text" data-r="ptext" dir="auto"></div>
          <div class="rec-paused" data-r="paused" hidden>Text paused · tap to go on</div>
        </div>
        <div class="rec-count" data-r="count" hidden></div>
        <div class="rec-badge" data-r="badge" hidden><span class="rec-dot"></span><span data-r="time">0:00</span> / ${fmt(MAX_SECONDS)}</div>
        <div class="rec-msg" data-r="msg" hidden><p data-r="msgtext"></p>
          <button type="button" class="secondary" data-r="retry" hidden>Retry</button></div>
      </div>
      <div class="rec-row" data-r="row-ready">
        <button type="button" class="rec-red" data-r="record" disabled>&#9679; Record</button>
        <button type="button" class="secondary" data-r="switch" hidden>Switch camera</button>
        <label class="rec-check"><input type="checkbox" data-r="mute"> Mute (no sound)</label>
        <span class="rec-info" data-r="hint">Up to ${fmt(MAX_SECONDS)}. The square shows what is kept.</span>
      </div>
      <div class="rec-row" data-r="row-recording" hidden>
        <button type="button" class="rec-red" data-r="stop">&#9632; Stop</button>
        <button type="button" class="secondary" data-r="pausetext">Pause text</button>
      </div>
      <div class="rec-row" data-r="row-review" hidden>
        <button type="button" data-r="accept">Accept and upload</button>
        <button type="button" class="secondary" data-r="retake">Retake</button>
        <span class="rec-info" data-r="info"></span>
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
    </div>`;

  let root = null, el = {};
  let opts = null, isOpen = false, state = 'idle';  // idle | ready | countdown | recording | review | error
  let settings = loadSettings();
  let stream = null, facing = 'user', noMic = false, cameraToken = 0;
  let recorder = null, chunks = [], t0 = 0, timer = null, discarding = false, stoppedAtMax = false;
  let recorded = null;  // { blob, seconds, url }
  let countdownTimer = null;
  let pos = 0, running = false, paused = false, lastTick = 0, raf = 0;

  function build() {
    root = document.createElement('div');
    root.className = 'rec-backdrop';
    root.hidden = true;
    root.innerHTML = HTML;
    document.body.appendChild(root);
    root.querySelectorAll('[data-r]').forEach(n => { el[n.dataset.r] = n; });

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

    el.on.addEventListener('change', () => { settings.on = el.on.checked; saveSettings(); applySettings(); });
    el['line-on'].addEventListener('change', () => { settings.line = el['line-on'].checked; saveSettings(); applySettings(); });
    el.speed.addEventListener('input', () => { settings.speed = +el.speed.value; saveSettings(); applySettings(); });
    el.size.addEventListener('input', () => {
      const old = settings.size;
      settings.size = +el.size.value;
      pos = pos * settings.size / old;  // keep the same place in the text
      saveSettings(); applySettings();
    });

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

    root.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); close(false); } });
    window.addEventListener('beforeunload', e => {
      if (isOpen && (state === 'recording' || recorded)) { e.preventDefault(); e.returnValue = ''; }
    });
    window.addEventListener('resize', render);
  }

  // ── Dialog ──
  function open(options) {
    if (isOpen) return;
    if (!root) build();
    opts = options;
    isOpen = true;
    settings = loadSettings();
    el.title.textContent = options.title || 'Record video';
    const text = (options.getText ? options.getText() : '') || '';
    el.etext.value = text;
    setPrompterText(text);
    el.editor.hidden = true;
    el.edit.textContent = 'Edit text';
    el.mute.checked = false;
    el.mute.disabled = false;
    noMic = false;
    facing = 'user';
    recorded = null;
    stoppedAtMax = false;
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

  function setState(s) {
    state = s;
    el['row-ready'].hidden = !(s === 'ready' || s === 'countdown' || s === 'error' || s === 'idle');
    el['row-recording'].hidden = s !== 'recording';
    el['row-review'].hidden = s !== 'review';
    el.record.disabled = s !== 'ready';
    el.switch.disabled = s !== 'ready';
    el.mute.disabled = noMic || s !== 'ready';
    el.edit.disabled = s === 'recording' || s === 'countdown';
    el.badge.hidden = s !== 'recording';
    el.prompter.hidden = !settings.on || s === 'review';
    render();  // a hidden band has no height: place the text again once it is shown
  }

  function showStage(which) {
    el.live.hidden = which !== 'live';
    el.review.hidden = which !== 'review';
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
    el.live.classList.toggle('rec-mirror', actual ? actual === 'user' : facing === 'user');
    if (noMic) { el.mute.checked = true; el.hint.textContent = 'No microphone: the video is recorded without sound.'; }
    else el.hint.textContent = `Up to ${fmt(MAX_SECONDS)}. The square shows what is kept.`;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      el.switch.hidden = devices.filter(d => d.kind === 'videoinput').length < 2;
    } catch (e) { el.switch.hidden = true; }
    hideMsg();
    setState('ready');
  }

  function stopCamera() {
    cameraToken++;
    if (stream) stream.getTracks().forEach(t => t.stop());
    stream = null;
    if (el.live) el.live.srcObject = null;
  }

  // ── Recording ──
  function countdown() {
    if (state !== 'ready') return;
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

  function startRecording() {
    if (!isOpen || !stream) return;
    const withAudio = !el.mute.checked && stream.getAudioTracks().length > 0;
    const recStream = new MediaStream(withAudio ? stream.getTracks() : stream.getVideoTracks());
    const mime = pickMime(withAudio);
    const options = { videoBitsPerSecond: VIDEO_BITRATE };
    if (mime) options.mimeType = mime;
    if (withAudio) options.audioBitsPerSecond = 128000;
    try {
      recorder = new MediaRecorder(recStream, options);
    } catch (err) {
      setState('ready');
      showMsg(`Recording could not start: ${err.message}`, false);
      setTimeout(hideMsg, 4000);
      return;
    }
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

  function stopRecording() {
    if (state !== 'recording' || !recorder) return;
    clearInterval(timer);
    stopScroll();
    recorder._seconds = Math.min(MAX_SECONDS, (performance.now() - t0) / 1000);
    recorder.stop();
  }

  function onRecorderStop() {
    const rec = recorder;
    recorder = null;
    if (discarding || !isOpen) { chunks = []; return; }
    const type = rec.mimeType || 'video/webm';
    const blob = new Blob(chunks, { type });
    chunks = [];
    stopCamera();  // the camera light goes off while you review; Retake starts it again
    const url = URL.createObjectURL(blob);
    recorded = { blob, seconds: rec._seconds || 0, url, ext: type.includes('mp4') ? 'mp4' : 'webm' };
    el.review.src = url;
    showStage('review');
    el.info.textContent = `${fmt(recorded.seconds)} · ${(blob.size / 1048576).toFixed(1)} MB`
      + (stoppedAtMax ? ` · stopped at ${fmt(MAX_SECONDS)} (the maximum)` : '');
    setState('review');
  }

  function clearRecorded() {
    if (recorded) URL.revokeObjectURL(recorded.url);
    recorded = null;
    if (el.review) { el.review.pause(); el.review.removeAttribute('src'); el.review.load(); }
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
    const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '');
    const ok = opts.onAccept(recorded.blob, `recording-${stamp}.${recorded.ext}`, Math.round(recorded.seconds * 10) / 10);
    if (ok === false) return;
    close(true);
  }

  // ── Teleprompter ──
  function setPrompterText(text) {
    el.ptext.textContent = text.trim() ? text : 'No text on this card. Press "Edit text" to type one for this recording.';
    el.ptext.classList.toggle('rec-empty', !text.trim());
    render();
  }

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
