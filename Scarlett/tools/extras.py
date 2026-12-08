"""
extras.py: gather the clutter that comes with downloaded shows and movies (cover pictures, .nfo files, metadata folders
like extrafanart or .actors) out of a video folder into one folder, e.g. F:\\delete, keeping each one's place
("Family\\Rugrats\\poster.jpg" -> "F:\\delete\\Family\\Rugrats\\poster.jpg") so nothing gets mixed up. Nothing is deleted,
the plan is shown first, and "undo that" puts it all back.
"""
import os, fnmatch
import logs
from router import tool, Skip
import router
from tools.safe_paths import resolve
from tools import organize as O

log = logs.get(__name__)
PICTURES = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tbn", ".tif", ".tiff", ".ico"}
INFO = {".nfo", ".sfv", ".md5", ".srr", ".url", ".website", ".lnk", ".htm", ".html", ".xml", ".txt", ".exe", ".torrent", ".diz"}
# (.txt in a video folder is release junk: "Downloaded from torrentgalaxy.to.txt", "RARBG.txt")
CACHE = {"thumbs.db", "desktop.ini", ".ds_store"}
META_DIRS = {"metadata", ".actors", "extrafanart", "extrathumbs", "@eaddir", ".thumbnails", "artwork", "covers", "screens",
             "screenshots", "sample", "samples", "proof", "info"}
SUBTITLES = {".srt", ".sub", ".idx", ".ass", ".ssa", ".vtt", ".smi"}
KINDS = {"pictures": PICTURES, "info": INFO, "subtitles": SUBTITLES}

def _wanted(name, kinds, patterns=()):
    low = name.lower(); ext = os.path.splitext(low)[1]
    if patterns and any(fnmatch.fnmatch(low, p) for p in patterns): return True
    return (("pictures" in kinds and ext in PICTURES) or ("info" in kinds and (ext in INFO or low in CACHE))
            or ("subtitles" in kinds and ext in SUBTITLES))

def plan(folder, to, kinds=("pictures", "info", "folders"), patterns=()):
    root, dest = resolve(folder), resolve(to)
    if not os.path.isdir(root): raise Skip(f"{folder} isn't a folder.")
    if os.path.normcase(dest).startswith(os.path.normcase(root) + os.sep) or os.path.normcase(dest) == os.path.normcase(root):
        inside = True
    else: inside = False
    p = O.new_plan("Gather extras", root); base = os.path.join(dest, os.path.basename(root.rstrip("\\/")) or "extras")
    counts = {"pictures": 0, "info": 0, "folders": 0, "subtitles": 0}
    for d, dirs, files in os.walk(root):
        if inside and os.path.normcase(d).startswith(os.path.normcase(dest)): dirs[:] = []; continue
        keep = []
        for x in dirs:
            if "folders" in kinds and x.lower() in META_DIRS:
                src = os.path.join(d, x); p["moves"].append((src, os.path.join(base, os.path.relpath(src, root)))); counts["folders"] += 1
            elif not (inside and os.path.normcase(os.path.join(d, x)) == os.path.normcase(dest)): keep.append(x)
        dirs[:] = keep
        for f in files:
            if _wanted(f, kinds, patterns):
                src = os.path.join(d, f)
                p["moves"].append((src, os.path.join(base, os.path.relpath(src, root))))
                ext = os.path.splitext(f)[1].lower()
                counts["pictures" if ext in PICTURES else "subtitles" if ext in SUBTITLES else "info"] += 1
    p["counts"] = counts
    return p

_plans = {}

def _kinds(what):
    """'all' = pictures, info files and metadata folders; subtitles only when named ('all, subtitles', 'srt'…)"""
    w = (what or "all").lower(); out = []
    if any(x in w for x in ("all", "everything")) or not w.strip(): out += ["pictures", "info", "folders"]
    for k, words in (("pictures", ("picture", "image", "jpg", "png", "cover", "poster", "art")), ("info", ("info", "nfo")),
                     ("folders", ("folder", "metadata", "meta")), ("subtitles", ("subtitle", "srt", "subs", ".sub", "caption"))):
        if any(x in w for x in words) and k not in out: out.append(k)
    return tuple(out) or ("pictures", "info", "folders")

def _pats(also):
    from tools.files import _patterns
    return tuple(_patterns(also)) if str(also or "").strip() else ()

def _preview(folder, to, what="all", also=""):
    p = plan(folder, to, _kinds(what), _pats(also)); _plans[(os.path.normcase(resolve(folder)), os.path.normcase(resolve(to)))] = p
    router.review_pairs(p["moves"], root=p["root"])
    if not p["moves"]: raise Skip(f"There are no pictures, .nfo files or metadata folders in {p['root']}.")
    c = p["counts"]
    head = (f"Move {c['pictures']} picture(s), {c['info']} .nfo/info file(s), {c['folders']} metadata folder(s)"
            + (f" and {c['subtitles']} subtitle file(s)" if c["subtitles"] else "") + "\n"
            f"from {p['root']}\ninto {os.path.join(resolve(to), os.path.basename(p['root']))}? (Same layout inside, nothing deleted.)\n\n")
    return head + "\n".join(os.path.relpath(s, p["root"]) for s, _ in p["moves"])

@tool("move_extras_out",
      "Move the pictures (covers, posters, fanart), .nfo/info files and metadata folders (extrafanart, .actors, metadata…) out of "
      "a video folder into another folder, e.g. F:\\delete (also any files by name with also='*.txt'), keeping the same layout so nothing is mixed up. Videos stay; "
      "subtitles stay too unless what includes subtitles. Nothing is deleted. Shows the plan and waits for the user's OK; undo_last_organize puts it back.",
      {"type": "object", "properties": {
          "folder": {"type": "string", "description": "the video folder to clear, e.g. F:\\Videos\\Series\\Cartoons\\Family"},
          "to": {"type": "string", "description": "where to put them, e.g. F:\\delete (made if it isn't there)"},
          "what": {"type": "string", "description": "all (default: pictures, info files (.nfo, .txt…), metadata folders); add subtitles to move "
                   ".srt/.sub files too, e.g. 'all, subtitles'; or just one: pictures, info, folders, subtitles"},
          "also": {"type": "string", "description": "optional: any other files to move by name, e.g. '*.txt, *.exe' or '*sample*'"}},
       "required": ["folder", "to"]}, dangerous=True, explain=_preview)
def move_extras_out(folder, to, what="all", also=""):
    p = _plans.pop((os.path.normcase(resolve(folder)), os.path.normcase(resolve(to))), None) or plan(folder, to, _kinds(what), _pats(also))
    if not p["moves"]: return "There was nothing to move."
    return O.execute(p)
