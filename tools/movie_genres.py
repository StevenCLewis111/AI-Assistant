"""
movie_genres.py: sort a movie folder into genre folders made right inside it. Each movie's WHOLE folder moves (its file,
subtitles, extras, everything), and so does a folder holding several films (a collection or a series of films): it goes
to the genre most of its films share. Videos loose in the folder move with their subtitles.

    Movies\\The Matrix\\…                 ->  Movies\\Sci-Fi\\The Matrix\\…
    Movies\\Harry Potter Collection\\…    ->  Movies\\Fantasy\\Harry Potter Collection\\…
    Movies\\Up.mkv (+ Up.srt)            ->  Movies\\Animation\\Up.mkv (+ Up.srt)

Genres come from TMDB (with a key) or Wikidata, one genre per movie: the most specific (Sci-Fi beats Action beats Drama;
the order is media.genre_order in settings). Movies it can't find stay where they are and are listed. Genre folders that
are already there are used, not sorted again. It shows the whole plan first; "undo that" puts everything back.
"""
import os, re
from collections import Counter
import logs, router
import config as C
from router import tool, Skip
import router
from tools.safe_paths import resolve
from tools import media as M, organize as O, lookup as L, episodes as E, movie_files as MF

log = logs.get(__name__)
YEAR = re.compile(r"(?<![0-9])(19[2-9]\d|20[0-3]\d)(?![0-9])")

def genre_folders():
    """names that are genre folders (so a second run doesn't treat them as movies)"""
    names = set(M.GENRE_ORDER) | set(M.GENRE_NAMES.values()) | {"Unsorted", "Other", "Collections"}
    return {n.lower() for n in names}

# ---------------------------------------------------------------- your corrections ("put Shrek in Comedy"), kept for next time
def _key(title): return re.sub(r"[^a-z0-9]+", " ", re.sub(r"^the\s+", "", (title or "").lower())).strip()

def overrides(): return dict(C.get("media.genre_overrides") or {})

def your_genre(title):
    return overrides().get(_key(title))

def nice_genre_name(genre):
    """'sci fi' -> 'Sci-Fi', 'kids' -> 'Children', 'comedy' -> 'Comedy'; a genre of your own keeps your spelling"""
    g = " ".join(str(genre).split())
    known = {x.lower(): x for x in M.GENRE_ORDER}
    known.update({k.lower(): v for k, v in M.GENRE_NAMES.items()})
    squash = lambda t: re.sub(r"[^a-z]", "", t.lower())
    return known.get(g.lower()) or next((v for k, v in known.items() if squash(k) == squash(g)), None) or M.clean(g.title())

def genre_of(title, year=None):
    """the one genre folder for a movie, or None if it can't be found (your own choice for it comes first)"""
    mine = your_genre(title)
    if mine: return mine
    try:                                                                  # what she already found out (e.g. sorting cartoons)
        f = L.film_facts(title, year) or (L.film_facts(title) if year else None)
        if f and f.get("animated") and C.get("media.cartoons_are_animation", True): return "Animation"
        if f and f.get("genres"): return M.nice_genre(f["genres"])
    except Exception as e: log.warning("lookup %s: %s", title, e)
    for y in ([year, None] if year else [None]):
        t = M.movie_info(title, y)
        if t and t.get("genres"): return M.nice_genre(t["genres"])
        try: w = L.film(title, y)
        except Exception as e: log.warning("lookup %s: %s", title, e); w = None
        if w and w.get("genres"): return M.nice_genre(w["genres"])
    return None

def _say(i, n, name, genre):
    mine = genre and your_genre(MF.title_of(os.path.splitext(name)[0]))
    router.progress(f"{i} of {n}: {name}  ->  " + (f"{genre}" + (" (you said)" if mine else "") if genre else "not found"))

def _stopped():
    try:
        import brain; return bool(brain._stop.get("now"))
    except Exception: return False

def _year(name):
    m = list(YEAR.finditer(name))
    return int(m[-1].group(1)) if m else None

