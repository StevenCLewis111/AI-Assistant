"""
router.py: the assistant's skills. Every file in tools/ adds its skills with @tool, and the brain picks which one to use.

    from router import threading, tool

    @tool("open_website", "Open a website in the browser.", {"url": "The address, e.g. https://example.com"})
    def open_website(url): ...                 # returns text the brain reads back

    @tool("delete_file", "...", {...}, dangerous=True)   # asks you first (Yes / No) before it runs

Parameters are {name: description} (all text, all required) or a full JSON schema for anything fancier.

    @tool("organize_folder", "...", {...}, dangerous=True, explain=preview)
        preview(**args) -> the "Allow this?" text (e.g. the plan of every move). It may raise Skip("nothing to do") to
        answer without asking.
"""
import os, re, json, time, threading, urllib.error, inspect, importlib, pkgutil, traceback
import config as C, logs

log = logs.get(__name__)
TOOLS = {}
FAILED = []                           # tools/*.py files that didn't load (the self-test after an update checks this)

class Skip(Exception):
    """raised by a skill's explain() when there's nothing to ask about; the message goes back to the brain"""

def tool(name, description, params=None, dangerous=False, explain=None, addon=None):
    """addon="fun-weather": the skill only exists for the brain once that add-on is downloaded / turned on (Downloads tab)"""
    def wrap(fn):
        if isinstance(params, dict) and params.get("type") == "object": schema = params
        else:
            props = {k: {"type": "string", "description": v} for k, v in (params or {}).items()}
            optional = {p.name for p in inspect.signature(fn).parameters.values() if p.default is not inspect.Parameter.empty}
            schema = {"type": "object", "properties": props, "required": [k for k in props if k not in optional]}
        TOOLS[name] = dict(name=name, description=description, schema=schema, fn=fn, dangerous=dangerous, explain=explain, addon=addon)
        return fn
    return wrap

def load_all():
    """import every module in tools/ (each one registers its skills); a broken file is logged and skipped"""
    import tools
    for m in pkgutil.iter_modules(tools.__path__):
        try: importlib.import_module(f"tools.{m.name}")
        except Exception:
            FAILED.append(m.name); log.error("couldn't load tools/%s.py:\n%s", m.name, traceback.format_exc())
    log.info("skills loaded: %s", ", ".join(sorted(TOOLS)))
    return TOOLS

def available(t):
    """is this skill switched on? (skills from a skill pack need the pack; the rest always are)"""
    a = t.get("addon")
    if not a: return True
    import addons
    for one in ([a] if isinstance(a, str) else a):                    # a list: any one of them will do
        item = addons.BY_ID.get(one)
        if item and addons.status(item) == "installed": return True
    return False

def schemas():
    """the skills in the shape the brain expects (OpenAI tools); skills from add-ons that aren't there are left out"""
    return [{"type": "function", "function": {"name": t["name"], "description": t["description"] + (" (Asks the user first.)" if t["dangerous"] else ""),
                                              "parameters": t["schema"]}} for t in TOOLS.values() if available(t)]

PATHLIKE = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\|/|~[\\/]?)")
SYSTEM = re.compile(r"^[A-Za-z]:[\\/](?:windows|program files|program files \(x86\)|programdata)(?:[\\/]|$)", re.I)

def _outside(args):
    """the first path in a skill's arguments that's outside her allowed folders, or None"""
    from tools.safe_paths import resolve, NotAllowed
    for v in args.values():
        if isinstance(v, str) and PATHLIKE.match(v.strip().strip('"')):
            try: resolve(v)
            except NotAllowed: return v.strip().strip('"')
    return None

def _folder_for(path):
    """the folder to allow for a path: the path itself if it's a folder, else the folder it's in (never a system folder)"""
    from tools.safe_paths import system_folder
    if system_folder(path): return None
    p = os.path.abspath(os.path.expanduser(path))
    while p and not os.path.isdir(p):
        up = os.path.dirname(p)
        if up == p: break
        p = up
    return p or None

