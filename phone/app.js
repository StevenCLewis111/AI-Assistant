// Scarlett's phone app. Talks to Scarlett on your PC through the private API in core/phone_server.py.
"use strict";

// the glowing sliders fill up to the knob: --p is how far along it is
function paintRange(r) { const lo = Number(r.min || 0), hi = Number(r.max || 100); r.style.setProperty("--p", ((Number(r.value) - lo) / ((hi - lo) || 1)) * 100 + "%"); }
document.addEventListener("input", (e) => { if (e.target.type === "range") paintRange(e.target); });
const $ = (id) => document.getElementById(id);
const store = {                                  // small settings kept on this phone (storage can be blocked: then they just aren't kept)
  get(k, d) { try { const v = localStorage.getItem("scarlett." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("scarlett." + k, JSON.stringify(v)); } catch {} },
  del(k) { try { localStorage.removeItem("scarlett." + k); } catch {} },
};
const NAME = $("name").textContent.trim();
let token = store.get("token", "");
let newBubble = false;
let busy = false, retry = null;

// ------------------------------------------------------------------ pairing (the key arrives in the QR link: …/#pair=KEY)
function takePairingFromLink() {
  const m = location.hash.match(/pair=([\w-]+)/);
  if (m) { token = m[1]; store.set("token", token); history.replaceState(null, "", location.pathname); }
}
function showPairing(on) {
  $("pair").classList.toggle("hidden", !on);
  for (const id of ["chat", "chips"]) $(id).classList.toggle("hidden", on);
  document.querySelector("footer").classList.toggle("hidden", on);
}
$("pairBtn").onclick = () => {
  const link = $("pairLink").value.trim();
  try {
    const u = new URL(link);
    if (u.origin !== location.origin) { location.href = link; return; }   // pair on the address the link names
    location.hash = u.hash; takePairingFromLink(); start();
  } catch { hint("That doesn't look like a pairing link."); }
};
$("unpair").onclick = () => { store.del("token"); token = ""; closeSheet("settings"); showPairing(true); setState("idle", "not paired"); };

// ------------------------------------------------------------------ talking to the PC
async function api(path, body) {
  const r = await fetch(path, { method: body ? "POST" : "GET", headers: { "Authorization": "Bearer " + token,
    "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined, cache: "no-store" });
  if (r.status === 401) { showPairing(true); setState("error", "not paired"); throw new Error("not paired"); }
  return r;
}
async function start() {
  clearTimeout(retry);
  if (!token) { showPairing(true); setState("idle", "not paired"); return; }
  try {
    const s = await (await api("/api/status")).json();
    showPairing(false); setState("idle", "connected · " + s.brain);
    if (s.avatar && s.avatar.look && window.Avatar) Avatar.setLook(s.avatar.look);
    if (s.avatar) use3D(s.avatar.mode === "3d" && s.avatar.model ? s.avatar.model.changed : 0);
    $("about").textContent = `${s.name} ${s.version || ""} on your PC · ${s.skills.length} skills · ${location.host}`;
    if (s.update && !store.get("told-" + s.update, false)) { sys(`Version ${s.update} of ${s.name} is out. Say "update yourself" to install it.`); store.set("told-" + s.update, true); }
    if (!$("chat").children.length) {
      const past = await (await api("/api/history")).json();
      for (const m of past) addMsg(m.role === "user" ? "user" : "bot", m.content);
      if (!past.length) sys(`Hi${s.user ? " " + s.user : ""}! Ask me anything, or tap the mic and talk.`);
    }
  } catch (e) {
    if (e.message === "not paired") return;
    setState("error", "can't reach your PC (is " + NAME + " running?)");
    retry = setTimeout(start, 5000);
  }
}

// ------------------------------------------------------------------ pictures and documents (📎): uploaded to the PC, sent with the message
let files = [];
function paintFiles() {
  const box = $("files"); box.innerHTML = ""; box.classList.toggle("hidden", !files.length);
  for (const f of files) {
    const b = document.createElement("button"); b.className = "chip";
    b.textContent = (f.uploading ? "⏳ " : "📎 ") + (f.name.length > 22 ? f.name.slice(0, 20) + "…" : f.name) + "  ×";
    b.onclick = () => { files = files.filter((x) => x !== f); paintFiles(); }; box.append(b);
  }
}
$("clip").onclick = () => $("pick").click();
$("pick").onchange = async () => {
  for (const file of [...$("pick").files].slice(0, 8 - files.length)) {
    const f = { name: file.name || "photo.jpg", uploading: true }; files.push(f); paintFiles();
    try {
      const r = await fetch("/api/upload", { method: "POST", body: file, headers: { "Authorization": "Bearer " + token,
                            "X-Filename": encodeURIComponent(f.name), "Content-Type": "application/octet-stream" } });
      const j = await r.json(); if (!r.ok) throw new Error(j.error || r.statusText);
      f.path = j.path; f.uploading = false;
    } catch (e) { files = files.filter((x) => x !== f); hint("Couldn't send " + f.name + ": " + e.message); }
    paintFiles();
  }
  $("pick").value = "";
};

async function send(text) {
  text = (text || "").trim();
  if (files.some((f) => f.uploading)) { hint("Wait a moment: still sending your file to the PC…"); return; }
  const sending = files.filter((f) => f.path);
  if (!text && sending.length) text = sending.length === 1 ? "What's this?" : "What are these?";
  if (!text) return;
  if (busy) {                                                               // she's working: this goes into what she's doing
    $("input").value = ""; grow(); addMsg("user", text);
    try {
      const r = await api("/api/chat", { text, attachments: [] });
      const t = await r.text(); const ev = JSON.parse(t.split("\n")[0] || "{}");
      sys(ev.type === "added" ? "She'll read that now." : "She'd just finished: send it again.");
      if (ev.type === "added") newBubble = true;                            // her next words start a new reply under your message
    } catch (e) { sys("Couldn't reach your PC: " + e.message); }
    return;
  }
  files = []; paintFiles();
  busy = true; $("input").value = ""; grow();                            // Send stays on: you can add to it while she works
  addMsg("user", text + sending.map((f) => "\n📎 " + f.name).join("")); caption("“" + text + "”");
  let bot = addMsg("bot", ""), body = bot.querySelector(".body"), shown = "";
  newBubble = false;
  const fresh = () => { if (newBubble) { newBubble = false; shown += body.textContent; bot = addMsg("bot", ""); body = bot.querySelector(".body"); } };
  setState("think", "thinking…");
  const talk = talker();                                                    // she reads it out as she writes it
  let answer = "", usedTool = false, failed = false;
  try {
    const r = await api("/api/chat", { text, attachments: sending.map((f) => f.path) });
    if (!r.ok) throw new Error((await r.json()).error || r.statusText);
    const reader = r.body.getReader(); const dec = new TextDecoder(); let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 1);
        if (!line.trim()) continue;
        const ev = JSON.parse(line);
        if (ev.type === "text") {
          if (ev.text.trim()) fresh();
          body.textContent += ev.text; caption(body.textContent); setState("speak", "answering…"); scroll(); talk.feed(ev.text);
          Avatar.setState("speak");                                         // writing isn't talking: her lips move only with her voice
        }
        else if (ev.type === "tool") { fresh(); toolLine(bot, ev); usedTool = true; setState("think", "using " + ev.name + "…"); Avatar.setState("work"); }
        else if (ev.type === "progress") { fresh(); progressLine(bot, ev.text); setState("think", ev.text.slice(0, 60)); }
        else if (ev.type === "result") { if (/^Error|didn't|couldn't/i.test(ev.text)) failed = true; }
        else if (ev.type === "confirm") { askConfirm(ev); }
        else if (ev.type === "error") { failed = true; body.classList.add("err"); body.textContent += (body.textContent ? "\n" : "") + ev.text; setState("error", "problem"); }
        else if (ev.type === "command") { bot.remove(); sys(ev.text); }
        else if (ev.type === "done") {                                    // (after a mid-answer message: only what came after it)
          answer = ev.text; const t = shown && ev.text.startsWith(shown) ? ev.text.slice(shown.length).trimStart() : shown ? body.textContent : ev.text;
          body.textContent = t; caption(t); }
      }
    }
    if (!document.querySelector(".dot.error")) setState("idle", "ready");
  } catch (e) {
    if (e.message !== "not paired") { body.classList.add("err"); body.textContent = "Couldn't reach your PC: " + e.message; setState("error", "can't reach your PC"); }
  } finally {
    busy = false; scroll();                                               // (her lips follow her voice, not the writing)
    if (usedTool && !failed && answer) Avatar.setState("happy");
    talk.finish();
  }
}

// ------------------------------------------------------------------ "Allow this?"
let confirmId = null;
function askConfirm(ev) {
  confirmId = ev.id; $("confirmText").textContent = ev.question; openSheet("confirm"); Avatar.setState("confirm");
  if (navigator.vibrate) navigator.vibrate(80);
}
async function answerConfirm(yes) {
  closeSheet("confirm"); const id = confirmId; confirmId = null;
  try { await api("/api/confirm", { id, yes }); } catch {}
}
$("yes").onclick = () => answerConfirm(true);
$("no").onclick = () => answerConfirm(false);

// ------------------------------------------------------------------ the conversation on screen
function addMsg(who, text) {
  const d = document.createElement("div"); d.className = "msg " + who;
  const w = document.createElement("span"); w.className = "who"; w.textContent = who === "user" ? "YOU" : NAME.toUpperCase();
  const at = document.createElement("span"); at.className = "stamp";
  at.textContent = new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  const b = document.createElement("div"); b.className = "body"; b.textContent = text;
  d.append(w, at, b); $("chat").append(d); scroll(); return d;
}
function toolLine(bot, ev) {
  const t = document.createElement("div"); t.className = "tool";
  const args = Object.entries(ev.args || {}).map(([k, v]) => `${k}=${v}`).join(", ");
  t.textContent = "▸ using " + ev.name + (args ? " " + args : ""); bot.insertBefore(t, bot.querySelector(".body"));
}
function progressLine(bot, text) {
  const t = document.createElement("div"); t.className = "tool"; t.textContent = "   " + text; bot.insertBefore(t, bot.querySelector(".body")); scroll();
}
function sys(text) { const d = document.createElement("div"); d.className = "msg sys"; d.textContent = text; $("chat").append(d); scroll(); }
function scroll() { const c = $("chat"); c.scrollTop = c.scrollHeight; }
function setState(state, text) { $("dot").className = "dot " + state; $("status").textContent = text; if (window.Avatar) Avatar.setState(state); }
function caption(t) { const c = $("caption"); c.textContent = t.length > 420 ? "…" + t.slice(-420) : t; c.scrollTop = c.scrollHeight; }
let hintTimer; function hint(t) { $("hint").textContent = t; clearTimeout(hintTimer); hintTimer = setTimeout(() => $("hint").textContent = "", 7000); }

// ------------------------------------------------------------------ typing
function grow() { const t = $("input"); t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight, innerHeight * 0.3) + "px"; }
$("input").addEventListener("input", grow);
$("input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send($("input").value); } });
$("send").onclick = () => send($("input").value);
$("chips").onclick = (e) => { const s = e.target.dataset && e.target.dataset.say; if (s) send(s); };

// ------------------------------------------------------------------ talking (the phone's own speech recognition)
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec = null, listening = false;
function listen() {
  if (!SR || !window.isSecureContext) {
    hint("Voice needs the secure https address (Tailscale: see Settings > Phone on your PC). Meanwhile, tap the mic on your keyboard to talk.");
    $("input").focus(); return;
  }
  if (listening) { rec.stop(); return; }
  speechSynthesis.cancel();
  rec = new SR(); rec.lang = navigator.language || "en-US"; rec.interimResults = true; rec.maxAlternatives = 1;
  let finalText = "";
  rec.onstart = () => { listening = true; $("mic").classList.add("on"); setState("listen", "listening…"); };
  rec.onresult = (e) => {
    let interim = ""; finalText = "";
    for (const r of e.results) (r.isFinal ? (finalText += r[0].transcript) : (interim += r[0].transcript));
    $("input").value = finalText + interim; grow();
  };
  rec.onerror = (e) => { if (e.error === "not-allowed") hint("Allow the microphone for this app in your phone's settings."); else if (e.error !== "no-speech" && e.error !== "aborted") hint("Mic problem: " + e.error); };
  rec.onend = () => {
    listening = false; $("mic").classList.remove("on");
    if (finalText.trim()) send(finalText); else { setState("idle", "ready"); }
  };
  try { rec.start(); } catch (e) { hint("Couldn't start the mic: " + e.message); }
}
$("mic").onclick = listen;

// ------------------------------------------------------------------ her voice (the phone's text-to-speech)
const prefs = { speak: store.get("speak", true), convo: store.get("convo", false), voice: store.get("voice", ""), rate: store.get("rate", 1) };
function voices() { return (window.speechSynthesis && speechSynthesis.getVoices()) || []; }
function fillVoices() {
  const sel = $("voice"); const vs = voices(); sel.innerHTML = "";
  for (const v of vs) { const o = document.createElement("option"); o.value = v.name; o.textContent = `${v.name} (${v.lang})`; sel.append(o); }
  if (!prefs.voice && vs.length) {
    const pick = vs.find((v) => /female|samantha|zira|aria|jenny|en-us-x-tpf|en-gb-x-gba/i.test(v.name) && v.lang.startsWith("en"))
      || vs.find((v) => v.lang.startsWith("en")) || vs[0];
    prefs.voice = pick.name;
  }
  sel.value = prefs.voice;
}
if (window.speechSynthesis) { fillVoices(); speechSynthesis.onvoiceschanged = fillVoices; }
function speakable(t) {
  return t.replace(/```[\s\S]*?```/g, " (code on screen) ").replace(/[*_#`>|]/g, "").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
          .replace(/https?:\/\/\S+/g, "a link").replace(/\s+/g, " ").trim();
}
// she talks while she types: each sentence is spoken as soon as it's complete (the phone queues them, so no gaps)
const SENTENCE_END = /(?<!\be\.g|\bi\.e|\bMrs?|\bMs|\bDr|\bvs|\bSt)[.!?…:;]+["')\]]*(?=\s)|\n+/;
function talker() {
  if (!prefs.speak || !window.speechSynthesis) return { feed() {}, finish() {} };
  speechSynthesis.cancel();
  speechSynthesis.speak(new SpeechSynthesisUtterance(""));                  // phones only allow speech started from a tap: this is it
  let buf = "", raw = "", inCode = false, said = 0, ended = 0, finished = false;
  const out = (t) => {
    const words = speakable(t).replace(/\[Skills I used for this:[^\]]*\]/g, " ").replace(/^\s*(?:[-•▸]|\d+[.)])\s+/gm, "").trim();
    if (!/\w/.test(words)) return;
    said++;
    const u = new SpeechSynthesisUtterance(words);
    const v = voices().find((x) => x.name === prefs.voice); if (v) { u.voice = v; u.lang = v.lang; }
    u.rate = prefs.rate;
    u.onstart = () => { setState("speak", "speaking…"); Avatar.speaking(true); };
    u.onboundary = () => Avatar.pulse();
    u.onend = u.onerror = () => { Avatar.speaking(false); ended++; if (finished && ended >= said) done(); };   // quiet between sentences
    speechSynthesis.speak(u);
  };
  const done = () => { Avatar.speaking(false); if (document.querySelector(".dot.error")) return; setState("idle", "ready"); if (prefs.convo && SR && window.isSecureContext) setTimeout(listen, 250); };
  const take = (final) => {
    for (;;) {
      const m = buf.match(SENTENCE_END);
      if (m) { out(buf.slice(0, m.index + m[0].length)); buf = buf.slice(m.index + m[0].length); continue; }
      if (buf.length > 220) { const cut = Math.max(buf.lastIndexOf(", ", 220), buf.lastIndexOf(" ", 220)); if (cut > 40) { out(buf.slice(0, cut + 1)); buf = buf.slice(cut + 1); continue; } }
      break;
    }
    if (final && buf.trim()) { out(buf); buf = ""; }
  };
  return {
    feed(piece) {
      raw += piece;
      for (;;) {                                                            // code blocks stay on screen, not in her mouth
        const i = raw.indexOf("```");
        if (inCode) { if (i < 0) { raw = raw.endsWith("`") ? raw.slice(-2) : ""; break; } raw = raw.slice(i + 3); inCode = false; continue; }
        if (i >= 0) { buf += raw.slice(0, i) + " (code on screen).\n"; raw = raw.slice(i + 3); inCode = true; continue; }
        const keep = raw.length - raw.replace(/`+$/, "").length; buf += raw.slice(0, raw.length - keep); raw = raw.slice(raw.length - keep); break;
      }
      take(false);
    },
    finish() { if (!inCode) buf += raw; raw = ""; take(true); finished = true; if (said && ended >= said) done(); },
  };
}
function speak(text) {
  if (!prefs.speak || !window.speechSynthesis) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(speakable(text));
  const v = voices().find((x) => x.name === prefs.voice); if (v) { u.voice = v; u.lang = v.lang; }
  u.rate = prefs.rate;
  u.onstart = () => { setState("speak", "speaking…"); Avatar.speaking(true); };
  u.onboundary = () => Avatar.pulse();                                     // each spoken word opens her mouth a little wider
  u.onerror = () => { Avatar.speaking(false); setState("idle", "ready"); };
  u.onend = () => { Avatar.speaking(false); setState("idle", "ready"); if (prefs.convo && SR && window.isSecureContext) setTimeout(listen, 250); };
  speechSynthesis.speak(u);
}

// ------------------------------------------------------------------ the avatar: show/hide, face mode (her look: creator.html)
const showAvatar = (on) => { document.body.classList.toggle("noavatar", !on); if (!on) document.body.classList.remove("face"); };
prefs.avatar = store.get("avatar", true); prefs.face = store.get("face", false); prefs.view = store.get("view", "auto");
Avatar.setView(prefs.view);
function paintViews() { for (const b of document.querySelectorAll("#views button")) b.classList.toggle("on", b.dataset.view === prefs.view); }
document.getElementById("views").onclick = (e) => { const v = e.target.dataset && e.target.dataset.view; if (v) { store.set("view", prefs.view = v); Avatar.setView(v); paintViews(); } };
showAvatar(prefs.avatar); document.body.classList.toggle("face", prefs.avatar && prefs.face);
Avatar.mount($("avatar"));
// the realistic 3D Scarlett (when a model has been added in the character creator): everything sent to the cartoon goes to her too
let threeOn = false, threeModel = 0;
for (const fn of ["setState", "speaking", "pulse", "react", "setView"]) {
  const orig = Avatar[fn].bind(Avatar);
  Avatar[fn] = (...a) => { orig(...a); if (threeOn && window.Avatar3D) Avatar3D[fn](...a); };
}
function script(src) { return new Promise((ok, bad) => { const e = document.createElement("script"); e.src = src; e.onload = ok; e.onerror = bad; document.head.append(e); }); }
async function use3D(changed) {
  if (!changed) { if (threeOn) { threeOn = false; Avatar3D.stop(); $("avatar3d").classList.add("hidden"); $("avatar").classList.remove("hidden"); Avatar.mount($("avatar")); } return; }
  if (threeOn && changed === threeModel) return;
  try {
    if (!window.THREE3D) await script("/vendor/three-avatar.js");
    if (!window.Avatar3D) await script("/avatar3d.js");
    $("avatar3d").classList.remove("hidden"); Avatar3D.mount($("avatar3d"));
    await Avatar3D.load("/api/model", token); threeModel = changed; threeOn = true;
    Avatar3D.setView(prefs.view); Avatar.stop(); $("avatar").classList.add("hidden");
  } catch (e) {
    $("avatar3d").classList.add("hidden"); hint("Couldn't show the 3D " + NAME + " (" + e.message + "), so here's the cartoon.");
  }
}
$("avatar3d").onclick = () => Avatar.react();
$("avatar").onclick = () => Avatar.react();
$("face").onclick = () => { prefs.face = !document.body.classList.contains("face"); document.body.classList.toggle("face", prefs.face); store.set("face", prefs.face); };
$("showAvatar").onchange = (e) => { store.set("avatar", prefs.avatar = e.target.checked); showAvatar(prefs.avatar); };

// ------------------------------------------------------------------ settings sheet
function openSheet(id) { $(id).classList.remove("hidden"); }
function closeSheet(id) { $(id).classList.add("hidden"); }
$("gear").onclick = () => { $("showAvatar").checked = prefs.avatar; paintViews(); $("speak").checked = prefs.speak; $("convo").checked = prefs.convo; $("rate").value = prefs.rate; paintRange($("rate")); fillVoices(); openSheet("settings"); };
$("closeSettings").onclick = () => closeSheet("settings");
$("speak").onchange = (e) => store.set("speak", prefs.speak = e.target.checked);
$("convo").onchange = (e) => store.set("convo", prefs.convo = e.target.checked);
$("voice").onchange = (e) => { store.set("voice", prefs.voice = e.target.value); speak("Hi, this is my voice."); };
$("rate").onchange = (e) => store.set("rate", prefs.rate = Number(e.target.value));
$("settings").onclick = (e) => { if (e.target.id === "settings") closeSheet("settings"); };

// ------------------------------------------------------------------ background jobs (conversions): say when they finish
let lastJob = null, lastNotice = null;
async function checkJobs() {
  if (!token || busy || document.hidden || !$("pair").classList.contains("hidden")) return;
  try {
    const s = await (await api("/api/status")).json(), js = s.jobs || [];
    // reminders and timers that went off on the PC: shown, spoken and buzzed here too
    const ns = s.notices || [], newest = ns.reduce((m, n) => Math.max(m, n.id), 0);
    if (lastNotice === null) lastNotice = Math.max(newest, store.get("lastNotice", 0));
    for (const n of ns) if (n.id > lastNotice) { sys(n.text); speak(n.text); Avatar.setState("wave"); if (navigator.vibrate) navigator.vibrate([200, 100, 200]); }
    if (newest > lastNotice) { lastNotice = newest; store.set("lastNotice", newest); }
    const top = js.reduce((m, j) => Math.max(m, j.id), 0);
    if (lastJob === null) { lastJob = Math.max(top, store.get("lastJob", 0)); return; }
    for (const j of js.slice().reverse()) {
      if (j.id > lastJob && ["done", "failed"].includes(j.status)) {
        sys(j.status === "done" ? `✓ Finished ${j.title}: ${j.message}` : `✗ ${j.title} didn't work: ${j.message}`);
        if (j.status === "done") Avatar.setState("happy");
        if (navigator.vibrate) navigator.vibrate(60);
      }
    }
    const running = js.find((j) => j.status === "running");
    if (running && !busy) $("status").textContent = `converting ${running.title} · ${running.percent}%`;
    const settled = js.filter((j) => ["done", "failed", "cancelled"].includes(j.status)).reduce((m, j) => Math.max(m, j.id), lastJob);
    if (settled > lastJob) { lastJob = settled; store.set("lastJob", lastJob); }
  } catch {}
}
setInterval(checkJobs, 6000);

// ------------------------------------------------------------------ go
document.addEventListener("visibilitychange", () => { if (!document.hidden) start(); });
window.addEventListener("hashchange", () => { if (/pair=/.test(location.hash)) { takePairingFromLink(); start(); } });
if ("serviceWorker" in navigator && window.isSecureContext) navigator.serviceWorker.register("/sw.js").catch(() => {});
takePairingFromLink();
start();
