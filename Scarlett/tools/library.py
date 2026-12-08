"""
library.py: her catalog of your movies, TV shows and music (logs/library.db), with cover art (logs/covers).

    library.scan(folders)        find every movie, show (with its episodes) and album in your library folders
    library.gather()             look up what isn't known yet (a little at a time, gently), cover art too
    library.items(kind, text)    the list the Library tab shows
    library.fix(id, **fields)    your correction: it wins over anything she looks up, now and later
    library.search_again(id, title, year)   "it's not that one": look it up again under the name you give

One record per movie, per TV show and per album:
    movie: title, year, rating, genres, runtime, directors, cast, IMDb, series (and which entry), description, files
    show:  title, years, genres, rating, network, summary, episodes it has (season, number, file), cover per season
    album: artist, album, year, genre, tracks (number, proper song title, file)
The gatherer runs in the background when "library.gather" is on (Settings, or the Library tab), at her own speed level:
it pauses while a game or a full-screen video is in front.
"""
import os, re, json, time, sqlite3, threading
import config as C, logs
from router import tool
from tools import media as M, lookup as L

log = logs.get(__name__)
_lock = threading.RLock()
VIDEO = M.VIDEO
MUSIC = {".mp3", ".flac", ".m4a", ".wav", ".ogg", ".opus", ".wma", ".aac", ".aiff", ".aif", ".ape", ".alac", ".wv"}
SKIP_DIRS = re.compile(r"^(?:converted \(|to delete$|\$recycle|system volume information|\.)", re.I)
EXTRA = re.compile(r"(?<![a-z])(?:sample|trailer|teaser|featurette|behind[\s._-]*the[\s._-]*scenes|deleted[\s._-]*scenes?|"
                   r"extras?|bonus|interview|making[\s._-]*of|bloopers?|gag[\s._-]*reel)(?![a-z])", re.I)
listeners = []                     # fn() when the catalog changed (the Library tab repaints)
notices = []                       # fn(text): something to tell you in the chat (e.g. "3 things need you")
_state = {"running": False, "doing": "", "done": 0, "todo": 0, "stop": False}

def _db_path(): return C.path("logs", "library.db")
def covers_dir(): return C.path("logs", "covers")

def _db():
    p = _db_path(); os.makedirs(os.path.dirname(p), exist_ok=True)
    con = sqlite3.connect(p, timeout=20)
    con.execute("CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, kind TEXT, key TEXT UNIQUE, title TEXT, year INTEGER, "
                "status TEXT, data TEXT, files TEXT, cover TEXT, fixed TEXT, checked REAL, added REAL)")
    return con

def norm(t): return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()

def _row(r):
    d = {"id": r[0], "kind": r[1], "key": r[2], "title": r[3], "year": r[4], "status": r[5], "data": json.loads(r[6] or "{}"),
         "files": json.loads(r[7] or "[]"), "cover": r[8], "fixed": json.loads(r[9] or "{}"), "checked": r[10], "added": r[11]}
    d["view"] = dict(d["data"], **d["fixed"])                            # your fixes win
    return d

COLS = "id, kind, key, title, year, status, data, files, cover, fixed, checked, added"

def get(item_id):
    with _lock, _db() as con:
        r = con.execute(f"SELECT {COLS} FROM items WHERE id=?", (item_id,)).fetchone()
    return _row(r) if r else None

def items(kind=None, text=""):
    q, args = f"SELECT {COLS} FROM items", []
    if kind: q += " WHERE kind=?"; args.append(kind)
    with _lock, _db() as con: rows = [_row(r) for r in con.execute(q, args).fetchall()]
    t = norm(text)
    if t:
        def hay(x):
            v = x["view"]
            return norm(" ".join(str(s) for s in [x["title"], v.get("name"), v.get("artist"), v.get("album"), " ".join(v.get("genres") or []),
                                                  v.get("genre"), v.get("series"), " ".join(v.get("cast") or []), x["year"]] if s))
        rows = [x for x in rows if all(w in hay(x) for w in t.split())]
    return rows