def _films_in(d):
    """the main video files in a folder and the folders inside it (not samples, trailers or extras)"""
    vids = []
    for sub, dirs, names in os.walk(d):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x.lower() not in MF.EXTRA_DIRS]
        vids += [os.path.join(sub, n) for n in names if os.path.splitext(n)[1].lower() in M.VIDEO and not MF.EXTRA.search(n)]
    if len(vids) > 1:                                                            # drop tiny ones (samples without the word)
        big = max(os.path.getsize(v) for v in vids) or 1
        vids = [v for v in vids if os.path.getsize(v) >= big * 0.1]
    return vids

def plan(folder):
    root = resolve(folder)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    known, moves, unknown, tv, choices, how = genre_folders(), [], [], [], {}, {}
    entries = [e for e in sorted(os.scandir(root), key=lambda x: x.name.lower()) if not e.name.startswith(".") and e.name != O.TO_DELETE]
    todo = [e for e in entries if (e.is_dir() and e.name.lower() not in known) or
            (e.is_file() and os.path.splitext(e.name)[1].lower() in M.VIDEO and not MF.EXTRA.search(e.name))]
    for gdir in [e for e in entries if e.is_dir() and e.name.lower() in known]:      # already sorted, but you've said otherwise
        for x in os.scandir(gdir.path):
            mine = your_genre(MF.title_of(os.path.splitext(x.name)[0] if x.is_file() else x.name))
            if mine and mine.lower() != gdir.name.lower():
                moves.append((x.path, os.path.join(root, mine, x.name))); choices[x.name] = mine; how[x.name] = f"you said (was in {gdir.name})"
    n = len(todo)
    for i, e in enumerate(todo, 1):
        if _stopped(): raise Skip("Stopped. Nothing was moved.")
        if e.is_dir():
            if any(E.season_of(x.name) is not None for x in os.scandir(e.path) if x.is_dir()):
                tv.append(e.name); router.progress(f"{i} of {n}: {e.name}  ->  a TV show, skipped"); continue
            films = _films_in(e.path)
            if not films: router.progress(f"{i} of {n}: {e.name}  ->  no videos in it, skipped"); continue
            parts = {MF.part_number(os.path.basename(v)) for v in films}
            mine = your_genre(MF.title_of(e.name))
            if mine: g = mine                                                    # you've said where this one goes
            elif len(films) == 1 or (all(parts) and len(parts) == len(films)):    # one movie (maybe in parts)
                title = MF.title_of(e.name); g = genre_of(title, _year(e.name))
                if not g and len(films) == 1:
                    stem = os.path.splitext(os.path.basename(films[0]))[0]
                    g = genre_of(MF.title_of(stem), _year(stem))
            else:                                                                # several films: the genre most of them share
                votes = Counter()
                for v in films:
                    stem = os.path.splitext(os.path.basename(v))[0]
                    sub = os.path.basename(os.path.dirname(v))
                    name = stem if os.path.dirname(v) == e.path else sub        # films in their own folders inside it
                    gv = genre_of(MF.title_of(name), _year(name))
                    if gv: votes[gv] += 1
                g = votes.most_common(1)[0][0] if votes else genre_of(re.sub(r"(?i)\b(?:collection|trilogy|saga|series|box ?set|"
                                                                            r"complete|quadrilogy|anthology)\b", "", MF.title_of(e.name)).strip())
            if g: moves.append((e.path, os.path.join(root, g, e.name))); choices[e.name] = g
            else: unknown.append(e.name)
            _say(i, n, e.name, g)
        elif os.path.splitext(e.name)[1].lower() in M.VIDEO and not MF.EXTRA.search(e.name):
            stem = os.path.splitext(e.name)[0]
            g = genre_of(MF.title_of(stem), _year(stem))
            _say(i, n, e.name, g)
            if not g: unknown.append(e.name); continue
            moves.append((e.path, os.path.join(root, g, e.name))); choices[e.name] = g
            for s in os.scandir(root):                                           # its subtitles go with it
                if s.is_file() and os.path.splitext(s.name)[1].lower() in M.SUBS and s.name.lower().startswith(stem.lower() + "."):
                    moves.append((s.path, os.path.join(root, g, s.name)))
    M.save_cache()
    p = O.new_plan("Sort movies by genre", root); p["moves"] = moves
    p.update(unknown=unknown, tv=tv, choices=choices, how=how)
    return p

