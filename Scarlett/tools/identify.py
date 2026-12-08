"""
identify.py: when a name doesn't say what something is, she listens and watches.

    identify_song(path)    -> {artist, title, album, how} or None
        1. a sound fingerprint (Chromaprint's fpcalc + AcoustID), when fpcalc is installed and ACOUSTID_API_KEY is set
        2. she listens: ~40 s from the middle, written down with Whisper; the words are searched as lyrics and the song
           checked on MusicBrainz
    identify_video(path)   -> {kind: movie|show, name, year, how} or None
        1. she watches: frames from the opening (title card) and the end (credits) are read (RapidOCR, or her picture
           brain), and the words are checked against Wikipedia/Wikidata and TVmaze
        2. she listens: a minute of dialogue written down with Whisper and searched as a quote
Nothing is moved or renamed here: it only tells the Library, Tidy and the sorts what the file is (and how she knows).
Whisper comes with the "Talk to her on the PC" add-on; reading text with the "Read text in videos" add-on.
"""
import os, re, json, subprocess, shutil, importlib.util
import config as C, logs
from router import tool
from tools import lookup as L, media as M

log = logs.get(__name__)
RATE = 16000

def _ffmpeg():
    from tools import convert as V
    return V.ffmpeg()

def _no_window():
    from tools import convert as V
    return V.NO_WINDOW

def duration(path):
    try:
        from tools import convert as V
        return float(V.probe(path)["duration"] or 0)
    except Exception: return 0.0

# ---------------------------------------------------------------- listening
def can_hear(): return bool(importlib.util.find_spec("faster_whisper"))

def audio(path, start, seconds):
    """seconds of sound from start, as 16 kHz mono float32 samples (numpy), or None"""
    try:
        import numpy as np
        r = subprocess.run([_ffmpeg(), "-hide_banner", "-loglevel", "error", "-ss", str(max(0, start)), "-t", str(seconds), "-i", path,
                            "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"], capture_output=True, timeout=120, creationflags=_no_window())
        if r.returncode != 0 or not r.stdout: return None
        return np.frombuffer(r.stdout, dtype="float32")
    except Exception as e: log.info("couldn't take the sound from %s: %s", path, e); return None

def hear(path, start, seconds=40):
    """what's said or sung there, written down (Whisper)"""
    if not can_hear(): return ""
    a = audio(path, start, seconds)
    if a is None or not len(a): return ""
    try:
        import ears
        segs, _ = ears.model().transcribe(a, language="en", vad_filter=True)
        return " ".join(s.text.strip() for s in segs).strip()
    except Exception as e: log.info("couldn't write down %s: %s", path, e); return ""

def _phrases(text, n=2):
    """the best lines to search for: 6–12 words, not too short, no [Music] markers"""
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)|♪", " ", text)
    parts = [p.strip(" ,.!?\"'") for p in re.split(r"[.!?\n]+", t) if p.strip()]
    good = [p for p in parts if 5 <= len(p.split()) <= 14] or [" ".join(t.split()[:10])]
    good.sort(key=lambda p: -len(set(p.lower().split())))
    return [p for p in good[:n] if p]

TITLE_PATTERNS = [
    re.compile(r"^(?P<artist>.+?)\s*[-–—]\s*(?P<title>.+?)\s+lyrics\b", re.I),               # Artist - Song Lyrics
    re.compile(r"^(?P<title>.+?)\s+lyrics\s*[-–—|:]\s*(?P<artist>.+?)(?:\s*[|-].*)?$", re.I),  # Song Lyrics - Artist
    re.compile(r"^(?P<title>.+?)\s+by\s+(?P<artist>.+?)(?:\s*[-–—|:].*)?$", re.I),               # Song by Artist
    re.compile(r"^(?P<artist>.+?)\s*[–—-]\s*(?P<title>[^|]+?)(?:\s*\|.*)?$", re.I),             # Artist – Song | site
]

def _song_guesses(results):
    out = []
    for title, url, snippet in results:
        t = re.sub(r"\s*\|\s*(?:genius|azlyrics|lyrics\.com|musixmatch|letras|songlyrics|youtube).*$", "", title, flags=re.I).strip()
        for pat in TITLE_PATTERNS:
            m = pat.match(t)
            if m:
                a, s = m.group("artist").strip(" \"'"), re.sub(r"\s*\(.*?\)\s*$", "", m.group("title")).strip(" \"'")
                if a and s and len(a) < 60 and len(s) < 90: out.append((a, s))
                break
    return list(dict.fromkeys(out))