def counts():
    with _lock, _db() as con:
        return dict(con.execute("SELECT kind, COUNT(*) FROM items GROUP BY kind").fetchall())

# ---------------------------------------------------------------- finding what you have
_guess = []

def _fixed_drive(letter):
    """a hard drive or USB drive (not a DVD drive or a network drive, which can take seconds to answer)"""
    if os.name != "nt": return False
    try:
        import ctypes
        return ctypes.windll.kernel32.GetDriveTypeW(f"{letter}:\\") in (2, 3)          # removable, fixed
    except Exception: return False

def folders():
    """your library folders (Folders…). First time only: the usual Videos and Music folders, worked out once (a DVD
    drive is never asked: that's what made her window stall)"""
    f = [x for x in (C.get("library.folders") or []) if x]
    if f: return f
    if _guess: return _guess[0]
    guess = []                                                           # first time: the usual video and music folders
    drives = [d for d in "DEFGH" if _fixed_drive(d)]
    for p in [os.path.expanduser("~/Videos"), os.path.expanduser("~/Music")] + [f"{d}:\\Videos" for d in drives] + [f"{d}:\\Music" for d in drives]:
        if os.path.isdir(p): guess.append(p)
    _guess.append(guess)
    return guess

def _tags(path):
    try:
        from mutagen import File
        f = File(path, easy=True)
        if not f: return {}
        g = lambda k: (f.get(k) or [""])[0]
        return {"artist": g("albumartist") or g("artist"), "album": g("album"), "title": g("title"),
                "track": g("tracknumber").split("/")[0], "disc": g("discnumber").split("/")[0], "year": g("date")[:4]}
    except Exception: return {}

def _walk(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not SKIP_DIRS.match(d)]
        for f in files: yield os.path.join(base, f)

def what_is(path):
    """(kind, key, title, year, extra) for one file, or None (not a video or song, or a sample/extra)"""
    e = os.path.splitext(path)[1].lower()
    if e in VIDEO:
        if EXTRA.search(os.path.basename(path)): return None
        if re.search(r"(?i)[\\/](?:commercials?|bumpers?|ads|adverts?|promos?)[\\/]", path): return None   # the emulator's ad breaks
        p = M.parse(path)
        if not p:                                                        # no year and no episode code: still listed, so you can fix it
            from tools.name_tags import strip_release
            p = {"kind": "movie", "title": strip_release(os.path.splitext(os.path.basename(path))[0]), "year": None}
        if p["kind"] == "episode":
            return ("show", "show|" + norm(p["title"]), p["title"], None, {"season": p["season"], "episodes": p["episodes"]})
        from tools.name_tags import strip_release
        title = strip_release(p["title"]) or p["title"]
        return ("movie", f"movie|{norm(title)}|{p.get('year') or ''}", title, p.get("year"), {})
    if e in MUSIC:
        t = _tags(path)
        artist, album = t.get("artist") or "", t.get("album") or ""
        if not artist or not album:                                      # no tags: Music\Artist\Album\01 - Song.mp3
            parts = os.path.normpath(path).split(os.sep)
            if not album and len(parts) >= 3: album = parts[-2]
            if not artist and len(parts) >= 4: artist = parts[-3]
        from tools.name_tags import strip_release
        album = strip_release(album, "music") if album else "Singles"
        return ("album", f"album|{norm(artist)}|{norm(album)}", album, int(t["year"]) if (t.get("year") or "").isdigit() else None,
                {"artist": artist, "track": t.get("track"), "disc": t.get("disc"), "song": t.get("title")})
    return None

def _seen_db():
    con = _db()
    con.execute("CREATE TABLE IF NOT EXISTS seen (path TEXT PRIMARY KEY, stamp TEXT, what TEXT)")
    return con

