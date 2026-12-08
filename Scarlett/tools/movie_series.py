"""
movie_series.py: films of one series belong together, in a folder named "<Series> Movies".

    Movies\\Iron Man\\, Movies\\Iron Man 2\\, Movies\\Iron Man 3\\     ->  Movies\\Iron Man Movies\\Iron Man\\, …\\Iron Man 2\\, …
    Movies\\Shrek 1, 2, 3, 4 - Complete Collection 2001-2010\\      ->  Movies\\Shrek Movies\\

And it tells three kinds of folder apart, so a sort knows whether to move a folder whole or look inside it:
    a movie        one film (maybe in parts)                           -> move it whole
    a collection   films of one series ("Kill Bill Movies")           -> move it whole, named "<Series> Movies"
    a group        films that don't belong together: genre folders    -> open it and sort each film inside
                   ("Action And Adventure And Western", "Holiday"), "Disney Movie Collection", "Zombie Movies"
"""
import os, re
import config as C, logs
from router import tool, Skip
import router
from tools.safe_paths import resolve
from tools import media as M, organize as O, movie_files as MF, episodes as E

log = logs.get(__name__)
NUMBER = r"(?:\d{1,2}|ii|iii|iv|v|vi|vii|viii|ix|x|one|two|three|four|five|1½|1 1/2)"
TAIL = re.compile(rf"(?:\s*[-:]?\s*(?:part|pt|chapter|vol(?:ume)?\.?|episode)?\s*{NUMBER})+\s*$", re.I)
FILLER = re.compile(r"(?i)\b(?:movies?|films?|collection|complete|trilogy|quadrilogy|saga|series|box ?set|anthology|duology|"
                    r"pentalogy|hexalogy|franchise|all|the complete|\d{4}\s*[-–]\s*\d{4}|\d{4})\b")
STOP = {"the", "a", "an", "of", "and", "in", "on", "to", "for", "with", "at", "by", "from", "&", "-", "movie", "movies", "film"}
THEMES = {"action", "adventure", "western", "westerns", "animation", "animated", "anime", "cartoon", "cartoons", "comedy", "comedies",
          "crime", "documentary", "documentaries", "drama", "dramas", "family", "fantasy", "horror", "thriller", "thrillers", "mystery",
          "romance", "romantic", "sci-fi", "scifi", "science", "fiction", "superhero", "superheroes", "war", "history", "music",
          "musical", "musicals", "sports", "disaster", "holiday", "holidays", "christmas", "halloween", "thanksgiving", "easter",
          "zombie", "zombies", "monster", "monsters", "kids", "children", "adult", "adults", "mature", "teen", "classic", "classics",
          "foreign", "indie", "stand-up", "standup", "concert", "concerts", "christian", "faith", "martial", "arts", "spy",
          "dance", "biography", "biopic", "noir", "slasher", "psychological", "suspense", "other", "misc", "unsorted", "new",
          "favorites", "favourites", "mixed", "random", "disney", "pixar", "dreamworks", "marvel", "dc", "barbie"}

def words(t): return [w for w in re.findall(r"[a-z0-9½'-]+", (t or "").lower().replace("&", " and ")) if w not in STOP]

def base(title):
    """'Iron Man 3' -> 'Iron Man', 'Toy Story Part II' -> 'Toy Story', 'Kill Bill Vol 2' -> 'Kill Bill'"""
    t = re.sub(r"\s+", " ", title or "").strip()
    b = TAIL.sub("", t).strip(" -:")
    return b or t

def roots(titles):
    """{root title: [titles]} for every group of 2+ titles where one title (or its base) starts all the others:
    Iron Man, Iron Man 2, Iron Man 3 -> {'Iron Man': [...]}; Shrek, Shrek 2, Shrek the Third -> {'Shrek': [...]}"""
    bases = {t: base(t) for t in titles}
    cands = sorted({b for b in bases.values() if words(b)}, key=lambda b: len(words(b)))
    out, taken = {}, set()
    for r in cands:
        rw = r.lower()
        members = [t for t in titles if t not in taken and (bases[t].lower() == rw or re.match(re.escape(rw) + r"\b", bases[t].lower()))]
        if len(members) >= 2:
            out[r] = members; taken.update(members)
    return out

def series_name(titles, folder_name=""):
    """what to call the folder of these films: 'Iron Man Movies'"""
    r = roots(titles)
    if r:
        root = max(r.items(), key=lambda kv: len(kv[1]))[0]
    else:
        root = FILLER.sub(" ", MF.title_of(folder_name) if folder_name else base(titles[0]))
        root = base(re.sub(r"[,\s]+(?:\d+[,\s]*)+$", "", re.sub(r"\s+", " ", root)).strip(" -,"))
    return M.clean(f"{root} Movies")

