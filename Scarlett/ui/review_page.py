"""
review_page.py: the Review tab. When she has a plan to move or rename things, it opens here (not in a pop-up) before
anything happens. Every file and folder is listed, grouped by the folder it goes to (or the one it's in now):
  - double-click its new name or its folder to change it (or right-click: Rename…, Choose folder…)
  - untick it (click ✓, or press Delete) to leave it where it is
  - select several and "Move selected to…" sends them all to one folder
Your changes are carried out instead of hers, and she remembers them for next time (core/learn.py).
A plan she can't list file by file (a download, an update) shows her words here instead, with the same buttons.
"""
import os, tkinter as tk
from tkinter import ttk
import sheet                                                            # pop-ups inside her window
import theme as T, skin, router

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

MEDIA = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".webm", ".flv", ".vob", ".3gp",
         ".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus", ".aac", ".wma", ".alac", ".aiff", ".ape"}

def _is_media(p): return os.path.splitext(p)[1].lower() in MEDIA

def _is_other(p):
    """not a video, not a song, not a folder: shown only with "Show other files" (they still go where the plan says)"""
    return not os.path.isdir(p) and not _is_media(p)

def _hidden(name):
    return name.startswith((".", "$")) or name.lower() in ("system volume information", "recycler", "found.000")

def _has_subfolders(path):
    try:
        with os.scandir(path) as it: return any(e.is_dir() and not _hidden(e.name) for e in it)
    except OSError: return False