def scan(roots=None, progress=lambda t: None, gentle=True):
    """find everything in the library folders; new things are added (to be looked up), gone files dropped. Returns counts.
    Each file is read once: she remembers what it was (by its size and date), so later scans only read new or changed files.
    gentle: a short pause after each file she has to read, so her window stays quick while she works"""
    roots = roots or folders()
    found = {}
    n = 0
    with _lock, _seen_db() as con: seen = {p: (s, w) for p, s, w in con.execute("SELECT path, stamp, what FROM seen").fetchall()}
    fresh = {}
    for root in roots:
        if not os.path.isdir(root): continue
        for path in _walk(root):
            try: st = os.stat(path); stamp = f"{st.st_size}|{int(st.st_mtime)}"
            except OSError: continue
            old = seen.get(path)
            if old and old[0] == stamp: w = json.loads(old[1]) if old[1] else None
            else:
                ext = os.path.splitext(path)[1].lower()
                w = what_is(path) if ext in VIDEO or ext in MUSIC else None
                fresh[path] = (stamp, json.dumps(w) if w else "")
                if w and gentle: time.sleep(0.02)                        # her window gets its turn
            if not w: continue
            kind, key, title, year, extra = w
            it = found.setdefault(key, {"kind": kind, "title": title, "year": year, "files": [], "artist": extra.get("artist")})
            it["files"].append(dict(extra, path=path))
            n += 1
            if n % 200 == 0: progress(f"found {n} files…"); _pause()
    if fresh:
        with _lock, _seen_db() as con:
            con.executemany("INSERT OR REPLACE INTO seen VALUES (?,?,?)", [(p, s, w) for p, (s, w) in fresh.items()])
    now = time.time()
    with _lock, _db() as con:
        have = {k: (i, json.loads(f or "[]")) for i, k, f in con.execute("SELECT id, key, files FROM items").fetchall()}
        for key, it in found.items():
            files = sorted(it["files"], key=lambda f: (f.get("season") or 0, (f.get("episodes") or [0])[0], _num(f.get("disc"), 1),
                                                      _num(f.get("track"), 0), f["path"].lower()))
            if key in have: con.execute("UPDATE items SET files=? WHERE id=?", (json.dumps(files), have[key][0]))
            else:
                data = {"artist": it["artist"]} if it["kind"] == "album" else {}
                con.execute("INSERT INTO items (kind, key, title, year, status, data, files, fixed, added) VALUES (?,?,?,?,?,?,?,?,?)",
                            (it["kind"], key, it["title"], it["year"], "new", json.dumps(data), json.dumps(files), "{}", now))
        gone = [i for k, (i, _) in have.items() if k not in found and any(_under(f.get("path", ""), roots) for f in have[k][1])]
        for i in gone: con.execute("DELETE FROM items WHERE id=?", (i,))
    _changed()
    return {"files": n, "items": len(found)}

def _num(v, default):
    """'3', '3/12', 'Bonus CD' -> 3, 3, default (song tags hold all sorts)"""
    m = re.match(r"\s*(\d+)", str(v or ""))
    return int(m.group(1)) if m else default

def _under(p, roots): return any(os.path.normcase(p).startswith(os.path.normcase(r)) for r in roots)

# ---------------------------------------------------------------- looking things up
def _pause():
    """at her gentle level (a game in front, the PC busy) the gatherer waits"""
    try:
        import speed
        while speed.level() == "gentle" and not _state["stop"]: time.sleep(5)
    except Exception: pass

