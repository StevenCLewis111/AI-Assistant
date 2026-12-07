"""
cartoons.py: find the cartoons (animated movies) anywhere inside a movie folder and sort them by rating into a cartoon
folder's Family and Adult folders:

    Movies\\Shrek (2001)\\…                   ->  Movies\\Cartoons\\Family\\Shrek (2001)\\…      (PG)
    Movies\\Comedy\\Sausage Party\\…          ->  Movies\\Cartoons\\Adult\\Sausage Party\\…      (R)
    Movies\\Cartoons\\Monsters Vs Aliens.avi  ->  Movies\\Cartoons\\Family\\Monsters Vs Aliens.avi

Each movie is looked up one by one (shown live): is it animated, and what is it rated (Wikidata's MPA rating, or TMDB with
a key). G and PG are family; PG-13, R and NC-17 are adult (media.family_up_to changes where the line is). A movie's whole
folder moves, and a collection folder moves as one (adult if any film in it is). Ones it can't tell stay put and are listed.
The user can say "Shrek is family" / "Heavy Metal is adult" / "Enchanted isn't a cartoon": it's remembered and wins.
"""
import os, re
import logs, router
import config as C
from router import tool, Skip
import router
from tools.safe_paths import resolve
from tools import media as M, organize as O, lookup as L, episodes as E, movie_files as MF, movie_genres as G, movie_series as S

log = logs.get(__name__)
FAMILY_WORDS = ("family", "kids", "children", "family friendly", "family-friendly", "all ages")
ADULT_WORDS = ("adult", "adults", "mature", "grown up", "grown-up", "grownups")
CARTOON_WORDS = ("cartoons", "cartoon", "animated", "animation", "animated movies")

# ---------------------------------------------------------------- your word on a movie, kept for next time
def overrides(): return dict(C.get("media.rating_overrides") or {})

def your_call(title):
    return overrides().get(G._key(title))

def bucket_of(rating):
    """'G'/'PG' -> family, 'PG-13'/'R'/'NC-17' -> adult (where the line sits is media.family_up_to, default PG)"""
    if not rating: return None
    order = L.RATING_ORDER
    line = str(C.get("media.family_up_to") or "PG").upper()
    line = line if line in order else "PG"
    return "family" if order.index(rating) <= order.index(line) else "adult"

def judge(title, year=None, prefer_animated=False):
    """(kind, why): kind is 'family', 'adult', 'not' (not a cartoon) or None (can't tell)"""
    mine = your_call(title)
    if mine: return mine, "you said"
    facts = None
    try: facts = L.film_facts(title, year, prefer_animated) or (L.film_facts(title, None, prefer_animated) if year else None)
    except L.LookupFailed: return None, "couldn't reach the lookup sites, try again later"
    except Exception as e: log.warning("lookup %s: %s", title, e)
    tm = None
    try: tm = M.movie_info(title, year)                                    # TMDB, when there's a key (the most reliable ratings)
    except Exception as e: log.warning("tmdb %s: %s", title, e)
    animated = bool(facts and facts.get("animated")) or bool(tm and "Animation" in (tm.get("genres") or []))
    if not facts and not tm: return None, "not found"
    if not animated: return "not", "not animated"
    rating = _tmdb_rating(tm) or (facts or {}).get("rating")
    if facts and facts.get("adult_animation"): return "adult", (rating or "adult animation")
    b = bucket_of(rating)
    if b: return b, rating
    if facts and facts.get("family_film"): return "family", "no rating, a children's/family film"
    if str(C.get("media.unrated_cartoons") or "family").lower() == "family":    # most cartoons are family: decide, don't ask
        return "family", "no rating found, guessed family"
    return None, "animated, but no rating found"

def _tmdb_rating(tm):
    if not tm or not tm.get("id"): return None
    key = f"tmdb:cert:{tm['id']}"
    if key in M.cache(): return M.cache()[key]
    d = M._tmdb(f"/movie/{tm['id']}/release_dates") or {}
    cert = None
    for r in d.get("results") or []:
        if r.get("iso_3166_1") == "US":
            cert = next((L._rating_from(x.get("certification")) for x in r.get("release_dates") or [] if L._rating_from(x.get("certification"))), None)
    M.cache()[key] = cert; M.save_cache()
    return cert

# ---------------------------------------------------------------- where things are
def _find(root, words):
    for e in os.scandir(root):
        if e.is_dir() and e.name.lower() in words: return e.path
    return None

def _groups():
    """folder names that hold movies rather than being one: genres, ratings, cartoons"""
    return G.genre_folders() | set(FAMILY_WORDS) | set(ADULT_WORDS) | set(CARTOON_WORDS) | {"unsorted", "other", "collections"}

