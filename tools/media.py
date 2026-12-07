"""
media.py: Scarlett knows your movies and TV shows.

She reads each video's file name (guessit understands "The.Expanse.S02E05.1080p.mkv", "Arrival (2016).mp4", "3x07" ...),
looks the title up online, and can then
    - sort them by genre:  Movies\\<Genre>\\<Title (Year)>\\<Title (Year)>.mkv
                           TV Shows\\<Genre>\\<Show>\\Season 01\\<Show> - S01E05 - <Episode title>.mkv
      (subtitles move with their video; samples and leftover .nfo/.txt files go to "To delete")
    - write a library report: missing episodes, complete and ended shows, episodes coming up, duplicate copies,
      low-quality files worth upgrading, movie collections you're part-way through, biggest files, and anything unrecognised.

Lookups
    TV shows   TVmaze (free, no key)
    Movies     TMDB (free key: themoviedb.org > Settings > API; paste it into Scarlett's Settings > Movie lookup key).
               With no key she asks her own brain for the genre (marked "guessed"), and collections are skipped.
Results are kept in logs/media_cache.json (TV refreshed weekly, so new episodes show up).
"""
import os, re, json, time, html, threading, urllib.request, urllib.parse, urllib.error
import config as C, logs
from router import tool, Skip
from tools.safe_paths import resolve, NotAllowed
from tools import organize as O

log = logs.get(__name__)
TVMAZE = "https://api.tvmaze.com"
TMDB = "https://api.themoviedb.org/3"
VIDEO = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".webm", ".flv", ".divx"}
SUBS = {".srt", ".ass", ".ssa", ".sub", ".idx", ".vtt"}
JUNK = {".nfo", ".txt", ".url", ".sfv", ".jpg", ".jpeg", ".png", ".md5", ".srr", ".htm", ".html", ".website", ".lnk"}
GENRE_ORDER = ["Anime", "Animation", "Documentary", "Horror", "Sci-Fi", "Fantasy", "Comedy", "Crime", "Action", "Thriller",
               "Mystery", "Romance", "Family", "Children", "Western", "War", "History", "Music", "Sports", "Adventure",
               "Reality", "Talk Show", "Drama"]
GENRE_NAMES = {"Science-Fiction": "Sci-Fi", "Science Fiction": "Sci-Fi", "Action & Adventure": "Action", "Sci-Fi & Fantasy": "Sci-Fi",
               "War & Politics": "War", "Kids": "Children", "TV Movie": "Drama", "Musical": "Music", "Supernatural": "Fantasy",
               "Espionage": "Thriller", "Legal": "Crime", "Medical": "Drama", "Food": "Reality", "Travel": "Documentary",
               "Nature": "Documentary", "Game Show": "Reality"}
BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

_cache, _cache_lock, _last_call = None, threading.Lock(), [0.0]

# ---------------------------------------------------------------- cache + web
def _cache_path(): return C.path("logs", "media_cache.json")

def cache():
    global _cache
    if _cache is None:
        try:
            with open(_cache_path(), encoding="utf-8") as f: _cache = json.load(f)
        except (OSError, ValueError): _cache = {}
    return _cache

def save_cache():
    with _cache_lock:
        os.makedirs(os.path.dirname(_cache_path()), exist_ok=True)
        tmp = _cache_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(cache(), f)
        os.replace(tmp, _cache_path())

