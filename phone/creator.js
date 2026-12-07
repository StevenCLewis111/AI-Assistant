// Create-a-Scarlett: change everything about how she looks. Uses the same drawing as the chat (avatar.js), and saves her look
// on the PC (POST /api/avatar), so the phone and the PC window both show it.
"use strict";

// the glowing sliders fill up to the knob: --p is how far along it is
function paintRange(r) { const lo = Number(r.min || 0), hi = Number(r.max || 100); r.style.setProperty("--p", ((Number(r.value) - lo) / ((hi - lo) || 1)) * 100 + "%"); }
document.addEventListener("input", (e) => { if (e.target.type === "range") paintRange(e.target); });
const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { const v = localStorage.getItem("scarlett." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("scarlett." + k, JSON.stringify(v)); } catch {} },
};
const m = location.hash.match(/pair=([\w-]+)/);                     // opened from the PC: the key comes in the link
if (m) { store.set("token", m[1]); history.replaceState(null, "", location.pathname); }
const token = store.get("token", "");
const O = Avatar.OPTIONS;
let look = Avatar.sanitize({}), saved = {}, undo = [], group = store.get("creatorGroup", "Hair"), timer = null;

async function api(path, body) {
  const r = await fetch(path, { method: body ? "POST" : "GET", cache: "no-store",
    headers: { "Authorization": "Bearer " + token, "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  if (r.status === 401) throw new Error("not paired");
  if (!r.ok) throw new Error("HTTP " + r.status);
  return r.json();
}
function hint(t) { $("hint").textContent = t || ""; }
function status(t) { $("saved").textContent = t; }

// only what differs from the default is kept, so the saved look stays small and new options get their defaults
function diff(l) { const d = {}; for (const [k, v] of Object.entries(l)) if (Avatar.DEFAULT[k] !== v) d[k] = v; return d; }
function save(extra) {
  clearTimeout(timer); status("saving…");
  timer = setTimeout(async () => {
    try { const r = await api("/api/avatar", Object.assign({ look: diff(look) }, extra || {})); saved = r.saved || saved; status("saved ✓"); paintPresets(); }
    catch (e) { status(e.message === "not paired" ? "not paired: pair the phone app first" : "not saved: can't reach your PC"); }
  }, extra ? 0 : 500);
}
function change(next, keepUndo) {
  if (!keepUndo) { undo.push(look); if (undo.length > 60) undo.shift(); }
  look = Avatar.sanitize(next); Avatar.setLook(look); paintGroup(); save();
}
const set = (k, v) => change(Object.assign({}, look, { [k]: v }));

// ------------------------------------------------------------ "Start from": presets, your saved looks, random
function card(name, l, onDelete) {
  const b = document.createElement("button"); b.className = "preset";
  const c = document.createElement("canvas"); b.append(c); const s = document.createElement("span"); s.textContent = name; b.append(s);
  b.onclick = () => { change(Object.assign({}, Avatar.DEFAULT, l)); Avatar.react(); };
  if (onDelete) {
    const x = document.createElement("span"); x.className = "del"; x.textContent = "×"; x.title = "Delete this look";
    x.onclick = (e) => { e.stopPropagation(); if (confirm(`Delete "${name}"?`)) onDelete(); }; b.append(x);
  }
  $("presets").append(b); requestAnimationFrame(() => Avatar.paint(c, l, "close"));
}
function paintPresets() {
  $("presets").innerHTML = "";
  for (const [name, l] of Object.entries(saved)) card(name, l, () => { const s = Object.assign({}, saved); delete s[name]; saved = s; save({ remove_saved: name }); });
  for (const [name, l] of Object.entries(Avatar.PRESETS)) card(name, l);
}

// ------------------------------------------------------------ the choices, one group at a time
function paintTabs() {
  $("groups").innerHTML = "";
  for (const g of O.groups) {
    const b = document.createElement("button"); b.textContent = g; b.className = g === group ? "on" : "";
    b.onclick = () => { group = g; store.set("creatorGroup", g); paintTabs(); paintGroup(); }; $("groups").append(b);
  }
}
function opt(label, onName) {
  const d = document.createElement("div"); d.className = "opt";
  const n = document.createElement("span"); n.className = "name"; n.textContent = label; if (onName) n.onclick = onName; d.append(n);
  $("group").append(d); return d;
}
function paintGroup() {
  const box = $("group"); box.innerHTML = "";
  for (const [k, o] of Object.entries(O.styles)) if (o.group === group) {
    const d = opt(o.label), row = document.createElement("div"); row.className = "chips2";
    for (const [v, label] of o.choices) {
      const b = document.createElement("button"); b.textContent = label; b.className = look[k] === v ? "on" : "";
      b.onclick = () => { set(k, v); Avatar.react(); }; row.append(b);
    }
    d.append(row);
  }
  for (const [k, o] of Object.entries(O.colours)) if (o.group === group) {
    const d = opt(o.label), row = document.createElement("div"); row.className = "swatch-row";
    for (const c of o.swatches) {
      const b = document.createElement("button"); b.style.background = c; b.setAttribute("aria-label", o.label + " " + c);
      b.className = look[k] === c ? "on" : ""; b.onclick = () => set(k, c); row.append(b);
    }
    const pick = document.createElement("input"); pick.type = "color"; pick.value = look[k]; pick.title = "Any colour";
    pick.oninput = () => { look = Avatar.sanitize(Object.assign({}, look, { [k]: pick.value })); Avatar.setLook(look); };
    pick.onchange = () => set(k, pick.value); row.append(pick); d.append(row);
  }
  for (const [k, o] of Object.entries(O.sliders)) if (o.group === group) {
    const mid = Avatar.DEFAULT[k];
    const d = opt(o.label + (look[k] !== mid ? " ↺" : ""), () => set(k, mid));
    const r = document.createElement("input"); r.type = "range"; r.min = o.min; r.max = o.max; r.step = 0.05; r.value = look[k];
    let before = null;
    r.oninput = () => { if (!before) before = look; look = Avatar.sanitize(Object.assign({}, look, { [k]: Number(r.value) })); Avatar.setLook(look); };
    r.onchange = () => { if (before) { undo.push(before); before = null; } change(look, true); };
    d.append(r); paintRange(r);
  }
}

// ------------------------------------------------------------ buttons
$("undo").onclick = () => { if (undo.length) change(undo.pop(), true); };
$("random").onclick = () => { change(Avatar.random()); Avatar.react(); };
$("reset").onclick = () => change(Avatar.DEFAULT);
$("saveAs").onclick = () => {
  const name = (prompt("Name this look:", "My look " + (Object.keys(saved).length + 1)) || "").trim().slice(0, 30);
  if (!name) return;
  saved = Object.assign({}, saved, { [name]: diff(look) }); save({ add_saved: { [name]: diff(look) } });   // just this one: the others stay hint(`Saved "${name}". It's at the start of "Start from".`);
};
$("cam").onclick = (e) => {
  const v = e.target.dataset && e.target.dataset.view; if (!v) return;
  Avatar.setView(v); if (window.Avatar3D) Avatar3D.setView(v); for (const b of $("cam").children) b.classList.toggle("on", b === e.target);
};

// ------------------------------------------------------------ the realistic 3D model
let mode = "cartoon", model = null;
function showMode(m) {
  mode = m;
  for (const b of $("modes").children) b.classList.toggle("on", b.dataset.mode === m);
  $("real").classList.toggle("hidden", m !== "3d"); $("cartoon").classList.toggle("hidden", m === "3d");
  const three = m === "3d" && !!model;
  $("preview3d").classList.toggle("hidden", !three); $("preview").classList.toggle("hidden", three);
  document.querySelector(".stageButtons").classList.toggle("hidden", m === "3d");
  $("realStatus").textContent = model ? `Her 3D model is on your PC (${(model.size / 1048576).toFixed(1)} MB). The phone app shows her in 3D.`
                                      : "No 3D model yet. Until you add one, the phone app shows the cartoon.";
}
async function load3D() {
  if (!model || !window.Avatar3D) return;
  Avatar3D.mount($("preview3d")); showMode("3d");
  try { const info = await Avatar3D.load("/api/model", token); Avatar3D.setView("full");
        hint(`Loaded: ${info.bones.length} body joints found, ${info.morphs} face shapes${info.animated ? ", her own idle animation" : ""}.` +
             (info.morphs ? "" : " This model has no face shapes, so she can't blink or move her lips. MetaPerson/Avaturn exports with face shapes fix that.")); }
  catch (e) { hint("Couldn't open that model: " + e.message); }
}
$("modes").onclick = async (e) => {
  const m = e.target.dataset && e.target.dataset.mode; if (!m) return;
  showMode(m); if (m === "3d") load3D();
  try { await api("/api/avatar", { look: diff(look), mode: m === "3d" && model ? "3d" : "cartoon" }); } catch {}
};
$("glb").onchange = async () => {
  const f = $("glb").files[0]; if (!f) return;
  status("uploading " + (f.size / 1048576).toFixed(1) + " MB…");
  try {
    const r = await fetch("/api/model", { method: "POST", headers: { "Authorization": "Bearer " + token, "Content-Type": "model/gltf-binary" }, body: f });
    const j = await r.json(); if (!r.ok) throw new Error(j.error || "HTTP " + r.status);
    model = j.model; status("saved ✓"); await load3D(); Avatar3D.setState("wave");
  } catch (e) { status("not saved"); hint(e.message); }
  $("glb").value = "";
};
$("removeGlb").onclick = async () => {
  if (!model || !confirm("Remove her 3D model from your PC? (The cartoon stays.)")) return;
  try { await fetch("/api/model", { method: "POST", headers: { "Authorization": "Bearer " + token } }); model = null; Avatar3D.unload(); showMode("3d"); hint("Removed."); }
  catch (e) { hint(e.message); }
};
$("tryStates").onclick = (e) => {
  const st = e.target.dataset && e.target.dataset.st; if (!st || !window.Avatar3D) return;
  Avatar3D.speaking(st === "speak"); Avatar3D.setView(st === "speak" ? "close" : "full"); Avatar3D.setState(st);
  if (st === "speak") setTimeout(() => { Avatar3D.speaking(false); Avatar3D.setState("idle"); Avatar3D.setView("full"); }, 4000);
};

// ------------------------------------------------------------ start
Avatar.setView("full"); Avatar.mount($("preview")); $("preview").onclick = () => Avatar.react();
paintTabs(); paintGroup(); paintPresets();
(async () => {
  if (!token) { status("not paired"); hint("Pair the phone app with your PC first (or open this from the PC: Settings > Customise Scarlett)."); return; }
  try {
    const s = await api("/api/status");
    look = Avatar.sanitize(s.avatar && s.avatar.look); saved = (s.avatar && s.avatar.saved) || {};
    Avatar.setLook(look); paintGroup(); paintPresets(); status("saved ✓");
    model = (s.avatar && s.avatar.model) || null;
    if (s.avatar && s.avatar.mode === "3d" && model) load3D(); else showMode("cartoon");
  } catch (e) { status(e.message === "not paired" ? "not paired" : "can't reach your PC"); }
})();
