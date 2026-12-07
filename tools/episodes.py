"""
episodes.py: name a TV show's season folders and episode files after the show, in one go:

    Aaahh!!! Real Monsters\\Season 1\\aarm_101_the_switch.avi
 -> Aaahh!!! Real Monsters\\Aaahh!!! Real Monsters Season 1\\Aaahh!!! Real Monsters S01E01.avi

Give it a folder of shows (each subfolder is a show), one show's folder, or one season folder. The show's name is taken
from its folder's name exactly as it is (clean that first with clean_folder_names if it needs it). Nothing else moves,
subtitles keep following their episode, it shows the whole plan first, and "undo" puts every old name back.
"""
import os, re, json, time
import logs
from router import tool, Skip
import router
from tools.safe_paths import resolve
from tools import media as M, organize as O

log = logs.get(__name__)

SEASON = re.compile(r"(?:^|[\s._\-\[(])(?:season|series|saison|staffel|temporada|s)[\s._\-]*0*(\d{1,2})(?!\d)", re.I)
SXE = [re.compile(r"(?<![a-z0-9])s(\d{1,2})[\s._\-]*e(\d{1,4})(?:[\s._\-]*(?:-|e)[\s._\-]*e?(\d{1,3}))?(?!\d)", re.I),
       re.compile(r"(?<!\d)(\d{1,2})x(\d{2,3})(?:[\s._\-]*(?:-|x)?(\d{2,3}))?(?!\d)", re.I)]
EP_WORD = re.compile(r"(?<![a-z])(?:episode|ep|e|part|pt)[\s._\-#]*0*(\d{1,4})(?!\d)", re.I)
LEADING = re.compile(r"^\D{0,40}?(?<![a-z0-9])0*(\d{1,4})(?=[a-d]?(?:[\s._\-)\]]|$))", re.I)
PART = re.compile(r"(?:(?<=\d)([a-d])(?=[\s._\-)\]]|$))|(?:(?<![a-z])(?:part|pt)[\s._\-]*0*([1-9])(?!\d))", re.I)

def _strip_show(stem, show):
    """the file name without the show's name, however it's spelled ("ed edd n eddy" for "Ed Edd N' Eddy")"""
    words = re.findall(r"[a-z0-9]+", show.lower())
    if not words: return stem
    return re.sub(r"[\W_]*".join(map(re.escape, words)), " ", stem, flags=re.I)

def part_of(filename, show=""):
    """1 for '306a' or 'Part 1', 2 for '306b' / 'pt 2'…, or None"""
    stem = _strip_show(os.path.splitext(filename)[0], show) if show else os.path.splitext(filename)[0]
    m = PART.search(stem)
    if not m: return None
    return "abcd".index(m.group(1).lower()) + 1 if m.group(1) else int(m.group(2))

WORD_NUMBERS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                                             "fifteen sixteen seventeen eighteen nineteen twenty".split())}
SPECIALS = re.compile(r"^\s*(?:specials?|extras? episodes|ovas?|season\s*0+)\s*$", re.I)

def season_of(name):
    """the season number in a folder name ('Season 1', 'S02', 'Show Season 03 (1995)', 'Season One'), 0 for 'Specials', or None"""
    if SPECIALS.match(name): return 0
    m = SEASON.search(name)
    if m: return int(m.group(1))
    m = re.search(r"(?:^|[\s._\-\[(])(?:season|series)[\s._\-]+(" + "|".join(WORD_NUMBERS) + r")(?![a-z])", name, re.I)
    return WORD_NUMBERS[m.group(1).lower()] if m else None

