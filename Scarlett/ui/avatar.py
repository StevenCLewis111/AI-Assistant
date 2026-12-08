"""
avatar.py: animated full-body Scarlett for the PC window, the same character as the phone app.
There is one copy of her: phone/avatar.js. This runs that file in a small built-in JavaScript engine (mini-racer)
and draws the shapes it returns on a Tk canvas that fills its space, so every hairstyle, outfit and slider made in
the character creator looks the same on the PC as on the phone.

    view = AvatarView(parent)
    view.set_state("think")      idle | listen | think | work | speak | happy | error | confirm | wave
    view.speaking(True/False)    view.pulse()      view.react()
Her look (settings avatar.look, set in the creator) and the camera (avatar.view: auto | close | full) are read from the
settings, so changes show straight away.
"""
import os, json, logging
try: import tkinter as tk
except ImportError: tk = None          # the engine still works (tests); the view needs Tk
import config as C

log = logging.getLogger("scarlett")
JS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "phone", "avatar.js")
SHIM = ("var window = this; var performance = {now: function () { return Date.now(); }};"
        "var document = {addEventListener: function () {}, hidden: false};")

class Engine:
    """phone/avatar.js running in mini-racer"""
    def __init__(self):
        from py_mini_racer import MiniRacer
        self.js = MiniRacer(); self.js.eval(SHIM)
        with open(JS, encoding="utf-8") as f: self.js.eval(f.read())
        self._look = None
    def call(self, fn, *args):
        return self.js.eval("window.Avatar.%s(%s)" % (fn, ",".join(json.dumps(a) for a in args)))
    def look(self, look):
        key = json.dumps(look or {}, sort_keys=True)
        if key != self._look: self._look = key; self.call("setLook", look or {})
    def frame(self, w, h):
        return json.loads(self.call("_frame", w, h))

def draw_shapes(canvas, f):
    """draw a frame from avatar.js ({k, tx, ty, shapes}) on a Tk canvas"""
    canvas.delete("all")
    k, tx, ty = f["k"], f["tx"], f["ty"]
    for sh in f["shapes"]:
        pts = [v for x, y in sh["pts"] for v in (x * k + tx, y * k + ty)]
        if len(pts) < 4: continue
        a = sh.get("alpha", 1.0)
        if a is None: a = 1.0
        if a < 0.08: continue
        stip = "" if a >= 0.7 else ("gray50" if a >= 0.3 else "gray25")
        if sh["closed"]:
            canvas.create_polygon(pts, smooth=sh["smooth"], fill=sh.get("fill") or "", stipple=stip,
                                  outline=sh.get("line") or "", width=sh.get("width", 1) * k if sh.get("line") else 0)
        else:
            canvas.create_line(pts, smooth=sh["smooth"], fill=sh["line"], width=max(1, sh["width"] * k), capstyle="round", joinstyle="round")

class Helper:
    """avatar.js in a background thread for one-off questions (her options, still pictures). ask() never blocks:
    the answer arrives through poll(), which the window calls from its own loop."""
    def __init__(self):
        import threading, queue
        self.q, self.out, self.error = queue.Queue(), queue.Queue(), ""
        threading.Thread(target=self._run, name="avatar helper", daemon=True).start()
    def _run(self):
        try: eng = Engine()
        except Exception as e: self.error = str(e) or e.__class__.__name__; log.warning("avatar helper: %s", e); return
        while True:
            code, done = self.q.get()
            try: self.out.put((done, json.loads(eng.js.eval(code))))
            except Exception as e: log.warning("avatar helper: %s", e)
    def ask(self, code, done): self.q.put((code, done))
    def still(self, look, view, w, h, done):
        self.ask("window.Avatar._still(%s, %s, %d, %d)" % (json.dumps(look), json.dumps(view), w, h), done)
    def poll(self):
        while not self.out.empty():
            done, value = self.out.get_nowait()
            try: done(value)
            except Exception: log.exception("avatar helper answer")

def _frame_ms():
    try:
        import speed; return speed.frame_ms()
    except Exception: return 33

class AvatarView(tk.Canvas if tk else object):
    """the animated Scarlett on a Tk canvas (about 30 frames a second; sleeps while the window is hidden).
    The JavaScript engine runs in its own thread, so the window never waits for it: if the engine can't start
    (or gets stuck), the window carries on and shows a short message where she would be."""
    START_LIMIT = 10                                                   # seconds to wait for the first picture

    def __init__(self, master, width=230, height=300, bg="#141a2a", look=None, view=None):
        super().__init__(master, width=width, height=height, bg=bg, highlightthickness=0, bd=0)
        self.look_fn = look or (lambda: C.get("avatar.look") or {})           # the creator shows the look being made
        self.view_fn = view or (lambda: C.get("avatar.view", "auto") or "auto")
        import threading, queue, time
        self._time = time
        self.cmds, self.want, self.latest, self.failed, self.drawn = queue.Queue(), None, None, "", False
        self.wake = threading.Event(); self.started = time.time()
        self.bind("<Button-1>", lambda e: self.react())
        if os.environ.get("SCARLETT_SAFE"): self.failed = "Started without her picture (run.bat safe)."
        else: threading.Thread(target=self._worker, name="avatar", daemon=True).start()
        self.after(30, self._tick)

    def _worker(self):
        try: eng = Engine()
        except Exception as e:
            self.failed = f"Scarlett's picture didn't start ({e.__class__.__name__}). Run setup.bat, then restart."
            log.warning("avatar: can't run phone/avatar.js: %s", e); return
        while True:
            self.wake.wait(1.0); self.wake.clear()
            try:
                while not self.cmds.empty(): eng.call(*self.cmds.get_nowait())
                want = self.want
                if want:
                    w, h, look, view = want
                    eng.look(look); eng.call("setView", view)
                    self.latest = eng.frame(w, h)
            except Exception as e:
                log.exception("avatar frame"); self._time.sleep(0.5)

    def _do(self, fn, *a): self.cmds.put((fn,) + a); self.wake.set()
    def set_state(self, s): self._do("setState", s)
    def speaking(self, on): self.talking = bool(on); self._do("speaking", bool(on))
    def pulse(self): self._do("pulse")
    def react(self): self._do("react")

    def _message(self, text):
        self.delete("all")
        self.create_text(max(1, self.winfo_width()) // 2, max(1, self.winfo_height()) // 2, fill="#9aa0b4", width=200,
                         text=text, font=("Courier New", 10, "bold"))

    def _tick(self):
        try:
            if self.failed: self._message(self.failed); return
            if not self.drawn and self._time.time() - self.started > self.START_LIMIT:
                log.warning("avatar: no picture after %ss, turning her off for now", self.START_LIMIT)
                self._message("Scarlett's picture didn't start. Turn her off in Settings, or run setup.bat and restart."); return
            if self.winfo_ismapped() and self.winfo_viewable():
                self.want = (max(1, self.winfo_width()), max(1, self.winfo_height()), self.look_fn(), self.view_fn())
                self.wake.set()
                f, self.latest = self.latest, None
                if f: self.draw(f); self.drawn = True
            self.after(_frame_ms(), self._tick)
        except tk.TclError: pass                                     # the window was closed
        except Exception:
            log.exception("avatar draw"); self.after(500, self._tick)

    def draw(self, f): draw_shapes(self, f)