# ---------------------------------------------------------------- progress while a skill works
# A long skill can tell you how it's going ("12 of 52: The Matrix -> Sci-Fi"); the lines show in the chat as they happen.
_local = threading.local()

# ---------------------------------------------------------------- plans you can change before they're carried out
class Review:
    """a plan's moves and renames as rows you can edit on the Review page: {src, dst, why, skip, learned, companion_of}.
    Companions (a video's subtitles) follow their video's new folder and name. commit() writes your edits back into the
    plan the skill is about to carry out, and returns what you changed."""
    def __init__(self, rows, apply, root=None):
        self.rows, self._apply, self.root, self.tool = rows, apply, root, None
        self.proposed = [(r["dst"], r.get("skip", False)) for r in rows]
        self.on_change = None                                        # a skill's own lesson from an edit, e.g. a cartoon's rating
        self.report = True                                           # afterwards, list in the chat what was done (not for conversions)
        self.options = {}                                            # choices for the whole plan, e.g. Size: 720p (a dropdown on the Review tab)
        self.extract_ok = True                                       # folder rows may "take the video out" (not for folder renames)
        self.taken_out_was = {}
        for r in rows: r.setdefault("why", ""); r.setdefault("skip", False); r.setdefault("learned", ""); r.setdefault("companion_of", None)
        _companions(rows)
        self.cleanup = []                                            # the Delete list: leftovers you can send to the Recycle Bin
        try:
            import cleanup
            self.cleanup = cleanup.find(rows, root)
        except Exception: log.exception("finding leftovers")

    # ---------------------------------------------------------------- a movie folder: keep it together, or take the video out
    def contents(self, i):
        """what's in row i's folder: (videos and songs, their subtitles, everything else) as full paths"""
        import cleanup
        d = self.rows[i]["src"]
        media, subs, rest = [], [], []
        try: entries = list(os.scandir(d))
        except OSError: return media, subs, rest
        for e in entries:
            if e.is_file() and cleanup.kind_of(e.path) is None: media.append(e.path)
        stems = [os.path.splitext(os.path.basename(m))[0].lower() for m in media]
        for e in entries:
            if e.path in media: continue
            low = e.name.lower()
            if e.is_file() and cleanup.kind_of(e.path) == "subtitle": subs.append(e.path)
            elif e.is_dir() and low in ("subs", "subtitles", "sub", "subtitle"):
                subs += [x.path for x in os.scandir(e.path) if x.is_file() and cleanup.kind_of(x.path) == "subtitle"]
                rest.append(e.path)                                           # the emptied Subs folder goes too
            else: rest.append(e.path)
        return sorted(media), sorted(subs), sorted(rest)

    def can_take_out(self, i):
        r = self.rows[i]
        return self.extract_ok and r["companion_of"] is None and os.path.isdir(r["src"]) and bool(self.contents(i)[0])

    def set_mode(self, i, mode):
        """mode for a folder row: 'folder' (the whole folder moves), 'video' (only its video(s) move; the rest is put on the
        Delete list, ticked), 'video+subs' (the video and its subtitles move; the rest to the Delete list)"""
        import cleanup
        r = self.rows[i]
        if not self.can_take_out(i): return
        self.cleanup[:] = [c for c in self.cleanup if c.get("from_row") != i]
        r["mode"] = mode
        if mode == "folder": return
        media, subs, rest = self.contents(i)
        leftover = rest + ([] if mode == "video+subs" else subs)
        have = {os.path.normcase(c["path"]): c for c in self.cleanup}
        for p in leftover:
            if os.path.normcase(p) in have: have[os.path.normcase(p)]["on"] = True; continue     # already listed: ticked now
            k = "folder" if os.path.isdir(p) else (cleanup.kind_of(p) or "other")
            self.cleanup.append({"path": p, "kind": k, "why": f"left in {os.path.basename(r['src'])} when its video was taken out",
                                 "on": True, "under": None, "from_row": i})
        self.cleanup.append({"path": r["src"], "kind": "folder", "why": "the emptied folder (only if nothing's left in it)",
                             "on": True, "under": None, "from_row": i, "only_if_empty": True})

    def taken_out(self, i):
        """[(src, dst)] for a folder row whose video(s) are taken out: named after the folder ('Shrek (2001).mkv')"""
        r = self.rows[i]
        media, subs, _ = self.contents(i)
        home, name = os.path.dirname(r["dst"]), os.path.basename(r["dst"])
        out = []
        for m in media:
            stem, ext = os.path.splitext(os.path.basename(m))
            new = name if len(media) == 1 else f"{name} - {stem}"
            out.append((m, os.path.join(home, new + ext.lower())))
            if r.get("mode") == "video+subs":
                for s_ in subs:
                    sb = os.path.basename(s_); sstem = sb.lower()
                    if len(media) == 1 or sstem.startswith(stem.lower() + "."):
                        tail = sb[len(stem):] if sb.lower().startswith(stem.lower() + ".") else "." + sb.split(".", 1)[-1] \
                               if os.path.basename(os.path.dirname(s_)).lower() not in ("subs", "subtitles", "sub", "subtitle") else "." + sb
                        out.append((s_, os.path.join(home, new + (tail if tail.startswith(".") else "." + tail))))
        seen, uniq = set(), []
        for a, b in out:
            if b.lower() in seen: continue
            seen.add(b.lower()); uniq.append((a, b))
        return uniq

    def usual_mode(self):
        """movie folders start the way you did them last time (whole folder, or video taken out)"""
        try:
            import cleanup; m = cleanup.prefs().get("folder_mode")
        except Exception: m = None
        if m in ("video", "video+subs"):
            for i in range(len(self.rows)):
                if self.can_take_out(i) and not self.rows[i].get("mode"): self.set_mode(i, m); self.rows[i]["learned"] = "the way you did it last time"

    def to_bin(self, i):
        """you dragged row i to the Delete list: it isn't moved, it goes to the Recycle Bin (with its subtitles)"""
        import cleanup
        r = self.rows[i]; r["skip"] = r["deleted"] = True
        if not any(c.get("row") == i for c in self.cleanup):
            self.cleanup.insert(0, {"path": r["src"], "kind": "yours", "why": "you put it here", "on": True, "under": None, "yours": True, "row": i})
        for c in self.rows:
            if c["companion_of"] == i: c["skip"] = True

    def from_bin(self, item):
        """dragged back out of the Delete list"""
        if item in self.cleanup: self.cleanup.remove(item)
        i = item.get("row")
        if i is not None:
            self.rows[i]["skip"] = self.rows[i]["deleted"] = False
            for c in self.rows:
                if c["companion_of"] == i: c["skip"] = False

    def clean(self):
        import cleanup
        return cleanup.run(self.cleanup, self.rows, self.root)

    def follow(self):
        """companions go where their video goes, renamed the same way (only when you, or a lesson, changed the video)"""
        stem = lambda x: os.path.splitext(os.path.basename(x))[0]
        for k, r in enumerate(self.rows):
            i = r["companion_of"]
            if i is None: continue
            main, (was, was_skip) = self.rows[i], self.proposed[i]
            if os.path.normcase(main["dst"]) == os.path.normcase(was) and main["skip"] == was_skip: continue
            mine = os.path.basename(self.proposed[k][0])                     # the name she gave it, e.g. Up.en.sdh.srt
            tail = mine[len(stem(was)):] if mine.lower().startswith(stem(was).lower() + ".") else os.path.basename(r["src"])[len(stem(main["src"])):]
            r["dst"] = os.path.join(os.path.dirname(main["dst"]), stem(main["dst"]) + tail); r["skip"] = main["skip"]

    def changes(self):
        out = []
        for r, (was, skipped) in zip(self.rows, self.proposed):
            if r["companion_of"] is not None or r.get("deleted"): continue
            if r["skip"] and not skipped: out.append({"src": r["src"], "was": was, "now": None})
            elif not r["skip"] and os.path.normcase(r["dst"]) != os.path.normcase(was): out.append({"src": r["src"], "was": was, "now": r["dst"]})
        return out

    def done_report(self):
        """every item, under the folder it went to: what happened to each (shown in the chat after the plan runs)"""
        root = self.root
        def rel(p):
            if root:
                try:
                    r = os.path.relpath(p, root)
                    if not r.startswith(".."): return r if r != "." else os.path.basename(root.rstrip("\\/")) or root
                except ValueError: pass
            return p
        groups, left, failed = {}, [], []
        for k, r in enumerate(self.rows):
            if r["companion_of"] is not None: continue
            a = os.path.basename(r["src"])
            if r.get("deleted"): continue
            if r.get("mode") in ("video", "video+subs") and not r["skip"]:   # its video was taken out of the folder
                for s_, d_ in self.taken_out_was.get(k, []):
                    if os.path.exists(s_): failed.append(os.path.basename(s_)); continue
                    groups.setdefault(rel(os.path.dirname(d_)), []).append(
                        f"{os.path.basename(d_)}   (taken out of {a}, from {rel(os.path.dirname(r['src']))})")
                continue
            if r["skip"]: left.append(a); continue
            if os.path.exists(r["src"]) and os.path.normcase(r["src"]) != os.path.normcase(r["dst"]): failed.append(a); continue
            b = os.path.basename(r["dst"])
            subs = sum(1 for x in self.rows if x["companion_of"] is not None and self.rows[x["companion_of"]] is r)
            line = a + (f"  →  renamed {b}" if a != b else "")
            if os.path.normcase(os.path.dirname(r["src"])) != os.path.normcase(os.path.dirname(r["dst"])):
                line += f"   (from {rel(os.path.dirname(r['src']))})"
            groups.setdefault(rel(os.path.dirname(r["dst"])), []).append(line + (f"  +{subs} subtitle file(s)" if subs else ""))
        n = sum(len(v) for v in groups.values())
        out = [f"What I did ({n} item{'s' * (n != 1)}):"]
        for g in sorted(groups, key=str.lower):
            out.append(f"📁 {g}   ({len(groups[g])})")
            out += [f"      {x}" for x in sorted(groups[g], key=str.lower)]
        if left: out += ["Left where they were (you unticked them):"] + [f"      {x}" for x in sorted(left, key=str.lower)]
        if failed: out += ["Didn't move (still where it was: in use, or Windows said no):"] + [f"      {x}" for x in sorted(failed, key=str.lower)]
        binned = getattr(self, "_binned", [])
        if binned:
            gone = [(k, p, how) for k, p, how in binned if how in ("Recycle Bin", "To delete")]
            kept = [(k, p, how) for k, p, how in binned if how not in ("Recycle Bin", "To delete")]
            if gone:
                import cleanup
                out.append(f"🗑 Sent to the Recycle Bin ({len(gone)}):" if gone[0][2] == "Recycle Bin"
                           else f"🗑 Put in a \"To delete\" folder for you to empty ({len(gone)}):")
                for k in cleanup.ORDER:
                    these = [p for kk, p, _ in gone if kk == k]
                    if these: out.append(f"   {cleanup.LABEL[k]}"); out += [f"      {rel(p)}" for p in sorted(these, key=str.lower)]
            if kept: out += ["Not deleted:"] + [f"      {rel(p)}  ({how})" for _, p, how in kept]
        return "\n".join(out) if n or left or failed or binned else ""

    def commit(self):
        self.follow()
        mine = self.changes()
        kept = []
        for i, r in enumerate(self.rows):
            if r["skip"]: continue
            if r.get("mode") in ("video", "video+subs"):                     # its video(s) move on their own; the rest stays
                self.taken_out_was[i] = self.taken_out(i)
                kept += [dict(r, src=a, dst=b, mode=None) for a, b in self.taken_out_was[i]]
            else: kept.append(r)
        self._apply(kept)
        said = []
        modes = {r.get("mode") for r in self.rows if r.get("mode")}
        if len(modes) == 1:                                          # what you chose for movie folders: the default next time
            try:
                import cleanup; p = cleanup.prefs(); p["folder_mode"] = modes.pop(); cleanup.save_prefs(p)
            except Exception: log.exception("folder mode pref")
        if self.cleanup:
            try:
                import cleanup; cleanup.remember([c for c in self.cleanup if not c.get("yours") and c.get("from_row") is None])
            except Exception: log.exception("cleanup prefs")
        if mine:
            import learn
            said = learn.record(self.tool or "?", mine)
            if self.on_change:
                for c in mine:
                    try: self.on_change(c)
                    except Exception: log.exception("lesson from an edit")
        return said

