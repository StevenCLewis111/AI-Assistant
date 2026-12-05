"""
chat_window.py: the assistant's window (navy panels, green frames, yellow titles: see theme.py).

    [ Scarlett ]  ● ready                                              brain: llama3.2:3b on this PC
    [ Chat ] [ Skills ] [ Settings ] [ Theme ] [ Log ]
    ┌ the conversation ─────────────────────────────────────────────────────────────┐
    └───────────────────────────────────────────────────────────────────────────────┘
    [ type here …                                              ] [ Send ] [ Stop ]
    Enter send · Shift+Enter new line · Ctrl+Alt+Space show/hide · /help

The brain works in a background thread; everything it says comes back through a queue the window reads every 30 ms.
"""
import os, queue, threading, tkinter as tk
import config as C, logs, assistant, commands, brain, local_ai, router, phone_server, updater, jobs
import theme as T, extras, avatar as A

log = logs.get(__name__)

class ChatWindow:
    def __init__(self, root):
        self.root, self.q, self.busy, self.visible = root, queue.Queue(), False, True
        self.name = C.get("assistant_name", "Scarlett")
        T.load_saved(); T.init_fonts(root, C.get("ui.text_scale", 1.0))
        root.title(self.name); root.geometry("980x720"); root.minsize(640, 480)
        root.configure(bg=T.PALETTE["bg"]); T.on_change(lambda: root.configure(bg=T.PALETTE["bg"]))
        root.attributes("-topmost", bool(C.get("ui.always_on_top")))
        root.protocol("WM_DELETE_WINDOW", self.close_to_tray)
        self._icon()

        outer = T.Panel(root, pad=14); outer.pack(fill="both", expand=True, padx=12, pady=12)
        head = tk.Frame(outer); head.pack(fill="x"); self._bg(head)
        T.Label(head, self.name, kind="title").pack(side="left")
        self.dot = T.Dot(head, 16); self.dot.pack(side="left", padx=(16, 6))
        self.status = T.Label(head, "starting…", kind="muted"); self.status.pack(side="left")
        self.brain_label = T.Label(head, "brain: " + brain.describe(), kind="muted"); self.brain_label.pack(side="right")

        tabs = tk.Frame(outer); tabs.pack(fill="x", pady=(12, 8)); self._bg(tabs)
        self.pages, self.tab_buttons = {}, {}
        body = tk.Frame(outer); body.pack(fill="both", expand=True); self._bg(body)
        for name, build in (("Chat", self._chat_page), ("Skills", self._skills_page), ("Settings", self._settings_page),
                            ("Phone", self._phone_page), ("Theme", self._theme_page), ("Log", self._log_page)):
            b = T.Button(tabs, name, lambda n=name: self.show_page(n), kind="tab"); b.pack(side="left", padx=(0, 8))
            self.tab_buttons[name] = b; page = tk.Frame(body); self._bg(page); build(page); self.pages[name] = page
        self.show_page("Chat")

        phone_server.listeners.append(lambda q, a: self.q.put(("mirror", (q, a))))
        jobs.listeners.append(lambda j: self.q.put(("job", j)))
        root.after(30, self._pump)
        threading.Thread(target=self._warm_up, name="start brain", daemon=True).start()
        if updater.due(): root.after(8000, lambda: self._check_updates(quiet=True))
        self.tray = extras.start_tray(lambda: root.after(0, self.show), lambda: root.after(0, self.hide), lambda: root.after(0, self.quit))
        extras.start_hotkey(lambda: root.after(0, self.toggle))
        self.say("system", f"Hi {C.get('user_name', '')}! Type a question, or /help for commands.".replace("Hi !", "Hi!"))

    # ---------------------------------------------------------------- helpers
    def _bg(self, w, inner=False):
        key = "panel2" if inner else "panel"; w.configure(bg=T.PALETTE[key]); T.on_change(lambda: w.configure(bg=T.PALETTE[key]))

    def _icon(self):
        try:
            img = tk.PhotoImage(width=32, height=32); img.put("#1a2033", to=(0, 0, 32, 32)); img.put("#22e05a", to=(0, 0, 32, 3))
            img.put("#22e05a", to=(0, 29, 32, 32)); img.put("#22e05a", to=(0, 0, 3, 32)); img.put("#22e05a", to=(29, 0, 32, 32))
            img.put("#f5c400", to=(11, 11, 21, 21)); self.root.iconphoto(True, img); self._icon_img = img
        except tk.TclError: pass

    def show_page(self, name):
        for n, p in self.pages.items(): p.pack_forget(); self.tab_buttons[n].set_active(n == name)
        self.pages[name].pack(fill="both", expand=True)
        if name == "Log": self._refresh_log()
        if name == "Chat": self.entry.focus_set()

    def set_state(self, state, text):
        self.dot.set(state); self.status.configure(text=text)
        if hasattr(self, "avatar"): self.avatar.set_state(state)

    # ---------------------------------------------------------------- Chat page
    def _chat_page(self, page):
        hot = C.get("ui.hotkey", "").replace("ctrl", "Ctrl").replace("alt", "Alt").replace("space", "Space").replace("shift", "Shift")
        T.Label(page, f"Enter send · Shift+Enter new line{' · ' + hot + ' show/hide' if hot else ''} · /help commands",
                kind="small").pack(side="bottom", anchor="w", pady=(6, 0))          # packed first so it's never squeezed out
        row = tk.Frame(page); row.pack(side="bottom", fill="x", pady=(10, 0)); self._bg(row)
        self.avatar_box = T.Panel(page, pad=0, inner=True)
        self.avatar = A.AvatarView(self.avatar_box, width=230); self.avatar.pack(fill="both", expand=True)
        T.on_change(lambda: self.avatar.configure(bg=T.PALETTE["panel2"]))
        if C.get("avatar.show", True): self.avatar_box.pack(side="right", fill="y", padx=(10, 0))
        box = T.Panel(page, pad=0, inner=True); box.pack(fill="both", expand=True)
        self.chat = tk.Text(box, wrap="word", bd=0, padx=14, pady=10, state="disabled", cursor="arrow", height=10)
        sb = tk.Scrollbar(box, command=self.chat.yview); self.chat.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.chat.pack(side="left", fill="both", expand=True)
        self._style_chat(); T.on_change(self._style_chat)

        self.entry = tk.Text(row, height=3, wrap="word", padx=10, pady=8); T.style_text(self.entry, inner=False)
        T.on_change(lambda: T.style_text(self.entry, inner=False))
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", self._enter); self.entry.bind("<Shift-Return>", lambda e: None)
        btns = tk.Frame(row); btns.pack(side="left", padx=(10, 0)); self._bg(btns)
        self.send_btn = T.Button(btns, "Send", self.send, kind="go", width=6); self.send_btn.pack(fill="x")
        self.stop_btn = T.Button(btns, "Stop", self.stop, kind="danger", width=6); self.stop_btn.pack(fill="x", pady=(6, 0))
        self.stop_btn.set_enabled(False)

    def _style_chat(self):
        P = self.chat
        P.configure(bg=T.PALETTE["panel2"], fg=T.PALETTE["text"], font=T.f(11), selectbackground=T.PALETTE["button_hi"],
                    insertbackground=T.PALETTE["text"])
        P.tag_configure("who_user", foreground=T.PALETTE["title"], font=T.f(11, "underline"), spacing1=12)
        P.tag_configure("who_bot", foreground=T.PALETTE["border"], font=T.f(11, "underline"), spacing1=12)
        P.tag_configure("user", foreground=T.PALETTE["text"], lmargin1=12, lmargin2=12, spacing3=4)
        P.tag_configure("bot", foreground=T.PALETTE["text"], lmargin1=12, lmargin2=12, spacing3=4)
        P.tag_configure("tool", foreground=T.PALETTE["muted"], font=T.f(10), lmargin1=12, lmargin2=12)
        P.tag_configure("system", foreground=T.PALETTE["muted"], font=T.f(10), spacing1=8, spacing3=4)
        P.tag_configure("error", foreground=T.PALETTE["danger_hi"], lmargin1=12, lmargin2=12, spacing3=4)

    def say(self, who, text):
        """add a block to the conversation: who = user | bot | tool | system | error"""
        c = self.chat; c.configure(state="normal")
        if who == "user": c.insert("end", "YOU\n", "who_user")
        elif who == "bot": c.insert("end", f"{self.name.upper()}\n", "who_bot")
        c.insert("end", text + ("" if who == "bot" else "\n"), who); c.configure(state="disabled"); c.see("end")

    def _append(self, text):
        c = self.chat; c.configure(state="normal"); c.insert("end", text, "bot"); c.configure(state="disabled"); c.see("end")

    def _enter(self, e):
        if e.state & 0x1: return None                    # Shift+Enter: a new line
        self.send(); return "break"

    def send(self):
        text = self.entry.get("1.0", "end").strip()
        if not text or self.busy: return
        self.entry.delete("1.0", "end")
        reply = commands.handle(text)
        if reply is commands.QUIT: self.quit(); return
        if reply is not None:
            self.say("user", text); self.say("system", reply); self.brain_label.configure(text="brain: " + brain.describe()); return
        self.say("user", text); self.say("bot", ""); self.busy = True; self._tool_used = self._failed = False
        self.send_btn.set_enabled(False); self.stop_btn.set_enabled(True); self.set_state("think", "thinking…")
        threading.Thread(target=self._work, args=(text,), name="answer", daemon=True).start()

    def stop(self):
        brain.stop(); self.set_state("idle", "stopped")

    def _work(self, text):
        for kind, value in assistant.respond(text, confirm=self._confirm_from_worker):
            self.q.put((kind, value))
        self.q.put(("finished", None))

    def _pump(self):
        try:
            while True:
                kind, value = self.q.get_nowait()
                if kind == "text": self._append(value); self.set_state("speak", "answering…"); self.avatar.speaking(True)
                elif kind == "tool":
                    self.say("tool", f"▸ using {value['name']} " + ", ".join(f"{k}={v}" for k, v in value["args"].items()))
                    self.set_state("think", f"using {value['name']}…"); self._tool_used = True; self.avatar.set_state("work")
                elif kind == "result":
                    if str(value.get("result", "")).startswith(("Error", "The user said no")): self._failed = True
                elif kind == "error": self.say("error", "\n" + value); self.set_state("error", "problem — see the message"); self._failed = True
                elif kind == "status": self.set_state(*value)
                elif kind == "confirm": self._ask(*value)
                elif kind == "job":
                    j = value
                    if j.status == "done": self.say("system", f"✓ Finished {j.title}: {j.message}"); self.avatar.set_state("happy") if not self.busy else None
                    elif j.status == "failed": self.say("system", f"✗ {j.title} didn't work: {j.message}")
                elif kind == "mirror" and not self.busy:
                    self.say("user", value[0] + "   (from your phone)"); self.say("bot", value[1] + "\n")
                elif kind == "finished":
                    self.busy = False; self.send_btn.set_enabled(True); self.stop_btn.set_enabled(False)
                    self._append("\n"); self.avatar.speaking(False)
                    if self.dot.state != "error": self.set_state("idle", "ready")
                    if getattr(self, "_tool_used", False) and not getattr(self, "_failed", False): self.avatar.set_state("happy")
        except queue.Empty: pass
        self.root.after(30, self._pump)

    # ---------------------------------------------------------------- "Allow this?" for dangerous skills
    def _confirm_from_worker(self, question):
        done, answer = threading.Event(), [False]
        self.q.put(("confirm", (question, answer, done))); done.wait(); return answer[0]

    def _ask(self, question, answer, done):
        win = tk.Toplevel(self.root); win.title("Allow this?"); win.configure(bg=T.PALETTE["bg"]); win.transient(self.root)
        win.resizable(False, False)
        p = T.Panel(win, pad=16); p.pack(fill="both", expand=True, padx=8, pady=8)
        T.Label(p, "Allow this?", kind="title").pack(anchor="w"); self.avatar.set_state("confirm")
        lines = question.count("\n") + 1
        box = tk.Text(p, width=78, height=min(max(lines, 3), 22), wrap="word", bd=0, padx=10, pady=8); T.style_text(box)
        box.insert("1.0", question); box.configure(state="disabled"); box.pack(anchor="w", pady=(10, 14), fill="both", expand=True)
        row = tk.Frame(p); row.pack(anchor="e"); self._bg(row)
        def pick(yes):
            answer[0] = yes; done.set(); win.destroy(); self.avatar.set_state("think")
        T.Button(row, "No", lambda: pick(False), kind="danger").pack(side="right")
        T.Button(row, "Yes, do it", lambda: pick(True), kind="go").pack(side="right", padx=(0, 8))
        win.protocol("WM_DELETE_WINDOW", lambda: pick(False))
        win.update_idletasks(); r = self.root                                   # in the middle of the assistant's window
        win.geometry(f"+{r.winfo_rootx() + (r.winfo_width() - win.winfo_width()) // 2}+{r.winfo_rooty() + (r.winfo_height() - win.winfo_height()) // 3}")
        if not self.visible: self.show()
        win.grab_set(); win.focus_force()

    # ---------------------------------------------------------------- brain start-up
    def _warm_up(self):
        if C.get("brain.engine") != "ollama":
            self.q.put(("status", ("idle", "ready"))); return
        self.q.put(("status", ("think", "starting the brain…")))
        try:
            msg = local_ai.ensure(on_status=lambda t: self.q.put(("status", ("think", t))))
            self.q.put(("status", ("idle", "ready · " + msg)))
        except Exception as e:
            log.warning("brain didn't start: %s", e)
            self.q.put(("status", ("error", "brain not running"))); self.q.put(("error", f"The brain didn't start: {e}"))
            self.q.put(("finished", None))

    # ---------------------------------------------------------------- Skills page
    def _skills_page(self, page):
        T.Label(page, "Skills", kind="title").pack(anchor="w")
        T.Label(page, "What I can do. Add a .py file to the tools folder to teach me more; skills marked ⚠ ask you first.",
                kind="muted", wraplength=860, justify="left").pack(anchor="w", pady=(4, 10))
        box = T.Panel(page, inner=True); box.pack(fill="both", expand=True)
        for t in sorted(router.TOOLS.values(), key=lambda t: t["name"]):
            r = tk.Frame(box); r.pack(fill="x", pady=3); self._bg(r, inner=True)
            T.Label(r, ("⚠ " if t["dangerous"] else "• ") + t["name"], inner=True, width=24, anchor="w").pack(side="left")
            T.Label(r, t["description"], kind="muted", inner=True, wraplength=600, justify="left", anchor="w").pack(side="left", fill="x")

    # ---------------------------------------------------------------- Settings page
    def _settings_page(self, page):
        T.Label(page, "Settings", kind="title").pack(anchor="w")
        box = T.Panel(page, inner=True); box.pack(fill="x", pady=(10, 0))
        def row(label):
            r = tk.Frame(box); r.pack(fill="x", pady=5); self._bg(r, inner=True)
            T.Label(r, label, inner=True, width=22, anchor="w").pack(side="left"); return r
        r = row("Brain")
        self.engine_var = tk.StringVar(value=C.get("brain.engine"))
        for key, text in (("ollama", "On this PC"), ("llama", "llama-server"), ("openai", "OpenAI-compatible"),
                          ("anthropic", "Claude")):
            b = T.Button(r, text, lambda k=key: self._pick_engine(k), kind="tab"); b.pack(side="left", padx=(0, 6))
            b.set_active(key == self.engine_var.get()); setattr(self, f"_eng_{key}", b)
        r = row("Model")
        self.model_var = tk.StringVar(value=C.get("brain.model"))
        e = tk.Entry(r, textvariable=self.model_var, width=30); T.style_text(e); e.pack(side="left", padx=(0, 8))
        for m in ("llama3.2:3b", "qwen3:4b", "qwen3:8b"):
            T.Button(r, m, lambda m=m: self.model_var.set(m), kind="tab").pack(side="left", padx=(0, 6))
        r = row("Your name")
        self.user_var = tk.StringVar(value=C.get("user_name"))
        e = tk.Entry(r, textvariable=self.user_var, width=20); T.style_text(e); e.pack(side="left")
        r = row("Folders she can use")
        self.folders_var = tk.StringVar(value="; ".join(C.get("tools.allowed_folders", [])))
        e = tk.Entry(r, textvariable=self.folders_var, width=52); T.style_text(e); e.pack(side="left", padx=(0, 8))
        T.Button(r, "Add folder…", self._add_folder).pack(side="left")
        r = row("Media library")
        self.library_var = tk.StringVar(value=C.get("media.library"))
        e = tk.Entry(r, textvariable=self.library_var, width=52); T.style_text(e); e.pack(side="left", padx=(0, 8))
        T.Label(r, "where sorted movies/shows go (empty: same folder)", kind="muted", inner=True).pack(side="left")
        r = row("Movie lookup key")
        self.tmdb_var = tk.StringVar(value=C.env("TMDB_API_KEY"))
        e = tk.Entry(r, textvariable=self.tmdb_var, width=52, show="•"); T.style_text(e); e.pack(side="left", padx=(0, 8))
        T.Label(r, "free TMDB key: movie genres + collections", kind="muted", inner=True).pack(side="left")
        r = row("Always on top")
        self.top_var = tk.BooleanVar(value=bool(C.get("ui.always_on_top")))
        T.Toggle(r, self.top_var, command=lambda: (C.set("ui.always_on_top", self.top_var.get()),
                                                    self.root.attributes("-topmost", self.top_var.get())), inner=True).pack(side="left")
        r = row(f"Show {self.name}")
        self.avatar_var = tk.BooleanVar(value=bool(C.get("avatar.show", True)))
        T.Toggle(r, self.avatar_var, command=self._toggle_avatar, inner=True).pack(side="left")
        self._view_btns = {}
        for key, text in (("auto", "Auto"), ("close", "Close-up"), ("full", "Full body")):
            b = T.Button(r, text, lambda k=key: self._pick_view(k), kind="tab"); b.pack(side="left", padx=(8 if key == "auto" else 0, 6))
            b.set_active((C.get("avatar.view") or "auto") == key); self._view_btns[key] = b
        T.Button(r, "Change her look…", self._open_creator, kind="go").pack(side="left", padx=(4, 0))
        r = row("Step-by-step thinking")
        self.think_var = tk.BooleanVar(value=bool(C.get("brain.thinking")))
        T.Toggle(r, self.think_var, command=lambda: C.set("brain.thinking", self.think_var.get()), inner=True).pack(side="left")
        T.Label(r, "  smarter, much slower (llama-server brains)", kind="muted", inner=True).pack(side="left")
        r = row("Updates")
        self.version_label = T.Label(r, f"version {updater.current_version()}", inner=True); self.version_label.pack(side="left", padx=(0, 10))
        T.Button(r, "Check now", self._check_updates).pack(side="left", padx=(0, 6))
        self.update_btn = T.Button(r, "Update now", self._install_update, kind="go"); self.update_btn.pack(side="left", padx=(0, 6))
        self.update_btn.set_enabled(bool(C.get("updates.available")))
        T.Button(r, "Undo last update", self._undo_update, kind="danger").pack(side="left", padx=(0, 10))
        self.auto_var = tk.BooleanVar(value=bool(C.get("updates.auto_check", True)))
        T.Toggle(r, self.auto_var, command=lambda: C.set("updates.auto_check", self.auto_var.get()), inner=True).pack(side="left")
        T.Label(r, " check daily", kind="muted", inner=True).pack(side="left")
        bar = tk.Frame(page); bar.pack(fill="x", pady=12); self._bg(bar)
        T.Button(bar, "Save", self._save_settings, kind="go").pack(side="left")
        T.Button(bar, "Test the brain", self._test_brain).pack(side="left", padx=8)
        T.Button(bar, "Open settings file", lambda: _open(C.SETTINGS_FILE)).pack(side="left")
        self.settings_msg = T.Label(page, "", kind="muted", wraplength=860, justify="left"); self.settings_msg.pack(anchor="w")

    def _add_folder(self):
        from tkinter import filedialog
        d = filedialog.askdirectory(title="Pick a folder Scarlett may look in and tidy")
        if d:
            have = [f.strip() for f in self.folders_var.get().split(";") if f.strip()]
            if os.path.normpath(d) not in have: have.append(os.path.normpath(d))
            self.folders_var.set("; ".join(have))

    def _open_creator(self):
        """Create-a-Scarlett, in the PC's browser (the same page as on the phone)"""
        import webbrowser, phone_server
        try: webbrowser.open(phone_server.creator_link())
        except OSError as e: self.settings_msg.configure(text=f"Couldn't open the character creator: {e}")

    def _pick_view(self, key):
        C.set("avatar.view", key)
        for k, b in self._view_btns.items(): b.set_active(k == key)

    def _toggle_avatar(self):
        on = self.avatar_var.get(); C.set("avatar.show", on)
        if on: self.avatar_box.pack(side="right", fill="y", padx=(10, 0), before=self.chat.master)
        else: self.avatar_box.pack_forget()

    # ---------------------------------------------------------------- updates
    def _check_updates(self, quiet=False):
        def work():
            try: info = updater.check()
            except updater.UpdateError as e:
                if not quiet: self.root.after(0, lambda: self.settings_msg.configure(text=str(e)))
                return
            def show():
                self.update_btn.set_enabled(info["newer"])
                if info["newer"]:
                    text = f"Version {info['latest']} is out (you have {info['current']}). Press Update now, or ask me to update myself."
                    self.settings_msg.configure(text=text); self.say("system", text + ("\n" + info["notes"][:600] if info["notes"] else ""))
                elif not quiet: self.settings_msg.configure(text=f"Up to date: version {info['current']}.")
            self.root.after(0, show)
        threading.Thread(target=work, name="update check", daemon=True).start()

    def _install_update(self):
        if self.busy: return
        self.settings_msg.configure(text="Updating…"); self.set_state("think", "updating…")
        def work():
            try: msg = updater.install(say=lambda t: self.q.put(("status", ("think", t))))
            except updater.UpdateError as e: msg = f"The update didn't happen: {e}"
            def done():
                self.settings_msg.configure(text=msg); self.say("system", msg); self.set_state("idle", "ready")
                if msg.endswith("Restart me to use it."):
                    self.say("system", "Restarting in 3 seconds…"); self.root.after(3000, updater.restart)
            self.root.after(0, done)
        threading.Thread(target=work, name="update", daemon=True).start()

    def _undo_update(self):
        try: rep = updater.rollback()
        except updater.UpdateError as e: self.settings_msg.configure(text=str(e)); return
        self.settings_msg.configure(text=f"Went back to {rep['from']}. Restarting…"); self.root.after(2000, updater.restart)

    def _pick_engine(self, key):
        self.engine_var.set(key)
        for k in ("ollama", "llama", "openai", "anthropic"): getattr(self, f"_eng_{k}").set_active(k == key)

    def _save_settings(self):
        C.set("brain.engine", self.engine_var.get())
        C.set("brain.model", self.model_var.get().strip()); C.set("user_name", self.user_var.get().strip())
        C.set("tools.allowed_folders", [f.strip() for f in self.folders_var.get().split(";") if f.strip()])
        C.set("media.library", self.library_var.get().strip())
        if self.tmdb_var.get().strip() != C.env("TMDB_API_KEY"): C.set_env("TMDB_API_KEY", self.tmdb_var.get().strip())
        self.brain_label.configure(text="brain: " + brain.describe()); self.settings_msg.configure(text="Saved.")

    def _test_brain(self):
        self._save_settings(); self.settings_msg.configure(text="Testing…")
        def work():
            try:
                if C.get("brain.engine") == "ollama":
                    local_ai.ensure(on_status=lambda t: self.root.after(0, lambda: self.settings_msg.configure(text=t)))
                reply = "".join(v for k, v in brain.chat([{"role": "user", "content": "Say hello in five words."}]) if k == "text")
                msg = f"The brain answered: {reply.strip()[:200]}"
            except Exception as e: msg = f"Problem: {e}"
            self.root.after(0, lambda: (self.settings_msg.configure(text=msg), self.set_state("idle", "ready")))
        threading.Thread(target=work, daemon=True).start()

    # ---------------------------------------------------------------- Phone page
    def _phone_page(self, page):
        T.Label(page, "Phone", kind="title").pack(anchor="w")
        T.Label(page, f"Talk to {self.name} from your phone and have her do things on this PC.", kind="muted").pack(anchor="w", pady=(4, 10))
        cols = tk.Frame(page); cols.pack(fill="both", expand=True); self._bg(cols)
        left = T.Panel(cols, inner=True); left.pack(side="left", fill="both", expand=True)
        def row(label):
            r = tk.Frame(left); r.pack(fill="x", pady=5); self._bg(r, inner=True)
            T.Label(r, label, inner=True, width=16, anchor="w").pack(side="left"); return r
        r = row("Phone access")
        self.phone_on = tk.BooleanVar(value=bool(C.get("phone.enabled")))
        T.Toggle(r, self.phone_on, command=self._phone_toggle, inner=True).pack(side="left")
        r = row("Connect by")
        self._net_btns = {}
        for key, text in (("tailscale", "Tailscale (anywhere)"), ("wifi", "Home Wi-Fi")):
            b = T.Button(r, text, lambda k=key: self._phone_network(k), kind="tab"); b.pack(side="left", padx=(0, 6))
            b.set_active(C.get("phone.network") == key); self._net_btns[key] = b
        bar = tk.Frame(left); bar.pack(fill="x", pady=(8, 4)); self._bg(bar, inner=True)
        T.Button(bar, "Set up Tailscale address", self._phone_tailscale).pack(side="left")
        T.Button(bar, "New pairing code", self._phone_new_code, kind="danger").pack(side="left", padx=8)
        self.phone_msg = T.Label(left, "", kind="muted", inner=True, wraplength=470, justify="left"); self.phone_msg.pack(anchor="w", pady=(8, 0))
        T.Label(left, "How to connect:\n"
                      "1. Tailscale: install it on this PC and your phone (tailscale.com),\n   sign in to the same account on both, then press Set up.\n"
                      "2. Turn Phone access on.\n"
                      "3. Scan the code with your phone's camera, open the link in Chrome,\n   then menu > Add to Home screen > Install.\n\n"
                      "Home Wi-Fi works without Tailscale, but only at home, and the\n"
                      "phone's mic button needs the secure Tailscale address\n"
                      "(you can still use your keyboard's mic).", kind="small", inner=True, justify="left").pack(anchor="w", pady=(12, 0))
        right = T.Panel(cols, inner=True); right.pack(side="left", fill="y", padx=(12, 0))
        self.qr = tk.Canvas(right, width=260, height=260, highlightthickness=0, bg="#ffffff"); self.qr.pack()
        self.phone_addr = T.Label(right, "", kind="small", inner=True, wraplength=260, justify="center"); self.phone_addr.pack(pady=(8, 0))
        self.root.after(300, self._phone_refresh)

    def _phone_toggle(self):
        on = self.phone_on.get(); C.set("phone.enabled", on)
        threading.Thread(target=self._phone_apply, daemon=True).start()

    def _phone_apply(self):
        try:
            if C.get("phone.enabled"): phone_server.start()
            else: phone_server.stop()
            msg = ""
        except OSError as e: msg = f"Couldn't start phone access: {e}"
        self.root.after(0, lambda: self._phone_refresh(msg))

    def _phone_network(self, key):
        C.set("phone.network", key)
        for k, b in self._net_btns.items(): b.set_active(k == key)
        if C.get("phone.enabled"): threading.Thread(target=self._phone_apply, daemon=True).start()
        else: self._phone_refresh()

    def _phone_new_code(self):
        phone_server.token(new=True)
        self._phone_refresh("New code made. Phones paired before must scan this new code.")

    def _phone_tailscale(self):
        self.phone_msg.configure(text="Setting up the Tailscale address…")
        def work():
            ok, text = phone_server.tailscale_serve()
            self.root.after(0, lambda: self._phone_refresh(("Tailscale address ready. " if ok else "") + text[-300:]))
        threading.Thread(target=work, daemon=True).start()

    def _phone_refresh(self, msg=None):
        def work():
            link = phone_server.pairing_link() if C.get("phone.enabled") and phone_server.running() else None
            self.root.after(0, lambda: self._phone_show(link, msg))
        threading.Thread(target=work, daemon=True).start()

    def _phone_show(self, link, msg):
        c = self.qr; c.delete("all")
        if msg is not None: self.phone_msg.configure(text=msg)
        if not C.get("phone.enabled"):
            c.create_text(130, 130, text="Phone access\nis off", font=T.f(14), fill="#555", justify="center")
            self.phone_addr.configure(text=""); return
        if not link:
            c.create_text(130, 130, text="Set up Tailscale\nfirst, or choose\nHome Wi-Fi", font=T.f(12), fill="#555", justify="center")
            self.phone_addr.configure(text="No Tailscale address yet."); return
        try:
            import qrcode
            q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M); q.add_data(link); q.make(fit=True)
            m = q.get_matrix(); cell = 256 // len(m); off = (260 - cell * len(m)) // 2
            for y, line in enumerate(m):
                for x, dark in enumerate(line):
                    if dark: c.create_rectangle(off + x * cell, off + y * cell, off + (x + 1) * cell, off + (y + 1) * cell, fill="#000", outline="")
        except ImportError:
            c.create_text(130, 130, text="Run setup.bat to\nshow a QR code.\nOr type the address\nbelow on the phone.", font=T.f(11), fill="#555", justify="center")
        self.phone_addr.configure(text=link.split("#")[0] + "\nScan with your phone's camera")

    # ---------------------------------------------------------------- Theme page
    def _theme_page(self, page):
        T.Label(page, "Theme", kind="title").pack(anchor="w")
        T.Label(page, "Pick the frame colour, background colour and panel strength.", kind="muted").pack(anchor="w", pady=(4, 10))
        box = T.Panel(page, inner=True); box.pack(fill="x")
        saved = T.load_saved()
        self.hue_b = tk.DoubleVar(value=saved.get("border_hue", 0.38)); self.hue_bg = tk.DoubleVar(value=saved.get("bg_hue", 0.62))
        self.opac = tk.DoubleVar(value=saved.get("opacity", 1.0))
        for label, var, lo, hi in (("Frame colour", self.hue_b, 0, 1), ("Background colour", self.hue_bg, 0, 1), ("Panel strength", self.opac, 0, 1)):
            r = tk.Frame(box); r.pack(fill="x", pady=6); self._bg(r, inner=True)
            T.Label(r, label, inner=True, width=18, anchor="w").pack(side="left")
            T.HueSlider(r, var, command=self._apply_theme, rainbow=var is not self.opac, inner=True).pack(side="left")
        bar = tk.Frame(page); bar.pack(fill="x", pady=12); self._bg(bar)
        T.Button(bar, "Save colours", lambda: T.save(border_hue=self.hue_b.get(), bg_hue=self.hue_bg.get(), opacity=self.opac.get()),
                 kind="go").pack(side="left")
        T.Button(bar, "Reset colours", T.reset).pack(side="left", padx=8)

    def _apply_theme(self):
        T.set_border_hue(self.hue_b.get(), notify=False); T.set_background_hue(self.hue_bg.get(), self.opac.get())

    # ---------------------------------------------------------------- Log page
    def _log_page(self, page):
        top = tk.Frame(page); top.pack(fill="x"); self._bg(top)
        T.Label(top, "Log", kind="title").pack(side="left")
        T.Button(top, "Refresh", self._refresh_log).pack(side="right")
        T.Button(top, "Open logs folder", lambda: _open(C.path("logs"))).pack(side="right", padx=8)
        box = T.Panel(page, pad=0, inner=True); box.pack(fill="both", expand=True, pady=(10, 0))
        self.log_text = tk.Text(box, wrap="none", bd=0, padx=10, pady=8); T.style_text(self.log_text)
        self.log_text.configure(font=T.f(9)); self.log_text.pack(fill="both", expand=True)

    def _refresh_log(self):
        p = C.path("logs", "assistant.log"); text = "No log yet."
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="replace") as f: text = "".join(f.readlines()[-300:])
        self.log_text.configure(state="normal"); self.log_text.delete("1.0", "end"); self.log_text.insert("end", text)
        self.log_text.see("end"); self.log_text.configure(state="disabled")

    # ---------------------------------------------------------------- show / hide / quit
    def show(self): self.root.deiconify(); self.root.lift(); self.root.focus_force(); self.entry.focus_set(); self.visible = True
    def hide(self): self.root.withdraw(); self.visible = False
    def toggle(self): self.hide() if self.visible else self.show()
    def close_to_tray(self): self.hide() if self.tray else self.quit()
    def quit(self):
        try:
            if self.tray: self.tray.stop()
        except Exception: pass
        self.root.destroy()

def _open(path):
    import sys, subprocess
    if sys.platform == "win32": os.startfile(path)
    else: subprocess.Popen(["xdg-open", path])

def run():
    root = tk.Tk(); ChatWindow(root); root.mainloop()