def web_json(url, headers=None):
    """GET JSON politely (TVmaze asks for at most ~20 calls per 10 s: we wait 0.5 s between calls). None = not found."""
    wait = 0.5 - (time.time() - _last_call[0])
    if wait > 0: time.sleep(wait)
    _last_call[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": "Scarlett-personal-assistant/0.3", "Accept": "application/json", **(headers or {})})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if e.code == 429: time.sleep(2 + attempt * 3); continue
            raise
    return None

def nice_genre(genres):
    """the one genre folder for a title: the most specific of its genres (Sci-Fi beats Drama)"""
    names = [GENRE_NAMES.get(g, g) for g in genres or []]
    order = C.get("media.genre_order") or GENRE_ORDER
    for g in order:
        if g in names: return g
    return names[0] if names else "Unsorted"

RESERVED = re.compile(r"^(?:con|prn|aux|nul|clock\$|com[0-9¹²³]|lpt[0-9¹²³])$", re.I)

def clean(name):
    """a name Windows will accept: no <>:"/\\|?* , no trailing dot or space, not a device name (CON, AUX, NUL, COM1…),
    and not so long it breaks Explorer (a part of a path stays under 180 characters)"""
    s = re.sub(r"\s+", " ", BAD.sub("", name or "")).strip().rstrip(". ")
    stem = s.split(".")[0].strip()
    if RESERVED.match(stem): s = stem + "_" + s[len(s.split(".")[0]):]
    if len(s) > 180:
        base, dot, ext = s.rpartition(".")
        s = (base[:180 - len(ext) - 1].rstrip(" .") + "." + ext) if dot and len(ext) <= 5 else s[:180].rstrip(" .")
    return s

# ---------------------------------------------------------------- reading file names
def parse(path):
    """what a video file is: dict(kind='episode'|'movie', title, year, season, episodes[], quality) or None"""
    name = os.path.basename(path); parent_name = os.path.basename(os.path.dirname(path))
    try:
        from guessit import guessit
    except ImportError:
        return _parse_simple(name, parent_name)
    g = dict(guessit(name))
    if g.get("type") != "episode" and (not g.get("title") or not g.get("year")):
        par = dict(guessit(parent_name))                                         # "Arrival (2016)\\movie.mkv"
        if par.get("type") != "episode" and par.get("title") and par.get("year"):
            g["title"], g["year"] = par["title"], par["year"]
    eps = g.get("episode"); eps = eps if isinstance(eps, list) else ([eps] if eps is not None else [])
    season = g.get("season"); season = season[0] if isinstance(season, list) else season
    kind = "episode" if g.get("type") == "episode" and season is not None and eps else "movie"
    title = str(g.get("title") or "").strip()
    if title:
        from tools.name_tags import strip_release
        title = strip_release(title)                                                 # anything guessit left in (IMAX, DV…)
    if not title: return None
    if kind == "movie" and g.get("part"): title += f" Part {g['part']}"          # "Dune Part 2", "Deathly Hallows Part 1"
    if kind == "episode" and g.get("country") is not None: title += f" {getattr(g['country'], 'alpha2', g['country'])}"
    return {"kind": kind, "title": title, "year": g.get("year"), "season": season, "episodes": eps,
            "quality": str(g.get("screen_size") or ""), "source": str(g.get("source") or "")}

QUALITY = re.compile(r"(2160p|1080p|720p|576p|480p)", re.I)

def _parse_simple(name, parent_name):
    """a fallback when guessit isn't installed: SxxEyy / 1x02 episodes, 'Title (Year)' movies"""
    q = QUALITY.search(name); q = q.group(1).lower() if q else ""
    m = re.search(r"^(.*?)[ ._-]+s(\d{1,2})[ ._-]?e(\d{1,3})", name, re.I) or re.search(r"^(.*?)[ ._-]+(\d{1,2})x(\d{2,3})", name, re.I)
    if m: return {"kind": "episode", "title": re.sub(r"[._]", " ", m.group(1)).strip(" -"), "year": None, "season": int(m.group(2)),
                  "episodes": [int(m.group(3))], "quality": q, "source": ""}
    for text in (os.path.splitext(name)[0], parent_name):
        y = re.search(r"^(.*?)[ ._(\[]+((?:19|20)\d{2})(?:[ ._)\]]|$)", text)
        if y: return {"kind": "movie", "title": re.sub(r"[._]", " ", y.group(1)).strip(" -"), "year": int(y.group(2)), "season": None,
                      "episodes": [], "quality": q, "source": ""}
    return None

# ---------------------------------------------------------------- looking titles up
def show_info(title, year=None):
    """a TV show from TVmaze (cached a week): name, genres, status, episodes [(season, number, title, airdate)], next episode"""
    key = f"tv:{title.lower()}|{year or ''}"
    hit = cache().get(key)
    if hit and time.time() - hit.get("_at", 0) < 7 * 86400: return hit.get("show")
    q = urllib.parse.quote(f"{title} {year}" if year else title)
    data = web_json(f"{TVMAZE}/singlesearch/shows?q={q}&embed[]=episodes&embed[]=nextepisode")
    show = None
    if data:
        emb = data.get("_embedded") or {}
        nxt = emb.get("nextepisode")
        show = {"id": data["id"], "name": data["name"], "genres": data.get("genres") or [], "status": data.get("status"),
                "premiered": data.get("premiered"), "ended": data.get("ended"), "url": data.get("url"),
                "episodes": [[e.get("season"), e.get("number"), e.get("name"), e.get("airdate")] for e in emb.get("episodes") or []
                             if e.get("number") is not None],
                "next": [nxt.get("season"), nxt.get("number"), nxt.get("name"), nxt.get("airdate")] if nxt else None}
    cache()[key] = {"_at": time.time(), "show": show}; save_cache()
    return show

def _tmdb(path):
    key = C.env("TMDB_API_KEY")
    if not key: return None
    if len(key) > 60: return web_json(f"{TMDB}{path}", {"Authorization": f"Bearer {key}"})          # a read access token
    return web_json(f"{TMDB}{path}{'&' if '?' in path else '?'}api_key={urllib.parse.quote(key)}")   # a v3 API key

def tmdb_genres():
    hit = cache().get("tmdb:genres")
    if hit: return {int(k): v for k, v in hit.items()}
    data = _tmdb("/genre/movie/list?language=en-US") or {}
    g = {x["id"]: x["name"] for x in data.get("genres", [])}
    if g: cache()["tmdb:genres"] = g; save_cache()
    return g

def movie_info(title, year=None):
    """a movie from TMDB (cached): title, year, genres, id. None when there's no key or no match."""
    key = f"movie:{title.lower()}|{year or ''}"
    if key in cache(): return cache()[key]
    if not C.env("TMDB_API_KEY"): return None
    q = f"/search/movie?query={urllib.parse.quote(title)}" + (f"&year={year}" if year else "")
    res = (_tmdb(q) or {}).get("results") or []
    if not res and year: res = (_tmdb(f"/search/movie?query={urllib.parse.quote(title)}") or {}).get("results") or []
    info = None
    if res:
        m = res[0]; names = tmdb_genres()
        info = {"id": m["id"], "title": m.get("title") or title, "year": int((m.get("release_date") or "0")[:4] or 0) or year,
                "genres": [names.get(i, "") for i in m.get("genre_ids") or [] if names.get(i)]}
    cache()[key] = info; save_cache()
    return info

def guess_genres(titles):
    """no TMDB key: ask Scarlett's own brain for each movie's genre (one short question for up to 25 titles)"""
    if not titles: return {}
    import brain
    allowed = [g for g in GENRE_ORDER if g not in ("Anime", "Children", "Talk Show", "Reality")]
    prompt = ("For each movie below, answer with one line: the exact title, then ' | ', then its main genre from this list: "
              + ", ".join(allowed) + ". No other text.\n\n" + "\n".join(titles))
    try:
        text = "".join(v for k, v in brain.chat([{"role": "user", "content": prompt}]) if k == "text")
    except Exception as e:
        log.warning("genre guessing failed: %s", e); return {}
    out = {}
    for line in text.splitlines():
        if "|" in line:
            t, g = [x.strip(" -*•\t") for x in line.split("|", 1)]
            g = next((a for a in allowed if a.lower() == g.lower()), None)
            match = next((x for x in titles if x.lower() == t.lower()), None)
            if g and match: out[match] = g
    return out

def identify(path):
    """a video file -> what it is, looked up: dict(kind, name, year, genre, season, episodes, show, movie, quality, guessed)"""
    p = parse(path)
    if not p: return None
    if p["kind"] == "episode":
        s = show_info(p["title"], p["year"])
        if not s: return dict(p, name=p["title"].title(), genre="Unsorted", show=None, unknown=True)
        return dict(p, name=s["name"], genre=nice_genre(s["genres"]), show=s, unknown=False)
    m = movie_info(p["title"], p["year"])
    if not m and (not p["year"] or C.env("TMDB_API_KEY")): return None    # no database match: a home video, not a movie
    if m: return dict(p, name=m["title"], year=m["year"] or p["year"], genre=nice_genre(m["genres"]), movie=m, unknown=False, guessed=False)
    return dict(p, name=p["title"].title() if p["title"].islower() else p["title"], genre=None, movie=None, unknown=False, guessed=True)

def ep_code(season, eps):
    return f"S{season:02d}" + "-".join(f"E{e:02d}" for e in eps) if len(eps) <= 2 else f"S{season:02d}E{eps[0]:02d}-E{eps[-1]:02d}"

# ---------------------------------------------------------------- sorting into folders
def videos_in(folder):
    return [p for p in O.all_files(folder, skip_dirs=(O.TO_DELETE,)) if os.path.splitext(p)[1].lower() in VIDEO]

def plan_media(folder):
    """the plan for organize_folder(how=media): where every movie and episode (and its subtitles) goes"""
    lib = C.get("media.library") or folder
    try: lib = resolve(lib)
    except NotAllowed as e: raise Skip(str(e))
    plan = O.new_plan("Sort movies and TV shows by genre", folder)
    found, guesses, n = [], [], 0
    for path in videos_in(folder):
        size = os.path.getsize(path)
        if "sample" in os.path.basename(path).lower() and size < 300 * 2**20:
            plan["moves"].append((path, os.path.join(folder, O.TO_DELETE, "Samples", os.path.basename(path)))); continue
        info = identify(path); n += 1
        if not info:
            if len(plan["notes"]) < 8: plan["notes"].append(f"left {os.path.basename(path)} alone (not a movie or show I recognise)")
            continue
        found.append((path, info))
        if info["kind"] == "movie" and info["genre"] is None: guesses.append(f"{info['name']} ({info['year']})" if info["year"] else info["name"])
    guessed = guess_genres(sorted(set(guesses))[:60]) if guesses else {}
    if guesses and not C.env("TMDB_API_KEY"):
        plan["notes"].append("movie genres are my best guess; add a free TMDB key in Settings for exact ones")
    moving_from = {}
    for path, info in found:
        ext = os.path.splitext(path)[1]
        if info["kind"] == "episode":
            if info.get("unknown"): plan["notes"].append(f"TVmaze doesn't know {info['title']!r}") if len(plan["notes"]) < 8 else None
            ep_title = ""
            if info.get("show") and len(info["episodes"]) == 1:
                ep_title = next((e[2] for e in info["show"]["episodes"] if e[0] == info["season"] and e[1] == info["episodes"][0]), "") or ""
            show = clean(info["name"]); code = ep_code(info["season"], info["episodes"])
            base = f"{show} - {code}" + (f" - {clean(ep_title)}" if ep_title else "")
            dest_dir = os.path.join(lib, "TV Shows", info["genre"], show, f"Season {info['season']:02d}")
        else:
            label = f"{info['name']} ({info['year']})" if info["year"] else info["name"]
            genre = info["genre"] or guessed.get(label) or "Unsorted"
            base = clean(label); dest_dir = os.path.join(lib, "Movies", genre, base)
        if info["quality"]: base += f" [{info['quality']}]"                        # keeps the quality visible after renaming
        if not C.get("media.rename", True): base = os.path.splitext(os.path.basename(path))[0]
        dest = os.path.join(dest_dir, base + ext)
        if os.path.normcase(dest) == os.path.normcase(path): continue
        plan["moves"].append((path, dest)); moving_from.setdefault(os.path.dirname(path), []).append(path)
        stem = os.path.splitext(os.path.basename(path))[0].lower()                     # subtitles that belong to this video
        for e in os.scandir(os.path.dirname(path)):
            low = e.name.lower()
            if e.is_file() and os.path.splitext(low)[1] in SUBS and low.startswith(stem):
                plan["moves"].append((e.path, os.path.join(dest_dir, base + e.name[len(stem):])))
        subdir = os.path.join(os.path.dirname(path), "Subs")
        if os.path.isdir(subdir):
            for e in os.scandir(subdir):
                if os.path.splitext(e.name)[1].lower() in SUBS: plan["moves"].append((e.path, os.path.join(dest_dir, "Subs", e.name)))
    planned = {os.path.normcase(s) for s, _ in plan["moves"]}
    for d in moving_from:                                                    # release folders left with only junk -> To delete
        if os.path.normcase(d) == os.path.normcase(folder): continue
        rest = [p for p in O.all_files(d) if os.path.normcase(p) not in planned]
        if rest and all(os.path.splitext(p)[1].lower() in JUNK | SUBS for p in rest):
            for p in rest: plan["moves"].append((p, os.path.join(folder, O.TO_DELETE, "Leftovers", O._rel(folder, p))))
    if not n: plan["notes"].append("no video files in this folder")
    return plan

# ---------------------------------------------------------------- the library report
def ranges(nums):
    nums = sorted(nums); out, start = [], None
    for i, n in enumerate(nums):
        if start is None: start = n
        if i == len(nums) - 1 or nums[i + 1] != n + 1:
            out.append(f"E{start:02d}" if start == n else f"E{start:02d}–E{n:02d}"); start = None
    return ", ".join(out)

def RES(q):
    m = re.match(r"(\d+)", q or ""); return int(m.group(1)) if m else 0

def analyse(folder):
    """everything the report needs, as plain data"""
    today = time.strftime("%Y-%m-%d")
    shows, movies, unknown, files = {}, {}, [], []
    for path in videos_in(folder):
        size = os.path.getsize(path); files.append((size, path))
        info = identify(path)
        if not info or info.get("unknown"): unknown.append(path); continue
        if info["kind"] == "episode":
            s = shows.setdefault(info["show"]["id"], {"show": info["show"], "genre": info["genre"], "have": {}, "size": 0})
            s["size"] += size
            for e in info["episodes"]: s["have"].setdefault((info["season"], e), []).append((path, info["quality"], size))
        else:
            k = (info["movie"] or {}).get("id") or f"{info['name'].lower()}|{info['year']}"
            movies.setdefault(k, {"info": info, "copies": []})["copies"].append((path, info["quality"], size))
    out = {"shows": [], "movies": [], "unknown": unknown, "biggest": sorted(files, reverse=True)[:10],
           "total": sum(s for s, _ in files), "count": len(files), "duplicates": [], "upgrades": [], "collections": []}
    for s in shows.values():
        sh = s["show"]; aired = [(e[0], e[1]) for e in sh["episodes"] if e[3] and e[3] <= today and (e[0] or 0) > 0]
        missing = sorted(set(aired) - set(s["have"]))
        by_season = {}
        for se, ep in missing: by_season.setdefault(se, []).append(ep)
        seasons_total = {}
        for se, ep in aired: seasons_total[se] = seasons_total.get(se, 0) + 1
        whole = [se for se, eps in by_season.items() if len(eps) == seasons_total.get(se)]
        recent = [e for e in sh["episodes"] if e[3] and today >= e[3] >= time.strftime("%Y-%m-%d", time.localtime(time.time() - 30 * 86400))
                  and (e[0], e[1]) in missing]
        out["shows"].append({"name": sh["name"], "genre": s["genre"], "status": sh["status"], "url": sh.get("url"),
                             "have": len(s["have"]), "aired": len(aired), "missing": by_season, "whole_seasons": sorted(whole),
                             "next": sh.get("next"), "recent": recent, "size": s["size"]})
        for (se, ep), copies in s["have"].items():
            if len(copies) > 1: out["duplicates"].append((f"{sh['name']} {ep_code(se, [ep])}", copies))
            best = max(RES(q) for _, q, _ in copies)
            if 0 < best < 720: out["upgrades"].append((f"{sh['name']} {ep_code(se, [ep])}", copies[0][1]))
    have_ids = set()
    for k, m in movies.items():
        i = m["info"]; label = f"{i['name']} ({i['year']})" if i["year"] else i["name"]
        out["movies"].append({"name": label, "genre": i["genre"] or "Unsorted", "copies": m["copies"]})
        if len(m["copies"]) > 1: out["duplicates"].append((label, m["copies"]))
        best = max(RES(q) for _, q, _ in m["copies"])
        if 0 < best < 720: out["upgrades"].append((label, m["copies"][0][1]))
        if i.get("movie"): have_ids.add(i["movie"]["id"])
    if C.env("TMDB_API_KEY"):                                                  # movie series you're part-way through
        seen = {}
        for mid in sorted(have_ids):
            ck = f"tmdb:movie:{mid}"
            det = cache().get(ck) or _tmdb(f"/movie/{mid}") or {}
            cache()[ck] = {"belongs_to_collection": det.get("belongs_to_collection")}
            col = det.get("belongs_to_collection")
            if col and col["id"] not in seen:
                ck2 = f"tmdb:collection:{col['id']}"
                parts = cache().get(ck2) or (_tmdb(f"/collection/{col['id']}") or {}).get("parts") or []
                cache()[ck2] = parts; seen[col["id"]] = (col["name"], parts)
        save_cache()
        for name, parts in seen.values():
            released = [p for p in parts if p.get("release_date") and p["release_date"] <= today]
            got = [p for p in released if p["id"] in have_ids]
            lacking = [f"{p['title']} ({p['release_date'][:4]})" for p in released if p["id"] not in have_ids]
            if lacking: out["collections"].append((name, len(got), len(released), lacking))
    out["shows"].sort(key=lambda s: s["name"].lower()); out["movies"].sort(key=lambda m: m["name"].lower())
    return out

def _gb(n): return f"{n / 2**30:.1f} GB" if n >= 2**30 else f"{n / 2**20:.0f} MB"

def write_report(folder, a):
    e = html.escape
    gen = {}
    for s in a["shows"]: gen.setdefault(s["genre"], [0, 0])[1] += 1
    for m in a["movies"]: gen.setdefault(m["genre"], [0, 0])[0] += 1
    eps = sum(s["have"] for s in a["shows"])
    def section(title, body): return f"<section><h2>{e(title)}</h2>{body}</section>" if body else ""
    missing_rows = "".join(
        f"<tr><td>{e(s['name'])}</td><td>{e(s['status'] or '')}</td><td>{s['have']}/{s['aired']}</td><td>"
        + "<br>".join(f"Season {se}: " + ("<b>whole season</b>" if se in s["whole_seasons"] else e(ranges(eps_)))
                      for se, eps_ in sorted(s["missing"].items())) + "</td></tr>"
        for s in a["shows"] if s["missing"])
    complete = ", ".join(e(s["name"]) + (" (ended)" if s["status"] == "Ended" else "") for s in a["shows"] if not s["missing"])
    coming = "".join(f"<li><b>{e(s['name'])}</b> {ep_code(s['next'][0], [s['next'][1]])} “{e(s['next'][2] or '')}” on {e(s['next'][3] or '?')}</li>"
                     for s in sorted((s for s in a["shows"] if s["next"]), key=lambda s: s["next"][3] or "9"))
    recent = "".join(f"<li><b>{e(s['name'])}</b>: " + ", ".join(f"{ep_code(r[0], [r[1]])} ({r[3]})" for r in s["recent"]) + "</li>"
                     for s in a["shows"] if s["recent"])
    dups = "".join(f"<li><b>{e(n)}</b>: " + "; ".join(f"{e(os.path.basename(p))} ({e(q or '?')}, {_gb(sz)})" for p, q, sz in c) + "</li>"
                   for n, c in a["duplicates"])
    ups = "".join(f"<li>{e(n)} ({e(q)})</li>" for n, q in a["upgrades"])
    cols = "".join(f"<li><b>{e(n)}</b>: you have {g} of {t}. Missing: {e(', '.join(l))}</li>" for n, g, t, l in a["collections"])
    big = "".join(f"<tr><td>{e(os.path.basename(p))}</td><td>{_gb(s)}</td></tr>" for s, p in a["biggest"])
    unk = "".join(f"<li>{e(O._rel(folder, p))}</li>" for p in a["unknown"][:100])
    genres = "".join(f"<tr><td>{e(g)}</td><td>{m}</td><td>{s}</td></tr>" for g, (m, s) in sorted(gen.items(), key=lambda kv: -sum(kv[1])))
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Library report</title><style>
@font-face{{font-family:"Courier Prime";src:url("file:///{C.path('ui','fonts','CourierPrime-Bold.ttf').replace(os.sep,'/')}")}}
body{{background:#11151f;color:#e8e8ec;font:700 15px/1.5 "Courier Prime","Courier New",monospace;margin:0;padding:24px}}
main{{max-width:1100px;margin:auto;background:#1a2033;border:2px solid #22e05a;padding:20px 28px}}
h1,h2{{color:#f5c400;text-decoration:underline;text-underline-offset:4px}} h1{{font-size:26px;margin:0 0 4px}} h2{{font-size:19px;margin:28px 0 8px}}
section{{background:#141a2a;border:1px solid #22e05a;padding:6px 16px 14px;margin-top:16px}}
table{{border-collapse:collapse;width:100%}} td,th{{text-align:left;padding:5px 10px;border-bottom:1px solid #2b3a5c;vertical-align:top}}
th{{color:#9aa0b4}} .muted{{color:#9aa0b4}} li{{margin:3px 0}} b{{color:#fff}} .stat{{display:inline-block;margin:6px 26px 0 0}}
.stat b{{font-size:24px;color:#22e05a;display:block}}</style></head><body><main>
<h1>Library report</h1><div class="muted">{e(folder)} · {time.strftime('%d %B %Y, %H:%M')}</div>
<div><span class="stat"><b>{len(a['movies'])}</b>movies</span><span class="stat"><b>{len(a['shows'])}</b>TV shows</span>
<span class="stat"><b>{eps}</b>episodes</span><span class="stat"><b>{_gb(a['total'])}</b>in total</span></div>
{section("Missing episodes (aired so far)", f"<table><tr><th>Show</th><th>Status</th><th>Have</th><th>Missing</th></tr>{missing_rows}</table>" if missing_rows else "")}
{section("New in the last 30 days, not in your library", f"<ul>{recent}</ul>" if recent else "")}
{section("Coming up", f"<ul>{coming}</ul>" if coming else "")}
{section("Complete shows", f"<p>{complete}</p>" if complete else "")}
{section("Movie series you're part-way through", f"<ul>{cols}</ul>" if cols else "")}
{section("Duplicate copies", f"<ul>{dups}</ul><p class='muted'>Keep the best copy; Scarlett can move the rest to To delete.</p>" if dups else "")}
{section("Worth upgrading (below 720p)", f"<ul>{ups}</ul>" if ups else "")}
{section("By genre", f"<table><tr><th>Genre</th><th>Movies</th><th>Shows</th></tr>{genres}</table>" if genres else "")}
{section("Biggest files", f"<table>{big}</table>" if big else "")}
{section("Not recognised", f"<ul>{unk}</ul>" if unk else "")}
<p class="muted">TV data from TVmaze.com{', movie data from TMDB (this product uses the TMDB API but is not endorsed or certified by TMDB)' if C.env('TMDB_API_KEY') else ''}.</p>
</main></body></html>"""
    out_dir = os.path.join(os.path.expanduser("~"), "Documents", "Scarlett Reports")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"Library report {time.strftime('%Y-%m-%d %H%M')}.html")
    with open(path, "w", encoding="utf-8") as f: f.write(page)
    return path

# ---------------------------------------------------------------- skills
@tool("media_report", "Check a movie/TV folder and write a library report: missing episodes, complete shows, what's coming up, "
      "duplicate copies, files worth upgrading, movie series part-way through. Opens the report on the PC.",
      {"folder": "The folder with the movies and shows (a word like videos, or a full path)"})
def media_report(folder):
    try: d = resolve(folder)
    except NotAllowed as e: return str(e)
    a = analyse(d)
    if not a["count"]: return f"There are no video files in {d}."
    path = write_report(d, a)
    try: O_open(path)
    except Exception: pass
    lines = [f"Library: {len(a['movies'])} movies, {len(a['shows'])} shows ({sum(s['have'] for s in a['shows'])} episodes), {_gb(a['total'])}.",
             f"Full report: {path}"]
    gaps = [s for s in a["shows"] if s["missing"]]
    if gaps:
        lines.append("Missing episodes:")
        for s in gaps[:8]:
            lines.append(f"- {s['name']}: " + "; ".join(f"S{se:02d} " + ("whole season" if se in s["whole_seasons"] else ranges(eps))
                                                       for se, eps in sorted(s["missing"].items())))
        if len(gaps) > 8: lines.append(f"- … and {len(gaps) - 8} more shows (see the report)")
    done = [s["name"] for s in a["shows"] if not s["missing"]]
    if done: lines.append("Complete: " + ", ".join(done[:10]) + (" …" if len(done) > 10 else ""))
    nxt = sorted((s for s in a["shows"] if s["next"]), key=lambda s: s["next"][3] or "9")[:3]
    if nxt: lines.append("Coming up: " + "; ".join(f"{s['name']} {ep_code(s['next'][0], [s['next'][1]])} on {s['next'][3]}" for s in nxt))
    for n, g, t, l in a["collections"][:4]: lines.append(f"{n}: you have {g} of {t}, missing {', '.join(l)}")
    if a["duplicates"]: lines.append(f"{len(a['duplicates'])} titles have more than one copy.")
    if a["upgrades"]: lines.append(f"{len(a['upgrades'])} files are below 720p.")
    if a["unknown"]: lines.append(f"{len(a['unknown'])} files weren't recognised.")
    return "\n".join(lines)

def O_open(path):
    import sys, subprocess
    if sys.platform == "win32": os.startfile(path)
    elif os.environ.get("DISPLAY"): subprocess.Popen(["xdg-open", path])

@tool("tv_show_info", "Look up a TV show: genres, whether it's still running or ended, how many seasons and episodes, the next episode date.",
      {"title": "The show's name"})
def tv_show_info(title):
    s = show_info(title)
    if not s: return f"I couldn't find a show called {title}."
    seasons = {}
    for e in s["episodes"]:
        if (e[0] or 0) > 0: seasons[e[0]] = seasons.get(e[0], 0) + 1
    txt = (f"{s['name']} ({(s['premiered'] or '')[:4]}–{(s['ended'] or '')[:4] if s['ended'] else 'now'}): {', '.join(s['genres']) or 'no genres listed'}. "
           f"Status: {s['status']}. {len(seasons)} seasons, {sum(seasons.values())} episodes.")
    if s["next"]: txt += f" Next: {ep_code(s['next'][0], [s['next'][1]])} “{s['next'][2]}” on {s['next'][3]}."
    return txt

@tool("identify_video", "Work out what a video file is from its name (movie or episode, title, year, season/episode, genre, quality).",
      {"path": "Full path of the video file, or just its file name"})
def identify_video(path):
    info = identify(path)
    if not info: return f"I can't tell what {os.path.basename(path)} is from its name."
    if info["kind"] == "episode":
        return f"{info['name']} {ep_code(info['season'], info['episodes'])}, genre {info['genre']}, quality {info['quality'] or 'unknown'}."
    return f"Movie: {info['name']}" + (f" ({info['year']})" if info["year"] else "") + \
           (f", genre {info['genre']}" if info["genre"] else " (add a TMDB key for its genre)") + f", quality {info['quality'] or 'unknown'}."

# ---------------------------------------------------------------- subtitle names (Plex / Jellyfin / Kodi: Movie (2001).en.forced.srt)
LANGS = {"en": "english eng en", "es": "spanish español espanol spa es esp castellano latino", "fr": "french français francais fre fra fr",
         "de": "german deutsch ger deu de", "it": "italian italiano ita it", "pt": "portuguese português portugues por pt brazilian ptbr pt-br",
         "ja": "japanese jpn ja jp", "zh": "chinese chi zho zh chs cht mandarin cantonese", "ko": "korean kor ko",
         "ru": "russian rus ru", "nl": "dutch nederlands dut nld nl", "sv": "swedish svenska swe sv", "no": "norwegian norsk nor nob no",
         "da": "danish dansk dan da", "fi": "finnish suomi fin fi", "pl": "polish polski pol pl", "ar": "arabic ara ar",
         "hi": "hindi hin", "tr": "turkish türkçe tur tr", "el": "greek gre ell el", "he": "hebrew heb he", "cs": "czech cze ces cs",
         "hu": "hungarian hun hu", "ro": "romanian rum ron ro", "uk": "ukrainian ukr uk", "vi": "vietnamese vie vi", "th": "thai tha th",
         "id": "indonesian ind id", "ms": "malay may msa ms"}
_WORD_LANG = {w: code for code, words in LANGS.items() for w in words.split()}
SHORT_CODES = {w for w in _WORD_LANG if len(w) <= 3}          # 'en', 'it', 'no'… count only as their own part of the name

def sub_tail(text, codes=True):
    """the language and kind written in a subtitle's name: 'English', '2_English', 'eng.forced', 'en.sdh', 'English [SDH]'
    -> '.en', '.en.forced', '.en.sdh'. '' when there's no language in it. codes=False ignores short codes (en, it, no…),
    for names where they could just be words."""
    words = [w for w in re.split(r"[^\w\-]+|_", text.lower()) if w]
    lang = next((_WORD_LANG[w] for w in reversed(words) if w in _WORD_LANG and (codes or w not in SHORT_CODES)), "")
    if not lang: return ""
    forced = any(w in ("forced", "foreign") for w in words)
    sdh = any(w in ("sdh", "hi", "cc", "hearing", "deaf") for w in words) and not forced
    return "." + lang + (".forced" if forced else ".sdh" if sdh else "")
