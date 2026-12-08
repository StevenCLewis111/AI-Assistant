"""
tidy.py: the whole media job in one go, used by the Tidy media page (and the tidy_media skill). It doesn't need her brain.

    1. scan a folder for videos and music
    2. find out what each one is: the file name (Show.S01E05.DVDrip.mkv, Pokemon S01M01.avi, Movie (2016).mp4,
       01 - Artist - Song [320kbps].flac), the music file's own tags, and lookups online (TVmaze, Wikidata, MusicBrainz;
       TMDB too if you've added a key)
    3. plan short, clean names and folders:
         TV Shows\\<Genre>\\<Show>\\Season 01\\<Show> - S01E05 - <Episode title>.mp4
         TV Shows\\<Genre>\\<Show>\\Season 01\\<Show> - S01M01.mp4          (a show's movie, after that season's episodes)
         Movies\\<Genre>\\<Title (Year)>\\<Title (Year)>.mp4
         Music\\<Genre>\\<Artist>\\<Artist> - <Song>.mp3
    4. after you press Do it: move and rename, convert to mp4 / mp3, check each new file plays the whole length,
       and only then send the original to the Recycle Bin (nothing is deleted for good)
    5. a report: missing episodes and seasons, a show's movies, other movies in the same series, what wasn't recognised

    p = plan(folder, opts, progress)      opts: see OPTIONS
    run(p, job)                           does it (inside a background job)
"""
import os, re, json, time, shutil
import config as C, logs
from router import tool, Skip
import router
from tools.safe_paths import resolve, NotAllowed
from tools import media as M, organize as O, lookup as L, retro_tv as RT

log = logs.get(__name__)
MUSIC = {".mp3", ".flac", ".m4a", ".wav", ".ogg", ".opus", ".wma", ".aac", ".aiff", ".aif", ".ape", ".alac", ".wv", ".mka"}
OPTIONS = {"videos": True, "music": True, "genres": True, "video_to_mp4": True, "music_to_mp3": True, "recycle": True,
           "only_unplayable": True,                       # convert only what the Retro TV Emulator can't play (retro_tv.py)
           "keep_quality": False, "library": "",
           "height": None,                                # 720 etc.: videos bigger than this are made this size (never bigger)
           "delete_to": ""}                               # originals go to this folder instead of the Recycle Bin
SERIES_MOVIE = re.compile(r"^(.*?)[ ._-]+S(\d{1,2})[ ._-]?M(\d{1,3})(?![0-9])", re.I)
JUNKWORDS = re.compile(r"[\[(](?:official\s*(?:music\s*)?video|official\s*audio|lyrics?(?:\s*video)?|audio|hd|hq|4k|\d{3}\s*kbps|"
                       r"explicit|clean|visualizer|remaster(?:ed)?(?:\s*\d{4})?|\d{4}\s*remaster(?:ed)?)[\])]", re.I)

def opts_of(o): return dict(OPTIONS, **(o or {}))

# ---------------------------------------------------------------- what is this video?
def video(path):
    """dict(kind=episode|seriesmovie|movie, name, year, season, episodes, ep_title, genre, show, related, quality) or None"""
    base = os.path.splitext(os.path.basename(path))[0]
    m = SERIES_MOVIE.match(base.replace("_", " "))
    if m:
        p = {"kind": "seriesmovie", "title": re.sub(r"[._]", " ", m.group(1)).strip(" -"), "year": None, "season": int(m.group(2)),
             "episodes": [int(m.group(3))], "quality": (M.QUALITY.search(base).group(1).lower() if M.QUALITY.search(base) else "")}
    else:
        p = M.parse(path)
        if not p: return None
    if p["kind"] in ("episode", "seriesmovie"):
        s = M.show_info(p["title"], p["year"])
        if s:
            ep = ""
            if p["kind"] == "episode" and len(p["episodes"]) == 1:
                ep = next((e[2] for e in s["episodes"] if e[0] == p["season"] and e[1] == p["episodes"][0]), "") or ""
            return dict(p, name=s["name"], genre=M.nice_genre(s["genres"]), show=s, ep_title=ep, related=[])
        w = L.series(p["title"])
        name = (w or {}).get("name") or (p["title"].title() if p["title"].islower() else p["title"])
        return dict(p, name=name, genre=M.nice_genre((w or {}).get("genres")), show=None, ep_title="", related=[], unknown=not w)
    t = M.movie_info(p["title"], p["year"])                              # TMDB, if there's a key
    w = L.film(p["title"], p["year"])                                    # Wikidata: genres and the rest of its series
    if not t and not w: return None                                      # not a movie anyone knows: a home video
    genres = (t or {}).get("genres") or (w or {}).get("genres")
    return dict(p, name=t["title"] if t else w["name"], year=(t or {}).get("year") or (w or {}).get("year") or p["year"],
                genre=M.nice_genre(genres), show=None, ep_title="", related=(w or {}).get("related") or [], series=(w or {}).get("series"))

