// Ties it together: time, camera, buttons.
(function () {
  const $ = (id) => document.getElementById(id);
  const canvas = $('scene');
  const END = 13;          // seconds until the flower is fully open
  const REEL = 15;         // length of a saved reel
  let renderer;
  try {
    renderer = new Renderer(canvas);
    renderer.setFlower(FLOWER_GLSL);
  } catch (err) {
    $('where').textContent = 'Cannot draw the flower';
    $('status').textContent = err.message;
    $('status').className = 'bad';
    document.querySelector('nav').hidden = true;
    return;
  }
  const panel = new CodePanel(FLOWER_GLSL, (code) => renderer.setFlower(code));
  const reel = new ReelRecorder();

  // ?t=8 freezes the animation at 8 seconds. Handy for screenshots.
  const frozen = new URLSearchParams(location.search).get('t');
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let T = calm ? END : 0, clock = 0, last = 0, recording = false;
  const cam = { yaw: 0.35, pitch: 0.66, zoom: 1, spin: 0 };
  let ripple = [0, 0, -99];

  function view() {
    const tall = recording || innerHeight > innerWidth;
    const open = !$('panel').classList.contains('off') || recording;
    // The view starts low on the stem and rises as the flower opens.
    const rise = Math.min(1, Math.max(0, (T - 2) / 8)), s = rise * rise * (3 - 2 * rise);
    const aspect = canvas.width / canvas.height;
    return {
      yaw: cam.yaw, pitch: cam.pitch - 0.46 * (1 - s), dist: 5.0 / cam.zoom,
      fit: tall ? Math.min(1, aspect * 1.32) : Math.min(1.12, aspect * 0.62),
      shift: tall ? [0, open ? 0.26 : 0.05] : [open ? 0.40 : 0, -0.04],
      ripple,
    };
  }

  function size() {
    if (recording) return renderer.resize(1080, 1920);
    const dpr = Math.min(devicePixelRatio || 1, 1.5);
    renderer.resize(Math.max(1, Math.round(innerWidth * dpr)), Math.max(1, Math.round(innerHeight * dpr)));
  }

  // Watches the frame rate and thins the points out if the computer struggles.
  let slow = 0, fast = 0;
  function tune(dt) {
    if (recording || frozen !== null) return;
    if (dt > 1 / 28) { slow++; fast = 0; } else { fast++; slow = Math.max(0, slow - 1); }
    if (slow > 20 && renderer.detail > 0.3) { renderer.detail = Math.max(0.3, renderer.detail * 0.8); slow = 0; }
    if (fast > 900 && renderer.detail < 1) { renderer.detail = Math.min(1, renderer.detail * 1.1); fast = 0; }
  }

  function step(now) {
    const raw = last ? (now - last) / 1000 : 0, dt = Math.min(raw, recording ? 0.25 : 0.1);
    last = now;
    if (raw && raw < 0.5) tune(raw);
    clock += dt;
    if (frozen !== null) T = Number(frozen) || 0;
    else if (!panel.busy) T += dt;
    if (frozen === null) cam.yaw += dt * (calm ? 0 : 0.10) + cam.spin;
    cam.spin *= 0.92;
    size();
    renderer.draw(Math.min(T, END + 5), clock, view());
    panel.update(T);
    if (recording) {
      const a = panel.at(T);
      reel.frame(canvas, panel.source.slice(0, a.chars), a.name);
      if (T >= REEL) finish();
    }
    requestAnimationFrame(step);
  }

  function finish() {
    recording = false;
    reel.stop();
    for (const b of document.querySelectorAll('nav button')) b.disabled = false;
    $('record').textContent = 'Save reel';
  }

  $('replay').onclick = () => { $('edit').blur(); T = 0; };
  $('toggle').onclick = () => {
    const off = $('panel').classList.toggle('off');
    $('toggle').setAttribute('aria-pressed', String(!off));
  };
  if (!reel.type) $('record').hidden = true;
  $('record').onclick = () => {
    $('edit').blur();
    T = 0;
    cam.zoom = 1;
    recording = true;
    for (const b of document.querySelectorAll('nav button')) b.disabled = true;
    $('record').textContent = 'Recording, keep this tab open';
    size();
    reel.start();
  };
  for (const b of document.querySelectorAll('[data-tint]')) b.onclick = () => {
    renderer.tint = b.dataset.tint;
    for (const o of document.querySelectorAll('[data-tint]')) o.setAttribute('aria-pressed', String(o === b));
  };

  // Drag to turn, tap to ripple the water, scroll or pinch to zoom.
  const fingers = new Map();
  let moved = 0, gap = 0;
  const zoom = (k) => { cam.zoom = Math.min(2.4, Math.max(0.6, cam.zoom * k)); };
  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId);
    fingers.set(e.pointerId, [e.clientX, e.clientY]);
    moved = 0; gap = 0;
  });
  canvas.addEventListener('pointermove', (e) => {
    const p = fingers.get(e.pointerId);
    if (!p || recording) return;
    const dx = e.clientX - p[0], dy = e.clientY - p[1];
    fingers.set(e.pointerId, [e.clientX, e.clientY]);
    moved += Math.abs(dx) + Math.abs(dy);
    if (fingers.size === 2) {
      const [a, b] = [...fingers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (gap) zoom(d / gap);
      gap = d;
      return;
    }
    cam.yaw -= dx * 0.006;
    cam.spin = -dx * 0.0012;
    cam.pitch = Math.min(1.35, Math.max(0.1, cam.pitch + dy * 0.005));
  });
  const up = (e) => {
    if (fingers.size === 1 && moved < 6 && e.type === 'pointerup') drop(e);
    fingers.delete(e.pointerId);
    gap = 0;
  };
  canvas.addEventListener('pointerup', up);
  canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('wheel', (e) => { e.preventDefault(); if (!recording) zoom(Math.exp(-e.deltaY * 0.001)); }, { passive: false });

  // Finds the spot on the water under the pointer by solving the camera matrix for x and z.
  function drop(e) {
    const M = renderer.matrix, s = view().shift, y = -0.62;
    const X = (e.clientX / innerWidth) * 2 - 1 - s[0], Y = 1 - (e.clientY / innerHeight) * 2 - s[1];
    const a = M[0] - X * M[3], b = M[8] - X * M[11], c = -(M[4] * y + M[12] - X * (M[7] * y + M[15]));
    const d = M[1] - Y * M[3], f = M[9] - Y * M[11], g = -(M[5] * y + M[13] - Y * (M[7] * y + M[15]));
    const det = a * f - b * d;
    if (Math.abs(det) > 1e-6) ripple = [(c * f - b * g) / det, (a * g - c * d) / det, clock];
  }

  document.addEventListener('visibilitychange', () => { last = 0; });
  requestAnimationFrame(step);
})();
