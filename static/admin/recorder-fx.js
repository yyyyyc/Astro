/* Admin recorder effects (used by static/admin/recorder.js).
 *
 * Draws the centre of the camera picture into a canvas of the video's shape (720×720 square by default;
 * fx.setSize(720, 1280) for 9:16, fx.setSize(1280, 720) for 16:9) with a background and branding; that canvas is
 * what is recorded (canvas.captureStream), so the preview shows exactly what is saved.
 *   Background: none · blur · image · green screen (a real green / blue cloth behind you)
 *   Branding:   logo (default: the site's crescent logo, replaceable) · site address · title for the first seconds
 * Blur and Image cut the person out with MediaPipe's selfie segmenter (static/admin/vendor/mediapipe/, about
 * 14 MB, loaded the first time such a background is chosen). The preview canvas is mirrored for the front camera;
 * the recorded one never is, and the branding is never mirrored.
 *
 *   const fx = AdminRecorderFx.create();  fx.setVideo(videoElement);  fx.set({ bg: 'blur', ... });  fx.start();
 *   fx.view (canvas to show) · fx.stream() (MediaStream of the recorded canvas) · fx.needsCanvas()
 *   paintExample(id, w, h) paints an example background at that size; drawCover(ctx, src, w, h) fills w×h with src.
 */
