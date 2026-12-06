// The realistic 3D Scarlett: shows a rigged .glb model (made from photos in MetaPerson Creator, Avaturn or similar) and brings it
// to life the same way as the cartoon: she breathes, blinks, looks around, moves her mouth while she talks, gestures for each state
// (wave, think, work, listen, confirm, happy, error) and the camera goes close-up to talk and full body otherwise.
//
//   Avatar3D.mount(canvas)   Avatar3D.load(url, token) -> Promise    Avatar3D.unload()
//   Avatar3D.setState(s)  Avatar3D.setView(v)  Avatar3D.speaking(on)  Avatar3D.pulse()  Avatar3D.react()
// Needs vendor/three-avatar.js (three.js + its glTF loader) loaded first.
//
// How it moves the model: face expressions use the model's blend shapes (ARKit names such as eyeBlinkLeft, jawOpen, mouthSmileLeft,
// or Oculus visemes such as viseme_aa); the body uses its skeleton (Mixamo-style names: Hips, Spine, Neck, Head, LeftArm,
// LeftForeArm…). If the model has its own idle animation, that plays and the arms are left to it.
"use strict";
(function () {
  const X = window.THREE3D; if (!X) return;
  const { THREE, GLTFLoader, MeshoptDecoder } = X;
  const now = () => performance.now() / 1000;
  const ease = (cur, target, rate, dt) => cur + (target - cur) * Math.min(1, dt * rate);

  // arm poses for each state, the same angles as the cartoon (avatar.js): [upper arm, forearm] for each side;
  // angle 0 = hanging down, pi/2 = straight out to the side, pi = up, negative = across the body
  function pose(st, t, talking) {
    switch (st) {
      case "wave": return [2.25, 2.85 + Math.sin(t * 9) * 0.38, 0.12, 0.05];
      case "think": return [-0.35, 2.6, 0.2, -1.2];
      case "work": return [0.25, -0.9 + Math.sin(t * 13) * 0.06, 0.25, -0.9 + Math.sin(t * 11 + 1) * 0.06];
      case "listen": return [0.12, -0.7, 0.12, -0.7];
      case "confirm": return [0.35, 2.6, 0.12, 0.05];
      case "happy": return [2.4, 2.75 + Math.sin(t * 7) * 0.1, 2.4, 2.75 + Math.sin(t * 7 + 1) * 0.1];
      case "error": return [0.22, 1.35, 0.22, 1.35];
      case "speak": return talking ? [0.2, -0.45 + Math.sin(t * 2.6) * 0.35, 0.18, -0.3 + Math.sin(t * 2.1 + 1.3) * 0.3] : [0.15, -0.2, 0.12, 0.05];
      default: return [0.12 + Math.sin(t * 0.6) * 0.03, 0.08, 0.12 + Math.sin(t * 0.6 + 2) * 0.03, 0.08];
    }
  }
  const SMILE = { idle: 0.25, listen: 0.35, think: 0, work: 0.1, speak: 0.25, happy: 0.85, error: 0, confirm: 0.1, wave: 0.7 };
  const BROW = { listen: 0.3, think: 0.5, happy: 0.35, error: 0.6, confirm: 0.5, wave: 0.3 };
  const HEAD = { listen: [0.06, 0, 0.05], think: [-0.08, 0.15, -0.06], work: [0.18, 0, 0], error: [0.05, 0, -0.08], confirm: [0, 0, 0.08] };

  let renderer = null, canvas = null, scene, cam, model = null, mixer = null, idleClip = null, running = false, last = 0;
  let rig = {}, morphs = [], box = null, headY = 1.6, height = 1.7;
  const S = { state: "wave", since: now(), talking: false, pulse: 0, blinkAt: now() + 2, blinkT: -1, gazeAt: 0, tgx: 0, tgy: 0, view: "auto",
              camY: 1, camD: 3, camWant: "full", camSince: 0, armBlend: 0 };
  const P = { ru: 0.12, rf: 0.08, lu: 0.12, lf: 0.08, open: 1, mouth: 0, smile: 0.25, brow: 0, hx: 0, hy: 0, hz: 0, gx: 0, gy: 0, sway: 0 };

  function setup(c) {
    canvas = c;
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
    scene = new THREE.Scene();
    cam = new THREE.PerspectiveCamera(28, 1, 0.05, 50);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x334055, 1.6));
    const key = new THREE.DirectionalLight(0xffffff, 2.2); key.position.set(1.2, 2.4, 2.5); scene.add(key);
    const rim = new THREE.DirectionalLight(0x22e05a, 0.9); rim.position.set(-2, 1.8, -2.2); scene.add(rim);   // a hint of Scarlett green
  }

  // ------------------------------------------------------------ finding her bones and blend shapes
  function findRig(root) {
    const bones = []; root.traverse((o) => { if (o.isBone) bones.push(o); });
    const find = (re, not) => bones.find((b) => re.test(b.name.replace(/^mixamorig[:_]?/i, "")) && !(not && not.test(b.name)));
    const r = {
      head: find(/^head$/i) || find(/head/i, /top|end|nub/i), neck: find(/^neck/i), spine: find(/^spine2$|^chest$|upperchest/i) || find(/^spine1?$/i),
      hips: find(/^hips$|^pelvis$/i),
      lu: find(/^leftarm$|^left_?upper_?arm$|^l_?upperarm$/i), lf: find(/^leftforearm$|^left_?lower_?arm$|^l_?forearm$/i),
      ru: find(/^rightarm$|^right_?upper_?arm$|^r_?upperarm$/i), rf: find(/^rightforearm$|^right_?lower_?arm$|^r_?forearm$/i),
      le: find(/^lefteye$|^eye_?l$/i), re: find(/^righteye$|^eye_?r$/i),
    };
    for (const k in r) if (r[k]) r[k].userData.rest = r[k].quaternion.clone();
    return r;
  }
  function findMorphs(root) {
    const out = [];
    root.traverse((o) => { if (o.isMesh && o.morphTargetDictionary && o.morphTargetInfluences) out.push(o); });
    return out;
  }
  // set a blend shape on every mesh that has it (first name that exists wins)
  function morph(names, v) {
    for (const m of morphs) for (const n of names) {
      const i = m.morphTargetDictionary[n]; if (i !== undefined) { m.morphTargetInfluences[i] = v; break; }
    }
  }

  // point a bone so its child (the next joint) lies along a direction in world space
  const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _q = new THREE.Quaternion(), _pq = new THREE.Quaternion(), _wq = new THREE.Quaternion();
  function aim(bone, child, want) {
    if (!bone || !child) return;
    bone.getWorldPosition(_a); child.getWorldPosition(_b); _b.sub(_a).normalize();
    _q.setFromUnitVectors(_b, want);
    bone.getWorldQuaternion(_wq); _wq.premultiply(_q);
    bone.parent.getWorldQuaternion(_pq); bone.quaternion.copy(_pq.invert().multiply(_wq));
    bone.updateMatrixWorld(true);
  }
  // the cartoon's 2D angle as a 3D direction: side is +1 / -1 (her left or right as seen from the front)
  function dir3(a, side, forward) { return new THREE.Vector3(Math.sin(a) * side, -Math.cos(a), forward).normalize(); }
  const childOf = (b) => b && b.children.find((c) => c.isBone);

  // ------------------------------------------------------------ loading the model
  async function load(url, token) {
    const r = await fetch(url, { headers: token ? { Authorization: "Bearer " + token } : {}, cache: "no-store" });
    if (!r.ok) throw new Error(r.status === 404 ? "no model yet" : "HTTP " + r.status);
    const buf = await r.arrayBuffer();
    const loader = new GLTFLoader(); if (MeshoptDecoder) loader.setMeshoptDecoder(MeshoptDecoder);
    const gltf = await new Promise((ok, bad) => loader.parse(buf, "", ok, bad));
    unload();
    model = gltf.scene; scene.add(model);
    model.traverse((o) => { if (o.isMesh) { o.frustumCulled = false; if (o.material) o.material.envMapIntensity = 1; } });
    model.updateMatrixWorld(true);
    box = new THREE.Box3().setFromObject(model);
    const size = box.getSize(new THREE.Vector3()); height = size.y || 1.7;
    // stand her on the floor, in the middle, facing the camera (+z)
    const c = box.getCenter(new THREE.Vector3()); model.position.x -= c.x; model.position.z -= c.z; model.position.y -= box.min.y;
    model.updateMatrixWorld(true);
    rig = findRig(model); morphs = findMorphs(model);
    headY = rig.head ? rig.head.getWorldPosition(new THREE.Vector3()).y : height * 0.92;
    mixer = null; idleClip = null;
    const clip = (gltf.animations || []).find((a) => /idle|stand|breath/i.test(a.name));
    if (clip) { mixer = new THREE.AnimationMixer(model); idleClip = mixer.clipAction(clip); idleClip.play(); }
    S.camY = height * 0.55; S.camD = height * 2.2;
    return { bones: Object.keys(rig).filter((k) => rig[k]), morphs: morphs.reduce((n, m) => n + Object.keys(m.morphTargetDictionary).length, 0),
             animated: !!clip, height };
  }
  function unload() { if (model) { scene.remove(model); model = null; } mixer = null; rig = {}; morphs = []; }

  // ------------------------------------------------------------ every frame
  function step(t, dt) {
    const st = S.state, since = t - S.since;
    if (mixer) mixer.update(dt);
    else for (const k of ["lu", "lf", "ru", "rf", "spine", "neck", "head"]) if (rig[k]) rig[k].quaternion.copy(rig[k].userData.rest);
    // blink
    if (t >= S.blinkAt && S.blinkT < 0) S.blinkT = 0;
    if (S.blinkT >= 0) {
      S.blinkT += dt; const k = S.blinkT / 0.16;
      P.open = k < 0.5 ? 1 - k * 2 : Math.min(1, (k - 0.5) * 2);
      if (k >= 1) { S.blinkT = -1; P.open = 1; S.blinkAt = t + (Math.random() < 0.15 ? 0.25 : 2 + Math.random() * 4); }
    }
    // gaze
    if (t >= S.gazeAt) {
      S.gazeAt = t + 0.8 + Math.random() * 2.6;
      if (st === "think") { S.tgx = -0.25; S.tgy = 0.2; } else if (st === "work") { S.tgx = 0; S.tgy = -0.25; }
      else if (st === "listen" || st === "confirm") { S.tgx = 0; S.tgy = 0; } else { S.tgx = (Math.random() - 0.5) * 0.4; S.tgy = (Math.random() - 0.5) * 0.15; }
    }
    P.gx = ease(P.gx, S.tgx, 12, dt); P.gy = ease(P.gy, S.tgy, 12, dt);
    // face
    S.pulse = Math.max(0, S.pulse - dt * 4);
    const syl = S.talking ? 0.1 + 0.45 * Math.abs(Math.sin(t * 10.5 + Math.sin(t * 3.7) * 2)) * (0.6 + 0.4 * Math.sin(t * 2.3)) : 0;
    P.mouth = ease(P.mouth, Math.max(syl, S.pulse * 0.7), 22, dt);
    P.smile = ease(P.smile, SMILE[st] == null ? 0.2 : SMILE[st], 4, dt);
    P.brow = ease(P.brow, (BROW[st] || 0) + (S.talking ? Math.max(0, Math.sin(t * 3.1)) * 0.25 : 0), 6, dt);
    morph(["eyeBlinkLeft", "eyeBlink_L", "Blink_Left", "blink_left", "EyeBlink_L"], 1 - P.open);
    morph(["eyeBlinkRight", "eyeBlink_R", "Blink_Right", "blink_right", "EyeBlink_R"], 1 - P.open);
    morph(["blink", "Blink", "eyesClosed"], 1 - P.open);
    morph(["jawOpen", "JawOpen", "mouthOpen", "MouthOpen", "viseme_aa", "Mouth_Open"], P.mouth * 0.65);
    morph(["viseme_O", "viseme_oh"], P.mouth * 0.25 * (0.5 + 0.5 * Math.sin(t * 7.3)));
    morph(["mouthSmileLeft", "mouthSmile_L", "MouthSmile_L"], P.smile * 0.8); morph(["mouthSmileRight", "mouthSmile_R", "MouthSmile_R"], P.smile * 0.8);
    morph(["mouthSmile", "Smile", "smile"], P.smile * 0.8);
    morph(["browInnerUp", "BrowInnerUp", "browsUp"], P.brow * 0.7);
    morph(["browDownLeft"], st === "error" || st === "think" ? 0.25 : 0); morph(["browDownRight"], st === "error" || st === "think" ? 0.25 : 0);
    morph(["eyeLookOutLeft"], Math.max(0, P.gx) * 1.5); morph(["eyeLookInRight"], Math.max(0, P.gx) * 1.5);
    morph(["eyeLookInLeft"], Math.max(0, -P.gx) * 1.5); morph(["eyeLookOutRight"], Math.max(0, -P.gx) * 1.5);
    morph(["eyeLookUpLeft", "eyeLookUpRight"], Math.max(0, P.gy) * 1.5); morph(["eyeLookDownLeft"], Math.max(0, -P.gy) * 1.5); morph(["eyeLookDownRight"], Math.max(0, -P.gy) * 1.5);
    // head and body
    const h = HEAD[st] || [0, 0, 0], nod = st === "listen" ? Math.sin(t * 2.2) * 0.04 : 0;
    P.hx = ease(P.hx, h[0] + nod + Math.sin(t * 0.8) * 0.015, 4, dt);
    P.hy = ease(P.hy, h[1] + Math.sin(t * 0.5) * 0.06 + P.gx * 0.3, 3, dt);
    P.hz = ease(P.hz, h[2] + Math.sin(t * 0.37) * 0.03, 3, dt);
    const rot = (b, x, y, z) => { if (b) b.quaternion.multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z))); };
    rot(rig.head, P.hx * 0.6, P.hy * 0.6, P.hz * 0.6); rot(rig.neck, P.hx * 0.4, P.hy * 0.4, P.hz * 0.4);
    rot(rig.spine, Math.sin(t * 1.7) * 0.012, Math.sin(t * 0.42) * 0.03, Math.sin(t * 0.42) * 0.015);    // breathing, weight shift
    for (const [b, k] of [[rig.le, 1], [rig.re, 1]]) if (b) { b.quaternion.copy(b.userData.rest); rot(b, -P.gy * k * 0.6, P.gx * k * 0.6, 0); }
    // arms: posed for every state; with her own idle animation playing, only for the gestures
    const gesture = !["idle", "speak"].includes(st);
    if (model && (!mixer || gesture || S.armBlend > 0.02)) {
      model.updateMatrixWorld(true);
      const [ru, rf, lu, lf] = pose(st, t, S.talking), ar = st === "wave" || st === "happy" ? 7 : 5;
      if (mixer && !gesture) { S.armBlend = Math.max(0, S.armBlend - dt * 3); }
      if (mixer && gesture && S.armBlend === 0) { P.ru = P.lu = 0.12; P.rf = P.lf = 0.08; }
      if (mixer && gesture) S.armBlend = 1;
      P.ru = ease(P.ru, ru, ar, dt); P.rf = ease(P.rf, rf, ar, dt); P.lu = ease(P.lu, lu, ar, dt); P.lf = ease(P.lf, lf, ar, dt);
      for (const [u, f, au, af] of [[rig.ru, rig.rf, P.ru, P.rf], [rig.lu, rig.lf, P.lu, P.lf]]) {
        if (!u || !f) continue;
        const side = Math.sign(u.getWorldPosition(new THREE.Vector3()).x) || 1;
        aim(u, f, dir3(au, side, au < 0 ? 0.6 : 0.12));
        aim(f, childOf(f), dir3(af, side, af < 0 || af > 2 ? 0.7 : 0.25));
      }
    }
    if ((st === "happy" && since > 2.2) || (st === "wave" && since > 2.4)) setState("idle");
    // camera: close-up to talk, whole body otherwise (in auto)
    const close = S.view === "close" || (S.view === "auto" && (["speak", "listen", "confirm"].includes(st) || S.talking));
    const want = close ? "close" : "full";
    if (want !== S.camWant) { S.camWant = want; S.camSince = t; }
    if (S.view !== "auto" || want === "close" || t - S.camSince > 1.4) {
      const fit = (span) => (span / 2) / Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)) / Math.min(1, cam.aspect * 2.2);
      const ty = close ? headY - height * 0.07 : height * 0.53, td = close ? fit(height * 0.46) : fit(height * 1.3);
      S.camY = ease(S.camY, ty, 2.6, dt); S.camD = ease(S.camD, td, 2.6, dt);
    }
    cam.position.set(0, S.camY + (close ? 0.02 : 0.05), S.camD); cam.lookAt(0, S.camY, 0);
  }

  function frame() {
    if (!running) return;
    const t = now(), dt = Math.min(0.05, last ? t - last : 0.016); last = t;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (w && h) {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { renderer.setPixelRatio(dpr); renderer.setSize(w, h, false); }
      cam.aspect = w / h; cam.updateProjectionMatrix();
      if (model) step(t, dt);
      renderer.render(scene, cam);
    }
    requestAnimationFrame(frame);
  }
  function setState(s) {
    if (s === "ready") s = "idle";
    if (s === S.state) return;
    if (s === "idle" && (S.state === "wave" || S.state === "happy") && now() - S.since < 1.6) return;
    S.state = s; S.since = now(); S.gazeAt = 0;
  }

  window.Avatar3D = {
    mount(c) { if (!renderer) setup(c); if (!running) { running = true; last = 0; requestAnimationFrame(frame); } },
    stop() { running = false; },
    load, unload, setState,
    setView(v) { if (["auto", "close", "full"].includes(v)) S.view = v; },
    speaking(on) { S.talking = !!on; }, pulse() { S.pulse = 1; },
    react() { if (S.state === "idle") { S.state = "wave"; S.since = now(); } S.blinkAt = now(); },
    loaded: () => !!model,
    _step: step, _S: S, _P: P, _rig: () => rig, _cam: () => cam,
  };
})();