def look_up(item_id, title=None, year=None):
    """fill in one record (cover art too). title/year: look it up under this name instead (your 'search again')."""
    it = get(item_id)
    if not it: return None
    kind, t, y = it["kind"], title or it["title"], year if title else it["year"]
    d = None
    try:
        link = L.from_link(title) if title else None
        if link: return by_link(item_id, link)                           # you pasted an IMDb / Wikipedia / TVmaze link or id
        known = your_answer(kind, it["title"], it["year"]) if not title else None
        if known: return choose(item_id, known, quiet=True)               # you told her before
        if kind in ("movie", "show"):
            from tools import title_index as TI
            if TI.ready():                                               # her own list first: no searching for most names
                verdict, best = TI.decide(TI.match(t, y, kind), y)
                if title and best and verdict == "ask": verdict, best = "sure", best[0]     # you typed it: the best match
                if verdict == "sure": return choose(item_id, best["tconst"], quiet=not title)   # what you typed is remembered
                if verdict == "ask": return _ask(item_id, best)
        if kind == "movie": d = L.film_details(t, y)
        elif kind == "show": d = L.show_details(t, y)
        elif kind == "album": d = L.album_details(it["data"].get("artist") or "", t)
    except L.LookupFailed: d = "failed"
    except Exception: log.exception("library lookup %s", t); d = "failed"
    if not d and d != "failed" and not title and C.get("library.listen", True) and it["files"] and _away():
        d = _by_ear_and_eye(it)                                          # the name didn't say: she listens and watches
    with _lock, _db() as con:
        if d == "failed": con.execute("UPDATE items SET status='failed', checked=? WHERE id=?", (time.time(), item_id)); return None
        if not d:
            con.execute("UPDATE items SET status='unknown', checked=? WHERE id=?", (time.time(), item_id)); _changed(); return None
        data = dict(it["data"], **d)
        con.execute("UPDATE items SET status='found', data=?, checked=? WHERE id=?", (json.dumps(data), time.time(), item_id))
    if d.get("cover_url") and covers_on(): get_cover(item_id, d["cover_url"])
    if covers_on(): place_covers(item_id)
    _changed()
    return get(item_id)

def covers_on():
    """Cover art (Library tab): off until you turn it on. Off: no covers are downloaded or put anywhere."""
    return bool(C.get("library.grab_covers"))

# ---------------------------------------------------------------- when she isn't sure: she asks you
def _ask(item_id, choices):
    """two or more titles could be it: it goes on the "Needs you" list with her best guesses"""
    it = get(item_id)
    data = dict(it["data"], choices=choices)
    with _lock, _db() as con: con.execute("UPDATE items SET status='ask', data=?, checked=? WHERE id=?", (json.dumps(data), time.time(), item_id))
    _changed(); return get(item_id)

def needs_you():
    return [r for r in items() if r["status"] in ("ask", "unknown")]

def choose(item_id, tconst, quiet=False):
    """this one (from her list of choices, or a number you typed): the full details for exactly that title"""
    from tools import title_index as TI
    it = get(item_id)
    if not it: return None
    row = TI.by_id(tconst) or {"tconst": tconst, "kind": it["kind"]}
    kind = "show" if row.get("kind") == "show" else "movie"
    d = None
    try:
        if kind == "movie":
            q = L.qid_for_imdb(tconst)
            d = L.film_details(row.get("title") or it["title"], row.get("year"), qid=q) if q else None
        else:
            sid = L.show_id_for_imdb(tconst)
            d = L.show_details(row.get("title") or it["title"], row.get("year"), show_id=sid) if sid else None
    except Exception: log.exception("details for %s", tconst)
    base = {"name": row.get("title"), "year": row.get("year"), "runtime": row.get("runtime"), "imdb": tconst,
            "genres": [g for g in (row.get("genres") or [])]}
    d = dict({k: v for k, v in base.items() if v}, **(d or {}))
    d.pop("choices", None)
    data = dict({k: v for k, v in it["data"].items() if k != "choices"}, **d)
    with _lock, _db() as con:
        con.execute("UPDATE items SET status='found', data=?, checked=? WHERE id=?", (json.dumps(data), time.time(), item_id))
    if d.get("cover_url") and covers_on(): get_cover(item_id, d["cover_url"])
    if covers_on(): place_covers(item_id)
    if not quiet: _remember_answer(it, tconst)
    _changed(); return get(item_id)

