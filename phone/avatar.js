// Scarlett's animated avatar: an original full-body character drawn from smooth shapes and animated live (no video, no images).
// The same drawing runs in the PC window (ui/avatar_model.py): every shape is a list of points joined with the same curves
// Tk uses for smooth=True (quadratic curves through the midpoints), and a test checks both produce identical shapes.
//
//   Avatar.mount(canvas)      start drawing into a <canvas>
//   Avatar.setState(s)        idle | listen | think | work | speak | happy | error | confirm | wave
//   Avatar.setView(v)         close (head and shoulders) | full (whole body) | auto (close-up to talk, full body otherwise)
//   Avatar.speaking(on)       mouth (and hands) move while true;  Avatar.pulse() = a syllable (call on each spoken word)
//   Avatar.setLook({hair, eyes, skin, outfit})       colours (#rrggbb)
//   Avatar.react()            she waves (when tapped)
"use strict";
(function () {
  const LOOK = { hair: "#b3122e", eyes: "#2fbf71", skin: "#f2c9a8", outfit: "#28498c" };
  const LEGS = "#2b2f3f", SHOES = "#1b1d27";
  const VIEWS = { close: [0, 4, 240, 280], full: [-60, 0, 300, 690] };     // what the camera frames: x0, y0, x1, y1
  let look = Object.assign({}, LOOK);

  // ---------------------------------------------------------------- colours
  function hex(c) { const n = parseInt(c.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function shade(c, f) {           // f < 0 darker, f > 0 lighter
    const [r, g, b] = hex(c), t = f < 0 ? 0 : 255, p = Math.abs(f);
    return "#" + [r, g, b].map((v) => Math.round((t - v) * p + v).toString(16).padStart(2, "0")).join("");
  }

  // ---------------------------------------------------------------- geometry helpers
  const mirror = (pts) => pts.map(([x, y]) => [240 - x, y]).reverse();
  const sym = (right) => right.concat(mirror(right));                       // right half + its mirror = a symmetric shape
  function ellipse(cx, cy, rx, ry, n = 14) {
    const out = [];
    for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2; out.push([cx + rx * Math.cos(a), cy + ry * Math.sin(a)]); }
    return out;
  }
  // a limb direction: angle 0 points down, pi/2 points outward (away from the body), pi up, -pi/2 across the body
  const dir = (a, side) => [Math.sin(a) * side, Math.cos(a)];

  // ---------------------------------------------------------------- the character, as shapes for one moment
  // p: tilt, hx, hy (head), rx, ry (whole body), breathe, lift (shoulders), gx, gy (gaze), open (eyes), brow, browTilt,
  //    mouth, smile, sway (hair), blush, mic, micGlow, dots, panel (work screen 0..1),
  //    arms: ru rf lu lf (upper arm / forearm angles, right and left), legs: rt rs lt ls (thigh / shin)
  function shapes(p) {
    const L = look, out = [];
    const skinD = shade(L.skin, -0.18), hairD = shade(L.hair, -0.35), hairL = shade(L.hair, 0.18), top = L.outfit, topD = shade(L.outfit, -0.22);
    const c = Math.cos(p.tilt), s = Math.sin(p.tilt);
    const B = (pts) => pts.map(([x, y]) => [x + p.rx, y + p.ry]);                                    // the body
    const H_ = (pts) => pts.map(([x, y]) => [120 + (x - 120) * c - (y - 190) * s + p.hx + p.rx,      // the head (tilts)
                                             190 + (x - 120) * s + (y - 190) * c + p.hy + p.ry + p.breathe * 0.5]);
    const add = (pts, o) => out.push(Object.assign({ pts, closed: true, smooth: true }, o));
    const line = (pts, col, w) => out.push({ pts, closed: false, smooth: true, line: col, width: w });
    const by = -p.breathe, sl = p.lift;

    // back hair (sways a little behind the head)
    add(H_(sym([[120, 34], [158, 40], [186, 66], [198, 108], [200, 160], [204, 214], [196, 246], [178, 252], [166, 236], [146, 232]])
      .map(([x, y]) => [x + p.sway * Math.max(0, (y - 120) / 130) * 7, y])), { fill: hairD });
    // legs: thigh and shin as thick strokes, then shoes
    const legs = [[1, 143, p.rt, p.rs], [-1, 97, p.lt, p.ls]];
    for (const [side, hx, at, as] of legs) {
      const hip = [hx, 392], d1 = dir(at, side), knee = [hip[0] + d1[0] * 136, hip[1] + d1[1] * 136];
      const d2 = dir(as, side), ankle = [knee[0] + d2[0] * 132, knee[1] + d2[1] * 132];
      out.push({ pts: B([hip, knee]), closed: false, smooth: false, line: LEGS, width: 34 });
      out.push({ pts: B([knee, ankle]), closed: false, smooth: false, line: LEGS, width: 28 });
      add(B(ellipse(ankle[0] + side * 8, ankle[1] + 10, 24, 12, 14)), { fill: SHOES });
      line(B([[ankle[0] + side * 8 - 21, ankle[1] + 18], [ankle[0] + side * 8, ankle[1] + 22], [ankle[0] + side * 8 + 21, ankle[1] + 18]]), "#4a4f63", 2);
    }
    add(B([[68, 362], [172, 362], [178, 398], [152, 412], [120, 404], [88, 412], [62, 398]]), { fill: LEGS });       // hips
    // neck, then the top (shoulders rise with each breath and a shrug)
    add(B([[106, 168], [106, 168], [105, 206], [120, 214], [135, 206], [134, 168], [134, 168]].map(([x, y]) => [x, y + by * 0.6])),
      { fill: skinD, smooth: false });
    add(B(sym([[120, 211], [142, 201], [170, 207], [184, 222], [180, 262], [170, 300], [166, 338], [172, 370], [120, 376]])
      .map(([x, y]) => [x, y + (y < 250 ? by + sl : 0)])), { fill: top });
    add(B([[97, 200], [97, 200], [120, 228], [143, 200], [143, 200], [120, 215]].map(([x, y]) => [x, y + by + sl])),
      { fill: shade(top, 0.28), smooth: false });
    line(B([[70, 366], [120, 370], [170, 366]]), "#1b1d27", 5);                                     // belt
    // face
    add(H_(sym([[120, 58], [150, 62], [168, 84], [172, 116], [166, 146], [152, 168], [134, 182], [120, 185]])), { fill: L.skin });
    if (p.blush > 0.02) for (const cx of [92, 148]) add(H_(ellipse(cx, 150, 11, 6, 10)), { fill: "#ff6f8a", alpha: 0.35 * p.blush });
    // eyes and brows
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
        const o = side;
        line(H_([[cx - 15 * o, cy + 2], [cx - 7 * o, cy - h - 1.5], [cx + 7 * o, cy - h - 1.5], [cx + 15 * o, cy - 1], [cx + 19 * o, cy - 5]]), "#2a1418", 2.6);
      } else {
        line(H_([[cx - 14, cy + 1], [cx, cy + 5], [cx + 14, cy + 1]]), "#2a1418", 2.6);
      }
      const b = cy - 17 - p.brow;
      line(H_([[cx - 12 * side, b + 2], [cx, b - 2], [cx + 12 * side, b + 1 - p.browTilt * 3.5]]), hairD, 3.2);
    }
    line(H_([[121, 132], [117, 148], [123, 150]]), skinD, 1.8);                                      // nose
    // mouth
    const sm = p.smile, m = Math.max(0, p.mouth), my = 163;
    const lc = [106 - sm * 1.5, my - sm * 4], rc = [134 + sm * 1.5, my - sm * 4];
    if (m > 0.06) {
      const tp = [120, my - 1.5 + m * 1.5 - sm], bt = [120, my + 3 + m * 13 + sm * 2];
      add(H_([lc, [113, tp[1] - 0.5], tp, [127, tp[1] - 0.5], rc, [128, bt[1] - 1], bt, [112, bt[1] - 1]]), { fill: "#5b1622", line: "#a8434f", width: 1.4 });
      if (m > 0.3) add(H_([[112, tp[1] + 0.6], [128, tp[1] + 0.6], [127, tp[1] + 3.4], [113, tp[1] + 3.4]]), { fill: "#fbf3ee", smooth: false });
      if (m > 0.45) add(H_(ellipse(120, bt[1] - 3, 5, 2.4, 8)), { fill: "#d4606d" });
    } else {
      line(H_([lc, [113, my + sm * 3.2], [127, my + sm * 3.2], rc]), "#a8434f", 2.4);
    }
    // front hair: a side-swept fringe and two locks framing the face
    add(H_([[62, 118], [62, 86], [80, 56], [112, 40], [150, 44], [176, 66], [182, 100], [180, 124], [172, 104], [160, 84], [140, 80],
            [124, 70], [104, 86], [84, 98], [74, 112]]), { fill: L.hair });
    add(H_([[140, 79], [152, 82], [162, 96], [164, 86], [156, 72]]), { fill: hairL });
    const lock = (pts) => H_(pts).map(([x, y]) => [x + p.sway * Math.max(0, (y - 120 - p.ry) / 80) * 3, y]);
    add(lock([[64, 104], [70, 132], [68, 172], [62, 196], [56, 168], [56, 130]]), { fill: L.hair });
    add(lock([[176, 104], [182, 132], [186, 170], [192, 194], [174, 172], [170, 130]]), { fill: L.hair });
    // headset: band, ear cup, mic boom and its light
    line(H_([[58, 128], [56, 70], [120, 26], [184, 70], [182, 128]]), "#262b3d", 4);
    add(H_(ellipse(58, 132, 9, 13, 12)), { fill: "#262b3d", line: "#11151f", width: 1.5 });
    line(H_([[60, 140], [66, 166], [84, 176], [96, 174]]), "#262b3d", 3);
    add(H_(ellipse(98, 173, 4.2, 3.4, 10)), { fill: p.mic, line: "#11151f", width: 1 });
    if (p.micGlow > 0.02) add(H_(ellipse(98, 173, 9, 8, 12)), { fill: p.mic, alpha: 0.28 * p.micGlow });
    // the glowing screen she types on while she works
    if (p.panel > 0.03) {
      add(B([[46, 352], [194, 352], [182, 300], [58, 300]]), { fill: "#22e05a", alpha: 0.16 * p.panel, line: "#22e05a", width: 1.5, smooth: false });
      for (let i = 0; i < 3; i++) line(B([[72 + i * 4, 314 + i * 11], [150 - i * 18, 314 + i * 11]]), "#22e05a", 2);
    }
    // arms: sleeve (upper arm), sleeve (forearm), hand
    for (const [side, sx, ua, fa] of [[1, 172, p.ru, p.rf], [-1, 68, p.lu, p.lf]]) {
      const sh = [sx, 216 + by + sl], d1 = dir(ua, side), el = [sh[0] + d1[0] * 78, sh[1] + d1[1] * 78];
      const d2 = dir(fa, side), wr = [el[0] + d2[0] * 70, el[1] + d2[1] * 70], hd = [wr[0] + d2[0] * 9, wr[1] + d2[1] * 9];
      out.push({ pts: B([sh, el]), closed: false, smooth: false, line: top, width: 25 });
      out.push({ pts: B([el, wr]), closed: false, smooth: false, line: top, width: 21 });
      out.push({ pts: B([[el[0] + d2[0] * 58, el[1] + d2[1] * 58], wr]), closed: false, smooth: false, line: topD, width: 22 });   // cuff
      add(B(ellipse(hd[0], hd[1], 10.5, 11.5, 12)), { fill: L.skin, line: skinD, width: 1.2 });
    }
    // thinking dots
    if (p.dots >= 0) for (let i = 0; i < 3; i++) {
      const a = Math.max(0, Math.sin(p.dots * Math.PI * 2 - i * 0.9));
      add(B(ellipse(190 + i * 13, 44 - i * 7 - a * 4, 4 + a * 1.5, 4 + a * 1.5, 10)), { fill: "#f5c400", alpha: 0.35 + 0.65 * a });
    }
    return out;
  }

  // ---------------------------------------------------------------- poses: where her arms go in each state
  // [ru, rf, lu, lf] for right and left arm (upper arm, forearm), in the angle convention of dir()
  function pose(st, t, talking) {
    switch (st) {
      case "wave": return [2.25, 2.85 + Math.sin(t * 9) * 0.38, 0.12, 0.05];
      case "think": return [-1.05, 2.75, 0.2, -1.45];                                   // hand on chin, other arm across the waist
      case "work": return [0.18, -1.15 + Math.sin(t * 13) * 0.08, 0.18, -1.15 + Math.sin(t * 11 + 1) * 0.08];
      case "listen": return [0.08, -0.78, 0.08, -0.78];                                 // hands together in front
      case "confirm": return [0.3, 2.75, 0.12, 0.05];                                   // palm raised
      case "happy": return [2.5, 2.8 + Math.sin(t * 7) * 0.1, 2.5, 2.8 + Math.sin(t * 7 + 1) * 0.1];
      case "error": return [0.28, 1.95, 0.28, 1.95];                                    // shrug: elbows in, palms up
      case "speak":
        return talking ? [0.22, -0.62 + Math.sin(t * 2.6) * 0.45, 0.2, -0.38 + Math.sin(t * 2.1 + 1.3) * 0.35] : [0.14, -0.3, 0.12, 0.05];
      default: return [0.12 + Math.sin(t * 0.6) * 0.03, 0.05 + Math.sin(t * 0.6) * 0.05, 0.12 + Math.sin(t * 0.6 + 2) * 0.03, 0.05];
    }
  }

  // ---------------------------------------------------------------- what she does over time
  const MIC = { idle: "#6b7280", listen: "#22e05a", think: "#f5c400", work: "#f5c400", speak: "#3b82f6", happy: "#22e05a",
                error: "#d9374b", confirm: "#f5c400", wave: "#22e05a" };
  const CLOSE_STATES = ["speak", "listen", "confirm"];
  const now = () => performance.now() / 1000;
  const S = { state: "wave", since: now(), talking: false, pulse: 0, blinkAt: now() + 2, blinkT: -1, gazeAt: 0, tgx: 0, tgy: 0,
              bounce: -9, lastBounce: 0, view: "auto", cam: VIEWS.full.slice(), camWant: "full", camSince: 0 };
  const P = { tilt: 0, hx: 0, hy: 0, rx: 0, ry: 0, breathe: 0, lift: 0, gx: 0, gy: 0, open: 1, brow: 0, browTilt: 0, mouth: 0, smile: 0.35,
              sway: 0, blush: 0.4, mic: MIC.idle, micGlow: 0, dots: -1, panel: 0,
              ru: 0.12, rf: 0.05, lu: 0.12, lf: 0.05, rt: 0.07, rs: 0.03, lt: 0.07, ls: 0.03 };
  const ease = (cur, target, rate, dt) => cur + (target - cur) * Math.min(1, dt * rate);

  function step(t, dt) {
    const st = S.state, since = t - S.since;
    // blinking: every 2-6 s, sometimes twice
    if (t >= S.blinkAt && S.blinkT < 0) S.blinkT = 0;
    if (S.blinkT >= 0) {
      S.blinkT += dt; const k = S.blinkT / 0.16;
      P.open = k < 0.5 ? 1 - k * 2 : Math.min(1, (k - 0.5) * 2);
      if (k >= 1) { S.blinkT = -1; P.open = 1; S.blinkAt = t + (Math.random() < 0.15 ? 0.25 : 2 + Math.random() * 4); }
    }
    // where she looks
    if (t >= S.gazeAt) {
      S.gazeAt = t + 0.8 + Math.random() * 2.6;
      if (st === "think") { S.tgx = -3.2 + Math.random() * 1.2; S.tgy = -4; }
      else if (st === "work") { S.tgx = (Math.random() - 0.5) * 2; S.tgy = 3.5; }
      else if (st === "listen" || st === "confirm") { S.tgx = (Math.random() - 0.5) * 1.2; S.tgy = 0; }
      else { S.tgx = (Math.random() - 0.5) * 6; S.tgy = (Math.random() - 0.5) * 3; }
    }
    P.gx = ease(P.gx, S.tgx, 14, dt); P.gy = ease(P.gy, S.tgy, 14, dt);
    // head
    const want = { listen: 0.07, think: -0.06, work: 0.04, speak: 0.015, happy: 0.03, error: -0.08, confirm: 0.08, wave: 0.05 }[st] || 0;
    const nod = st === "listen" ? Math.sin(t * 2.2) * 1.2 : 0;
    P.tilt = ease(P.tilt, want + Math.sin(t * 0.37) * 0.035 + (S.talking ? Math.sin(t * 2.1) * 0.02 : 0), 3, dt);
    P.hx = ease(P.hx, Math.sin(t * 0.5) * 2.2, 3, dt);
    P.hy = ease(P.hy, Math.sin(t * 0.8) * 0.8 + nod + (st === "work" ? 3 : 0), 6, dt);
    // body: weight shifting from foot to foot, breathing, a jump when happy, a shrug when something failed
    const b = t - S.bounce;
    const bounce = b >= 0 && b < 1.1 ? -Math.abs(Math.sin(b * 8.5)) * 9 * (1 - b / 1.1) : 0;
    P.rx = ease(P.rx, Math.sin(t * 0.42) * 3, 2, dt);
    P.ry = ease(P.ry - S.lastBounce, 0, 6, dt) + bounce; S.lastBounce = bounce;
    P.breathe = Math.sin(t * 1.7) * 1.3;
    P.lift = ease(P.lift, st === "error" ? -7 : 0, 6, dt);
    P.sway = ease(P.sway, -P.tilt * 18 + Math.sin(t * 0.9) * 0.4, 2.2, dt);
    const shift = Math.sin(t * 0.42) * 0.025;
    P.rt = ease(P.rt, 0.07 - shift, 3, dt); P.lt = ease(P.lt, 0.07 + shift, 3, dt);
    P.rs = ease(P.rs, 0.03 - shift * 0.5, 3, dt); P.ls = ease(P.ls, 0.03 + shift * 0.5, 3, dt);
    // arms: blend towards the pose for this state
    const [ru, rf, lu, lf] = pose(st, t, S.talking);
    const ar = st === "wave" || st === "happy" ? 7 : 5;
    P.ru = ease(P.ru, ru, ar, dt); P.rf = ease(P.rf, rf, ar, dt); P.lu = ease(P.lu, lu, ar, dt); P.lf = ease(P.lf, lf, ar, dt);
    P.panel = ease(P.panel, st === "work" ? 1 : 0, 5, dt);
    // face
    const brow = { listen: 2.5, think: 3.5, work: 1, speak: 1, happy: 2, error: 3, confirm: 4, wave: 2 }[st] || 0;
    const browTilt = { error: 1, think: 0.5, confirm: -0.4 }[st] || 0;
    const smile = { idle: 0.35, listen: 0.5, think: 0.05, work: 0.15, speak: 0.4, happy: 0.95, error: -0.45, confirm: 0.15, wave: 0.85 }[st];
    P.brow = ease(P.brow, brow + (S.talking ? Math.max(0, Math.sin(t * 3.1)) * 1.2 : 0), 6, dt);
    P.browTilt = ease(P.browTilt, browTilt, 5, dt);
    P.smile = ease(P.smile, smile == null ? 0.3 : smile, 4, dt);
    P.blush = ease(P.blush, st === "happy" || st === "wave" ? 0.9 : 0.4, 3, dt);
    // mouth: syllables while talking (bigger on each spoken word)
    S.pulse = Math.max(0, S.pulse - dt * 4);
    const syl = S.talking ? 0.12 + 0.5 * Math.abs(Math.sin(t * 10.5 + Math.sin(t * 3.7) * 2)) * (0.6 + 0.4 * Math.sin(t * 2.3)) : 0;
    P.mouth = ease(P.mouth, Math.max(syl, S.pulse * 0.75), 22, dt);
    // headset light and thinking dots
    P.mic = MIC[st] || MIC.idle;
    P.micGlow = st === "listen" ? 0.5 + 0.5 * Math.sin(t * 6) : st === "speak" ? 0.4 : 0;
    P.dots = st === "think" ? (t * 0.9) % 1 : -1;
    if ((st === "happy" && since > 2.2) || (st === "wave" && since > 2.4)) setState("idle");
    // the camera: close-up to talk, whole body otherwise (in auto); a short wait stops it hopping back and forth
    const close = S.view === "close" || (S.view === "auto" && (CLOSE_STATES.includes(st) || S.talking));
    const wantCam = close ? "close" : "full";
    if (wantCam !== S.camWant) { S.camWant = wantCam; S.camSince = t; }
    const settled = S.view !== "auto" || wantCam === "close" || t - S.camSince > 1.4;
    if (settled) { const v = VIEWS[wantCam]; for (let i = 0; i < 4; i++) S.cam[i] = ease(S.cam[i], v[i], 2.6, dt); }
  }

  // ---------------------------------------------------------------- drawing (canvas)
  function path(ctx, pts, closed, smooth) {
    const n = pts.length; if (n < 2) return;
    const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    ctx.beginPath();
    if (!smooth) { ctx.moveTo(...pts[0]); for (let i = 1; i < n; i++) ctx.lineTo(...pts[i]); if (closed) ctx.closePath(); return; }
    if (closed) {
      ctx.moveTo(...mid(pts[n - 1], pts[0]));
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
  // fit the camera's rectangle into the canvas: centred across, standing on the bottom edge
  function camera(cw, ch, cam) {
    const [x0, y0, x1, y1] = cam, k = Math.min(cw / (x1 - x0), ch / (y1 - y0));
    return { k, tx: (cw - (x1 - x0) * k) / 2 - x0 * k, ty: ch - y1 * k };
  }

  let canvas = null, last = 0, running = false;
  function frame() {
    if (!canvas || !running) return;
    const t = now(), dt = Math.min(0.05, last ? t - last : 0.016); last = t;
    step(t, dt);
    const dpr = window.devicePixelRatio || 1, cw = canvas.clientWidth, ch = canvas.clientHeight;
    if (canvas.width !== Math.round(cw * dpr) || canvas.height !== Math.round(ch * dpr)) { canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr); }
    const ctx = canvas.getContext("2d"), v = camera(cw, ch, S.cam);
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.setTransform(dpr * v.k, 0, 0, dpr * v.k, dpr * v.tx, dpr * v.ty);
    draw(ctx, shapes(P));
    requestAnimationFrame(frame);
  }
  function setState(s) {
    if (s === "ready") s = "idle";
    if (s === S.state) return;
    if (s === "idle" && (S.state === "wave" || S.state === "happy") && now() - S.since < 1.6) return;   // let a wave or cheer finish
    S.state = s; S.since = now(); S.gazeAt = 0;
    if (s === "happy") S.bounce = now();
  }

  window.Avatar = {
    mount(c) { canvas = c; if (!running) { running = true; requestAnimationFrame(frame); } },
    stop() { running = false; },
    setState,
    setView(v) { if (VIEWS[v] || v === "auto") S.view = v; },
    view: () => S.view,
    speaking(on) { S.talking = !!on; },
    pulse() { S.pulse = 1; },
    react() { if (S.state === "idle") { S.state = "wave"; S.since = now(); } S.blinkAt = now(); },
    setLook(l) { look = Object.assign({}, LOOK, l || {}); },
    look: () => Object.assign({}, look),
    DEFAULT: LOOK, VIEWS,
    _shapes: shapes, _P: P, _S: S, _step: step, _pose: pose, _camera: camera,     // for tests and screenshots
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden && canvas && running) { last = 0; requestAnimationFrame(frame); } });
})();