def _companions(rows):
    """mark subtitles and the like that belong to a video moving in the same plan (same folder, name starts with its name)"""
    vids = {}
    for i, r in enumerate(rows):
        stem, e = os.path.splitext(os.path.basename(r["src"]))
        if e.lower() in (".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".mpg", ".mpeg", ".ts", ".webm"):
            vids[(os.path.normcase(os.path.dirname(r["src"])), stem.lower())] = i
    for i, r in enumerate(rows):
        n = os.path.basename(r["src"]).lower(); d = os.path.normcase(os.path.dirname(r["src"]))
        for (vd, stem), vi in vids.items():
            if vi != i and vd == d and n.startswith(stem + ".") and os.path.splitext(n)[1] in (".srt", ".ass", ".ssa", ".sub", ".idx", ".vtt", ".sup",
                                                                                         ".txt", ".nfo", ".jpg", ".jpeg", ".png", ".tbn", ".url"):
                r["companion_of"] = vi; break

_offered = threading.local()

BELONGS = (".srt", ".ass", ".ssa", ".sub", ".idx", ".vtt", ".sup", ".smi", ".jpg", ".jpeg", ".png", ".tbn", ".nfo", ".txt", ".url")
MEDIA_EXT = (".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".webm", ".flv",
             ".mp3", ".flac", ".m4a", ".wav", ".ogg", ".opus", ".aac", ".wma")

def _with_belongings(rows):
    """a video or song that moves or is renamed takes its own files with it: captions, its cover, its .nfo (same name),
    even when the plan didn't list them"""
    listed = {os.path.normcase(r["src"]) for r in rows}
    extra = []
    for r in rows:
        src = r["src"]
        if os.path.splitext(src)[1].lower() not in MEDIA_EXT or not os.path.isfile(src): continue
        stem = os.path.splitext(os.path.basename(src))[0]; new_stem = os.path.splitext(os.path.basename(r["dst"]))[0]
        try: near = list(os.scandir(os.path.dirname(src)))
        except OSError: continue
        for e in near:
            n = e.name
            if not e.is_file() or os.path.normcase(e.path) in listed or os.path.splitext(n)[1].lower() not in BELONGS: continue
            if n.lower().startswith(stem.lower() + "."):
                extra.append({"src": e.path, "dst": os.path.join(os.path.dirname(r["dst"]), new_stem + n[len(stem):]),
                              "why": "goes with " + os.path.basename(src), "_list": r.get("_list", 0)})
                listed.add(os.path.normcase(e.path))
    return rows + extra

def review_pairs(*lists, why=None, root=None):
    """offer [(src, dst)] lists for editing (each list is updated in place when you say Yes)"""
    why = why or {}
    rows = [{"src": s, "dst": d, "why": why.get(s, ""), "_list": k} for k, lst in enumerate(lists) for s, d in lst]
    rows = _with_belongings(rows)
    def apply(kept):
        for k, lst in enumerate(lists): lst[:] = [(r["src"], r["dst"]) for r in kept if r["_list"] == k]
    rv = Review(rows, apply, root); _offered.rv = rv; return rv

def review_rows(rows, apply, root=None):
    rv = Review(rows, apply, root); _offered.rv = rv; return rv

def asking():
    """the plan being asked about right now (for the Review page), or None"""
    return _asking[0]
_asking = [None]

def progress(text):
    """called by a skill while it works; shown in the chat straight away (nothing happens if no one is listening)"""
    cb = getattr(_local, "cb", None)
    if cb:
        try: cb(str(text))
        except Exception: pass

def listen_for_progress(cb): _local.cb = cb

def run(name, args, confirm=None):
    """run a skill and return its result as text. confirm(question) -> True/False is asked before a dangerous one.
    Errors come back as text too, so the brain can explain them instead of the app crashing."""
    t = TOOLS.get(name)
    if not t: return f"Error: there's no skill called {name!r}."
    if not available(t): return f"That skill needs an add-on that isn't there yet: open the Downloads tab and get it."
    if not isinstance(args, dict) or "_raw" in args: return f"Error: the arguments for {name} weren't valid JSON."
    outside = _outside(args)
    if outside:                                     # a folder she isn't allowed in yet: ask, instead of giving up
        folder = _folder_for(outside)
        if not folder: return f"I can't use {outside}: that's one of Windows' own system folders, so I keep out of it."
        if not (confirm and confirm(f"I'm not allowed to use {folder} yet.\n\nLet me use it? (It's added to the folders I may use: Settings > Folders.)")):
            return (f"I'm not allowed to use {outside}. Tell the user: allow it when I ask, or add {folder} in Settings > Folders. "
                    "Then try again.")
        C.set("tools.allowed_folders", list(dict.fromkeys((C.get("tools.allowed_folders") or []) + [folder])))
        log.info("allowed a new folder: %s", folder)
    rv = None
    if t["dangerous"]:
        _offered.rv = None
        if t.get("explain"):
            try: question = t["explain"](**args)
            except Skip as s: return str(s)
            except TypeError as e: return f"Error: wrong arguments for {name}: {e}"
            except Exception as e:
                log.error("preview for %s failed:\n%s", name, traceback.format_exc()); return f"Error: couldn't prepare {name}: {e}"
        else:
            question = t["description"].split(" (")[0].rstrip(".") + "?" + ("\n\n" + "\n".join(f"{k}: {v}" for k, v in args.items()) if args else "")
        if not confirm: return "There was no way to ask the user \"Allow this?\", so it wasn't done."
        rv, _offered.rv = getattr(_offered, "rv", None), None
        if rv:
            rv.tool = name
            try:
                import learn
                if learn.apply(name, rv.rows): rv.follow()
                rv.usual_mode()
            except Exception: log.exception("applying what she learned")
        _asking[0] = rv; _parked[0] = None                    # a new plan replaces one that was waiting
        try: ok = confirm(question)
        finally: _asking[0] = None
        if ok is None:
            log.info("skill %s: nobody answered 'Allow this?'", name)
            return "Nobody answered the \"Allow this?\" box in time, so it wasn't done. Ask the user if they still want it."
        if ok == "parked":                                   # you wrote to her instead: the plan waits on the Review tab
            _parked[0] = {"name": name, "args": args, "rv": rv}
            log.info("skill %s: plan kept on the Review tab while the user talks", name)
            return ("The plan is still waiting on the Review tab (nothing has been done yet): the user sent a message instead "
                    "of pressing Do it. Read their message. If they want the plan changed, make a new plan by calling the skill "
                    "again with what they asked (it replaces this one). If not, tell them it's waiting there for Do it.")
        if not ok:
            log.info("skill %s declined by the user", name); return "The user pressed No on \"Allow this?\", so it wasn't done."
    return _carry_out(name, args, t, rv)

_parked = [None]                    # a plan waiting on the Review tab while you talk to her: {name, args, rv}

def parked(): return _parked[0]

def drop_parked(): _parked[0] = None

def run_parked(on_progress=None):
    """Do it, pressed on a plan that waited while you talked: carried out exactly as it would have been"""
    p, _parked[0] = _parked[0], None
    if not p: return "There's no plan waiting."
    t = TOOLS.get(p["name"])
    listen_for_progress(on_progress)
    try: return _carry_out(p["name"], p["args"], t, p["rv"])
    finally: listen_for_progress(None)

def _carry_out(name, args, t, rv):
    edits = []
    if rv:
        try: edits = rv.commit()                                     # your changes go into the plan before it's carried out
        except Exception: log.exception("applying your edits")
        if not any(not r["skip"] for r in rv.rows):
            gone = []
            if any(c["on"] for c in rv.cleanup):
                rv._binned = rv.clean(); rep = rv.done_report()
                if rep: progress(rep)
                gone = [p for _, p, how in rv._binned if how in ("Recycle Bin", "To delete")]
            return ("Nothing was moved: the user left everything where it is on the Review page." +
                    (f" {len(gone)} thing(s) they picked went to the Recycle Bin." if gone else "") +
                    (" Learned: " + "; ".join(edits) + "." if edits else ""))
    t0 = time.time()
    try:
        result = t["fn"](**args)
        out = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
        if rv and any(c["on"] for c in rv.cleanup) and not out.startswith(("Error", "That didn't")):
            try: rv._binned = rv.clean()                                 # the Delete list, after the moves
            except Exception: log.exception("cleanup")
        if rv and rv.report:
            try:
                rep = rv.done_report()
                if rep: progress(rep)                                # the full list, in the chat (not "and 15 more")
            except Exception: log.exception("done report")
        if edits: out += ("\n\nBefore it ran, the user changed the plan on the Review page (done their way, and remembered for "
                          "next time): " + "; ".join(edits[:12]) + ("; …" if len(edits) > 12 else "") + ".")
    except TypeError as e: out = f"Error: wrong arguments for {name}: {e}"
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:            # no internet, site down, firewall…
        why = getattr(e, "reason", e)
        log.warning("skill %s couldn't get online: %s", name, why)
        out = f"I couldn't reach the internet for that ({str(why)[:120]}). Tell the user to check the connection and try again."
    except Exception as e:
        log.error("skill %s failed:\n%s", name, traceback.format_exc()); out = f"Error: {name} failed: {e}"
    log.info("skill %s(%s) -> %d chars in %.2fs", name, json.dumps(args, ensure_ascii=False)[:200], len(out), time.time() - t0)
    return out[:8000]

# ---------------------------------------------------------------- which skills to offer for a request
# A small brain on a home PC does much better choosing from ~16 skills that fit the request than from all 60
# (and the full list costs ~5,000 tokens on every message). The few always-useful ones are always offered.
ALWAYS = ["open_folder_or_file", "open_app", "search_web", "calculate", "remember", "list_folder", "rename_item"]
SYNONYMS = {"replace": "replace converted", "originals": "replace converted", "original": "replace converted",
            "converted": "replace converted", "swap": "replace converted", "explorer": "folder open", "files": "folder file", "mp4": "convert video", "mp3": "convert music", "mkv": "convert video",
            "avi": "convert video", "flac": "convert music", "wav": "convert music", "change": "convert", "turn": "convert",
            "tidy": "tidy organize sort", "clean": "tidy organize", "sort": "tidy organize", "organize": "tidy sort", "organise": "tidy sort",
            "arrange": "tidy organize", "rearrange": "tidy organize", "rename": "tidy rename", "genre": "tidy media movies sort", "cartoon": "cartoons rating sort", "sequel": "series movies group", "sequels": "series movies group", "collection": "series movies group", "collections": "series movies group", "together": "series group", "cartoons": "cartoons rating sort", "animated": "cartoons rating", "rating": "cartoons rating", "rated": "cartoons rating", "mature": "cartoons rating", "kids": "cartoons rating", "txt": "extras move", "junk": "extras move", "nfo": "extras move",
            "episode": "tidy media show report name seasons episodes", "episodes": "tidy media show report name seasons episodes", "season": "tidy media show name seasons episodes", "seasons": "tidy media show name seasons episodes",
            "missing": "report tidy media", "series": "series movies group show tidy media", "show": "show media", "shows": "show tidy media",
            "movie": "tidy media movie files name", "movies": "tidy media movie files name", "film": "movie media files name", "films": "movie media files name", "music": "tidy music convert",
            "song": "tidy music", "songs": "tidy music", "artist": "music tidy", "duplicate": "duplicates", "copies": "duplicates",
            "claude": "claude account", "account": "claude account", "accounts": "claude account", "check": "check names show", "standard": "check names show", "format": "check names show", "follow": "check names show", "naming": "check names show rename", "named": "check names", "match": "check names", "inside": "folder files", "each": "folder files", "genres": "genre movies sort", "google": "search web", "internet": "search web", "online": "search web", "lookup": "search",
            "who": "search wikipedia", "what": "search", "update": "updates zip", "upgrade": "updates zip", "zip": "zip update", "unzip": "zip update", "github": "github publish",
            "addon": "addons download", "addons": "addons download", "download": "download addons", "install": "download addons",
            "look": "look picture search", "photo": "picture look", "picture": "picture look", "image": "picture look convert",
            "lock": "lock", "sleep": "sleep", "restart": "restart", "shutdown": "shutdown", "pause": "media control", "play": "media control", "skip": "media control", "outfit": "look change", "hair": "look change",
            "glasses": "look change", "yourself": "look change", "weather": "weather", "joke": "joke", "trivia": "trivia quiz",
            "quiz": "trivia", "define": "define word", "meaning": "define word", "dollars": "currency", "euros": "currency",
            "dice": "dice roll", "coin": "coin flip", "pick": "pick choose", "space": "space nasa", "nasa": "space",
            "remind": "reminder set", "reminder": "reminder set list cancel", "reminders": "reminder list cancel", "timer": "timer set",
            "alarm": "reminder timer", "wake": "reminder", "remember": "remember", "forget": "forget", "know": "remember",
            "calculate": "calculate", "math": "calculate", "plus": "calculate", "minus": "calculate", "times": "calculate",
            "percent": "calculate", "convert": "convert calculate", "much": "calculate currency", "many": "calculate",
            "link": "read web page", "url": "read web page", "http": "read web page", "https": "read web page", "www": "read web page",
            "page": "read web page", "article": "read web page", "website": "web page open", "clipboard": "clipboard copy read",
            "copy": "clipboard copy", "copied": "clipboard read", "paste": "clipboard read", "folder": "folder rename list clean",
            "folders": "folder rename clean names", "name": "rename", "names": "rename clean folder",
            "screen": "look screen lock", "see": "look screen picture", "error": "look screen", "window": "look screen",
            "pdf": "read document", "document": "read document", "doc": "read document", "docx": "read document", "word": "read document",
            "note": "save note", "notes": "save note", "list": "save note list", "write": "save note write file", "save": "save note write file",
            "jot": "save note", "loud": "volume set", "quiet": "volume set", "louder": "volume", "quieter": "volume", "volume": "volume set media",
            "summarise": "read document web page", "summarize": "read document web page", "read": "read document web page"}
STOP = set("a an the to of in on for and or my me i you your it its is are be can could would please this that with from at by "
           "do does did all any some into out up down what's whats then than them they there here just like also".split())

def _words(text): return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1]