def _units(root, depth=0, out=None):
    """every movie (its folder, or a loose video) and every collection (films of one series) inside root, opening genre
    folders and other folders of unrelated films ("Action And Adventure And Western", "Disney Movie Collection") to look inside"""
    out = [] if out is None else out
    groups = _groups()
    for path, _ in S.children(root):
        if os.path.isdir(path):
            k = "group" if os.path.basename(path).lower() in groups else S.kind_of(path)
            if k == "group" and depth < 5: _units(path, depth + 1, out); continue
            if k == "tv": continue
            out.append((path, k))
        else: out.append((path, "movie"))
    return out

def _names_for(path, kind):
    """[[(title, year), …], …]: the films in a unit, each with a few names to try (folder's name, then file's name)"""
    if os.path.isfile(path):
        stem = os.path.splitext(os.path.basename(path))[0]; return [[(MF.title_of(stem), G._year(stem))]]
    if kind == "movie":
        name = os.path.basename(path); names = [(MF.title_of(name), G._year(name))]
        films = S.films_in(path)
        if films:
            stem = re.sub(r"(?i)[\s._-]*(?:cd|disc|part|pt)\s*\d+$", "", os.path.splitext(os.path.basename(films[0]))[0])
            t = (MF.title_of(stem), G._year(stem) or G._year(name))
            if t[0] and t[0].lower() != names[0][0].lower(): names.append(t)
        return [names]
    out = []
    for v in S.films_in(path):
        name = os.path.splitext(os.path.basename(v))[0] if os.path.dirname(v) == path else os.path.basename(os.path.dirname(v))
        out.append([(MF.title_of(name), G._year(name))])
    return out

def _judge_any(names, prefer_animated=False):
    """the first name that's found decides"""
    last = (None, "not found")
    for t, y in names:
        if not t: continue
        last = judge(t, y, prefer_animated)
        if last[1] not in ("not found",): return last
    return last

def _verdict(path, kind, prefer_animated=False):
    """(family/adult/not/mixed/None, why) for a unit: a collection is a cartoon only if none of its films is live-action"""
    vs = [_judge_any(n, prefer_animated) for n in _names_for(path, kind)]
    ks = [k for k, _ in vs]
    why = "; ".join(dict.fromkeys(w for _, w in vs))[:120]
    cartoon = [k for k in ks if k in ("family", "adult")]
    if not cartoon: return ("not" if "not" in ks else None), why
    if "not" in ks: return "mixed", f"{ks.count('not')} of {len(ks)} aren't cartoons"
    return ("adult" if "adult" in cartoon else "family"), why

def plan(folder, cartoons="", recheck=None):
    root = resolve(folder)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    if cartoons: cart = resolve(cartoons)
    elif os.path.basename(root.rstrip("\\/")).lower() in CARTOON_WORDS or _find(root, FAMILY_WORDS) or _find(root, ADULT_WORDS):
        cart = root                                                       # she was pointed at the cartoon folder itself
    else: cart = _find(root, CARTOON_WORDS) or os.path.join(root, "Cartoons")
    fam = (_find(cart, FAMILY_WORDS) if os.path.isdir(cart) else None) or os.path.join(cart, "Family")
    adu = (_find(cart, ADULT_WORDS) if os.path.isdir(cart) else None) or os.path.join(cart, "Adult")
    dest = {"family": fam, "adult": adu}
    if recheck is None: recheck = os.path.normcase(cart) == os.path.normcase(root)
    units = _units(root)
    inside = lambda p, d: os.path.normcase(p).startswith(os.path.normcase(d) + os.sep)
    if os.path.isdir(cart) and not inside(cart, root) and os.path.normcase(cart) != os.path.normcase(root):
        units += _units(cart)                                             # a cartoon folder somewhere else: sort what's in it too
    going, choices, unsure, mixed, n = {"family": [], "adult": []}, {}, [], [], len(units)
    for i, (u, kind) in enumerate(units, 1):
        if G._stopped(): raise Skip("Stopped. Nothing was moved.")
        name = os.path.basename(u)
        label = name + ("  (collection)" if kind == "collection" else "")
        in_cart = inside(u, cart)
        placed = next((k for k, d in dest.items() if inside(u, d)), None)
        if placed:                                                       # you already put it in Family or Adult: that stands,
            mine = your_call(MF.title_of(os.path.splitext(name)[0] if os.path.isfile(u) else name))   # unless you've said otherwise
            k, why = (mine, "you said") if mine in ("family", "adult") else (None, "")
            if not k and recheck and not mine:                           # a real rating that says otherwise moves it; a guess never does
                k, why = _verdict(u, kind, True)
                if k not in ("family", "adult") or "guessed" in why or "no rating" in why: k = None
            if k and k != placed:
                going[k].append((u, kind)); choices[name] = (k, f"{why}, was in {placed.title()}", u)
                router.progress(f"{i} of {n}: {label}  ->  {k.title()} ({why}, was in {placed.title()})")
            else: router.progress(f"{i} of {n}: {label}  ->  stays in {placed.title()}" + (f" ({why})" if why else ""))
            continue
        k, why = _verdict(u, kind, in_cart)
        if k in ("family", "adult"):
            going[k].append((u, kind)); choices[name] = (k, why, u)
            router.progress(f"{i} of {n}: {label}  ->  {k.title()} ({why})")
        elif k == "mixed": mixed.append(name); router.progress(f"{i} of {n}: {label}  ->  left as it is ({why})")
        elif k == "not": router.progress(f"{i} of {n}: {label}  ->  not a cartoon")
        else:
            router.progress(f"{i} of {n}: {label}  ->  can't tell ({why})")
            if in_cart or why.startswith("animated") or "couldn't reach" in why: unsure.append(name)
    M.save_cache()
    moves = []
    for k, items in going.items():
        moves += _arrive(dest[k], items)
    p = O.new_plan("Sort cartoons by rating", root); p["moves"] = moves
    p.update(choices=choices, unsure=unsure, mixed=mixed, family=fam, adult=adu)
    return p

