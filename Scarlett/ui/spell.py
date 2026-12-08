"""
spell.py: spell check for the box you type messages in (works offline: the pyspellchecker add-on has its own word list).

    spell.attach(text_widget, root)

Misspelled words get a red underline a moment after you stop typing (never the word you're still typing). Right-click
one for suggestions, "Add to dictionary" (kept in Settings: spell.words) or "Ignore". Left alone: names and titles with a
capital letter (Shrek, Akira), words with numbers (S01E02, 1080p), paths, links, file names and anything in quotes.
Turn it off or on from the same right-click menu.
"""
import re, threading
try: import tkinter as tk
except ImportError: tk = None                                            # (the word checks work without a window)
import config as C, logs

log = logs.get(__name__)
_checker = [None]
_loading = threading.Lock()
WORD = re.compile(r"[A-Za-z][A-Za-z']*[A-Za-z]|[A-Za-z]")
SKIP = re.compile(r"(?:[A-Za-z]:\\|https?://|www\.)\S*|\S+\.\w{2,4}\b|\S*[\\/]\S*|\"[^\"]*\"|`[^`]*`")
# her own words, and ones people type to her that aren't in a dictionary
OURS = {"scarlett", "ok", "okay", "lol", "mp4", "mkv", "avi", "mp3", "flac", "plex", "ffmpeg", "wifi", "hdr", "srt", "subs",
        "nfo", "app", "apps", "youtube", "gif", "gifs", "jpg", "png", "pdf", "txt", "imdb", "wikipedia", "anime", "pg", "nope",
        "yeah", "yep", "gonna", "wanna", "gotta", "kinda", "dunno", "idk", "btw", "thx", "pls", "plz", "ur", "u", "im", "dont",
        "cant", "wont", "doesnt", "isnt", "didnt", "thats", "whats", "theres", "ive", "youre", "lemme"}

def on(): return bool(C.get("spell.check", True))

def mine():
    return {w.lower() for w in (C.get("spell.words") or [])}

def checker():
    """the word list (loaded once, in the background; None until it's ready or if the add-on isn't installed)"""
    if _checker[0] is not None or not _loading.acquire(blocking=False): return _checker[0] or None
    try:
        from spellchecker import SpellChecker
        sc = SpellChecker(distance=2)
        _checker[0] = sc
    except Exception as e:
        log.info("spell check needs the pyspellchecker add-on (run setup.bat): %s", e); _checker[0] = False
    finally: _loading.release()
    return _checker[0] or None

def warm(): threading.Thread(target=checker, name="spell words", daemon=True).start()

def misspelled(text):
    """[(start, end, word)] for the words that look wrong (offsets into text)"""
    sc = checker()
    if not sc: return []
    skip = [(m.start(), m.end()) for m in SKIP.finditer(text)]
    known, extra = sc.word_frequency, mine() | OURS
    out = []
    for m in WORD.finditer(text):
        a, b, w = m.start(), m.end(), m.group().strip("'")
        if len(w) < 2 or any(s <= a < e for s, e in skip): continue
        if text[b:b + 1].isdigit() or text[a - 1:a].isdigit(): continue           # part of S01E02, 1080p, 2x
        if any(c.isupper() for c in w[1:]): continue                              # iPhone, McDonald, NASA
        if w[0].isupper() and not _sentence_start(text, a): continue              # names and titles: Shrek, Akira
        lw = w.lower()
        if lw in extra or lw in known or lw.replace("'", "") in extra: continue
        if lw.endswith("'s") and lw[:-2] in known: continue
        out.append((a, a + len(w), w))
    return out

def _sentence_start(text, i):
    before = text[:i].rstrip()
    return not before or before[-1] in ".!?\n"

def suggestions(word, n=5):
    sc = checker()
    if not sc: return []
    c = sc.candidates(word.lower()) or set()
    best = sorted(c, key=lambda x: -sc.word_usage_frequency(x))[:n] if c else []
    if word[:1].isupper(): best = [x.capitalize() for x in best]
    return best

def add_word(word):
    words = list(dict.fromkeys((C.get("spell.words") or []) + [word.lower()]))
    C.set("spell.words", words)

# ---------------------------------------------------------------- the message box
def attach(w, root):
    """underline wrong words in Text widget w as you type; right-click for fixes"""
    try: w.tag_configure("misspelled", underline=True, underlinefg="#ff4d5e")
    except tk.TclError: w.tag_configure("misspelled", underline=True, foreground="#ff8a95")   # older Tk: no underline colour
    w._spell_job, w._spell_ignored = None, set()
    def later(e=None):
        if w._spell_job: root.after_cancel(w._spell_job)
        w._spell_job = root.after(350, lambda: check(w))
    w.bind("<KeyRelease>", later, add="+"); w.bind("<<Paste>>", later, add="+")
    w.bind("<FocusOut>", lambda e: check(w, finished=True), add="+")
    old = getattr(w, "menu_extra", None)
    def menu(m, e):
        if old: old(m, e)
        m.add_separator()
        m.add_command(label=("Turn spell check off" if on() else "Turn spell check on"),
                      command=lambda: (C.set("spell.check", not on()), check(w, True)))
    w.menu_extra = menu
    w.menu_first = lambda m, e: _fixes(w, m, e)
    warm()

def check(w, finished=False):
    w._spell_job = None
    try: w.tag_remove("misspelled", "1.0", "end")
    except tk.TclError: return
    if not on(): return
    text = w.get("1.0", "end-1c")
    cur = len(w.get("1.0", "insert"))
    for a, b, word in misspelled(text):
        if word.lower() in w._spell_ignored: continue
        if not finished and a <= cur <= b: continue                                  # the word you're still typing
        w.tag_add("misspelled", f"1.0+{a}c", f"1.0+{b}c")

def _word_at(w, e):
    if e is None or not hasattr(e, "x"): return None
    i = w.index(f"@{e.x},{e.y}")
    r = w.tag_prevrange("misspelled", f"{i}+1c")
    if r and w.compare(r[0], "<=", i) and w.compare(i, "<=", r[1]): return r
    return None

def _fixes(w, m, e):
    """at the top of the right-click menu, over a misspelled word: its suggestions, Add to dictionary, Ignore"""
    r = _word_at(w, e)
    if not r: return False
    word = w.get(*r)
    ideas = suggestions(word)
    for s in ideas: m.add_command(label=f"→ {s}", command=lambda s=s, r=r: _replace(w, r, s))
    if not ideas: m.add_command(label="(no suggestions)", state="disabled")
    m.add_command(label=f"Add \"{word}\" to dictionary", command=lambda: (add_word(word), check(w, True)))
    m.add_command(label="Ignore", command=lambda: (w._spell_ignored.add(word.lower()), check(w, True)))
    return True

def _replace(w, r, s):
    w.edit_separator(); w.delete(*r); w.insert(r[0], s); w.edit_separator(); check(w, True)
