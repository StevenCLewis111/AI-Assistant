"""
router.py: the assistant's skills. Every file in tools/ adds its skills with @tool, and the brain picks which one to use.

    from router import tool

    @tool("open_website", "Open a website in the browser.", {"url": "The address, e.g. https://example.com"})
    def open_website(url): ...                 # returns text the brain reads back

    @tool("delete_file", "...", {...}, dangerous=True)   # asks you first (Yes / No) before it runs

Parameters are {name: description} (all text, all required) or a full JSON schema for anything fancier.

    @tool("organize_folder", "...", {...}, dangerous=True, explain=preview)
        preview(**args) -> the "Allow this?" text (e.g. the plan of every move). It may raise Skip("nothing to do") to
        answer without asking.
"""
import os, re, json, time, urllib.error, inspect, importlib, pkgutil, traceback
import config as C, logs

log = logs.get(__name__)
TOOLS = {}
FAILED = []                           # tools/*.py files that didn't load (the self-test after an update checks this)

class Skip(Exception):
    """raised by a skill's explain() when there's nothing to ask about; the message goes back to the brain"""

def tool(name, description, params=None, dangerous=False, explain=None, addon=None):
    """addon="fun-weather": the skill only exists for the brain once that add-on is downloaded / turned on (Downloads tab)"""
    def wrap(fn):
        if isinstance(params, dict) and params.get("type") == "object": schema = params
        else:
            props = {k: {"type": "string", "description": v} for k, v in (params or {}).items()}
            optional = {p.name for p in inspect.signature(fn).parameters.values() if p.default is not inspect.Parameter.empty}
            schema = {"type": "object", "properties": props, "required": [k for k in props if k not in optional]}
        TOOLS[name] = dict(name=name, description=description, schema=schema, fn=fn, dangerous=dangerous, explain=explain, addon=addon)
        return fn
    return wrap

def load_all():
    """import every module in tools/ (each one registers its skills); a broken file is logged and skipped"""
    import tools
    for m in pkgutil.iter_modules(tools.__path__):
        try: importlib.import_module(f"tools.{m.name}")
        except Exception:
            FAILED.append(m.name); log.error("couldn't load tools/%s.py:\n%s", m.name, traceback.format_exc())
    log.info("skills loaded: %s", ", ".join(sorted(TOOLS)))
    return TOOLS

def available(t):
    """is this skill switched on? (skills from a skill pack need the pack; the rest always are)"""
    a = t.get("addon")
    if not a: return True
    import addons
    for one in ([a] if isinstance(a, str) else a):                    # a list: any one of them will do
        item = addons.BY_ID.get(one)
        if item and addons.status(item) == "installed": return True
    return False

def schemas():
    """the skills in the shape the brain expects (OpenAI tools); skills from add-ons that aren't there are left out"""
    return [{"type": "function", "function": {"name": t["name"], "description": t["description"] + (" (Asks the user first.)" if t["dangerous"] else ""),
                                              "parameters": t["schema"]}} for t in TOOLS.values() if available(t)]

PATHLIKE = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\|/|~[\\/]?)")
SYSTEM = re.compile(r"^[A-Za-z]:[\\/](?:windows|program files|program files \(x86\)|programdata)(?:[\\/]|$)", re.I)

def _outside(args):
    """the first path in a skill's arguments that's outside her allowed folders, or None"""
    from tools.safe_paths import resolve, NotAllowed
    for v in args.values():
        if isinstance(v, str) and PATHLIKE.match(v.strip().strip('"')):
            try: resolve(v)
            except NotAllowed: return v.strip().strip('"')
    return None

def _folder_for(path):
    """the folder to allow for a path: the path itself if it's a folder, else the folder it's in (never a system folder)"""
    from tools.safe_paths import system_folder
    if system_folder(path): return None
    p = os.path.abspath(os.path.expanduser(path))
    while p and not os.path.isdir(p):
        up = os.path.dirname(p)
        if up == p: break
        p = up
    return p or None