def _arrive(d, items):
    """the moves that bring these into folder d, a series together in '<Series> Movies' (with any of it already there)"""
    moves, loose = [], []
    for u, kind in items:
        if kind == "collection":
            have = [t for _, t in S.children(u)]
            name = os.path.basename(u) if os.path.basename(u).lower().endswith("movies") else S.series_name(have, os.path.basename(u))
            moves.append((u, os.path.join(d, name)))
        else: loose.append((u, MF.title_of(os.path.splitext(os.path.basename(u))[0] if os.path.isfile(u) else os.path.basename(u))))
    there = [(pth, t) for pth, t in (S.children(d) if os.path.isdir(d) else []) if os.path.isfile(pth) or S.kind_of(pth) == "movie"]
    folders = {e.name.lower(): e.path for e in os.scandir(d) if e.is_dir()} if os.path.isdir(d) else {}
    for name in [m[1] for m in moves]: folders.setdefault(os.path.basename(name).lower(), name)
    series = S.roots([t for _, t in loose] + [t for _, t in there])
    placed = set()
    for r, members in series.items():
        home = folders.get(f"{r} movies".lower(), os.path.join(d, M.clean(f"{r} Movies")))
        for pth, t in loose + there:
            if t in members and pth not in placed:
                placed.add(pth); moves += _with_subs(pth, home)
    for pth, t in loose:
        if pth in placed: continue
        b = S.base(t).lower()
        home = next((f for nm, f in folders.items() if nm.endswith(" movies") and re.match(re.escape(nm[:-7]) + r"\b", b)), None)
        moves += _with_subs(pth, home or d)
    return [(a, b) for a, b in moves if os.path.normcase(os.path.dirname(b)) != os.path.normcase(os.path.dirname(a)) or
            os.path.normcase(a) != os.path.normcase(b)]

def _with_subs(path, folder):
    out = [(path, os.path.join(folder, os.path.basename(path)))]
    if os.path.isfile(path):                                             # a loose video's subtitles go with it
        stem = os.path.splitext(os.path.basename(path))[0]
        for s in os.scandir(os.path.dirname(path)):
            if s.is_file() and os.path.splitext(s.name)[1].lower() in M.SUBS and s.name.lower().startswith(stem.lower() + "."):
                out.append((s.path, os.path.join(folder, s.name)))
    return [(a, b) for a, b in out if os.path.normcase(a) != os.path.normcase(b)]

_plans = {}

def _flag(v):
    if v is None or str(v).strip() == "": return None
    return v if isinstance(v, bool) else str(v).strip().lower() in ("true", "yes", "1", "on")

