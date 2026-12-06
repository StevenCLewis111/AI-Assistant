"""
everyday.py: the things any assistant should just do.

    remember / forget / what_do_you_remember    a memory that lasts (config/memory.json), shown to her brain every time
    calculate                                    maths, percentages, unit conversions ("15% of 240", "72 f in c", "3.5 miles in km")
    read_web_page                                fetch a page and give its text (to summarise, answer from, compare…)
    copy_to_clipboard / read_clipboard
    set_reminder / set_timer / list_reminders / cancel_reminder    (she tells you when it's time, out loud too)
"""
import os, re, json, math, time, html, threading, datetime, subprocess, urllib.request, urllib.parse
import config as C, logs
from router import tool

log = logs.get(__name__)

# ---------------------------------------------------------------- memory
def _mem_path(): return C.path("config", "memory.json")

def _load_mem():
    try:
        with open(_mem_path(), encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return []

def _save_mem(items):
    os.makedirs(os.path.dirname(_mem_path()), exist_ok=True)
    with open(_mem_path(), "w", encoding="utf-8") as f: json.dump(items, f, indent=1, ensure_ascii=False)

def memory_text():
    return "\n".join(f"- {m['text']}" for m in _load_mem()[-60:])

@tool("remember", "Remember something about the user or for later (a preference, a fact, where something is). It's kept for good.",
      {"fact": "what to remember, as a short sentence"})
def remember(fact):
    fact = " ".join(str(fact).split())[:300]
    if not fact: return "There was nothing to remember."
    items = [m for m in _load_mem() if m["text"].lower() != fact.lower()]
    items.append({"text": fact, "at": time.strftime("%Y-%m-%d")}); _save_mem(items)
    return f"Remembered: {fact}"

@tool("forget", "Forget something remembered earlier (matching words).", {"about": "words from what to forget"})
def forget(about):
    words = [w for w in re.findall(r"\w+", about.lower()) if len(w) > 2]
    items = _load_mem(); keep = [m for m in items if not all(w in m["text"].lower() for w in words)]
    _save_mem(keep); n = len(items) - len(keep)
    return f"Forgot {n} thing{'s' * (n != 1)}." if n else "I didn't find anything like that in my memory."

@tool("what_do_you_remember", "List everything remembered about the user.")
def what_do_you_remember():
    return memory_text() or "I haven't been asked to remember anything yet."

# ---------------------------------------------------------------- calculator
UNITS = {  # to a base unit per kind
    "length": {"mm": .001, "cm": .01, "m": 1, "km": 1000, "in": .0254, "inch": .0254, "inches": .0254, "ft": .3048, "foot": .3048, "feet": .3048,
               "yd": .9144, "yard": .9144, "yards": .9144, "mi": 1609.344, "mile": 1609.344, "miles": 1609.344, "meter": 1, "meters": 1,
               "metre": 1, "metres": 1, "kilometer": 1000, "kilometers": 1000, "centimeter": .01, "centimeters": .01},
    "mass": {"mg": 1e-6, "g": .001, "gram": .001, "grams": .001, "kg": 1, "kilo": 1, "kilos": 1, "lb": .45359237, "lbs": .45359237,
             "pound": .45359237, "pounds": .45359237, "oz": .028349523, "ounce": .028349523, "ounces": .028349523, "stone": 6.35029318, "ton": 907.18474},
    "volume": {"ml": .001, "l": 1, "liter": 1, "liters": 1, "litre": 1, "litres": 1, "cup": .2365882, "cups": .2365882, "tbsp": .0147868,
               "tsp": .00492892, "floz": .0295735, "pint": .473176, "pints": .473176, "quart": .946353, "quarts": .946353, "gal": 3.78541,
               "gallon": 3.78541, "gallons": 3.78541},
    "speed": {"mph": .44704, "kph": 1 / 3.6, "kmh": 1 / 3.6, "km/h": 1 / 3.6, "m/s": 1, "knot": .514444, "knots": .514444},
    "data": {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12, "kib": 1024, "mib": 1024**2, "gib": 1024**3, "tib": 1024**4},
    "time": {"s": 1, "sec": 1, "second": 1, "seconds": 1, "min": 60, "minute": 60, "minutes": 60, "h": 3600, "hr": 3600, "hour": 3600,
             "hours": 3600, "day": 86400, "days": 86400, "week": 604800, "weeks": 604800, "year": 31557600, "years": 31557600},
}
TEMPS = {"c": "c", "celsius": "c", "f": "f", "fahrenheit": "f", "k": "k", "kelvin": "k"}
SAFE = {k: getattr(math, k) for k in ("sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "log", "log10", "log2", "exp", "floor", "ceil",
                                      "factorial", "radians", "degrees", "pi", "e", "hypot")}
SAFE.update(abs=abs, round=round, min=min, max=max, pow=pow)

def _units(q):
    m = re.fullmatch(r"\s*(-?[\d.,]+)\s*°?\s*([a-z/]+)\s+(?:in|to|as|into)\s+°?([a-z/]+)\s*", q.lower())
    if not m: return None
    v, a, b = float(m.group(1).replace(",", "")), m.group(2), m.group(3)
    if a in TEMPS and b in TEMPS:
        a, b = TEMPS[a], TEMPS[b]; c = {"c": v, "f": (v - 32) * 5 / 9, "k": v - 273.15}[a]
        r = {"c": c, "f": c * 9 / 5 + 32, "k": c + 273.15}[b]; return f"{v:g}°{a.upper()} = {r:.1f}°{b.upper()}"
    for kind, t in UNITS.items():
        if a in t and b in t: return f"{v:g} {a} = {v * t[a] / t[b]:.6g} {b}"
    return None

def _eval(expr):
    import ast
    expr = expr.replace("^", "**").replace("×", "*").replace("÷", "/").replace(",", "")
    expr = re.sub(r"([\d.]+)\s*%\s*of\s*", r"(\1/100)*", expr, flags=re.I)
    expr = re.sub(r"([\d.]+)\s*%", r"(\1/100)", expr)
    tree = ast.parse(expr, mode="eval")
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id not in SAFE: raise ValueError(f"I don't know {node.id!r}")
        if not isinstance(node, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Call, ast.Name, ast.Load, ast.operator,
                                 ast.unaryop, ast.Tuple)):
            raise ValueError("that isn't a calculation")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow) and isinstance(node.right, ast.Constant) and abs(node.right.value) > 1000:
            raise ValueError("that number is too big")
    return eval(compile(tree, "<calc>", "eval"), {"__builtins__": {}}, SAFE)

