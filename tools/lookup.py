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

def _get(url, accept="application/json", wait=0.0, last=None):
    if last is not None:
        w = wait - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as r: return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 503): time.sleep(2 + attempt * 3); continue
            if e.code == 404: return None
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == 2: log.warning("lookup failed: %s (%s)", url[:120], e); return None
            time.sleep(1.5)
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