def song_from_lyrics(path):
    d = duration(path)
    words = hear(path, max(20, d * 0.35) if d else 45, 40)
    if len(words.split()) < 5: return None
    for line in _phrases(words):
        results = L.web_search(f'"{line}" lyrics')
        for artist, title in _song_guesses(results)[:5]:
            found = L.song(artist, title)
            if found: return dict(found, how=f'heard the lyrics: "{line}"')
    return None

def fingerprint(path):
    """AcoustID: exact, when fpcalc (Chromaprint) is installed and you've added a free key (ACOUSTID_API_KEY)"""
    key = C.env("ACOUSTID_API_KEY") if hasattr(C, "env") else None
    fp = shutil.which("fpcalc") or next((p for p in (C.path("tools", "fpcalc.exe"), C.path("addons", "fpcalc.exe")) if os.path.exists(p)), None)
    if not key or not fp: return None
    try:
        r = subprocess.run([fp, "-json", path], capture_output=True, text=True, timeout=60, creationflags=_no_window())
        j = json.loads(r.stdout or "{}")
        import urllib.parse
        url = (f"https://api.acoustid.org/v2/lookup?client={key}&meta=recordings+releasegroups&duration={int(j['duration'])}"
               f"&fingerprint={urllib.parse.quote(j['fingerprint'])}")
        d = L._json(url) or {}
        for res in sorted(d.get("results") or [], key=lambda x: -x.get("score", 0)):
            if res.get("score", 0) < 0.6: break
            for rec in res.get("recordings") or []:
                artist = " & ".join(a["name"] for a in rec.get("artists") or [])
                if rec.get("title") and artist:
                    album = next((g.get("title") for g in rec.get("releasegroups") or [] if g.get("type") == "Album"), None)
                    return {"artist": artist, "title": rec["title"], "album": album, "how": "matched its sound (AcoustID)"}
    except Exception as e: log.info("fingerprint %s: %s", path, e)
    return None

def identify_song(path):
    return fingerprint(path) or song_from_lyrics(path)

# ---------------------------------------------------------------- watching
def frame(path, at):
    """one picture from the video at `at` seconds (PNG bytes), or None"""
    try:
        r = subprocess.run([_ffmpeg(), "-hide_banner", "-loglevel", "error", "-ss", str(max(0, at)), "-i", path, "-frames:v", "1",
                            "-vf", "scale='min(1280,iw)':-2", "-f", "image2pipe", "-vcodec", "png", "-"],
                           capture_output=True, timeout=60, creationflags=_no_window())
        return r.stdout if r.returncode == 0 and r.stdout else None
    except Exception: return None

def can_read(): return bool(importlib.util.find_spec("rapidocr_onnxruntime")) or _vision_model() is not None

_ocr = [None]
def read(png):
    """the words in a picture: [(text, height)] (bigger first), with RapidOCR, else her picture brain"""
    if importlib.util.find_spec("rapidocr_onnxruntime"):
        try:
            if _ocr[0] is None:
                from rapidocr_onnxruntime import RapidOCR
                _ocr[0] = RapidOCR()
            res, _ = _ocr[0](png)
            out = []
            for box, text, conf in res or []:
                if float(conf) < 0.6: continue
                h = abs(box[2][1] - box[0][1]); out.append((text.strip(), h))
            return sorted(out, key=lambda x: -x[1])
        except Exception as e: log.info("couldn't read the picture: %s", e)
    m = _vision_model()
    if m:
        try:
            import base64, urllib.request, local_ai
            body = json.dumps({"model": m, "stream": False, "prompt": "Write down exactly the words shown in this picture "
                               "(a title or credits), one line each. If there are none, write nothing.",
                               "images": [base64.b64encode(png).decode()]}).encode()
            r = urllib.request.urlopen(urllib.request.Request(local_ai.base() + "/api/generate", body,
                                                              {"Content-Type": "application/json"}), timeout=120)
            text = json.loads(r.read()).get("response", "")
            return [(ln.strip(), 10) for ln in text.splitlines() if ln.strip()]
        except Exception as e: log.info("picture brain couldn't read it: %s", e)
    return []

def _vision_model():
    """a picture-reading brain she has (moondream, gemma3, llava, qwen-vl…), or None"""
    try:
        import local_ai
        names = [m.lower() for m in (local_ai.installed() or [])]
        return next((n for n in names if re.search(r"moondream|gemma3|llava|qwen2\.5vl|qwen-vl|minicpm-v|llama3\.2-vision", n)), None)
    except Exception: return None

JUNK_LINES = re.compile(r"(?i)^(?:directed by|produced by|written by|screenplay|music by|starring|based on|presents|a .* production|"
                        r"executive producer|in association with|copyright|©|all rights reserved|www\.|http|\d+$)")

