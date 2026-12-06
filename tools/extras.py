"""
extras.py: gather the clutter that comes with downloaded shows and movies (cover pictures, .nfo files, metadata folders
like extrafanart or .actors) out of a video folder into one folder, e.g. F:\\delete, keeping each one's place
("Family\\Rugrats\\poster.jpg" -> "F:\\delete\\Family\\Rugrats\\poster.jpg") so nothing gets mixed up. Nothing is deleted,
the plan is shown first, and "undo that" puts it all back.
"""
import os
import logs
from router import tool, Skip
from tools.safe_paths import resolve
from tools import organize as O

log = logs.get(__name__)
PICTURES = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tbn", ".tif", ".tiff", ".ico"}
INFO = {".nfo", ".sfv", ".md5", ".srr", ".url", ".website", ".lnk", ".htm", ".html", ".xml"}
CACHE = {"thumbs.db", "desktop.ini", ".ds_store"}
META_DIRS = {"metadata", ".actors", "extrafanart", "extrathumbs", "@eaddir", ".thumbnails", "artwork", "covers", "screens",
             "screenshots", "sample", "samples", "proof", "info"}
KINDS = {"pictures": PICTURES, "info": INFO}

def _wanted(name, kinds):
    low = name.lower(); ext = os.path.splitext(low)[1]
    return ("pictures" in kinds and ext in PICTURES) or ("info" in kinds and (ext in INFO or low in CACHE))

def plan(folder, to, kinds=("pictures", "info", "folders")):
    root, dest = resolve(folder), resolve(to)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    if os.path.normcase(dest).startswith(os.path.normcase(root) + os.sep) or os.path.normcase(dest) == os.path.normcase(root):
        inside = True
    else: inside = False
    p = O.new_plan("Gather extras", root); base = os.path.join(dest, os.path.basename(root.rstrip("\\/")) or "extras")
    counts = {"pictures": 0, "info": 0, "folders": 0}
    for d, dirs, files in os.walk(root):
        if inside and os.path.normcase(d).startswith(os.path.normcase(dest)): dirs[:] = []; continue
        keep = []
        for x in dirs:
            if "folders" in kinds and x.lower() in META_DIRS:
                src = os.path.join(d, x); p["moves"].append((src, os.path.join(base, os.path.relpath(src, root)))); counts["folders"] += 1
            elif not (inside and os.path.normcase(os.path.join(d, x)) == os.path.normcase(dest)): keep.append(x)
        dirs[:] = keep
        for f in files:
            if _wanted(f, kinds):
                src = os.path.join(d, f)
                p["moves"].append((src, os.path.join(base, os.path.relpath(src, root))))
                counts["pictures" if os.path.splitext(f)[1].lower() in PICTURES else "info"] += 1
    p["counts"] = counts
    return p

_plans = {}

def _kinds(what):
    w = (what or "all").lower()
    if w in ("all", "everything", ""): return ("pictures", "info", "folders")
    return tuple(k for k in ("pictures", "info", "folders") if k in w or (k == "info" and "nfo" in w)) or ("pictures", "info", "folders")

def _preview(folder, to, what="all"):
    p = plan(folder, to, _kinds(what)); _plans[(os.path.normcase(resolve(folder)), os.path.normcase(resolve(to)))] = p
    if not p["moves"]: raise Skip(f"There are no pictures, .nfo files or metadata folders in {p['root']}.")
    c = p["counts"]
    head = (f"Move {c['pictures']} picture(s), {c['info']} .nfo/info file(s) and {c['folders']} metadata folder(s)\n"
            f"from {p['root']}\ninto {os.path.join(resolve(to), os.path.basename(p['root']))}? (Same layout inside, nothing deleted.)\n\n")
    return head + "\n".join(os.path.relpath(s, p["root"]) for s, _ in p["moves"][:30]) + (f"\n… and {len(p['moves']) - 30} more" if len(p["moves"]) > 30 else "")

@tool("move_extras_out",
      "Move the pictures (covers, posters, fanart), .nfo/info files and metadata folders (extrafanart, .actors, metadata…) out of "
      "a video folder into another folder, e.g. F:\\delete, keeping the same layout so nothing is mixed up. Videos and subtitles "
      "stay. Nothing is deleted. Shows the plan and waits for the user's OK; undo_last_organize puts it back.",
      {"type": "object", "properties": {
          "folder": {"type": "string", "description": "the video folder to clear, e.g. F:\\Videos\\Series\\Cartoons\\Family"},
          "to": {"type": "string", "description": "where to put them, e.g. F:\\delete (made if it isn't there)"},
          "what": {"type": "string", "description": "all (default), or pictures, info, folders"}},
       "required": ["folder", "to"]}, dangerous=True, explain=_preview)
def move_extras_out(folder, to, what="all"):
    p = _plans.pop((os.path.normcase(resolve(folder)), os.path.normcase(resolve(to))), None) or plan(folder, to, _kinds(what))
    if not p["moves"]: return "There was nothing to move."
    return O.execute(p)
