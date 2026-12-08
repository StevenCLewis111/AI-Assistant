"""
movie_files.py: go into every folder inside a folder (and the folders inside those) and name each movie's video file
after the movie, taken from its folder's name:

    Movies\\The Matrix\\the.matrix.1999.1080p.BluRay-GRP.mkv  ->  Movies\\The Matrix\\The Matrix.mkv
    Movies\\The Matrix\\the.matrix.1999.1080p.BluRay-GRP.srt  ->  Movies\\The Matrix\\The Matrix.srt
    Movies\\Kill Bill\\CD1.avi, CD2.avi                       ->  Kill Bill - Part 1.avi, Kill Bill - Part 2.avi
    Movies\\Alien.1979.720p.mp4  (loose in the top folder)    ->  Movies\\Alien.mp4

A folder with several different films in it (a collection) gets each film's own name cleaned instead. Samples, trailers
and extras are left alone, and so are TV season folders (name_seasons_and_episodes does those). It shows the whole plan
first, and "undo that" puts every name back.
"""
import os, re
import logs
from router import tool, Skip
import router
from tools.safe_paths import resolve
from tools import media as M, organize as O, episodes as E, folder_names as FN

log = logs.get(__name__)
EXTRA = re.compile(r"(?<![a-z])(?:sample|trailer|teaser|featurette|behind[\s._-]*the[\s._-]*scenes|deleted[\s._-]*scenes?|"
                   r"extras?|bonus|interview|making[\s._-]*of|bloopers?|gag[\s._-]*reel|promo|preview|opening|credits)(?![a-z])", re.I)
EXTRA_DIRS = {"extras", "extra", "featurettes", "behind the scenes", "deleted scenes", "trailers", "trailer", "samples", "sample",
              "bonus", "bonus features", "interviews", "shorts", "other", "subs", "subtitles", O.TO_DELETE.lower()}
PART = re.compile(r"(?<![a-z0-9])(?:cd|disc|disk|dvd|part|pt)[\s._-]*0*([1-9])(?!\d)|(?<![a-z0-9])([1-9])\s*of\s*[1-9](?!\d)", re.I)

def year_in(text):
    """the release year in a name: the one in brackets, else the last one with a title before it"""
    m = re.findall(r"\((19\d\d|20[0-4]\d)\)", text)
    if m: return int(m[0])
    m = [x for x in re.finditer(r"(?<!\d)(19[2-9]\d|20[0-4]\d)(?!\d)", text) if x.start() > 0]
    return int(m[-1].group(1)) if m else None

def named(title, source):
    """the title, with its year only when two movies share the name (Settings: media.movie_years)"""
    from tools import retro_tv as RT
    return RT.movie_name(title, year_in(source))

def title_of(name):
    """a clean title from a folder or file name (a folder that's already clean keeps its own spelling)"""
    cleaned = FN.clean_name(name)
    return M.clean(name.strip()) if cleaned.lower() == name.strip().lower() else cleaned

def part_number(filename):
    m = PART.search(os.path.splitext(filename)[0])
    return int(m.group(1) or m.group(2)) if m else None

def _subs_for(video, others):
    stem = os.path.splitext(os.path.basename(video))[0].lower()
    return [s for s in others if os.path.basename(s).lower().startswith(stem + ".")]