def _title_candidates(lines):
    """lines that could be a title: big text, 1–7 words, not credits boilerplate"""
    out = []
    for text, h in lines:
        t = re.sub(r"\s+", " ", text).strip(" .:-")
        if not t or JUNK_LINES.search(t) or not (1 <= len(t.split()) <= 7) or not re.search(r"[A-Za-z]{2}", t): continue
        out.append(t.title() if t.isupper() else t)
    return list(dict.fromkeys(out))

def video_from_screen(path):
    d = duration(path)
    times = [t for t in (3, 8, 15, 25, 40, 60, 90, 120, 180) if not d or t < d * 0.4]
    if d > 600: times += [d - 150, d - 90, d - 45]                       # the end credits
    seen = []
    for t in times:
        png = frame(path, t)
        if not png: continue
        for cand in _title_candidates(read(png)):
            if cand.lower() in (s.lower() for s in seen): continue
            seen.append(cand)
            facts = L.film_facts(cand) if d >= 50 * 60 or not d else None
            if facts and L._alike(cand, facts.get("name") or "") >= 0.8:
                return {"kind": "movie", "name": facts["name"], "year": facts.get("year"), "how": f'read "{cand}" on screen'}
            show = M.show_info(cand)
            if show and L._alike(cand, show["name"]) >= 0.8:
                return {"kind": "show", "name": show["name"], "year": None, "how": f'read "{cand}" on screen'}
            if not facts and d and d < 50 * 60:
                facts = L.film_facts(cand)
                if facts and L._alike(cand, facts.get("name") or "") >= 0.85:
                    return {"kind": "movie", "name": facts["name"], "year": facts.get("year"), "how": f'read "{cand}" on screen'}
        if len(seen) > 12: break
    return None

FILM_TITLE = re.compile(r"^(?P<name>.+?)\s*\((?:(?:TV\s+)?(?:Series|Movie|Mini-Series)\s*)?(?P<year>(?:19|20)\d\d)(?:[–-]\d{0,4})?\)", re.I)

def video_from_dialogue(path):
    d = duration(path)
    words = hear(path, max(60, d * 0.2) if d else 120, 60)
    if len(words.split()) < 8: return None
    for line in _phrases(words, 3):
        for title, url, snippet in L.web_search(f'"{line}" quote movie OR episode'):
            t = re.sub(r"\s*[-|].*$", "", re.sub(r"\s*-\s*(?:Quotes|Trivia).*$", "", title, flags=re.I)).strip()
            m = FILM_TITLE.match(title)
            name, year = (m.group("name").strip(), int(m.group("year"))) if m else (t, None)
            if not name or len(name) > 70: continue
            facts = L.film_facts(name, year)
            if facts: return {"kind": "movie", "name": facts["name"], "year": facts.get("year"), "how": f'heard "{line}"'}
            show = M.show_info(name)
            if show and L._alike(name, show["name"]) >= 0.85:
                return {"kind": "show", "name": show["name"], "year": None, "how": f'heard "{line}"'}
    return None

def identify_video(path):
    r = video_from_screen(path) if can_read() else None
    return r or (video_from_dialogue(path) if can_hear() else None)

def identify(path):
    e = os.path.splitext(path)[1].lower()
    if e in M.VIDEO: return identify_video(path)
    return identify_song(path)

def what_i_need():
    """what's missing for listening and watching, in words (empty when she has everything)"""
    miss = []
    if not can_hear(): miss.append('"Talk to her on the PC" (so she can listen)')
    if not can_read(): miss.append('"Read text in videos" (so she can read title cards and credits)')
    return " and ".join(miss)

@tool("identify_media", "Work out what a video or song is when its name doesn't say: she watches the title card and credits "
      "and listens to the dialogue or lyrics, then checks it online. Only tells you what it is; nothing is moved.",
      {"path": "Full path of the video or song"})
def identify_media(path):
    from tools.safe_paths import resolve, NotAllowed
    try: p = resolve(path)
    except NotAllowed as e: return str(e)
    if not os.path.isfile(p): return f"{p} isn't a file."
    miss = what_i_need()
    r = identify(p)
    if not r:
        return f"I couldn't tell what {os.path.basename(p)} is." + (f" (It would help to get {miss} from the Downloads tab.)" if miss else "")
    if "artist" in r: return f"{os.path.basename(p)} is {r['artist']} - {r['title']}" + (f" (album {r['album']})" if r.get("album") else "") + f": I {r['how']}."
    return f"{os.path.basename(p)} is {r['name']}" + (f" ({r['year']})" if r.get("year") else "") + f", a {'TV show' if r['kind'] == 'show' else 'movie'}: I {r['how']}."
