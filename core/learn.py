"""
learn.py: what you changed on the Review page before she carried out a plan, kept so her next plan starts from it.

    learn.apply(tool, rows)        her proposed rows, changed the way you changed them before (each says so in row["learned"])
    learn.record(tool, changes)    your edits: [{"src", "was", "now"}] (now = None: you left it where it is)

Two kinds of lesson:
  - about one file or folder: "Shrek (2001)" goes to ...\\Family, not ...\\Adult; or "leave Akira where it is"
  - about a name, wherever it comes up: when she'd call something "Spiderman (2002)", you call it "Spider-Man (2002)"
"""
import os, json, threading, time
import config as C, logs

log = logs.get(__name__)
_lock = threading.Lock()

def _path(): return C.path("logs", "learned_edits.json")

def load():
    try:
        with open(_path(), encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}

def _save(d):
    p = _path(); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)

def _k(name): return " ".join(os.path.basename(str(name).rstrip("\\/")).lower().split())

def record(tool, changes):
    """remember your edits (and say what was learned, in a line each)"""
    if not changes: return []
    said = []
    with _lock:
        d = load(); items, names = d.setdefault("items", {}), d.setdefault("names", {})
        for c in changes:
            src, was, now = c["src"], c["was"], c["now"]
            key = f"{tool}|{_k(src)}"
            if now is None:
                items[key] = {"leave": True, "at": time.strftime("%Y-%m-%d")}; said.append(f"leave {os.path.basename(src)} where it is")
                continue
            items[key] = {"to": now, "was": was, "at": time.strftime("%Y-%m-%d")}
            if os.path.dirname(now).lower() != os.path.dirname(was).lower():
                said.append(f"{os.path.basename(src)} goes in {os.path.dirname(now)}")
            if os.path.basename(now) != os.path.basename(was):
                names[_k(was)] = os.path.basename(now); said.append(f"call it \"{os.path.basename(now)}\", not \"{os.path.basename(was)}\"")
        _save(d)
    log.info("learned from your edits (%s): %s", tool, "; ".join(said))
    return said

def apply(tool, rows):
    """change her proposed rows the way you changed them before; returns how many changed"""
    d = load(); items, names = d.get("items", {}), d.get("names", {})
    n = 0
    for r in rows:
        if r.get("companion_of") is not None: continue
        it = items.get(f"{tool}|{_k(r['src'])}")
        if it and it.get("leave"):
            r["skip"] = True; r["learned"] = "you left it where it was last time"; n += 1; continue
        if it and it.get("to"):
            want = it["to"]
            if os.path.normcase(want) != os.path.normcase(r["dst"]) and os.path.isdir(os.path.dirname(want)):
                if os.path.normcase(want) == os.path.normcase(r["src"]): r["skip"] = True; r["learned"] = "already where you put it"
                else: r["dst"] = want; r["learned"] = "where you put it last time"
                n += 1
            continue
        nm = names.get(_k(r["dst"]))
        if nm and nm != os.path.basename(r["dst"]):
            r["dst"] = os.path.join(os.path.dirname(r["dst"]), nm); r["learned"] = "the name you used before"; n += 1
    return n

def forget():
    with _lock: _save({})