def run(name, args, confirm=None):
    """run a skill and return its result as text. confirm(question) -> True/False is asked before a dangerous one.
    Errors come back as text too, so the brain can explain them instead of the app crashing."""
    t = TOOLS.get(name)
    if not t: return f"Error: there's no skill called {name!r}."
    if not available(t): return f"That skill needs an add-on that isn't there yet: open the Downloads tab and get it."
    if not isinstance(args, dict) or "_raw" in args: return f"Error: the arguments for {name} weren't valid JSON."
    outside = _outside(args)
    if outside:                                     # a folder she isn't allowed in yet: ask, instead of giving up
        folder = _folder_for(outside)
        if not folder: return f"I can't use {outside}: that's one of Windows' own system folders, so I keep out of it."
        if not (confirm and confirm(f"I'm not allowed to use {folder} yet.\n\nLet me use it? (It's added to the folders I may use: Settings > Folders.)")):
            return (f"I'm not allowed to use {outside}. Tell the user: allow it when I ask, or add {folder} in Settings > Folders. "
                    "Then try again.")
        C.set("tools.allowed_folders", list(dict.fromkeys((C.get("tools.allowed_folders") or []) + [folder])))
        log.info("allowed a new folder: %s", folder)
    if t["dangerous"]:
        if t.get("explain"):
            try: question = t["explain"](**args)
            except Skip as s: return str(s)
            except TypeError as e: return f"Error: wrong arguments for {name}: {e}"
            except Exception as e:
                log.error("preview for %s failed:\n%s", name, traceback.format_exc()); return f"Error: couldn't prepare {name}: {e}"
        else:
            question = t["description"].split(" (")[0].rstrip(".") + "?" + ("\n\n" + "\n".join(f"{k}: {v}" for k, v in args.items()) if args else "")
        if not (confirm and confirm(question)):
            log.info("skill %s declined by the user", name); return "The user said no, so it wasn't done."
    t0 = time.time()
    try:
        result = t["fn"](**args)
        out = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
    except TypeError as e: out = f"Error: wrong arguments for {name}: {e}"
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:            # no internet, site down, firewall…
        why = getattr(e, "reason", e)
        log.warning("skill %s couldn't get online: %s", name, why)
        out = f"I couldn't reach the internet for that ({str(why)[:120]}). Tell the user to check the connection and try again."
    except Exception as e:
        log.error("skill %s failed:\n%s", name, traceback.format_exc()); out = f"Error: {name} failed: {e}"
    log.info("skill %s(%s) -> %d chars in %.2fs", name, json.dumps(args, ensure_ascii=False)[:200], len(out), time.time() - t0)
    return out[:8000]