class ReviewPage:
    def __init__(self, page, win):
        self.page, self.win = page, win
        self.rv, self.pick, self.group = None, None, "to"
        self._icon = self._file_icon = None
        try: self._icon = tk.PhotoImage(file=os.path.join(ASSETS, "folder.png"))       # your folder picture: this is a folder
        except tk.TclError: pass
        try: self._file_icon = tk.PhotoImage(file=os.path.join(ASSETS, "file.png"))    # and a page: this is a file
        except tk.TclError: pass
        self._media_icon = None
        try: self._media_icon = tk.PhotoImage(file=os.path.join(ASSETS, "media.png"))  # the cone: a video or a song
        except tk.TclError: pass
        self._dirs, self._closed, self._new_dirs, self._drag = {}, set(), set(), None
        self._opened, self._filled, self._made = set(), set(), {}
        head = tk.Frame(page); head.pack(fill="x"); win._bg(head)
        self.title = T.Label(head, "Review", kind="title"); self.title.pack(side="left")
        self.summary = T.Label(page, "", kind="text", justify="left", anchor="w", wraplength=900)
        self.summary.pack(fill="x", pady=(6, 8))
        # buttons first (packed from the bottom) so a small window never squeezes them out
        self.bar = tk.Frame(page); self.bar.pack(side="bottom", fill="x", pady=(10, 0)); win._bg(self.bar)
        self.go_btn = T.Button(self.bar, "Do it", lambda: self._answer(True), kind="go"); self.go_btn.pack(side="right")
        self.no_btn = T.Button(self.bar, "Cancel", lambda: self._answer(False), kind="danger"); self.no_btn.pack(side="right", padx=(0, 8))
        self.state = T.Label(self.bar, "", kind="small", anchor="w", justify="left"); self.state.pack(side="left", fill="x", expand=True)
        self.opts = tk.Frame(page); win._bg(self.opts)                       # choices for the whole plan, e.g. Size: 720p
        self.tools = tk.Frame(page); win._bg(self.tools)
        T.Label(self.tools, "Group by:", kind="small").pack(side="left", padx=(0, 8))
        self.by_to = T.Button(self.tools, "Where it goes", lambda: self._regroup("to"), kind="tab"); self.by_to.pack(side="left")
        self.by_from = T.Button(self.tools, "Where it is now", lambda: self._regroup("from"), kind="tab"); self.by_from.pack(side="left", padx=(6, 0))
        self.by_list = T.Button(self.tools, "List", lambda: self._regroup("list"), kind="tab"); self.by_list.pack(side="left", padx=(6, 0))
        self.other_btn = T.Button(self.tools, "Show other files", self._toggle_other, kind="tab")
        self.other_btn.pack(side="left", padx=(16, 0)); self._show_other = False
        T.Button(self.tools, "Move selected to…", self._move_selected).pack(side="left", padx=(16, 0))
        T.Button(self.tools, "Leave selected", lambda: self._set_skip(True)).pack(side="left", padx=(6, 0))
        T.Button(self.tools, "Include selected", lambda: self._set_skip(False)).pack(side="left", padx=(6, 0))
        T.Button(self.tools, "Naming…", lambda: sheet.naming(win)).pack(side="left", padx=(16, 0))
        self.hint = T.Label(page, "Drag anything onto the folder it should go in · double-click a name to rename it · "
                                  "untick ✓ to leave it where it is · right-click for a new folder and more. "
                                  "Your changes are what she'll do, and she remembers them.",
                            kind="small", anchor="w", justify="left", wraplength=900)
        # the plan on top; the Delete list under it (drag the bar between them)
        self.box = tk.PanedWindow(page, orient="vertical", sashwidth=8, bd=0, sashrelief="flat", opaqueresize=True); win._bg(self.box)
        top = T.Panel(self.box, pad=0, inner=True); low = T.Panel(self.box, pad=0, inner=True)
        self.box.add(top, minsize=120, stretch="always"); self.box.add(low, minsize=90, stretch="always")
        self._top, self._low = top, low
        self.tree = ttk.Treeview(top, columns=("use", "name", "to", "why"), style="Review.Treeview", selectmode="extended")
        for col, text, w, st in (("#0", "Where it goes", 380, True), ("use", "✓", 34, False), ("name", "Now called", 220, True),
                                 ("to", "From", 200, True), ("why", "Why", 220, True)):
            self.tree.heading(col, text=text, anchor="w"); self.tree.column(col, width=w, minwidth=30 if col != "use" else 34, stretch=st, anchor="w")
        sb = skin.scrollbar(top, self.tree.yview); self.tree.configure(yscrollcommand=sb.set)
        xs = ttk.Scrollbar(top, orient="horizontal", command=self.tree.xview); self.tree.configure(xscrollcommand=xs.set)
        sb.pack(side="right", fill="y"); xs.pack(side="bottom", fill="x"); self.tree.pack(side="left", fill="both", expand=True)
        bh = tk.Frame(low); bh.pack(fill="x", padx=8, pady=(6, 4)); bh.configure(bg=T.PALETTE["panel2"])
        T.on_change(lambda: bh.configure(bg=T.PALETTE["panel2"]))
        self.bin_title = T.Label(bh, "🗑 Delete (only what you tick)", kind="text", inner=True); self.bin_title.configure(font=T.f(11, "bold")); self.bin_title.pack(side="left")
        self.bin_hint = T.Label(bh, "Ticked things go to the Recycle Bin when she's done. Drag things in from above, or back out to keep them.",
                                kind="small", inner=True, justify="left", anchor="w", wraplength=760)
        self.bin_hint.pack(side="left", padx=(14, 0), fill="x", expand=True)
        self.bin = ttk.Treeview(low, columns=("use", "where", "why"), style="Review.Treeview", selectmode="extended")
        for col, text, w, st in (("#0", "What", 360, True), ("use", "✓", 34, False), ("where", "Where", 360, True), ("why", "Why", 300, True)):
            self.bin.heading(col, text=text, anchor="w"); self.bin.column(col, width=w, minwidth=34, stretch=st, anchor="w")
        bsb = skin.scrollbar(low, self.bin.yview); self.bin.configure(yscrollcommand=bsb.set)
        bsb.pack(side="right", fill="y"); self.bin.pack(side="left", fill="both", expand=True)
        self.bin.bind("<Button-1>", self._bin_click, add="+"); self.bin.bind("<B1-Motion>", self._motion, add="+")
        self.bin.bind("<ButtonRelease-1>", self._release, add="+"); self.bin.bind("<Delete>", lambda e: self._bin_toggle(False))
        self.bin.bind("<space>", lambda e: self._bin_toggle(None))
        self.text = tk.Text(page, wrap="word", bd=0, padx=12, pady=10, height=12); T.style_text(self.text)
        self.empty = T.Label(page, "Nothing to review right now.\n\nWhen she has a plan to move or rename your files, it opens here first, "
                                   "and nothing happens until you press Do it. You can change any name or folder in it, or leave "
                                   "things where they are, and she learns from what you change.",
                             kind="muted", justify="left", anchor="nw", wraplength=700)
        self.tree.bind("<Double-1>", self._double); self.tree.bind("<Button-1>", self._click, add="+")
        self.tree.bind("<<TreeviewOpen>>", self._opened_node, add="+"); self.tree.bind("<<TreeviewClose>>", self._closed_node, add="+")
        self.tree.bind("<B1-Motion>", self._motion, add="+"); self.tree.bind("<ButtonRelease-1>", self._release, add="+")
        self.tree.bind("<Delete>", lambda e: self._set_skip(True)); self.tree.bind("<space>", lambda e: self._toggle_selected())
        self.tree.bind("<Button-3>", self._menu)
        self._style(); T.on_change(self._style)
        self.tasks = tk.Frame(page); win._bg(self.tasks)                     # jobs you can start here without asking her
        T.Button(self.tasks, "Organize a folder for Retro TV…", self._organize_job, kind="go").pack(side="left", padx=(0, 8))
        T.Button(self.tasks, "Replace originals with converted copies…", self._swap_job).pack(side="left")
        self._show_idle()

    # ---------------------------------------------------------------- look
    def _style(self):
        s = ttk.Style()
        try: s.theme_use("clam")
        except tk.TclError: pass
        P = T.PALETTE
        s.configure("Review.Treeview", background=P["panel2"], fieldbackground=P["panel2"], foreground=P["text"], rowheight=26,
                    font=T.f(10), borderwidth=0)
        s.configure("Review.Treeview.Heading", background=P["panel"], foreground=P["title"], font=T.f(10, "bold"), relief="flat")
        s.map("Review.Treeview", background=[("selected", P["button_hi"])], foreground=[("selected", "#ffffff")])
        self.tree.tag_configure("group", foreground=P["border"], font=T.f(10, "bold"))
        self.tree.tag_configure("edited", foreground=P["title"])
        self.tree.tag_configure("learned", foreground=P["go_hi"] if "go_hi" in P else P["border"])
        self.tree.tag_configure("skip", foreground=P["muted"])
        self.tree.tag_configure("disk", foreground=P["text"])
        self.tree.tag_configure("drop", background=P["button_hi"], foreground="#ffffff")
        for tag, fg in (("group", P["border"]), ("skip", P["muted"]), ("yours", P["title"]), ("warn", P["danger_hi"])):
            self.bin.tag_configure(tag, foreground=fg)
        self.bin.tag_configure("group", font=T.f(10, "bold"))

    def _show(self, *widgets):
        for w in (self.opts, self.tools, self.hint, self.box, self.text, self.empty, self.tasks): w.pack_forget()
        for w in widgets:
            if w is self.box or w is self.text: w.pack(fill="both", expand=True)
            elif w is self.empty: w.pack(fill="both", expand=True, pady=20)
            elif w is self.tasks: w.pack(fill="x", pady=(0, 6))
            else: w.pack(fill="x", pady=(0, 8))

    def _show_idle(self):
        self.title.configure(text="Review"); self.summary.configure(text="")
        self.state.configure(text=""); self.go_btn.set_enabled(False); self.no_btn.set_enabled(False)
        self._show(self.tasks, self.empty)

    # ---------------------------------------------------------------- a plan comes in
    def ask(self, question, pick, rv):
        """show her question (and the plan's rows when there are any); pick(True/False) answers it"""
        self.pick, self.rv = pick, rv
        self._closed, self._new_dirs, self._opened = set(), set(), set()
        first, _, rest = question.strip().partition("\n\n")
        self.title.configure(text="Allow this?"); self.summary.configure(text=first)
        self.go_btn.set_enabled(True); self.no_btn.set_enabled(True)
        self.text.configure(state="normal"); self.text.delete("1.0", "end")
        if rv and rv.rows:
            self.text.insert("1.0", rest); self.text.configure(state="disabled", height=6)
            if rv.report and str(self._low) not in self.box.panes(): self.box.add(self._low, minsize=90, stretch="always")
            if not rv.report and str(self._low) in self.box.panes(): self.box.forget(self._low)   # (conversions: nothing to delete)
            self._regroup(self.group)
            self._show(*([self.opts] if self._paint_opts() else []), self.tools, self.hint, self.box)
            self.page.after(80, self._place_sash)
        else:
            self.text.insert("1.0", rest or question); self.text.configure(state="disabled", height=12)
            self._show(self.text); self.state.configure(text="Nothing happens until you press Do it.")

    def _paint_opts(self):
        """a row of choices for each of the plan's options (Size: Keep · 2160p (4K) · 1440p · 1080p · 720p · 480p · 360p)"""
        import fit
        for c in self.opts.winfo_children(): c.destroy()
        opts = getattr(self.rv, "options", None) or {}
        for name, o in opts.items():
            T.Label(self.opts, o["label"] + ":", kind="text").pack(side="left")
            btns = {}
            def pick(v, o=o, btns=btns):
                o["value"] = v
                for k, b in btns.items(): b.set_active(k == v)
                if o.get("changed"):
                    try: o["changed"](v)
                    except Exception: pass
                self._regroup(self.group)
            for v in o["choices"]:
                b = T.Button(self.opts, v, lambda v=v: pick(v), kind="tab"); b.pack(side="left", padx=(6, 0))
                b.set_active(v == o["value"]); btns[v] = b
        if opts:
            self.page.after(30, lambda: fit.wrap(self.opts))
        return bool(opts)

    def _place_sash(self):
        """the plan gets about two thirds of the room, the Delete list the rest"""
        try:
            if len(self.box.panes()) > 1:
                h = self.box.winfo_height()
                if h > 200: self.box.sash_place(0, 0, int(h * (0.56 if self.rv and self.rv.cleanup else 0.72)))
        except tk.TclError: pass

    def _folder_row(self, s, label, default):
        row = tk.Frame(s.body, bg=T.PALETTE["panel"]); row.pack(fill="x", pady=3)
        T.Label(row, label, kind="small", width=34, anchor="w").pack(side="left")
        e = tk.Entry(row, width=40); T.style_text(e); e.pack(side="left", fill="x", expand=True); e.insert(0, default)
        def browse():
            def got(d):
                if d: e.delete(0, "end"); e.insert(0, d)
            sheet.choose_folder(self.win, "Pick the folder", got, start=e.get() or None)
        T.Button(row, "…", browse).pack(side="left", padx=(6, 0))
        return e

    def _choice_row(self, s, label, choices, current):
        row = tk.Frame(s.body, bg=T.PALETTE["panel"]); row.pack(fill="x", pady=3)
        T.Label(row, label, kind="small", width=34, anchor="w").pack(side="left")
        val = {"v": current}; btns = {}
        def pick(v):
            val["v"] = v
            for k, b in btns.items(): b.set_active(k == v)
        for v, text in choices:
            b = T.Button(row, text, lambda v=v: pick(v), kind="tab"); b.pack(side="left", padx=(0, 6)); btns[v] = b
        pick(current)
        return val

    def _switch_row(self, s, label, on):
        row = tk.Frame(s.body, bg=T.PALETTE["panel"]); row.pack(fill="x", pady=3)
        T.Label(row, label, kind="small", width=34, anchor="w").pack(side="left")
        v = tk.BooleanVar(value=on); T.Toggle(row, v).pack(side="left")
        return v

    def _run_skill(self, name, args, start_text):
        """her own skill, run straight from here: the plan lands on this tab for you to edit, then Do it"""
        self.win.say("system", start_text)
        import threading
        def work():
            try: out = router.run(name, args, self.win._confirm_from_worker)
            except Exception as e: out = f"That didn't work: {e}"
            self.win.q.put(("call", (lambda: self.win.say("system", out),)))
        threading.Thread(target=work, name=name, daemon=True).start()

    def _organize_job(self):
        """give her a folder: every file in it shows here with its new name and place, what gets converted, and what goes"""
        import config as C
        s = sheet.Sheet(self.win, "Organize a folder for Retro TV", width=720)
        T.Label(s.body, "She looks at every video and song in the folder and plans the Retro TV layout: TV Shows\\Show\\Show Season 1\\"
                        "Show S01E01 - Title, Movies (series numbered 01., 02.), Music\\Artist\\Album\\01 - Song. Captions follow their video. "
                        "Nothing moves until you've checked the list here and pressed Do it.",
                kind="small", wraplength=660, justify="left").pack(anchor="w", pady=(0, 8))
        last = C.get("media.organize") or {}
        folder = self._folder_row(s, "The folder", last.get("folder", "F:\\Videos"))
        videos = self._switch_row(s, "Videos", last.get("videos", True))
        music = self._switch_row(s, "Music", last.get("music", True))
        genres = self._switch_row(s, "Genre folders (Movies\\Comedy\\…)", last.get("genres", False))
        conv = self._switch_row(s, "Convert what Retro TV can't play", last.get("convert", True))
        size = self._choice_row(s, "Make bigger videos this size", (("", "Keep"), ("1080p", "1080p"), ("720p", "720p"), ("480p", "480p")),
                                last.get("size", ""))
        orig = self._switch_row(s, "Move replaced originals to the delete folder", last.get("move_originals", True))
        delete_to = self._folder_row(s, "The delete folder", last.get("delete_to", "F:\\Videos\\Delete"))
        T.Label(s.body, "Retro TV won't take two files with the same name and different types, so a converted video's original "
                        "has to go somewhere: each copy is checked first (same length, plays to the end).",
                kind="small", wraplength=660, justify="left").pack(anchor="w", pady=(6, 0))
        def go():
            f = folder.get().strip()
            if not f: return
            keep = {"folder": f, "videos": videos.get(), "music": music.get(), "genres": genres.get(), "convert": conv.get(),
                    "size": size["v"], "move_originals": orig.get(), "delete_to": delete_to.get().strip()}
            C.set("media.organize", keep); s.close()
            args = {"folder": f, "videos": keep["videos"], "music": keep["music"], "genres": keep["genres"],
                    "convert_videos": keep["convert"], "convert_music": keep["convert"], "size": keep["size"],
                    "recycle_originals": keep["move_originals"], "delete_to": keep["delete_to"] if keep["move_originals"] else ""}
            self._run_skill("tidy_media", args, f"Looking at everything in {f}… the plan will show on the Review tab "
                                                "(a big folder takes a few minutes).")
        s.add_button("Look and show me the plan", go, kind="go"); s.add_button("Cancel", s.close)

    def _swap_job(self):
        """the folders and the size, then her plan for it on this tab (no need to ask her in words)"""
        import config as C
        s = sheet.Sheet(self.win, "Replace originals with converted copies", width=700)
        T.Label(s.body, "Each converted copy is checked (same length, plays to the end, the right size), then put where its "
                        "original was. The original goes to the delete folder. You'll see every file here before anything moves.",
                kind="small", wraplength=640, justify="left").pack(anchor="w", pady=(0, 8))
        last = C.get("media.swap") or {}
        boxes = {}
        for key, label, default in (("folder", "Where the originals are", last.get("folder", "F:\\Videos\\Movies\\Cartoons")),
                                    ("delete_to", "Where the originals go", last.get("delete_to", "F:\\Videos\\Delete")),
                                    ("also_look_in", "Also look for copies in (optional)", last.get("also_look_in", ""))):
            row = tk.Frame(s.body, bg=T.PALETTE["panel"]); row.pack(fill="x", pady=3)
            T.Label(row, label, kind="small", width=34, anchor="w").pack(side="left")
            e = tk.Entry(row, width=40); T.style_text(e); e.pack(side="left", fill="x", expand=True); e.insert(0, default); boxes[key] = e
            def browse(e=e):
                def got(d):
                    if d: e.delete(0, "end"); e.insert(0, d)
                sheet.choose_folder(self.win, "Pick the folder", got, start=e.get() or None)
            T.Button(row, "…", browse).pack(side="left", padx=(6, 0))
        row = tk.Frame(s.body, bg=T.PALETTE["panel"]); row.pack(fill="x", pady=(8, 0))
        T.Label(row, "The copies should be", kind="small", width=34, anchor="w").pack(side="left")
        size = {"v": last.get("size", "")}; btns = {}
        def pick(v):
            size["v"] = v
            for k, b in btns.items(): b.set_active(k == v)
        for v, text in (("", "Any size"), ("1080p", "1080p"), ("720p", "720p"), ("480p", "480p")):
            b = T.Button(row, text, lambda v=v: pick(v), kind="tab"); b.pack(side="left", padx=(0, 6)); btns[v] = b
        pick(size["v"])
        def go():
            args = {k: e.get().strip() for k, e in boxes.items()}; args["size"] = size["v"]
            if not args["folder"] or not args["delete_to"]: return
            C.set("media.swap", args); s.close()
            self.win.say("system", f"Checking every converted copy in {args['folder']}… (this can take a few minutes)")
            import threading
            def work():
                out = router.run("replace_with_converted", args, self.win._confirm_from_worker)
                self.win.q.put(("call", (lambda: self.win.say("system", out),)))
            threading.Thread(target=work, name="swap", daemon=True).start()
        s.add_button("Check them and show me", go, kind="go"); s.add_button("Cancel", s.close)

    def park(self, run_later):
        """she's reading your message: the plan stays here; Do it carries it out, Cancel throws it away"""
        def later(yes):
            if yes: run_later()
            else: router.drop_parked()
        self.pick = later
        self.state.configure(text="Waiting while she reads your message. Change anything, then press Do it, or Cancel. "
                                  "If she makes a new plan, it replaces this one.")
        pick, self.pick, self.rv = self.pick, None, None
        self._show_idle()
        if pick: pick(yes)

    def cancel(self):
        """a message sent (or Stop) instead of answering: No"""
        if self.pick: self._answer(False)

    # ---------------------------------------------------------------- the list: folders inside folders, like Explorer
    def _rel(self, path):
        root = self.rv.root if self.rv else None
        if root:
            try:
                r = os.path.relpath(path, root)
                if not r.startswith(".."): return "(here)" if r == "." else r
            except ValueError: pass
        return path

    def _norm(self, p): return os.path.normcase(os.path.normpath(p))

    def _folder_node(self, path, made, disk=False):
        """the tree node for folder `path` (and the ones above it, down from the folder she was given), made as needed.
        disk=True: a folder that's just there on the drive (not in her plan): it starts closed."""
        key = self._norm(path)
        if key in made: return made[key]
        root = self.rv.root
        inside = bool(root) and key.startswith(self._norm(root) + os.sep)
        parent = self._folder_node(os.path.dirname(path), made, disk) if inside else ""
        label = (os.path.basename(path.rstrip("\\/")) or path) if root and (inside or key == self._norm(root)) else path
        is_open = key in self._opened or (not disk and key not in self._closed)
        iid = f"d{len(self._dirs)}"
        self.tree.insert(parent, "end", iid=iid, text=" " + label, open=is_open, tags=("group",) if not disk else ("disk",),
                         **({"image": self._icon} if self._icon else {}))
        made[key] = iid; self._dirs[iid] = path
        if not getattr(self, "_building", False): self._fill_or_mark(iid)
        return iid

    def _fill_or_mark(self, iid):
        """an open folder shows the folders really in it; a closed one gets a ▸ if it has any (filled in when opened)"""
        path, root = self._dirs[iid], self.rv.root
        if self.group != "to" or not root or not (self._norm(path) == self._norm(root) or self._norm(path).startswith(self._norm(root) + os.sep)):
            return
        if self.tree.item(iid, "open"): self._populate(iid)
        elif iid not in self._filled and not self.tree.get_children(iid) and _has_subfolders(path):
            self.tree.insert(iid, "end", iid=f"p{iid}", text=" …")

    def _populate(self, iid):
        """put the folders that are really in this folder (on the drive) under it, so you can drag things into any of them"""
        path = self._dirs.get(iid)
        if not path or iid in self._filled: return
        self._filled.add(iid)
        if self.tree.exists(f"p{iid}"): self.tree.delete(f"p{iid}")
        try: subs = sorted((e.path for e in os.scandir(path) if e.is_dir() and not _hidden(e.name)), key=str.lower)
        except OSError: subs = []
        for sub in subs: self._folder_node(sub, self._made, disk=True)
        for k in self.tree.get_children(iid):
            if k in self._dirs and k not in self._filled: self._fill_or_mark(k)
        self._sort_children(iid)

    def _sort_children(self, parent):
        """what goes in this folder first (so files are never buried under folders), then its folders, A to Z"""
        kids = self.tree.get_children(parent)
        folders = sorted([k for k in kids if k.startswith("d")], key=lambda k: self._dirs[k].lower())
        rows = [k for k in kids if k.startswith("r")]
        rest = [k for k in kids if not k.startswith(("d", "r"))]
        for n, k in enumerate(rows + folders + rest): self.tree.move(k, parent, n)     # its files first, then its folders

    def _opened_node(self, e=None):
        iid = self.tree.focus()
        if iid in self._dirs:
            self._opened.add(self._norm(self._dirs[iid])); self._closed.discard(self._norm(self._dirs[iid]))
            self._populate(iid)
            for k in self.tree.get_children(iid):
                if k in self._dirs: self._fill_or_mark(k)
            self._counts()

    def _closed_node(self, e=None):
        iid = self.tree.focus()
        if iid in self._dirs: self._opened.discard(self._norm(self._dirs[iid])); self._closed.add(self._norm(self._dirs[iid]))

    def _counts(self):
        for iid, d in self._dirs.items():                                    # how many go in each folder (inside folders too)
            n = sum(1 for _ in self._all_rows(iid))
            name = self.tree.item(iid, "text").strip().rsplit("   (", 1)[0]
            self.tree.item(iid, text=f" {name}" + (f"   ({n})" if n else ""))

    def _regroup(self, how):
        self.group = how
        self.by_to.set_active(how == "to"); self.by_from.set_active(how == "from"); self.by_list.set_active(how == "list")
        if how == "list": return self._paint_list()
        t = self.tree
        sel = t.selection(); t.delete(*t.get_children()); self._dirs, self._filled = {}, set()
        if not self.rv: return
        to = how == "to"
        t.heading("#0", text="Where it goes" if to else "Where it is now")
        t.heading("name", text="Now called" if to else "New name")
        t.heading("to", text="From" if to else "Goes to")
        rows = self.rv.rows
        made = self._made = {}
        self._building = True                                                 # her plan's folders first (open), then the drive's
        subs = {}
        for i, r in enumerate(rows):
            if r["companion_of"] is not None: subs.setdefault(r["companion_of"], []).append(i)
        if self.rv.root and os.path.basename(self.rv.root.rstrip("\\/")): self._folder_node(self.rv.root, made)
        folders = set(self._new_dirs)
        for k, r in enumerate(rows):
            if r["companion_of"] is not None: continue
            folders.add(os.path.dirname(r["dst"] if to else r["src"]))
            if to: folders.add(os.path.dirname(self.rv.proposed[k][0]))        # her plan's folders stay, even emptied, to drag back into
        for d in sorted(folders, key=lambda x: self._norm(x)): self._folder_node(d, made)   # folders first, A to Z, like Explorer
        other = [i for i, r in enumerate(rows) if r["companion_of"] is None and _is_other(r["src"])]
        self.other_btn.configure(text=("Hide" if self._show_other else "Show") + f" other files ({len(other)})")
        self.other_btn.set_enabled(bool(other))                               # (always there, so the row never jumps about)
        hidden = set() if self._show_other else set(other)
        order = sorted((i for i, r in enumerate(rows) if r["companion_of"] is None and i not in hidden),
                       key=lambda i: (os.path.dirname(rows[i]["dst" if to else "src"]).lower(), os.path.basename(rows[i]["dst" if to else "src"]).lower()))
        for i in order:
            r = rows[i]
            home = self._folder_node(os.path.dirname(r["dst"] if to else r["src"]), made)
            was, was_skip = self.rv.proposed[i]
            edited = r["skip"] != was_skip or self._norm(r["dst"]) != self._norm(was)
            why = (("↺ " + r["learned"]) if r["learned"] and not edited else "") or r["why"]
            if edited: why = "your change" + (f" (she said: {r['why']})" if r["why"] else "")
            if r.get("deleted"): why, edited = "🗑 on the Delete list", False
            elif self.rv.can_take_out(i):                                     # a movie folder: what happens to what's in it
                media, subs, rest = self.rv.contents(i)
                mode = r.get("mode") or "folder"
                if mode == "folder":
                    bits = [f"{len(media)} video{'s' * (len(media) != 1)}"] + ([f"{len(subs)} subtitle file(s)"] if subs else []) + \
                           ([f"{len(rest)} other"] if rest else [])
                    why = "📦 whole folder: " + ", ".join(bits) + (" · right-click to take the video out" if subs or rest else "") + \
                          (f" · {why}" if why else "")
                else:
                    outs = self.rv.taken_out(i)
                    why = ("🎬 video taken out → " + ", ".join(os.path.basename(b) for _, b in outs[:2]) +
                           (f" (+{len(outs) - 2})" if len(outs) > 2 else "") + " · the rest on the Delete list")
            tags = ("skip",) if r["skip"] else ("edited",) if edited else ("learned",) if r["learned"] else ()
            shown = os.path.basename(r["dst"] if to else r["src"]) + (f"   +{len(subs[i])} subtitle file(s)" if i in subs else "")
            other = os.path.basename(r["src"] if to else r["dst"])
            same = other == os.path.basename(r["dst"] if to else r["src"])
            place = self._rel(os.path.dirname(r["src"] if to else r["dst"]))
            icon = self._icon if os.path.isdir(r["src"]) else self._media_icon if _is_media(r["src"]) else self._file_icon
            t.insert(home, "end", iid=f"r{i}", text=" " + shown, values=("—" if r["skip"] else "✓", "(same)" if same else other, place, why),
                     tags=tags, **({"image": icon} if icon else {}))
        self._building = False
        for iid in list(self._dirs): self._fill_or_mark(iid)
        for iid in list(self._dirs): self._sort_children(iid)
        self._sort_children("")
        self._counts()
        keep = [s for s in sel if t.exists(s)]
        if keep: t.selection_set(keep)
        self._paint_bin(); self._count()

    def _toggle_other(self):
        """files that aren't videos, songs or folders (and don't belong to a video): hidden unless you want them"""
        self._show_other = not self._show_other; self._regroup(self.group)

    def _paint_list(self):
        """every file on one line: what it's called now, where it goes (its new name and folder), where it is now, why"""
        t = self.tree
        sel = t.selection(); t.delete(*t.get_children()); self._dirs, self._filled = {}, set()
        if not self.rv: return
        t.heading("#0", text="Now called"); t.heading("name", text="Goes to"); t.heading("to", text="Where it is now")
        rows = self.rv.rows
        subs = {}
        for i, r in enumerate(rows):
            if r["companion_of"] is not None: subs.setdefault(r["companion_of"], []).append(i)
        for i in sorted((i for i, r in enumerate(rows) if r["companion_of"] is None), key=lambda i: rows[i]["src"].lower()):
            r = rows[i]
            was, was_skip = self.rv.proposed[i]
            edited = r["skip"] != was_skip or self._norm(r["dst"]) != self._norm(was)
            why = (("↺ " + r["learned"]) if r["learned"] and not edited else "") or r["why"]
            if edited: why = "your change" + (f" (she said: {r['why']})" if r["why"] else "")
            if r.get("deleted"): why = "🗑 on the Delete list"
            tags = ("skip",) if r["skip"] else ("edited",) if edited else ("learned",) if r["learned"] else ()
            icon = self._icon if os.path.isdir(r["src"]) else self._media_icon if _is_media(r["src"]) else self._file_icon
            name = os.path.basename(r["src"]) + (f"   +{len(subs[i])}" if i in subs else "")
            t.insert("", "end", iid=f"r{i}", text=" " + name, tags=tags, **({"image": icon} if icon else {}),
                     values=("—" if r["skip"] else "✓", self._rel(r["dst"]), self._rel(os.path.dirname(r["src"])), why))
        keep = [s for s in sel if t.exists(s)]
        if keep: t.selection_set(keep)
        self._paint_bin(); self._count()

    def _all_rows(self, iid):
        for c in self.tree.get_children(iid):
            if c.startswith("r"): yield c
            else: yield from self._all_rows(c)

    def _count(self):
        rv = self.rv
        if not rv: return
        main = [i for i, r in enumerate(rv.rows) if r["companion_of"] is None]
        going = sum(1 for i in main if not rv.rows[i]["skip"])
        ch = len(rv.changes())
        learned = sum(1 for i in main if rv.rows[i]["learned"])
        bits = [f"{going} of {len(main)} will change"]
        if learned: bits.append(f"{learned} set the way you did it before")
        binned = sum(1 for c in rv.cleanup if c["on"])
        if binned: bits.append(f"{binned} to the Recycle Bin")
        bits.append(f"{ch} edit{'s' * (ch != 1)} by you: she'll remember {'them' if ch != 1 else 'it'}" if ch else "nothing happens until you press Do it")
        if not going and not binned:                                       # Do it is greyed out: say why, plainly
            from collections import Counter
            reasons = Counter((rv.rows[i]["why"].split(" · ")[0] or rv.rows[i]["learned"] or "unticked")
                              for i in main if rv.rows[i]["skip"])
            top = "; ".join(f"{n}× {w}" for w, n in reasons.most_common(3))
            bits = [f"Nothing is ticked, so Do it is off. Why: {top}." if top else "Nothing is ticked, so Do it is off.",
                    "Tick the ones you want anyway (click ✓), or press Cancel."]
        self.state.configure(text=" · ".join(bits))
        self.go_btn.set_enabled(going > 0 or binned > 0)

    def _row(self, iid): return int(iid[1:]) if iid and iid.startswith("r") else None

    def _selected_rows(self):
        out = []
        for s in self.tree.selection():
            if s.startswith("r"): out.append(self._row(s))
            else: out += [self._row(c) for c in self._all_rows(s)]
        return list(dict.fromkeys(out))

    def _changed(self):
        self.rv.follow(); self._regroup(self.group)

    # ---------------------------------------------------------------- editing
    def _click(self, e):
        self._drag = None
        region, col, iid = self.tree.identify_region(e.x, e.y), self.tree.identify_column(e.x), self.tree.identify_row(e.y)
        if region == "cell" and col == "#1":
            i = self._row(iid)
            if i is not None:
                r = self.rv.rows[i]
                if r.get("deleted"): self.rv.from_bin(next(c for c in self.rv.cleanup if c.get("row") == i))
                else: r["skip"] = not r["skip"]
                self._changed(); return "break"
        if iid and region in ("tree", "cell"): self._drag = {"from": iid, "w": self.tree, "x": e.x_root, "y": e.y_root, "on": False}

    def _over(self, e):
        """which list the mouse is over (the plan, the Delete list, or neither), and y inside it"""
        w = self.page.winfo_containing(e.x_root, e.y_root)
        for t in (self.tree, self.bin):
            if w is t: return t, e.y_root - t.winfo_rooty()
        return None, 0

    def _unmark(self):
        for x in self.tree.tag_has("drop"): self.tree.item(x, tags=[t for t in self.tree.item(x, "tags") if t != "drop"])

    def _motion(self, e):
        d = getattr(self, "_drag", None)
        if not d: return
        if not d["on"] and abs(e.x_root - d["x"]) + abs(e.y_root - d["y"]) > 8:
            d["on"] = True
            if d["from"] not in d["w"].selection(): d["w"].selection_set(d["from"])
            self.tree.configure(cursor="fleur"); self.bin.configure(cursor="fleur")
        if not d["on"]: return
        tgt, y = self._over(e); self._unmark()
        if tgt is self.bin and d["w"] is self.tree: self.state.configure(text="Let go to put it on the Delete list (to the Recycle Bin).")
        elif tgt is self.tree and self.group == "to":
            row = self.tree.identify_row(y); f = self._drop_folder(row)
            if f:
                node = row if row.startswith("d") else self.tree.parent(row)
                if node: self.tree.item(node, tags=list(self.tree.item(node, "tags")) + ["drop"])
                self.state.configure(text="Let go to put it in " + self._rel(f))
            if row: self.tree.see(row)
        elif tgt is self.tree: self.state.configure(text="Let go to keep it (off the Delete list).")

    def _release(self, e):
        d, self._drag = getattr(self, "_drag", None), None
        self.tree.configure(cursor=""); self.bin.configure(cursor=""); self._unmark()
        if not d or not d["on"]: return
        tgt, y = self._over(e)
        if d["w"] is self.tree and tgt is self.bin:                            # onto the Delete list
            for s in self.tree.selection():
                if s.startswith("r"): self.rv.to_bin(self._row(s))
                elif s in self._dirs and os.path.isdir(self._dirs[s]):
                    path = self._dirs[s]
                    if not any(os.path.normcase(c["path"]) == os.path.normcase(path) for c in self.rv.cleanup):
                        self.rv.cleanup.insert(0, {"path": path, "kind": "yours", "why": "you put it here (with everything left in it)", "on": True,
                                                   "under": None, "yours": True})
            self._changed(); return
        if d["w"] is self.bin and tgt is self.tree:                            # back off the Delete list
            for it in self._bin_selected(): self.rv.from_bin(it)
            self._changed(); return
        if d["w"] is self.tree and tgt is self.tree and self.group == "to":    # into another folder
            f = self._drop_folder(self.tree.identify_row(y))
            if f:
                for i in self._selected_rows():
                    if not self.rv.rows[i].get("deleted"): self._move(i, f, redraw=False)
                self._changed(); return
        self._count()

    # ---------------------------------------------------------------- the Delete list
    def _paint_bin(self):
        import cleanup
        b = self.bin; sel = b.selection(); b.delete(*b.get_children()); self._bin_items = {}
        items = self.rv.cleanup if self.rv else []
        on = sum(1 for i in items if i["on"])
        self.bin_title.configure(text=f"🗑 Delete   ({on} of {len(items)} ticked)" if items else "🗑 Delete   (nothing yet: drag things here)")
        for k in cleanup.ORDER:
            these = sorted([i for i in items if i["kind"] == k], key=lambda i: i["path"].lower())
            if not these: continue
            n_on = sum(1 for i in these if i["on"])
            mark = "✓" if n_on == len(these) else "—" if not n_on else "½"
            g = b.insert("", "end", iid=f"k{k}", text=f" {cleanup.LABEL[k]}   ({len(these)})", values=(mark, "", "tick to delete all of them"),
                         open=True, tags=("group",), **({"image": self._icon} if k == "folder" and self._icon else {}))
            for n, it in enumerate(these):
                iid = f"b{k}{n}"; self._bin_items[iid] = it
                path = it["path"]
                icon = self._icon if os.path.isdir(path) else self._media_icon if _is_media(path) else self._file_icon
                why = it["why"]
                if it.get("yours") and os.path.isdir(path) and any(cleanup.kind_of(x) is None for x in cleanup._scan(path)):
                    why = "⚠ there are videos or songs in it: they'd go to the Recycle Bin too"
                tags = ("warn",) if why.startswith("⚠") and it["on"] else ("yours",) if it.get("yours") else () if it["on"] else ("skip",)
                b.insert(g, "end", iid=iid, text=" " + os.path.basename(path.rstrip("\\/")), values=("✓" if it["on"] else "—",
                         self._rel(os.path.dirname(path)), why), tags=tags, **({"image": icon} if icon else {}))
        keep = [x for x in sel if b.exists(x)]
        if keep: b.selection_set(keep)

    def _bin_selected(self):
        out = []
        for s in self.bin.selection():
            if s in self._bin_items: out.append(self._bin_items[s])
            else: out += [self._bin_items[c] for c in self.bin.get_children(s)]
        return list({id(x): x for x in out}.values())

    def _bin_click(self, e):
        self._drag = None
        region, col, iid = self.bin.identify_region(e.x, e.y), self.bin.identify_column(e.x), self.bin.identify_row(e.y)
        if region == "cell" and col == "#1" and iid:
            if iid in self._bin_items: it = self._bin_items[iid]; it["on"] = not it["on"]
            else:
                kids = [self._bin_items[c] for c in self.bin.get_children(iid)]
                flip = not all(k["on"] for k in kids)
                for k in kids: k["on"] = flip
            self._paint_bin(); self._count(); return "break"
        if iid and region in ("tree", "cell"): self._drag = {"from": iid, "w": self.bin, "x": e.x_root, "y": e.y_root, "on": False}

    def _bin_toggle(self, on):
        its = self._bin_selected()
        if not its: return "break"
        v = (not its[0]["on"]) if on is None else on
        for it in its: it["on"] = v
        self._paint_bin(); self._count(); return "break"

    def _drop_folder(self, iid):
        """the folder an item dropped on `iid` goes into: that folder, or the folder that row is in"""
        if not iid: return None
        if iid.startswith("d"): return self._dirs.get(iid)
        i = self._row(iid)
        return os.path.dirname(self.rv.rows[i]["dst"]) if i is not None else None

    def _toggle_selected(self):
        ids = self._selected_rows()
        if ids: self._set_skip(not self.rv.rows[ids[0]]["skip"])
        return "break"

    def _set_skip(self, on):
        if not self.rv: return
        for i in self._selected_rows(): self.rv.rows[i]["skip"] = on
        self._changed()

    def _double(self, e):
        iid, col = self.tree.identify_row(e.y), self.tree.identify_column(e.x)
        i = self._row(iid)
        if i is None: return
        r = self.rv.rows[i]
        if (col == "#0" and self.group == "to") or (col == "#2" and self.group in ("from", "list")):
            self._edit(iid, col, os.path.basename(r["dst"]), lambda v: self._rename(i, v))
        elif col == "#3" and self.group == "from":
            self._edit(iid, col, self._rel(os.path.dirname(r["dst"])), lambda v: self._move(i, v))
        return "break"

    def _edit(self, iid, col, value, done):
        """type over a cell: Enter keeps it, Esc doesn't"""
        self.tree.see(iid); self.tree.update_idletasks()
        x, y, w, h = self.tree.bbox(iid, col)
        if col == "#0": x, w = x + 40, w - 40                                  # past the arrow and the icon
        ent = tk.Entry(self.tree, bd=1, relief="solid", font=T.f(10), bg=T.PALETTE["panel"], fg=T.PALETTE["text"],
                       insertbackground=T.PALETTE["text"])
        ent.insert(0, value); ent.select_range(0, "end"); ent.place(x=x, y=y, width=max(w, 200), height=h); ent.focus_set()
        def keep(e=None):
            v = ent.get().strip(); ent.destroy()
            if v and v != value: done(v)
        ent.bind("<Return>", keep); ent.bind("<KP_Enter>", keep); ent.bind("<FocusOut>", keep)
        ent.bind("<Escape>", lambda e: ent.destroy())
        self._entry = ent

    def _rename(self, i, name):
        r = self.rv.rows[i]
        name = "".join(ch for ch in name if ch not in '<>:"/\\|?*').strip().rstrip(".")
        if not name: return
        if os.path.isfile(r["src"]) and not os.path.splitext(name)[1]: name += os.path.splitext(r["src"])[1]   # keep its type
        r["dst"] = os.path.join(os.path.dirname(r["dst"]), name); r["skip"] = False; self._changed()

    def _folder(self, v):
        v = v.strip().strip('"')
        if v == "(here)": v = "."
        return os.path.normpath(v if os.path.isabs(v) or not self.rv.root else os.path.join(self.rv.root, v))

    def _move(self, i, folder, redraw=True):
        r = self.rv.rows[i]
        r["dst"] = os.path.join(self._folder(folder), os.path.basename(r["dst"])); r["skip"] = False
        if redraw: self._changed()

    def _move_selected(self):
        if not self.rv: return
        ids = self._selected_rows()
        if not ids: self.state.configure(text="Select one or more first (Ctrl+click or Shift+click), then Move selected to…"); return
        def got(d):
            if not d: return
            for i in ids: self._move(i, d, redraw=False)
            self._changed()
        start = os.path.dirname(self.rv.rows[ids[0]]["dst"])
        while start and not os.path.isdir(start) and os.path.dirname(start) != start: start = os.path.dirname(start)
        sheet.choose_folder(self.win, "Where should it go?", got, start=start or self.rv.root)

    def _new_folder(self, under):
        ids = self._selected_rows()
        whole = any(s.startswith("d") for s in self.tree.selection())
        def named(name):
            name = "".join(ch for ch in (name or "") if ch not in '<>:"/\\|?*').strip().rstrip(".")
            if not name: return
            path = os.path.join(under, name); self._new_dirs.add(path)
            if ids and not whole:
                for i in ids: self._move(i, path, redraw=False)               # what you had selected goes in it
            self._changed()
        sheet.ask_text(self.win, "New folder", f"A new folder inside\n{under}\n\nName:", named, ok="Make it")

    def _menu(self, e):
        iid = self.tree.identify_row(e.y)
        if not iid: return
        if iid not in self.tree.selection(): self.tree.selection_set(iid)
        i = self._row(iid)
        m = tk.Menu(self.tree, tearoff=0)
        if i is not None:
            r = self.rv.rows[i]
            m.add_command(label="Rename…", command=lambda: self._edit(iid, "#0" if self.group == "to" else "#2", os.path.basename(r["dst"]), lambda v: self._rename(i, v)))
        m.add_command(label="Move to folder…", command=self._move_selected)
        sel = [k for k in self._selected_rows() if self.rv.can_take_out(k)]
        if sel:                                                               # a movie folder: keep it together, or take the video out
            m.add_separator()
            cur = {self.rv.rows[k].get("mode") or "folder" for k in sel}
            for mode, label in (("folder", "Keep the folder together (everything in it moves)"),
                                ("video", "Take the video out, put the rest on the Delete list"),
                                ("video+subs", "Take the video and its subtitles out, put the rest on the Delete list")):
                m.add_command(label=("● " if cur == {mode} else "    ") + label, command=lambda mode=mode: self._set_mode(sel, mode))
        folder = self._dirs.get(iid) if iid.startswith("d") else (os.path.dirname(self.rv.rows[i]["dst"]) if i is not None else None)
        if folder and self.group == "to":
            m.add_command(label="New folder here…" if iid.startswith("d") else "New folder (put this in it)…", command=lambda: self._new_folder(folder))
        m.add_separator()
        m.add_command(label="Leave where it is", command=lambda: self._set_skip(True))
        m.add_command(label="Include", command=lambda: self._set_skip(False))
        if i is not None:
            m.add_command(label="Put back how she had it", command=lambda: self._undo(i))
        if iid.startswith("d"):
            m.add_separator()
            m.add_command(label="Open the plan's folders", command=lambda: [self.tree.item(x, open=True) for x in self._dirs
                                                                             if "group" in self.tree.item(x, "tags")])
            m.add_command(label="Close all folders", command=lambda: [self.tree.item(x, open=False) for x in self._dirs])
        try: m.tk_popup(e.x_root, e.y_root)
        finally: m.grab_release()

    def _set_mode(self, ids, mode):
        for k in ids: self.rv.set_mode(k, mode)
        self._regroup(self.group)

    def _undo(self, i):
        self.rv.rows[i]["dst"], self.rv.rows[i]["skip"] = self.rv.proposed[i]; self._changed()