# ---------------------------------------------------------------- what is this song?
def _tags(path):
    """the song's own tags (artist, title, album, genre): mutagen first, FFmpeg for anything it can't read (wav, wma…)"""
    try:
        import mutagen
        f = mutagen.File(path, easy=True)
        if f and f.tags:
            g = lambda k: (f.tags.get(k) or [""])[0].strip()
            t = {"artist": g("albumartist") or g("artist"), "title": g("title"), "album": g("album"), "genre": g("genre"),
                 "track": g("tracknumber")}
            if t["title"]: return t
    except Exception: pass
    try:
        import subprocess
        from tools import convert as V
        r = subprocess.run([V.ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace", creationflags=V.NO_WINDOW)
        meta = {}
        for line in r.stderr.splitlines():
            m = re.match(r"\s{4}(\w+)\s*:\s*(.+)$", line)
            if m: meta.setdefault(m.group(1).lower(), m.group(2).strip())
        return {"artist": meta.get("album_artist") or meta.get("artist", ""), "title": meta.get("title", ""), "album": meta.get("album", ""), "genre": meta.get("genre", "")}
    except Exception: return {}

def _from_name(path):
    """'01 - Artist - Song (Official Video) [320kbps]' -> (artist, song); the folder names help when the file name is just a song"""
    base = os.path.splitext(os.path.basename(path))[0].replace("_", " ")
    base = JUNKWORDS.sub("", base); base = re.sub(r"\s+", " ", base).strip(" -.")
    from tools.name_tags import strip_release
    base = strip_release(base, kind="music")                                          # 320kbps, FLAC, 24bit, (Radio Edit)…
    base = re.sub(r"^\d{1,2}\s*[-.]\s*\d{1,3}\s*[-.)]\s*(?=\D)", "", base)                    # disc-track: "1-05 - "
    base = re.sub(r"^\d{1,3}\s*[-.)]\s*|^\d{1,3}\s+(?=\D)", "", base).strip()            # track numbers
    parts = [x.strip() for x in re.split(r"\s+[-–—]\s+", base) if x.strip()]
    if len(parts) >= 2: return parts[0], " - ".join(parts[1:])
    parent = os.path.basename(os.path.dirname(path)); grand = os.path.basename(os.path.dirname(os.path.dirname(path)))
    artist = grand if parent and grand and grand.lower() not in ("music", "downloads", "desktop", "documents") else ""
    return artist, base

def song(path):
    """dict(artist, title, album, genre, sure) for a music file"""
    t = _tags(path); a2, t2 = _from_name(path)
    artist, title = t.get("artist") or a2, t.get("title") or t2
    found = L.song(artist, title) if title else None
    track = _track_no(t.get("track"), path)
    out = ({"artist": found["artist"], "title": found["title"], "album": found.get("album") or t.get("album"),
            "genre": found.get("genre") or L.music_genre([t.get("genre", "")]) or "Unsorted", "sure": True} if found else
           {"artist": artist or "Unknown Artist", "title": title, "album": t.get("album"),
            "genre": L.music_genre([t.get("genre", "")]) or "Unsorted", "sure": False})
    alb = None
    if out.get("album"):                                               # the album's proper name and this song's number on it
        try: alb = L.album_details(out["artist"], out["album"])
        except Exception: alb = None
    if alb:
        out["album"] = alb["album"]
        hit = next((n for _, n, tt in alb["tracks"] if _same_song(tt, out["title"])), None)
        if hit: track = hit
        name = next((tt for _, n, tt in alb["tracks"] if _same_song(tt, out["title"])), None)
        if name: out["title"] = name
        out["cover_url"] = alb.get("cover_url")
    out["track"] = track
    return out

def _same_song(a, b):
    n = lambda x: re.sub(r"[^a-z0-9]+", "", (x or "").lower())
    return bool(n(a)) and n(a) == n(b)

def _track_no(tag, path):
    """the track number: the tag ('5' or '5/12'), else a number at the start of the file name ('05 - Song.mp3')"""
    m = re.match(r"\s*(\d{1,3})", str(tag or ""))
    if m and int(m.group(1)): return int(m.group(1))
    m = re.match(r"\s*(?:\d-)?(\d{1,3})\s*[-.)\s]", os.path.basename(path))
    return int(m.group(1)) if m and 0 < int(m.group(1)) < 200 else None

# ---------------------------------------------------------------- a film series: which number is this one (release order)
SERIES_WORDS = re.compile(r"\s*(?:\((?:film\s+series|franchise|series|films)\)|film\s+series|franchise|trilogy|tetralogy|"
                          r"saga|collection|series|films|cinematic\s+universe)\s*$", re.I)

def series_number(info):
    """(n, series name) for a film in a series of two or more, numbered by release order; (None, None) otherwise"""
    rel = info.get("related") or []
    if not info.get("series") or len(rel) < 2 or not C.get("media.number_series", True): return None, None
    me = (info.get("name") or "").lower()
    order = sorted(rel, key=lambda r: (r[1] or 9999, r[0].lower()))
    for i, (n, y) in enumerate(order, 1):
        if n.lower() == me or (info.get("year") and y == info.get("year") and _same_song(n, info.get("name"))):
            name = SERIES_WORDS.sub("", info["series"]).strip() or info["series"]
            return i, name
    return None, None

# ---------------------------------------------------------------- the plan
def _unique(dest, taken):
    root, ext = os.path.splitext(dest); n, d = 2, dest
    while os.path.normcase(d) in taken or (os.path.exists(d)):
        d = f"{root} ({n}){ext}"; n += 1
    taken.add(os.path.normcase(d)); return d

def plan(folder, opts=None, progress=lambda text, pct: None):
    o = opts_of(opts)
    folder = resolve(folder)
    lib = resolve(o["library"]) if o["library"] else folder
    items, notes, unknown, taken = [], [], [], set()
    files = list(O.all_files(folder, skip_dirs=(O.TO_DELETE,)))
    vids = [f for f in files if os.path.splitext(f)[1].lower() in M.VIDEO] if o["videos"] else []
    songs = [f for f in files if os.path.splitext(f)[1].lower() in MUSIC] if o["music"] else []
    total = max(1, len(vids) + len(songs)); done = 0
    shows, movies, series_genre = {}, [], {}
    plan_titles = []                                                     # every movie's name here (two the same: years)
    for path in vids:
        try:
            g = M.parse(path)
            if g and g["kind"] == "movie": plan_titles.append(g["title"])
        except Exception: pass
    for path in vids:
        done += 1; progress(f"looking up {os.path.basename(path)}", 100 * done / total)
        if "sample" in os.path.basename(path).lower() and os.path.getsize(path) < 300 * 2**20:
            items.append({"src": path, "kind": "junk", "label": "sample clip"}); continue
        try: info = video(path)
        except Exception as e: log.warning("lookup %s: %s", path, e); info = None
        if not info: unknown.append(path); continue
        ext = os.path.splitext(path)[1].lower()
        conv = "mp4" if o["video_to_mp4"] and ext != ".mp4" and (not o["only_unplayable"] or RT.needs_converting(path)) else None
        shrink = None
        if o.get("height"):                                             # the size you picked: bigger videos are made smaller
            try:
                from tools import convert as V
                h = V.probe(path).get("height") or 0
                if h > o["height"]: shrink = o["height"]; conv = "mp4"
            except Exception as e: log.warning("size of %s: %s", path, e)
        q = f" [{info['quality']}]" if o["keep_quality"] and info.get("quality") else ""
        genre = [M.clean(info["genre"] or "Unsorted")] if o["genres"] else []
        if info["kind"] in ("episode", "seriesmovie"):                 # the emulator's layout: Show\Show Season 1\Show S01E05 - Title
            show = M.clean(info["name"]); season = info["season"]
            code = f"S{season:02d}M{info['episodes'][0]:02d}" if info["kind"] == "seriesmovie" else M.ep_code(season, info["episodes"])
            ep_title = M.clean(info["ep_title"]) if info.get("ep_title") else ""
            base = (RT.season_movie_name(show, season, info["episodes"][0], title=ep_title) if info["kind"] == "seriesmovie"
                    else RT.episode_name(show, season, info["episodes"], ep_title)) + q
            d = os.path.join(lib, "TV Shows", *genre, show, RT.season_folder(show, season))
            sh = shows.setdefault(show.lower(), {"name": show, "info": info.get("show"), "have": set(), "movies": [], "genre": info["genre"]})
            if info["kind"] == "seriesmovie": sh["movies"].append((season, info["episodes"][0]))
            else: sh["have"].update((season, e) for e in info["episodes"])
            label = f"{show} {code}"
        else:
            title = RT.movie_name(info["name"], info.get("year"), plan_titles)      # the year only when two share the name
            n, series = series_number(info)
            if n:                                                       # a film series: '<Series> Movies\01. Title (Year)', in release order
                g = series_genre.setdefault(series.lower(), genre)       # (the whole series in one genre folder)
                d = os.path.join(lib, "Movies", *g, M.clean(f"{series} Movies")); base = RT.numbered(n, M.clean(title)) + q
            else:
                base = M.clean(title) + q; d = os.path.join(lib, "Movies", *genre, M.clean(title))
            label = title
            movies.append(info)
        dest = os.path.join(d, base + ext)
        final = os.path.join(d, base + "." + conv) if conv else dest
        if os.path.normcase(dest) != os.path.normcase(path): dest = _unique(dest, taken)
        items.append({"src": path, "kind": info["kind"], "dest": dest, "final": final, "convert": conv, "label": label, "height": shrink})
        stem = os.path.splitext(os.path.basename(path))[0].lower()                    # subtitles that belong to it
        for e in os.scandir(os.path.dirname(path)):
            if e.is_file() and os.path.splitext(e.name)[1].lower() in M.SUBS and e.name.lower().startswith(stem):
                items.append({"src": e.path, "kind": "subtitle", "dest": _unique(os.path.join(d, base + e.name[len(stem):]), taken), "label": "subtitles"})
    artists = {}
    for path in songs:
        done += 1; progress(f"looking up {os.path.basename(path)}", 100 * done / total)
        try: s = song(path)
        except Exception as e: log.warning("lookup %s: %s", path, e); s = None
        if not s or not s["title"]: unknown.append(path); continue
        ext = os.path.splitext(path)[1].lower()
        conv = "mp3" if o["music_to_mp3"] and ext != ".mp3" and (not o["only_unplayable"] or RT.needs_converting(path)) else None
        artist = M.clean(s["artist"]) or "Unknown Artist"; title = M.clean(s["title"])
        album = M.clean(s.get("album") or "") or "Singles"
        d = os.path.join(lib, "Music", *([M.clean(s["genre"])] if o["genres"] else []), artist, album)      # Artist\Album\01 - Song
        dest = os.path.join(d, (f"{int(s['track']):02d} - " if s.get("track") and C.get("media.track_numbers", True) else "") + f"{title}{ext}")
        if os.path.normcase(dest) != os.path.normcase(path): dest = _unique(dest, taken)
        items.append({"src": path, "kind": "song", "dest": dest, "convert": conv, "label": f"{artist} - {title}", "tags": s})
        artists.setdefault(s["genre"], set()).add(artist)
        if not s["sure"]: notes.append(f"guessed: {os.path.basename(path)} -> {artist} - {title}")
    return {"id": time.strftime("%Y%m%d-%H%M%S"), "root": folder, "library": lib, "opts": o, "items": items, "unknown": unknown,
            "notes": notes, "report": report(shows, movies, artists, unknown, folder)}

# ---------------------------------------------------------------- the report
def report(shows, movies, artists, unknown, folder):
    today = time.strftime("%Y-%m-%d"); lines = []
    for sh in sorted(shows.values(), key=lambda s: s["name"].lower()):
        info = sh["info"]; head = f"{sh['name']} ({sh['genre'] or 'Unsorted'})"
        if not info: lines.append(f"{head}: not on TVmaze, so I can't check for missing episodes."); continue
        aired = {(e[0], e[1]) for e in info["episodes"] if e[3] and e[3] <= today and (e[0] or 0) > 0}
        missing = sorted(aired - sh["have"]); seasons = sorted({s for s, _ in aired}); have_s = {s for s, _ in sh["have"]}
        whole = [s for s in seasons if s not in have_s]
        part = {}
        for s, e in missing:
            if s not in whole: part.setdefault(s, []).append(e)
        status = "ended" if info.get("status") == "Ended" else "still running"
        msg = f"{head}, {status}: you have {len(sh['have'])} of {len(aired)} episodes."
        if whole: msg += " Missing whole season" + ("s " if len(whole) > 1 else " ") + ", ".join(str(s) for s in whole) + "."
        for s, eps in sorted(part.items()): msg += f" Season {s} is missing {M.ranges(eps)}."
        if not missing: msg += " Complete!"
        if sh["movies"]: msg += " Its movies you have: " + ", ".join(f"S{s:02d}M{n:02d}" for s, n in sorted(sh["movies"])) + "."
        if info.get("next") and info["next"][3]: msg += f" Next episode: S{info['next'][0]:02d}E{info['next'][1]:02d} on {info['next'][3]}."
        lines.append(msg)
    have = {(m["name"].lower(), m.get("year")) for m in movies}; done_series = set()
    for m in sorted(movies, key=lambda m: (m["name"].lower(), m.get("year") or 0)):
        ser = m.get("series")
        if not ser or ser in done_series or not m.get("related"): continue
        done_series.add(ser)
        others = [(n, y) for n, y in m["related"] if (n.lower(), y) not in have and n.lower() not in {h[0] for h in have}]
        if others: lines.append(f"{ser}: you have {m['name']}; also in the series: " + ", ".join(f"{n} ({y})" if y else n for n, y in others) + ".")
    if artists: lines.append("Music: " + ", ".join(f"{g or 'Unsorted'} ({len(a)} artist{'s' * (len(a) != 1)})" for g, a in sorted(artists.items(), key=lambda x: str(x[0]))) + ".")
    if unknown: lines.append(f"I didn't recognise {len(unknown)} file{'s' * (len(unknown) != 1)} (left where they are): "
                             + ", ".join(os.path.basename(u) for u in unknown))
    return lines

def summary(p):
    """the plan in words, for showing before anything happens"""
    it = p["items"]; o = p["opts"]
    n = lambda k: sum(1 for i in it if i["kind"] == k)
    conv = sum(1 for i in it if i.get("convert"))
    many = lambda k, one, more: f"{n(k)} {one if n(k) == 1 else more}"
    out = ["I found " + ", ".join([many("episode", "episode", "episodes"), many("seriesmovie", "show movie", "show movies"),
                                   many("movie", "movie", "movies")]) + " and " + many("song", "song", "songs") + "."]
    if conv: out.append(f"I'll convert {conv} file{'s' * (conv != 1)} to mp4 / mp3" + ((", check each one, then move the originals to " + (o.get("delete_to") or "the Recycle Bin") + ".") if o["recycle"] else " (the originals stay)."))
    if n("junk"): out.append(f"{n('junk')} sample clip{'s' * (n('junk') != 1)} go to the Recycle Bin." if o["recycle"] else "")
    if p["unknown"]: out.append(f"{len(p['unknown'])} file{'s' * (len(p['unknown']) != 1)} I didn't recognise stay where they are.")
    out.append(f"Everything goes into {p['library']}.")
    return " ".join(x for x in out if x)

def lines(p, limit=None):
    """'old name -> new place' for each file"""
    out = []
    for i in p["items"][:limit]:
        if i["kind"] == "junk": out.append(f"{os.path.basename(i['src'])}  ->  Recycle Bin (sample)"); continue
        new = i.get("final") or (os.path.splitext(i["dest"])[0] + "." + i["convert"] if i.get("convert") else i["dest"])
        out.append(f"{os.path.basename(i['src'])}  ->  {O._rel(p['library'], new)}")
    return out

# ---------------------------------------------------------------- doing it
def _plays(path, duration):
    try:
        from tools.swap import plays_to_the_end
        return plays_to_the_end(path, duration)
    except Exception: return True

def recycle(path, lib, p=None):
    """to your delete folder if you picked one; else the Recycle Bin (Send2Trash); without it, into a 'To delete' folder"""
    to = (p or {}).get("opts", {}).get("delete_to")
    if to:
        to = resolve(to); root = (p or {}).get("root") or lib
        rel = os.path.relpath(path, os.path.dirname(root)) if os.path.normcase(path).startswith(os.path.normcase(root)) else os.path.basename(path)
        dest = O.unique(os.path.join(to, rel)); os.makedirs(os.path.dirname(dest), exist_ok=True); shutil.move(path, dest); return to
    try:
        from send2trash import send2trash
        send2trash(os.path.abspath(path)); return "Recycle Bin"
    except ImportError: pass
    except Exception as e: log.warning("recycle %s: %s", path, e)
    dest = O.unique(os.path.join(lib, O.TO_DELETE, os.path.basename(path)))
    os.makedirs(os.path.dirname(dest), exist_ok=True); shutil.move(path, dest); return O.TO_DELETE

def _write_tags(path, s):
    try:
        import mutagen
        f = mutagen.File(path, easy=True)
        if f is None: return
        if f.tags is None: f.add_tags()
        for k, v in (("artist", s.get("artist")), ("title", s.get("title")), ("album", s.get("album")), ("genre", s.get("genre"))):
            if v and v != "Unsorted": f.tags[k] = [v]
        f.save()
    except Exception as e: log.info("tags for %s: %s", path, e)

def run(p, job):
    from tools import convert as V
    o, lib = p["opts"], p["library"]
    moved, problems, converted, recycled = [], [], 0, 0
    work = [i for i in p["items"]]; n = max(1, len(work))
    for k, i in enumerate(work):
        job.check(); job.percent = 100 * k / n; job.message = i.get("label") or os.path.basename(i["src"])
        src = i["src"]
        try:
            if not os.path.exists(src): problems.append(f"{os.path.basename(src)} (gone)"); continue
            if i["kind"] == "junk":
                if o["recycle"]: recycle(src, lib, p); recycled += 1
                continue
            resolve(src); resolve(i["dest"])
            dest = i["dest"]
            if os.path.normcase(src) != os.path.normcase(dest):
                os.makedirs(os.path.dirname(dest), exist_ok=True); dest = O.unique(dest); shutil.move(src, dest); moved.append([src, dest])
            if i.get("convert"):
                final = os.path.splitext(dest)[0] + "." + i["convert"]
                target = final if os.path.normcase(final) != os.path.normcase(dest) else os.path.splitext(dest)[0] + ".new." + i["convert"]
                if os.path.exists(target): target = O.unique(target)
                before = V.probe(dest)["duration"] or 0
                out, how = V.convert_one(job, dest, i["convert"], "normal", share=(k, n), dst=target, height=i.get("height"))
                after = V.probe(out)["duration"] or 0
                if os.path.getsize(out) > 0 and (before == 0 or after >= before * 0.97) and (i["kind"] == "song" or _plays(out, after)):
                    if i["kind"] == "song": _write_tags(out, i.get("tags") or {})
                    converted += 1
                    if o["recycle"]:
                        recycle(dest, lib, p); recycled += 1
                        if out != final and not os.path.exists(final): os.replace(out, final)
                    elif out != final:                                   # the original stays, so the copy keeps a different name
                        os.replace(out, O.unique(os.path.splitext(dest)[0] + f" ({i.get('height')}p)." + i["convert"]))
                else:
                    try: os.remove(out)
                    except OSError: pass
                    problems.append(f"{os.path.basename(dest)} (the new copy didn't check out, so I kept the original)")
            elif i["kind"] == "song": _write_tags(dest, i.get("tags") or {})
        except NotAllowed: problems.append(f"{os.path.basename(src)} (outside the folders I may use)")
        except PermissionError: problems.append(f"{os.path.basename(src)} (in use: close the app playing it and try again)")
        except Exception as e:
            log.exception("tidy %s", src); problems.append(f"{os.path.basename(src)} ({e})")
    removed = []
    for d in sorted({os.path.dirname(s) for s, _ in moved}, key=len, reverse=True):          # folders left empty
        while d and os.path.normcase(d) != os.path.normcase(p["root"]) and d.startswith(p["root"]):
            try:
                rest = os.listdir(d)
                if rest and o["recycle"] and all(os.path.splitext(x)[1].lower() in M.JUNK for x in rest):
                    for x in rest: recycle(os.path.join(d, x), lib, p)
                    rest = []
                if rest: break
                os.rmdir(d); removed.append(d); d = os.path.dirname(d)
            except OSError: break
    if moved:
        os.makedirs(os.path.dirname(O._log_path()), exist_ok=True)
        with open(O._log_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps({"batch": p["id"], "at": time.strftime("%Y-%m-%d %H:%M:%S"), "title": "Tidy media", "root": p["root"],
                                "moves": moved, "removed_dirs": removed}) + "\n")
    path = save_report(p)
    msg = f"Done: {len(moved)} moved and renamed, {converted} converted" + (f", {recycled} originals sent to the Recycle Bin" if recycled else "") + "."
    if problems: msg += f" {len(problems)} problem{'s' * (len(problems) != 1)}: " + "; ".join(problems)
    job.percent = 100; job.message = msg; p["result"] = msg; p["report_file"] = path
    return msg + f" Report: {path}"

def save_report(p):
    out = os.path.join(os.path.expanduser("~"), "Documents", "Scarlett Reports")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"Tidy media {time.strftime('%Y-%m-%d %H%M')}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("Tidy media: " + p["root"] + "\n\n" + summary(p) + "\n\n" + "\n\n".join(p["report"]) + "\n\nWhat went where:\n" + "\n".join(lines(p)) + "\n")
        if p.get("result"): f.write("\n" + p["result"] + "\n")
    return path

# ---------------------------------------------------------------- the skill (for chatting)
# In chat she only sorts and renames unless you ask for more: converting and recycling originals are things you ask for
# ("…and convert the videos to mp4", "…and recycle the originals"). Your last choices are remembered (settings "tidy").
CHAT_DEFAULTS = dict(OPTIONS, video_to_mp4=False, music_to_mp3=False, recycle=False)
_plans = {}

def _flag(v):
    return v if isinstance(v, bool) else (None if v in (None, "") else str(v).strip().lower() in ("true", "yes", "1", "on"))

def _opts(videos=None, music=None, genres=None, convert_videos=None, convert_music=None, recycle_originals=None,
          keep_quality=None, library=None, size=None, delete_to=None):
    o = dict(CHAT_DEFAULTS)
    for k, v in (("videos", videos), ("music", music), ("genres", genres), ("video_to_mp4", convert_videos),
                 ("music_to_mp3", convert_music), ("recycle", recycle_originals), ("keep_quality", keep_quality)):
        f = _flag(v)
        if f is not None: o[k] = f
    if library: o["library"] = str(library)
    if size:
        from tools import convert as V
        o["height"] = V.height_of(size)
    if delete_to: o["delete_to"] = str(delete_to)
    if not (o["video_to_mp4"] or o["music_to_mp3"] or o["height"]): o["recycle"] = False           # nothing converted, so no originals to recycle
    return o

def _key(folder, o): return (os.path.normcase(resolve(folder)), json.dumps(o, sort_keys=True))

def _preview(folder, **kw):
    o = _opts(**kw); p = plan(folder, o); _plans[_key(folder, o)] = p
    movable = [i for i in p["items"] if i.get("dest")]
    rows = [{"src": i["src"], "dst": i["dest"], "why": " · ".join(x for x in (i.get("label", ""),
             (f"→ {i['height']}p mp4" if i.get("height") else f"→ {i['convert']}" if i.get("convert") else "")) if x), "_item": i}
            for i in movable]
    for u in p["unknown"]:                                               # everything in the folder shows: rename these yourself
        rows.append({"src": u, "dst": u, "why": "not sure what this is: double-click to name it, then tick it", "skip": True,
                     "_item": {"src": u, "kind": "other", "dest": u, "label": os.path.basename(u)}})
    def put_back(kept):
        for r in kept:
            if r["_item"]["kind"] == "other" and r["_item"] not in p["items"]: p["items"].append(r["_item"])
        keep = {id(r["_item"]) for r in kept}
        for r in kept: r["_item"]["dest"] = r["dst"]
        p["items"][:] = [i for i in p["items"] if not i.get("dest") or id(i) in keep]
    router.review_rows(rows, put_back, root=p.get("library") or folder)
    if not p["items"]: raise Skip(f"I didn't find any videos or music I recognise in {folder}.")
    extra = [w for w, on in (("convert what Retro TV can't play to mp4", o["video_to_mp4"]),
                             (f"make videos bigger than {o['height']}p into {o['height']}p", o["height"]),
                             ("convert music to mp3", o["music_to_mp3"]),
                             (f"move the originals to {o['delete_to']}" if o["delete_to"] else "send the originals to the Recycle Bin", o["recycle"])) if on]
    return ("Tidy your media?" + (" (and " + ", ".join(extra) + ")" if extra else " (sort and rename only; nothing is converted)") +
            "\n\n" + summary(p) + "\n\n" + "\n".join(lines(p, 12)) + ("\n…" if len(p["items"]) > 12 else "") +
            ("\n\n" + "\n".join(p["report"]) if p["report"] else ""))

B = lambda d: {"type": "boolean", "description": d}
@tool("tidy_media", "Sort a folder of TV shows, movies and music: look each one up online, rename to short clean names, put TV into "
      "Show > Season folders and everything into genre folders, and report missing episodes and related movies. Converting "
      "(to mp4 / mp3) and recycling the originals only happen if the user asks. Shows the whole plan and waits for the user's OK.",
      {"type": "object", "properties": {
          "folder": {"type": "string", "description": "the folder to tidy (a path, or downloads / videos / music …)"},
          "videos": B("include TV shows and movies (default true)"), "music": B("include music (default true)"),
          "genres": B("put things into genre folders (default true)"),
          "convert_videos": B("also convert videos to mp4 (only if the user asks)"),
          "convert_music": B("also convert music to mp3 (only if the user asks)"),
          "recycle_originals": B("send the originals to the Recycle Bin after converting (only if the user asks)"),
          "keep_quality": B("keep [1080p] etc. in the names (default false)"),
          "library": {"type": "string", "description": "put the sorted library in another folder (default: the same folder)"},
          "size": {"type": "string", "enum": ["", "1080p", "720p", "480p"], "description": "optional: make bigger videos this size (never bigger)"},
          "delete_to": {"type": "string", "description": "optional: move originals to this folder (e.g. F:\\Videos\\Delete) instead of the Recycle Bin"}},
       "required": ["folder"]}, dangerous=True, explain=_preview)
def tidy_media(folder, **kw):
    import jobs
    o = _opts(**kw)
    p = _plans.pop(_key(folder, o), None) or plan(folder, o)
    jobs.submit(f"Tidy {os.path.basename(p['root']) or p['root']}", lambda job: run(p, job), kind="tidy")
    return "Started: I'm sorting and renaming" + (" and converting" if o["video_to_mp4"] or o["music_to_mp3"] else "") + \
           " in the background. I'll tell you when it's done, with a report."
