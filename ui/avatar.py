"""
avatar.py: animated full-body Scarlett for the PC window, the same character as the phone app (phone/avatar.js).
The character, her gestures and the camera are in avatar_model.py; this draws them on a Tk canvas that fills its space.

    view = AvatarView(parent)
    view.set_state("think")      idle | listen | think | work | speak | happy | error | confirm | wave
    view.speaking(True/False)    view.pulse()      view.react()
Her colours (settings avatar.look, also set by the phone's colour picker) and the camera (avatar.view: auto | close | full)
come from the settings, so changes show straight away.
"""
import time, tkinter as tk
import config as C
from avatar_model import Brain, shapes, camera

class AvatarView(tk.Canvas):
    """the animated Scarlett on a Tk canvas (about 30 frames a second; sleeps while the window is hidden)"""
    def __init__(self, master, width=230, height=300, bg="#141a2a"):
        super().__init__(master, width=width, height=height, bg=bg, highlightthickness=0, bd=0)
        self.brain, self.last = Brain(), time.time()
        self.bind("<Button-1>", lambda e: self.react())
        self.after(30, self._tick)

    def set_state(self, s): self.brain.set_state(s)
    def speaking(self, on): self.brain.talking = bool(on)
    def pulse(self): self.brain.pulse_ = 1.0
    def react(self): self.brain.react()

    def _tick(self):
        try:
            if self.winfo_ismapped() and self.winfo_viewable():
                t = time.time(); dt = min(0.08, t - self.last); self.last = t
                self.brain.view = C.get("avatar.view", "auto") or "auto"
                self.brain.step(t, dt); self.draw()
            else: self.last = time.time()
            self.after(33, self._tick)
        except tk.TclError: pass                                     # the window was closed

    def draw(self):
        self.delete("all")
        k, tx, ty = camera(max(1, self.winfo_width()), max(1, self.winfo_height()), self.brain.cam)
        for sh in shapes(self.brain.p, C.get("avatar.look") or {}):
            pts = [v for x, y in sh["pts"] for v in (x * k + tx, y * k + ty)]
            a = sh.get("alpha", 1.0)
            stip = "" if a >= 0.7 else ("gray50" if a >= 0.3 else "gray25")
            if sh["closed"]:
                self.create_polygon(pts, smooth=sh["smooth"], fill=sh.get("fill") or "", stipple=stip,
                                    outline=sh.get("line") or "", width=sh.get("width", 1) * k if sh.get("line") else 0)
            else:
                self.create_line(pts, smooth=sh["smooth"], fill=sh["line"], width=max(1, sh["width"] * k), capstyle="round", joinstyle="round")
