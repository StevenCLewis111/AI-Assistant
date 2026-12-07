"""
cleanup.py: what a plan leaves behind, offered for the Recycle Bin on the Review tab (the "Delete" list).

    items = cleanup.find(rows, root)     [{path, kind, why, on, under}]   nothing is ticked unless you ticked that kind before
    done  = cleanup.run(items, rows)     sends the ticked ones to the Recycle Bin (after the plan has run); returns what went

Kinds: "folder" (an old folder that, once the plan has run, holds nothing worth keeping: no videos or music),
"picture", "subtitle", "info" (.nfo .txt .url .sfv Thumbs.db…), "sample" (sample or trailer videos), "other".
Things inside a folder the plan moves are found where that folder ends up ("under" = that row).
Nothing is ever deleted for good: it all goes to the Recycle Bin (or a "To delete" folder without the add-on).
"""
import os, shutil, json
import config as C, logs

log = logs.get(__name__)
VIDEO = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".webm", ".flv", ".vob", ".3gp", ".divx"}
MUSIC = {".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus", ".aac", ".wma", ".alac", ".aiff", ".ape"}
KINDS = {"picture": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tbn", ".ico"},
         "subtitle": {".srt", ".ass", ".ssa", ".sub", ".idx", ".vtt", ".sup", ".smi"},
         "info": {".nfo", ".txt", ".url", ".sfv", ".md5", ".nzb", ".torrent", ".htm", ".html", ".xml", ".db", ".ini", ".lnk", ".log",
                  ".jpg_original", ".exe", ".rtf", ".diz"}}
LABEL = {"yours": "You put these here", "folder": "Old folders left behind", "picture": "Pictures (posters, covers, screenshots)", "subtitle": "Subtitles (.srt, .sub…)",
         "info": "Info and junk files (.nfo, .txt, links…)", "sample": "Sample and trailer videos", "other": "Other files"}
ORDER = ["yours", "folder", "picture", "info", "sample", "subtitle", "other"]

def kind_of(path):
    n, e = os.path.basename(path).lower(), os.path.splitext(path)[1].lower()
    if e in VIDEO and any(w in n for w in ("sample", "trailer", "-trailer", "preview")): return "sample"
    if e in VIDEO or e in MUSIC: return None                                  # a real video or song: never offered
    for k, exts in KINDS.items():
        if e in exts: return k
    return "other"

def _n(p): return os.path.normcase(os.path.normpath(p))

def _scan(d, limit=400):
    out = []
    for base, dirs, files in os.walk(d):
        for f in files:
            out.append(os.path.join(base, f))
            if len(out) >= limit: return out
    return out

def find(rows, root=None):
    """what's left behind (or carried along) by these moves that you might want gone"""
    moving = {_n(r["src"]) for r in rows if not r.get("skip")}
    items, seen = [], set()
    def add(path, kind, why, under=None):
        if _n(path) in seen: return
        seen.add(_n(path)); items.append({"path": path, "kind": kind, "why": why, "on": False, "under": under})
    # 1) the folders things are moving out of: what stays behind there
    for d in sorted({os.path.dirname(r["src"]) for r in rows if os.path.isfile(r["src"])}, key=len, reverse=True):
        if not os.path.isdir(d) or (root and _n(d) == _n(root)) or any(_n(d) == _n(os.path.dirname(r["dst"])) for r in rows): continue
        if root and not _n(d).startswith(_n(root) + os.sep): continue
        left = [p for p in _scan(d) if _n(p) not in moving and not any(_n(p).startswith(m + os.sep) for m in moving)]
        stems = {os.path.splitext(os.path.basename(p))[0].lower() for p in left if kind_of(p) is None}
        if any(os.path.basename(p).lower().split(".")[0] in {s.split(".")[0] for s in stems} for p in left if kind_of(p) == "picture"):
            continue                                                          # a video's own cover is there: it isn't junk
        if not left: continue                                                 # empty afterwards: it's tidied away anyway
        if any(kind_of(p) is None for p in left): continue                    # still has a video or a song in it: keep it
        kinds = sorted({kind_of(p) for p in left})
        add(d, "folder", f"after the move it only holds {len(left)} file(s): " + ", ".join(LABEL[k].split(' (')[0].lower() for k in kinds))
    # 2) leftovers inside the folders that move whole, and next to loose files that move (Up.2009.nfo by Up.2009.mkv)
    for i, r in enumerate(rows):
        if r.get("skip") or r.get("companion_of") is not None: continue
        if os.path.isfile(r["src"]):
            stem = os.path.splitext(os.path.basename(r["src"]))[0].lower()
            try: near = [e.path for e in os.scandir(os.path.dirname(r["src"])) if e.is_file()]
            except OSError: near = []
            for p in near:
                k = kind_of(p)
                if k and k != "subtitle" and _n(p) not in moving and os.path.basename(p).lower().startswith(stem + "."):
                    add(p, k, f"left behind by {os.path.basename(r['src'])}")
        if os.path.isdir(r["src"]):
            inside = _scan(r["src"])
            media_stems = {os.path.splitext(os.path.basename(p))[0].lower() for p in inside if kind_of(p) is None}
            for p in inside:
                k = kind_of(p)
                if k == "picture" and os.path.splitext(os.path.basename(p))[0].lower() in media_stems: continue   # its cover
                if k: add(p, k, f"inside {os.path.basename(r['src'])}", under=i)
    return _defaults(items)

