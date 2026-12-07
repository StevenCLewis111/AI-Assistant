"""
lookup.py: finding out about titles online, with no accounts or keys.

    film(title, year)     a movie from Wikidata: name, year, genres, and the other movies in its series
    series(title)         a TV show from Wikidata (when TVmaze doesn't know it): name, genres
    song(artist, title)   a song from MusicBrainz: proper artist and title, album, genre
    web_search(query)     a quick web search (DuckDuckGo): titles, links and snippets

Everything is cached in logs/media_cache.json (shared with media.py), so a big library is only looked up once.
"""
import re, json, time, html, urllib.parse, urllib.request, urllib.error
import logs
from router import tool
from tools import media as M

log = logs.get(__name__)
WD = "https://www.wikidata.org/w/api.php"
SPARQL = "https://query.wikidata.org/sparql"
MB = "https://musicbrainz.org/ws/2"
UA = "Scarlett-personal-assistant/0.10 (https://github.com/StevenCLewis111/AI-Assistant)"
_mb_last = [0.0]

_host_last, _host_lock = {}, __import__("threading").Lock()
failed = [0]                       # how many lookups couldn't reach the site (so a miss isn't taken for "not there")

def _get(url, accept="application/json", wait=0.0, last=None):
    if last is not None:
        w = wait - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
    host = urllib.parse.urlparse(url).netloc
    if "wikidata" in host or "wikipedia" in host:                       # be polite: Wikimedia slows down anyone in a hurry
        with _host_lock:
            try:
                import speed; gap = speed.lookup_gap()
            except Exception: gap = 0.35
            w = gap - (time.time() - _host_last.get(host, 0))
            if w > 0: time.sleep(w)
            _host_last[host] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=25) as r: return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 503, 502, 504):
                try: after = min(30, int(e.headers.get("Retry-After") or 0))
                except ValueError: after = 0
                time.sleep(max(after, 2 + attempt * 4)); continue
            if e.code == 404: return None
            log.warning("lookup refused (%s): %s", e.code, url[:120]); failed[0] += 1; return None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt == 3: log.warning("lookup failed: %s (%s)", url[:120], e); failed[0] += 1; return None
            time.sleep(1.5)
    log.warning("lookup gave up (too busy): %s", url[:120]); failed[0] += 1
    return None

def _json(url, **kw):
    t = _get(url, **kw)
    try: return json.loads(t) if t else None
    except ValueError: return None

def _cached(key, make, days=60):
    c = M.cache(); hit = c.get(key)
    if hit is not None and time.time() - hit.get("_at", 0) < days * 86400: return hit.get("v")
    v = make(); c[key] = {"_at": time.time(), "v": v}; M.save_cache(); return v

# ---------------------------------------------------------------- genres: Wikidata's words -> folder names
FILM_GENRES = [("anime", "Anime"), ("animated", "Animation"), ("animation", "Animation"), ("documentary", "Documentary"),
               ("horror", "Horror"), ("science fiction", "Sci-Fi"), ("sci-fi", "Sci-Fi"), ("superhero", "Action"), ("fantasy", "Fantasy"),
               ("comedy", "Comedy"), ("sitcom", "Comedy"), ("crime", "Crime"), ("heist", "Crime"), ("action", "Action"),
               ("martial arts", "Action"), ("thriller", "Thriller"), ("mystery", "Mystery"), ("romance", "Romance"),
               ("romantic", "Romance"), ("family", "Family"), ("children", "Children"), ("western", "Western"), ("war", "War"),
               ("historical", "History"), ("biographical", "History"), ("musical", "Music"), ("music", "Music"), ("sports", "Sports"),
               ("adventure", "Adventure"), ("reality", "Reality"), ("talk show", "Talk Show"), ("drama", "Drama")]

def genre_from(labels):
    names = []
    for lab in labels:
        low = lab.lower()
        g = next((name for word, name in FILM_GENRES if word in low), None)
        if g and g not in names: names.append(g)
    return names