(function () {
  'use strict';
  const OUT = 720;   // short side of the recorded canvas; the server keeps the same size
  const SEG = 256;   // the selfie segmenter works at 256×256
  const HERE = ((document.currentScript && document.currentScript.src) || '/static/admin/recorder-fx.js').replace(/[^/]*$/, '');
  const MP = HERE + 'vendor/mediapipe/';
  const LOGO_URL = HERE + '../favicon.svg';
  const FONT = '"Segoe UI", "Helvetica Neue", Arial, sans-serif';

  const mk = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h || w; return c; };
  const ctx2d = (c, read) => c.getContext('2d', read ? { willReadFrequently: true } : undefined);
  const supported = () => typeof mk(1).captureStream === 'function' && typeof MediaStream !== 'undefined';

  // ── Example backgrounds: painted here, so there are no image files to load ──
  const EXAMPLES = [
    { id: 'night', name: 'Night sky' }, { id: 'moon', name: 'Moon glow' }, { id: 'violet', name: 'Violet' },
    { id: 'dawn', name: 'Dawn' }, { id: 'zodiac', name: 'Zodiac wheel' },
  ];

  function random(seed) { return () => (seed = (seed * 16807) % 2147483647) / 2147483647; }

  function stars(x, count, seed, maxY, w, h) {
    const r = random(seed);
    count = Math.round(count * w * h / (OUT * OUT));  // the same density at any size
    for (let i = 0; i < count; i++) {
      const px = r() * w, py = r() * h * (maxY || 1), size = 0.4 + r() * r() * 1.9;
      const tint = r();
      x.globalAlpha = 0.3 + r() * 0.7;
      x.fillStyle = tint < 0.12 ? '#c4b5fd' : tint < 0.2 ? '#fde68a' : '#ffffff';
      x.beginPath(); x.arc(px, py, size, 0, Math.PI * 2); x.fill();
      if (size > 1.8) {
        const g = x.createRadialGradient(px, py, 0, px, py, size * 5);
        g.addColorStop(0, 'rgba(255,255,255,0.35)'); g.addColorStop(1, 'rgba(255,255,255,0)');
        x.fillStyle = g; x.fillRect(px - size * 5, py - size * 5, size * 10, size * 10);
      }
    }
    x.globalAlpha = 1;
  }

  // Painted at w×h (the recorded size): positions are fractions of the canvas, sizes follow its short side
  function paintExample(id, w, h) {
    w = w || OUT; h = h || w;
    const c = mk(w, h), x = ctx2d(c), k = Math.min(w, h) / OUT;
    const linear = stops => {
      const g = x.createLinearGradient(0, 0, 0, h);
      stops.forEach(([at, col]) => g.addColorStop(at, col));
      x.fillStyle = g; x.fillRect(0, 0, w, h);
    };
    const radial = (cx, cy, r, stops) => {
      const g = x.createRadialGradient(cx, cy, 0, cx, cy, r);
      stops.forEach(([at, col]) => g.addColorStop(at, col));
      x.fillStyle = g; x.fillRect(0, 0, w, h);
    };
    if (id === 'moon') {
      linear([[0, '#050515'], [1, '#1c1844']]);
      stars(x, 150, 11, 1, w, h);
      const mx0 = w * 0.78, my0 = Math.min(h * 0.21, 150 * k * 1.4);
      radial(mx0, my0, 300 * k, [[0, 'rgba(240,192,96,0.38)'], [0.35, 'rgba(240,192,96,0.12)'], [1, 'rgba(240,192,96,0)']]);
      const m = mk(w, h), mx = ctx2d(m);
      mx.fillStyle = '#f0c060';
      mx.beginPath(); mx.arc(mx0, my0, 74 * k, 0, Math.PI * 2); mx.fill();
      mx.globalCompositeOperation = 'destination-out';
      mx.beginPath(); mx.arc(mx0 + 36 * k, my0 - 24 * k, 66 * k, 0, Math.PI * 2); mx.fill();
      x.drawImage(m, 0, 0);
    } else if (id === 'violet') {
      x.fillStyle = '#0b0b1e'; x.fillRect(0, 0, w, h);
      radial(w / 2, h * 300 / OUT, 560 * Math.max(w, h) / OUT, [[0, '#7c3aed'], [0.45, '#3b1d8f'], [1, '#0b0b1e']]);
      stars(x, 60, 3, 1, w, h);
    } else if (id === 'dawn') {
      linear([[0, '#0f0c2e'], [0.45, '#4c1d95'], [0.8, '#c2410c'], [1, '#f59e0b']]);
      stars(x, 120, 5, 0.42, w, h);
    } else if (id === 'zodiac') {
      const cx = w / 2, cy = h / 2;
      radial(cx, cy, 520 * Math.max(w, h) / OUT, [[0, '#231a52'], [1, '#07071a']]);
      stars(x, 110, 17, 1, w, h);
      x.strokeStyle = 'rgba(196,181,253,0.38)'; x.lineWidth = 2;
      [300, 238].forEach(r => { x.beginPath(); x.arc(cx, cy, r * k, 0, Math.PI * 2); x.stroke(); });
      x.font = `${Math.round(34 * k)}px "Segoe UI Symbol", "Apple Symbols", "Noto Sans Symbols", ${FONT}`;
      x.textAlign = 'center'; x.textBaseline = 'middle';
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2 - Math.PI / 2;
        x.beginPath();
        x.moveTo(cx + Math.cos(a) * 238 * k, cy + Math.sin(a) * 238 * k);
        x.lineTo(cx + Math.cos(a) * 300 * k, cy + Math.sin(a) * 300 * k);
        x.stroke();
        const b = a + Math.PI / 12;
        x.fillStyle = 'rgba(240,192,96,0.75)';
        x.fillText(String.fromCodePoint(0x2648 + i) + '︎', cx + Math.cos(b) * 269 * k, cy + Math.sin(b) * 269 * k);
      }
    } else {  // night
      linear([[0, '#03030f'], [0.6, '#141038'], [1, '#2a1d5c']]);
      stars(x, 330, 7, 1, w, h);
    }
    return c;
  }

  // Fill w×h of a context with src, cut to the same shape from its centre (no stretching)
  function drawCover(x, src, w, h) {
    const sw0 = src.width, sh0 = src.height, s = Math.max(w / sw0, h / sh0);
    const sw = w / s, sh = h / s;
    x.drawImage(src, (sw0 - sw) / 2, (sh0 - sh) / 2, sw, sh, 0, 0, w, h);
  }

  // An image file → canvas: cover = fill a square of `size` (backgrounds), else fit inside `size` (logos)
  async function fileToCanvas(file, size, cover) {
    const url = URL.createObjectURL(file);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      const w = img.naturalWidth, h = img.naturalHeight;
      if (!w || !h) throw new Error('not an image');
      let c;
      if (cover) {
        c = mk(size);
        const s = Math.min(w, h);
        ctx2d(c).drawImage(img, (w - s) / 2, (h - s) / 2, s, s, 0, 0, size, size);
      } else {
        const k = Math.min(1, size / Math.max(w, h));
        c = mk(Math.max(1, Math.round(w * k)), Math.max(1, Math.round(h * k)));
        ctx2d(c).drawImage(img, 0, 0, c.width, c.height);
      }
      return c;
    } finally { URL.revokeObjectURL(url); }
  }

  async function urlToCanvas(src, size) {
    const img = new Image();
    img.src = src;
    await img.decode();
    const w = img.naturalWidth || size, h = img.naturalHeight || size;
    const k = size / Math.max(w, h);
    const c = mk(Math.round(w * k), Math.round(h * k));
    ctx2d(c).drawImage(img, 0, 0, c.width, c.height);
    return c;
  }

  function loadScript(src) {
    return new Promise((ok, bad) => {
      const s = document.createElement('script');
      s.src = src; s.onload = ok;
      s.onerror = () => bad(new Error('could not load ' + src.split('/').pop()));
      document.head.appendChild(s);
    });
  }

  // ── The compositor ──
  function create() {
    const out = mk(OUT), ox = ctx2d(out);      // recorded
    const view = mk(OUT), vx = ctx2d(view);    // shown
    const base = mk(OUT), bx = ctx2d(base);    // background + person, before branding
    const person = mk(OUT), px = ctx2d(person, true);
    const segIn = mk(SEG), sx = ctx2d(segIn, true);
    const mask = mk(SEG), mx = ctx2d(mask);
    let maskData = mx.createImageData(SEG, SEG), prevAlpha = new Float32Array(SEG * SEG);
    const tiny = mk(32), tx = ctx2d(tiny), mid = mk(96), mdx = ctx2d(mid);
    [ox, vx, bx, px, sx, mx, tx, mdx].forEach(c => { c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high'; });
    view.className = 'rec-view';

    const o = { bg: 'none', blur: 5, edge: 4, key: 'green', tol: 50,
                logo: true, logoCorner: 'tr', logoSize: 14, addr: false, addrText: '', title: false, titleText: '' };
    let video = null, running = false, handle = 0, usingVfc = false, mirror = false;
    let bgImage = null, logo = null, defaultLogo = null, titleAlpha = () => 1;
    let seg = null, segDelegate = '', segState = 'none', segError = '', segCost = 0, segFrames = 0, haveMask = false, lastTs = 0;
    let W = OUT, H = OUT;                       // recorded size (setSize)
    let keyScale = 1, keyCost = 0, frameNo = 0;
    let onStatus = () => {};

    urlToCanvas(LOGO_URL, 256).then(c => { defaultLogo = c; onStatus(); }).catch(() => { /* no default logo: drawn without it */ });

    const needsSegmenter = () => o.bg === 'blur' || o.bg === 'image';
    const needsCanvas = () => o.bg !== 'none' || (o.logo && !!(logo || defaultLogo)) || (o.addr && !!o.addrText.trim())
      || (o.title && !!o.titleText.trim());

    function set(changes) {
      Object.assign(o, changes);
      if ('edge' in changes) prevAlpha.fill(0);
      if (needsSegmenter()) loadSegmenter();
    }

    async function loadSegmenter() {
      if (segState === 'ready' || segState === 'loading') return;
      segState = 'loading'; segError = ''; onStatus();
      try {
        if (!window.Vision) await loadScript(MP + 'vision_bundle.js');
        const files = await window.Vision.FilesetResolver.forVisionTasks(MP + 'wasm');
        seg = await makeSegmenter(files, 'GPU').catch(() => makeSegmenter(files, 'CPU'));
        segState = 'ready';
        segCost = 0; segFrames = 0;
        segmenterFiles = files;
      } catch (err) {
        segState = 'failed';
        segError = (err && err.message) || String(err);
      }
      onStatus();
    }
    let segmenterFiles = null;
    async function makeSegmenter(files, delegate) {
      const s = await window.Vision.ImageSegmenter.createFromOptions(files, {
        baseOptions: { modelAssetPath: MP + 'selfie_segmenter.tflite', delegate },
        runningMode: 'VIDEO', outputConfidenceMasks: true, outputCategoryMask: false,
      });
      segDelegate = delegate;
      return s;
    }
    // A slow graphics path (seen in some browsers) is worse than the processor: switch once
    async function switchToCpu() {
      if (segDelegate !== 'GPU' || !segmenterFiles) return;
      segDelegate = 'CPU-pending';
      try {
        const cpu = await makeSegmenter(segmenterFiles, 'CPU');
        try { seg.close(); } catch (e) { /* already closed */ }
        seg = cpu; segCost = 0; segFrames = 0;
      } catch (e) { segDelegate = 'GPU'; }
    }

    // The centre of the camera picture with the video's shape: [x, y, width, height]
    function crop() {
      const vw = video.videoWidth, vh = video.videoHeight, r = W / H;
      let cw = vw, ch = vh;
      if (vw / vh > r) cw = vh * r; else ch = vw / r;
      return [(vw - cw) / 2, (vh - ch) / 2, cw, ch];
    }

    // Person mask from the segmenter: confidence 0..1 (mask 0 = the person), edge = how soft the cut is
    function segment(cx, cy, cw, ch) {
      if (segFrames > 10 && segCost > 45 && frameNo % 2) return;  // slow device: every other frame, keep the last mask
      sx.drawImage(video, cx, cy, cw, ch, 0, 0, SEG, SEG);
      const t = performance.now();
      lastTs = Math.max(lastTs + 1, Math.round(t));
      try {
        seg.segmentForVideo(segIn, lastTs, res => {
          const m = res.confidenceMasks && res.confidenceMasks[0];
          if (m) writeMask(m.getAsFloat32Array(), m.width, m.height);
        });
      } catch (err) {
        segState = 'failed'; segError = (err && err.message) || String(err); haveMask = false; onStatus();
        return;
      }
      const cost = performance.now() - t;
      segCost = segFrames ? segCost * 0.85 + cost * 0.15 : cost;
      segFrames++;
      if (segFrames === 20 && segCost > 120 && segDelegate === 'GPU') switchToCpu();
    }

    function writeMask(f, w, h) {
      if (w !== mask.width || h !== mask.height) {
        mask.width = w; mask.height = h;
        maskData = mx.createImageData(w, h);
        prevAlpha = new Float32Array(w * h);
      }
      const spread = 0.06 + o.edge * 0.042, lo = 0.5 - spread, hi = 0.5 + spread, d = maskData.data;
      for (let i = 0, n = w * h; i < n; i++) {
        let a = (f[i] - lo) / (hi - lo);
        a = a <= 0 ? 0 : a >= 1 ? 1 : a * a * (3 - 2 * a);
        a = prevAlpha[i] * 0.3 + a * 0.7;  // a little smoothing between frames: less flicker at the edges
        prevAlpha[i] = a;
        d[i * 4 + 3] = a * 255;
      }
      mx.putImageData(maskData, 0, 0);
      haveMask = true;
    }

    // Green / blue screen: key the colour out at full size, and take the colour's spill off the edges
    function keyOut(cx, cy, cw, ch) {
      const kw = Math.round(W * keyScale), kh = Math.round(H * keyScale);
      if (person.width !== kw || person.height !== kh) { person.width = kw; person.height = kh; }
      const t = performance.now();
      px.drawImage(video, cx, cy, cw, ch, 0, 0, kw, kh);
      const img = px.getImageData(0, 0, kw, kh), d = img.data;
      const blue = o.key === 'blue', lo = 70 - o.tol * 0.6, width = 12 + o.edge * 5;
      for (let i = 0; i < d.length; i += 4) {
        const r = d[i], g = d[i + 1], b = d[i + 2];
        const other = blue ? (r > g ? r : g) : (r > b ? r : b);
        const diff = (blue ? b : g) - other;
        if (diff <= 0) continue;  // not the screen colour at all
        if (blue) d[i + 2] = other; else d[i + 1] = other;  // take the screen colour's spill off
        if (diff > lo) {
          const bgA = (diff - lo) / width;
          d[i + 3] = bgA >= 1 ? 0 : 255 * (1 - bgA);
        }
      }
      px.putImageData(img, 0, 0);
      const cost = performance.now() - t;
      keyCost = keyCost ? keyCost * 0.85 + cost * 0.15 : cost;
      if (keyCost > 40 && keyScale === 1) { keyScale = 2 / 3; keyCost = 0; }  // a slow phone: key at a lower size
    }

    function blurInto(x, cx, cy, cw, ch) {
      const t = Math.max(8, Math.round(OUT / (4 + o.blur * 3))), m = Math.min(W, H);
      const tw = Math.round(t * W / m), th = Math.round(t * H / m);
      if (tiny.width !== tw || tiny.height !== th) {
        tiny.width = tw; tiny.height = th; mid.width = tw * 3; mid.height = th * 3;
        tx.imageSmoothingQuality = mdx.imageSmoothingQuality = 'high';
      }
      tx.drawImage(video, cx, cy, cw, ch, 0, 0, tw, th);
      mdx.drawImage(tiny, 0, 0, tw * 3, th * 3);
      x.drawImage(mid, 0, 0, W, H);
    }

    function drawBackground(x, cx, cy, cw, ch) {
      if (o.bg === 'blur') { blurInto(x, cx, cy, cw, ch); return; }
      if (bgImage) drawCover(x, bgImage, W, H);
      else { x.fillStyle = '#0b0b1e'; x.fillRect(0, 0, W, H); }
    }

    // Sets the largest font (from size down) at which the text fits; returns that size in px
    function fitFont(x, text, size, weight, maxWidth) {
      let f = size + 2;
      do { f -= 2; x.font = `${weight} ${f}px ${FONT}`; } while (f > 12 && x.measureText(text).width > maxWidth);
      return f;
    }

    function pill(x, text, cx, cy, size, weight, bg) {
      const f = fitFont(x, text, size, weight, W - 80);
      const w = x.measureText(text).width, h = f * 1.6;
      x.fillStyle = bg;
      x.beginPath();
      if (x.roundRect) x.roundRect(cx - w / 2 - 18, cy - h / 2, w + 36, h, h / 2); else x.rect(cx - w / 2 - 18, cy - h / 2, w + 36, h);
      x.fill();
      x.fillStyle = '#ffffff';
      x.fillText(text, cx, cy + 1);
    }

    function brand(x) {
      x.save();
      x.textAlign = 'center'; x.textBaseline = 'middle';
      x.shadowColor = 'rgba(0,0,0,0.55)'; x.shadowBlur = 6;
      const m = 22;
      const lc = logo || defaultLogo;
      if (o.logo && lc) {
        const w = Math.min(W, H) * o.logoSize / 100, h = w * lc.height / lc.width;
        const left = o.logoCorner === 'tl' || o.logoCorner === 'bl', top = o.logoCorner === 'tl' || o.logoCorner === 'tr';
        x.globalAlpha = 0.92;
        x.drawImage(lc, left ? m : W - m - w, top ? m : H - m - h, w, h);
        x.globalAlpha = 1;
      }
      x.shadowBlur = 0;
      const addr = o.addr && o.addrText.trim();
      if (addr) pill(x, addr, W / 2, H - 40, 24, 600, 'rgba(15,15,40,0.62)');
      const a = o.title && o.titleText.trim() ? titleAlpha() : 0;
      if (a > 0) {
        x.globalAlpha = a;
        const y = H - (addr ? 112 : 70);
        fitFont(x, o.titleText.trim(), 36, 700, W - 120);
        const w = Math.min(W - 60, x.measureText(o.titleText.trim()).width + 70), h = 64;
        x.fillStyle = 'rgba(15,15,40,0.74)';
        x.fillRect(W / 2 - w / 2, y - h / 2, w, h);
        x.fillStyle = '#a78bfa';
        x.fillRect(W / 2 - w / 2, y - h / 2, 6, h);
        x.fillStyle = '#ffffff';
        x.fillText(o.titleText.trim(), W / 2, y + 1);
        x.globalAlpha = 1;
      }
      x.restore();
    }

    function draw() {
      const [cx, cy, cw, ch] = crop();
      frameNo++;
      let cut = null;
      if (needsSegmenter() && segState === 'ready') { segment(cx, cy, cw, ch); if (haveMask && segState === 'ready') cut = mask; }
      if (o.bg === 'green') keyOut(cx, cy, cw, ch);
      if (o.bg === 'green') {
        drawBackground(bx, cx, cy, cw, ch);
        bx.drawImage(person, 0, 0, W, H);
      } else if (cut) {
        drawBackground(bx, cx, cy, cw, ch);
        if (person.width !== W || person.height !== H) { person.width = W; person.height = H; }
        px.globalCompositeOperation = 'source-over';
        px.clearRect(0, 0, W, H);
        px.drawImage(video, cx, cy, cw, ch, 0, 0, W, H);
        px.globalCompositeOperation = 'destination-in';
        px.drawImage(cut, 0, 0, W, H);
        px.globalCompositeOperation = 'source-over';
        bx.drawImage(person, 0, 0);
      } else {
        bx.drawImage(video, cx, cy, cw, ch, 0, 0, W, H);
      }
      ox.drawImage(base, 0, 0);
      brand(ox);
      if (mirror) {
        vx.setTransform(-1, 0, 0, 1, W, 0);
        vx.drawImage(base, 0, 0);
        vx.setTransform(1, 0, 0, 1, 0, 0);
        brand(vx);
      } else {
        vx.drawImage(out, 0, 0);
      }
    }

    function tick() {
      if (!running) return;
      if (video && video.readyState >= 2 && video.videoWidth && needsCanvas()) {
        try { draw(); } catch (err) { console.error('recorder effects:', err); }
      }
      schedule();
    }
    function schedule() {
      usingVfc = !!(video && video.requestVideoFrameCallback);
      handle = usingVfc ? video.requestVideoFrameCallback(tick) : requestAnimationFrame(tick);
    }

    return {
      view, out, OUT,
      set, needsCanvas, needsSegmenter,
      get options() { return { ...o }; },
      segmenterState: () => ({ state: segState, error: segError, delegate: segDelegate, ms: Math.round(segCost) }),
      setVideo(v) { video = v; },
      // The recorded size: 720×720 (square), 720×1280 (9:16) or 1280×720 (16:9); set before start()
      setSize(w, h) {
        if (w === W && h === H) return;
        W = w; H = h;
        [out, view, base, person].forEach(c => { c.width = W; c.height = H; });
        [ox, vx, bx, px].forEach(c => { c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high'; });
        keyScale = 1; keyCost = 0; haveMask = false; prevAlpha.fill(0);
      },
      get size() { return [W, H]; },
      setMirror(b) { mirror = !!b; },
      setBackground(c) { bgImage = c; },
      setLogo(c) { logo = c; },
      setTitleAlpha(fn) { titleAlpha = fn; },
      onStatus(fn) { onStatus = fn || (() => {}); },
      start() {
        if (running) return;
        running = true; haveMask = false; prevAlpha.fill(0); keyCost = 0; keyScale = 1;
        schedule();
      },
      stop() {
        running = false;
        if (usingVfc && video && video.cancelVideoFrameCallback) video.cancelVideoFrameCallback(handle);
        else cancelAnimationFrame(handle);
      },
      stream(fps) { return out.captureStream(fps || 30); },
    };
  }

  window.AdminRecorderFx = { supported, create, EXAMPLES, paintExample, fileToCanvas, drawCover, OUT };
})();
