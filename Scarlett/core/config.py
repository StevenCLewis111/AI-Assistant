"""
config.py: settings for the assistant.

    config/settings.json   your choices (made on first run from the defaults below; edit it or use the Settings menu)
    config/persona.md      who the assistant is and its rules (the system prompt)
    config/.env            API keys, one per line: ANTHROPIC_API_KEY=...  (never shared, never committed)

    import config as C
    C.get("brain.engine")          -> "ollama"
    C.set("brain.engine", "ollama")  (saved straight away)
"""
import os, json, copy, threading, time, shutil

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # the project folder
def path(*p): return os.path.join(APP, *p)

SETTINGS_FILE = path("config", "settings.json")
PERSONA_FILE = path("config", "persona.md")
ENV_FILE = path("config", ".env")

DEFAULTS = {
    "assistant_name": "The Scarlett Witch",                             # what the assistant is called (and, later, its wake word)
    "user_name": "Steve",
    "spell": {"check": True, "words": []},                              # spell check in the message box; words you added
    "library": {"gather": True, "folders": [], "every_minutes": 60,      # the Library: where your videos and music are
                "grab_covers": False,                                   # grab_covers: cover art next to each video and song
                "listen": True},                                        # listen/watch when a name doesn't say what it is
    "brain": {
        # ollama     the assistant's own local brain (Ollama on this PC; runs on the Arc A380). The default.
        # llama      a llama-server you run yourself, at "url"
        # openai     any OpenAI-compatible service (OpenAI, LM Studio, ...) at "url", key OPENAI_API_KEY
        # anthropic  Claude, key ANTHROPIC_API_KEY
        "engine": "ollama",
        "model": "qwen3:4b",
        "cloud_model": "claude-sonnet-5-5",                  # the Claude brain (engine anthropic): claude-sonnet-5-5 | claude-haiku-5-5 | claude-opus-5-5
        "eyes": "",                                         # picture-reading brain (Ollama); empty = the first one installed, else gemma3:4b                            # ~2 GB, fits the A380's 6 GB with room to spare; try "qwen3:8b" for smarter + slower
        "url": "http://127.0.0.1:8080/v1",
        "ollama_url": "http://127.0.0.1:11434/v1",
        "temperature": 0.6,
        "thinking": False,                                 # let Qwen think step by step before answering (smarter, much slower)
        "max_tokens": 2048,                                # room for an answer (thinking brains need it to get to the point)
        "context": 8192,                                   # how much conversation the local brain holds (older turns are condensed)
        "low_memory": True,                                # Ollama: one model at a time + a compressed conversation (local_ai.py)
    },
    "claude": {
        "accounts": [],                                    # [{"name": "Personal", "key": "ANTHROPIC_KEY_PERSONAL"}]: keys live in config/.env
        "active": "",                                      # which account Claude-as-her-brain uses
    },
    "tools": {
        "access": "everything",                            # everything (all drives, except Windows' system folders) | listed
        "allowed_folders": ["~/Documents", "~/Downloads", "~/Desktop", "~/Pictures", "~/Videos", "~/Music"],   # file tools can't look outside these
        "max_tool_rounds": 10,                              # tool calls the brain may make for one question
    },
    "ui": {
        "hotkey": "ctrl+alt+space",                        # shows / hides the window from any app
        "tray": True,
        "close_to_tray": False,                            # ✕ quits; True: ✕ only hides her by the clock (tray icon)
        "text_scale": 1.0,
        "always_on_top": False,
        "avatar_share": 0.4,                               # how much of the chat page's width is hers (drag the bar to change it)
    },
    "organize": {
        "rules": [],                                       # your own: [{"match": "*invoice*", "to": "C:\\Users\\steve\\Documents\\Finances"}]
    },
    "media": {
        "library": "",                                     # where sorted movies/shows go; empty = inside the folder being tidied
        "rename": True,                                    # tidy names: "The Expanse - S02E05 - Home.mkv", "Arrival (2016).mkv"
        "genre_order": [],                                 # which genre wins when a title has several; empty = Scarlett's order
        "movie_years": "remakes",                          # a movie's year in its name: remakes (only when two share the name) | always | never
        "number_series": True,                             # "01. Iron Man" in a series folder
        "episode_titles": True,                            # "Show S01E05 - Episode Title" (False: "Show S01E05")
        "season_folders": "show",                          # show: "Show Season 1" | plain: "Season 1" | padded: "Season 01"
        "track_numbers": True,                             # "01 - Song" (False: "Song")
    },
    "phone": {
        "enabled": False,                                  # Settings > Phone turns this on
        "network": "tailscale",                            # tailscale: private https address that works anywhere (voice works)
                                                           # wifi: plain address on your home Wi-Fi only (type or use the keyboard mic)
        "port": 8765,
        "token": "",                                       # the pairing key (made when you first pair; "New pairing code" replaces it)
    },
    "updates": {
        "repo": "StevenCLewis111/AI-Assistant",                # where new versions come from (GitHub releases)
        "auto_check": True,                                # look once a day and say when there's a new version
        "last_check": "",
        "available": "",
    },
    "avatar": {
        "show": True,                                      # the animated Scarlett in the PC window (the phone has its own switch)
        "view": "auto",                                    # auto (close-up to talk, full body otherwise) | close | full
        "look": {},                                        # her look from the character creator: styles, colours, sliders
        "saved": {},                                       # looks saved in the creator: {"name": look}
        "mode": "cartoon",                                 # cartoon | 3d (the realistic model, if you've added one)
    },
    "addons": {
        "packs": [],                                       # skill packs turned on in Downloads, e.g. ["fun-weather"]
    },
    "voice": {
        "speak": False,                                    # read answers out loud on the PC (needs the voice add-on + a voice)
        "name": "",                                        # which downloaded voice, e.g. en_US-amy-medium
        "speed": 1.0,
    },
    "units": "imperial",                                   # imperial (°F, mph) | metric (°C, km/h)
    "github": {
        "folder": "",                                      # your local copy of the repo; empty = C:\\Users\\<you>\\<repo name>
        "remote": "",                                      # empty = https://github.com/<updates.repo>.git
    },
    "speed": {"free_gpu": True},                              # how hard she works the PC: always her call (see core/speed.py)
    "convert": {
        "use_gpu": True,                                   # encode video on the Intel Arc graphics card (Quick Sync) when it can
        "ffmpeg": "",                                      # your own ffmpeg.exe; empty = the bundled one (imageio-ffmpeg)
    },
    "history_turns": 6,                                    # recent messages the brain sees in full (older ones are condensed into notes)
    "debug": False,
}