# ---------------------------------------------------------------- what kind of folder is this?
def films_in(d):
    """the main video files in a folder and the folders inside it (not samples, trailers or extras)"""
    vids = []
    for sub, dirs, names in os.walk(d):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x.lower() not in MF.EXTRA_DIRS]
        vids += [os.path.join(sub, n) for n in names if os.path.splitext(n)[1].lower() in M.VIDEO and not MF.EXTRA.search(n)]
    if len(vids) > 1:
        big = max(os.path.getsize(v) for v in vids) or 1
        vids = [v for v in vids if os.path.getsize(v) >= big * 0.1]
    return vids

def children(d):
    """the things directly inside a folder that hold films: [(path, title)]"""
    out = []
    for e in sorted(os.scandir(d), key=lambda x: x.name.lower()):
        if e.name.startswith(".") or e.name.lower() in MF.EXTRA_DIRS or e.name == O.TO_DELETE: continue
        if e.is_dir() and films_in(e.path): out.append((e.path, MF.title_of(e.name)))
        elif e.is_file() and os.path.splitext(e.name)[1].lower() in M.VIDEO and not MF.EXTRA.search(e.name):
            out.append((e.path, MF.title_of(os.path.splitext(e.name)[0])))
    return out

def is_tv(d):
    try: return any(E.season_of(x.name) is not None for x in os.scandir(d) if x.is_dir())
    except OSError: return False

def kind_of(d):
    """'movie', 'collection', 'group' (open it) or 'tv' for a folder"""
    if is_tv(d): return "tv"
    name = os.path.basename(d.rstrip("\\/"))
    w = [x for x in words(name) if x not in ("movies", "collection")]
    kids = children(d)
    if w and all(x in THEMES for x in w) and (len(w) > 1 or len(kids) > 1):  # Action And Adventure And Western, Holiday
        return "group"                                                        # (but a lone film called "Monsters" is a movie)
    films = films_in(d)
    if len(kids) <= 1:
        if len(films) <= 1: return "movie"
        parts = {MF.part_number(os.path.basename(v)) for v in films}
        if all(parts) and len(parts) == len(films): return "movie"           # one film in parts
        kids = [(v, MF.title_of(os.path.splitext(os.path.basename(v))[0])) for v in films]
    titles = [t for _, t in kids]
    key = [x for x in words(FILLER.sub(" ", MF.title_of(name))) if not x.isdigit()][:2]
    shared = sum(1 for t in titles if key and all(k in words(t) for k in key[:1]))
    grouped = sum(len(v) for v in roots(titles).values())
    if shared * 2 >= len(titles) or grouped * 2 > len(titles): return "collection"
    return "group"

# ---------------------------------------------------------------- the skill: gather each series into "<Series> Movies"
def plan(folder):
    root = resolve(folder)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    p = O.new_plan("Gather movie series", root); notes = []
    def visit(d, depth):
        kids = children(d)
        loose = []
        for path, title in kids:
            if os.path.isdir(path):
                k = kind_of(path)
                if k == "group" and depth < 4: visit(path, depth + 1); continue
                if k == "tv": continue
                if k == "collection":
                    want = series_name([t for _, t in children(path)] or [title], os.path.basename(path))
                    series_dirs.add(os.path.join(d, want) if want.lower() != os.path.basename(path).lower() else path)
                    if not os.path.basename(path).lower().endswith("movies") and want.lower() != os.path.basename(path).lower():
                        p["moves"].append((path, os.path.join(d, want))); notes.append(f"{os.path.basename(path)}  ->  {want}")
                    continue
            loose.append((path, title))
        existing = {e.name.lower(): e.path for e in os.scandir(d) if e.is_dir()}
        for r, members in roots([t for _, t in loose]).items():
            name = M.clean(f"{r} Movies")
            target = existing.get(name.lower(), os.path.join(d, name)); series_dirs.add(target)
            for path, title in loose:
                if title in members:
                    p["moves"].append((path, os.path.join(target, os.path.basename(path))))
                    sub = os.path.splitext(os.path.basename(path))[0] if os.path.isfile(path) else ""
                    if sub:                                                   # a loose video's subtitles go with it
                        for s in os.scandir(d):
                            if s.is_file() and os.path.splitext(s.name)[1].lower() in M.SUBS and s.name.lower().startswith(sub.lower() + "."):
                                p["moves"].append((s.path, os.path.join(target, s.name)))
            notes.append(f"{', '.join(members)}  ->  {name}")
        grouped = {t for ms in roots([t for _, t in loose]).values() for t in ms}
        for path, title in loose:                                       # one more film of a series that has its folder already
            if title in grouped: continue
            b = base(title).lower()
            home = next((pth for nm, pth in existing.items() if nm.endswith(" movies") and os.path.normcase(pth) != os.path.normcase(path)
                         and re.match(re.escape(nm[:-7]) + r"\b", b)), None)
            if home:
                p["moves"].append((path, os.path.join(home, os.path.basename(path))))
                notes.append(f"{title}  ->  {os.path.basename(home)}")
    series_dirs = set()
    visit(root, 0)
    if C.get("media.number_series", True): number_series(p, series_dirs, notes)
    p["notes"] = notes
    return p