def _remember_answer(it, tconst):
    """your answer is kept: the same name means this title next time, in every folder"""
    answers = dict(C.get("library.answers") or {})
    answers[f"{it['kind']}|{norm(it['title'])}|{it['year'] or ''}"] = tconst
    C.set("library.answers", answers)

def your_answer(kind, title, year):
    return (C.get("library.answers") or {}).get(f"{kind}|{norm(title)}|{year or ''}")

def by_link(item_id, link):
    """an IMDb number or link, a Wikipedia link, a TVmaze link or a Wikidata link you pasted"""
    what, val = link
    it = get(item_id)
    if what == "imdb": return choose(item_id, val)
    d = None
    try:
        if what == "tvmaze": d = L.show_details(it["title"], show_id=val)
        elif what in ("wikipedia", "wikidata"):
            q = val if what == "wikidata" else L.qid_for_wikipedia(val)
            d = L.film_details(it["title"], qid=q) if q else None
    except Exception: log.exception("link lookup")
    if not d: return None
    data = dict({k: v for k, v in it["data"].items() if k != "choices"}, **d)
    with _lock, _db() as con: con.execute("UPDATE items SET status='found', data=?, checked=? WHERE id=?", (json.dumps(data), time.time(), item_id))
    if d.get("cover_url") and covers_on(): get_cover(item_id, d["cover_url"])
    _changed(); return get(item_id)

def place_covers(item_id, force=False):
    """'grab cover art' on: the cover next to each of its videos and songs, with the same name ('Shrek (2001).jpg' by
    'Shrek (2001).mkv'). Episodes get their season's poster (or the show's). An existing picture is left alone."""
    it = get(item_id)
    if not it: return 0
    made = 0
    season_urls = (it["view"].get("seasons") or {}) if it["kind"] == "show" else {}
    for f in it["files"]:
        p = f["path"]
        if not os.path.isfile(p): continue
        dst = os.path.splitext(p)[0] + ".jpg"
        if os.path.exists(dst) and not force: continue
        src = it.get("cover")
        if it["kind"] == "show" and str(f.get("season")) in season_urls:
            src = _season_cover(item_id, f.get("season"), season_urls[str(f.get("season"))]) or src
        if not src or not os.path.exists(src): continue
        try:
            import shutil; shutil.copyfile(src, dst); made += 1
        except OSError as e: log.info("couldn't put a cover by %s: %s", p, e)
    return made

def _season_cover(item_id, season, url):
    p = os.path.join(covers_dir(), f"{item_id}-s{season}.jpg")
    if os.path.exists(p): return p
    raw = L.fetch_bytes(url)
    if not raw: return None
    os.makedirs(covers_dir(), exist_ok=True)
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((600, 900)); im.save(p, "JPEG", quality=88)
    except Exception:
        with open(p, "wb") as fh: fh.write(raw)
    return p

def _away():
    """listening and watching is heavy work: on its own she only does it while you've stepped away (Listen & watch does it now)"""
    try:
        import speed; return "stepped away" in speed.why()
    except Exception: return False

def _by_ear_and_eye(it):
    """identify the record's first file by watching/listening, then look it up under the name that gives"""
    try:
        from tools import identify as ID
        r = ID.identify(it["files"][0]["path"])
    except Exception: log.exception("listening/watching"); r = None
    if not r: return None
    try:
        if it["kind"] == "album" and r.get("artist"):
            d = L.album_details(r["artist"], r.get("album") or "") if r.get("album") else None
            d = d or {"artist": r["artist"], "album": r.get("album") or it["title"]}
        elif r.get("kind") == "show" or it["kind"] == "show": d = L.show_details(r.get("name") or it["title"])
        else: d = L.film_details(r["name"], r.get("year"))
    except Exception: d = None
    if d: d = dict(d, how=r.get("how"))
    log.info("identified %s by %s", it["title"], r.get("how"))
    return d

