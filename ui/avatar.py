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

def engine():
    try: return Engine()
    except Exception as e:
        log.warning("avatar: can't run phone/avatar.js (%s). Run setup.bat to install mini-racer.", e); return None

class AvatarView(tk.Canvas if tk else object):
    """the animated Scarlett on a Tk canvas (about 30 frames a second; sleeps while the window is hidden)"""
    def __init__(self, master, width=230, height=300, bg="#141a2a"):
        super().__init__(master, width=width, height=height, bg=bg, highlightthickness=0, bd=0)
        self.eng = engine()
        self.bind("<Button-1>", lambda e: self.react())
        if self.eng: self.after(30, self._tick)
        else: self.after(50, self._missing)

    def _do(self, fn, *a):
        if self.eng:
            try: self.eng.call(fn, *a)
            except Exception: log.exception("avatar %s", fn)
    def set_state(self, s): self._do("setState", s)
    def speaking(self, on): self._do("speaking", bool(on))
    def pulse(self): self._do("pulse")
    def react(self): self._do("react")

    def _missing(self):
        self.create_text(max(1, self.winfo_width()) // 2, max(1, self.winfo_height()) // 2, fill="#9aa0b4", width=200,
                         text="Scarlett's picture needs mini-racer.\nRun setup.bat to add it.", font=("Courier New", 10, "bold"))

    def _tick(self):
        try:
            if self.winfo_ismapped() and self.winfo_viewable():
                self.eng.look(C.get("avatar.look") or {})
                self._do("setView", C.get("avatar.view", "auto") or "auto")
                self.draw(self.eng.frame(max(1, self.winfo_width()), max(1, self.winfo_height())))
            self.after(33, self._tick)
        except tk.TclError: pass                                     # the window was closed
        except Exception:
            log.exception("avatar frame"); self.after(500, self._tick)

    def draw(self, f):
        self.delete("all")
        k, tx, ty = f["k"], f["tx"], f["ty"]
        for sh in f["shapes"]:
            pts = [v for x, y in sh["pts"] for v in (x * k + tx, y * k + ty)]
            if len(pts) < 4: continue
            a = sh.get("alpha", 1.0)
            if a is None: a = 1.0
            if a < 0.08: continue
            stip = "" if a >= 0.7 else ("gray50" if a >= 0.3 else "gray25")
            if sh["closed"]:
                self.create_polygon(pts, smooth=sh["smooth"], fill=sh.get("fill") or "", stipple=stip,
                                    outline=sh.get("line") or "", width=sh.get("width", 1) * k if sh.get("line") else 0)
            else:
                self.create_line(pts, smooth=sh["smooth"], fill=sh["line"], width=max(1, sh["width"] * k), capstyle="round", joinstyle="round")
