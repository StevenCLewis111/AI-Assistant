"""
tidy_page.py: the Tidy media tab. Pick a folder, press Look it all up, read the plan and the report, press Do it.
Runs tools/tidy.py; works without her brain. Nothing moves, converts or goes to the Recycle Bin until you press Do it.
"""
import os, threading, tkinter as tk
from tkinter import filedialog
import config as C, logs, jobs
import theme as T, skin

log = logs.get(__name__)
CHOICES = [("videos", "TV shows & movies"), ("music", "Music"), ("genres", "Genre folders"), ("video_to_mp4", "Convert videos to mp4"),
           ("music_to_mp3", "Convert music to mp3"), ("recycle", "Originals to the Recycle Bin"), ("keep_quality", "Keep [1080p] in names")]

class TidyPage:
    def __init__(self, page, app):
        from tools import tidy
        self.T, self.page, self.app, self.plan, self.job, self.names = tidy, page, app, None, None, None
        top = tk.Frame(page); top.pack(fill="x"); app._bg(top)
        T.Label(top, "Tidy media", kind="title").pack(side="left")
        T.Label(top, "  shows, movies & music: look up, rename, sort, convert, report", kind="muted").pack(side="left")

        form = T.Panel(page, pad=10, inner=True); form.pack(fill="x", pady=(8, 0))
        saved = C.get("tidy") or {}
        self.folder = tk.StringVar(value=saved.get("folder") or os.path.join(os.path.expanduser("~"), "Videos"))
        self.library = tk.StringVar(value=saved.get("library", ""))
        for label, var, hint in (("Folder to tidy", self.folder, ""), ("Put the library in", self.library, "(empty = the same folder)")):
            r = tk.Frame(form); r.pack(fill="x", pady=3); app._bg(r, inner=True)
            T.Label(r, label, inner=True, width=18, anchor="w").pack(side="left")
            e = tk.Entry(r, textvariable=var); T.style_text(e); e.pack(side="left", fill="x", expand=True, ipady=4)
            T.Button(r, "Browse…", lambda v=var: self.browse(v)).pack(side="left", padx=(8, 0))
            if hint: T.Label(r, hint, kind="muted", inner=True).pack(side="left", padx=(8, 0))
        opts = tk.Frame(form); opts.pack(fill="x", pady=(8, 0)); app._bg(opts, inner=True)
        self.vars = {}
        for i, (key, label) in enumerate(CHOICES):
            v = tk.BooleanVar(value=saved.get(key, self.T.OPTIONS[key])); self.vars[key] = v
            cell = tk.Frame(opts); cell.grid(row=i // 3, column=i % 3, sticky="w", padx=(0, 18), pady=3); app._bg(cell, inner=True)
            T.Toggle(cell, v, command=self._remember, inner=True).pack(side="left")
            T.Label(cell, " " + label, inner=True).pack(side="left")

        btns = tk.Frame(page); btns.pack(fill="x", pady=8); app._bg(btns)
        self.look_btn = T.Button(btns, "1. Look it all up", self.look_up, kind="go"); self.look_btn.pack(side="left")
        self.do_btn = T.Button(btns, "2. Do it", self.do_it, kind="go"); self.do_btn.pack(side="left", padx=8); self.do_btn.set_enabled(False)
        T.Button(btns, "Just clean folder names", self.names_look).pack(side="left", padx=(0, 8))
        self.stop_btn = T.Button(btns, "Stop", self.stop, kind="danger"); self.stop_btn.pack(side="left"); self.stop_btn.set_enabled(False)
        T.Button(btns, "Open report", self.open_report).pack(side="right")
        T.Button(btns, "Undo the moves", self.undo).pack(side="right", padx=8)
        self.status = T.Label(page, "Pick a folder and press Look it all up. Nothing changes until you press Do it.", kind="muted",
                              wraplength=900, justify="left")
        self.status.pack(anchor="w")

        box = T.Panel(page, pad=0, inner=True); box.pack(fill="both", expand=True, pady=(6, 0))
        self.text = tk.Text(box, wrap="word", bd=0, padx=12, pady=10, state="disabled"); T.style_text(self.text)
        sb = skin.scrollbar(box, self.text.yview); self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.text.pack(side="left", fill="both", expand=True)
        self.text.tag_configure("h", foreground=T.PALETTE["title"], font=T.f(12, "bold"), spacing1=8, spacing3=4)
        self.text.tag_configure("m", foreground=T.PALETTE["muted"])
        self.show([("What I'll do", "h"),
                   ("1. Look up every video and song online (TVmaze, Wikidata, MusicBrainz) from its name and tags.\n"
                    "2. Plan short names: Show - S01E05 - Episode title, Movie (Year), Artist - Song. No more DVDrip / 1080p / x264 junk.\n"
                    "3. Folders: TV Shows > Genre > Show > Season 01 (a show's movies, like S01M01, go at the end of their season),\n"
                    "   Movies > Genre > Movie (Year), Music > Genre > Artist.\n"
                    "4. Convert to mp4 / mp3, check each new file plays all the way through, then send the original to the Recycle Bin.\n"
                    "5. A report: missing episodes and seasons, other movies in the same series, and anything I didn't recognise.\n", "")])

    # ---------------------------------------------------------------- helpers
    def _remember(self):
        C.set("tidy", dict({k: v.get() for k, v in self.vars.items()}, folder=self.folder.get(), library=self.library.get()))

    def browse(self, var):
        d = filedialog.askdirectory(parent=self.page, initialdir=var.get() or os.path.expanduser("~"), title="Choose a folder")
        if d: var.set(os.path.normpath(d)); self._remember()

    def show(self, parts):
        self.text.configure(state="normal"); self.text.delete("1.0", "end")
        for t, tag in parts: self.text.insert("end", t + "\n", tag)
        self.text.configure(state="disabled"); self.text.yview_moveto(0)

    def post(self, fn): self.app.q.put(("call", (fn,)))

    # ---------------------------------------------------------------- just the folder names
    def names_look(self):
        from tools import folder_names as F
        self._remember(); self.plan = None; self.names = None; self.do_btn.set_enabled(False)
        folder = self.folder.get().strip()
        self.status.configure(text="Working out clean names (checking each one online)…")
        def work():
            try:
                p = F.plan(folder); self.post(lambda: self.names_planned(p, folder))
            except Exception as e:
                msg = str(e); self.post(lambda: self.status.configure(text="Couldn't do that: " + msg))
        threading.Thread(target=work, name="folder names", daemon=True).start()

    def names_planned(self, p, folder):
        todo = [x for x in p if not x[2]]
        self.names = (p, folder); self.do_btn.set_enabled(bool(todo))
        self.status.configure(text=(f"{len(todo)} folder name{'s' * (len(todo) != 1)} to clean up. Only the names change, nothing inside. "
                                    "Press Do it when you're happy.") if todo else "All the folder names there are already clean.")
        self.show([("New folder names", "h")] + [(f"{os.path.basename(o)}  ->  {n}" + (f"   ({note})" if note else ""), "" if not note else "m")
                                                  for o, n, note in p])

    # ---------------------------------------------------------------- 1. look it all up
    def look_up(self):
        self.names = None
        self._remember(); self.plan = None; self.do_btn.set_enabled(False); self.look_btn.set_enabled(False)
        folder, opts = self.folder.get().strip(), {k: v.get() for k, v in self.vars.items()}
        opts["library"] = self.library.get().strip()
        self.status.configure(text="Looking everything up… (the first time takes a while: about a second a song, half a second a show)")
        def progress(text, pct): self.post(lambda: self.status.configure(text=f"{pct:.0f}%  {text}"))
        def work():
            try:
                p = self.T.plan(folder, opts, progress)
                self.post(lambda: self.planned(p))
            except Exception as e:
                log.exception("tidy plan"); msg = str(e)
                self.post(lambda: (self.status.configure(text="Couldn't do that: " + msg), self.look_btn.set_enabled(True)))
        threading.Thread(target=work, name="tidy plan", daemon=True).start()

    def planned(self, p):
        self.plan = p; self.look_btn.set_enabled(True); T_ = self.T
        has = any(i["kind"] != "junk" for i in p["items"])
        self.do_btn.set_enabled(has)
        self.status.configure(text=T_.summary(p) + ("  Press Do it when you're happy." if has else ""))
        parts = [("Plan", "h"), (T_.summary(p), "")]
        if p["report"]: parts += [("Report", "h")] + [(x, "") for x in p["report"]]
        if p["notes"]: parts += [("Best guesses (check these)", "h")] + [(x, "m") for x in p["notes"][:40]]
        parts += [("What goes where", "h")] + [(x, "m") for x in T_.lines(p)]
        self.show(parts)

    # ---------------------------------------------------------------- 2. do it
    def do_it(self):
        if getattr(self, "names", None):
            from tools import folder_names as F
            from tools.safe_paths import resolve
            p, folder = self.names; self.names = None; self.do_btn.set_enabled(False)
            try: self.status.configure(text="✓ " + F.run(p, resolve(folder)).replace(' Say "undo" to put the old names back.', " Undo the moves puts the old names back."))
            except Exception as e: self.status.configure(text="✗ " + str(e))
            return
        if not self.plan: return
        p = self.plan; self.do_btn.set_enabled(False); self.look_btn.set_enabled(False); self.stop_btn.set_enabled(True)
        self.job = jobs.submit(f"Tidy {os.path.basename(p['root']) or p['root']}", lambda job: self.T.run(p, job), kind="tidy")
        self.page.after(500, self._watch)

    def _watch(self):
        j = self.job
        if not j: return
        if j.status in ("waiting", "running"):
            self.status.configure(text=f"{j.percent:.0f}%  {j.message}"); self.page.after(500, self._watch); return
        self.stop_btn.set_enabled(False); self.look_btn.set_enabled(True)
        self.status.configure(text=("✓ " if j.status == "done" else "✗ ") + (j.message or j.status))
        if j.status == "done": self.plan = None

    def stop(self):
        if self.job: jobs.cancel(self.job)

    def undo(self):
        from tools import organize
        self.status.configure(text=organize.undo_last_organize())

    def open_report(self):
        d = os.path.join(os.path.expanduser("~"), "Documents", "Scarlett Reports")
        files = sorted((os.path.join(d, n) for n in os.listdir(d) if n.startswith("Tidy media")), key=os.path.getmtime) if os.path.isdir(d) else []
        if not files: self.status.configure(text="No report yet: it's written when Do it finishes."); return
        try: os.startfile(files[-1])
        except AttributeError: import webbrowser; webbrowser.open("file://" + files[-1])