def _prefs_path(): return C.path("logs", "cleanup_prefs.json")

def prefs():
    try:
        with open(_prefs_path(), encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return {}

def remember(items):
    """the kinds you ticked (all of them) or left (none of them): next time they start that way"""
    p = prefs()
    for k in {i["kind"] for i in items}:
        mine = [i["on"] for i in items if i["kind"] == k]
        if all(mine): p[k] = True
        elif not any(mine): p[k] = False
    save_prefs(p)

def save_prefs(p):
    try:
        os.makedirs(os.path.dirname(_prefs_path()), exist_ok=True)
        with open(_prefs_path(), "w", encoding="utf-8") as f: json.dump(p, f)
    except OSError: pass

def _defaults(items):
    p = prefs()
    for i in items: i["on"] = bool(p.get(i["kind"], False)) and i["kind"] != "folder" or (i["kind"] == "folder" and bool(p.get("folder")))
    return items

def where_now(item, rows):
    """where it is after the plan ran (things inside a moved folder moved with it)"""
    u = item.get("under")
    if u is None: return item["path"]
    r = rows[u]
    if os.path.exists(item["path"]) or r.get("skip"): return item["path"]
    return os.path.join(r["dst"], os.path.relpath(item["path"], r["src"]))

def trash(path, root=None):
    try:
        from send2trash import send2trash
        send2trash(os.path.abspath(path)); return "Recycle Bin"
    except ImportError: pass
    base = root or os.path.dirname(path)
    dest = os.path.join(base, "To delete", os.path.basename(path)); n = 2
    while os.path.exists(dest): dest = os.path.join(base, "To delete", f"{os.path.basename(path)} ({n})"); n += 1
    os.makedirs(os.path.dirname(dest), exist_ok=True); shutil.move(path, dest); return "To delete"

def run(items, rows, root=None):
    """send the ticked things to the Recycle Bin; returns [(kind, path, ok/why)]"""
    from tools.safe_paths import resolve, NotAllowed
    out = []
    for it in sorted([i for i in items if i["on"]], key=lambda i: -len(i["path"])):
        p = where_now(it, rows)
        try:
            resolve(p)
            if not os.path.exists(p): out.append((it["kind"], p, "already gone")); continue
            if it.get("only_if_empty") and os.path.isdir(p) and os.listdir(p):
                out.append((it["kind"], p, "kept: you kept something in it")); continue
            if it["kind"] == "folder" and any(kind_of(x) is None for x in _scan(p)) and not it.get("yours"):
                out.append((it["kind"], p, "kept: a video or song is in it now")); continue
            out.append((it["kind"], p, trash(p, root)))
        except NotAllowed: out.append((it["kind"], p, "outside the folders I may use"))
        except Exception as e: out.append((it["kind"], p, f"couldn't: {e}"))
    log.info("cleanup: %d sent away", sum(1 for x in out if x[2] in ("Recycle Bin", "To delete")))
    return out