def plan(folder):
    root = resolve(folder)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    files, tv, extras, collections = [], [], 0, []
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x.lower() not in EXTRA_DIRS]
        if d != root and E.season_of(os.path.basename(d)) is not None: tv.append(d); dirs[:] = []; continue
        vids = [os.path.join(d, n) for n in names if os.path.splitext(n)[1].lower() in M.VIDEO]
        if not vids: continue
        subs = [os.path.join(d, n) for n in names if os.path.splitext(n)[1].lower() in M.SUBS]
        sizes = {v: (os.path.getsize(v) if os.path.exists(v) else 0) for v in vids}
        biggest = max(sizes.values()) or 1
        mains = [v for v in vids if not EXTRA.search(os.path.basename(v)) and (len(vids) == 1 or sizes[v] >= biggest * 0.1)]
        extras += len(vids) - len(mains)
        if not mains: continue
        parts = {v: part_number(os.path.basename(v)) for v in mains}
        own = lambda v: os.path.splitext(os.path.basename(v))[0]
        if d == root:                                                               # loose films: each its own name
            names_for = {v: named(title_of(own(v)), own(v)) for v in mains}
        elif len(mains) == 1:
            names_for = {mains[0]: named(title_of(os.path.basename(d)), os.path.basename(d) + " " + own(mains[0]))}
        elif all(parts.values()) and len(set(parts.values())) == len(mains):          # one film in parts
            t = named(title_of(os.path.basename(d)), os.path.basename(d))
            names_for = {v: f"{t} - Part {parts[v]}" for v in mains}
        else:                                                                       # a collection: each film its own name
            collections.append(d)
            names_for = {v: named(title_of(own(v)), own(v)) for v in mains}
        used_subs = set()
        for v, name in names_for.items():
            new = os.path.join(d, name + os.path.splitext(v)[1].lower())
            if new != v: files.append((v, new))
            stem = os.path.splitext(os.path.basename(v))[0]
            for sfile in _subs_for(v, subs):                                         # its subtitles follow (.en.srt stays .en.srt)
                used_subs.add(sfile)
                tail, sext = os.path.splitext(os.path.basename(sfile)[len(stem):])
                tail = M.sub_tail(tail) or tail                                      # ".English.HI" -> ".en.sdh"
                snew = os.path.join(d, name + tail + sext.lower())
                if snew != sfile: files.append((sfile, snew))
        if len(names_for) == 1 and d != root:                                        # one film: a Subs folder comes up beside it
            for sd in os.listdir(d):
                if sd.lower() in ("subs", "subtitles", "sub") and os.path.isdir(os.path.join(d, sd)):
                    subs += [os.path.join(d, sd, n) for n in os.listdir(os.path.join(d, sd))
                             if os.path.splitext(n)[1].lower() in M.SUBS and os.path.isfile(os.path.join(d, sd, n))]
        rest = [x for x in subs if x not in used_subs]
        if len(names_for) == 1 and (len(rest) == 1 or (rest and d != root)):        # one film, subtitles with other names
            name = next(iter(names_for.values()))
            for r in rest:
                tail = M.sub_tail(os.path.splitext(os.path.basename(r))[0], codes=False) or \
                       M.sub_tail(".".join(os.path.basename(r).split(".")[-3:-1]))  # "2_English", or "...eng.forced"
                if not tail and len(rest) > 1: continue                              # several, no language: can't tell them apart
                snew = os.path.join(d, name + tail + os.path.splitext(r)[1].lower())
                if snew != r: files.append((r, snew))
    taken, renames, clashes = {}, [], []
    for o, n in files: taken.setdefault(os.path.normcase(n), []).append(o)
    moving = {os.path.normcase(o) for o, _ in files}
    for o, n in files:
        busy = os.path.exists(n) and os.path.normcase(n) != os.path.normcase(o) and os.path.normcase(n) not in moving
        (clashes if len(taken[os.path.normcase(n)]) > 1 or busy else renames).append((o, n))
    return {"root": root, "files": renames, "clashes": clashes, "tv": tv, "extras": extras, "collections": collections}

_plans = {}

def _preview(folder):
    p = plan(folder); _plans[os.path.normcase(resolve(folder))] = p
    router.review_pairs(p["files"], root=p["root"])
    rel = lambda x: os.path.relpath(x, p["root"])
    if not p["files"]:
        why = "Every movie file there is already named after its movie."
        if p["clashes"]: why += f" {len(p['clashes'])} would clash with another file of the same name."
        raise Skip(why)
    vids = sum(1 for o, _ in p["files"] if os.path.splitext(o)[1].lower() in M.VIDEO)
    lines = [f"Rename {vids} movie file(s) (and {len(p['files']) - vids} subtitle file(s)) in {p['root']} to the movie's name?", ""]
    lines += [f"{rel(o)}  ->  {os.path.basename(n)}" for o, n in p["files"]]
    notes = []
    if p["extras"]: notes.append(f"{p['extras']} sample/trailer/extra video(s) left as they are")
    if p["tv"]: notes.append(f"{len(p['tv'])} TV season folder(s) skipped (name_seasons_and_episodes does those)")
    if p["collections"]: notes.append(f"{len(p['collections'])} folder(s) hold several films, so each keeps its own (cleaned) name")
    if p["clashes"]: notes.append(f"{len(p['clashes'])} left alone because two files would get the same name (often a second copy)")
    return "\n".join(lines + ([""] + notes if notes else []) + ["", "Only names change. \"Undo that\" puts them all back."])

@tool("name_movie_files",
      "Go into every folder inside a folder (and the folders inside those) and rename each movie's video file to the movie's "
      "title, taken from its folder's name (Movies\\The Matrix\\the.matrix.1999.1080p.mkv -> The Matrix.mkv). Videos loose in the "
      "top folder get their own cleaned title; films in parts become '- Part 1'; subtitles follow; samples, trailers, extras and "
      "TV season folders are left alone. Use it for 'rename the movie files', 'name the videos after their folders'. Shows the "
      "plan and waits for the user's OK; undo_last_organize puts the old names back.",
      {"folder": "the folder of movies, e.g. F:\\Videos\\Movies"}, dangerous=True, explain=_preview)
def name_movie_files(folder):
    p = _plans.pop(os.path.normcase(resolve(folder)), None) or plan(folder)
    moves, problems = E.apply_renames(p["root"], "Name movie files", p["files"])
    vids = sum(1 for o, _ in moves if os.path.splitext(o)[1].lower() in M.VIDEO)
    msg = f"Done: renamed {vids} movie file(s) and {len(moves) - vids} subtitle file(s) in {p['root']}."
    if p["clashes"]:
        msg += ("\nLeft alone (two files would get the same name, often a second copy): "
                + "; ".join(os.path.relpath(o, p["root"]) for o, _ in p["clashes"]))
    if p["tv"]: msg += f"\nSkipped {len(p['tv'])} TV season folder(s)."
    if problems: msg += "\nProblems: " + "; ".join(problems)
    return msg + "\nSay \"undo that\" to put the old names back."