# ---------------------------------------------------------------- Wikidata
def _search(text, want):
    """Wikidata items called `text` whose description matches `want` (a regex), best first"""
    d = _json(f"{WD}?action=wbsearchentities&format=json&language=en&type=item&limit=12&search={urllib.parse.quote(text)}")
    return [x for x in (d or {}).get("search", []) if re.search(want, x.get("description", ""), re.I)]

def _entities(ids, props="claims|labels"):
    if not ids: return {}
    d = _json(f"{WD}?action=wbgetentities&format=json&languages=en&props={props}&ids={'|'.join(ids[:50])}")
    return (d or {}).get("entities", {})

def _claim_ids(ent, prop):
    out = []
    for c in ent.get("claims", {}).get(prop, []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, dict) and v.get("id"): out.append(v["id"])
    return out

def _year(ent):
    for c in ent.get("claims", {}).get("P577", []):
        t = c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("time", "")
        m = re.match(r"[+-](\d{4})", t)
        if m: return int(m.group(1))
    return None

def _label(ent): return ent.get("labels", {}).get("en", {}).get("value")

def film(title, year=None):
    """a movie: {name, year, genres[], qid, series, related: [(name, year)]} or None"""
    def make():
        hits = _search(title, r"\bfilm\b|\bmovie\b")
        if year: hits = [h for h in hits if str(year) in h.get("description", "")] or [h for h in hits if h.get("label", "").lower() == title.lower()]
        else: hits = [h for h in hits if h.get("label", "").lower() == title.lower()]
        if not hits: return None
        ent = _entities([hits[0]["id"]]).get(hits[0]["id"], {})
        gids = _claim_ids(ent, "P136"); glabels = [_label(e) or "" for e in _entities(gids, "labels").values()]
        out = {"qid": hits[0]["id"], "name": _label(ent) or title, "year": _year(ent) or year, "genres": genre_from(glabels), "related": [], "series": None}
        ser = _claim_ids(ent, "P179")
        if ser:
            out["series"] = _label(_entities([ser[0]], "labels").get(ser[0], {})) or None
            q = ("SELECT ?f ?fLabel (MIN(YEAR(?d)) AS ?y) WHERE { ?f wdt:P179 wd:%s . OPTIONAL { ?f wdt:P577 ?d } "
                 "SERVICE wikibase:label { bd:serviceParam wikibase:language \"en\". } } GROUP BY ?f ?fLabel ORDER BY ?y") % ser[0]
            d = _json(f"{SPARQL}?format=json&query={urllib.parse.quote(q)}", accept="application/sparql-results+json")
            for b in (d or {}).get("results", {}).get("bindings", []):
                name = b.get("fLabel", {}).get("value"); y = b.get("y", {}).get("value")
                if name and not re.match(r"Q\d+$", name): out["related"].append((name, int(y) if y else None))
        return out
    return _cached(f"wd:film:{title.lower()}|{year or ''}", make)

def series(title):
    """a TV show from Wikidata: {name, genres[]} or None"""
    def make():
        hits = _search(title, r"television series|tv series|anime|web series|sitcom|miniseries")
        hits = [h for h in hits if h.get("label", "").lower() == title.lower()] or hits[:1]
        if not hits: return None
        ent = _entities([hits[0]["id"]]).get(hits[0]["id"], {})
        gids = _claim_ids(ent, "P136"); glabels = [_label(e) or "" for e in _entities(gids, "labels").values()]
        if "anime" in hits[0].get("description", "").lower(): glabels.append("anime")
        return {"name": _label(ent) or title, "genres": genre_from(glabels)}
    return _cached(f"wd:series:{title.lower()}", make)

# ---------------------------------------------------------------- is it a cartoon, and how is it rated?
RATING_ORDER = ["G", "PG", "PG-13", "R", "NC-17"]
BBFC = {"U": "G", "UC": "G", "PG": "PG", "12": "PG-13", "12A": "PG-13", "15": "R", "18": "NC-17", "R18": "NC-17"}

