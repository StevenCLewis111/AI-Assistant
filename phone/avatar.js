// Scarlett's animated avatar: an original character drawn from smooth shapes and animated live (no video, no images).
// The same drawing runs in the PC window (ui/avatar.py): every shape is a list of points joined with the same curves
// Tk uses for smooth=True (quadratic curves through the midpoints), so both look alike.
//
//   Avatar.mount(canvas)      start drawing into a <canvas>
//   Avatar.setState(s)        idle | listen | think | speak | happy | error | confirm
//   Avatar.speaking(on)       mouth moves while true;  Avatar.pulse() = a syllable (call on each spoken word)
//   Avatar.setLook({hair, eyes, skin, outfit})       colours (#rrggbb)
//   Avatar.react()            a little happy bounce (when tapped)
"use strict";
(function () {
  const W = 240, H = 280;
  const LOOK = { hair: "#b3122e", eyes: "#2fbf71", skin: "#f2c9a8", outfit: "#28498c" };
  let look = Object.assign({}, LOOK);

  // ---------------------------------------------------------------- colours
  function hex(c) { const n = parseInt(c.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function shade(c, f) {           // f < 0 darker, f > 0 lighter
    const [r, g, b] = hex(c), t = f < 0 ? 0 : 255, p = Math.abs(f);
    return "#" + [r, g, b].map((v) => Math.round((t - v) * p + v).toString(16).padStart(2, "0")).join("");
  }

  // ---------------------------------------------------------------- geometry helpers
  const mirror = (pts) => pts.map(([x, y]) => [W - x, y]).reverse();
  const sym = (right) => right.concat(mirror(right));                       // right half + its mirror = a symmetric shape
  function ellipse(cx, cy, rx, ry, n = 14) {
    const out = [];
    for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2; out.push([cx + rx * Math.cos(a), cy + ry * Math.sin(a)]); }
    return out;
  }
  function xform(pts, k) {                                                 // rotate about a pivot, then move
    const c = Math.cos(k.rot), s = Math.sin(k.rot);
    return pts.map(([x, y]) => {
      const dx = x - k.px, dy = y - k.py;
      return [k.px + dx * c - dy * s + k.dx, k.py + dx * s + dy * c + k.dy];
    });
  }

  // ---------------------------------------------------------------- the character, as shapes for one moment
  // p: tilt (radians), hx/hy head offset, breathe, gx/gy gaze, open (eyes 0..1), brow, browTilt, mouth (0..1), smile (-1..1),
  //    sway (hair), blush (0..1), mic (colour of the headset light), dots (thinking dots 0..1 phase or -1)
  function shapes(p) {
    const L = look, out = [];
    const skinD = shade(L.skin, -0.18), hairD = shade(L.hair, -0.35), hairL = shade(L.hair, 0.18);
    const head = { rot: p.tilt, px: 120, py: 190, dx: p.hx, dy: p.hy + p.breathe * 0.5 };
    const add = (pts, o) => out.push(Object.assign({ pts, closed: true, smooth: true }, o));
    const H_ = (pts) => xform(pts, head);

    // back hair (sways a little behind the head)
    const back = sym([[120, 34], [158, 40], [186, 66], [198, 108], [200, 160], [204, 214], [196, 246], [178, 252], [166, 236], [146, 232]])
      .map(([x, y]) => [x + p.sway * Math.max(0, (y - 120) / 130) * 7, y]);
    add(H_(back), { fill: hairD });
    // body: shoulders and top, with a collar (breathing lifts them a touch)
    const by = -p.breathe;
    // neck (behind the top)
    add([[106, 168], [106, 168], [105, 206], [120, 214], [135, 206], [134, 168], [134, 168]].map(([x, y]) => [x, y + by * 0.6]),
      { fill: skinD, smooth: false });
    add([[18, 280], [18, 280], [26, 238], [58, 214], [98, 201], [120, 211], [142, 201], [182, 214], [214, 238], [222, 280], [222, 280]]
      .map(([x, y]) => [x, y + (y < 270 ? by : 0)]), { fill: L.outfit });
    add([[97, 200], [97, 200], [120, 228], [143, 200], [143, 200], [120, 215]].map(([x, y]) => [x, y + by]),
      { fill: shade(L.outfit, 0.28), smooth: false });
    // face
    add(H_(sym([[120, 58], [150, 62], [168, 84], [172, 116], [166, 146], [152, 168], [134, 182], [120, 185]])), { fill: L.skin });
    // cheeks
    if (p.blush > 0.02) for (const cx of [92, 148]) add(H_(ellipse(cx, 150, 11, 6, 10)), { fill: "#ff6f8a", alpha: 0.35 * p.blush });
    // eyes
    for (const side of [-1, 1]) {
      const cx = 120 + side * 22, cy = 124, op = Math.max(0, Math.min(1, p.open));
      if (op > 0.12) {
        const h = 9.5 * op;
        add(H_([[cx - 14, cy + 1], [cx - 7, cy - h], [cx + 7, cy - h], [cx + 14, cy + 1], [cx + 7, cy + h * 0.75], [cx - 7, cy + h * 0.75]]),
          { fill: "#ffffff" });
        const ix = cx + p.gx, iy = cy + p.gy * 0.8 + 1, r = Math.min(7.2, 2 + h * 0.75);
        add(H_(ellipse(ix, iy, r * 0.92, r, 12)), { fill: L.eyes });
        add(H_(ellipse(ix, iy, r * 0.45, r * 0.5, 10)), { fill: "#1a1020" });
        add(H_(ellipse(ix - 2.2, iy - 2.6, 1.9, 1.9, 8)), { fill: "#ffffff" });
        // upper lashes, with a flick at the outer corner
        const o = side;
        out.push({ pts: H_([[cx - 15 * o, cy + 2], [cx - 7 * o, cy - h - 1.5], [cx + 7 * o, cy - h - 1.5], [cx + 15 * o, cy - 1], [cx + 19 * o, cy - 5]]),
          closed: false, smooth: true, line: "#2a1418", width: 2.6 });
      } else {
        out.push({ pts: H_([[cx - 14, cy + 1], [cx, cy + 5], [cx + 14, cy + 1]]), closed: false, smooth: true, line: "#2a1418", width: 2.6 });
      }
      // brows
      const b = cy - 17 - p.brow, inner = side * -1;
      out.push({ pts: H_([[cx - 12 * inner * -1, b + 2 - p.browTilt * 0], [cx, b - 2], [cx + 12 * inner * -1, b + 1 - p.browTilt * 3.5]].map(([x, y], i) =>
        [x, y + (i === 2 ? 0 : 0)])), closed: false, smooth: true, line: hairD, width: 3.2 });
    }
    // nose
    out.push({ pts: H_([[121, 132], [117, 148], [123, 150]]), closed: false, smooth: true, line: skinD, width: 1.8 });
    // mouth
    const s = p.smile, m = Math.max(0, p.mouth), my = 163;
    const lc = [106 - s * 1.5, my - s * 4], rc = [134 + s * 1.5, my - s * 4];
    if (m > 0.06) {
      const top = [120, my - 1.5 + m * 1.5 - s * 1], bot = [120, my + 3 + m * 13 + s * 2];
      add(H_([lc, [113, top[1] - 0.5], top, [127, top[1] - 0.5], rc, [128, bot[1] - 1], bot, [112, bot[1] - 1]]),
        { fill: "#5b1622", line: "#a8434f", width: 1.4 });
      if (m > 0.3) add(H_([[112, top[1] + 0.6], [128, top[1] + 0.6], [127, top[1] + 3.4], [113, top[1] + 3.4]]), { fill: "#fbf3ee", smooth: false });
      if (m > 0.45) add(H_(ellipse(120, bot[1] - 3, 5, 2.4, 8)), { fill: "#d4606d" });
    } else {
      out.push({ pts: H_([lc, [113, my + s * 3.2], [127, my + s * 3.2], rc]), closed: false, smooth: true, line: "#a8434f", width: 2.4 });
    }
    // front hair: a side-swept fringe and two locks framing the face
    add(H_([[62, 118], [62, 86], [80, 56], [112, 40], [150, 44], [176, 66], [182, 100], [180, 124], [172, 104], [160, 84], [140, 80],
            [124, 70], [104, 86], [84, 98], [74, 112]]), { fill: L.hair });
    add(H_([[140, 79], [152, 82], [162, 96], [164, 86], [156, 72]]), { fill: hairL });
    add(H_([[64, 104], [70, 132], [68, 172], [62, 196], [56, 168], [56, 130]]).map(([x, y]) => [x + p.sway * Math.max(0, (y - 120) / 80) * 3, y]),
      { fill: L.hair });
    add(H_([[176, 104], [182, 132], [186, 170], [192, 194], [174, 172], [170, 130]]).map(([x, y]) => [x + p.sway * Math.max(0, (y - 120) / 80) * 3, y]),
      { fill: L.hair });
    // headset: band, ear cup, mic boom and its light
    out.push({ pts: H_([[58, 128], [56, 70], [120, 26], [184, 70], [182, 128]]), closed: false, smooth: true, line: "#262b3d", width: 4 });
    add(H_(ellipse(58, 132, 9, 13, 12)), { fill: "#262b3d", line: "#11151f", width: 1.5 });
    out.push({ pts: H_([[60, 140], [66, 166], [84, 176], [96, 174]]), closed: false, smooth: true, line: "#262b3d", width: 3 });
    add(H_(ellipse(98, 173, 4.2, 3.4, 10)), { fill: p.mic, line: "#11151f", width: 1 });
    if (p.micGlow > 0.02) add(H_(ellipse(98, 173, 9, 8, 12)), { fill: p.mic, alpha: 0.28 * p.micGlow });
    // thinking dots
    if (p.dots >= 0) for (let i = 0; i < 3; i++) {
      const a = Math.max(0, Math.sin(p.dots * Math.PI * 2 - i * 0.9));
      add(ellipse(190 + i * 13, 44 - i * 7 - a * 4, 4 + a * 1.5, 4 + a * 1.5, 10), { fill: "#f5c400", alpha: 0.35 + 0.65 * a });
    }
    return out;
  }

  // ---------------------------------------------------------------- what she does over time
  const MIC = { idle: "#6b7280", listen: "#22e05a", think: "#f5c400", speak: "#3b82f6", happy: "#22e05a", error: "#d9374b", confirm: "#f5c400" };
  const now = () => performance.now() / 1000;
  const S = { state: "idle", since: now(), talking: false, pulse: 0, blinkAt: now() + 2, blinkT: -1, gazeAt: 0, gx: 0, gy: 0,
              tgx: 0, tgy: 0, bounce: -9, lastBounce: 0 };
  const P = { tilt: 0, hx: 0, hy: 0, breathe: 0, gx: 0, gy: 0, open: 1, brow: 0, browTilt: 0, mouth: 0, smile: 0.35, sway: 0, blush: 0.4,
              mic: MIC.idle, micGlow: 0, dots: -1 };
  const ease = (cur, target, rate, dt) => cur + (target - cur) * Math.min(1, dt * rate);

  function step(t, dt) {
    const st = S.state, since = t - S.since;
    // blinking: every 2-6 s, sometimes twice
    if (t >= S.blinkAt && S.blinkT < 0) { S.blinkT = 0; }
    if (S.blinkT >= 0) {
      S.blinkT += dt; const k = S.blinkT / 0.16;
      P.open = k < 0.5 ? 1 - k * 2 : Math.min(1, (k - 0.5) * 2);
      if (k >= 1) { S.blinkT = -1; P.open = 1; S.blinkAt = t + (Math.random() < 0.15 ? 0.25 : 2 + Math.random() * 4); }
    }
    // where she looks
    if (t >= S.gazeAt) {
      S.gazeAt = t + 0.8 + Math.random() * 2.6;
      if (st === "think") { S.tgx = -3.2 + Math.random() * 1.2; S.tgy = -4; }
      else if (st === "listen" || st === "confirm") { S.tgx = (Math.random() - 0.5) * 1.2; S.tgy = 0; }
      else { S.tgx = (Math.random() - 0.5) * 6; S.tgy = (Math.random() - 0.5) * 3; }
    }
    P.gx = ease(P.gx, S.tgx, 14, dt); P.gy = ease(P.gy, S.tgy, 14, dt);
    // head and body
    const want = { idle: 0, listen: 0.07, think: -0.06, speak: 0.015, happy: 0.03, error: -0.03, confirm: 0.08 }[st] || 0;
    const nod = st === "listen" ? Math.sin(t * 2.2) * 1.2 : 0;
    P.tilt = ease(P.tilt, want + Math.sin(t * 0.37) * 0.035 + (S.talking ? Math.sin(t * 2.1) * 0.02 : 0), 3, dt);
    P.hx = ease(P.hx, Math.sin(t * 0.5) * 2.2, 3, dt);
    let bounce = 0;
    if (t - S.bounce >= 0 && t - S.bounce < 1.1) bounce = -Math.abs(Math.sin((t - S.bounce) * 8.5)) * 5 * (1 - (t - S.bounce) / 1.1);
    P.hy = ease(P.hy - S.lastBounce, Math.sin(t * 0.8) * 0.8 + nod, 6, dt) + bounce; S.lastBounce = bounce;
    P.breathe = Math.sin(t * 1.7) * 1.3;
    P.sway = ease(P.sway, -P.tilt * 18 + Math.sin(t * 0.9) * 0.4, 2.2, dt);
    // face
    const brow = { idle: 0, listen: 2.5, think: 3.5, speak: 1, happy: 2, error: 1.5, confirm: 4 }[st] || 0;
    const browTilt = { error: 1, think: 0.5, confirm: -0.4 }[st] || 0;
    const smile = { idle: 0.35, listen: 0.5, think: 0.05, speak: 0.4, happy: 0.95, error: -0.45, confirm: 0.15 }[st] || 0.3;
    P.brow = ease(P.brow, brow + (S.talking ? Math.max(0, Math.sin(t * 3.1)) * 1.2 : 0), 6, dt);
    P.browTilt = ease(P.browTilt, browTilt, 5, dt);
    P.smile = ease(P.smile, smile, 4, dt);
    P.blush = ease(P.blush, st === "happy" ? 0.9 : 0.4, 3, dt);
    // mouth: syllables while talking (bigger on each spoken word)
    S.pulse = Math.max(0, S.pulse - dt * 4);
    const syl = S.talking ? 0.12 + 0.5 * Math.abs(Math.sin(t * 10.5 + Math.sin(t * 3.7) * 2)) * (0.6 + 0.4 * Math.sin(t * 2.3)) : 0;
    P.mouth = ease(P.mouth, Math.max(syl, S.pulse * 0.75), 22, dt);
    // headset light and thinking dots
    P.mic = MIC[st] || MIC.idle;
    P.micGlow = st === "listen" ? 0.5 + 0.5 * Math.sin(t * 6) : st === "speak" ? 0.4 : 0;
    P.dots = st === "think" ? (t * 0.9) % 1 : -1;
    if (st === "happy" && since > 2.2) setState("idle");
  }

  // ---------------------------------------------------------------- drawing (canvas)
  function path(ctx, pts, closed, smooth) {
    const n = pts.length; if (n < 2) return;
    const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    ctx.beginPath();
    if (!smooth) { ctx.moveTo(...pts[0]); for (let i = 1; i < n; i++) ctx.lineTo(...pts[i]); if (closed) ctx.closePath(); return; }
    if (closed) {
      const start = mid(pts[n - 1], pts[0]); ctx.moveTo(...start);
      for (let i = 0; i < n; i++) ctx.quadraticCurveTo(...pts[i], ...mid(pts[i], pts[(i + 1) % n]));
      ctx.closePath();
    } else {
      ctx.moveTo(...pts[0]);
      if (n === 2) { ctx.lineTo(...pts[1]); return; }
      for (let i = 1; i < n - 1; i++) ctx.quadraticCurveTo(...pts[i], ...(i === n - 2 ? pts[n - 1] : mid(pts[i], pts[i + 1])));
    }
  }
  function draw(ctx, list) {
    ctx.lineJoin = "round"; ctx.lineCap = "round";
    for (const s of list) {
      ctx.globalAlpha = s.alpha == null ? 1 : s.alpha;
      path(ctx, s.pts, s.closed, s.smooth);
      if (s.fill) { ctx.fillStyle = s.fill; ctx.fill(); }
      if (s.line) { ctx.strokeStyle = s.line; ctx.lineWidth = s.width || 1; ctx.stroke(); }
    }
    ctx.globalAlpha = 1;
  }

  let canvas = null, last = 0, running = false;
  function frame() {
    if (!canvas || !running) return;
    const t = now(), dt = Math.min(0.05, last ? t - last : 0.016); last = t;
    step(t, dt);
    const dpr = window.devicePixelRatio || 1, cw = canvas.clientWidth, ch = canvas.clientHeight;
    if (canvas.width !== Math.round(cw * dpr) || canvas.height !== Math.round(ch * dpr)) { canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr); }
    const ctx = canvas.getContext("2d"), k = Math.min(cw / W, ch / H);
    ctx.setTransform(dpr * k, 0, 0, dpr * k, dpr * (cw - W * k) / 2, dpr * (ch - H * k));
    ctx.clearRect(-W, -H, W * 3, H * 3);
    draw(ctx, shapes(P));
    requestAnimationFrame(frame);
  }
  function setState(s) {
    if (s === "ready") s = "idle";
    if (s !== S.state) { S.state = s; S.since = now(); S.gazeAt = 0; if (s === "happy") S.bounce = now(); }
  }

  window.Avatar = {
    mount(c) { canvas = c; if (!running) { running = true; requestAnimationFrame(frame); } },
    stop() { running = false; },
    setState,
    speaking(on) { S.talking = !!on; },
    pulse() { S.pulse = 1; },
    react() { S.bounce = now(); S.blinkAt = now(); },
    setLook(l) { look = Object.assign({}, LOOK, l || {}); },
    look: () => Object.assign({}, look),
    DEFAULT: LOOK,
    _shapes: shapes, _P: P, _step: step,                        // for tests and screenshots
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden && canvas && running) { last = 0; requestAnimationFrame(frame); } });
})();