_plans = {}

def _preview(folder):
    p = plan(folder); _plans[os.path.normcase(resolve(folder))] = p
    src_of = {os.path.basename(s): s for s, _ in p["moves"]}
    why = {src_of[n]: f"{g}" + (f" ({p['how'][n]})" if n in p.get("how", {}) else "") for n, g in p["choices"].items() if n in src_of}
    rv = router.review_pairs(p["moves"], why=why, root=p["root"])
    def lesson(c):                                                       # moved to another genre folder: that's its genre now
        if c["now"] and os.path.dirname(c["now"]).lower() != os.path.dirname(c["was"]).lower():
            try: set_movie_genre(os.path.basename(c["src"]), os.path.basename(os.path.dirname(c["now"])))
            except Exception: pass
    rv.on_change = lesson
    if not p["choices"]:
        why = "I couldn't find a genre for anything there." if p["unknown"] else "There's nothing there to sort (everything is in genre folders already)."
        raise Skip(why + (f" Not found: {', '.join(p['unknown'])}." if p["unknown"] else ""))
    by = Counter(p["choices"].values())
    lines = [f"Sort {len(p['choices'])} movie(s) in {p['root']} into {len(by)} genre folder(s)? Whole folders move.", "",
             "  " + ", ".join(f"{g} ({n})" for g, n in by.most_common()), ""]
    lines += [f"{name}  ->  {g}\\" + (f"  ({p['how'][name]})" if name in p.get("how", {}) else "")
              for name, g in list(p["choices"].items())]
    if p["unknown"]: lines += ["", f"Staying where they are (no genre found): {', '.join(p['unknown'])}"]
    if p["tv"]: lines += [f"Skipped (TV shows): {', '.join(p['tv'])}"]
    return "\n".join(lines + ["", "Want any changed? Press No and tell me, e.g. \"put Shrek in Comedy\": I'll remember it and show",
                               "you the new plan. Nothing is deleted, and \"undo that\" puts everything back."])

@tool("set_movie_genre",
      "Remember which genre folder a movie (or a collection folder) belongs in, e.g. 'put Shrek in Comedy'. It's kept for next "
      "time and wins over what's found online. Call it once per movie, then run sort_movies_by_genre on the movie folder again "
      "to show the new plan (it also moves movies already sorted into another genre). genre='auto' forgets it.",
      {"type": "object", "properties": {
          "title": {"type": "string", "description": "the movie's title or its folder's name, e.g. Shrek"},
          "genre": {"type": "string", "description": "the genre folder, e.g. Comedy, Sci-Fi, Family (or auto to forget)"}},
       "required": ["title", "genre"]})
def set_movie_genre(title, genre):
    key = _key(MF.title_of(str(title)))
    if not key: return "Which movie?"
    o = overrides()
    if str(genre).strip().lower() in ("auto", "default", "none", "forget", "online", ""):
        o.pop(key, None); C.set("media.genre_overrides", o)
        return f"Okay, I'll go by what's found online for {title} again."
    g = nice_genre_name(genre); o[key] = g; C.set("media.genre_overrides", o)
    return f"Got it: {MF.title_of(str(title))} goes in {g}, now and next time. Run sort_movies_by_genre on the movie folder again to move it."

@tool("sort_movies_by_genre",
      "Make genre folders inside a movie folder (Action, Comedy, Sci-Fi…) and move each movie into its genre: a movie's WHOLE "
      "folder moves, and a folder holding several movies (a collection) moves as one to the genre most of its films share. "
      "Videos loose in the folder move with their subtitles. Genres are looked up online. Shows the plan and waits for the "
      "user's OK; undo_last_organize puts everything back.",
      {"folder": "the movie folder, e.g. F:\\Videos\\Movies"}, dangerous=True, explain=_preview)
def sort_movies_by_genre(folder):
    p = _plans.pop(os.path.normcase(resolve(folder)), None) or plan(folder)
    msg = O.execute(p)
    if p["unknown"]: msg += f"\nLeft where they were (no genre found): {', '.join(p['unknown'])}"
    return msg