def _scores(text, every):
    want = []
    for w in _words(text): want += [w] + SYNONYMS.get(w, "").split()
    stems = {w[:5] for w in want}
    out = {}
    for s in every:
        f = s["function"]; name = f["name"]
        nwords = {w[:5] for w in name.split("_")}; dwords = {w[:5] for w in _words(f.get("description", ""))}
        score = 3 * len(stems & nwords) + len(stems & dwords)
        if score >= 2: out[name] = score                                 # one stray word in a description isn't enough
    return out

def pick(text, limit=16, context="", keep=()):
    """the skills to offer for this request (schemas), best first.
    context: what the user said just before (a follow-up like "no, the other folder" doesn't name the skill again);
    keep: skills that must stay on offer (the ones she just used, so she can redo or fix them)."""
    every = schemas()
    if len(every) <= limit: return every
    by = {s["function"]["name"]: s for s in every}
    chosen = [n for n in dict.fromkeys(keep) if n in by][:8]
    now, before = _scores(text, every), _scores(context, every) if context else {}
    ranked = sorted(set(now) | set(before), key=lambda n: -(now.get(n, 0) * 2 + before.get(n, 0)))   # this message counts most
    for n in ranked:
        if len(chosen) >= limit - 2: break
        if n not in chosen: chosen.append(n)
    for n in ALWAYS:
        if n not in chosen and len(chosen) < limit: chosen.append(n)
    return [by[n] for n in chosen if n in by]