@tool("calculate", "Work out maths exactly (don't do it in your head): arithmetic, percentages ('15% of 240'), powers, square roots, "
      "and unit conversions ('72 f in c', '3.5 miles in km', '2 cups in ml', '500 gb in gib').", {"expression": "the sum or conversion"})
def calculate(expression):
    q = str(expression).strip().rstrip("=?").strip()
    u = _units(q)
    if u: return u
    try: r = _eval(re.sub(r"^(?:what(?:'s| is)\s+)", "", q, flags=re.I))
    except ZeroDivisionError: return "That divides by zero."
    except Exception as e: return f"I couldn't work that out ({e})."
    if isinstance(r, float):
        r = int(r) if r.is_integer() and abs(r) < 1e15 else float(f"{r:.10g}")
    return f"{expression} = {r:,}" if isinstance(r, int) else f"{expression} = {r}"

# ---------------------------------------------------------------- web pages
def page_text(url, limit=12000):
    if not re.match(r"https?://", url): url = "https://" + url
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Scarlett assistant)", "Accept": "text/html,*/*"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read(3_000_000); kind = r.headers.get("Content-Type", "")
        enc = r.headers.get_content_charset() or "utf-8"
    text = raw.decode(enc, "replace")
    if "html" in kind or "<html" in text[:500].lower():
        title = re.search(r"<title[^>]*>(.*?)</title>", text, re.S | re.I)
        text = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header|form)[^>]*>.*?</\1>", " ", text)
        text = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|tr)>", "\n", text)
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        text = (html.unescape(title.group(1)).strip() + "\n\n" if title else "") + text
    text = re.sub(r"[ \t\r\f\v]+", " ", text); text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return text[:limit] + ("\n… (the page goes on)" if len(text) > limit else "")

@tool("read_web_page", "Open a web page (a link) and read its text, to summarise it or answer questions about it.", {"url": "the link"})
def read_web_page(url):
    try: return page_text(url)
    except Exception as e: return f"I couldn't open that page ({e})."

# ---------------------------------------------------------------- clipboard
def _ps(cmd, inp=None):
    return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], input=inp, capture_output=True, text=True, encoding="utf-8",
                          creationflags=0x08000000, timeout=15)

@tool("copy_to_clipboard", "Put text on the clipboard so the user can paste it anywhere.", {"text": "what to copy"})
def copy_to_clipboard(text):
    if os.name == "nt": r = _ps("$input | Set-Clipboard", text)
    else: r = subprocess.run(["xclip", "-selection", "clipboard"], input=text, text=True, capture_output=True)
    return "Copied. Paste it with Ctrl+V." if r.returncode == 0 else f"Copying didn't work: {r.stderr[:200]}"

@tool("read_clipboard", "Read the text the user has copied (to explain, fix, translate or summarise it).")
def read_clipboard():
    r = _ps("Get-Clipboard -Raw") if os.name == "nt" else subprocess.run(["xclip", "-o", "-selection", "clipboard"], capture_output=True, text=True)
    t = (r.stdout or "").strip()
    return t[:12000] if t else "The clipboard has no text in it."

# ---------------------------------------------------------------- reminders and timers
listeners = []                        # the window (and phone) hear due reminders: fn(text)
_rlock = threading.Lock()

def _rem_path(): return C.path("config", "reminders.json")

def _rems():
    try:
        with open(_rem_path(), encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return []

def _save_rems(r):
    os.makedirs(os.path.dirname(_rem_path()), exist_ok=True)
    with open(_rem_path(), "w", encoding="utf-8") as f: json.dump(r, f, indent=1, ensure_ascii=False)

def parse_when(text, now=None):
    """'in 20 minutes', 'at 5pm', 'tomorrow at 9', '2026-12-24 18:00', '7:30' -> a datetime (or None)"""
    now = now or datetime.datetime.now(); t = str(text).lower().strip()
    m = re.search(r"in\s+(\d+(?:\.\d+)?)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?)", t)
    if m:
        n, u = float(m.group(1)), m.group(2)[0]
        return now + datetime.timedelta(**{{"s": "seconds", "m": "minutes", "h": "hours", "d": "days", "w": "weeks"}[u]: n})
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?)?", t)
    if m: return now + datetime.timedelta(**{{"s": "seconds", "h": "hours"}.get((m.group(2) or "m")[0], "minutes"): float(m.group(1))})
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"):
        try: return datetime.datetime.strptime(t, fmt)
        except ValueError: pass
    day = now.date()
    if "tomorrow" in t: day += datetime.timedelta(days=1)
    for i, name in enumerate(("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")):
        if name in t: day = now.date() + datetime.timedelta(days=(i - now.weekday()) % 7 or 7)
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?", t.replace("noon", "12pm").replace("midnight", "12am"))
    if not m: return None if day == now.date() else datetime.datetime.combine(day, datetime.time(9, 0))
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").replace(".", "")
    if ap == "pm" and h < 12: h += 12
    if ap == "am" and h == 12: h = 0
    if h > 23 or mi > 59: return None
    at = datetime.datetime.combine(day, datetime.time(h, mi))
    if at <= now and "tomorrow" not in t:
        if not ap and h < 12 and at + datetime.timedelta(hours=12) > now: at += datetime.timedelta(hours=12)   # "at 5" in the afternoon = 5 pm
        else: at += datetime.timedelta(days=1)
    return at

def _add(at, text, kind):
    with _rlock:
        r = _rems(); rid = (max([x["id"] for x in r], default=0) + 1)
        r.append({"id": rid, "at": at.strftime("%Y-%m-%d %H:%M:%S"), "text": text, "kind": kind}); _save_rems(r)
    _start()
    return rid

def _nice(at):
    now = datetime.datetime.now()
    day = "today" if at.date() == now.date() else "tomorrow" if at.date() == now.date() + datetime.timedelta(days=1) else at.strftime("%A %d %B")
    return f"{day} at {at.strftime('%I:%M %p').lstrip('0')}"

@tool("set_reminder", "Remind the user about something at a time: 'in 20 minutes', 'at 5pm', 'tomorrow at 9am', 'Friday at noon'.",
      {"when": "when to remind", "about": "what to remind them about"})
def set_reminder(when, about):
    at = parse_when(when)
    if not at: return f"I couldn't tell when {when!r} is. Try 'in 20 minutes', 'at 5pm' or 'tomorrow at 9am'."
    rid = _add(at, about, "reminder")
    return f"Reminder #{rid} set for {_nice(at)}: {about}"

@tool("set_timer", "Start a countdown timer, e.g. 10 minutes for the pasta.", {"length": "how long, e.g. 10 minutes, 90 seconds, 1.5 hours",
      "label": "what it's for (optional)"})
def set_timer(length, label=""):
    at = parse_when(length if re.search(r"\d", str(length)) else "")
    if not at or at <= datetime.datetime.now(): return f"I couldn't tell how long {length!r} is."
    rid = _add(at, label or "Timer", "timer")
    secs = int((at - datetime.datetime.now()).total_seconds() + 0.5)
    return f"Timer #{rid} started: {secs // 60} min {secs % 60} s" + (f" ({label})" if label else "") + f". It goes off at {at.strftime('%I:%M:%S %p').lstrip('0')}."

@tool("list_reminders", "List the reminders and timers that are set.")
def list_reminders():
    r = sorted(_rems(), key=lambda x: x["at"])
    if not r: return "No reminders or timers are set."
    return "\n".join(f"#{x['id']} {x['kind']}: {_nice(datetime.datetime.strptime(x['at'], '%Y-%m-%d %H:%M:%S'))}: {x['text']}" for x in r)

@tool("cancel_reminder", "Cancel a reminder or timer (by its number, or words from it; 'all' cancels everything).", {"which": "number, words, or all"})
def cancel_reminder(which):
    with _rlock:
        r = _rems(); w = str(which).strip().lstrip("#").lower()
        keep = [] if w == "all" else [x for x in r if not (str(x["id"]) == w or (not w.isdigit() and w and w in x["text"].lower()))]
        _save_rems(keep)
    n = len(r) - len(keep)
    return f"Cancelled {n}." if n else "I didn't find a reminder like that."

def due(now=None):
    """take the reminders that are due off the list and return them"""
    now = now or datetime.datetime.now()
    with _rlock:
        r = _rems(); ready = [x for x in r if datetime.datetime.strptime(x["at"], "%Y-%m-%d %H:%M:%S") <= now]
        if ready: _save_rems([x for x in r if x not in ready])
    return ready

_thread = [None]
def _start():
    if _thread[0] and _thread[0].is_alive(): return
    def loop():
        while True:
            time.sleep(1)
            try:
                for x in due():
                    text = ("⏰ Time's up: " if x["kind"] == "timer" else "🔔 Reminder: ") + x["text"]
                    log.info(text)
                    for fn in list(listeners):
                        try: fn(text)
                        except Exception: log.exception("reminder listener")
            except Exception: log.exception("reminders")
    _thread[0] = threading.Thread(target=loop, name="reminders", daemon=True); _thread[0].start()
