"""
library_page.py: the Library tab. Every movie, TV show and album she has found, with its cover, the proper title and the
details she looked up. Click a column to sort; type to search; pick one to see everything about it.
"Fix…" changes anything she got wrong (your word wins, now and in every sort); "Not this one…" looks it up again under the
name you give. Folders… picks where your videos and music are; she gathers in the background at her own speed.
"""
import os, tkinter as tk
from tkinter import ttk
import theme as T, skin, sheet
import config as C

KINDS = [("movie", "Movies"), ("show", "TV Shows"), ("album", "Music"), ("ask", "Needs you")]
COLUMNS = {"movie": [("year", "Year", 56), ("rating", "Rated", 62), ("genres", "Genres", 160), ("runtime", "Length", 72), ("series", "Series", 150)],
           "show": [("years", "Years", 96), ("seasons", "Seasons", 70), ("episodes", "Episodes", 78), ("genres", "Genres", 160), ("network", "Network", 110)],
           "album": [("artist", "Artist", 170), ("year", "Year", 56), ("tracks", "Songs", 62), ("genre", "Genre", 120)],
           "ask": [("what", "Kind", 80), ("why", "Why", 300)]}

class LibraryPage:
    def __init__(self, page, win):
        from tools import library as LB
        self.LB, self.page, self.win = LB, page, win
        self.kind, self.sort, self.desc, self.thumbs, self.big = "movie", "title", False, {}, None
        top = tk.Frame(page); top.pack(fill="x"); win._bg(top)
        self.kind_btns = {}
        for k, label in KINDS:
            b = T.Button(top, label, lambda k=k: self.show(k), kind="tab"); b.pack(side="left", padx=(0, 6)); self.kind_btns[k] = b
        T.Label(top, "Search:", kind="small").pack(side="left", padx=(12, 6))
        self.find = tk.Entry(top, width=28); T.style_text(self.find); self.find.pack(side="left")
        self.find.bind("<KeyRelease>", lambda e: self._soon())
        T.Button(top, "Look now", LB.now).pack(side="left", padx=(12, 0))
        T.Button(top, "Folders…", self._folders).pack(side="left", padx=(6, 0))
        self.cover_btn = T.Button(top, "", self._toggle_covers, kind="tab"); self.cover_btn.pack(side="left", padx=(6, 0))
        T.Button(top, "Naming…", lambda: sheet.naming(win)).pack(side="left", padx=(6, 0))
        self._paint_cover_btn()
        self.status = T.Label(page, "", kind="small", anchor="w", justify="left", wraplength=900); self.status.pack(fill="x", pady=(6, 6))
        split = tk.PanedWindow(page, orient="horizontal", sashwidth=8, bd=0, sashrelief="flat", opaqueresize=True); win._bg(split)
        split.pack(fill="both", expand=True)
        left = T.Panel(split, pad=0, inner=True); right = T.Panel(split, pad=10, inner=True)
        split.add(left, minsize=360, stretch="always"); split.add(right, minsize=260, stretch="never", width=330)
        self.tree = ttk.Treeview(left, style="Library.Treeview", selectmode="browse")
        sb = skin.scrollbar(left, self.tree.yview); self.tree.configure(yscrollcommand=sb.set)
        xs = ttk.Scrollbar(left, orient="horizontal", command=self.tree.xview); self.tree.configure(xscrollcommand=xs.set)
        sb.pack(side="right", fill="y"); xs.pack(side="bottom", fill="x"); self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._details())
        self.tree.bind("<Double-1>", lambda e: self._open_folder())
        # details
        self.cover = tk.Label(right, bd=0); self.cover.pack(anchor="n", pady=(0, 8))
        self.name = T.Label(right, "", kind="title", inner=True, wraplength=300, justify="left"); self.name.pack(anchor="w")
        self.info = tk.Text(right, wrap="word", bd=0, height=12, width=40, padx=2, pady=4); T.style_text(self.info)
        self.choice_box = tk.Frame(right, bg=T.PALETTE["panel2"])
        self.info.pack(fill="both", expand=True)
        btns = tk.Frame(right); btns.pack(fill="x", pady=(8, 0), before=self.info); btns.configure(bg=T.PALETTE["panel2"])
        T.Button(btns, "Fix…", self._fix).pack(side="left")
        T.Button(btns, "Not this one…", self._again).pack(side="left", padx=(6, 0))
        T.Button(btns, "Open folder", self._open_folder).pack(side="left", padx=(6, 0))
        T.Button(btns, "Listen & watch", self._listen).pack(side="left", padx=(6, 0))
        self._style(); T.on_change(self._style)
        LB.listeners.append(lambda: self.page.after(0, self._changed_soon))
        self.show("movie"); self._tick()

    def _style(self):
        s = ttk.Style(); P = T.PALETTE
        s.configure("Library.Treeview", background=P["panel2"], fieldbackground=P["panel2"], foreground=P["text"], rowheight=66,
                    font=T.f(10), borderwidth=0)
        s.configure("Library.Treeview.Heading", background=P["panel"], foreground=P["title"], font=T.f(10, "bold"), relief="flat")
        s.map("Library.Treeview", background=[("selected", P["button_hi"])], foreground=[("selected", "#ffffff")])
        self.tree.tag_configure("unknown", foreground=P["muted"]); self.tree.tag_configure("fixed", foreground=P["title"])

    # ---------------------------------------------------------------- the list
    def show(self, kind):
        self.kind = kind
        for k, b in self.kind_btns.items(): b.set_active(k == kind)
        cols = COLUMNS[kind]
        self.tree.configure(columns=[c for c, _, _ in cols])
        self.tree.heading("#0", text="Title" if kind != "album" else "Album", anchor="w", command=lambda: self._sort_by("title"))
        self.tree.column("#0", width=300, minwidth=240, stretch=True)
        self.name.configure(text=""); self.cover.configure(image=""); self.big = None          # nothing picked in this list yet
        self.info.configure(state="normal"); self.info.delete("1.0", "end"); self.info.configure(state="disabled")
        for c, label, w in cols:
            self.tree.heading(c, text=label, anchor="w", command=lambda c=c: self._sort_by(c)); self.tree.column(c, width=w, stretch=False, anchor="w")
        self.fill()

    def _sort_by(self, col):
        self.desc = not self.desc if self.sort == col else False
        self.sort = col; self.fill()

    def _changed_soon(self):
        """the catalog changed (a lookup finished): redraw at most every few seconds, and only while the tab is showing"""
        self._dirty = True
        if getattr(self, "_redraw", None): return
        def go():
            self._redraw = None
            if self.page.winfo_ismapped() and self._dirty: self._dirty = False; self.fill()
        self._redraw = self.page.after(4000, go)

    def _soon(self):
        if getattr(self, "_job", None): self.page.after_cancel(self._job)
        self._job = self.page.after(250, self.fill)

    def _values(self, it):
        v = it["view"]; k = it["kind"]
        if self.kind == "ask":
            ch = v.get("choices") or []
            return {"title": it["title"] + (f" ({it['year']})" if it["year"] else ""), "what": {"movie": "Movie", "show": "TV show", "album": "Album"}[k],
                    "why": f"could be {len(ch)} things: pick one" if ch else "couldn't find it: type the right title"}
        if k == "movie":
            return {"title": v.get("name") or it["title"], "year": v.get("year") or it["year"] or "", "rating": v.get("rating") or "",
                    "genres": ", ".join(v.get("genres") or []), "runtime": f"{v['runtime']} min" if v.get("runtime") else "",
                    "series": (f"{v['series']}" + (f" #{v['order']}" if v.get("order") else "")) if v.get("series") else ""}
        if k == "show":
            seasons = sorted({f.get("season") for f in it["files"] if f.get("season") is not None})
            return {"title": v.get("name") or it["title"], "years": v.get("years") or "", "seasons": len(seasons),
                    "episodes": len(it["files"]), "genres": ", ".join(v.get("genres") or []), "network": v.get("network") or ""}
        return {"title": v.get("album") or it["title"], "artist": v.get("artist") or "", "year": v.get("year") or it["year"] or "",
                "tracks": len(it["files"]), "genre": v.get("genre") or ""}

    def fill(self):
        self._job = None
        rows = (self.LB.needs_you() if self.kind == "ask" else self.LB.items(self.kind, self.find.get()))
        if self.kind == "ask" and self.find.get().strip():
            q = self.find.get().strip().lower(); rows = [r for r in rows if q in r["title"].lower()]
        vals = {r["id"]: self._values(r) for r in rows}
        key = lambda r: (str(vals[r["id"]].get(self.sort, "")).lower() if not isinstance(vals[r["id"]].get(self.sort), int)
                         else f"{vals[r['id']][self.sort]:08d}")
        rows.sort(key=key, reverse=self.desc)
        sel = self.tree.selection(); self.tree.delete(*self.tree.get_children())
        cols = [c for c, _, _ in COLUMNS[self.kind]]
        for r in rows:
            v = vals[r["id"]]
            title = v["title"] + ("   (looking…)" if r["status"] == "new" else "   (not found)" if r["status"] == "unknown" else "")
            img = self._thumb(r)
            self.tree.insert("", "end", iid=str(r["id"]), text="  " + title, values=[v.get(c, "") for c in cols],
                             tags=("unknown",) if r["status"] == "unknown" else ("fixed",) if r["fixed"] else (),
                             **({"image": img} if img else {}))
        keep = [s for s in sel if self.tree.exists(s)]
        if keep: self.tree.selection_set(keep)
        self._tick(once=True)

    def _thumb(self, r):
        """a small cover for the list (made once per cover)"""
        p = r.get("cover")
        if not C.get("library.grab_covers") or not p or not os.path.exists(p): return None
        k = (p, os.path.getmtime(p))
        if k in self.thumbs: return self.thumbs[k]
        try:
            from PIL import Image, ImageTk
            im = Image.open(p); im.thumbnail((42, 62)); img = ImageTk.PhotoImage(im)
        except Exception: return None
        self.thumbs[k] = img; return img

    def _tick(self, once=False):
        if not once:
            self.page.after(3000, self._tick)
            if not self.page.winfo_ismapped(): return                    # only while you're looking at the Library tab
        st = self.LB.status(); c = st["counts"]
        parts = [f"{c.get('movie', 0)} movies", f"{c.get('show', 0)} TV shows", f"{c.get('album', 0)} albums"]
        line = " · ".join(parts)
        if st["running"]: line += f"   ⟳ looking up {st['done']} of {st['todo']}" + (f": {st['doing']}" if st["doing"] else "")
        elif st["left"]: line += f"   · {st['left']} still to look up"
        if st.get("ask") or st["unknown"]: line += f"   · {st.get('ask', 0) + st['unknown']} need you"
        from tools import title_index as TI
        ts = TI.status()
        line += (f"   · getting her title list: {ts['step']} {ts['pct']:.0f}%" if ts["building"] else
                 "   · title list: ready" if ts["ready"] else "   · title list: not yet")
        fl = self.LB.folders()
        line += "   · folders: " + ("; ".join(fl) if fl else "none yet: press Folders…")
        if not C.get("library.gather", True): line += "   · gathering is off (Settings)"
        if line != getattr(self, "_line", None): self._line = line; self.status.configure(text=line)

    def _paint_cover_btn(self):
        on = bool(C.get("library.grab_covers"))
        self.cover_btn.configure(text="Cover art: on" if on else "Cover art: off"); self.cover_btn.set_active(on)

    def _toggle_covers(self):
        """off (the default): no covers are downloaded or put anywhere. on: each video and song gets its cover (in this list,
        and beside it with the same name, renamed with it)"""
        on = not C.get("library.grab_covers"); C.set("library.grab_covers", on); self._paint_cover_btn()
        if on:
            import threading
            def all_():
                n = 0
                for r in self.LB.items():
                    if r["status"] != "found": continue
                    if r["view"].get("cover_url") and not r.get("cover"): self.LB.get_cover(r["id"], r["view"]["cover_url"])
                    n += self.LB.place_covers(r["id"])
                self.page.after(0, lambda: self.status.configure(text=f"Put {n} cover picture(s) beside your videos and songs."))
            threading.Thread(target=all_, name="covers", daemon=True).start()

    # ---------------------------------------------------------------- one item
    def _current(self):
        sel = self.tree.selection()
        return self.LB.get(int(sel[0])) if sel else None

    def _details(self):
        it = self._current()
        if not it: return
        v = it["view"]
        self.name.configure(text=self._values(it)["title"])
        try:
            from PIL import Image, ImageTk
            if C.get("library.grab_covers") and it.get("cover") and os.path.exists(it["cover"]):
                im = Image.open(it["cover"]); im.thumbnail((200, 290)); self.big = ImageTk.PhotoImage(im); self.cover.configure(image=self.big)
            else: self.cover.configure(image=""); self.big = None
        except Exception: self.cover.configure(image="")
        lines = []
        add = lambda label, val: val and lines.append(f"{label}: {val}")
        if it["kind"] == "movie":
            add("Year", v.get("year") or it["year"]); add("Rated", v.get("rating")); add("Genres", ", ".join(v.get("genres") or []))
            add("Length", f"{v['runtime']} min" if v.get("runtime") else ""); add("Directed by", ", ".join(v.get("directors") or []))
            add("Starring", ", ".join(v.get("cast") or []))
            add("Series", (v.get("series") or "") + (f", movie {v['order']}" if v.get("order") else "") if v.get("series") else "")
            add("IMDb", v.get("imdb")); add("About", v.get("description"))
        elif it["kind"] == "show":
            add("Years", v.get("years")); add("Genres", ", ".join(v.get("genres") or [])); add("Network", v.get("network"))
            add("Rating", f"{v['rating']}/10" if v.get("rating") else ""); add("Status", v.get("status"))
            seasons = {}
            for f in it["files"]: seasons.setdefault(f.get("season"), []).extend(f.get("episodes") or [])
            add("You have", "; ".join(f"Season {s}: {len(e)} episodes" for s, e in sorted(seasons.items(), key=lambda x: x[0] or 0)))
            add("About", v.get("summary"))
        else:
            add("Artist", v.get("artist")); add("Year", v.get("year") or it["year"]); add("Genre", v.get("genre"))
            if v.get("tracks"): lines.append("Songs:\n" + "\n".join(f"  {n:02d}. {t}" for _, n, t in v["tracks"]))
        if v.get("how"): lines.append(f"How she knows: she {v['how']}")
        self._paint_choices(it)
        if it["fixed"]: lines.append("Your corrections: " + ", ".join(sorted(it["fixed"])))
        if it["status"] == "unknown": lines.append("She couldn't find this one online. Use Fix… to fill it in, or Not this one… to try another name.")
        lines.append("Files:\n" + "\n".join("  " + f["path"] for f in it["files"][:40]) + (f"\n  … {len(it['files']) - 40} more" if len(it["files"]) > 40 else ""))
        self.info.configure(state="normal"); self.info.delete("1.0", "end"); self.info.insert("1.0", "\n".join(lines)); self.info.configure(state="disabled")

    def _paint_choices(self, it):
        """her best guesses as buttons (Needs you): one click settles it for good"""
        for w in self.choice_box.winfo_children(): w.destroy()
        ch = it["view"].get("choices") or [] if it["status"] in ("ask", "unknown") else []
        if it["status"] not in ("ask", "unknown"): self.choice_box.pack_forget(); return
        self.choice_box.pack(fill="x", pady=(6, 0), before=self.info)
        from tools import title_index as TI
        T.Label(self.choice_box, "Which one is it?" if ch else "She couldn't find it.", kind="text", inner=True).pack(anchor="w")
        for c in ch:
            same = TI.norm(c["title"]) == TI.norm(it["title"])
            bits = ([] if same else [c["title"]]) + [str(c["year"] or "?")] + (["TV show"] if c["kind"] == "show" else []) + \
                   ([f"{c['runtime']} min"] if c.get("runtime") else []) + ([", ".join(c["genres"][:2])] if c.get("genres") else [])
            label = " · ".join(bits)
            T.Button(self.choice_box, label[:40] + ("…" if len(label) > 40 else ""), lambda c=c: self._pick(it, c["tconst"]),
                     kind="tab").pack(anchor="w", pady=(3, 0))
        T.Button(self.choice_box, "None of these: type it…" if ch else "Type the right title…", self._again).pack(anchor="w", pady=(6, 0))

    def _pick(self, it, tconst):
        import threading
        self.status.configure(text="Getting the details…")
        threading.Thread(target=lambda: (self.LB.choose(it["id"], tconst), self.page.after(0, lambda: (self.fill(), self._details()))),
                         daemon=True).start()

    def _fix(self):
        it = self._current()
        if not it: return
        v = it["view"]
        fields = ([("name", "Title"), ("year", "Year"), ("rating", "Rated (G, PG, PG-13, R)"), ("genres", "Genres (comma between)"),
                   ("series", "Series"), ("order", "Number in the series")] if it["kind"] == "movie" else
                  [("name", "Title"), ("genres", "Genres (comma between)")] if it["kind"] == "show" else
                  [("artist", "Artist"), ("album", "Album"), ("year", "Year"), ("genre", "Genre")])
        s = sheet.Sheet(self.win, "Fix: " + self._values(it)["title"], width=600)
        boxes = {}
        for k, label in fields:
            r = tk.Frame(s.body, bg=T.PALETTE["panel"]); r.pack(fill="x", pady=3)
            T.Label(r, label, kind="small", width=26, anchor="w").pack(side="left")
            e = tk.Entry(r, width=40); T.style_text(e); e.pack(side="left", fill="x", expand=True)
            cur = v.get(k) if k != "name" else (v.get("name") or it["title"])
            e.insert(0, ", ".join(cur) if isinstance(cur, list) else ("" if cur is None else str(cur))); boxes[k] = e
        def save():
            out = {}
            for k, e in boxes.items():
                val = e.get().strip()
                if k == "genres": val = [g.strip() for g in val.split(",") if g.strip()]
                elif k in ("year", "order"): val = int(val) if val.isdigit() else None
                elif k == "rating": val = val.upper()
                old = v.get(k) if k != "name" else (v.get("name") or it["title"])
                if val != old and not (val in ("", [], None) and old in ("", [], None)): out[k] = val
            s.close()
            if out: self.LB.fix(it["id"], **out); self.fill(); self._details()
        s.add_button("Save", save, kind="go"); s.add_button("Cancel", s.close)

    def _again(self):
        it = self._current()
        if not it: return
        def go(text):
            if not text: return
            import re, threading
            m = re.search(r"\(?\b((?:19|20)\d\d)\)?\s*$", text)
            title, year = (text[:m.start()].strip(), int(m.group(1))) if m else (text.strip(), None)
            self.status.configure(text=f"Looking up {title}…")
            threading.Thread(target=lambda: (self.LB.search_again(it["id"], title, year), self.page.after(0, lambda: (self.fill(), self._details()))),
                             daemon=True).start()
        sheet.ask_text(self.win, "What is it?", "Type its title (add the year if you know it, e.g. The Lion King 1994),\n"
                       "or paste its IMDb number or link (tt0110357), a Wikipedia link or a TVmaze link.", go,
                       initial=self._values(it)["title"], ok="Look it up")

    def _listen(self):
        """she can't tell from the name: watch the title card and credits, listen to the lyrics or dialogue"""
        it = self._current()
        if not it or not it["files"]: return
        from tools import identify as ID
        miss = ID.what_i_need()
        if miss and not (ID.can_hear() or ID.can_read()):
            sheet.info(self.win, "Listen & watch", f"For this she needs {miss} from the Downloads tab."); return
        import threading
        self.status.configure(text=f"Listening to and watching {os.path.basename(it['files'][0]['path'])}…")
        def work():
            d = self.LB._by_ear_and_eye(it)
            def done():
                if not d: sheet.info(self.win, "Listen & watch", "I still couldn't tell what it is. Use Fix… to name it."); return
                import json
                with self.LB._lock, self.LB._db() as con:
                    con.execute("UPDATE items SET status='found', data=? WHERE id=?", (json.dumps(dict(it["data"], **d)), it["id"]))
                if d.get("cover_url"): self.LB.get_cover(it["id"], d["cover_url"])
                self.fill(); self._details(); self.status.configure(text=f"Found it: I {d.get('how', 'looked it up')}.")
            self.page.after(0, done)
        threading.Thread(target=work, name="identify", daemon=True).start()

    def _open_folder(self):
        it = self._current()
        if it and it["files"]:
            p = os.path.dirname(it["files"][0]["path"])
            try:
                if os.name == "nt": os.startfile(p)
            except OSError: pass

    def _folders(self):
        have = list(self.LB.folders())
        s = sheet.Sheet(self.win, "Your library folders", width=640)
        T.Label(s.body, "Where your videos and music are. She looks through these (and every folder inside them).", kind="small",
                wraplength=580, justify="left").pack(anchor="w", pady=(0, 6))
        lb = tk.Listbox(s.body, height=6, bd=0, highlightthickness=0, bg=T.PALETTE["panel2"], fg=T.PALETTE["text"], font=T.f(10))
        lb.pack(fill="x")
        for f in have: lb.insert("end", f)
        def add():
            def got(d):
                if d and d not in have: have.append(d); lb.insert("end", d)
            sheet.choose_folder(self.win, "Add a library folder", got)
        def remove():
            for i in reversed(lb.curselection()): have.pop(i); lb.delete(i)
        def save():
            C.set("library.folders", have); s.close(); self.LB.now(); self._tick(once=True)
        T.Button(s.buttons, "Add folder…", add).pack(side="left"); T.Button(s.buttons, "Remove", remove, kind="danger").pack(side="left", padx=6)
        s.add_button("Save", save, kind="go"); s.add_button("Cancel", s.close)