# ---------------------------------------------------------------- 01. 02. 03.: the order they came out (for the Retro TV Emulator)
LEAD = re.compile(r"^\s*\d{1,3}\s*[.)\-_]\s+")
YEAR_IN = re.compile(r"\((19\d\d|20\d\d)\)|(?<!\d)(19[2-9]\d|20[0-4]\d)(?!\d)")

def _year_of(name):
    m = YEAR_IN.search(LEAD.sub("", name))
    if m: return int(m.group(1) or m.group(2))
    try:
        from tools import lookup as L
        f = L.film(MF.title_of(LEAD.sub("", os.path.splitext(name)[0])))
        return (f or {}).get("year")
    except Exception: return None

def number_series(p, series_dirs, notes):
    """inside each '<Series> Movies' folder: number every film (moving in or already there) by release year: '01. Iron Man (2008)'.
    Subtitles beside a numbered film are renamed with it."""
    by_dst = {os.path.normcase(dst): i for i, (src, dst) in enumerate(p["moves"])}
    for t in series_dirs:
        members = []                                                    # (current name, where it is now, index in moves or None)
        for i, (src, dst) in enumerate(p["moves"]):
            if os.path.normcase(os.path.dirname(dst)) == os.path.normcase(t) and os.path.splitext(dst)[1].lower() not in M.SUBS:
                members.append((os.path.basename(dst), src, i))
        if os.path.isdir(t):
            moving = {os.path.normcase(s) for _, s, _ in members}
            for e in os.scandir(t):
                if os.path.normcase(e.path) in moving: continue
                if e.is_dir() or os.path.splitext(e.name)[1].lower() in M.VIDEO: members.append((e.name, e.path, None))
        if len(members) < 2: continue
        order = sorted(members, key=lambda m: (_year_of(m[0]) or 9999, LEAD.sub("", m[0]).lower()))
        for n, (name, src, i) in enumerate(order, 1):
            want = f"{n:02d}. {LEAD.sub('', name)}"
            if want == name and i is None: continue
            new = os.path.join(t, want)
            if i is None: p["moves"].append((src, new))
            else: p["moves"][i] = (p["moves"][i][0], new)
            if os.path.isfile(src):                                     # its subtitles get the new name too
                old_stem, new_stem = os.path.splitext(os.path.basename(src))[0], os.path.splitext(want)[0]
                for k, (s2, d2) in enumerate(p["moves"]):
                    b = os.path.basename(s2)
                    if os.path.splitext(b)[1].lower() in M.SUBS and b.lower().startswith(old_stem.lower() + ".") and \
                            os.path.normcase(os.path.dirname(d2)) == os.path.normcase(t):
                        p["moves"][k] = (s2, os.path.join(t, new_stem + b[len(old_stem):]))
        notes.append(f"{os.path.basename(t)}: numbered " + ", ".join(f"{n:02d}. {LEAD.sub('', m[0])}" for n, m in enumerate(order, 1)))
    p["moves"] = [(a, b) for a, b in p["moves"] if os.path.normcase(a) != os.path.normcase(b)]

_plans = {}

def _preview(folder):
    p = plan(folder); _plans[os.path.normcase(resolve(folder))] = p
    router.review_pairs(p["moves"], root=p["root"])
    if not p["moves"]: raise Skip("Every movie series there is already together in its own folder.")
    lines = [f"Put each movie series in {p['root']} into its own \"<Series> Movies\" folder?", ""] + p["notes"]
    return "\n".join(lines + ["", "Whole folders move (with subtitles and extras). Nothing is deleted; \"undo that\" puts it all back."])

@tool("group_movie_series",
      "Put the movies of one series together in a folder named '<Series> Movies' (Iron Man, Iron Man 2, Iron Man 3 -> "
      "'Iron Man Movies'), inside a movie folder and the genre folders in it. A collection folder with another name "
      "('Shrek 1, 2, 3, 4 - Complete Collection') is renamed '<Series> Movies'. Shows the plan and waits for the user's OK; "
      "undo_last_organize puts everything back.",
      {"folder": "the movie folder, e.g. F:\\Videos\\Movies"}, dangerous=True, explain=_preview)
def group_movie_series(folder):
    p = _plans.pop(os.path.normcase(resolve(folder)), None) or plan(folder)
    return O.execute(p)
