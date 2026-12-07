"""
look_page.py: Change her look, inside the PC window (Settings > Change her look…). Same options as the phone's creator:
they come from phone/avatar.js (Avatar.OPTIONS), so both always offer the same hairstyles, outfits, sliders and colours.

Left: Scarlett, live, in the look being made (Body / Face). Right: "Start from" (ready-made and saved looks), then tabs
for Body, Face, Eyes, Hair, Makeup, Outfit, Extras and Realistic 3D. Every change shows at once and is saved.
"""
import os, json, random, threading, tkinter as tk
import sheet                                                     # pop-ups inside her window
import config as C, logs
import theme as T, avatar as A, skin, fit

log = logs.get(__name__)
REALISTIC = "3D model"

class LookPage:
    def __init__(self, page, app):
        self.page, self.app, self.name = page, app, C.get("assistant_name", "Scarlett")
        self.opts, self.default, self.presets = None, {}, {}
        self.look, self.undo, self.group, self.view, self._save_after = {}, [], "Hair", "full", None
        self.helper = A.Helper()
        top = tk.Frame(page); top.pack(fill="x"); app._bg(top)                 # wraps onto a second line rather than squeezing
        T.Button(top, "‹ Back", self.back)
        T.Label(top, "Change her look", kind="title")
        self.status = T.Label(top, "", kind="muted", width=8, anchor="w")
        T.Button(top, "↶ Undo", self.do_undo)
        T.Button(top, "🎲 Random", self.randomize)
        T.Button(top, "Save this look…", self.save_as, kind="go")
        T.Button(top, f"Back to {self.name}", self.reset)
        fit.wrap(top, padx=8)

        body = tk.Frame(page); body.pack(fill="both", expand=True, pady=(10, 0)); app._bg(body)
        left = T.Panel(body, pad=0, inner=True); left.pack(side="left", fill="y")
        self.preview = A.AvatarView(left, width=250, height=420, look=lambda: self.look, view=lambda: self.view)
        self.preview.pack(fill="both", expand=True)
        cam = tk.Frame(left); cam.pack(fill="x", pady=6); app._bg(cam, inner=True)
        self.cam_btns = {}
        for key, text in (("full", "Body"), ("close", "Face")):
            b = T.Button(cam, text, lambda k=key: self.set_view(k), kind="tab"); b.pack(side="left", padx=(8, 0)); self.cam_btns[key] = b
        self.cam_btns["full"].set_active(True)

        right = tk.Frame(body); right.pack(side="left", fill="both", expand=True, padx=(12, 0)); app._bg(right)
        T.Label(right, "Start from", kind="title").pack(anchor="w")
        strip = tk.Frame(right); strip.pack(fill="x", pady=(4, 8)); app._bg(strip)
        self.strip_cv = tk.Canvas(strip, height=128, highlightthickness=0, bd=0); app._bg(self.strip_cv)
        hs = skin.scrollbar(strip, self.strip_cv.xview, orient="horizontal"); self.strip_cv.configure(xscrollcommand=hs.set)
        self.strip_cv.pack(fill="x"); hs.pack(fill="x")
        self.strip = tk.Frame(self.strip_cv); app._bg(self.strip)
        self.strip_cv.create_window(0, 0, window=self.strip, anchor="nw")
        self.strip.bind("<Configure>", lambda e: self.strip_cv.configure(scrollregion=self.strip_cv.bbox("all")))
        self.tabs = tk.Frame(right); self.tabs.pack(fill="x", pady=(0, 6)); app._bg(self.tabs)
        holder = T.Panel(right, pad=0, inner=True); holder.pack(fill="both", expand=True)
        self.cv = tk.Canvas(holder, highlightthickness=0, bd=0); app._bg(self.cv, inner=True)
        sb = skin.scrollbar(holder, self.cv.yview); self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.cv.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.cv); app._bg(self.inner, inner=True)
        win = self.cv.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(win, width=e.width))
        skin.scroll_area(self.cv); skin.scroll_area(self.strip_cv, horizontal=True)
        self.loading = T.Label(self.inner, "Loading her options…", kind="muted", inner=True); self.loading.pack(padx=12, pady=12)
        self.helper.ask("JSON.stringify({o: window.Avatar.OPTIONS, d: window.Avatar.DEFAULT, p: window.Avatar.PRESETS})", self._got_options)
        self._poll()

    # ---------------------------------------------------------------- plumbing
    def _poll(self):
        self.helper.poll()
        if self.helper.error and self.opts is None:
            self.loading.configure(text=f"Her options didn't load ({self.helper.error}). Run setup.bat, then restart.", wraplength=420, justify="left")
        try: self.page.after(60, self._poll)
        except tk.TclError: pass

    def _got_options(self, v):
        self.opts, self.default, self.presets = v["o"], v["d"], v["p"]
        self.look = dict(self.default, **(C.get("avatar.look") or {}))
        self.loading.destroy(); self.paint_tabs(); self.paint_group(); self.paint_presets()

    def diff(self): return {k: v for k, v in self.look.items() if self.default.get(k) != v}

    def change(self, new, remember=True, persist=True):
        if remember: self.undo = (self.undo + [dict(self.look)])[-60:]
        self.look = dict(self.default, **new)
        C.set("avatar.look", self.diff(), persist=False)
        if persist: self._save_soon()
        self.preview.react() if remember and random.random() < 0.3 else None

    def _save_soon(self):
        self.status.configure(text="saving…")
        if self._save_after: self.page.after_cancel(self._save_after)
        def save(): C.save(); self.status.configure(text="saved ✓"); self._save_after = None
        self._save_after = self.page.after(500, save)

    def set(self, key, value, repaint=True):
        self.change(dict(self.look, **{key: value}))
        if repaint: self.paint_group()

    def set_view(self, key):
        self.view = key
        for k, b in self.cam_btns.items(): b.set_active(k == key)

    def back(self): self.app.show_page("Settings")

    # ---------------------------------------------------------------- "Start from"
    def paint_presets(self):
        for w in self.strip.winfo_children(): w.destroy()
        saved = C.get("avatar.saved") or {}
        for name, look in list(saved.items()) + list(self.presets.items()):
            self._card(name, look, deletable=name in saved)

    def _card(self, name, look, deletable):
        card = tk.Frame(self.strip, cursor="hand2", highlightthickness=1, highlightbackground=T.PALETTE["toggle_off"])
        card.pack(side="left", padx=(0, 8)); self.app._bg(card, inner=True)
        cv = tk.Canvas(card, width=84, height=92, highlightthickness=0, bd=0, cursor="hand2"); cv.pack(padx=4, pady=(4, 0))
        self.app._bg(cv, inner=True)
        lab = T.Label(card, name if len(name) < 13 else name[:12] + "…", kind="small", inner=True); lab.pack(pady=(0, 3))
        pick = lambda e=None: (self.change(dict(self.default, **look)), self.paint_group(), self.preview.react())
        for w in (card, cv, lab): w.bind("<Button-1>", pick)
        if deletable:
            x = T.Button(card, "×", lambda: self.delete_saved(name), kind="danger"); x.configure(padx=4, pady=0); x.place(relx=1, x=-2, y=2, anchor="ne")
        self.helper.still(look, "close", 84, 92, lambda f: A.draw_shapes(cv, f) if cv.winfo_exists() else None)

    def save_as(self):
        saved = dict(C.get("avatar.saved") or {})
        def named(name):
            if not name or not name.strip(): return
            mine = dict(C.get("avatar.saved") or {}); mine[name.strip()[:30]] = self.diff(); C.set("avatar.saved", mine); self.paint_presets()
            self.status.configure(text=f'saved "{name.strip()[:30]}" ✓')
        sheet.ask_text(self.app, "Save this look", "Name this look:", named, initial=f"My look {len(saved) + 1}", ok="Save")

    def delete_saved(self, name):
        def yes():
            saved = dict(C.get("avatar.saved") or {}); saved.pop(name, None); C.set("avatar.saved", saved); self.paint_presets()
        sheet.confirm(self.app, "Delete this look?", f'Delete "{name}"?', yes, yes="Delete", danger=True)

    def do_undo(self):
        if self.undo: self.change(self.undo.pop(), remember=False); self.paint_group()

    def randomize(self):
        o = self.opts
        if not o: return
        new = {k: random.choice(v["choices"])[0] for k, v in o["styles"].items()}
        new.update({k: random.choice(v["swatches"]) for k, v in o["colours"].items()})
        new.update({k: round((v["min"] + random.random() * (v["max"] - v["min"])) * 0.7, 2) for k, v in o["sliders"].items()})
        if random.random() < 0.6: new["hat"] = "none"
        self.change(new); self.paint_group(); self.preview.react()

    def reset(self): self.change(dict(self.default)); self.paint_group()

    # ---------------------------------------------------------------- the tabs and their choices
    def paint_tabs(self):
        for w in self.tabs.winfo_children(): w.destroy()
        for g in self.opts["groups"] + [REALISTIC]:
            b = T.Button(self.tabs, g, lambda g=g: self.pick_group(g), kind="tab"); b.set_active(g == self.group)
        fit.wrap(self.tabs, padx=4)                                             # all of them showing, on two lines if need be

    def pick_group(self, g): self.group = g; self.paint_tabs(); self.paint_group(keep_place=False)

    def _row(self, label, reset=None):
        box = tk.Frame(self.inner); box.pack(fill="x", padx=12, pady=(8, 2)); self.app._bg(box, inner=True)
        lab = T.Label(box, label, kind="muted", inner=True, cursor="hand2" if reset else ""); lab.pack(anchor="w")
        if reset: lab.bind("<Button-1>", lambda e: reset())
        line = tk.Frame(box); line.pack(fill="x", pady=(3, 0)); self.app._bg(line, inner=True)
        return line

    def paint_group(self, keep_place=True):
        """(re)draw the open tab's choices; stays where you'd scrolled to"""
        if not self.opts: return
        y = self.cv.yview()[0] if keep_place else 0.0
        for w in self.inner.winfo_children(): w.destroy()
        try: self._paint_group()
        finally:
            self.inner.update_idletasks(); self.cv.configure(scrollregion=self.cv.bbox("all")); self.cv.yview_moveto(y)

    def _paint_group(self):
        if self.group == REALISTIC: return self.paint_realistic()
        o, g = self.opts, self.group
        for key, s in o["styles"].items():
            if s["group"] != g: continue
            line = self._row(s["label"])
            for i, (value, label) in enumerate(s["choices"]):
                b = T.Button(line, label, lambda k=key, v=value: (self.set(k, v), self.preview.react()), kind="tab")
                b.grid(row=i // 5, column=i % 5, padx=(0, 6), pady=(0, 6), sticky="we"); b.set_active(self.look.get(key) == value)
        for key, c in o["colours"].items():
            if c["group"] != g: continue
            line = self._row(c["label"])
            for i, col in enumerate(c["swatches"]):
                sw = tk.Canvas(line, width=30, height=30, highlightthickness=0, bd=0, cursor="hand2"); self.app._bg(sw, inner=True)
                on = (self.look.get(key) or "").lower() == col.lower()
                sw.create_oval(3, 3, 27, 27, fill=col, outline=T.PALETTE["border"] if on else "#05070d", width=3 if on else 2)
                sw.bind("<Button-1>", lambda e, k=key, v=col: self.set(k, v)); sw.pack(side="left", padx=(0, 6))
            cur = self.look.get(key) or "#888888"
            any_b = T.Button(line, "Any colour…", lambda k=key, cur=cur: self.any_colour(k, cur)); any_b.pack(side="left", padx=(6, 0))
            mine = tk.Frame(line, width=22, height=22, bg=cur, highlightthickness=1, highlightbackground="#05070d"); mine.pack(side="left", padx=6)
        for key, sl in o["sliders"].items():
            if sl["group"] != g: continue
            mid = self.default.get(key, 0)
            line = self._row(sl["label"] + ("   ↺ (click to reset)" if self.look.get(key, mid) != mid else ""),
                             reset=lambda k=key, m=mid: self.set(k, m))
            sc = skin.slider(line, from_=sl["min"], to=sl["max"], value=self.look.get(key, mid), resolution=0.05, length=420,
                             command=lambda v, k=key: self._slide(k, v), release=lambda v, k=key: self._slid(k))
            sc.pack(side="left", fill="x", expand=True)

    def _slide(self, key, v):
        if not hasattr(self, "_before"): self._before = dict(self.look)
        self.look[key] = v; C.set("avatar.look", self.diff(), persist=False)

    def _slid(self, key):
        before = getattr(self, "_before", None)
        if before is not None: self.undo = (self.undo + [before])[-60:]; del self._before
        self._save_soon(); self.paint_group()

    def any_colour(self, key, cur):
        sheet.pick_color(self.app, "Pick any colour", cur, lambda c: c and self.set(key, c.lower()))

    # ---------------------------------------------------------------- the realistic 3D model
    def paint_realistic(self):
        import phone_server
        info = phone_server.model_info()
        line = self._row("Realistic 3D model")
        T.Label(line, (f"Her 3D model is on this PC ({info['size'] / 1048576:.1f} MB)." if info else "No 3D model yet.")
                + " The phone app shows her in 3D; this window keeps the cartoon.", inner=True, wraplength=560, justify="left").pack(anchor="w")
        steps = self._row("How to make one")
        T.Label(steps, "1. Make her in a photo-to-3D avatar maker (Avaturn, in3D, Character Creator…), with the person's OK.\n"
                       "2. Use sharp, straight-on photos: neutral face, even light, glasses off (add glasses in their editor).\n"
                       "3. Export the full body as GLB (.glb), then choose the file below.",
                kind="muted", inner=True, wraplength=560, justify="left").pack(anchor="w")
        btns = self._row("")
        T.Button(btns, "Choose her .glb file…", self.choose_glb, kind="go").pack(side="left")
        if info:
            mode = C.get("avatar.mode") or "cartoon"
            T.Button(btns, "Show the cartoon on the phone" if mode == "3d" else "Show her in 3D on the phone",
                     lambda: (C.set("avatar.mode", "cartoon" if mode == "3d" else "3d"), self.paint_group())).pack(side="left", padx=8)
            T.Button(btns, "Remove the 3D model", self.remove_glb, kind="danger").pack(side="left")

    def choose_glb(self):
        import phone_server
        def got(path):
            if not path: return
            try:
                with open(path, "rb") as f: data = f.read()
                if len(data) > phone_server.MODEL_MAX: raise ValueError("That model is over 120 MB.")
                phone_server.save_model(data); self.status.configure(text="3D model saved ✓")
            except (OSError, ValueError) as e: sheet.info(self.app, "Her 3D model", str(e))
            self.paint_group()
        sheet.choose_files(self.app, "Her 3D model (.glb)", got, patterns=("*.glb",), ok="Use this model")

    def remove_glb(self):
        import phone_server
        def yes():
            if os.path.exists(phone_server.MODEL): os.remove(phone_server.MODEL)
            C.set("avatar.mode", "cartoon"); self.paint_group()
        sheet.confirm(self.app, "Remove the 3D model?", "Remove her 3D model from this PC? (The cartoon stays.)", yes, yes="Remove", danger=True)