_lock = threading.RLock()
_data = None

def _merge(base, mine):
    out = copy.deepcopy(base)
    for k, v in (mine or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out

def _upgrade(d):
    """settings from older versions, brought up to date (once)"""
    done = d.setdefault("upgraded", [])
    if "brain-qwen3" not in done:                     # Llama 3.2 3B was the old default; it's poor at using skills
        if (d.get("brain") or {}).get("model") in (None, "llama3.2:3b"): d.setdefault("brain", {})["model"] = "qwen3:4b"
        if (d.get("tools") or {}).get("max_tool_rounds", 10) < 10: d["tools"]["max_tool_rounds"] = 10
        done.append("brain-qwen3")
    if "low-memory" not in done:                     # 12k of conversation was more than a 6 GB card could hold beside the brain
        b = d.setdefault("brain", {})
        if int(b.get("context") or 8192) > 8192: b["context"] = 8192
        done.append("low-memory")
    if "answer-room" not in done:                    # 1024 cut thinking brains off before they got to the skill
        b = d.setdefault("brain", {})
        if int(b.get("max_tokens") or 2048) < 2048: b["max_tokens"] = 2048
        done.append("answer-room")
    if "witch-name" not in done:                     # Steve: "change her name to The Scarlett Witch"
        if d.get("assistant_name", "Scarlett") == "Scarlett": d["assistant_name"] = "The Scarlett Witch"
        done.append("witch-name")
    if "witch-look" not in done:                     # The Scarlett Witch dresses the part (her face, hair and body stay as you made them)
        av = d.setdefault("avatar", {}); look = av.setdefault("look", {}) if isinstance(av.get("look", {}), dict) else {}
        look.update({"hat": "witch", "hatColour": "#3a1f5c", "top": "robe", "outfit": "#1c1c22", "accent": "#7a4fd6", "cape": "cape",
                     "capeColour": "#3a1f5c", "legwear": "striped", "tightsColour": "#1c1c22", "shoes": "witchboots", "shoesColour": "#1b1d27",
                     "necklace": "moon", "jewel": "#d9b45a", "prop": "wand", "room": "witch", "broom": "busy", "belt": "off"})
        av["look"] = look
        done.append("witch-look")
    if "condensed-history" not in done:              # older turns are condensed now, so she needs far fewer in full
        if d.get("history_turns", 16) > 6: d["history_turns"] = 6
        done.append("condensed-history")
    return d

def _read(path):
    """a settings file, or None if it isn't there; raises ValueError if it's damaged. A file another copy of her is
    writing at that moment (Windows says no for a split second) is tried again rather than taken as empty."""
    for attempt in range(8):
        if not os.path.exists(path): return None
        try:
            with open(path, encoding="utf-8") as f: d = json.load(f)
            if not isinstance(d, dict): raise ValueError("not a settings file")
            return d
        except PermissionError: time.sleep(0.15)
        except OSError: time.sleep(0.15)
        except ValueError:
            if attempt >= 2: raise
            time.sleep(0.15)                        # half-written by the other copy: wait and look again
    raise ValueError("couldn't open it")

def load():
    """settings.json over the defaults. Your settings are never replaced by blank defaults: a damaged or locked file falls
    back to the copy kept at the last good save (settings.json.bak), and a damaged one is kept aside, not overwritten."""
    global _data
    with _lock:
        mine, bak, fresh = None, SETTINGS_FILE + ".bak", False
        try: mine = _read(SETTINGS_FILE)
        except ValueError:
            try:
                keep = SETTINGS_FILE + time.strftime(".broken-%Y%m%d-%H%M%S")
                shutil.copyfile(SETTINGS_FILE, keep)
            except OSError: pass
            mine = None
        if mine is None:                            # missing or damaged: the last good copy, if there is one
            try: mine = _read(bak)
            except ValueError: mine = None
            fresh = mine is None
            mine = mine or {}
        before = json.dumps(mine.get("upgraded"))
        _data = _upgrade(_merge(DEFAULTS, mine))
        if fresh and os.path.exists(SETTINGS_FILE): return _data   # never write blank defaults over a file we couldn't read
        if not os.path.exists(SETTINGS_FILE) or json.dumps(_data.get("upgraded")) != before or not fresh and mine is not None and not os.path.exists(bak):
            save()
        return _data

def save():
    with _lock:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(_data, f, indent=2)
        for attempt in range(8):
            try:
                if os.path.exists(SETTINGS_FILE):
                    try: shutil.copyfile(SETTINGS_FILE, SETTINGS_FILE + ".bak")       # the last good copy
                    except OSError: pass
                os.replace(tmp, SETTINGS_FILE); return
            except PermissionError: time.sleep(0.15)       # the other copy of her is reading it right now
        os.replace(tmp, SETTINGS_FILE)

def get(key, default=None):
    """a setting by dotted name: get("brain.port")"""
    node = _data if _data is not None else load()
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node: return default
        node = node[part]
    return node

def set(key, value, persist=True):
    with _lock:
        node = _data if _data is not None else load()
        parts = key.split(".")
        for part in parts[:-1]: node = node.setdefault(part, {})
        node[parts[-1]] = value
        if persist: save()

def env(name, default=""):
    """an API key: the real environment first, then config/.env"""
    if os.environ.get(name): return os.environ[name]
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() == name: return v.strip().strip('"').strip("'")
    return default

def set_env(name, value):
    """save an API key into config/.env (replacing the old line, keeping the rest)"""
    lines = []
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, encoding="utf-8") as f: lines = [l for l in f.read().splitlines() if not l.strip().startswith(name + "=")]
    lines.append(f"{name}={value}")
    os.makedirs(os.path.dirname(ENV_FILE), exist_ok=True)
    with open(ENV_FILE, "w", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")

def persona():
    """the system prompt: persona.md with {name} and {user} filled in"""
    try:
        with open(PERSONA_FILE, encoding="utf-8") as f: text = f.read()
    except OSError:
        text = "You are {name}, a helpful desktop assistant for {user}. Answer clearly and briefly."
    return text.replace("{name}", get("assistant_name", "Scarlett")).replace("{user}", get("user_name", "you"))

def allowed_folders():
    return [os.path.abspath(os.path.expanduser(p)) for p in get("tools.allowed_folders", [])]