def episode_of(filename, season=None, show="", codes=True):
    """(season, [episodes]) from a video's file name, or None when it can't be told.
    codes=False: numbers like 101 are whole episode numbers (counted through the whole series), not season 1 episode 01"""
    stem = os.path.splitext(filename)[0]
    if show: stem = _strip_show(stem, show)                     # the show's own name can hold numbers ("24", "Futurama 3000")
    for rx in SXE:
        m = rx.search(stem)
        if m:
            eps = [int(m.group(2))] + ([int(m.group(3))] if m.group(3) and int(m.group(3)) > int(m.group(2)) else [])
            return int(m.group(1)), (list(range(eps[0], eps[-1] + 1)) if len(eps) == 2 and eps[1] - eps[0] < 5 else eps)
    clean = re.sub(r"\b(?:480|576|720|1080|2160)[pi]\b|\b(?:19|20)\d{2}\b|\bx26[45]\b|\bh\.?26[45]\b", " ", stem, flags=re.I)
    no_season = SEASON.sub(" ", clean) if season is not None else clean
    m = EP_WORD.search(PART.sub(" ", no_season) if re.search(r"(?<![a-z])(?:part|pt)", no_season, re.I) else no_season)
    if m and season is not None: return season, [int(m.group(1))]
    m = LEADING.search(no_season)
    if m and season is not None:
        n = m.group(1)
        if codes and len(n) >= 3 and n.startswith(str(season)) and int(n[len(str(season)):] or 0) > 0:   # "101" in Season 1 = episode 1
            return season, [int(n[len(str(season)):])]
        if len(n) <= 3: return season, [int(n)]
    p = M.parse(os.path.join("x", filename)) if filename else None
    if p and p.get("kind") == "episode" and p.get("episodes"):
        return (p.get("season") if p.get("season") is not None else season), [int(e) for e in p["episodes"]]
    return None

def _videos(folder):
    out = []
    for d, dirs, files in os.walk(folder):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x != O.TO_DELETE]
        out += [os.path.join(d, f) for f in files if os.path.splitext(f)[1].lower() in M.VIDEO]
    return sorted(out, key=str.lower)

def _shows(root):
    """[(show folder, show name)] for what was asked: a folder of shows, a show, or a season folder (then the show above it)"""
    base = os.path.basename(root.rstrip("\\/"))
    subs = [e.path for e in os.scandir(root) if e.is_dir() and not e.name.startswith(".") and e.name != O.TO_DELETE]
    direct = any(os.path.splitext(e.name)[1].lower() in M.VIDEO for e in os.scandir(root) if e.is_file())
    if season_of(base) is not None and (direct or not subs):
        return [(os.path.dirname(root), os.path.basename(os.path.dirname(root)), root)]           # just this one season
    if direct or any(season_of(os.path.basename(s)) is not None for s in subs):
        return [(root, base, None)]
    return [(s, os.path.basename(s), None) for s in sorted(subs, key=str.lower)]

def leading_number(filename, show=""):
    stem = _strip_show(os.path.splitext(filename)[0], show) if show else os.path.splitext(filename)[0]
    if any(rx.search(stem) for rx in SXE): return None
    m = LEADING.search(SEASON.sub(" ", stem))
    return int(m.group(1)) if m else None