def get_cover(item_id, url):
    """download the cover into logs/covers/<id>.jpg (her copy, for the Library tab)"""
    raw = L.fetch_bytes(url)
    if not raw or len(raw) < 500: return None
    os.makedirs(covers_dir(), exist_ok=True)
    p = os.path.join(covers_dir(), f"{item_id}.jpg")
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((600, 900)); im.save(p, "JPEG", quality=88)
    except Exception:
        with open(p, "wb") as f: f.write(raw)
    with _lock, _db() as con: con.execute("UPDATE items SET cover=? WHERE id=?", (p, item_id))
    return p

def gather(limit=None):
    """look up everything not known yet (new, and failed ones after a while; unknown ones after a week)"""
    if _state["running"]: return
    _state.update(running=True, stop=False, done=0)
    try:
        with _lock, _db() as con:
            ids = [i for (i,) in con.execute("SELECT id FROM items WHERE status='new' OR (status='failed' AND checked<?) "
                                             "OR (status='unknown' AND checked<?) ORDER BY added",
                                             (time.time() - 3600, time.time() - 7 * 86400)).fetchall()]
        _state["todo"] = len(ids[:limit] if limit else ids)
        for i in (ids[:limit] if limit else ids):
            if _state["stop"]: break
            _pause()
            it = get(i)
            if not it: continue
            _state["doing"] = it["title"]
            look_up(i); _state["done"] += 1
    finally:
        _state.update(running=False, doing="")
        _changed()

def status():
    c = counts()
    with _lock, _db() as con:
        left = con.execute("SELECT COUNT(*) FROM items WHERE status IN ('new','failed')").fetchone()[0]
        unknown = con.execute("SELECT COUNT(*) FROM items WHERE status='unknown'").fetchone()[0]
        ask = con.execute("SELECT COUNT(*) FROM items WHERE status='ask'").fetchone()[0]
    return dict(_state, counts=c, left=left, unknown=unknown, ask=ask)

def _loop():
    time.sleep(120)                                                      # let her start up (and you get going) first
    while True:
        if C.get("library.gather", True):
            try:
                from tools import title_index as TI
                if C.get("library.title_list", True) and (not TI.ready() or (TI.age_days() or 0) > 30) and not TI.status()["building"]:
                    _tell("Getting my list of every movie and TV show (about 250 MB, once a month), so I know what your files are "
                          "without searching. You can keep using me meanwhile.")
                    msg = TI.build(); _tell(msg)
                before = status()["ask"]
                scan(); gather()
                after = status()["ask"]
                if after > before:
                    _tell(f"I'm not sure what {after} thing{'s' * (after != 1)} in your library {'are' if after != 1 else 'is'}: they're "
                          "on the Library tab under Needs you, with my best guesses. Pick one, or type the right title.")
            except Exception: log.exception("library gathering")
        for _ in range(int(C.get("library.every_minutes", 60)) * 6):
            time.sleep(10)
            if _state.get("now"): _state["now"] = False; break

def start():
    threading.Thread(target=_loop, name="library", daemon=True).start()

def now():
    """scan and look up straight away (the Library tab's Look now button)"""
    _state["now"] = True
    if not _state["running"]: threading.Thread(target=lambda: (scan(), gather()), name="library now", daemon=True).start()

def stop(): _state["stop"] = True

# ---------------------------------------------------------------- your corrections
FIXABLE = {"name", "year", "rating", "genres", "runtime", "directors", "cast", "series", "order", "artist", "album", "genre", "description"}

