"""
phone_server.py: lets Scarlett's phone app talk to her on this PC.

It serves the phone app itself (the phone/ folder) and a small private API. Every API call must carry the pairing key
(Authorization: Bearer <key>); the key travels inside the QR code you scan in Settings > Phone and is never logged.

    network "tailscale"  listens on 127.0.0.1 only; Tailscale Serve puts it at https://<pc>.<tailnet>.ts.net for your devices
                         (secure address, so the phone's microphone works, at home or away)
    network "wifi"       listens on your home network at http://<pc ip>:8765 (typing, or the keyboard's own mic button)

API (all JSON):
    GET  /api/status            name, brain, skills
    GET  /api/history           this conversation so far
    POST /api/chat {text}       the answer, streamed as one JSON event per line:
                                {"type": "text"|"tool"|"result"|"confirm"|"error"|"done"|"command", ...}
    POST /api/confirm {id, yes} the phone's answer to an "Allow this?" question
"""
import math, os, re, json, time, hmac, secrets, socket, threading, subprocess, shutil, http.server, urllib.parse
import config as C, logs, assistant, commands, history, router, brain

log = logs.get(__name__)
PHONE_DIR = C.path("phone")
FONT_DIR = C.path("ui", "fonts")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".webmanifest": "application/manifest+json", ".png": "image/png", ".svg": "image/svg+xml", ".ttf": "font/ttf"}

_server, _thread = None, None
_pending = {}                     # confirm id -> {"event": Event, "yes": bool}

def _cancel_pending():
    for p in list(_pending.values()): p["yes"] = False; p["event"].set()      # a new message instead of an answer = No
try: assistant.on_interrupt(_cancel_pending)
except Exception: pass
_fails = {}                       # ip -> [times of wrong keys]
listeners = []                    # fn(question, answer): the PC window shows phone conversations too

# ---------------------------------------------------------------- pairing
def token(new=False):
    t = C.get("phone.token")
    if new or not t:
        t = secrets.token_urlsafe(24); C.set("phone.token", t); _pending.clear()
        log.info("new phone pairing key made")
    return t

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("10.255.255.255", 1)); return s.getsockname()[0]       # no packet is sent; this just picks the Wi-Fi address
    except OSError: return "127.0.0.1"
    finally: s.close()

def tailscale_exe():
    exe = shutil.which("tailscale")
    if exe: return exe
    p = os.path.expandvars(r"%ProgramFiles%\Tailscale\tailscale.exe")
    return p if os.path.exists(p) else None

def tailscale_name():
    """this PC's Tailscale address name, e.g. desktop-umbgn06.tail1234.ts.net (None if Tailscale isn't set up)"""
    exe = tailscale_exe()
    if not exe: return None
    try:
        out = subprocess.run([exe, "status", "--json"], capture_output=True, text=True, timeout=10,
                             creationflags=0x08000000 if os.name == "nt" else 0).stdout
        return (json.loads(out).get("Self", {}).get("DNSName") or "").rstrip(".") or None
    except (OSError, ValueError, subprocess.TimeoutExpired): return None

