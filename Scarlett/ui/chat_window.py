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
import os, time, queue, logging, threading, tkinter as tk
import config as C, logs, assistant, commands, brain, local_ai, router, phone_server, updater, jobs, addons
import theme as T, extras, avatar as A, skin, context_menu, fit
import speed, clip, history

log = logs.get(__name__)

MIN_SIZE = (780, 560)            # the smallest the window goes: everything still fits

def _clock(when=None):
    """'11:09 AM' (no leading zero, on every system); an earlier day also gets its date: 'Dec 5, 11:09 AM'"""
    import time as _t
    t = _t.strftime("%I:%M %p", when or _t.localtime()).lstrip("0")
    if when and _t.strftime("%Y-%m-%d", when) != _t.strftime("%Y-%m-%d"): t = _t.strftime("%b %d, ", when).replace(" 0", " ") + t
    return t

class ChatWindow:
    def __init__(self, root):
        self.root, self.q, self.busy, self.visible = root, queue.Queue(), False, True
        self._last_answer = ""
        self.name = C.get("assistant_name", "Scarlett")
        T.load_saved(); T.init_fonts(root, C.get("ui.text_scale", 1.0))
        speed.start()                                              # she watches the PC to decide how hard to work
        try: clip.keep(root); clip.durable(root)                     # your copied text stays put, and copies from her outlive her
        except Exception: logging.getLogger("scarlett.window").exception("clipboard")
        try: context_menu.install(root)                                # right-click Cut / Copy / Paste / Select all everywhere
        except Exception: logging.getLogger("scarlett.window").exception("right-click menus")
        root.title(self.name); root.geometry("980x720"); root.minsize(*MIN_SIZE)   # no smaller than everything fits
        root.configure(bg=T.PALETTE["bg"]); T.on_change(lambda: root.configure(bg=T.PALETTE["bg"]))
        root.attributes("-topmost", bool(C.get("ui.always_on_top")))
        root.protocol("WM_DELETE_WINDOW", self.close_to_tray)
        self._icon()
        skin.install_wheel(root)                               # the mouse wheel scrolls whatever it's over

        outer = T.Panel(root, pad=14); outer.pack(fill="both", expand=True, padx=12, pady=12)
        head = tk.Frame(outer); head.pack(fill="x"); self._bg(head)
        T.Label(head, self.name, kind="title").pack(side="left")
        self.dot = T.Dot(head, 16); self.dot.pack(side="left", padx=(16, 6))
        self.status = T.Label(head, "starting…", kind="muted"); self.status.pack(side="left")
        self.brain_label = T.Label(head, "brain: " + brain.describe(), kind="muted"); self.brain_label.pack(side="right")

        tabs = tk.Frame(outer); tabs.pack(fill="x", pady=(12, 8)); self._bg(tabs)
        self.pages, self.tab_buttons = {}, {}
        body = tk.Frame(outer); body.pack(fill="both", expand=True); self._bg(body); self.body = body
        for name, build in (("Chat", self._chat_page), ("Review", self._review_page), ("Library", self._library_page), ("Downloads", self._downloads_page), ("Phone", self._phone_page), ("Log", self._log_page), ("Theme", self._theme_page), ("Settings", self._settings_page)):
            b = T.Button(tabs, name, lambda n=name: self.show_page(n), kind="tab"); b.pack(side="left", padx=(0, 8))
            self.tab_buttons[name] = b; page = tk.Frame(body); self._bg(page); build(page); self.pages[name] = page
        self.show_page("Chat")
        root.update_idletasks()                                    # a small window: rows wrap, text wraps, nothing runs off the edge
        fit.flow(outer, skip=(getattr(self, "acct_row", None), getattr(self, "voice_row", None)))
        fit.wraps(outer)

        phone_server.listeners.append(lambda q, a: self.q.put(("mirror", (q, a))))
        from tools import everyday
        everyday.listeners.append(lambda text: self.q.put(("call", (lambda: self._ring(text),))))
        everyday._start()                                          # reminders and timers that were set before
        import tools.look; tools.look.OPENERS.append(lambda: self.q.put(("call", (self.show, lambda: self.show_page("Look")))))
        jobs.listeners.append(lambda j: self.q.put(("job", j)))
        root.after(30, self._pump)
        threading.Thread(target=self._warm_up, name="start brain", daemon=True).start()
        if updater.due(): root.after(8000, lambda: self._check_updates(quiet=True))
        root.after(5000, self._zip_waiting)
        self.tray = extras.start_tray(lambda: root.after(0, self.show), lambda: root.after(0, self.hide), lambda: root.after(0, self.quit))
        extras.start_hotkey(lambda: root.after(0, self.toggle))
        last = history.last_session() if C.get("ui.reopen_last_chat", True) else None
        if last: self.open_chat(last, note="Picked up where we left off. (＋ New chat starts a fresh one; Past chats has the others.)")
        else: self.say("system", f"Hi {C.get('user_name', '')}! Type a question, or /help for commands.".replace("Hi !", "Hi!"))
        root.after(2500, self._resume_jobs)

    def _resume_jobs(self):
        """conversions that weren't finished when she last closed start again (finished files are kept, not redone)"""
        def go():
            try:
                from tools import convert
                started = convert.resume_pending()
            except Exception: log.exception("resuming conversions"); return
            if started:
                names = ", ".join(j.title for j in started[:3]) + (f" and {len(started) - 3} more" if len(started) > 3 else "")
                self.q.put(("call", (lambda: self.say("system", f"Carrying on with the conversions from last time: {names}. "
                                                                  "Files that were already finished are kept; the one that was "
                                                                  "half-done starts over."),)))
        threading.Thread(target=go, name="resume jobs", daemon=True).start()

    # ---------------------------------------------------------------- past conversations
    def new_chat(self):
        if self.busy: self.say("system", "She's still answering: press Stop first, then start a new chat."); return
        history.clear_session(); self._clear_chat()
        self.say("system", f"New chat. Hi {C.get('user_name', '')}!".replace("Hi !", "Hi!") + " (The last one is in Past chats.)")
        self._chat_title()

    def open_chat(self, sid, note=None):
        """show an old conversation and carry on from it: what you say next is added to it, and she remembers it"""
        if self.busy: self.say("system", "She's still answering: press Stop first, then open another chat."); return
        history.open_session(sid); self._clear_chat()
        import assistant as AS
        for at, role, content in history.messages(sid):
            stamp = _clock(time.strptime(at, "%Y-%m-%d %H:%M:%S")) if at else ""
            if role == "user": self.say("user", content, stamp=stamp)
            else:
                self.say("bot", "", stamp=stamp); self._append(AS.strip_think(content).strip() + "\n")
        if note: self.say("system", note)
        self._chat_title()

    def _clear_chat(self):
        c = self.chat; c.configure(state="normal"); c.delete("1.0", "end"); c.configure(state="disabled")
        self._job_blocks.clear(); self._job_done.clear()                    # running conversions show again at the end

    def _chat_title(self):
        s = next((x for x in history.sessions(80) if x["id"] == history.current()), None)
        self.chat_title.configure(text=(s["title"] or "(no title)") if s else "New chat")

    def past_chats(self):
        """a list of your conversations: open one to carry on, or delete it"""
        import sheet
        sh = sheet.Sheet(self, "Past chats", big=True); p, row = sh.body, sh.buttons
        T.Label(p, "Double-click one to carry on where you left off.", kind="small").pack(anchor="w", pady=(0, 8))
        srow = tk.Frame(p); srow.pack(fill="x", pady=(0, 8)); self._bg(srow)
        T.Label(srow, "Search:", kind="small").pack(side="left", padx=(0, 8))
        find = tk.Entry(srow); T.style_text(find); find.pack(side="left", fill="x", expand=True)
        box = tk.Frame(p); box.pack(fill="both", expand=True); self._bg(box)
        lb = tk.Listbox(box, activestyle="none", bd=0, highlightthickness=0, width=84, height=14,
                        bg=T.PALETTE["panel2"], fg=T.PALETTE["text"], selectbackground=T.PALETTE["button_hi"], font=T.f(10))
        sb = skin.scrollbar(box, lb.yview); lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); lb.pack(side="left", fill="both", expand=True)
        shown = []
        def fill(*_):
            q = find.get().strip().lower(); lb.delete(0, "end"); shown.clear()
            for s in history.sessions(200):
                if q and q not in s["title"].lower(): continue
                when = time.strftime("%b %d, %I:%M %p", time.strptime(s["last"], "%Y-%m-%d %H:%M:%S")).replace(" 0", " ")
                here = "  ◀ now" if s["id"] == history.current() else ""
                lb.insert("end", f"{when}  · {s['count']:>3} msgs ·  {s['title'] or '(no title)'}{here}"); shown.append(s["id"])
        def chosen():
            i = lb.curselection(); return shown[i[0]] if i else None
        def go(*_):
            sid = chosen()
            if sid: sh.close(); self.open_chat(sid, note="Carrying on from here.")
        def delete():
            sid = chosen()
            if not sid: return
            def yes():
                was = sid == history.current()
                history.delete_session(sid); fill()
                if was: self._clear_chat(); self.say("system", "That chat was deleted. This is a new one."); self._chat_title()
            sheet.confirm(self, "Delete this chat?", "Delete this conversation for good?", yes, yes="Delete", danger=True)
        sh.add_button("Close", sh.close); sh.add_button("Delete", delete, kind="danger"); sh.add_button("Open", go, kind="go")
        lb.bind("<Double-Button-1>", go); lb.bind("<Return>", go); find.bind("<KeyRelease>", fill)
        fill(); self.root.after(80, find.focus_set)

    # ---------------------------------------------------------------- helpers
    def _bg(self, w, inner=False):
        key = "panel2" if inner else "panel"; w.configure(bg=T.PALETTE[key]); T.on_change(lambda: w.configure(bg=T.PALETTE[key]))

    def _icon(self):
        """her face: the window's corner, the taskbar and Alt+Tab (ui/assets/icon.png, scarlett.ico on Windows)"""
        assets = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
        try:
            if os.name == "nt": self.root.iconbitmap(default=os.path.join(assets, "scarlett.ico"))
            img = tk.PhotoImage(file=os.path.join(assets, "icon.png"))
            self.root.iconphoto(True, img); self._icon_img = img
        except tk.TclError as e: log.info("window icon: %s", e)

    def show_page(self, name):
        if name == "Look" and "Look" not in self.pages:                  # Change her look: built the first time it's opened
            import look_page
            page = tk.Frame(self.body); self._bg(page); self.pages["Look"] = page; self.look_page = look_page.LookPage(page, self)
        for n, p in self.pages.items():
            p.pack_forget()
            if n in self.tab_buttons: self.tab_buttons[n].set_active(n == name or (name == "Look" and n == "Settings"))
        self.pages[name].pack(fill="both", expand=True)
        if name == "Log": self._refresh_log()
        if name == "Library" and getattr(self, "library", None) and getattr(self.library, "_dirty", False):
            self.library._dirty = False; self.library.fill()                    # what changed while you were away from the tab
        if name == "Chat": self.entry.focus_set()

    def _job_line(self):
        r"""each conversion shows in the conversation while it runs, updated in place every second:
             ⟳ Converting Holiday.mkv → mp4   (file 3 of 12)
               from F:\Videos\Movies\Holiday (2006)
               [██████████░░░░░░░░░░░░░░] 42% · 4.2× real time · about 2 min left · on the graphics card"""
        try:
            for j in jobs.recent(20):
                if j.kind == "download": continue
                if j.status in ("running", "waiting") or j.id in self._job_blocks: self._paint_job(j)
        except Exception: logging.getLogger("scarlett.window").debug("job block", exc_info=True)
        self.root.after(1000, self._job_line)

    def _job_text(self, j):
        import ntpath                                                                  # Windows paths, whatever runs this
        src = getattr(j, "src", None)
        name = ntpath.basename(src) if src else j.title
        if j.status == "done":
            dst = getattr(j, "dst", None) or (j.result if isinstance(j.result, str) else "")
            return (f"✓ Converted {j.title}   ({_clock()})\n   {j.message}\n" + (f"   in {ntpath.dirname(dst) or dst}\n" if dst else ""))
        if j.status in ("failed", "cancelled"):
            how = "stopped" if j.status == "cancelled" else "didn't work"
            return f"✗ {j.title}: {how}. {j.message}   ({_clock()})\n"
        if j.status == "waiting":
            ahead = [f"#{o.id} {o.title}" for o in jobs.recent(20) if o.status == "running" and o.kind != "download"]
            return f"⏸ Waiting to convert {j.title}" + (f": starts when {', '.join(ahead[:2])} finishes" if ahead else "") + "\n"
        n, total = getattr(j, "file_n", 1), getattr(j, "file_count", 1)
        to = ntpath.splitext(getattr(j, "dst", "") or "")[1].lstrip(".") or j.title.rsplit("→", 1)[-1].strip()
        pct = getattr(j, "file_pct", j.percent) if total > 1 else j.percent
        filled = int(round(24 * pct / 100))
        lines = [f"⟳ Converting {name} → {to}" + (f"   (file {n} of {total}, {j.percent:.0f}% of all)" if total > 1 else "")]
        if src: lines.append(f"   from {ntpath.dirname(src)}")
        lines.append(f"   [{'█' * filled}{'░' * (24 - filled)}] {j.progress_text()}")
        return "\n".join(lines) + "\n"

    def _paint_job(self, j):
        """write (or rewrite in place) a conversion's block in the conversation"""
        if j.id in self._job_done: return                                            # already says how it ended
        c, text = self.chat, self._job_text(j)
        start, end = f"job{j.id}a", f"job{j.id}b"
        c.configure(state="normal")
        if j.id not in self._job_blocks:
            if c.get("end-2c", "end-1c") != "\n": c.insert("end", "\n")
            c.mark_set(start, "end-1c"); c.mark_gravity(start, "left")
            c.insert("end", text, "jobblock")
            c.mark_set(end, "end-1c"); c.mark_gravity(end, "left")
            self._job_blocks[j.id] = text; c.see("end")
        elif self._job_blocks[j.id] != text:
            c.mark_gravity(end, "right")
            c.delete(start, end); c.insert(start, text, "jobblock")
            c.mark_gravity(end, "left")
            self._job_blocks[j.id] = text
        c.configure(state="disabled")
        if j.status not in ("running", "waiting"): self._job_blocks.pop(j.id, None); self._job_done.add(j.id)

    def _quiet_check(self):
        """a safety net: if her lips are moving but no sound is playing, they stop"""
        try:
            import voice
            if getattr(self.avatar, "talking", False) and not voice.playing():
                self._quiet_for = getattr(self, "_quiet_for", 0) + 1
                if self._quiet_for >= 3: self.avatar.speaking(False); self._quiet_for = 0
            else: self._quiet_for = 0
        except Exception: pass
        self.root.after(500, self._quiet_check)

    def set_state(self, state, text):
        self.dot.set(state); self.status.configure(text=text)
        if hasattr(self, "avatar"): self.avatar.set_state(state)

    # ---------------------------------------------------------------- Chat page
    def _chat_page(self, page):
        hot = C.get("ui.hotkey", "").replace("ctrl", "Ctrl").replace("alt", "Alt").replace("space", "Space").replace("shift", "Shift")
        T.Label(page, f"Enter send · Shift+Enter new line{' · ' + hot + ' show/hide' if hot else ''} · /help commands",
                kind="small", wraplength=900, justify="left", anchor="w").pack(side="bottom", anchor="w", pady=(6, 0), fill="x")   # packed first: never squeezed out
        row = tk.Frame(page); row.pack(side="bottom", fill="x", pady=(10, 0)); self._bg(row)
        self._job_blocks, self._job_done = {}, set()                               # conversions shown in the chat, live
        self.root.after(1500, self._job_line)
        self.root.after(800, self._quiet_check)
        top = tk.Frame(page); top.pack(side="top", fill="x", pady=(0, 8)); self._bg(top)      # which chat this is; others
        T.Button(top, "＋ New chat", self.new_chat).pack(side="left")
        T.Button(top, "Past chats", self.past_chats).pack(side="left", padx=(8, 0))
        self.chat_title = T.Label(top, "New chat", kind="muted", anchor="w"); self.chat_title.pack(side="left", padx=(14, 0))
        # the conversation and her panel side by side; drag the bar between them to give her more or less room
        self.split = tk.PanedWindow(page, orient="horizontal", sashwidth=10, bd=0, sashrelief="flat", opaqueresize=True, showhandle=False)
        self._bg(self.split); self.split.pack(fill="both", expand=True)
        box = T.Panel(self.split, pad=0, inner=True)
        self.avatar_box = T.Panel(self.split, pad=0, inner=True)
        self.avatar = A.AvatarView(self.avatar_box, width=230); self.avatar.pack(fill="both", expand=True)
        T.on_change(lambda: self.avatar.configure(bg=T.PALETTE["panel2"]))
        self.split.add(box, minsize=260, stretch="always")
        if C.get("avatar.show", True): self.split.add(self.avatar_box, minsize=150, stretch="always")
        self.split.bind("<ButtonRelease-1>", lambda e: self._remember_split(), add="+")
        self.split.bind("<Configure>", lambda e: self.root.after(40, self._place_split), add="+")
        self.chat = tk.Text(box, wrap="word", bd=0, padx=14, pady=10, state="disabled", cursor="arrow", height=10)
        sb = skin.scrollbar(box, self.chat.yview); self.chat.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.chat.pack(side="left", fill="both", expand=True)
        self._style_chat(); T.on_change(self._style_chat)

        self.entry = tk.Text(row, height=3, wrap="word", padx=10, pady=8, undo=True, maxundo=-1, autoseparators=True)
        T.style_text(self.entry, inner=False)
        T.on_change(lambda: T.style_text(self.entry, inner=False))
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", self._enter); self.entry.bind("<Shift-Return>", lambda e: None)
        btns = tk.Frame(row); btns.pack(side="right", padx=(10, 0), before=self.entry); self._bg(btns)   # the buttons keep their room
        self.send_btn = T.Button(btns, "Send", self.send, kind="go", width=5); self.send_btn.grid(row=0, column=0, sticky="we")
        self.stop_btn = T.Button(btns, "Stop", self.stop, kind="danger", width=5); self.stop_btn.grid(row=0, column=1, sticky="we", padx=(6, 0))
        self.stop_btn.set_enabled(False)
        self.mic_btn = T.Button(btns, "🎤", self._mic, width=5); self.mic_btn.grid(row=1, column=0, sticky="we", pady=(6, 0))
        self.clip_btn = T.Button(btns, "📎", self._attach, width=5); self.clip_btn.grid(row=1, column=1, sticky="we", pady=(6, 0), padx=(6, 0))
        self.attached = []                                            # pictures / documents going with the next message
        self.chips = tk.Frame(row.master); self._bg(self.chips)
        self.entry.bind("<Control-v>", self._paste, add="+")
        self.root.bind("<Escape>", self.stop)                          # Esc stops her
        assistant.on_interrupt(lambda: self.q.put(("call", (self._park_ask,))))   # your message: the plan waits, it isn't cancelled
        self.entry.menu_paste = self._paste                            # right-click Paste attaches a copied picture too
        self.chat.menu_extra = self._chat_menu
        import spell; spell.attach(self.entry, self.root)              # red underline under misspelled words; right-click to fix

    def _chat_menu(self, m, e):
        """extra right-click items on the conversation"""
        msg = context_menu.message_at(self.chat, e.x, e.y) if e is not None and hasattr(e, "x") else ""
        def copy(text):
            self.root.clipboard_clear(); self.root.clipboard_append(text); clip.set_text(text)
        m.add_command(label="Copy this message", state="normal" if msg else "disabled", command=lambda: copy(msg))
        m.add_command(label="Copy the whole chat", command=lambda: copy(self.chat.get("1.0", "end-1c").strip()))
        if msg:
            m.add_command(label="Reply quoting this", command=lambda: (self.entry.insert("end", "> " + msg.replace("\n", "\n> ") + "\n"),
                                                                       self.entry.focus_set()))

    # ---------------------------------------------------------------- attaching pictures and documents
    def _attach(self):
        import sheet
        def got(paths):
            for p in paths or []: self._add_attachment(os.path.normpath(p))
        sheet.choose_files(self, "Give her pictures or documents", got, multiple=True, ok="Attach",
                           patterns=("*.jpg", "*.jpeg", "*.png", "*.webp", "*.gif", "*.bmp", "*.heic", "*.pdf", "*.docx", "*.txt", "*.md", "*.csv"))

    def _paste(self, e=None):
        """Ctrl+V with a picture (or files) on the clipboard attaches it; text pastes as usual"""
        import attachments
        try: text = self.root.clipboard_get()
        except tk.TclError: text = ""
        if text and not os.path.isfile(text.strip().strip('"')): return None
        p = attachments.clipboard_picture()
        if p: self._add_attachment(p); return "break"
        if text and os.path.isfile(text.strip().strip('"')): self._add_attachment(text.strip().strip('"')); return "break"
        return None

    def _add_attachment(self, p):
        if p in self.attached or len(self.attached) >= 8: return
        self.attached.append(p); self._paint_chips()

    def _paint_chips(self):
        for w in self.chips.winfo_children(): w.destroy()
        if not self.attached: self.chips.pack_forget(); return
        self.chips.pack(side="bottom", fill="x", after=self.entry.master, pady=(6, 0))
        for p in self.attached:
            name = os.path.basename(p); name = name if len(name) < 28 else name[:25] + "…"
            T.Button(self.chips, f"📎 {name}  ×", lambda p=p: (self.attached.remove(p), self._paint_chips()), kind="tab").pack(side="left", padx=(0, 6))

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
        P.tag_configure("stamp", foreground=T.PALETTE["muted"], font=T.f(9))
        P.tag_configure("jobblock", foreground=T.PALETTE["border"], font=T.f(10), lmargin1=12, lmargin2=28, spacing1=2, spacing3=2)
        P.tag_configure("error", foreground=T.PALETTE["danger_hi"], lmargin1=12, lmargin2=12, spacing3=4)

    def say(self, who, text, stamp=None):
        """add a block to the conversation: who = user | bot | tool | system | error"""
        c = self.chat; c.configure(state="normal")
        stamp = stamp or _clock()
        if who == "user": c.insert("end", "YOU", "who_user"); c.insert("end", f"   {stamp}\n", "stamp")
        elif who == "bot": c.insert("end", f"{self.name.upper()}", "who_bot"); c.insert("end", f"   {stamp}\n", "stamp")
        elif who == "system" and text.startswith(("✓", "✗")): text = f"{text}   ({stamp})"
        c.insert("end", text + ("" if who == "bot" else "\n"), who); c.configure(state="disabled"); c.see("end")

    def _her_turn(self):
        """after a message you sent mid-answer, her next words start a new block with her name and the time"""
        if getattr(self, "_new_block", False):
            self._new_block = False; self.say("bot", "")

    def _append(self, text):
        if text.strip(): self._her_turn()
        c = self.chat; c.configure(state="normal"); c.insert("end", text, "bot"); c.configure(state="disabled"); c.see("end")

    def _enter(self, e):
        if e.state & 0x1: return None                    # Shift+Enter: a new line
        self.send(); return "break"

    def send(self):
        text = self.entry.get("1.0", "end").strip()
        if self.busy:                                                   # she's working: this goes to her straight away
            if not text: return
            if assistant.add_while_busy(text):
                self.entry.delete("1.0", "end")
                if self.chat.get("end-2c", "end-1c") != "\n": self._append(" …\n")             # her cut-off words end there
                self.say("user", text + "   (sent while she was working: she'll read it now)")
                self._new_block = True                                    # what she says next starts under her name again
                import voice; voice.stop()
                self.set_state("think", "reading your message…"); return
            return
        if self.attached and not text: text = "What's this?" if len(self.attached) == 1 else "What are these?"
        if not text: return
        self.entry.delete("1.0", "end")
        reply = commands.handle(text)
        if reply is commands.QUIT: self.quit(); return
        if reply is not None:
            self.say("user", text); self.say("system", reply); self.brain_label.configure(text="brain: " + brain.describe()); return
        files, self.attached = self.attached, []; self._paint_chips()
        self.say("user", text + "".join(f"\n📎 {os.path.basename(p)}" for p in files)); self.say("bot", ""); self.busy = True
        self._tool_used = self._failed = False
        self._stream = self._voice_stream() if C.get("voice.speak") else None     # she reads it out as she writes it
        self.stop_btn.set_enabled(True); self.set_state("think", "looking…" if files else "thinking…")   # Send stays on: add to it any time
        threading.Thread(target=self._work, args=(text, files), name="answer", daemon=True).start()

    def stop(self, e=None):
        if not self.busy and e is not None: return None
        brain.stop(); self.set_state("idle", "stopped")
        self._close_ask()
        import voice; voice.stop()

    # ---------------------------------------------------------------- reminders and timers going off
    def _ring(self, text):
        import phone_server
        phone_server.notice(text)
        self.say("bot", text + "\n"); self.avatar.set_state("wave"); self.show()
        try: self.root.bell()
        except tk.TclError: pass
        if C.get("voice.speak"): self._speak(text)
        import sheet
        sheet.info(self, "⏰ " + C.get("assistant_name", "Scarlett"), text)          # inside her window, which comes to the front
        try: self.root.attributes("-topmost", True); self.root.after(1500, lambda: self.root.attributes("-topmost", bool(C.get("ui.always_on_top"))))
        except tk.TclError: pass

    # ---------------------------------------------------------------- her voice and the mic (add-ons from Downloads)
    def _voice_hooks(self):
        import voice
        post = lambda *m: self.q.put(("call", m))
        def ended():
            if voice._current["stream"] is None:                    # not when a newer answer has already started talking
                self.avatar.speaking(False)
                if not self.busy and self.dot.state != "error": self.set_state("idle", "ready")
        return dict(on_start=lambda: post(lambda: self.set_state("speak", "speaking…")),
                    on_talk=lambda on: post(lambda: self.avatar.speaking(on)),          # her lips move only while sound plays
                    on_word=lambda: post(self.avatar.pulse), on_end=lambda: post(ended),
                    on_error=lambda msg: post(lambda: self.say("system", msg)))

    def _voice_stream(self):
        """a voice to feed this answer into as it streams; None (with a one-time note why) when she can't talk"""
        import voice
        missing = voice.why_not()
        if missing:
            if not getattr(self, "_told_no_voice", False):
                self._told_no_voice = True; self.say("system", missing + " (Or turn her voice off in Settings.)")
            return None
        return voice.Stream(**self._voice_hooks())

    def _speak(self, text):
        import voice
        if not text or not voice.ready(): return
        voice.say(text, **self._voice_hooks())

    def _mic(self):
        import ears
        if not ears.ready():
            self.say("system", "To talk to me on the PC, get \"Talk to her on the PC\" in the Downloads tab."); self.show_page("Downloads"); return
        if getattr(self, "_listening", False): ears.stop(); self.mic_btn.configure(text="…"); return
        self._listening = True; self.mic_btn.configure(text="■ Stop"); self.set_state("listen", "listening… (press ■ when you're done)")
        self.avatar.set_state("listen")
        post = lambda f: self.q.put(("call", (f,)))
        def heard(text):
            def f():
                self._listening = False; self.mic_btn.configure(text="🎤")
                if not text: self.set_state("idle", "I didn't hear anything"); return
                self.entry.delete("1.0", "end"); self.entry.insert("1.0", text); self.send()
            post(f)
        def failed(err):
            def f():
                self._listening = False; self.mic_btn.configure(text="🎤"); self.say("error", f"The mic didn't work: {err}")
                self.set_state("error", "mic problem")
            post(f)
        ears.listen(heard, failed)

    def _work(self, text, files=None):
        for kind, value in assistant.respond(text, confirm=self._confirm_from_worker, attachments=files):
            self.q.put((kind, value))
        self.q.put(("finished", None))

    def _pump(self):
        try:
            while True:
                kind, value = self.q.get_nowait()
                if kind == "text":
                    self._append(value); self.set_state("speak", "answering…")         # writing isn't talking: her lips stay still
                    if getattr(self, "_stream", None): self._stream.feed(value)
                elif kind == "tool":
                    self._her_turn()
                    self.say("tool", f"▸ using {value['name']} " + ", ".join(f"{k}={v}" for k, v in value["args"].items()))
                    self.set_state("think", f"using {value['name']}…"); self._tool_used = True; self.avatar.set_state("work")
                elif kind == "progress":
                    self._her_turn()
                    self.say("tool", "   " + value); self.set_state("think", value[:70])
                elif kind == "result":
                    if str(value.get("result", "")).startswith(("Error", "The user said no")): self._failed = True
                elif kind == "done": self._last_answer = value or ""
                elif kind == "error": self.say("error", "\n" + value); self.set_state("error", "problem — see the message"); self._failed = True
                elif kind == "status": self.set_state(*value)
                elif kind == "call":
                    for fn in value: fn()
                elif kind == "confirm": self._ask(*value)
                elif kind == "job":
                    j = value
                    if j.kind == "download" and "Downloads" in self.pages:
                        self._refresh_downloads()
                        if hasattr(self, "voice_row"): self._paint_voices()
                    if j.kind != "download" and (j.id in self._job_blocks or j.id in self._job_done):
                        self._paint_job(j)                                         # its block in the chat says how it ended
                        if j.status == "done" and not self.busy: self.avatar.set_state("happy")
                    elif j.status == "done": self.say("system", f"✓ Finished {j.title}: {j.message}"); self.avatar.set_state("happy") if not self.busy else None
                    elif j.status == "failed": self.say("system", f"✗ {j.title} didn't work: {j.message}")
                elif kind == "mirror" and not self.busy:
                    self.say("user", value[0] + "   (from your phone)"); self.say("bot", value[1] + "\n")
                elif kind == "finished":
                    self.busy = False; self.send_btn.set_enabled(True); self.stop_btn.set_enabled(False)
                    self._append("\n")
                    stream, self._stream = getattr(self, "_stream", None), None
                    if stream: stream.finish()                          # she finishes the last sentence; her lips stop when she does
                    else:                                               # (with a voice, she goes quiet and idle when it ends)
                        self.avatar.speaking(False)
                        if self.dot.state != "error": self.set_state("idle", "ready")
                    if getattr(self, "_tool_used", False) and not getattr(self, "_failed", False): self.avatar.set_state("happy")
        except queue.Empty: pass
        self.root.after(30, self._pump)

    # ---------------------------------------------------------------- "Allow this?" for dangerous skills
    def _confirm_from_worker(self, question):
        done, answer = threading.Event(), [False]
        self.q.put(("confirm", (question, answer, done))); done.wait(); return answer[0]

    def _library_page(self, page):
        import library_page
        self.library = library_page.LibraryPage(page, self)
        from tools import library; library.start()                       # gathers in the background, at her own speed
        library.notices.append(lambda text: self.q.put(("call", (lambda: self.say("system", text),))))

    def _review_page(self, page):
        import review_page
        self.review = review_page.ReviewPage(page, self)
        self.tab_buttons["Review"].configure(text="  Review")               # room for the ● that says a plan is waiting

    def _ask(self, question, answer, done):
        """"Allow this?" opens on the Review tab (not a pop-up): her plan, file by file, that you can change before saying yes"""
        def pick(yes):
            if done.is_set(): return
            answer[0] = yes; done.set(); self._open_ask = None
            if yes == "parked":                                       # you wrote to her instead: the plan stays, Do it still works
                self.review.park(self._run_parked); return
            self.tab_buttons["Review"].configure(text="  Review")
            self.avatar.set_state("think"); self.show_page("Chat")
        self._pick_ask = pick
        self._open_ask = lambda yes: self.review.cancel() if not yes else pick(True)
        self.review.ask(question, pick, router.asking())
        self.tab_buttons["Review"].configure(text="● Review")
        self.avatar.set_state("confirm"); self.show(); self.show_page("Review")
        self.say("system", "She has a plan for you to check: it's on the Review tab. Change anything you like, then press Do it.")
        try: self.root.bell()
        except tk.TclError: pass

    def _close_ask(self):
        """Stop while a plan waits: No"""
        pick = getattr(self, "_open_ask", None)
        if pick: pick(False)

    def _park_ask(self):
        """a message sent while a plan waits: she reads it, and the plan stays on the Review tab (Do it still works;
        a new plan from her replaces it)"""
        pick = getattr(self, "_pick_ask", None)
        if pick and getattr(self, "_open_ask", None): pick("parked")

    def _run_parked(self):
        """Do it on a plan that waited: carried out now, with the full report in the chat"""
        self.tab_buttons["Review"].configure(text="  Review"); self.show_page("Chat")
        self.say("system", "Doing the plan from the Review tab…"); self.avatar.set_state("work")
        def work():
            out = router.run_parked(lambda text: self.q.put(("progress", text)))
            history.add("assistant", out)
            self.q.put(("call", (lambda: (self.say("system", out), self.avatar.set_state("happy")),)))
        threading.Thread(target=work, name="plan", daemon=True).start()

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
            self.q.put(("finished", "quiet"))

    # ---------------------------------------------------------------- Downloads page
    def _downloads_page(self, page):
        top = tk.Frame(page); top.pack(fill="x"); self._bg(top)
        T.Label(top, "Downloads", kind="title").pack(side="left")
        T.Button(top, "Download all", self._download_all, kind="go").pack(side="right")
        T.Button(top, "Refresh", self._refresh_downloads).pack(side="right", padx=8)
        T.Label(page, "Everything that doesn't come with me: brains, a voice, fun skills and apps. Everything downloads in the "
                "background, one at a time, and you can keep chatting while it does. The brains are a few GB each.",
                kind="muted", wraplength=860, justify="left").pack(anchor="w", pady=(4, 8))
        self.dl_note = T.Label(page, "", kind="muted"); self.dl_note.pack(anchor="w")
        holder = T.Panel(page, pad=0, inner=True); holder.pack(fill="both", expand=True, pady=(6, 0))
        cv = tk.Canvas(holder, highlightthickness=0, bd=0); self._bg(cv, inner=True)
        sb = skin.scrollbar(holder, cv.yview); cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); cv.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(cv); self._bg(inner, inner=True); win = cv.create_window(0, 0, window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        skin.scroll_area(cv)
        self.dl_rows, self.dl_jobs, group = {}, {}, None
        for a in addons.CATALOG:
            if a.group != group:
                group = a.group; T.Label(inner, group, kind="title", inner=True).pack(anchor="w", padx=12, pady=(12, 4))
            r = tk.Frame(inner); r.pack(fill="x", padx=12, pady=4); self._bg(r, inner=True)
            r.grid_columnconfigure(0, weight=1)                  # the name, its description under it; state and button on the right
            T.Label(r, a.name, inner=True, anchor="w").grid(row=0, column=0, sticky="w")
            T.Label(r, f"{a.about}  ({a.size})" if a.size != "—" else a.about, kind="muted", inner=True, wraplength=520,
                    justify="left", anchor="w").grid(row=1, column=0, sticky="we", padx=(12, 0))
            state = T.Label(r, "", kind="muted", inner=True, width=13, anchor="e"); state.grid(row=0, column=1, rowspan=2, padx=8)
            btn = T.Button(r, "Download", lambda a=a: self._download(a), width=10); btn.grid(row=0, column=2, rowspan=2)
            self.dl_rows[a.id] = (state, btn)
        self.root.after(400, self._refresh_downloads)

    def _download(self, a):
        st = addons.status(a)
        if st == "installed":
            if a.kind in ("pack", "file"): addons.remove(a); self._refresh_downloads()
            return
        self.dl_jobs[a.id] = addons.submit(a); self._refresh_downloads()

    def _download_all(self):
        for j in addons.install_all():
            a = next((x for x in addons.CATALOG if j.title == f"Download {x.name}"), None)
            if a: self.dl_jobs[a.id] = j
        self._refresh_downloads()

    def _refresh_downloads(self):
        """status of every row; while something is downloading, this runs every second"""
        def work():
            states = {a.id: addons.status(a) for a in addons.CATALOG}
            self.root.after(0, lambda: self._paint_downloads(states))
        threading.Thread(target=work, name="downloads status", daemon=True).start()

    def _paint_downloads(self, states):
        busy, have = False, 0
        for a in addons.CATALOG:
            state, btn = self.dl_rows[a.id]; j = self.dl_jobs.get(a.id); st = states.get(a.id, "missing")
            if j and j.status in ("waiting", "running"):
                busy = True; btn.set_enabled(False); btn.configure(text="…")
                state.configure(text="waiting" if j.status == "waiting" else f"{j.percent:.0f}%" if j.percent else "working…")
                continue
            if j and j.status == "failed": state.configure(text="✗ didn't work"); btn.configure(text="Try again"); btn.set_enabled(True); continue
            if st == "installed":
                have += 1; state.configure(text="✓ installed" if a.kind != "pack" else "✓ on")
                btn.configure(text="Turn off" if a.kind == "pack" else "Remove" if a.kind == "file" else "✓")
                btn.set_enabled(a.kind in ("pack", "file"))
            else:
                state.configure(text={"needs Ollama": "needs Ollama", "unknown": "start Ollama to check"}.get(st, ""))
                btn.configure(text="Turn on" if a.kind == "pack" else "Download"); btn.set_enabled(True)
        fails = [j for j in self.dl_jobs.values() if j.status == "failed"]
        self.dl_note.configure(text=f"{have} of {len(addons.CATALOG)} ready." + (" Downloading…" if busy else "")
                               + (f"  Last problem: {fails[-1].title}: {fails[-1].message[:160]}" if fails else ""))
        if busy: self.root.after(1000, self._refresh_downloads)

    # ---------------------------------------------------------------- Settings page
    def _settings_page(self, page):
        T.Label(page, "Settings", kind="title").pack(anchor="w")
        holder = T.Panel(page, pad=0, inner=True); holder.pack(fill="both", expand=True, pady=(10, 0))   # scrolls: it's a long page
        self._settings_holder = holder
        cv = tk.Canvas(holder, highlightthickness=0, bd=0); self._bg(cv, inner=True)
        sb = skin.scrollbar(holder, cv.yview); cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); cv.pack(side="left", fill="both", expand=True)
        box = tk.Frame(cv); self._bg(box, inner=True); win = cv.create_window(0, 0, window=box, anchor="nw")
        box.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width)); skin.scroll_area(cv)
        def row(label):
            r = tk.Frame(box); r.pack(fill="x", pady=5, padx=12); self._bg(r, inner=True)
            T.Label(r, label, inner=True, width=20, anchor="w").pack(side="left"); return r
        r = row("Speed")                                   # always her call: she watches the PC and adjusts (core/speed.py)
        self.speed_lbl = T.Label(r, "", kind="muted", inner=True, wraplength=640, justify="left", anchor="w")
        self.speed_lbl.pack(side="left")
        def show_speed():
            try: self.speed_lbl.configure(text=f"She decides as she goes: {speed.why()}. Full speed when nothing else is busy, "
                                                "backs off for games, full-screen video and busy programs, and changes a "
                                                "running conversion on the spot.")
            except tk.TclError: return
            self.root.after(3000, show_speed)
        show_speed()
        r = row("Brain")
        self.engine_var = tk.StringVar(value=C.get("brain.engine"))
        for key, text in (("ollama", "On this PC"), ("llama", "llama-server"), ("openai", "OpenAI-compatible"),
                          ("anthropic", "Claude")):
            b = T.Button(r, text, lambda k=key: self._pick_engine(k), kind="tab"); b.pack(side="left", padx=(0, 6))
            b.set_active(key == self.engine_var.get()); setattr(self, f"_eng_{key}", b)
        r = row("Model")
        self.model_var = tk.StringVar(value=C.get("brain.model"))
        e = tk.Entry(r, textvariable=self.model_var, width=30); T.style_text(e); e.pack(side="left", padx=(0, 8))
        for m in ("qwen3:4b", "qwen3:8b", "qwen3:14b"):
            T.Button(r, m, lambda m=m: self.model_var.set(m), kind="tab").pack(side="left", padx=(0, 6))

        r = row("Claude account")
        self.acct_row = r; self._acct_btns = []
        self._paint_accounts()
        r = row("Claude model")
        self.cloud_var = tk.StringVar(value=C.get("brain.cloud_model") or "claude-sonnet-5-5"); self._cloud_btns = {}
        for m, label in (("claude-haiku-5-5", "Haiku"), ("claude-sonnet-5-5", "Sonnet"), ("claude-opus-5-5", "Opus")):
            b = T.Button(r, label, lambda m=m: self._pick_cloud(m), kind="tab"); b.pack(side="left", padx=(0, 6))
            b.set_active(m == self.cloud_var.get()); self._cloud_btns[m] = b
        r = row("")
        T.Label(r, "Optional: a Claude account makes her as smart as Claude, pictures included. Sign in opens the Claude Console "
                   "in your browser: log in to whichever account you like, make an API key (pay per use) and add it here. Keep as many "
                   "accounts as you want and click one to switch. (Anthropic doesn't let apps use a claude.ai Pro/Max login.) "
                   "Pick Claude under Brain to use it. Haiku is cheapest, Sonnet best value, Opus smartest. Your files stay on "
                   "this PC; what you say goes to Anthropic. Model: qwen3:8b is smarter than 4b, 14b smartest but slow.",
                kind="muted", inner=True, wraplength=640, justify="left").pack(side="left")
        r = row("Your name")
        self.user_var = tk.StringVar(value=C.get("user_name"))
        e = tk.Entry(r, textvariable=self.user_var, width=20); T.style_text(e); e.pack(side="left")
        r = row("Her name")
        self.her_name_var = tk.StringVar(value=C.get("assistant_name"))
        e = tk.Entry(r, textvariable=self.her_name_var, width=24); T.style_text(e); e.pack(side="left")
        r = row("Your files")
        self.all_var = tk.BooleanVar(value=(C.get("tools.access") or "everything") == "everything")
        T.Toggle(r, self.all_var, command=self._toggle_all, inner=True).pack(side="left")
        T.Label(r, " use all my drives and folders (not Windows' system folders)", kind="muted", inner=True).pack(side="left")
        r = row("Only these folders"); self.folders_row = r
        self.folders_var = tk.StringVar(value="; ".join(C.get("tools.allowed_folders", [])))
        e = tk.Entry(r, textvariable=self.folders_var, width=40); T.style_text(e); e.pack(side="left", padx=(0, 8))
        T.Button(r, "Add folder…", self._add_folder).pack(side="left")
        self._toggle_all(save=False)
        r = row("Media library")
        self.library_var = tk.StringVar(value=C.get("media.library"))
        e = tk.Entry(r, textvariable=self.library_var, width=40); T.style_text(e); e.pack(side="left", padx=(0, 8))

        r = row("Movie lookup key")
        self.tmdb_var = tk.StringVar(value=C.env("TMDB_API_KEY"))
        e = tk.Entry(r, textvariable=self.tmdb_var, width=40, show="•"); T.style_text(e); e.pack(side="left", padx=(0, 8))

        r = row("Always on top")
        self.top_var = tk.BooleanVar(value=bool(C.get("ui.always_on_top")))
        T.Toggle(r, self.top_var, command=lambda: (C.set("ui.always_on_top", self.top_var.get()),
                                                    self.root.attributes("-topmost", self.top_var.get())), inner=True).pack(side="left")
        r = row("✕ button")
        self.tray_var = tk.BooleanVar(value=bool(C.get("ui.close_to_tray")))
        T.Toggle(r, self.tray_var, command=lambda: C.set("ui.close_to_tray", self.tray_var.get()), inner=True).pack(side="left")
        T.Label(r, "  keep her running by the clock (off: ✕ closes her completely)", kind="muted", inner=True).pack(side="left")
        r = row(f"Show {self.name}")
        self.avatar_var = tk.BooleanVar(value=bool(C.get("avatar.show", True)))
        T.Toggle(r, self.avatar_var, command=self._toggle_avatar, inner=True).pack(side="left")
        self._view_btns = {}
        for key, text in (("auto", "Auto"), ("close", "Close-up"), ("full", "Full body")):
            b = T.Button(r, text, lambda k=key: self._pick_view(k), kind="tab"); b.pack(side="left", padx=(8 if key == "auto" else 0, 6))
            b.set_active((C.get("avatar.view") or "auto") == key); self._view_btns[key] = b
        T.Button(r, "Change her look…", self._open_creator, kind="go").pack(side="left", padx=(4, 0))
        r = row("Her voice")
        self.speak_var = tk.BooleanVar(value=bool(C.get("voice.speak")))
        T.Toggle(r, self.speak_var, command=self._toggle_speak, inner=True).pack(side="left")
        T.Label(r, " read answers out loud", kind="muted", inner=True).pack(side="left", padx=(0, 10))
        self.voice_row = r; self._voice_btns = {}
        self._paint_voices()
        r = row("Step-by-step thinking")
        self.think_var = tk.BooleanVar(value=bool(C.get("brain.thinking")))
        T.Toggle(r, self.think_var, command=lambda: C.set("brain.thinking", self.think_var.get()), inner=True).pack(side="left")
        T.Label(r, "  smarter, much slower (llama-server brains)", kind="muted", inner=True).pack(side="left")
        r = row("Updates")
        self.version_label = T.Label(r, f"version {updater.current_version()}", inner=True); self.version_label.pack(side="left", padx=(0, 10))
        T.Button(r, "Check now", self._check_updates).pack(side="left", padx=(0, 6))
        self.update_btn = T.Button(r, "Update now", self._install_update, kind="go"); self.update_btn.pack(side="left", padx=(0, 6))
        self.update_btn.set_enabled(bool(C.get("updates.available")))
        T.Button(r, "Install from zip…", self._install_zip).pack(side="left", padx=(0, 6))
        T.Button(r, "Undo last update", self._undo_update, kind="danger").pack(side="left", padx=(0, 10))
        self.auto_var = tk.BooleanVar(value=bool(C.get("updates.auto_check", True)))
        T.Toggle(r, self.auto_var, command=lambda: C.set("updates.auto_check", self.auto_var.get()), inner=True).pack(side="left")
        T.Label(r, " check daily", kind="muted", inner=True).pack(side="left")
        r = row("GitHub")
        self.gh_var = tk.StringVar(value=C.env("GITHUB_TOKEN"))
        e = tk.Entry(r, textvariable=self.gh_var, width=16, show="•"); T.style_text(e); e.pack(side="left", padx=(0, 8))
        self.publish_btn = T.Button(r, "Publish this version", self._publish, kind="go"); self.publish_btn.pack(side="left", padx=(0, 6))
        T.Button(r, "Check GitHub", self._github_status).pack(side="left")
        r = row("")
        T.Label(r, "Paste a GitHub token (github.com > Settings > Developer settings > Fine-grained tokens: only the AI-Assistant repo, "
                   "Contents: Read and write) and press Publish. It's kept on this PC only. Without a token, Git's own sign-in window is used.",
                kind="muted", inner=True, wraplength=640, justify="left").pack(side="left")
        bar = tk.Frame(page); bar.pack(fill="x", pady=12, side="bottom", before=self._settings_holder); self._bg(bar)   # always in view
        T.Button(bar, "Save", self._save_settings, kind="go").pack(side="left")
        T.Button(bar, "Test the brain", self._test_brain).pack(side="left", padx=8)
        T.Button(bar, "Open settings file", lambda: _open(C.SETTINGS_FILE)).pack(side="left")
        self.settings_msg = T.Label(page, "", kind="muted", wraplength=860, justify="left"); self.settings_msg.pack(anchor="w")

    def _paint_accounts(self):
        import accounts
        for w in self._acct_btns: w.destroy()
        self._acct_btns = []; cur = accounts.active()
        for a in accounts.all():
            b = T.Button(self.acct_row, a["name"], lambda n=a["name"]: self._use_account(n), kind="tab"); b.pack(side="left", padx=(0, 6))
            b.set_active(bool(cur) and a["name"] == cur["name"]); self._acct_btns.append(b)
        for label, fn, kind in (("Add account…", self._add_account, "go"), ("Sign in to Claude", self._sign_in, None),
                                ("Remove", self._remove_account, "danger")):
            if label == "Remove" and not cur: continue
            b = T.Button(self.acct_row, label, fn, **({"kind": kind} if kind else {})); b.pack(side="left", padx=(0, 6)); self._acct_btns.append(b)

    def _use_account(self, name):
        import accounts
        accounts.use(name); self._paint_accounts()
        self.settings_msg.configure(text=f"Using the Claude account \"{name}\"." + ("" if self.engine_var.get() == "anthropic" else " Pick Claude under Brain to use it."))

    def _sign_in(self):
        import accounts
        accounts.sign_in()
        self.settings_msg.configure(text="The Claude Console is open in your browser. Log in to the account you want, press Create Key, "
                                         "copy it, then come back and press Add account….")

    def _remove_account(self):
        import accounts
        cur = accounts.active()
        if not cur: return
        import sheet
        def yes(): accounts.remove(cur["name"]); self._paint_accounts(); self.settings_msg.configure(text=f"Removed {cur['name']}.")
        sheet.confirm(self, "Remove account", f"Remove the Claude account \"{cur['name']}\" from Scarlett?\n"
                      "(Its key is deleted from this PC only; your Claude account itself isn't touched.)", yes, yes="Remove", danger=True)

    def _add_account(self):
        import accounts
        import sheet
        sh = sheet.Sheet(self, "Add a Claude account", width=620); win = sh.body
        T.Label(win, "1. Press Sign in, log in to the Claude account you want, and press Create Key.\n"
                     "2. Copy the key (it starts with sk-ant-) and paste it below.\n3. Give it a name you'll recognise.",
                kind="muted", justify="left").pack(anchor="w")
        f = tk.Frame(win); f.pack(fill="x", pady=10); self._bg(f)
        name_var, key_var = tk.StringVar(value="Personal" if not accounts.all() else ""), tk.StringVar()
        for label, var, show in (("Name", name_var, ""), ("API key", key_var, "•")):
            r = tk.Frame(f); r.pack(fill="x", pady=4); self._bg(r)
            T.Label(r, label, width=10, anchor="w").pack(side="left")
            e = tk.Entry(r, textvariable=var, width=46, show=show); T.style_text(e); e.pack(side="left")
        msg = T.Label(win, "", kind="muted", wraplength=560, justify="left"); msg.pack(anchor="w")
        bar = sh.buttons
        def save():
            msg.configure(text="Checking the key with Claude…")
            def work():
                try: n = accounts.add(name_var.get(), key_var.get()); err = None
                except accounts.AccountError as e: n, err = None, str(e)
                def done():
                    if err: msg.configure(text=err); return
                    sh.close(); self._paint_accounts()
                    self.settings_msg.configure(text=f"Added and switched to \"{n}\"." + ("" if self.engine_var.get() == "anthropic"
                                                                                       else " Pick Claude under Brain to use it."))
                self.root.after(0, done)
            threading.Thread(target=work, name="check key", daemon=True).start()
        T.Button(bar, "Sign in to Claude", self._sign_in).pack(side="left")
        sh.add_button("Check & save", save, kind="go"); sh.add_button("Cancel", sh.close)

    def _pick_cloud(self, m):
        self.cloud_var.set(m); C.set("brain.cloud_model", m)
        for k, b in self._cloud_btns.items(): b.set_active(k == m)

    def _toggle_all(self, save=True):
        on = self.all_var.get()
        if save: C.set("tools.access", "everything" if on else "listed")
        for w in self.folders_row.winfo_children():
            try: w.configure(state="disabled" if on else "normal")
            except tk.TclError: pass
            if hasattr(w, "set_enabled"): w.set_enabled(not on)

    def _add_folder(self):
        import sheet
        def got(d):
            if not d: return
            have = [f.strip() for f in self.folders_var.get().split(";") if f.strip()]
            if os.path.normpath(d) not in have: have.append(os.path.normpath(d))
            self.folders_var.set("; ".join(have))
        sheet.choose_folder(self, "Pick a folder Scarlett may look in and tidy", got)

    def _open_creator(self):
        """Change her look: a page of this window (Settings > Change her look…)"""
        self.show_page("Look")

    def _toggle_speak(self):
        import voice
        on = self.speak_var.get(); C.set("voice.speak", on)
        if on and not voice.ready():
            self.settings_msg.configure(text="To hear her, get \"Her voice on the PC\" and a voice in the Downloads tab.")
        elif on: self._speak(f"Hi {C.get('user_name', '')}, this is my voice.")

    def _paint_voices(self):
        import addons
        for b in self._voice_btns.values(): b.destroy()
        self._voice_btns = {}
        for name in addons.voices():
            label = name.split("-")[1].replace("_", " ").title() if "-" in name else name
            b = T.Button(self.voice_row, label, lambda n=name: self._pick_voice(n), kind="tab"); b.pack(side="left", padx=(0, 6))
            b.set_active((C.get("voice.name") or "") == name); self._voice_btns[name] = b
        if not self._voice_btns: T_ = T.Label(self.voice_row, "(no voices yet: Downloads tab)", kind="muted", inner=True); T_.pack(side="left"); self._voice_btns["_"] = T_

    def _pick_voice(self, name):
        C.set("voice.name", name)
        for k, b in self._voice_btns.items():
            if hasattr(b, "set_active"): b.set_active(k == name)
        self._speak("Hi, this is how I sound now.")

    def _pick_view(self, key):
        C.set("avatar.view", key)
        for k, b in self._view_btns.items(): b.set_active(k == key)

    def _toggle_avatar(self):
        on = self.avatar_var.get(); C.set("avatar.show", on)
        if on and str(self.avatar_box) not in [str(p) for p in self.split.panes()]:
            self.split.add(self.avatar_box, minsize=150, stretch="always"); self._split_w = 0; self.root.after(50, self._place_split)
        elif not on: self.split.forget(self.avatar_box)

    def _place_split(self):
        """her share of the width (ui.avatar_share, 40% to start) kept as the window grows or shrinks"""
        w = self.split.winfo_width()
        if w < 50 or w == getattr(self, "_split_w", 0) or len(self.split.panes()) < 2: return
        self._split_w = w
        share = float(C.get("ui.avatar_share", 0.4) or 0.4)
        x = int(w * (1 - share))
        x = max(260, min(x, w - 150))                     # the conversation and she both keep a usable width
        try:
            self.split.sash_place(0, x, 1)
            if abs(self.split.sash_coord(0)[0] - x) > 6:          # not laid out yet: try again in a moment
                self._split_w = 0; self.root.after(120, self._place_split)
        except tk.TclError: pass

    def _remember_split(self):
        if len(self.split.panes()) < 2: return
        try: x = self.split.sash_coord(0)[0]
        except tk.TclError: return
        w = max(1, self.split.winfo_width()); C.set("ui.avatar_share", round(min(0.75, max(0.12, 1 - x / w)), 3))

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
                elif not quiet:
                    self.settings_msg.configure(text=updater.words(info))
                    if info.get("ahead"): self.say("system", updater.words(info))
            self.root.after(0, show)
        threading.Thread(target=work, name="update check", daemon=True).start()

    def _publish(self):
        """publish this copy to GitHub (in the background), so updates, the phone and other PCs get it"""
        import publisher
        if self.gh_var.get().strip() != C.env("GITHUB_TOKEN"): C.set_env("GITHUB_TOKEN", self.gh_var.get().strip())
        self.publish_btn.set_enabled(False); self.settings_msg.configure(text="Publishing to GitHub…")
        def work():
            try: msg = publisher.publish(say=lambda t: self.q.put(("call", (lambda: self.settings_msg.configure(text=t),))))
            except publisher.PublishError as e: msg = f"Publishing didn't work: {e}"
            except Exception as e: log.exception("publish"); msg = f"Publishing didn't work: {e}"
            def done(): self.publish_btn.set_enabled(True); self.settings_msg.configure(text=msg[:300]); self.say("system", msg)
            self.q.put(("call", (done,)))
        threading.Thread(target=work, name="publish", daemon=True).start()

    def _github_status(self):
        import publisher
        def work():
            msg = publisher.status(); self.q.put(("call", (lambda: (self.say("system", msg), self.settings_msg.configure(text=msg.splitlines()[-1][:200])),)))
        threading.Thread(target=work, name="github status", daemon=True).start()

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

    def _install_zip(self, path=None):
        """update from a Scarlett-x.y.z.zip on this PC: pick it (the newest in Downloads is suggested), unzip, replace, restart"""
        if self.busy: return
        if path is None:
            import sheet
            found = updater.find_zip()
            def got(p):
                if p: self._install_zip(p)
            sheet.choose_files(self, "Pick the Scarlett zip to install", got, patterns=("*.zip",), ok="Install",
                               start=os.path.dirname(found[0]) if found else os.path.expanduser("~/Downloads"))
            return
        self.settings_msg.configure(text="Updating from the zip…"); self.set_state("think", "updating…")
        def work():
            try: msg = updater.install_zip(path, say=lambda t: self.q.put(("status", ("think", t))))
            except updater.UpdateError as e: msg = f"The update didn't happen: {e}"
            def done():
                self.settings_msg.configure(text=msg[:200]); self.say("system", msg); self.set_state("idle", "ready")
                if msg.endswith("Restart me to use it."):
                    self.say("system", "Restarting in 3 seconds…"); self.root.after(3000, updater.restart)
            self.root.after(0, done)
        threading.Thread(target=work, name="update", daemon=True).start()

    def _zip_waiting(self):
        """at start-up: a newer Scarlett zip sitting in Downloads? Say so (once per version)"""
        def work():
            try: found = updater.find_zip()
            except Exception: found = None
            if not found or C.get("updates.zip_seen") == found[1]: return
            C.set("updates.zip_seen", found[1])
            self.q.put(("call", (lambda: self.say("system", f"There's a newer version of me in {found[0]} (version {found[1]}). "
                                                  "Say \"update from the zip\", or Settings > Updates > Install from zip…"),)))
        threading.Thread(target=work, name="zip check", daemon=True).start()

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
        her = " ".join(self.her_name_var.get().split())
        if her and her != C.get("assistant_name"):
            C.set("assistant_name", her); self.name = her; self.root.title(her)
        C.set("tools.allowed_folders", [f.strip() for f in self.folders_var.get().split(";") if f.strip()])
        C.set("media.library", self.library_var.get().strip())
        if self.tmdb_var.get().strip() != C.env("TMDB_API_KEY"): C.set_env("TMDB_API_KEY", self.tmdb_var.get().strip())
        if self.gh_var.get().strip() != C.env("GITHUB_TOKEN"): C.set_env("GITHUB_TOKEN", self.gh_var.get().strip())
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
        holder = tk.Frame(page); holder.pack(fill="both", expand=True); self._bg(holder)          # scrolls when the window is small
        cv = tk.Canvas(holder, highlightthickness=0, bd=0); self._bg(cv)
        sb = skin.scrollbar(holder, cv.yview); cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); cv.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(cv); self._bg(inner); win = cv.create_window(0, 0, window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width)); skin.scroll_area(cv)
        page = inner
        T.Label(page, f"Talk to {self.name} from your phone and have her do things on this PC.", kind="muted",
                wraplength=900, justify="left").pack(anchor="w", pady=(4, 10))
        cols = tk.Frame(page); cols.pack(fill="both", expand=True); self._bg(cols)
        right = T.Panel(cols, inner=True)
        left = T.Panel(cols, inner=True)
        def place(e=None):                                     # side by side when there's room, the code underneath when there isn't
            wide = cols.winfo_width() > 820
            if getattr(cols, "_wide", None) == wide: return
            cols._wide = wide; right.pack_forget(); left.pack_forget()
            if wide: right.pack(side="right", fill="y", padx=(12, 0)); left.pack(side="left", fill="both", expand=True)
            else: left.pack(side="top", fill="x"); right.pack(side="top", anchor="w", pady=(12, 0))
        cols.bind("<Configure>", place, add="+"); place()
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
                      "1. Tailscale: install it on this PC and your phone (tailscale.com), sign in to the same account on both, "
                      "then press Set up.\n"
                      "2. Turn Phone access on.\n"
                      "3. Scan the code with your phone's camera, open the link in Chrome, then menu > Add to Home screen > Install.\n\n"
                      "Home Wi-Fi works without Tailscale, but only at home, and the phone's mic button needs the secure Tailscale "
                      "address (you can still use your keyboard's mic).", kind="small", inner=True, justify="left",
                wraplength=520, anchor="w").pack(anchor="w", pady=(12, 0), fill="x")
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
            c.create_text(130, 130, text="Get \"Phone pairing QR code\"\nin the Downloads tab.\nOr type the address\nbelow on the phone.", font=T.f(11), fill="#555", justify="center")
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
    def show(self):
        try: clip.keep(self.root)
        except Exception: pass
        self.root.deiconify(); self.root.lift(); self.root.focus_force(); self.entry.focus_set(); self.visible = True

    def _present(self, win, grab=False):
        """put a pop-up where it can be seen and answered: her window is brought back first (minimized, hidden in the tray or
        not), the pop-up goes in the middle of it, and never off the screen. Restoring her window later brings it back too."""
        try:
            if self.root.state() in ("iconic", "withdrawn") or not self.visible: self.show()
            self.root.update_idletasks(); win.update_idletasks()
            r, sw, sh = self.root, win.winfo_screenwidth(), win.winfo_screenheight()
            w, h = win.winfo_reqwidth(), win.winfo_reqheight()
            x = r.winfo_rootx() + (r.winfo_width() - w) // 2; y = r.winfo_rooty() + (r.winfo_height() - h) // 3
            if not (0 <= x <= sw - 50 and 0 <= y <= sh - 50) or r.winfo_width() < 50:   # a minimized window sits at -32000
                x, y = (sw - w) // 2, (sh - h) // 3
            win.geometry(f"+{max(0, min(x, sw - w))}+{max(0, min(y, sh - h))}")
            win.deiconify(); win.lift(); win.attributes("-topmost", True)
            win.after(800, lambda: win.winfo_exists() and win.attributes("-topmost", False))
            if grab: win.grab_set()
            win.focus_force()
            def back(_=None):                                                     # her window restored: the pop-up comes too
                if win.winfo_exists(): win.deiconify(); win.lift(); win.focus_force()
            self.root.bind("<Map>", back, add="+")                               # (does nothing once the pop-up has gone)
        except tk.TclError as e:
            log.warning("couldn't place a pop-up: %s", e)


    def hide(self): self.root.withdraw(); self.visible = False
    def toggle(self): self.hide() if self.visible else self.show()
    def close_to_tray(self):
        """✕: quit (unless Settings say to keep her by the clock and the tray icon is there to bring her back)"""
        if self.tray and C.get("ui.close_to_tray"): self.hide()
        else: self.quit()
    def quit(self):
        """close everything: tray icon, phone access, voice, the window; then make sure nothing is left running"""
        log.info("quitting")
        jobs.shutdown()                                            # unfinished conversions are kept for next time
        for step in (lambda: self.tray and self.tray.stop(), phone_server.stop, lambda: __import__("voice").stop()):
            try: step()
            except Exception: pass
        try: self.root.destroy()
        except tk.TclError: pass

def _open(path):
    import sys, subprocess
    if sys.platform == "win32": os.startfile(path)
    else: subprocess.Popen(["xdg-open", path])

def run():
    import instance
    root = tk.Tk(); w = ChatWindow(root)
    log = logging.getLogger("scarlett.window")
    root.report_callback_exception = lambda *exc: log.error("window error", exc_info=exc)   # errors go to the log, not nowhere
    def heartbeat():
        instance.beat[0] = time.time()
        if instance.show_wanted.is_set(): instance.show_wanted.clear(); w.show()
        if instance.quit_wanted.is_set(): w.quit(); return
        root.after(1000, heartbeat)
    heartbeat(); instance.watchdog()
    try: root.mainloop()
    finally:
        T.release_fonts(); logging.shutdown()
        os._exit(0)                                     # nothing may keep running in the background after she's closed