def fix(item_id, **fields):
    """your word on it (title, year, rating, genres…): kept separately, it wins over what she looks up, and the sorting skills
    use it too (a rating you set here is the rating the cartoon sort goes by)"""
    it = get(item_id)
    if not it: return None
    mine = dict(it["fixed"])
    for k, v in fields.items():
        if k not in FIXABLE: continue
        if v in (None, "", []): mine.pop(k, None)
        else: mine[k] = v
    with _lock, _db() as con: con.execute("UPDATE items SET fixed=? WHERE id=?", (json.dumps(mine), item_id))
    if it["kind"] == "movie" and ("rating" in fields or "genres" in fields):
        _tell_sorting(it, mine)
    _changed(); return get(item_id)

def _tell_sorting(it, mine):
    """the cartoon and genre sorts read your ratings and genres from their own lists: keep them the same"""
    title = mine.get("name") or it["view"].get("name") or it["title"]
    try:
        if mine.get("rating"):
            from tools import cartoons
            r = str(mine["rating"]).upper()
            kind = "family" if r in ("G", "PG") else "adult" if r in ("PG-13", "R", "NC-17") else None
            if kind: cartoons.set_movie_rating(title, kind)
        if mine.get("genres"):
            from tools import movie_genres
            movie_genres.set_movie_genre(title, (mine["genres"] or [""])[0])
    except Exception: log.exception("telling the sorts about a fix")

def search_again(item_id, title, year=None):
    """'that's the wrong movie': look it up again under the name (and year) you give"""
    return look_up(item_id, title=title, year=year)

def facts_for(title, year=None):
    """the record for a movie title (your fixes included), for the sorting skills: view dict or None"""
    key = f"movie|{norm(title)}|{year or ''}"
    with _lock, _db() as con:
        r = con.execute(f"SELECT {COLS} FROM items WHERE key=? OR (kind='movie' AND title=?)", (key, title)).fetchone()
    return _row(r)["view"] if r else None

def _tell(text):
    for fn in list(notices):
        try: fn(text)
        except Exception: pass

def _changed():
    for fn in list(listeners):
        try: fn()
        except Exception: pass

# ---------------------------------------------------------------- a skill: ask her about your library
@tool("search_library", "Look in the user's library catalog (movies, TV shows, music she has found and looked up): titles, "
      "years, ratings, genres, runtime, cast, which files. Use it for 'what PG movies do I have', 'do I have Shrek 2', 'how "
      "many seasons of X', 'what albums by Y'.",
      {"type": "object", "properties": {"text": {"type": "string", "description": "words to find (title, actor, genre, artist…); empty = everything"},
                                        "kind": {"type": "string", "enum": ["", "movie", "show", "album"]},
                                        "rating": {"type": "string", "description": "optional: G, PG, PG-13, R"}}, "required": []})
def search_library(text="", kind="", rating=""):
    rows = items(kind or None, text)
    if rating: rows = [r for r in rows if str(r["view"].get("rating") or "").upper() == rating.upper()]
    if not rows: return "Nothing like that in the library yet." + ("" if counts() else " (The library hasn't been gathered yet.)")
    out = []
    for r in sorted(rows, key=lambda r: (r["kind"], (r["view"].get("name") or r["title"]).lower()))[:80]:
        v = r["view"]
        if r["kind"] == "movie":
            out.append(f"{v.get('name') or r['title']} ({v.get('year') or r['year'] or '?'}) · {v.get('rating') or 'no rating'} · "
                       f"{', '.join(v.get('genres') or []) or 'no genre'}" + (f" · {v['runtime']} min" if v.get("runtime") else ""))
        elif r["kind"] == "show":
            seasons = sorted({f.get("season") for f in r["files"] if f.get("season") is not None})
            out.append(f"{v.get('name') or r['title']} · {len(r['files'])} episodes in {len(seasons)} season(s)")
        else:
            out.append(f"{v.get('artist') or '?'} - {v.get('album') or r['title']} ({v.get('year') or '?'}) · {len(r['files'])} songs")
    return f"{len(rows)} found" + (" (first 80)" if len(rows) > 80 else "") + ":\n" + "\n".join(out)
