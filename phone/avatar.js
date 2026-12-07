// Scarlett's animated avatar: an original full-body character drawn from smooth shapes and animated live (no video, no images).
// This one file draws her everywhere: in the phone app (a <canvas>) and in the PC window (ui/avatar.py runs this same file and
// draws the shapes on a Tk canvas). Every shape is a list of points joined with the curves Tk uses for smooth=True
// (quadratic curves through the midpoints), so both look the same.
//
//   Avatar.mount(canvas)      start drawing into a <canvas>
//   Avatar.setState(s)        idle | listen | think | work | speak | happy | error | confirm | wave
//   Avatar.setView(v)         close (head and shoulders) | full (whole body) | auto (close-up to talk, full body otherwise)
//   Avatar.speaking(on)       mouth (and hands) move while true;  Avatar.pulse() = a syllable (call on each spoken word)
//   Avatar.setLook(look)      her look: styles, colours and sliders (see OPTIONS; anything left out stays at the default)
//   Avatar.react()            she waves (when tapped)
//   Avatar.paint(canvas, look, view)   a still picture of her (for the character creator's previews)
"use strict";
(function () {
  // ---------------------------------------------------------------- everything about her look that can be changed
  // styles: one of the choices · colours: #rrggbb · sliders: a number from min to max (0 = the default shape)
  const OPTIONS = {
    groups: ["Body", "Face", "Eyes", "Hair", "Makeup", "Outfit", "Extras", "Scene"],
    styles: {
      hairStyle: { group: "Hair", label: "Hairstyle", choices: [["long", "Long"], ["wavy", "Wavy"], ["bob", "Bob"], ["pixie", "Pixie"],
                   ["ponytail", "Ponytail"], ["braid", "Braid"], ["bun", "Bun"]] },
      bangs: { group: "Hair", label: "Fringe", choices: [["swept", "Swept"], ["straight", "Straight bangs"], ["curtain", "Curtain bangs"], ["part", "Middle part"]] },
      top: { group: "Outfit", label: "Top", choices: [["jacket", "Jacket"], ["tee", "T-shirt"], ["tank", "Tank top"], ["blouse", "Blouse"],
             ["sweater", "Sweater"], ["hoodie", "Hoodie"], ["dress", "Dress"], ["robe", "Witch dress"]] },
      pattern: { group: "Outfit", label: "Pattern", choices: [["plain", "Plain"], ["stripes", "Stripes"], ["dots", "Dots"], ["floral", "Flowers"], ["plaid", "Plaid"]] },
      bottom: { group: "Outfit", label: "Bottoms", choices: [["pants", "Pants"], ["jeans", "Jeans"], ["skirt", "Skirt"], ["shorts", "Shorts"]] },
      legwear: { group: "Outfit", label: "Legs", choices: [["bare", "Bare"], ["tights", "Tights"], ["striped", "Striped tights"]] },
      shoes: { group: "Outfit", label: "Shoes", choices: [["sneakers", "Sneakers"], ["boots", "Boots"], ["flats", "Flats"], ["witchboots", "Witch boots"]] },
      cape: { group: "Outfit", label: "Cape", choices: [["none", "None"], ["cape", "Cape"]] },
      belt: { group: "Outfit", label: "Belt", choices: [["on", "Yes"], ["off", "No"]] },
      glasses: { group: "Extras", label: "Glasses", choices: [["none", "None"], ["cateye", "Cat-eye"], ["round", "Round"], ["oval", "Oval"], ["square", "Square"]] },
      earrings: { group: "Extras", label: "Earrings", choices: [["none", "None"], ["studs", "Studs"], ["hoops", "Hoops"], ["drops", "Drops"]] },
      necklace: { group: "Extras", label: "Necklace", choices: [["none", "None"], ["chain", "Chain"], ["pendant", "Pendant"], ["choker", "Choker"], ["moon", "Moon pendant"]] },
      hat: { group: "Extras", label: "Hat", choices: [["none", "None"], ["witch", "Witch hat"], ["beanie", "Beanie"], ["cap", "Cap"], ["bow", "Bow"], ["headband", "Headband"]] },
      prop: { group: "Extras", label: "In her hand", choices: [["none", "Nothing"], ["wand", "Wand"]] },
      room: { group: "Scene", label: "Room", choices: [["witch", "Witch's room"], ["living", "Living room"], ["bedroom", "Bedroom"], ["office", "Office"],
              ["outside", "Outside"], ["none", "Plain"]] },
      broom: { group: "Scene", label: "Broom", choices: [["none", "Standing"], ["busy", "Flies while she works"], ["always", "Always flying"]] },
      headset: { group: "Extras", label: "Headset", choices: [["none", "None"], ["mic", "Headset + mic"], ["headphones", "Headphones"], ["earbuds", "Earbuds"]] },
    },
    colours: {
      skin: { group: "Body", label: "Skin", swatches: ["#f7e0d2", "#f3d3c3", "#f2c9a8", "#d9a07a", "#b97a52", "#8a5533", "#5e3a22"] },
      eyes: { group: "Eyes", label: "Eyes", swatches: ["#2fbf71", "#5f8f86", "#3b82f6", "#6b7a8f", "#8a5a2b", "#a855f7"] },
      hair: { group: "Hair", label: "Hair", swatches: ["#b3122e", "#9e1b34", "#a84a2c", "#c8763e", "#5a3222", "#2b1b14", "#d9a441", "#1d1d29", "#7a4fd6"] },
      lips: { group: "Makeup", label: "Lips", swatches: ["#c27c80", "#a8434f", "#7e1a2a", "#d9374b", "#b05a7a", "#8a4b3a"] },
      shadow: { group: "Makeup", label: "Eyeshadow", swatches: ["#8a5a7a", "#6b4a3a", "#3b5b8c", "#2f6f4f", "#b07a4a", "#1d1d29"] },
      outfit: { group: "Outfit", label: "Top colour", swatches: ["#28498c", "#1c1c22", "#f4efe8", "#1f8a3c", "#d9374b", "#7a4fd6", "#f5c400", "#8a6a4a"] },
      accent: { group: "Outfit", label: "Pattern colour", swatches: ["#c8243a", "#f5c400", "#22e05a", "#f4efe8", "#3b82f6", "#1c1c22"] },
      bottomColour: { group: "Outfit", label: "Bottoms colour", swatches: ["#2b2f3f", "#33507a", "#1c1c22", "#6b4a3a", "#d9374b", "#f4efe8"] },
      tightsColour: { group: "Outfit", label: "Tights colour", swatches: ["#1c1c22", "#2b2f3f", "#5e3a22", "#7e1a2a", "#f3d3c3"] },
      shoesColour: { group: "Outfit", label: "Shoes colour", swatches: ["#1b1d27", "#f4efe8", "#6b4a3a", "#d9374b", "#28498c"] },
      frames: { group: "Extras", label: "Glasses colour", swatches: ["#d4a294", "#1c1c22", "#8a5a2b", "#c9a86a", "#d9374b", "#a8b0c0"] },
      jewel: { group: "Extras", label: "Jewellery", swatches: ["#d8d8e0", "#d9b45a", "#c98a6a", "#1c1c22"] },
      headsetColour: { group: "Extras", label: "Headset colour", swatches: ["#262b3d", "#f4efe8", "#d9374b", "#28498c", "#f5c400"] },
      hatColour: { group: "Extras", label: "Hat colour", swatches: ["#d9374b", "#1c1c22", "#28498c", "#f4efe8", "#1f8a3c", "#f5c400", "#3a1f5c"] },
      capeColour: { group: "Outfit", label: "Cape colour", swatches: ["#3a1f5c", "#1c1c22", "#7e1a2a", "#1f4a3a", "#28498c", "#5e3a22"] },
    },
    sliders: {
      height: { group: "Body", label: "Height", min: -1, max: 1 }, build: { group: "Body", label: "Build", min: -1, max: 1 },
      shoulders: { group: "Body", label: "Shoulders", min: -1, max: 1 }, waist: { group: "Body", label: "Waist", min: -1, max: 1 },
      hips: { group: "Body", label: "Hips", min: -1, max: 1 }, headSize: { group: "Body", label: "Head size", min: -1, max: 1 },
      faceWidth: { group: "Face", label: "Face width", min: -1, max: 1 }, jaw: { group: "Face", label: "Jaw", min: -1, max: 1 },
      chin: { group: "Face", label: "Chin length", min: -1, max: 1 }, noseSize: { group: "Face", label: "Nose size", min: -1, max: 1 },
      noseLength: { group: "Face", label: "Nose length", min: -1, max: 1 }, mouthWidth: { group: "Face", label: "Mouth width", min: -1, max: 1 },
      lipFull: { group: "Face", label: "Fuller lips", min: -1, max: 1 }, freckles: { group: "Face", label: "Freckles", min: 0, max: 1 },
      eyeSize: { group: "Eyes", label: "Eye size", min: -1, max: 1 }, eyeSpacing: { group: "Eyes", label: "Eye spacing", min: -1, max: 1 },
      eyeHeight: { group: "Eyes", label: "Eye height", min: -1, max: 1 }, eyeTilt: { group: "Eyes", label: "Eye tilt", min: -1, max: 1 },
      irisSize: { group: "Eyes", label: "Iris size", min: -1, max: 1 }, browHeight: { group: "Eyes", label: "Brow height", min: -1, max: 1 },
      browThick: { group: "Eyes", label: "Brow thickness", min: -1, max: 1 }, browArch: { group: "Eyes", label: "Brow arch", min: -1, max: 1 },
      hairLength: { group: "Hair", label: "Hair length", min: -1, max: 1 },
      blush: { group: "Makeup", label: "Blush", min: 0, max: 1 }, lashes: { group: "Makeup", label: "Lashes / liner", min: 0, max: 1 },
      shadowAmount: { group: "Makeup", label: "Eyeshadow", min: 0, max: 1 },
      frameThick: { group: "Extras", label: "Glasses frame", min: -1, max: 1 },
    },
  };
  const LOOK = { hairStyle: "long", bangs: "swept", top: "jacket", pattern: "plain", bottom: "pants", legwear: "bare", shoes: "sneakers",
    belt: "on", glasses: "none", earrings: "none", necklace: "none", hat: "none", headset: "none", cape: "none", prop: "none",
    room: "witch", broom: "none", capeColour: "#3a1f5c",
    skin: "#f2c9a8", eyes: "#2fbf71", hair: "#b3122e", lips: "#a8434f", shadow: "#8a5a7a", outfit: "#28498c", accent: "#c8243a",
    bottomColour: "#2b2f3f", tightsColour: "#1c1c22", shoesColour: "#1b1d27", frames: "#d4a294", jewel: "#d8d8e0", hatColour: "#d9374b", headsetColour: "#262b3d",
    blush: 0.5 };
  for (const k in OPTIONS.sliders) if (!(k in LOOK)) LOOK[k] = 0;
  // ready-made looks to start from (the creator's "Start from" row)
  const PRESETS = {
    "Scarlett": {},
    "From your photos": { hairStyle: "long", bangs: "swept", hair: "#a84a2c", skin: "#f3d3c3", eyes: "#5f8f86", lips: "#c27c80",
      glasses: "cateye", frames: "#d4a294", earrings: "studs", necklace: "chain", top: "sweater", outfit: "#1c1c22", bottomColour: "#1c1c22",
      shoes: "boots", freckles: 0.55, faceWidth: -0.3, chin: 0.2, eyeSize: 0.15, lipFull: 0.25, hairLength: 0.25, blush: 0.35, belt: "off" },
    "Photos: red": { hairStyle: "long", bangs: "part", hair: "#9e1b34", skin: "#f3d3c3", eyes: "#5f8f86", lips: "#7e1a2a",
      glasses: "cateye", frames: "#d4a294", top: "blouse", outfit: "#1c1c22", earrings: "studs", faceWidth: -0.3, chin: 0.25,
      lipFull: 0.3, hairLength: 0.4, shadowAmount: 0.35, shadow: "#6b4a3a", lashes: 0.5, bottomColour: "#1c1c22", shoes: "boots" },
    "Photos: brunette": { hairStyle: "long", bangs: "straight", hair: "#5a3222", skin: "#f3d3c3", eyes: "#5f8f86", lips: "#7e1a2a",
      glasses: "cateye", frames: "#d4a294", top: "tee", outfit: "#f4efe8", pattern: "stripes", accent: "#1c1c22", faceWidth: -0.25,
      lipFull: 0.3, hairLength: 0.3, lashes: 0.4, bottom: "jeans", bottomColour: "#33507a", shoes: "flats" },
    "Braid & flowers": { hairStyle: "braid", bangs: "part", hair: "#a86a3c", skin: "#f7e0d2", eyes: "#6b7a8f", lips: "#c27c80",
      glasses: "oval", frames: "#c9a86a", top: "blouse", outfit: "#f4efe8", pattern: "floral", accent: "#c8243a", bottom: "jeans", bottomColour: "#33507a",
      freckles: 0.3, faceWidth: -0.2 },
    "Witch": { hat: "witch", hatColour: "#3a1f5c", top: "robe", outfit: "#1c1c22", accent: "#7a4fd6", cape: "cape", capeColour: "#3a1f5c",
      legwear: "striped", tightsColour: "#1c1c22", shoes: "witchboots", shoesColour: "#1b1d27", necklace: "moon", jewel: "#d9b45a",
      prop: "wand", room: "witch", broom: "busy", belt: "off" },
    "Cosy": { hairStyle: "bun", top: "hoodie", outfit: "#7a4fd6", bottomColour: "#2b2f3f", shoes: "sneakers", hat: "none", belt: "off" },
    "Night out": { hairStyle: "wavy", bangs: "part", top: "dress", outfit: "#1c1c22", legwear: "tights", shoes: "flats",
      lips: "#d9374b", earrings: "drops", jewel: "#d9b45a", necklace: "pendant", lashes: 0.7, shadowAmount: 0.4 },
    "Sporty": { hairStyle: "ponytail", bangs: "swept", top: "tank", outfit: "#1f8a3c", bottom: "shorts", shoes: "sneakers", hat: "cap", hatColour: "#28498c", belt: "off" },
  };
  // a look with every value checked: unknown styles, bad colours and out-of-range numbers fall back to the defaults
  function sanitize(l) {
    const out = Object.assign({}, LOOK); l = l || {};
    for (const [k, o] of Object.entries(OPTIONS.styles)) if (o.choices.some((c) => c[0] === l[k])) out[k] = l[k];
    for (const k in OPTIONS.colours) if (typeof l[k] === "string" && /^#[0-9a-fA-F]{6}$/.test(l[k])) out[k] = l[k].toLowerCase();
    for (const [k, o] of Object.entries(OPTIONS.sliders)) {
      const v = Number(l[k]); if (l[k] !== undefined && l[k] !== null && l[k] !== "" && isFinite(v)) out[k] = Math.max(o.min, Math.min(o.max, v));
    }
    return out;
  }
  function random() {
    const l = {}, pick = (a) => a[Math.floor(Math.random() * a.length)];
    for (const [k, o] of Object.entries(OPTIONS.styles)) l[k] = pick(o.choices)[0];
    for (const [k, o] of Object.entries(OPTIONS.colours)) l[k] = pick(o.swatches);
    for (const [k, o] of Object.entries(OPTIONS.sliders)) l[k] = Math.round((o.min + Math.random() * (o.max - o.min)) * 0.7 * 100) / 100;
    if (Math.random() < 0.6) l.hat = "none";
    return sanitize(l);
  }
  let look = sanitize({});

  const LEGS = "#2b2f3f";
  const VIEWS = { close: [0, 4, 240, 280], full: [-60, 0, 300, 690] };     // what the camera frames: x0, y0, x1, y1
  const FLOOR = 676, FLY_UP = 120;                                          // where her feet stand; how high the broom lifts her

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
  function inside(pts, x, y) {                     // is the point inside the polygon?
    let hit = false;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const [xi, yi] = pts[i], [xj, yj] = pts[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
    }
    return hit;
  }
  function span(pts, y) {                          // where a horizontal line crosses the polygon: [left, right] or null
    const xs = [];
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const [xi, yi] = pts[i], [xj, yj] = pts[j];
      if ((yi > y) !== (yj > y)) xs.push(xi + ((y - yi) * (xj - xi)) / (yj - yi));
    }
    return xs.length >= 2 ? [Math.min(...xs), Math.max(...xs)] : null;
  }

  // numbers worked out from the look: proportions, and how far the body moves up when her legs are longer
  function geo(L) {
    const g = { lf: 1 + 0.16 * L.height, bw: 1 + 0.2 * L.build, hs: 1 + 0.12 * L.headSize, fw: 1 + 0.1 * L.faceWidth };
    g.sh = 1 + 0.12 * L.shoulders + 0.07 * L.build; g.wa = 1 + 0.16 * L.waist + 0.13 * L.build; g.hp = 1 + 0.15 * L.hips + 0.1 * L.build;
    g.dy = -268 * (g.lf - 1);                     // feet stay on the floor
    const keys = [[200, g.sh], [262, (g.sh + g.wa) / 2], [300, g.wa], [338, g.wa], [372, g.hp], [700, g.hp]];
    g.wf = (y) => {                               // how much wider (or narrower) the body is at height y
      if (y <= keys[0][0]) return keys[0][1];
      for (let i = 1; i < keys.length; i++) if (y <= keys[i][0]) {
        const [y0, a] = keys[i - 1], [y1, b] = keys[i]; return a + ((b - a) * (y - y0)) / (y1 - y0);
      }
      return g.hp;
    };
    g.head = 185 - 165 * g.hs + g.dy - (L.hairStyle === "bun" && L.hat !== "witch" ? 22 : 0) - (L.hat === "beanie" ? 12 : 0);   // the top of her head
    g.top = g.head - (L.hat === "witch" ? 150 * g.hs : 0);                                                                       // ... or of her hat
    return g;
  }
  function views(L) {
    const g = geo(L), ct = Math.min(4 + g.dy, g.head - 8) - (L.hat === "witch" ? 26 : 0);     // a close-up is of her face
    return { close: [0, ct, 240, ct + 276], full: [-60, Math.min(0, g.top - 14), 300, 690] };     // (room above her only while she flies)
  }

  // ---------------------------------------------------------------- hair shapes (head coordinates)
  const BACK = {
    long: [[120, 34], [158, 40], [186, 66], [198, 108], [200, 160], [204, 214], [196, 246], [178, 252], [166, 236], [146, 232]],
    bob: [[120, 34], [158, 40], [186, 66], [198, 108], [200, 150], [198, 180], [188, 196], [170, 194], [156, 186]],
    pixie: [[120, 32], [158, 38], [184, 64], [192, 100], [188, 132], [178, 146], [170, 140]],
    sleek: [[120, 34], [158, 40], [184, 66], [192, 104], [186, 140], [176, 150], [168, 146]],
  };
  BACK.wavy = [[120, 34], [158, 40], [186, 66], [198, 100]];
  for (let k = 0; k < 10; k++) BACK.wavy.push([201 + (k % 2 ? 8 : -2), 114 + k * 14]);
  BACK.wavy.push([190, 262], [170, 250], [150, 236]);
  const FRONT = {
    swept: [[62, 118], [62, 86], [80, 56], [112, 40], [150, 44], [176, 66], [182, 100], [180, 124], [172, 104], [160, 84], [140, 80],
            [124, 70], [104, 86], [84, 98], [74, 112]],
    straight: [[62, 118], [62, 86], [80, 56], [112, 40], [150, 44], [176, 66], [182, 100], [180, 124], [176, 104], [164, 100], [146, 102],
               [130, 100], [120, 102], [108, 100], [92, 102], [76, 100], [66, 104]],
    curtain: [[62, 118], [62, 86], [80, 56], [112, 40], [150, 44], [176, 66], [182, 100], [180, 124], [174, 108], [162, 94], [144, 84],
              [128, 78], [120, 82], [112, 78], [96, 84], [78, 94], [66, 108]],
    part: [[62, 118], [62, 86], [80, 56], [112, 40], [120, 46], [128, 40], [160, 50], [178, 70], [182, 100], [180, 124], [174, 98],
           [160, 76], [138, 64], [120, 60], [102, 64], [80, 76], [66, 98]],
  };
  const LOCKS = {
    long: [[[64, 104], [70, 132], [68, 172], [62, 196], [56, 168], [56, 130]], [[176, 104], [182, 132], [186, 170], [192, 194], [174, 172], [170, 130]]],
    bob: [[[64, 104], [70, 132], [70, 160], [66, 190], [58, 170], [56, 130]], [[176, 104], [184, 132], [184, 160], [174, 190], [170, 160], [170, 130]]],
    wisp: [[[64, 104], [70, 124], [68, 144], [62, 150], [58, 128]], [[176, 104], [182, 128], [178, 150], [172, 144], [170, 124]]],
  };
  // freckles: the same scattered spots every time (across the nose and cheeks)
  const FRECKLES = [];
  for (let i = 0, s = 7; i < 26; i++) {
    s = (s * 9301 + 49297) % 233280; const a = s / 233280; s = (s * 9301 + 49297) % 233280; const b = s / 233280;
    FRECKLES.push([120 + (i % 2 ? 1 : -1) * (6 + a * 34), 136 + b * 18 - (a > 0.7 ? 4 : 0)]);
  }

  // ---------------------------------------------------------------- the room she stands in (drawn first, behind her)
  // world coordinates: she stands on FLOOR around x 60..180; everything reaches well past the edges so any screen is filled
  function room(L, t) {
    const out = [], R = L.room || "witch";
    if (R === "none") return out;
    const add = (pts, o) => out.push(Object.assign({ pts, closed: true, smooth: false }, o));
    const blob = (pts, o) => out.push(Object.assign({ pts, closed: true, smooth: true }, o));
    const line = (pts, col, w, o) => out.push(Object.assign({ pts, closed: false, smooth: false, line: col, width: w }, o));
    const rect = (x0, y0, x1, y1, fill, o) => add([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], Object.assign({ fill }, o));
    const W0 = -1500, W1 = 1740, TOP = -1600, BOT = 1500, F = FLOOR;
    const star = (cx, cy, r, fill, o) => { const pts = []; for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * 0.45 : r; pts.push([cx + rr * Math.cos(a), cy + rr * Math.sin(a)]); } add(pts, Object.assign({ fill }, o)); };
    const window_ = (x0, y0, x1, y1, sky, frame) => {               // a window with a cross frame and a sill
      rect(x0 - 10, y0 - 10, x1 + 10, y1 + 10, frame); rect(x0, y0, x1, y1, sky);
      line([[(x0 + x1) / 2, y0], [(x0 + x1) / 2, y1]], frame, 8); line([[x0, (y0 + y1) / 2], [x1, (y0 + y1) / 2]], frame, 8);
      rect(x0 - 22, y1 + 6, x1 + 22, y1 + 22, shade(frame, -0.15));
    };
    const floorBoards = (col, gap) => {
      rect(W0, F, W1, BOT, col);
      for (let y = F + 18, k = 0; y < F + 400; y += 18 + k * 6, k++) line([[W0, y], [W1, y]], shade(col, -0.18), 2);
      for (let x = W0 + 40; x < W1; x += gap) line([[x, F], [x + (x - 120) * 0.25, F + 400]], shade(col, -0.12), 1.5);
    };
    const plant = (x, scale, pot) => {
      const k = scale;
      add([[x - 26 * k, F - 60 * k], [x + 26 * k, F - 60 * k], [x + 20 * k, F], [x - 20 * k, F]], { fill: pot });
      for (const [dx, h, lean] of [[-14, 120, -0.5], [0, 150, 0], [14, 125, 0.45], [-6, 100, -0.2], [8, 105, 0.25]])
        blob([[x + dx * k, F - 58 * k], [x + (dx + lean * 50) * k, F - (58 + h * 0.6) * k], [x + (dx + lean * 70) * k, F - (58 + h) * k],
              [x + (dx + lean * 40 + 10) * k, F - (58 + h * 0.5) * k]], { fill: "#2f7a3f", line: "#245f31", width: 1.5 });
    };
    if (R === "witch") {                                               // stone walls, a moonlit window, potions, a bubbling cauldron
      rect(W0, TOP, W1, F, "#2a2239");
      for (let y = F - 46, row = 0; y > -520; y -= 46, row++) {         // stone blocks: mortar lines, a few lighter stones
        line([[-620, y], [900, y]], "#1f1a2b", 3);
        for (let x = -620 + (row % 2) * 60; x < 900; x += 120) {
          line([[x, y], [x, y + 46]], "#1f1a2b", 3);
          if ((row * 5 + Math.round(x / 120) * 3) % 7 === 0) rect(x + 3, y + 3, x + 117, y + 43, "#332a46");
        }
      }
      floorBoards("#3b2a22", 90);
      blob(ellipse(120, F + 46, 260, 40, 24), { fill: "#5a2342", alpha: 0.85 });                   // a round rug
      blob(ellipse(120, F + 46, 214, 30, 24), { fill: "none", line: "#d9b45a", width: 3, alpha: 0.7 });
      // round window with the moon and stars
      blob(ellipse(-150, 210, 112, 112, 28), { fill: "#4a3d2e" });
      blob(ellipse(-150, 210, 96, 96, 28), { fill: "#141b3d" });
      blob(ellipse(-118, 176, 34, 34, 20), { fill: "#f3e9c6" }); blob(ellipse(-104, 168, 30, 30, 20), { fill: "#141b3d" });  // crescent
      for (const [x, y, r] of [[-200, 160, 6], [-176, 262, 4], [-226, 220, 5], [-130, 270, 4], [-96, 226, 3]]) star(x, y, r * (0.8 + 0.25 * Math.sin(t * 2 + x)), "#f5e6a8");
      line([[-246, 210], [-54, 210]], "#4a3d2e", 7); line([[-150, 114], [-150, 306]], "#4a3d2e", 7);
      // shelf of glowing potions on the right
      for (const sy of [300, 430]) {
        rect(250, sy, 520, sy + 14, "#5e3e2a"); add([[262, sy + 14], [276, sy + 14], [270, sy + 44]], { fill: "#4a2f20" }); add([[494, sy + 14], [508, sy + 14], [500, sy + 44]], { fill: "#4a2f20" });
      }
      const bottles = [[280, 300, "#5ad67a", 22, 52], [322, 300, "#a855f7", 16, 70], [362, 300, "#f59e0b", 24, 44], [410, 300, "#3b82f6", 18, 60],
                       [456, 300, "#ef4b5f", 20, 50], [290, 430, "#a855f7", 26, 46], [340, 430, "#5ad67a", 16, 66], [384, 430, "#e8e8ec", 22, 40]];
      for (const [x, y, c, w, h] of bottles) {
        const glow = 0.25 + 0.15 * Math.sin(t * 1.6 + x);
        blob(ellipse(x, y - h * 0.4, w * 1.6, h * 0.8, 14), { fill: c, alpha: glow * 0.6 });
        blob([[x - w / 2, y], [x - w / 2 - 3, y - h * 0.55], [x - 5, y - h * 0.8], [x - 5, y - h], [x + 5, y - h], [x + 5, y - h * 0.8], [x + w / 2 + 3, y - h * 0.55], [x + w / 2, y]],
             { fill: c, alpha: 0.9, line: shade(c, -0.4), width: 1.5 });
        rect(x - 6, y - h - 9, x + 6, y - h, "#8a5a2b");
      }
      // a spell book open on the lower shelf
      add([[430, 430], [470, 414], [510, 430], [470, 436]], { fill: "#f1e6c8", line: "#6b4a3a", width: 2 });
      // hanging candles
      for (const [x, y] of [[-300, -60], [430, -40], [-420, 40]]) {
        rect(x - 7, y, x + 7, y + 44, "#efe4cf"); const fl = Math.sin(t * 9 + x) * 2;
        blob([[x, y - 22 + fl], [x + 6, y - 6], [x, y], [x - 6, y - 6]], { fill: "#f5c400" });
        blob(ellipse(x, y - 8, 22, 22, 14), { fill: "#f5c400", alpha: 0.18 });
      }
      // the cauldron, bubbling over a little fire
      const cx = -175, cy = F - 70;
      for (let i = 0; i < 5; i++) { const fl = Math.sin(t * 11 + i * 1.7) * 6;
        blob([[cx - 50 + i * 25, F], [cx - 40 + i * 25, F - 36 - fl], [cx - 30 + i * 25, F]], { fill: i % 2 ? "#f5c400" : "#ef6b2b" }); }
      blob(ellipse(cx, cy - 6, 104, 22, 24), { fill: "#5ad67a" });
      for (let i = 0; i < 6; i++) { const ph = (t * 0.7 + i * 0.37) % 1, bx = cx - 70 + ((i * 53) % 140);
        blob(ellipse(bx, cy - 10 - ph * 90, 7 + 5 * ph, 7 + 5 * ph, 10), { fill: "#8ff0a8", alpha: 0.85 * (1 - ph) }); }
      blob([[cx - 110, cy - 12], [cx - 118, cy + 30], [cx - 84, cy + 76], [cx, cy + 88], [cx + 84, cy + 76], [cx + 118, cy + 30], [cx + 110, cy - 12], [cx, cy + 6]],
           { fill: "#1d1d24", line: "#0d0d12", width: 3 });
      blob(ellipse(cx, cy - 12, 112, 16, 24), { fill: "none", line: "#3a3a46", width: 8 });
      blob(ellipse(cx, cy - 18, 150, 70, 20), { fill: "#5ad67a", alpha: 0.08 + 0.04 * Math.sin(t * 2) });
      // a little bat flitting past now and then
      const bt = (t * 0.12) % 1, bx = -700 + bt * 1800, by = -40 + Math.sin(t * 2) * 30;
      if (bt < 0.8) for (const s of [1, -1]) blob([[bx, by], [bx + s * 22, by - 10 - 6 * Math.sin(t * 18)], [bx + s * 34, by + 2], [bx + s * 18, by + 6]], { fill: "#120e1a" });
    }
    if (R === "outside") {                                             // a sunny meadow
      const bands = ["#6fb7f0", "#86c5f3", "#9fd2f5", "#bde0f7", "#d6ebf8"];
      bands.forEach((c, i) => rect(W0, TOP + i * ((F - 220 - TOP) / bands.length), W1, F, c));
      blob(ellipse(420, -160, 70, 70, 20), { fill: "#fde68a" }); blob(ellipse(420, -160, 110, 110, 20), { fill: "#fde68a", alpha: 0.25 });
      for (const [x0, y, k] of [[-500, -260, 1], [150, -330, 0.8], [700, -210, 1.2]]) {
        const x = ((x0 + t * 12 + 1500) % 2400) - 1100;
        for (const [dx, dy, r] of [[0, 0, 50], [44, -18, 44], [86, 2, 40], [40, 16, 42]]) blob(ellipse(x + dx * k, y + dy * k, r * k * 1.3, r * k, 14), { fill: "#ffffff", alpha: 0.95 });
      }
      blob([[W0, F - 120], [-600, F - 300], [-200, F - 200], [200, F - 340], [700, F - 210], [1100, F - 300], [W1, F - 160], [W1, F + 10], [W0, F + 10]], { fill: "#8cc47a" });
      blob([[W0, F - 40], [-500, F - 150], [-100, F - 90], [350, F - 170], [900, F - 80], [W1, F - 120], [W1, F + 10], [W0, F + 10]], { fill: "#6fb05e" });
      rect(W0, F - 20, W1, BOT, "#5a9c48");
      add([[60, F + 400], [180, F + 400], [150, F - 20], [90, F - 20]], { fill: "#d9c49a", alpha: 0.9 });               // a dirt path
      // a tree on the left
      add([[-292, F], [-240, F], [-252, F - 260], [-278, F - 260]], { fill: "#6b4a3a" });
      for (const [dx, dy, r] of [[-265, -330, 110], [-340, -270, 80], [-190, -280, 85], [-265, -420, 85], [-310, -380, 70], [-220, -380, 72]])
        blob(ellipse(dx, F + dy, r, r * 0.9, 18), { fill: "#3f8f45", line: "#2f7a3f", width: 2 });
      // flowers and a fence on the right
      for (let i = 0; i < 16; i++) { const x = -420 + ((i * 97) % 900), y = F + 20 + ((i * 37) % 120);
        if (x > 40 && x < 200 && y < F + 90) continue;
        line([[x, y], [x, y - 22]], "#2f7a3f", 3); blob(ellipse(x, y - 26, 9, 9, 10), { fill: ["#f472b6", "#f5c400", "#ffffff", "#a855f7"][i % 4] }); blob(ellipse(x, y - 26, 3, 3, 6), { fill: "#f59e0b" }); }
      for (let x = 260; x < 900; x += 70) { add([[x, F + 6], [x + 16, F + 6], [x + 16, F - 140], [x + 8, F - 154], [x, F - 140]], { fill: "#f1e6d6", line: "#bfae96", width: 1.5 }); }
      line([[250, F - 100], [910, F - 100]], "#f1e6d6", 10); line([[250, F - 40], [910, F - 40]], "#f1e6d6", 10);
    }
    if (R === "bedroom") {                                             // a cosy bedroom
      rect(W0, TOP, W1, F, "#c9b7d9");
      for (let x = W0; x < W1; x += 60) line([[x, TOP], [x, F]], "#c1aed3", 6);                 // striped wallpaper
      rect(W0, F - 24, W1, F, "#f1e6f5"); floorBoards("#b78a62", 110);
      blob(ellipse(120, F + 50, 250, 44, 24), { fill: "#e9a8c4", alpha: 0.9 });                 // rug
      window_(250, 60, 470, 300, "#a9d6f5", "#f4efe8");
      for (const x of [232, 488]) add([[x - 24, 40], [x + 24, 40], [x + 34, 340], [x - 30, 340]], { fill: "#8f6bb8" });   // curtains
      line([[200, 40], [520, 40]], "#5e3a22", 6);
      // the bed on the left
      rect(-560, F - 300, -520, F, "#7a5233"); rect(-560, F - 300, -100, F - 260, "#7a5233");    // headboard
      rect(-540, F - 180, -60, F - 120, "#f4efe8"); rect(-540, F - 150, -60, F - 40, "#6d8fd6");  // mattress, blanket
      for (let x = -520; x < -70; x += 40) line([[x, F - 146], [x + 20, F - 44]], "#5c7cc0", 3);
      blob(ellipse(-470, F - 196, 54, 28, 14), { fill: "#ffffff", line: "#e2dbe8", width: 2 }); blob(ellipse(-350, F - 196, 54, 28, 14), { fill: "#ffffff", line: "#e2dbe8", width: 2 });
      rect(-540, F - 40, -520, F, "#5e3e2a"); rect(-80, F - 40, -60, F, "#5e3e2a");
      rect(-60, F - 120, 20, F, "#8a5a3a"); rect(-50, F - 92, 10, F - 82, "#d9b45a");            // nightstand
      add([[-40, F - 120], [0, F - 120], [-12, F - 170], [-28, F - 170]], { fill: "#e8e8ec" });   // lamp
      add([[-50, F - 170], [10, F - 170], [-4, F - 214], [-36, F - 214]], { fill: "#f5c400" });
      blob(ellipse(-20, F - 190, 60, 50, 16), { fill: "#f5c400", alpha: 0.15 });
      rect(-300, 140, -150, 260, "#f4efe8"); rect(-290, 150, -160, 250, "#86c5f3"); blob([[-280, 245], [-240, 190], [-210, 230], [-185, 200], [-165, 245]], { fill: "#6fb05e" }); // a picture
    }
    if (R === "office") {                                              // a tidy office
      rect(W0, TOP, W1, F, "#a9bcd0"); rect(W0, F - 20, W1, F, "#e8edf2");
      rect(W0, F, W1, BOT, "#6b7280"); for (let x = W0; x < W1; x += 24) line([[x, F], [x + (x - 120) * 0.3, BOT]], "#636a77", 1);
      // window with blinds behind her
      rect(-110, 40, 330, 330, "#dfe8f0"); rect(-100, 50, 320, 320, "#9fd2f5");
      for (let y = 56; y < 320; y += 14) line([[-100, y], [320, y]], "#e8edf2", 7, { alpha: 0.85 });
      // bookshelf on the left
      rect(-420, F - 520, -200, F, "#7a5a3e"); for (const y of [F - 400, F - 280, F - 160]) rect(-410, y, -210, y + 10, "#5e432c");
      const cols = ["#d9374b", "#28498c", "#f5c400", "#1f8a3c", "#7a4fd6", "#f4efe8", "#8a6a4a"];
      for (const [y0, n] of [[F - 510, 9], [F - 390, 8], [F - 270, 10], [F - 150, 7]]) for (let i = 0, x = -405; i < n && x < -220; i++) {
        const w = 16 + ((i * 7) % 9), h = 70 + ((i * 13) % 30); rect(x, y0 + 110 - h, x + w, y0 + 110, cols[(i + n) % cols.length]); x += w + 3; }
      // desk with a monitor on the right
      rect(230, F - 300, 640, F - 278, "#8a6a4a"); rect(240, F - 278, 262, F, "#6b4f36"); rect(608, F - 278, 630, F, "#6b4f36");
      rect(330, F - 500, 560, F - 350, "#1b1d27"); rect(340, F - 490, 550, F - 360, "#22324a");
      for (let i = 0; i < 4; i++) line([[356, F - 470 + i * 26], [420 + ((i * 47) % 110), F - 470 + i * 26]], "#22e05a", 5, { alpha: 0.7 + 0.3 * Math.sin(t * 2 + i) });
      rect(432, F - 350, 458, F - 310, "#2b2f3f"); rect(400, F - 312, 490, F - 300, "#2b2f3f");
      rect(360, F - 312, 520, F - 302, "#c8ccd6", { alpha: 0 });
      rect(560, F - 336, 588, F - 300, "#f4efe8"); blob(ellipse(590, F - 320, 9, 11, 10), { fill: "none", line: "#f4efe8", width: 4 });   // a mug
      plant(-520, 1.4, "#c8763e");
    }
    if (R === "living") {                                              // a warm living room with a fireplace
      rect(W0, TOP, W1, F, "#e7d3b5"); rect(W0, F - 26, W1, F, "#f4efe8"); floorBoards("#9a6b45", 120);
      blob(ellipse(120, F + 56, 300, 50, 24), { fill: "#b5473a", alpha: 0.85 }); blob(ellipse(120, F + 56, 250, 38, 24), { fill: "none", line: "#f5c400", width: 3, alpha: 0.6 });
      // the sofa on the left
      blob([[-620, F - 330], [-120, F - 330], [-110, F - 170], [-630, F - 170]], { fill: "#5b6f9e" });
      rect(-650, F - 210, -90, F - 60, "#6b80b0"); rect(-700, F - 260, -630, F - 50, "#5b6f9e"); rect(-110, F - 260, -40, F - 50, "#5b6f9e");
      for (const x of [-560, -380, -230]) blob(ellipse(x, F - 250, 70, 50, 14), { fill: x === -380 ? "#f5c400" : "#e8e8ec", line: "#c8ccd6", width: 2 });
      rect(-680, F - 50, -660, F, "#4a3326"); rect(-70, F - 50, -50, F, "#4a3326");
      // fireplace on the right, flames flickering
      rect(260, F - 360, 560, F, "#9a8a7a"); rect(240, F - 380, 580, F - 350, "#7a6a5a");
      for (let y = F - 340; y < F; y += 30) for (let x = 270 + ((y / 30) % 2) * 30; x < 550; x += 60) rect(x, y, x + 56, y + 26, "#a89888", { line: "#8a7a6a", width: 1 });
      rect(320, F - 220, 500, F, "#2b1b14");
      for (let i = 0; i < 6; i++) { const fl = Math.sin(t * 10 + i * 1.3) * 12, x = 340 + i * 28;
        blob([[x - 16, F], [x - 4, F - 90 - fl - (i % 2) * 30], [x + 4, F - 50], [x + 16, F]], { fill: i % 2 ? "#f5c400" : "#ef6b2b" }); }
      blob(ellipse(410, F - 80, 130, 90, 16), { fill: "#f59e0b", alpha: 0.12 + 0.05 * Math.sin(t * 7) });
      rect(330, F - 460, 490, F - 380, "#f4efe8"); rect(340, F - 450, 480, F - 390, "#7aa6c9");      // a picture above it
      // a floor lamp and a plant
      line([[700, F], [700, F - 420]], "#2b2f3f", 6); add([[650, F - 420], [750, F - 420], [730, F - 490], [670, F - 490]], { fill: "#f1e6c8" });
      blob(ellipse(700, F - 440, 90, 70, 16), { fill: "#f5c400", alpha: 0.14 });
      plant(-760, 1.5, "#8a5a3a");
    }
    return out;
  }

  // ---------------------------------------------------------------- the character, as shapes for one moment
  // p: tilt, hx, hy (head), rx, ry (whole body), breathe, lift (shoulders), gx, gy (gaze), open (eyes), brow, browTilt,
  //    mouth, smile, sway (hair), blush, mic, micGlow, dots, panel (work screen 0..1),
  //    arms: ru rf lu lf (upper arm / forearm angles, right and left), legs: rt rs lt ls (thigh / shin)
  function shapes(p, L) {
    L = L || look;
    const out = p.noRoom ? [] : room(L, p.t || 0), g = geo(L), fly = p.fly || 0;
    const skinD = shade(L.skin, -0.18), hairD = shade(L.hair, -0.35), hairL = shade(L.hair, 0.18), top = L.outfit, topD = shade(L.outfit, -0.22);
    const c = Math.cos(p.tilt), s = Math.sin(p.tilt), hk = g.hs, fw = g.fw, oy = p.ry + g.dy - fly * FLY_UP + (p.bob || 0);
    const B = (pts) => pts.map(([x, y]) => [x + p.rx, y + oy]);                                       // the body
    const H_ = (pts) => pts.map(([x0, y0]) => {                                                       // the head (sized, tilts)
      const x = 120 + (x0 - 120) * hk * fw, y = 185 + (y0 - 185) * hk;
      return [120 + (x - 120) * c - (y - 190) * s + p.hx + p.rx, 190 + (x - 120) * s + (y - 190) * c + p.hy + oy + p.breathe * 0.5];
    });
    const add = (pts, o) => out.push(Object.assign({ pts, closed: true, smooth: true }, o));
    const line = (pts, col, w) => out.push({ pts, closed: false, smooth: true, line: col, width: w });
    const by = -p.breathe, sl = p.lift;
    // a hand: palm, four fingers and a thumb, pointing the way the forearm does (open 0 = a loose fist, 1 = spread)
    function hand(wr, d, side, open) {
      const n = [-d[1], d[0]], inward = n[0] * -side > 0 ? 1 : -1, P0 = (u, v) => [wr[0] + d[0] * u + n[0] * v * inward, wr[1] + d[1] * u + n[1] * v * inward];
      const len = 7 + 6 * open, spread = 0.12 + 0.22 * open;
      const fingers = [[-4.6, 0.95], [-1.6, 1.05], [1.4, 1.0], [4.2, 0.82]];
      for (const pass of [0, 1]) {
        const col = pass ? L.skin : skinD, extra = pass ? 0 : 2.2;
        fingers.forEach(([v, k], i) => {
          const a = (i - 1.5) * spread, du = Math.cos(a), dv = Math.sin(a), st = P0(12, v * 0.9), en = P0(12 + du * len * k, v * 0.9 + dv * len * k * 1.6);
          out.push({ pts: B([st, en]), closed: false, smooth: false, line: col, width: 4.4 + extra });
        });
        const th = P0(5 + 4 * open, 8 + 3 * open), tb = P0(3, 5);
        out.push({ pts: B([tb, th]), closed: false, smooth: false, line: col, width: 5 + extra });
        if (pass === 0) add(B([P0(-1, -6.5), P0(1, 7), P0(13, 6.5), P0(14.5, -6)]), { fill: L.skin, line: skinD, width: 1.2 });
      }
    }
    const W = (pts) => pts.map(([x, y]) => [120 + (x - 120) * g.wf(y), y]);                            // body width at each height
    const up = (pts) => pts.map(([x, y]) => [x, y + (y < 250 ? by + sl : 0)]);                         // shoulders breathe
    const hl = 1 + 0.35 * L.hairLength, stretch = (pts) => pts.map(([x, y]) => [x, y > 120 ? 120 + (y - 120) * hl : y]);
    const swayed = (pts, k) => H_(pts).map(([x, y]) => [x + p.sway * Math.max(0, (y - 120 - oy) / 130) * k, y]);
    const hs = L.hairStyle, robe = L.top === "robe", dress = L.top === "dress" || robe;
    const witchHat = L.hat === "witch", tuck = (pts) => witchHat ? pts.map(([x, y]) => [x, Math.max(y, 72)]) : pts;   // hair stays under the brim
    const thighLen = 136 * g.lf, shinLen = 132 * g.lf, hipY = 392;
    const legBare = dress || L.bottom === "skirt" || L.bottom === "shorts";

    // her shadow on the floor (smaller and fainter the higher she flies)
    if (!p.noRoom && (L.room || "witch") !== "none") add(ellipse(120 + p.rx, FLOOR + 6, 70 - 26 * fly, 11 - 4 * fly, 18), { fill: "#000000", alpha: 0.22 - 0.1 * fly });
    // the cape hangs from her shoulders behind everything else (its hem ripples)
    if (L.cape === "cape") {
      const cc = L.capeColour, rip = (k) => Math.sin((p.t || 0) * 2.2 + k) * 6 + p.rx * 0.3, hemY = 560 + fly * 30;
      add(B(up([[66, 214], [174, 214], [196, 300], [214, 420], [226, hemY + rip(1)], [180, hemY + 14 + rip(2)], [120, hemY + 6 + rip(3)],
                [60, hemY + 14 + rip(4)], [14, hemY + rip(5)], [26, 420], [44, 300]])), { fill: shade(cc, -0.25) });
      add(B(up([[72, 214], [168, 214], [184, 300], [196, 420], [206, hemY - 8 + rip(1)], [120, hemY - 4 + rip(3)], [34, hemY - 8 + rip(5)], [44, 420], [56, 300]])), { fill: cc });
    }
    // the broom she rides: under her, the bristles trailing sparkles
    if (fly > 0.04) {
      const bA = [-40, 452], bB = [296, 380], ux = (bB[0] - bA[0]), uy = (bB[1] - bA[1]), ul = Math.hypot(ux, uy), u = [ux / ul, uy / ul], n = [-u[1], u[0]];
      const at = (k, off) => [bA[0] + u[0] * k + n[0] * off, bA[1] + u[1] * k + n[1] * off];
      const tw = (p.t || 0);
      for (let i = 0; i < 6; i++) { const ph = (tw * 0.9 + i / 6) % 1, sx = bA[0] - 40 - ph * 160, sy = bA[1] + 20 + Math.sin(i * 2.3 + tw * 3) * 30;
        const pts = []; for (let j = 0; j < 8; j++) { const a = j * Math.PI / 4, r = j % 2 ? 2.2 : 6 * (1 - ph); pts.push([sx + r * Math.cos(a), sy + r * Math.sin(a)]); }
        add(B(pts), { fill: "#f5e6a8", alpha: fly * (1 - ph), smooth: false }); }
      add(B([at(-6, -7), at(-96, -30), at(-112, -10), at(-118, 6), at(-104, 26), at(-88, 34), at(-6, 9)]), { fill: "#c9a04a", line: "#8a6a2a", width: 1.5, alpha: fly });
      for (let k = -24; k <= 24; k += 8) line(B([at(-4, k * 0.25), at(-108, k * 1.1)]), "#a8822e", 1.4);
      out.push({ pts: B([at(-10, 0), at(ul, 0)]), closed: false, smooth: false, line: "#6b4423", width: 10, alpha: fly });
      out.push({ pts: B([at(-14, -9), at(-14, 9)]), closed: false, smooth: false, line: "#7e1a2a", width: 7, alpha: fly });   // the binding
    }
    // back hair (sways a little behind the head), and a bun or ponytail behind it
    if (hs === "bun" && !witchHat) add(H_(ellipse(120, 28, 30, 24, 16)), { fill: L.hair, line: hairD, width: 1.5 });
    if (hs === "ponytail") add(swayed([[172, 76], [200, 90], [214, 132], [214, 182], [206, 230], [196, 262], [188, 232], [190, 180],
                                       [186, 130], [176, 100]].map(([x, y]) => [x, y > 120 ? 120 + (y - 120) * hl : y]), 9), { fill: hairD });
    const back = { long: BACK.long, wavy: BACK.wavy, bob: BACK.bob, pixie: BACK.pixie }[hs] || BACK.sleek;
    add(swayed(tuck(sym(hs === "long" || hs === "wavy" ? stretch(back) : back)), 7), { fill: hairD });

    // legs: thigh and shin as thick strokes, then shoes
    const tights = legBare && (L.legwear === "tights" || L.legwear === "striped") ? L.tightsColour : null;
    const legC = legBare ? (tights || L.skin) : L.bottomColour, lw = (legBare ? 0.88 : 1) * g.bw;
    for (const [side, at, as] of [[1, p.rt, p.rs], [-1, p.lt, p.ls]]) {
      const hx = 120 + side * 23 * g.hp;
      const hip = [hx, hipY], d1 = dir(at, side), knee = [hip[0] + d1[0] * thighLen, hip[1] + d1[1] * thighLen];
      const d2 = dir(as, side), ankle = [knee[0] + d2[0] * shinLen, knee[1] + d2[1] * shinLen];
      out.push({ pts: B([hip, knee]), closed: false, smooth: false, line: legC, width: 34 * lw });
      out.push({ pts: B([knee, ankle]), closed: false, smooth: false, line: legC, width: 28 * lw });
      if (legBare && L.legwear === "striped") for (const [a, b2, w] of [[hip, knee, 34 * lw], [knee, ankle, 28 * lw]]) {
        const len = Math.hypot(b2[0] - a[0], b2[1] - a[1]), ux = (b2[0] - a[0]) / len, uy = (b2[1] - a[1]) / len;
        const stop = len - (b2 === ankle && (L.shoes === "boots" || L.shoes === "witchboots") ? 66 : 4);   // not under the boots
        for (let k = 14; k < stop; k += 18) { const cx = a[0] + ux * k, cy = a[1] + uy * k, h = w / 2 - 6;
          out.push({ pts: B([[cx - uy * h, cy + ux * h], [cx + uy * h, cy - ux * h]]), closed: false, smooth: false, line: L.accent, width: 8 }); }
      }
      if (L.bottom === "jeans" && !dress) line(B([[hip[0] + side * 13 * lw, hip[1] + 20], [ankle[0] + side * 11 * lw, ankle[1] - 6]]), shade(L.bottomColour, 0.25), 1.4);
      if (L.bottom === "shorts" && !dress) {        // shorts: straight hems, a little wider than the leg
        const n = [d1[1], -d1[0]], w0 = 19 * lw, w1 = 21 * lw, e = [hip[0] + d1[0] * 52, hip[1] + d1[1] * 52];
        add(B([[hip[0] + n[0] * w0, hip[1] - 8 + n[1] * w0], [e[0] + n[0] * w1, e[1] + n[1] * w1], [e[0] - n[0] * w1, e[1] - n[1] * w1],
               [hip[0] - n[0] * w0, hip[1] - 8 - n[1] * w0]]), { fill: L.bottomColour, smooth: false });
        line(B([[e[0] + n[0] * w1, e[1] + n[1] * w1], [e[0] - n[0] * w1, e[1] - n[1] * w1]]), shade(L.bottomColour, -0.25), 2);
      }
      const fx = ankle[0] + side * 8;
      if (L.shoes === "boots" || L.shoes === "witchboots") out.push({ pts: B([[ankle[0] - d2[0] * 62, ankle[1] - d2[1] * 62], ankle]), closed: false, smooth: false, line: L.shoesColour, width: 31 * lw });
      if (L.shoes === "witchboots") {                // pointed toes that curl up, and a buckle
        const ax = ankle[0], ay = ankle[1];
        add(B([[ax - 14 * side, ay - 6], [ax - 15 * side, ay + 18], [ax + 24 * side, ay + 21], [ax + 44 * side, ay + 12], [ax + 52 * side, ay - 2],
               [ax + 42 * side, ay + 4], [ax + 22 * side, ay + 2], [ax + 12 * side, ay - 8]]), { fill: L.shoesColour, smooth: true });
        add(B([[ax - 9, ay - 40], [ax + 9, ay - 40], [ax + 9, ay - 28], [ax - 9, ay - 28]]), { fill: "none", line: L.jewel, width: 2.4, smooth: false });
      } else if (L.shoes === "flats") {
        add(B(ellipse(fx, ankle[1] + 12, 20, 9, 14)), { fill: L.shoesColour });
      } else {
        add(B(ellipse(fx, ankle[1] + 10, 24, 12, 14)), { fill: L.shoesColour });
        line(B([[fx - 21, ankle[1] + 18], [fx, ankle[1] + 22], [fx + 21, ankle[1] + 18]]), L.shoes === "sneakers" ? "#e8e8ec" : shade(L.shoesColour, 0.25), L.shoes === "sneakers" ? 3 : 2);
      }
    }
    if (!dress) {                                   // hips: from her waist, tapering smoothly into the tops of her thighs
      const hx = 23 * g.hp, half = 17 * lw, out = hx + half, inn = hx - half, wt = 52 * g.wf(366);
      add(B(sym([[120, 356], [120 + wt, 356], [120 + wt + 3, 376], [120 + (wt + out) / 2 + 2, 400], [120 + out, 424], [120 + hx, 432],
                 [120 + inn, 428], [120 + inn * 0.45, 421], [120, 420]])), { fill: L.bottomColour });
    }
    const hem = hipY + thighLen * (robe ? 1.3 : dress ? 0.78 : 0.62);
    if (L.bottom === "skirt" && !dress) add(B(W(sym([[120, 352], [168, 352], [176, 382], [190, hem - 22], [198, hem], [160, hem + 6], [120, hem + 4]]))), { fill: L.bottomColour });

    // neck, then the top (shoulders rise with each breath and a shrug)
    add(B([[106, 168], [106, 168], [105, 206], [120, 214], [135, 206], [134, 168], [134, 168]].map(([x, y]) => [x, y + by * 0.6])),
      { fill: skinD, smooth: false });
    if (L.necklace === "choker") line(B([[106, 196], [120, 201], [134, 196]].map(([x, y]) => [x, y + by * 0.6])), "#1c1c22", 4);
    const torso0 = robe
      ? [[120, 211], [142, 201], [170, 207], [184, 222], [180, 262], [170, 300], [166, 330], [180, 372], [204, hem - 60], [222, hem], [196, hem - 16],
         [178, hem + 8], [160, hem - 12], [140, hem + 10], [120, hem - 8]]
      : dress
      ? [[120, 211], [142, 201], [170, 207], [184, 222], [180, 262], [170, 300], [166, 330], [178, 370], [194, hem - 30], [204, hem], [162, hem + 6], [120, hem + 4]]
      : [[120, 211], [142, 201], [170, 207], [184, 222], [180, 262], [170, 300], [166, 338], [172, 370], [120, 376]];
    const torso = W(sym(torso0));
    if (L.top === "hoodie") line(B(up([[86, 214], [104, 206], [120, 236], [136, 206], [154, 214]])), topD, 10);      // the hood behind the neck
    add(B(up(torso)), { fill: top });
    // the pattern on her top (worked out inside the outline, so it never spills over the edge)
    const pat = L.pattern, ac = L.accent;
    if (pat !== "plain") {
      const ys = torso.map((q) => q[1]), y0 = 224, y1 = Math.max(...ys) - 6;
      if (pat === "stripes" || pat === "plaid") {
        for (let y = y0; y < y1; y += 13) { const sp = span(torso, y); if (sp && sp[1] - sp[0] > 12) out.push({ pts: B(up([[sp[0] + 4, y], [sp[1] - 4, y]])), closed: false, smooth: false, line: ac, width: pat === "plaid" ? 2 : 4, alpha: pat === "plaid" ? 0.55 : 1 }); }
      }
      if (pat === "plaid") {
        for (let x = 70; x < 172; x += 15) {
          let a = null, b = null;
          for (let y = y0; y < y1; y += 3) if (inside(torso, x, y)) { if (a === null) a = y; b = y; }
          if (a !== null && b - a > 10) out.push({ pts: B(up([[x, a + 2], [x, b - 2]])), closed: false, smooth: false, line: shade(ac, -0.3), width: 2, alpha: 0.55 });
        }
      }
      if (pat === "dots" || pat === "floral") {
        const step = pat === "dots" ? 15 : 21;
        for (let y = y0 + 4, row = 0; y < y1; y += step, row++) for (let x = 60 + (row % 2) * step / 2; x < 182; x += step) {
          if (!inside(torso, x - 5, y) || !inside(torso, x + 5, y) || !inside(torso, x, y + 5) || !inside(torso, x, y - 5)) continue;
          if (pat === "dots") { add(B(up(ellipse(x, y, 3, 3, 8))), { fill: ac }); continue; }
          const petals = []; for (let i = 0; i < 10; i++) { const a = (i / 10) * Math.PI * 2 + row, r = i % 2 ? 2 : 6; petals.push([x + r * Math.cos(a), y + r * Math.sin(a)]); }
          add(B(up(petals)), { fill: ac }); add(B(up(ellipse(x, y, 1.8, 1.8, 6))), { fill: "#f5c400" });
        }
      }
    }
    // necklines and details for each kind of top
    const neckSkin = (pts) => add(B(up(W(pts))), { fill: L.skin, smooth: false });
    if (L.top === "jacket") add(B([[97, 200], [97, 200], [120, 228], [143, 200], [143, 200], [120, 215]].map(([x, y]) => [x, y + by + sl])), { fill: shade(top, 0.28), smooth: false });
    if (L.top === "tee") line(B(up([[102, 205], [120, 217], [138, 205]])), topD, 3.5);
    if (robe) {                                                  // a pointed collar and a sash in the pattern colour
      add(B(up([[96, 202], [84, 226], [112, 222], [120, 240], [128, 222], [156, 226], [144, 202], [120, 216]])), { fill: shade(top, 0.18), smooth: false });
      line(B(W([[66, 330], [120, 336], [174, 330]])), ac, 6);
    }
    if (L.top === "tank" || L.top === "dress") neckSkin([[120, 211], [104, 204], [100, 208], [108, 226], [120, 234], [132, 226], [140, 208], [136, 204]]);
    if (L.top === "blouse") {
      neckSkin([[120, 211], [104, 204], [102, 206], [120, 238], [138, 206], [136, 204]]);
      add(B(up([[100, 202], [92, 214], [110, 222], [120, 238]])), { fill: shade(top, 0.15), line: topD, width: 1, smooth: false });
      add(B(up([[140, 202], [148, 214], [130, 222], [120, 238]])), { fill: shade(top, 0.15), line: topD, width: 1, smooth: false });
    }
    if (L.top === "sweater") { line(B(up([[100, 204], [120, 214], [140, 204]])), topD, 6); line(B(W([[70, 364], [120, 368], [170, 364]])), topD, 6); }
    if (L.top === "hoodie") {
      line(B(up([[112, 214], [110, 252]])), "#e8e8ec", 1.6); line(B(up([[128, 214], [130, 252]])), "#e8e8ec", 1.6);
      add(B(W([[84, 334], [156, 334], [162, 360], [78, 360]])), { fill: "none", line: topD, width: 2, smooth: false });
    }
    if (L.belt === "on" && !dress && L.top !== "hoodie" && L.top !== "sweater") {
      line(B(W([[70, 366], [120, 370], [170, 366]])), "#1b1d27", 5);
      add(B([[114, 364], [126, 364], [126, 373], [114, 373]]), { fill: "none", line: L.jewel, width: 1.6, smooth: false });
    }
    if (L.necklace === "moon") {
      line(B(up([[104, 206], [110, 224], [120, 232], [130, 224], [136, 206]])), L.jewel, 1.4);
      add(B(up([[114, 234], [120, 231], [126, 236], [127, 244], [122, 250], [115, 251], [121, 246], [122, 240], [118, 236]])), { fill: L.jewel, line: shade(L.jewel, -0.35), width: 0.8 });
    }
    if (L.necklace === "chain" || L.necklace === "pendant") {
      line(B(up([[104, 206], [110, 224], [120, 232], [130, 224], [136, 206]])), L.jewel, 1.4);
      if (L.necklace === "pendant") add(B(up(ellipse(120, 237, 3.6, 4.8, 10))), { fill: L.jewel, line: shade(L.jewel, -0.3), width: 0.8 });
    }

    // face (jaw and chin shape it)
    const face = sym([[120, 58], [150, 62], [168, 84], [172, 116], [166, 146], [152, 168], [134, 182], [120, 185]])
      .map(([x, y]) => [120 + (x - 120) * (1 + (y > 130 ? 0.15 * L.jaw * (y - 130) / 55 : 0)), y > 140 ? 140 + (y - 140) * (1 + 0.2 * L.chin) : y]);
    add(H_(face), { fill: L.skin });
    const blush = p.blush * 2 * L.blush;
    if (blush > 0.02) for (const cx of [92, 148]) add(H_(ellipse(cx, 150, 11, 6, 10)), { fill: "#ff6f8a", alpha: Math.min(0.6, 0.35 * blush) });
    if (L.freckles > 0.02) for (const [fx, fy] of FRECKLES) add(H_(ellipse(fx, fy, 1.3, 1.1, 6)), { fill: shade(L.skin, -0.38), alpha: Math.min(1, L.freckles * 0.9) });
    // eyes, eyeshadow and brows
    const es = 1 + 0.22 * L.eyeSize, ecy = 124 - 5 * L.eyeHeight, gap = 22 + 5 * L.eyeSpacing;
    for (const side of [-1, 1]) {
      const cx = 120 + side * gap, cy = ecy, op = Math.max(0, Math.min(1, p.open));
      const E = (dx, dy) => [cx + dx * es, cy + dy * es - L.eyeTilt * 3 * (dx * side) / 14];
      if (L.shadowAmount > 0.02) add(H_(ellipse(cx, cy - 5 * es, 17 * es, 9 * es, 12)), { fill: L.shadow, alpha: 0.5 * L.shadowAmount });
      const lash = 2.6 * (1 + 0.9 * L.lashes);
      if (op > 0.12) {
        const h = 9.5 * op;
        add(H_([E(-14, 1), E(-7, -h), E(7, -h), E(14, 1), E(7, h * 0.75), E(-7, h * 0.75)]), { fill: "#ffffff" });
        const ix = cx + p.gx, iy = cy + p.gy * 0.8 + 1, r = Math.min(7.2 * es, (2 + h * 0.75) * es) * (1 + 0.15 * L.irisSize);
        add(H_(ellipse(ix, iy, r * 0.92, r, 12)), { fill: L.eyes });
        add(H_(ellipse(ix, iy, r * 0.45, r * 0.5, 10)), { fill: "#1a1020" });
        add(H_(ellipse(ix - 2.2, iy - 2.6, 1.9, 1.9, 8)), { fill: "#ffffff" });
        const o = side;
        line(H_([E(-15 * o, 2), E(-7 * o, -h - 1.5), E(7 * o, -h - 1.5), E(15 * o, -1), E(19 * o, -5 - 2 * L.lashes)]), "#2a1418", lash);
      } else {
        line(H_([E(-14, 1), E(0, 5), E(14, 1)]), "#2a1418", lash);
      }
      const b = cy - 17 * es - p.brow - 3 * L.browHeight;
      line(H_([[cx - 12 * side, b + 2], [cx, b - 2 - 2 * L.browArch], [cx + 12 * side, b + 1 - p.browTilt * 3.5]]), hairD, 3.2 * (1 + 0.55 * L.browThick));
    }
    const ns = 1 + 0.25 * L.noseSize, nl = 1 + 0.2 * L.noseLength;
    line(H_([[121, 132], [117, 148], [123, 150]].map(([x, y]) => [120 + (x - 120) * ns, 132 + (y - 132) * ns * nl])), skinD, 1.8);
    // mouth and lips
    const sm = p.smile, m = Math.max(0, p.mouth), my = 163 + 4.6 * L.chin, mw = 1 + 0.18 * L.mouthWidth, lf = 1 + 0.6 * L.lipFull;
    const lipD = shade(L.lips, -0.3);
    const lc = [120 - (14 + sm * 1.5) * mw, my - sm * 4], rc = [120 + (14 + sm * 1.5) * mw, my - sm * 4];
    if (m > 0.06) {
      const tp = [120, my - 1.5 + m * 1.5 - sm], bt = [120, my + 3 + m * 13 + sm * 2];
      add(H_([lc, [120 - 7 * mw, tp[1] - 0.5], tp, [120 + 7 * mw, tp[1] - 0.5], rc, [120 + 8 * mw, bt[1] - 1], bt, [120 - 8 * mw, bt[1] - 1]]),
        { fill: "#5b1622", line: L.lips, width: 1.6 + 1.2 * lf });
      if (m > 0.3) add(H_([[112, tp[1] + 0.6], [128, tp[1] + 0.6], [127, tp[1] + 3.4], [113, tp[1] + 3.4]]), { fill: "#fbf3ee", smooth: false });
      if (m > 0.45) add(H_(ellipse(120, bt[1] - 3, 5, 2.4, 8)), { fill: "#d4606d" });
    } else {
      const ml = my + sm * 3.2;
      add(H_([lc, [120 - 8 * mw, ml - 2.8 * lf + sm * 0.6], [120 - 2.5, ml - 2.4 * lf], [120, ml - 1.6 * lf], [120 + 2.5, ml - 2.4 * lf],
              [120 + 8 * mw, ml - 2.8 * lf + sm * 0.6], rc, [120 + 7 * mw, ml], [120 - 7 * mw, ml]]), { fill: L.lips });
      add(H_([lc, [120 - 7 * mw, ml], [120 + 7 * mw, ml], rc, [120 + 8 * mw, ml + 3.6 * lf], [120, ml + 4.4 * lf], [120 - 8 * mw, ml + 3.6 * lf]]), { fill: shade(L.lips, 0.08) });
      line(H_([lc, [120 - 7 * mw, ml], [120 + 7 * mw, ml], rc]), lipD, 1.6);
    }
    // front hair, then the locks framing her face (or a braid over her shoulder)
    add(H_(tuck(FRONT[L.bangs] || FRONT.swept)), { fill: L.hair });
    if (L.bangs === "swept") add(H_(tuck([[140, 79], [152, 82], [162, 96], [164, 86], [156, 72]])), { fill: hairL });
    if (L.bangs === "straight") for (const x of [88, 104, 122, 140, 156]) line(H_(tuck([[x + 2, 64], [x, 84], [x - 1, 99]])), hairD, 1.2);
    if (L.bangs === "part" && !witchHat) line(H_([[120, 46], [120, 60]]), hairD, 1.5);
    const locks = hs === "long" || hs === "wavy" ? LOCKS.long.map(stretch) : hs === "bob" ? LOCKS.bob : LOCKS.wisp;
    for (const lk of locks) add(swayed(tuck(lk), 3), { fill: L.hair });
    if (hs === "braid") {
      const n = 8, len = 138 * hl, links = [];
      for (let i = 0; i < n; i++) links.push([72 - i * 1.2 + (i % 2 ? 3 : -3), 166 + (len * i) / n]);
      links.forEach(([x, y], i) => add(swayed(ellipse(x, y, 12.5 - 0.4 * i, 11, 12), 4), { fill: L.hair, line: hairD, width: 1.2 }));
      const [ex, ey] = links[n - 1];
      add(swayed(ellipse(ex, ey + 12, 6, 3.5, 10), 4), { fill: L.accent });
      add(swayed([[ex - 7, ey + 14], [ex + 7, ey + 14], [ex + 4, ey + 32], [ex, ey + 26], [ex - 4, ey + 32]], 4), { fill: L.hair });
    }
    // earrings
    const lobe = (side) => [120 + side * 49, 152];
    for (const side of [-1, 1]) {
      const [ex, ey] = lobe(side);
      if (L.earrings === "studs") add(H_(ellipse(ex, ey, 2.6, 2.6, 8)), { fill: L.jewel, line: shade(L.jewel, -0.35), width: 0.6 });
      if (L.earrings === "hoops") add(H_(ellipse(ex, ey + 8, 6.5, 8, 14)), { fill: "none", line: L.jewel, width: 1.8 });
      if (L.earrings === "drops") { line(H_([[ex, ey], [ex, ey + 9]]), L.jewel, 1.2); add(H_(ellipse(ex, ey + 13, 3.2, 4.4, 10)), { fill: L.jewel }); }
    }
    // headset: band, ear cup, mic boom and its light
    // headset / headphones / earbuds (an accessory; the light on the mic shows what she's doing)
    const hsC = L.headsetColour;
    if (L.headset === "mic" || L.headset === "headphones") {
      const big = L.headset === "headphones";
      line(H_([[58, 128], [56, 70], [120, 26], [184, 70], [182, 128]]), hsC, big ? 6 : 4);
      add(H_(ellipse(58, 132, big ? 13 : 9, big ? 18 : 13, 12)), { fill: hsC, line: "#11151f", width: 1.5 });
      if (big) add(H_(ellipse(182, 132, 13, 18, 12)), { fill: hsC, line: "#11151f", width: 1.5 });
      if (!big) {
        line(H_([[60, 140], [66, 166], [84, 176], [96, 174]]), hsC, 3);
        add(H_(ellipse(98, 173, 4.2, 3.4, 10)), { fill: p.mic, line: "#11151f", width: 1 });
        if (p.micGlow > 0.02) add(H_(ellipse(98, 173, 9, 8, 12)), { fill: p.mic, alpha: 0.28 * p.micGlow });
      }
    }
    if (L.headset === "earbuds") for (const side of [-1, 1]) {
      add(H_(ellipse(120 + side * 50, 140, 4.5, 5, 10)), { fill: hsC, line: "#11151f", width: 0.8 });
      line(H_([[120 + side * 50, 145], [120 + side * 51, 160]]), hsC, 2.2);
    }
    // hats
    const hc = L.hatColour, hcD = shade(hc, -0.25);
    if (L.hat === "beanie") {
      add(H_([[62, 98], [60, 62], [82, 28], [120, 14], [158, 28], [180, 62], [178, 98]]), { fill: hc });
      add(H_([[58, 80], [182, 80], [184, 102], [56, 102]]), { fill: hcD, smooth: false });
      add(H_(ellipse(120, 8, 13, 12, 12)), { fill: hcD });
    }
    if (L.hat === "cap") {
      add(H_([[64, 94], [68, 56], [94, 30], [120, 24], [146, 30], [172, 56], [176, 94]]), { fill: hc });
      add(H_(ellipse(120, 94, 72, 10, 16)), { fill: hcD });
      line(H_([[120, 26], [120, 88]]), hcD, 1.2);
    }
    if (L.hat === "bow") {
      add(H_([[150, 56], [172, 40], [176, 72]]), { fill: hc }); add(H_([[150, 56], [130, 40], [126, 70]]), { fill: hc });
      add(H_(ellipse(150, 56, 6, 6, 10)), { fill: hcD });
    }
    if (L.hat === "headband") line(H_([[62, 100], [70, 64], [96, 42], [120, 36], [144, 42], [170, 64], [178, 100]]), hc, 7);
    if (witchHat) {                                     // the witch hat: over all her hair; its tip bends and sways
      const bend = p.sway * 2.5 + Math.sin((p.t || 0) * 1.3) * 4;
      add(H_(ellipse(120, 76, 104, 18, 28)), { fill: hcD });
      add(H_([[68, 78], [82, 30], [98, -20], [114, -62], [136 + bend * 0.4, -98], [168 + bend, -122], [160 + bend, -96], [146 + bend * 0.5, -62],
              [140, -20], [150, 30], [172, 78], [120, 86]]), { fill: hc });
      line(H_([[146 + bend * 0.5, -60], [140, -20], [150, 30], [164, 72]]), hcD, 3);
      add(H_([[74, 72], [78, 52], [162, 52], [168, 72], [120, 78]]), { fill: L.accent });                 // the band
      add(H_([[110, 50], [130, 50], [130, 74], [110, 74]]), { fill: "none", line: L.jewel, width: 3, smooth: false });
      add(H_(ellipse(120, 82, 104, 9, 28)), { fill: hc, alpha: 0.9 });                                       // the front of the brim
    }
    // glasses (in front of everything on her face)
    if (L.glasses !== "none") {
      const fwid = 2.2 * (1 + 0.6 * L.frameThick), gs = 1 + 0.5 * (es - 1), fc = L.frames;
      for (const side of [-1, 1]) {
        const cx = 120 + side * gap, cy = ecy + 1;
        let lens;
        if (L.glasses === "round") lens = ellipse(cx, cy, 17 * gs, 15 * gs, 16);
        else if (L.glasses === "oval") lens = ellipse(cx, cy, 19 * gs, 12.5 * gs, 16);
        else if (L.glasses === "square") lens = [[-18, -12], [18, -12], [19, -11], [19, 11], [18, 12], [-18, 12], [-19, 11], [-19, -11]].map(([x, y]) => [cx + x * gs, cy + y * gs]);
        else lens = [[-16, -7], [-4, -11], [12, -13], [23, -17], [21, -4], [15, 9], [2, 13], [-12, 11], [-18, 2]].map(([x, y]) => [cx + x * side * gs, cy + y * gs]);
        add(H_(lens), { fill: "#ffffff", alpha: 0.12, smooth: L.glasses !== "square" });
        add(H_(lens), { fill: "none", line: fc, width: fwid, smooth: L.glasses !== "square" });
        line(H_([[cx + side * 18 * gs, cy - 6], [120 + side * 50, cy - 9]]), fc, fwid);
      }
      const inner = gap - 16 * gs;
      line(H_([[120 - inner, ecy - 1], [120, ecy - 4], [120 + inner, ecy - 1]]), fc, fwid);
    }
    // the glowing screen she types on while she works
    if (p.panel > 0.03) {
      add(B([[46, 352], [194, 352], [182, 300], [58, 300]]), { fill: "#22e05a", alpha: 0.16 * p.panel, line: "#22e05a", width: 1.5, smooth: false });
      for (let i = 0; i < 3; i++) line(B([[72 + i * 4, 314 + i * 11], [150 - i * 18, 314 + i * 11]]), "#22e05a", 2);
    }
    // arms: skin, then the sleeve (long, short or none), cuff, hand
    const sleeve = { jacket: "long", sweater: "long", hoodie: "long", robe: "long", tank: "none" }[L.top] || "short";
    let wandAt = null;
    for (const [side, ua, fa] of [[1, p.ru, p.rf], [-1, p.lu, p.lf]]) {
      const sh = [120 + side * 52 * g.sh, 216 + by + sl], d1 = dir(ua, side), el = [sh[0] + d1[0] * 78, sh[1] + d1[1] * 78];
      const d2 = dir(fa, side), wr = [el[0] + d2[0] * 70, el[1] + d2[1] * 70], hd = [wr[0] + d2[0] * 9, wr[1] + d2[1] * 9];
      if (sleeve === "long") {
        out.push({ pts: B([sh, el]), closed: false, smooth: false, line: top, width: 25 * g.bw });
        out.push({ pts: B([el, wr]), closed: false, smooth: false, line: top, width: 21 * g.bw });
        out.push({ pts: B([[el[0] + d2[0] * 58, el[1] + d2[1] * 58], wr]), closed: false, smooth: false, line: topD, width: 22 * g.bw });   // cuff
      } else {
        out.push({ pts: B([sh, el]), closed: false, smooth: false, line: L.skin, width: 19 * g.bw });
        out.push({ pts: B([el, wr]), closed: false, smooth: false, line: L.skin, width: 16 * g.bw });
        if (sleeve === "short") out.push({ pts: B([sh, [sh[0] + d1[0] * 40, sh[1] + d1[1] * 40]]), closed: false, smooth: false, line: top, width: 27 * g.bw });
        else add(B(ellipse(sh[0], sh[1] - 2, 10 * g.bw, 9, 10)), { fill: L.skin });
      }
      if (robe) { const nn = [-d2[1], d2[0]], e0 = [el[0] + d2[0] * 34, el[1] + d2[1] * 34], w0 = [wr[0] + d2[0] * 4, wr[1] + d2[1] * 4];
        add(B([[e0[0] + nn[0] * 12, e0[1] + nn[1] * 12], [w0[0] + nn[0] * 24, w0[1] + nn[1] * 24], [w0[0] - nn[0] * 24, w0[1] - nn[1] * 24],
               [e0[0] - nn[0] * 12, e0[1] - nn[1] * 12]]), { fill: topD, smooth: false });                    // a bell sleeve
        line(B([[w0[0] + nn[0] * 24, w0[1] + nn[1] * 24], [w0[0] - nn[0] * 24, w0[1] - nn[1] * 24]]), L.accent, 3); }
      const holding = L.prop === "wand" && side === 1;
      hand(wr, d2, side, holding ? 0 : p.open_hand == null ? 0.5 : p.open_hand);
      if (holding) wandAt = [wr, d2];                                                    // (drawn after both arms: over everything)
    }
    if (wandAt) {                                                                        // the wand, a star at its tip, then her hand round it
      const [wr, d2] = wandAt;
      {
        const a = Math.atan2(d2[1], d2[0]) - 2.45, wd = [Math.cos(a), Math.sin(a)], base = [wr[0] + d2[0] * 10, wr[1] + d2[1] * 10];
        const tip = [base[0] + wd[0] * 62, base[1] + wd[1] * 62];
        out.push({ pts: B([[base[0] - wd[0] * 10, base[1] - wd[1] * 10], tip]), closed: false, smooth: false, line: "#3b2416", width: 4.5 });
        const glow = 0.35 + 0.25 * Math.sin((p.t || 0) * 4) + (p.spark || 0) * 0.4, sp = [];
        for (let i = 0; i < 10; i++) { const ang = -Math.PI / 2 + i * Math.PI / 5 + (p.t || 0) * 0.8, r = i % 2 ? 4 : 10; sp.push([tip[0] + r * Math.cos(ang), tip[1] + r * Math.sin(ang)]); }
        add(B(ellipse(tip[0], tip[1], 15, 15, 14)), { fill: "#fff3b0", alpha: Math.min(0.45, glow * 0.4) });
        add(B(sp), { fill: "#f5d14a", line: "#c9a227", width: 1, smooth: false });
        if (p.spark > 0.05) for (let i = 0; i < 5; i++) { const ph = ((p.t || 0) * 1.3 + i / 5) % 1, ang = i * 1.9;
          add(B(ellipse(tip[0] + Math.cos(ang) * 40 * ph, tip[1] + Math.sin(ang) * 40 * ph - 10 * ph, 2.6, 2.6, 6)), { fill: "#f5e6a8", alpha: p.spark * (1 - ph) }); }
      }
      hand(wr, d2, 1, 0);                                                                // her fingers wrap over the wand
    }
    // thinking dots
    if (p.dots >= 0) for (let i = 0; i < 3; i++) {
      const a = Math.max(0, Math.sin(p.dots * Math.PI * 2 - i * 0.9));
      add(B(ellipse(190 + i * 13, 44 - i * 7 - a * 4 + Math.min(0, g.top - 20), 4 + a * 1.5, 4 + a * 1.5, 10)), { fill: "#f5c400", alpha: 0.35 + 0.65 * a });
    }
    for (const sh of out) if (sh.fill === "none") sh.fill = "";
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
              ru: 0.12, rf: 0.05, lu: 0.12, lf: 0.05, rt: 0.07, rs: 0.03, lt: 0.07, ls: 0.03, t: 0, fly: 0, bob: 0, spark: 0, open_hand: 0.45 };
  const ease = (cur, target, rate, dt) => cur + (target - cur) * Math.min(1, dt * rate);

  // two-link reach: the [upper, fore] arm angles (dir() convention) that put the hand at target, from the shoulder
  function reach(sh, target, side) {
    const a = 78, b = 79, dx = target[0] - sh[0], dy = target[1] - sh[1], d = Math.min(a + b - 0.5, Math.hypot(dx, dy));
    const base = Math.atan2(dx * side, dy), bend = Math.acos(Math.max(-1, Math.min(1, (a * a + d * d - b * b) / (2 * a * d))));
    const ua = base + bend, el = [sh[0] + Math.sin(ua) * side * a, sh[1] + Math.cos(ua) * a];
    return [ua, Math.atan2((target[0] - el[0]) * side, target[1] - el[1])];
  }
  function step(t, dt) {
    const st = S.state, since = t - S.since;
    P.t = t;
    // flying on her broom: always, or while she's busy (thinking, working)
    const br = look.broom || "none", flying = br === "always" || (br === "busy" && (st === "think" || st === "work"));
    P.fly = ease(P.fly, flying ? 1 : 0, 1.6, dt);
    P.bob = Math.sin(t * 1.7) * 7 * P.fly;
    P.spark = ease(P.spark, look.prop === "wand" && (st === "work" || st === "think" || st === "happy") ? 1 : 0, 3, dt);
    P.open_hand = ease(P.open_hand, st === "wave" || st === "happy" || st === "confirm" || st === "error" ? 1 : st === "work" ? 0.6 : 0.4, 6, dt);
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
    const f = P.fly, kick = Math.sin(t * 1.3) * 0.12 * f;                       // side-saddle on the broom: knees to one side, feet swinging
    P.rt = ease(P.rt, (0.07 - shift) * (1 - f) + 1.25 * f, 3, dt); P.lt = ease(P.lt, (0.07 + shift) * (1 - f) - 1.05 * f, 3, dt);
    P.rs = ease(P.rs, (0.03 - shift * 0.5) * (1 - f) + (-0.35 + kick) * f, 3, dt); P.ls = ease(P.ls, (0.03 + shift * 0.5) * (1 - f) + (0.05 - kick) * f, 3, dt);
    // arms: blend towards the pose for this state
    let [ru, rf, lu, lf] = pose(st, t, S.talking);
    if (P.fly > 0.05 && (st === "idle" || st === "think" || st === "listen" || st === "speak" && !S.talking)) {   // hands on the broom handle
      const g = geo(look), shR = [120 + 52 * g.sh, 216], shL = [120 - 52 * g.sh, 216];
      const [a1, a2] = reach(shR, [214, 372], 1), [b1, b2] = reach(shL, [150, 396], -1), k = P.fly;
      if (st !== "think") { ru = ru * (1 - k) + a1 * k; rf = rf * (1 - k) + a2 * k; }
      lu = lu * (1 - k) + b1 * k; lf = lf * (1 - k) + b2 * k;
    }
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
    if (settled) { const v = curViews[wantCam].slice(); v[1] -= P.fly * FLY_UP; if (wantCam === "close") v[3] -= P.fly * FLY_UP;
      for (let i = 0; i < 4; i++) S.cam[i] = ease(S.cam[i], v[i], 2.6, dt); }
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

  let canvas = null, last = 0, running = false, curViews = views(look);
  function setLook(l) { look = sanitize(l); curViews = views(look); }
  // a still picture of her with any look (the creator's previews): standing calmly, smiling
  function paint(cv, l, view) {
    const L = sanitize(l), dpr = (typeof window !== "undefined" && window.devicePixelRatio) || 1, cw = cv.clientWidth || cv.width, ch = cv.clientHeight || cv.height;
    cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr);
    const q = Object.assign({}, P, { tilt: 0.03, hx: 0, hy: 0, rx: 0, ry: 0, breathe: 0, lift: 0, gx: 0, gy: 0, open: 1, brow: 1, browTilt: 0,
      mouth: 0, smile: 0.5, sway: 0, blush: 0.5, mic: MIC.idle, micGlow: 0, dots: -1, panel: 0, ru: 0.12, rf: 0.05, lu: 0.12, lf: 0.05,
      rt: 0.07, rs: 0.03, lt: 0.07, ls: 0.03, t: 0, fly: 0, bob: 0, spark: 0, open_hand: 0.45, noRoom: true });
    const ctx = cv.getContext("2d"), v = camera(cw, ch, views(L)[view || "full"]);
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.setTransform(dpr * v.k, 0, 0, dpr * v.k, dpr * v.tx, dpr * v.ty);
    draw(ctx, shapes(q, L));
  }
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
    setLook, paint, sanitize, random,
    look: () => Object.assign({}, look),
    DEFAULT: LOOK, VIEWS, OPTIONS, PRESETS,
    // for the PC window: move on one frame and return what to draw, fitted to a cw x ch canvas
    _frame(cw, ch) {
      const t = now(), dt = Math.min(0.08, last ? t - last : 0.033); last = t; step(t, dt);
      const v = camera(cw, ch, S.cam); return JSON.stringify({ k: v.k, tx: v.tx, ty: v.ty, shapes: shapes(P) });
    },
    // for the PC creator's previews: a still picture of any look, fitted to w x h
    _still(l, view, w, h) {
      const L = sanitize(l), q = Object.assign({}, P, { tilt: 0.03, hx: 0, hy: 0, rx: 0, ry: 0, breathe: 0, lift: 0, gx: 0, gy: 0, open: 1, brow: 1,
        browTilt: 0, mouth: 0, smile: 0.5, sway: 0, blush: 0.5, mic: MIC.idle, micGlow: 0, dots: -1, panel: 0, ru: 0.12, rf: 0.05, lu: 0.12,
        lf: 0.05, rt: 0.07, rs: 0.03, lt: 0.07, ls: 0.03, t: 0, fly: 0, bob: 0, spark: 0, open_hand: 0.45, noRoom: true });
      const v = camera(w, h, views(L)[view || "close"]); return JSON.stringify({ k: v.k, tx: v.tx, ty: v.ty, shapes: shapes(q, L) });
    },
    _shapes: shapes, _views: views, _P: P, _S: S, _step: step, _pose: pose, _camera: camera,     // for tests and screenshots
  };
  if (typeof document !== "undefined" && document.addEventListener) document.addEventListener("visibilitychange", () => { if (!document.hidden && canvas && running) { last = 0; requestAnimationFrame(frame); } });
})();