def uses_codes(names, season, show=""):
    """do the plain numbers in this season folder read as season+episode codes (101, 102… in Season 1)?
    No when they're counted through the whole series (InuYasha 001…167): then 101 is episode 101, not S01E01."""
    nums = [n for n in (leading_number(x, show) for x in names) if n is not None]
    big = [n for n in nums if n >= 100]
    if not big or season is None: return True
    return all(n // 100 == season for n in nums if n < 1000)

def plan(folder, seasons=True, episodes=True, restart=False):
    """dict(root, renames=[(old, new)], unsure=[paths], clashes=[(old, new)]).
    restart=True: each season's episodes start again at 1 (S02E28, S02E29… become S02E01, S02E02…)"""
    root = resolve(folder)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    files, dirs, unsure, clashes, starts = [], [], [], [], []
    for show_dir, show, only in _shows(root):
        show = M.clean(show)
        season_dirs = [only] if only else [e.path for e in os.scandir(show_dir) if e.is_dir() and season_of(e.name) is not None]
        groups = [(d, season_of(os.path.basename(d))) for d in season_dirs]
        if not only: groups.append((show_dir, None))                                    # episodes sitting in the show folder
        for d, n in groups:
            if seasons and d != show_dir and n is not None:
                want = "Specials" if n == 0 else f"{show} Season {n}"            # Plex, Jellyfin and Kodi all read "Specials" as season 0
                if os.path.basename(d) != want: dirs.append((d, os.path.join(os.path.dirname(d), want)))
            if not episodes: continue
            vids = _videos(d) if d != show_dir else [os.path.join(d, f) for f in os.listdir(d) if os.path.splitext(f)[1].lower() in M.VIDEO]
            codes = uses_codes([os.path.basename(v) for v in vids], n, show)
            found = []
            for v in vids:
                se = episode_of(os.path.basename(v), n, show, codes)
                if not se or se[0] is None: unsure.append(v); continue
                found.append((v, se))
            offset = 0
            first = min(eps[0] for _, (_, eps) in found) if found else 1
            if restart and d != show_dir and found: offset = first - 1                 # counted through the series: start at 1
            elif d != show_dir and first > 1: starts.append((os.path.basename(d), first))
            for v, (s, eps) in found:
                if offset > 0: eps = [e - offset for e in eps]
                part = part_of(os.path.basename(v), show)
                new = os.path.join(os.path.dirname(v), f"{show} {M.ep_code(int(s), eps)}" + (f" Part {part}" if part else "")
                                   + os.path.splitext(v)[1].lower())
                if new != v: files.append((v, new))
                stem = os.path.splitext(os.path.basename(v))[0]                         # its subtitles follow it
                for e in os.scandir(os.path.dirname(v)):
                    if e.is_file() and os.path.splitext(e.name)[1].lower() in M.SUBS and e.name.lower().startswith(stem.lower() + "."):
                        files.append((e.path, os.path.join(os.path.dirname(v), os.path.splitext(os.path.basename(new))[0] + e.name[len(stem):])))
    renames, taken = [], {}
    for old, new in files + dirs:                                                       # two things wanting one name: neither
        taken.setdefault(os.path.normcase(new), []).append(old)
    moving = {os.path.normcase(o) for o, _ in files + dirs}
    for old, new in files + dirs:
        busy = os.path.exists(new) and os.path.normcase(new) != os.path.normcase(old) and os.path.normcase(new) not in moving
        if len(taken[os.path.normcase(new)]) > 1 or busy:
            clashes.append((old, new))
        else: renames.append((old, new))
    fset = set(files)
    return {"root": root, "files": [r for r in renames if r in fset], "dirs": [r for r in renames if r not in fset],
            "unsure": unsure, "clashes": clashes, "starts": starts}

_plans = {}

def _key(folder, seasons, episodes, restart=False): return (os.path.normcase(resolve(folder)), str(seasons), str(episodes), str(restart))

def _yes(v): return v if isinstance(v, bool) else str(v).strip().lower() not in ("false", "no", "0", "off", "")

def _preview(folder, seasons=True, episodes=True, restart_numbering=False):
    r = _yes(restart_numbering) if restart_numbering not in (None, "") else False
    p = plan(folder, _yes(seasons), _yes(episodes), r); _plans[_key(folder, seasons, episodes, r)] = p
    router.review_pairs(p["dirs"], p["files"], root=p["root"])
    rel = lambda x: os.path.relpath(x, p["root"])
    if not p["files"] and not p["dirs"]:
        why = "Everything there already has those names."
        if p.get("starts"):
            why += (" But " + ", ".join(f"{f} starts at episode {n}" for f, n in p["starts"]) +
                    ". If each season should start again at 1, run it again with restart_numbering true.")
        if p["unsure"]: why += f" I couldn't tell the episode number of {len(p['unsure'])} file(s), e.g. {os.path.basename(p['unsure'][0])}."
        if p["clashes"]: why += f" {len(p['clashes'])} would clash with a name already there."
        raise Skip(why)
    note = ([f"Note: " + ", ".join(f"{f} starts at episode {n}" for f, n in p["starts"]) +
             " (counted through the whole series). Say if each season should start again at 1.", ""] if p.get("starts") else [])
    lines = [f"Rename {len(p['dirs'])} season folder(s) and {len(p['files'])} episode file(s) in {p['root']}?", ""]
    lines += [f"{rel(o)}  ->  {os.path.basename(n)}" for o, n in p["dirs"]]
    lines += [f"{rel(o)}  ->  {os.path.basename(n)}" for o, n in p["files"]]
    if p["unsure"]: lines += ["", f"Left alone (couldn't tell the episode number): {len(p['unsure'])}: " +
                              ", ".join(os.path.basename(x) for x in p["unsure"])]
    if p["clashes"]: lines += [f"Left alone (the new name was taken): {len(p['clashes'])}"]
    return "\n".join(lines + [""] + note + ["Only names change. \"Undo\" puts them all back."])

def _rename(old, new):
    if os.path.normcase(old) == os.path.normcase(new) and old != new:                  # only the capitals change (Windows: two steps)
        tmp = old + ".renaming"; os.rename(old, tmp); os.rename(tmp, new)
    else: os.rename(old, new)

def apply_renames(root, title, files, dirs=()):
    """rename files (in two steps, so names can swap), then folders (deepest first); logged so "undo that" works.
    Returns (moves done, problems)."""
    moves, problems, staged = [], [], []
    for i, (old, new) in enumerate(files):
        tmp = f"{old}.scarlett-renaming-{i}"
        try: os.rename(old, tmp); staged.append((old, tmp, new))
        except OSError as e: problems.append(f"{os.path.basename(old)}: {e.strerror or e}")
    for old, tmp, new in staged:
        try: os.rename(tmp, new); moves.append([old, new])
        except OSError as e:
            problems.append(f"{os.path.basename(old)}: {e.strerror or e}")
            try: os.rename(tmp, old)
            except OSError: pass
    for old, new in sorted(dirs, key=lambda r: -len(r[0])):
        try: _rename(old, new); moves.append([old, new])
        except OSError as e: problems.append(f"{os.path.basename(old)}: {e.strerror or e}")
    if moves:
        os.makedirs(os.path.dirname(O._log_path()), exist_ok=True)
        with open(O._log_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps({"batch": time.strftime("%Y%m%d-%H%M%S"), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                "title": title, "root": root, "moves": moves, "removed_dirs": []}) + "\n")
    return moves, problems

@tool("name_seasons_and_episodes",
      "Name a TV show's season folders '<Show> Season 1' and its episode files '<Show> S01E01' (subtitles follow). Works on a "
      "folder of shows, one show's folder, or one season folder; the show name is its folder's name. Shows the plan and waits "
      "for the user's OK; undo_last_organize puts the old names back.",
      {"type": "object", "properties": {
          "folder": {"type": "string", "description": "a folder of shows, a show's folder, or a season folder, e.g. F:\\Videos\\Series\\Cartoons\\Family"},
          "seasons": {"type": "boolean", "description": "rename the season folders (default true)"},
          "episodes": {"type": "boolean", "description": "rename the episode files (default true)"},
          "restart_numbering": {"type": "boolean", "description": "true when episodes are counted through the whole series and each "
                                "season should start again at 1 (Season 2's E28, E29… become E01, E02…)"}},
       "required": ["folder"]}, dangerous=True, explain=_preview)
def name_seasons_and_episodes(folder, seasons=True, episodes=True, restart_numbering=False):
    r = _yes(restart_numbering) if restart_numbering not in (None, "") else False
    p = _plans.pop(_key(folder, seasons, episodes, r), None) or plan(folder, _yes(seasons), _yes(episodes), r)
    moves, problems = apply_renames(p["root"], "Name seasons and episodes", p["files"], p["dirs"])
    dset = {d for d, _ in p["dirs"]}
    nd = sum(1 for o, _ in moves if o in dset); nf = len(moves) - nd
    msg = f"Done: renamed {nd} season folder(s) and {nf} episode file(s)."
    rel = lambda x: os.path.relpath(x, p["root"])
    if p["unsure"]: msg += (f"\nLeft {len(p['unsure'])} alone (couldn't tell the episode number): " + "; ".join(rel(x) for x in p["unsure"]) + ". Ask the user what they are, then use rename_item.")
    if p["clashes"]: msg += (f"\nLeft {len(p['clashes'])} alone (another file wants or has the same name, often a second copy): "
                             + "; ".join(f"{rel(o)} -> {os.path.basename(n)}" for o, n in p["clashes"]))
    if problems: msg += " Problems: " + "; ".join(problems)
    return msg + "\nSay \"undo that\" to put the old names back."


# ---------------------------------------------------------------- checking only (nothing changes)
def check(folder):
    """which shows don't follow  Show\\Show Season 1\\Show S01E01 : a report, nothing is renamed"""
    from tools import folder_names as FN
    root = resolve(folder)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    shows = _shows(root); p = plan(folder, True, True)
    def show_of(path):
        n = os.path.normcase(path)
        best = max((sd for sd, _, _ in shows if n.startswith(os.path.normcase(sd) + os.sep)), key=len, default=None)
        return best
    by = {sd: {"name": name, "dirs": [], "files": [], "unsure": [], "clash": [], "loose": [], "clean": None, "eps": 0}
          for sd, name, _ in shows}
    for o, n in p["dirs"]:
        sd = show_of(o); sd and by[sd]["dirs"].append((o, n))
    for o, n in p["files"]:
        sd = show_of(o)
        if not sd: continue
        if os.path.splitext(o)[1].lower() in M.VIDEO: by[sd]["files"].append((o, n))
    for x in p["unsure"]:
        sd = show_of(x); sd and by[sd]["unsure"].append(x)
    for o, n in p["clashes"]:
        sd = show_of(o); sd and by[sd]["clash"].append((o, n))
    for sd, name, only in shows:
        b = by[sd]
        if not only:
            b["loose"] = [f for f in os.listdir(sd) if os.path.splitext(f)[1].lower() in M.VIDEO]
            cleaner = FN.clean_name(name)
            if cleaner != name: b["clean"] = cleaner
        b["eps"] = len(_videos(only or sd))
    good = [b for b in by.values() if not (b["dirs"] or b["files"] or b["unsure"] or b["clash"] or b["loose"] or b["clean"])]
    bad = [b for b in by.values() if b not in good and b["eps"]]
    fmt = "Show\\Show Season 1\\Show S01E01"
    if not bad: lines = [f"Checked {len(by)} show(s) in {root}: they all follow {fmt}."]
    else: lines = [f"Checked {len(by)} show(s) in {root} against {fmt}: {len(by) - len(bad)} follow it, {len(bad)} don't:"]
    rel = lambda x: os.path.relpath(x, root)
    for b in sorted(bad, key=lambda b: b["name"].lower()):
        probs = []
        if b["clean"]: probs.append(f"show folder name could be \"{b['clean']}\"")
        if b["dirs"]: probs.append(f"{len(b['dirs'])} season folder(s) named differently, e.g. \"{os.path.basename(b['dirs'][0][0])}\" should be \"{os.path.basename(b['dirs'][0][1])}\"")
        if b["files"]: probs.append(f"{len(b['files'])} episode(s) named differently, e.g. \"{os.path.basename(b['files'][0][0])}\" should be \"{os.path.basename(b['files'][0][1])}\"")
        if b["loose"]: probs.append(f"{len(b['loose'])} episode(s) not inside a season folder")
        if b["unsure"]: probs.append(f"{len(b['unsure'])} file(s) with no episode number I can read: " + "; ".join(rel(x) for x in b["unsure"]))
        if b["clash"]: probs.append(f"{len(b['clash'])} file(s) that would end up with the same name as another (often a second copy)")
        lines.append(f"- {b['name']}: " + "; ".join(probs))
    if bad: lines.append("Nothing was changed. To fix the names, use name_seasons_and_episodes on the same folder (it shows the full list first).")
    return "\n".join(lines)

@tool("check_show_names", "Check (without changing anything) whether TV shows follow the naming format Show\\Show Season 1\\Show S01E01, "
      "and list which shows, season folders and episodes don't. Use it for 'make sure they follow…', 'which ones don't match', "
      "'check the names'. Works on a folder of shows, one show, or one season folder.",
      {"folder": "a folder of shows, a show's folder or a season folder, e.g. F:\\Videos\\Series\\Cartoons\\Family"})
def check_show_names(folder):
    return check(folder)