def _rating_from(label):
    """'PG-13', 'MPA rating PG-13', 'Rated R' -> 'PG-13' / 'R'; None if it isn't one"""
    m = re.search(r"(?<![A-Z0-9])(NC-17|PG-13|PG|G|R|X)(?![A-Z0-9-])", (label or "").upper())
    return ("NC-17" if m.group(1) == "X" else m.group(1)) if m else None

FILM_TYPES = ["Q11424", "Q29168811", "Q202866", "Q24862", "Q20650540", "Q506240", "Q24869", "Q17517379", "Q93204", "Q1261214"]
PREFIXES = re.compile(r"^(?:walt\s+disney'?s?|disney'?s?|disney\s+pixar'?s?|pixar'?s?|dreamworks'?|dr\.?\s*seuss'?s?|"
                      r"the\s+dr\.?\s*seuss|illumination'?s?|studio\s+ghibli'?s?|nickelodeon'?s?|warner\s+bros\.?'?s?)\s+", re.I)

def _norm(t):
    t = (t or "").lower().replace("&", " and ")
    t = re.sub(r"[’'`!?.,:;\-–—()\[\]\"]+", " ", t)
    t = re.sub(r"^(?:the|a|an)\s+", "", t.strip())
    return re.sub(r"\s+", " ", t).strip()

def _alike(a, b):
    """how alike two titles are, 0..1 ('Dr Seuss How The Grinch Stole Christmas' vs 'How the Grinch Stole Christmas!' = high)"""
    import difflib
    x, y = _norm(a), _norm(b)
    if not x or not y: return 0.0
    if x == y: return 1.0
    r = difflib.SequenceMatcher(None, x, y).ratio()
    if x.endswith(y) or y.endswith(x) or x.startswith(y) or y.startswith(x): r = max(r, 0.86)
    if set(re.findall(r"\b(?:\d+|ii|iii|iv|v|vi)\b", x)) != set(re.findall(r"\b(?:\d+|ii|iii|iv|v|vi)\b", y)): r -= 0.2   # Shrek vs Shrek 2
    if min(len(x), len(y)) <= 6: r = min(r, 0.7)                                                     # Cars vs Scars: short names must match
    return r

def _wd_text_search(query, n=8):
    """Wikidata's full-text search (finds 'How the Grinch Stole Christmas!' from 'grinch stole christmas'), films only"""
    flt = "haswbstatement:" + "|".join(f"P31={q}" for q in FILM_TYPES)
    for q in (f"{query} {flt}", f"{query} film"):
        d = _json(f"{WD}?action=query&list=search&format=json&srnamespace=0&srlimit={n}&srsearch={urllib.parse.quote(q)}")
        ids = [x["title"] for x in (d or {}).get("query", {}).get("search", []) if re.match(r"Q\d+$", x.get("title", ""))]
        if ids: return ids
    return []

WP = "https://en.wikipedia.org/w/api.php"

_wp_text = {}                     # qid -> the page's short description and first sentence ("… is a 2009 American animated film")