# ---------------------------------------------------------------- which skills to offer for a request
# A small brain on a home PC does much better choosing from ~16 skills that fit the request than from all 60
# (and the full list costs ~5,000 tokens on every message). The few always-useful ones are always offered.
ALWAYS = ["open_folder_or_file", "open_app", "search_web", "calculate", "remember", "list_folder", "rename_item"]
SYNONYMS = {"explorer": "folder open", "files": "folder file", "mp4": "convert video", "mp3": "convert music", "mkv": "convert video",
            "avi": "convert video", "flac": "convert music", "wav": "convert music", "change": "convert", "turn": "convert",
            "tidy": "tidy organize sort", "clean": "tidy organize", "sort": "tidy organize", "organize": "tidy sort", "organise": "tidy sort",
            "arrange": "tidy organize", "rearrange": "tidy organize", "rename": "tidy rename", "genre": "tidy media",
            "episode": "tidy media show report name seasons episodes", "episodes": "tidy media show report name seasons episodes", "season": "tidy media show name seasons episodes", "seasons": "tidy media show name seasons episodes",
            "missing": "report tidy media", "series": "show tidy media", "show": "show media", "shows": "show tidy media",
            "movie": "tidy media movie", "movies": "tidy media movie", "film": "movie media", "music": "tidy music convert",
            "song": "tidy music", "songs": "tidy music", "artist": "music tidy", "duplicate": "duplicates", "copies": "duplicates",
            "claude": "claude account", "account": "claude account", "accounts": "claude account", "check": "check names show", "standard": "check names show", "format": "check names show", "follow": "check names show", "naming": "check names show rename", "named": "check names", "match": "check names", "google": "search web", "internet": "search web", "online": "search web", "look": "search", "lookup": "search",
            "who": "search wikipedia", "what": "search", "update": "updates zip", "upgrade": "updates zip", "zip": "zip update", "unzip": "zip update", "github": "github publish",
            "addon": "addons download", "addons": "addons download", "download": "download addons", "install": "download addons",
            "look": "look picture", "photo": "picture look", "picture": "picture look", "image": "picture look convert",
            "screen": "lock", "lock": "lock", "sleep": "sleep", "restart": "restart", "shutdown": "shutdown", "volume": "media control",
            "pause": "media control", "play": "media control", "skip": "media control", "outfit": "look change", "hair": "look change",
            "glasses": "look change", "yourself": "look change", "weather": "weather", "joke": "joke", "trivia": "trivia quiz",
            "quiz": "trivia", "define": "define word", "meaning": "define word", "dollars": "currency", "euros": "currency",
            "dice": "dice roll", "coin": "coin flip", "pick": "pick choose", "space": "space nasa", "nasa": "space",
            "remind": "reminder set", "reminder": "reminder set list cancel", "reminders": "reminder list cancel", "timer": "timer set",
            "alarm": "reminder timer", "wake": "reminder", "remember": "remember", "forget": "forget", "know": "remember",
            "calculate": "calculate", "math": "calculate", "plus": "calculate", "minus": "calculate", "times": "calculate",
            "percent": "calculate", "convert": "convert calculate", "much": "calculate currency", "many": "calculate",
            "link": "read web page", "url": "read web page", "http": "read web page", "https": "read web page", "www": "read web page",
            "page": "read web page", "article": "read web page", "website": "web page open", "clipboard": "clipboard copy read",
            "copy": "clipboard copy", "copied": "clipboard read", "paste": "clipboard read", "folder": "folder rename list clean",
            "folders": "folder rename clean names", "name": "rename", "names": "rename clean folder",
            "screen": "look screen lock", "see": "look screen picture", "error": "look screen", "window": "look screen",
            "pdf": "read document", "document": "read document", "doc": "read document", "docx": "read document", "word": "read document",
            "note": "save note", "notes": "save note", "list": "save note list", "write": "save note write file", "save": "save note write file",
            "jot": "save note", "loud": "volume set", "quiet": "volume set", "louder": "volume", "quieter": "volume", "volume": "volume set media",
            "summarise": "read document web page", "summarize": "read document web page", "read": "read document web page"}
STOP = set("a an the to of in on for and or my me i you your it its is are be can could would please this that with from at by "
           "do does did all any some into out up down what's whats then than them they there here just like also".split())

def _words(text): return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1]

def _scores(text, every):
    want = []
    for w in _words(text): want += [w] + SYNONYMS.get(w, "").split()
    stems = {w[:5] for w in want}
    out = {}
    for s in every:
        f = s["function"]; name = f["name"]
        nwords = {w[:5] for w in name.split("_")}; dwords = {w[:5] for w in _words(f.get("description", ""))}
        score = 3 * len(stems & nwords) + len(stems & dwords)
        if score >= 2: out[name] = score                                 # one stray word in a description isn't enough
    return out

def pick(text, limit=16, context="", keep=()):
    """the skills to offer for this request (schemas), best first.
    context: what the user said just before (a follow-up like "no, the other folder" doesn't name the skill again);
    keep: skills that must stay on offer (the ones she just used, so she can redo or fix them)."""
    every = schemas()
    if len(every) <= limit: return every
    by = {s["function"]["name"]: s for s in every}
    chosen = [n for n in dict.fromkeys(keep) if n in by][:8]
    now, before = _scores(text, every), _scores(context, every) if context else {}
    ranked = sorted(set(now) | set(before), key=lambda n: -(now.get(n, 0) * 2 + before.get(n, 0)))   # this message counts most
    for n in ranked:
        if len(chosen) >= limit - 2: break
        if n not in chosen: chosen.append(n)
    for n in ALWAYS:
        if n not in chosen and len(chosen) < limit: chosen.append(n)
    return [by[n] for n in chosen if n in by]