def tailscale_serve():
    """publish Scarlett at https://<pc>.<tailnet>.ts.net to your own devices only (stays on after restarts)"""
    exe = tailscale_exe()
    if not exe: return False, "Tailscale isn't installed on this PC. Get it from tailscale.com/download, sign in, then try again."
    r = subprocess.run([exe, "serve", "--bg", str(C.get("phone.port"))], capture_output=True, text=True, timeout=60,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    text = (r.stdout + r.stderr).strip()
    log.info("tailscale serve: %s", text[:500])
    if r.returncode != 0: return False, text or "Tailscale Serve didn't start."
    return True, text

def address():
    """the address the phone should open (None when Tailscale mode isn't ready yet)"""
    if C.get("phone.network") == "tailscale":
        name = tailscale_name(); return f"https://{name}/" if name else None
    return f"http://{lan_ip()}:{C.get('phone.port')}/"

def pairing_link():
    a = address(); return a and f"{a}#pair={token()}"

# ---------------------------------------------------------------- the server
class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "Scarlett"
    def log_message(self, fmt, *args): log.debug("phone %s %s", self.client_address[0], fmt % args)

    # ------------- helpers
    def _send(self, code, body=b"", ctype="application/json", extra=None):
        if isinstance(body, (dict, list)): body = json.dumps(body).encode()
        elif isinstance(body, str): body = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def _authed(self):
        ip = self.client_address[0]; now = time.time()
        recent = [t for t in _fails.get(ip, []) if now - t < 300]
        if len(recent) >= 10: self._send(429, {"error": "Too many wrong keys. Wait 5 minutes."}); return False
        given = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        if given and C.get("phone.token") and hmac.compare_digest(given, C.get("phone.token")): return True
        _fails[ip] = recent + [now]; log.warning("phone: wrong or missing key from %s", ip)
        self._send(401, {"error": "Not paired. Scan the QR code in Scarlett's Settings > Phone."}); return False

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 100_000: return {}
        try: return json.loads(self.rfile.read(n) or b"{}")
        except ValueError: return {}

    # ------------- GET: the app's files, status, history
    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/status":
            if self._authed():
                self._send(200, {"name": C.get("assistant_name"), "user": C.get("user_name"), "brain": brain.describe(),
                                 "skills": sorted(router.TOOLS), "busy": assistant._turn.locked(),
                                 "version": __import__("updater").current_version(), "update": C.get("updates.available") or "",
                                 "avatar": {"look": C.get("avatar.look") or {}, "saved": C.get("avatar.saved") or {}, "mode": C.get("avatar.mode") or "cartoon",
                                            "model": model_info()},
                                 "notices": NOTICES[-10:],
                                 "jobs": [{"id": j.id, "title": j.title, "status": j.status, "percent": round(j.percent),
                                           "message": j.message} for j in __import__("jobs").recent(8)]})
            return
        if path == "/api/model":
            if self._authed():
                if not os.path.isfile(MODEL): self._send(404, {"error": "No 3D model yet."}); return
                with open(MODEL, "rb") as f: self._send(200, f.read(), "model/gltf-binary")
            return
        if path == "/api/history":
            if self._authed(): self._send(200, history.recent(30))
            return
        if path in ("/", "/index.html"): path = "/index.html"
        if path.startswith("/fonts/"): folder, name = FONT_DIR, path[7:]
        else: folder, name = PHONE_DIR, path.lstrip("/")
        full = os.path.realpath(os.path.join(folder, name))
        if not full.startswith(os.path.realpath(folder) + os.sep) or not os.path.isfile(full):
            self._send(404, {"error": "not found"}); return
        with open(full, "rb") as f: data = f.read()
        if name in ("index.html", "creator.html"): data = data.replace(b"{{NAME}}", C.get("assistant_name", "Scarlett").encode())
        if name == "manifest.webmanifest": data = data.replace(b"{{NAME}}", C.get("assistant_name", "Scarlett").encode())
        self._send(200, data, TYPES.get(os.path.splitext(name)[1], "application/octet-stream"),
                   {"Cache-Control": "no-cache"})

    def _upload(self):
        """POST /api/upload (raw bytes, X-Filename header): a picture or document for the next message"""
        import attachments
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 60 << 20: self._send(413, {"error": "That file is too big (60 MB at most)."}); return
        data = self.rfile.read(n)
        name = urllib.parse.unquote(self.headers.get("X-Filename") or "picture.jpg")
        self._send(200, {"path": attachments.save_upload(name, data), "name": name})

    def _model_upload(self):
        """POST /api/model: the realistic 3D Scarlett (.glb from MetaPerson, Avaturn…); an empty body removes it"""
        n = int(self.headers.get("Content-Length") or 0)
        if n == 0:
            if os.path.exists(MODEL): os.remove(MODEL)
            C.set("avatar.mode", "cartoon"); self._send(200, {"ok": True, "model": model_info()}); return
        if n > MODEL_MAX: self._send(413, {"error": "That model is over %d MB." % (MODEL_MAX >> 20)}); return
        data = b""
        while len(data) < n:
            chunk = self.rfile.read(min(1 << 20, n - len(data)))
            if not chunk: break
            data += chunk
        try: save_model(data)
        except ValueError as e: self._send(400, {"error": str(e)}); return
        self._send(200, {"ok": True, "model": model_info()})

    # ------------- POST: chat and confirm
    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if not self._authed(): return
        if path == "/api/model": self._model_upload(); return
        if path == "/api/upload": self._upload(); return
        body = self._body()
        if path == "/api/confirm":
            p = _pending.get(str(body.get("id")))
            if not p: self._send(404, {"error": "That question has expired."}); return
            p["yes"] = bool(body.get("yes")); p["event"].set(); self._send(200, {"ok": True}); return
        if path == "/api/avatar":
            look = clean_look(body.get("look"))
            C.set("avatar.look", look)
            if body.get("mode") in ("cartoon", "3d"): C.set("avatar.mode", body["mode"])
            saved = dict(C.get("avatar.saved") or {})            # your saved looks: added to or taken from, never replaced
            add = body.get("add_saved") if isinstance(body.get("add_saved"), dict) else \
                  (body.get("saved") if isinstance(body.get("saved"), dict) else {})   # (an older phone app sends its whole list)
            for k, v in list(add.items())[:24]:
                if str(k).strip(): saved[str(k).strip()[:30]] = clean_look(v)
            gone = body.get("remove_saved")
            if isinstance(gone, str) and gone in saved: saved.pop(gone)
            if add or gone: C.set("avatar.saved", saved)
            self._send(200, {"ok": True, "look": look, "saved": C.get("avatar.saved") or {}}); return
        if path != "/api/chat": self._send(404, {"error": "not found"}); return
        text = str(body.get("text") or "").strip()[:4000]
        if not text and body.get("attachments"): text = "What's this?"
        if not text: self._send(400, {"error": "Say something first."}); return

        self.send_response(200); self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store"); self.end_headers()
        lock = threading.Lock()
        def emit(obj):
            with lock:
                self.wfile.write((json.dumps(obj, ensure_ascii=False) + "\n").encode()); self.wfile.flush()

        if assistant.busy() and not body.get("attachments"):          # she's working on something: this goes into it
            if assistant.add_while_busy(text):
                emit({"type": "added", "text": "She'll read that now, in what she's already doing."}); return
        reply = commands.handle(text)
        if reply is not None:
            emit({"type": "command", "text": "Close the app on your phone instead." if reply is commands.QUIT else reply}); return

        def confirm(question):
            cid = secrets.token_hex(6); p = {"event": threading.Event(), "yes": False}; _pending[cid] = p
            emit({"type": "confirm", "id": cid, "question": question})
            answered = p["event"].wait(900); _pending.pop(cid, None)          # 15 minutes to see it and answer
            return p["yes"] if answered else None

        import attachments as A
        up = os.path.realpath(A.uploads())
        files = [p for p in (body.get("attachments") or [])[:8] if isinstance(p, str)
                 and os.path.realpath(p).startswith(up + os.sep) and os.path.isfile(p)]          # only files sent from the phone
        log.info("phone asks: %s%s", text[:200], f" (+{len(files)} files)" if files else ""); answer = ""
        try:
            for kind, value in assistant.respond(text, confirm=confirm, attachments=files):
                if kind == "text": emit({"type": "text", "text": value})
                elif kind == "tool": emit({"type": "tool", "name": value["name"], "args": value["args"]})
                elif kind == "progress": emit({"type": "progress", "text": value})
                elif kind == "result": emit({"type": "result", "name": value["name"], "text": value["result"][:600]})
                elif kind == "error": emit({"type": "error", "text": value})
                elif kind == "done": answer = value; emit({"type": "done", "text": value})
        except (BrokenPipeError, ConnectionResetError):
            log.info("phone hung up mid-answer"); brain.stop()
        for fn in list(listeners):
            try: fn(text, answer)
            except Exception: log.exception("phone listener failed")

MODEL = C.path("config", "avatar", "scarlett.glb")
MODEL_MAX = 120 << 20

def model_info():
    if not os.path.isfile(MODEL): return None
    return {"size": os.path.getsize(MODEL), "changed": int(os.path.getmtime(MODEL))}

def save_model(data):
    """check it really is a .glb (binary glTF 2) and keep it as Scarlett's 3D model"""
    if len(data) < 20 or data[:4] != b"glTF" or int.from_bytes(data[4:8], "little") != 2:
        raise ValueError("That isn't a .glb file. Export her as GLB (binary glTF) and try again.")
    os.makedirs(os.path.dirname(MODEL), exist_ok=True)
    tmp = MODEL + ".part"
    with open(tmp, "wb") as f: f.write(data)
    os.replace(tmp, MODEL); C.set("avatar.mode", "3d")
    log.info("3D model saved (%d MB)", len(data) >> 20)

NOTICES = []                     # reminders and timers that went off, for the phone to show (the last 20)

def notice(text):
    NOTICES.append({"id": (NOTICES[-1]["id"] + 1) if NOTICES else int(time.time()), "text": text}); del NOTICES[:-20]

def clean_look(look):
    """the character creator's look, checked: short names; values are a #rrggbb colour, a style word or a number from -1 to 1.
    (phone/avatar.js checks each value against her real options again when it draws her.)"""
    out = {}
    if not isinstance(look, dict): return out
    for k, v in list(look.items())[:80]:
        if not (isinstance(k, str) and re.fullmatch(r"[A-Za-z]{1,24}", k)): continue
        if isinstance(v, bool): continue
        if isinstance(v, (int, float)) and math.isfinite(v): out[k] = round(max(-1.0, min(1.0, float(v))), 3)
        elif isinstance(v, str) and (re.fullmatch(r"#[0-9a-fA-F]{6}", v) or re.fullmatch(r"[a-z]{1,16}", v)): out[k] = v
    return out

class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

def creator_link():
    """the character creator, opened in the PC's browser (makes sure the server is running, on this PC at least)"""
    if not running(): start(local_only=True)
    return "http://127.0.0.1:%s/creator.html#pair=%s" % (C.get("phone.port"), token())

def start(local_only=False):
    """start listening (Settings > Phone, or at start-up when phone.enabled). Returns the address to open on the phone."""
    global _server, _thread
    stop(); token()
    host = "127.0.0.1" if local_only or C.get("phone.network") == "tailscale" else "0.0.0.0"
    _server = Server((host, int(C.get("phone.port"))), Handler)
    _thread = threading.Thread(target=_server.serve_forever, name="phone server", daemon=True); _thread.start()
    log.info("phone server on %s:%s (%s)", host, C.get("phone.port"), C.get("phone.network"))
    return address()

def stop():
    global _server
    if _server:
        _server.shutdown(); _server.server_close(); _server = None; log.info("phone server stopped")

def running(): return _server is not None