def _preview(folder, cartoons="", recheck=""):
    p = plan(folder, cartoons, _flag(recheck)); _plans[os.path.normcase(resolve(folder))] = p
    why = {src: f"{k.title()}: {w}" for _n, (k, w, src) in p["choices"].items()}
    rv = router.review_pairs(p["moves"], why=why, root=p["root"])
    def lesson(c):                                                       # moved between Family and Adult: that's its rating now
        if c["now"] is None: return
        inside = lambda x, d: os.path.normcase(x).startswith(os.path.normcase(d) + os.sep)
        k = "family" if inside(c["now"], p["family"]) else "adult" if inside(c["now"], p["adult"]) else None
        if k: set_movie_rating(os.path.splitext(os.path.basename(c["src"]))[0] if os.path.isfile(c["src"]) else os.path.basename(c["src"]), k)
    rv.on_change = lesson
    if not p["choices"]:
        raise Skip("There are no cartoons there to move (the ones already in Family or Adult stay where you put them)."
                   + (f" Not found online, so left where they are: {', '.join(p['unsure'])}." if p["unsure"] else ""))
    fam = [k for k, v in p["choices"].items() if v[0] == "family"]; adu = [k for k, v in p["choices"].items() if v[0] == "adult"]
    lines = [f"Move {len(fam)} cartoon(s) into {p['family']} and {len(adu)} into {p['adult']}? Whole folders move.", ""]
    rel = lambda x: os.path.relpath(x, p["root"]) if os.path.normcase(x).startswith(os.path.normcase(p["root"])) else x
    for name, (kind, why, src) in p["choices"].items():
        lines.append(f"{'Family' if kind == 'family' else 'Adult '}  {name}  ({why})  from {os.path.dirname(rel(src)) or '.'}")
    guessed = [k for k, v in p["choices"].items() if "guessed" in v[1]]
    if guessed: lines += ["", f"{len(guessed)} had no rating online, so they're guessed family (most cartoons are)."]
    if p.get("mixed"): lines += ["", f"Left as they are (cartoons and live-action together): {', '.join(p['mixed'])}"]
    if p["unsure"]: lines += ["", f"Not found online, staying put: {', '.join(p['unsure'])}"]
    return "\n".join(lines + ["", "Nothing is deleted, and \"undo that\" puts everything back. If one's in the wrong place, press No",
                               "and say so (\"Shrek is family\"); otherwise press Yes."])

@tool("sort_cartoons_by_rating",
      "Find the cartoons (animated movies) anywhere inside a movie folder, including inside genre folders, and sort them by "
      "rating into the cartoon folder's Family (G, PG) and Adult (PG-13, R) folders. Also sorts loose videos already in the "
      "cartoon folder. Each movie is looked up online one by one; whole folders move. Shows the plan and waits for the user's "
      "OK; undo_last_organize puts everything back. Use it for 'put all the cartoons in Cartoons', 'sort cartoons into "
      "family and adult', 'family friendly or mature'.",
      {"type": "object", "properties": {
          "folder": {"type": "string", "description": "the movie folder to look through, e.g. F:\\Videos\\Movies"},
          "cartoons": {"type": "string", "description": "optional: the cartoon folder (default: the Cartoons folder inside it)"},
          "recheck": {"type": "string", "description": "optional: true to also check the movies already in Family and Adult (on by "
                      "default when folder is the cartoon folder itself)"}},
       "required": ["folder"]}, dangerous=True, explain=_preview)
def sort_cartoons_by_rating(folder, cartoons="", recheck=""):
    p = _plans.pop(os.path.normcase(resolve(folder)), None) or plan(folder, cartoons, _flag(recheck))
    msg = O.execute(p)
    if p["unsure"]: msg += f"\nLeft where they were (couldn't tell): {', '.join(p['unsure'])}"
    return msg

@tool("set_movie_rating",
      "Remember whether a movie is a family cartoon, an adult cartoon, or not a cartoon at all, e.g. 'Shrek is family', "
      "'Heavy Metal is adult', 'Enchanted isn't a cartoon'. It wins over what's found online, now and next time. Call once per "
      "movie, then run sort_cartoons_by_rating again to show the new plan. kind='auto' forgets it.",
      {"type": "object", "properties": {
          "title": {"type": "string", "description": "the movie's title or folder name"},
          "kind": {"type": "string", "enum": ["family", "adult", "not a cartoon", "auto"]}},
       "required": ["title", "kind"]})
def set_movie_rating(title, kind):
    key = G._key(MF.title_of(str(title)))
    if not key: return "Which movie?"
    k = str(kind).strip().lower(); o = overrides()
    if k in ("auto", "forget", "online", "default", ""):
        o.pop(key, None); C.set("media.rating_overrides", o); return f"Okay, I'll go by what's found online for {title} again."
    v = "not" if re.search(r"\bnot\b|isn'?t|live", k) else \
        "adult" if k in ADULT_WORDS or k in ("r", "pg-13", "nc-17", "mature") or "adult" in k or "mature" in k else \
        "family" if k in FAMILY_WORDS or k in ("g", "pg") or "family" in k or "kid" in k else None
    if not v: return "Say family, adult, or not a cartoon."
    o[key] = v; C.set("media.rating_overrides", o)
    say = {"family": "a family cartoon", "adult": "an adult cartoon", "not": "not a cartoon"}[v]
    return f"Got it: {MF.title_of(str(title))} is {say}, now and next time. Run sort_cartoons_by_rating again to move it."