def _wp_films(query, n=6):
    """Wikipedia's search (the best at messy names): [(page title, qid)] best first. Also keeps each page's short
    description and first sentence, which say plainly whether it's an animated film."""
    d = _json(f"{WP}?action=query&format=json&formatversion=2&generator=search&gsrnamespace=0&gsrlimit={n}"
              f"&gsrsearch={urllib.parse.quote(query)}&prop=pageprops|description|extracts&ppprop=wikibase_item"
              f"&exintro=1&explaintext=1&exsentences=1&exlimit=max&redirects=1")
    pages = sorted((d or {}).get("query", {}).get("pages", []), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        qid = p.get("pageprops", {}).get("wikibase_item")
        if not qid: continue
        _wp_text[qid] = (p.get("description") or "") + " " + (p.get("extract") or "")[:400]
        out.append((p["title"], qid))
    return out

def find_film(title, year=None, prefer_animated=False):
    """the best Wikidata film for a title (and year): (qid, entity) or (None, None). Tries the name as given, then without
    'Disney's' / 'Dr Seuss' in front, with full-text search and the label search; scores by how alike the name is and the year."""
    tries = [title] + ([PREFIXES.sub("", title)] if PREFIXES.search(title) else [])
    ids, wp_names = [], {}
    for t in tries:                                                      # Wikipedia first: one search finds most films
        for q in [f"{t} {year} film" if year else f"{t} film"] + ([f"{t} animated film"] if prefer_animated else []):
            for page, qid in _wp_films(q):
                if qid not in ids: ids.append(qid)
                wp_names.setdefault(qid, re.sub(r"\s*\([^)]*\)\s*$", "", page))   # "Cars (film)" -> "Cars"
    if not ids:                                                          # then Wikidata's own searches
        for t in tries:
            for q in _wd_text_search(t) + [h["id"] for h in _search(t, r"film|movie|animat|anime|feature|short|special")]:
                if q not in ids: ids.append(q)
    if not ids: return None, None
    ents = _entities(ids[:20], "claims|labels|descriptions|aliases")
    best, best_score = None, 0.0
    for qid, ent in ents.items():
        names = [_label(ent) or "", wp_names.get(qid, "")] + [a.get("value", "") for a in ent.get("aliases", {}).get("en", [])]
        sim = max(_alike(t, n) for t in tries for n in names if n)
        y = _year(ent)
        score = sim + (0.25 if year and y == year else 0.1 if year and y and abs(y - year) == 1 else -0.15 if year and y else 0)
        if not set(_claim_ids(ent, "P31")) & set(FILM_TYPES) and not re.search(r"film|movie|special", (ent.get("descriptions", {}).get("en", {}) or {}).get("value", ""), re.I):
            score -= 0.3                                                       # not a film (a book, a character, a series)
        desc = ((ent.get("descriptions", {}).get("en", {}) or {}).get("value", "") + " " + _wp_text.get(qid, "")).lower()
        if prefer_animated and re.search(r"animat|cartoon|anime", desc): score += 0.12       # in the cartoon folder: the cartoon one
        if score > best_score: best, best_score = (qid, ent), score
    return best if best and best_score >= 0.72 else (None, None)

FSK = {"0": "G", "6": "PG", "12": "PG-13", "16": "R", "18": "NC-17"}

class LookupFailed(RuntimeError): pass

def film_facts(title, year=None, prefer_animated=False):
    """{animated, adult_animation, family_film, rating ('G'|'PG'|'PG-13'|'R'|'NC-17'|None), name, year} for a movie, or None.
    Wikidata: 'instance of', genres and description (animated?); rating from the MPA rating, else BBFC, else FSK."""
    def make():
        qid, ent = find_film(title, year, prefer_animated)
        if not qid: return None
        return _facts_of(qid, ent, title, year)
    key = f"wd:facts3:{_norm(title)}|{year or ''}"              # one answer per title, kept: the next sort doesn't look again
    c = M.cache(); hit = c.get(key)
    if hit is not None and time.time() - hit.get("_at", 0) < (120 if hit.get("v") else 7) * 86400:   # misses are tried again in a week
        return hit.get("v")
    before = failed[0]
    v = make()
    if v is None and failed[0] > before:                                 # the site didn't answer: not "not found", and not remembered
        raise LookupFailed("couldn't reach Wikipedia/Wikidata")
    c[key] = {"_at": time.time(), "v": v}; M.save_cache()
    return v

def _facts_of(qid, ent, title="", year=None):
    """rating, genres, animated… from a film's Wikidata entity"""
    if True:
        kinds = _claim_ids(ent, "P31") + _claim_ids(ent, "P136") + _claim_ids(ent, "P2360")       # type, genre, audience
        mpa, bbfc, fsk = _claim_ids(ent, "P1657"), _claim_ids(ent, "P2629"), _claim_ids(ent, "P1981")
        labels = {k: (_label(e) or "") for k, e in _entities(list(dict.fromkeys(kinds + mpa + bbfc + fsk)), "labels").items()}
        desc = (ent.get("descriptions", {}).get("en", {}) or {}).get("value", "")
        wp = _wp_text.get(qid, "")                                       # Wikipedia's own words: "is a 2009 American animated film"
        words = (" ".join(labels.get(k, "") for k in kinds) + " " + desc + " " + wp).lower()
        rating = next((r for r in (_rating_from(labels.get(k)) for k in mpa) if r), None)
        if not rating:
            for k in bbfc:
                m = re.search(r"(R18|12A|UC|U|PG|12|15|18)\b", labels.get(k, "").upper())
                if m: rating = BBFC[m.group(1)]; break
        if not rating:
            for k in fsk:
                m = re.search(r"\b(0|6|12|16|18)\b", labels.get(k, ""))
                if m: rating = FSK[m.group(1)]; break
        live = "live-action" in words or "live action" in words                 # Mary Poppins, Enchanted: not cartoons
        genres = genre_from([labels.get(k, "") for k in _claim_ids(ent, "P136")] + [wp])        # saved for the genre sort too
        return {"qid": qid, "name": _label(ent) or title, "year": _year(ent) or year, "genres": genres,
                "animated": bool(re.search(r"animat|cartoon|anime|stop[- ]motion|computer-generated|claymation", words)) and not live,
                "adult_animation": bool(re.search(r"adult anim|erotic|pornograph|adult swim", words)),
                "family_film": bool(re.search(r"children|family film|family-oriented|kids|preschool|fairy tale", words)),
                "rating": rating}

# ---------------------------------------------------------------- full details for the Library (and covers)
def fetch_bytes(url, limit=8 * 2**20):
    """a picture (or any file) from the web, or None"""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.read(limit)
    except Exception as e: log.info("couldn't download %s: %s", url[:100], e); return None

def _claim_values(ent, prop):
    out = []
    for c in ent.get("claims", {}).get(prop, []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if v is not None: out.append((v, c))
    return out

def _poster_of(ent):
    """the film's poster: the picture at the top of its English Wikipedia page"""
    title = (ent.get("sitelinks", {}).get("enwiki") or {}).get("title")
    if not title: return None
    d = _json(f"{WP}?action=query&format=json&prop=pageimages&piprop=thumbnail|original&pithumbsize=600&titles={urllib.parse.quote(title)}")
    for page in ((d or {}).get("query", {}).get("pages") or {}).values():
        t = page.get("thumbnail") or page.get("original")
        if t and t.get("source"): return t["source"]
    return None

def film_details(title, year=None, prefer_animated=False, qid=None):
    """everything the Library shows about a movie: {qid, name, year, rating, genres[], runtime (min), directors[], cast[],
    imdb, series, series_qid, order (its number in the series), description, cover_url, animated} or None"""
    def make():
        nonlocal qid
        facts = None
        if not qid:
            facts = film_facts(title, year, prefer_animated)
            if not facts: return None
            qid = facts["qid"]
        ent = _entities([qid], "claims|labels|descriptions|sitelinks").get(qid, {})
        if not ent: return None
        if facts is None:                                                # looked up by its id: rating and genres from the entity
            try: facts = _facts_of(qid, ent, _label(ent) or title, year)
            except Exception: facts = {"rating": None, "genres": [], "animated": False}
        dirs, cast = _claim_ids(ent, "P57")[:3], _claim_ids(ent, "P161")[:6]
        series_ids = _claim_ids(ent, "P179")
        names = {k: _label(e) or "" for k, e in _entities(list(dict.fromkeys(dirs + cast + series_ids[:1])), "labels").items()}
        runtime = None
        for v, _ in _claim_values(ent, "P2047"):
            try: runtime = int(round(float(str(v.get("amount", "0")).lstrip("+")))); break
            except (ValueError, AttributeError): pass
        imdb = next((v for v, _ in _claim_values(ent, "P345") if isinstance(v, str) and v.startswith("tt")), None)
        order = None
        for c in ent.get("claims", {}).get("P179", [])[:1]:
            for q in (c.get("qualifiers", {}) or {}).get("P1545", []):
                try: order = int(re.sub(r"\D", "", q.get("datavalue", {}).get("value", "")) or 0) or None
                except ValueError: pass
        return {"qid": qid, "name": _label(ent) or title, "year": _year(ent) or year, "rating": facts.get("rating"),
                "genres": facts.get("genres") or [], "animated": facts.get("animated"), "runtime": runtime,
                "directors": [names.get(d) for d in dirs if names.get(d)], "cast": [names.get(c) for c in cast if names.get(c)],
                "imdb": imdb, "series": names.get(series_ids[0]) if series_ids else None,
                "series_qid": series_ids[0] if series_ids else None, "order": order,
                "description": (ent.get("descriptions", {}).get("en", {}) or {}).get("value", ""),
                "cover_url": _poster_of(ent)}
    return _cached(f"wd:details1:{qid or ''}|{_norm(title)}|{year or ''}", make, days=120)

def series_films(series_qid):
    """the films in a film series, in release order: [(qid, name, year)]"""
    def make():
        q = ("SELECT ?f ?fLabel (MIN(YEAR(?d)) AS ?y) WHERE { ?f wdt:P179 wd:%s . ?f wdt:P31/wdt:P279* wd:Q11424 . "
             "OPTIONAL { ?f wdt:P577 ?d } SERVICE wikibase:label { bd:serviceParam wikibase:language \"en\". } } "
             "GROUP BY ?f ?fLabel ORDER BY ?y") % series_qid
        d = _json(f"{SPARQL}?format=json&query={urllib.parse.quote(q)}", accept="application/sparql-results+json")
        out = []
        for b in (d or {}).get("results", {}).get("bindings", []):
            f = b.get("f", {}).get("value", "").rsplit("/", 1)[-1]; name = b.get("fLabel", {}).get("value"); y = b.get("y", {}).get("value")
            if f and name and not re.match(r"Q\d+$", name): out.append((f, name, int(y) if y else None))
        return out
    return _cached(f"wd:seriesfilms:{series_qid}", make, days=60)

def qid_for_imdb(tconst):
    """the Wikidata item with this IMDb number (exact), or None"""
    def make():
        d = _json(f"{WD}?action=query&list=search&format=json&srsearch=haswbstatement:P345={urllib.parse.quote(tconst)}")
        hits = ((d or {}).get("query") or {}).get("search") or []
        return hits[0]["title"] if hits else None
    return _cached(f"wd:imdb:{tconst}", make, days=180)

def show_id_for_imdb(tconst):
    """TVmaze's show number for an IMDb number (exact), or None"""
    def make():
        d = _json(f"{TVMAZE}/lookup/shows?imdb={urllib.parse.quote(tconst)}")
        return (d or {}).get("id")
    return _cached(f"tv:imdb:{tconst}", make, days=180)

def from_link(text):
    """what a pasted link or id points at: ('imdb', 'tt…') | ('wikipedia', 'Page title') | ('tvmaze', 123) | None"""
    t = (text or "").strip()
    m = re.search(r"\b(tt\d{6,9})\b", t)
    if m: return ("imdb", m.group(1))
    m = re.search(r"wikipedia\.org/wiki/([^?#\s]+)", t)
    if m: return ("wikipedia", urllib.parse.unquote(m.group(1)).replace("_", " "))
    m = re.search(r"tvmaze\.com/shows/(\d+)", t)
    if m: return ("tvmaze", int(m.group(1)))
    m = re.search(r"wikidata\.org/wiki/(Q\d+)", t)
    if m: return ("wikidata", m.group(1))
    return None

def qid_for_wikipedia(page):
    d = _json(f"{WP}?action=query&format=json&prop=pageprops&ppprop=wikibase_item&titles={urllib.parse.quote(page)}")
    for p in ((d or {}).get("query", {}).get("pages") or {}).values():
        q = (p.get("pageprops") or {}).get("wikibase_item")
        if q: return q
    return None

TVMAZE = "https://api.tvmaze.com"

def show_details(title, year=None, show_id=None):
    """a TV show for the Library: {id, name, years, genres[], rating, network, summary, cover_url, seasons{n: cover_url}} or None"""
    def make():
        if show_id: d = _json(f"{TVMAZE}/shows/{show_id}?embed[]=seasons")
        else: d = _json(f"{TVMAZE}/singlesearch/shows?q={urllib.parse.quote(f'{title} {year}' if year else title)}&embed[]=seasons")
        if not d or not d.get("id"): return None
        prem, end = (d.get("premiered") or "")[:4], (d.get("ended") or "")[:4]
        seasons = {}
        for s_ in (d.get("_embedded") or {}).get("seasons") or []:
            img = (s_.get("image") or {}).get("original") or (s_.get("image") or {}).get("medium")
            if s_.get("number") is not None and img: seasons[str(s_["number"])] = img
        summary = re.sub(r"<[^>]+>", "", d.get("summary") or "").strip()
        return {"id": d["id"], "name": d.get("name") or title, "years": f"{prem}–{end or ('' if d.get('status') == 'Running' else '')}".strip("–") or None,
                "year": int(prem) if prem else None, "genres": d.get("genres") or [], "rating": (d.get("rating") or {}).get("average"),
                "network": ((d.get("network") or d.get("webChannel") or {}) or {}).get("name"), "status": d.get("status"),
                "summary": summary, "cover_url": (d.get("image") or {}).get("original") or (d.get("image") or {}).get("medium"),
                "seasons": seasons, "imdb": (d.get("externals") or {}).get("imdb")}
    return _cached(f"tv:details1:{show_id or ''}|{title.lower()}|{year or ''}", make, days=14)

CAA = "https://coverartarchive.org"

def album_details(artist, album):
    """an album from MusicBrainz: {mbid, artist, album, year, tracks: [(disc, number, title)], genre, cover_url} or None"""
    artist, album = (artist or "").strip(), (album or "").strip()
    if not album: return None
    def make():
        q = f'release:"{album}"' + (f' AND artist:"{artist}"' if artist else "")
        d = _mb(f"/release/?limit=8&query={urllib.parse.quote(q)}") or {}
        rels = [r for r in d.get("releases", []) if int(r.get("score", 0)) >= 85]
        if not rels: return None
        official = [r for r in rels if r.get("status") == "Official"] or rels
        r = sorted(official, key=lambda x: (x.get("date") or "9999"))[0]           # the first release of it
        full = _mb(f"/release/{r['id']}?inc=recordings+artist-credits+release-groups+genres") or {}
        credit = full.get("artist-credit") or r.get("artist-credit") or []
        name = "".join(c.get("name", "") + c.get("joinphrase", "") for c in credit).strip() or artist
        tracks = []
        for m in full.get("media") or []:
            for t in m.get("tracks") or []:
                try: tracks.append((m.get("position") or 1, int(t.get("number") or t.get("position") or 0), t.get("title") or ""))
                except ValueError: tracks.append((m.get("position") or 1, t.get("position") or 0, t.get("title") or ""))
        rg = (full.get("release-group") or {}).get("id")
        genres = [g["name"] for g in sorted(full.get("genres") or (full.get("release-group") or {}).get("genres") or [], key=lambda g: -g.get("count", 0))]
        year = (r.get("date") or "")[:4]
        return {"mbid": r["id"], "group": rg, "artist": name, "album": full.get("title") or r.get("title") or album,
                "year": int(year) if year.isdigit() else None, "tracks": tracks, "genre": music_genre(genres) or None,
                "cover_url": f"{CAA}/release-group/{rg}/front-500" if rg else f"{CAA}/release/{r['id']}/front-500"}
    return _cached(f"mb:album1:{artist.lower()}|{album.lower()}", make, days=180)

# ---------------------------------------------------------------- MusicBrainz
MUSIC_GENRES = [("k-pop", "K-Pop"), ("hip hop", "Hip-Hop"), ("hip-hop", "Hip-Hop"), ("rap", "Hip-Hop"), ("trap", "Hip-Hop"),
                ("r&b", "R&B"), ("rhythm and blues", "R&B"), ("soul", "Soul"), ("funk", "Funk"), ("disco", "Disco"),
                ("country", "Country"), ("bluegrass", "Country"), ("heavy metal", "Metal"), ("metal", "Metal"), ("punk", "Punk"),
                ("grunge", "Rock"), ("indie", "Indie"), ("alternative", "Alternative"), ("emo", "Rock"), ("rock", "Rock"),
                ("electronic", "Electronic"), ("house", "Electronic"), ("techno", "Electronic"), ("edm", "Electronic"),
                ("dubstep", "Electronic"), ("trance", "Electronic"), ("drum and bass", "Electronic"), ("synth", "Electronic"),
                ("dance", "Dance"), ("pop", "Pop"), ("jazz", "Jazz"), ("blues", "Blues"), ("classical", "Classical"),
                ("orchestra", "Classical"), ("opera", "Classical"), ("soundtrack", "Soundtrack"), ("score", "Soundtrack"),
                ("reggaeton", "Latin"), ("latin", "Latin"), ("reggae", "Reggae"), ("folk", "Folk"), ("singer-songwriter", "Folk"),
                ("gospel", "Gospel"), ("christian", "Gospel"), ("ambient", "Ambient"), ("lo-fi", "Lo-Fi")]

def music_genre(tags):
    """the folder genre for a list of genre words (the first that matches, most popular first)"""
    for t in tags:
        low = t.lower()
        for word, name in MUSIC_GENRES:
            if word in low: return name
    return None

def _mb(path):
    return _json(f"{MB}{path}{'&' if '?' in path else '?'}fmt=json", wait=1.1, last=_mb_last)       # MusicBrainz: 1 call a second

def artist_genre(artist_id):
    def make():
        d = _mb(f"/artist/{artist_id}?inc=genres+tags") or {}
        tags = sorted(d.get("genres") or d.get("tags") or [], key=lambda g: -g.get("count", 0))
        return music_genre([g["name"] for g in tags])
    return _cached(f"mb:artistgenre:{artist_id}", make, days=180)

def song(artist, title):
    """{artist, title, album, genre} from MusicBrainz, or None when it isn't a confident match"""
    title = (title or "").strip(); artist = (artist or "").strip()
    if not title: return None
    def make():
        q = f'recording:"{title}"' + (f' AND artist:"{artist}"' if artist else "")
        d = _mb(f"/recording/?limit=5&query={urllib.parse.quote(q)}") or {}
        recs = [r for r in d.get("recordings", []) if int(r.get("score", 0)) >= (85 if artist else 100)]
        if not recs: return None
        r = recs[0]; credit = r.get("artist-credit") or []
        name = "".join(c.get("name", "") + c.get("joinphrase", "") for c in credit).strip() or artist
        if not artist and len({(x.get("artist-credit") or [{}])[0].get("name") for x in recs[:3]}) > 1: return None   # too many songs by that name
        album = next((rel.get("title") for rel in r.get("releases", []) if rel.get("status") == "Official"), None)
        tags = [t["name"] for t in sorted(r.get("tags") or [], key=lambda t: -t.get("count", 0))]
        genre = music_genre(tags) or (artist_genre(credit[0]["artist"]["id"]) if credit and credit[0].get("artist") else None)
        return {"artist": name, "title": r.get("title") or title, "album": album, "genre": genre}
    return _cached(f"mb:song:{artist.lower()}|{title.lower()}", make, days=180)

# ---------------------------------------------------------------- the web
def web_search(query, n=6):
    """[(title, url, snippet)] from DuckDuckGo's plain HTML results"""
    t = _get("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query), accept="text/html") or ""
    out = []
    for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>', t, re.S):
        url = m.group(1)
        if "uddg=" in url: url = urllib.parse.unquote(re.search(r"uddg=([^&]+)", url).group(1))
        clean = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        out.append((clean(m.group(2)), url, clean(m.group(3))))
        if len(out) >= n: break
    return out

@tool("search_web", "Search the web and get the top results (titles, links, short snippets). Use it for anything that needs "
      "up-to-date or outside information, like facts about a show, movie, song, person or product.", {"query": "what to search for"})
def search_web(query):
    res = web_search(query)
    if not res: return "The search didn't return anything (or the internet isn't reachable)."
    return "\n\n".join(f"{t}\n{u}\n{s}" for t, u, s in res)
