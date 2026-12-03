"""
organize.py: Scarlett tidies folders, safely.

How every change works
    1. She makes a PLAN (nothing moves yet) and shows it in the "Allow this?" box, on the PC or your phone.
    2. Only after you allow it does she move anything, and only inside the folders you've allowed.
    3. Every move is written to logs/moves.jsonl, so "undo that" puts everything back.
    4. She never deletes. Junk and duplicates go to a "To delete" folder for you to check and empty yourself.
    5. She never overwrites: a name that's taken gets " (2)" added.

Ways to tidy (organize_folder's "how"):
    type        PDFs, Pictures, Videos, Music, Documents, Archives, Installers ... into subfolders of that folder
    date        into Year\\MM Month subfolders by the date each file was last changed
    media       movies and TV episodes into Movies\\<Genre>\\<Title (Year)> and TV Shows\\<Genre>\\<Show>\\Season 01 (media.py)
    duplicates  identical copies (same content) into "To delete\\Duplicates", keeping the oldest
    rules       only your own rules ("invoices go to Documents\\Finances")
"""
import os, re, time, json, shutil, fnmatch, hashlib, secrets
import config as C, logs
from router import tool, Skip
from tools.safe_paths import resolve, NotAllowed

log = logs.get(__name__)
MOVES_LOG = None                      # set lazily, so tests can point it elsewhere
TO_DELETE = "To delete"
SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}
PARTIAL = (".crdownload", ".part", ".partial", ".tmp", ".download", ".opdownload", "!qb", ".!ut")

TYPES = {
    "PDFs": ".pdf",
    "Documents": ".doc .docx .odt .rtf .txt .md .pages .xls .xlsx .ods .csv .ppt .pptx .odp .epub .mobi",
    "Pictures": ".jpg .jpeg .png .gif .webp .heic .heif .bmp .tif .tiff .svg .raw .cr2 .nef .arw .dng .psd .kra .xcf",
    "Videos": ".mp4 .mkv .avi .mov .wmv .m4v .webm .flv .mpg .mpeg .ts .m2ts",
    "Music": ".mp3 .flac .wav .m4a .aac .ogg .opus .wma .alac .aiff",
    "Archives": ".zip .rar .7z .tar .gz .bz2 .xz .iso",
    "Installers": ".exe .msi .msix .appx .appinstaller .apk .dmg",
    "Code": ".py .js .ts .html .css .json .xml .yaml .yml .ini .bat .ps1 .sh .c .cpp .h .cs .java .go .rs .ipynb",
    "Fonts": ".ttf .otf .woff .woff2",
    "3D and Design": ".stl .obj .fbx .blend .3mf .gcode .vrm .ai .eps .indd .fig",
    "Subtitles": ".srt .ass .ssa .sub .vtt",
}
EXT_TO_TYPE = {ext: folder for folder, exts in TYPES.items() for ext in exts.split()}
MONTHS = ["01 January", "02 February", "03 March", "04 April", "05 May", "06 June", "07 July", "08 August",
          "09 September", "10 October", "11 November", "12 December"]

_plans = {}                           # (how, folder) -> plan, so what runs is exactly what you were shown

# ---------------------------------------------------------------- plans
def new_plan(title, root):
    return {"id": secrets.token_hex(4), "title": title, "root": root, "moves": [], "notes": [], "made": time.time()}

def _rel(root, p):
    try: r = os.path.relpath(p, root)
    except ValueError: return p
    return p if r.startswith("..") else r

def preview(plan, limit=14):
    """the plan in words, for the Allow box"""
    if not plan["moves"]:
        raise Skip("Nothing to do: " + ("; ".join(plan["notes"]) if plan["notes"] else "everything is already in place."))
    root = plan["root"]; groups = {}
    for src, dst in plan["moves"]:
        groups.setdefault(os.path.dirname(_rel(root, dst)) or ".", []).append((src, dst))
    lines = [f"{plan['title']}: {len(plan['moves'])} item{'s' * (len(plan['moves']) != 1)} in {root}", ""]
    for folder, items in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:12]:
        lines.append(f"→ {folder}  ({len(items)})")
    if len(groups) > 12: lines.append(f"→ … and {len(groups) - 12} more folders")
    lines += ["", "For example:"]
    for src, dst in plan["moves"][:limit]:
        a, b = os.path.basename(src), os.path.basename(dst)
        lines.append(f"  {a}" + (f"  →  {os.path.dirname(_rel(root, dst))}\\" if a == b else f"\n     →  {_rel(root, dst)}"))
    if len(plan["moves"]) > limit: lines.append(f"  … and {len(plan['moves']) - limit} more")
    for n in plan["notes"][:5]: lines.append("Note: " + n)
    lines += ["", "Nothing is deleted, and \"undo that\" puts it all back."]
    return "\n".join(lines)

def unique(path):
    if not os.path.exists(path): return path
    base, ext = os.path.splitext(path); n = 2
    while os.path.exists(f"{base} ({n}){ext}"): n += 1
    return f"{base} ({n}){ext}"

def _log_path():
    return MOVES_LOG or C.path("logs", "moves.jsonl")

def execute(plan):
    """carry out a plan; returns a short report. Every move is logged for undo."""
    done, skipped, touched = [], [], set()
    for src, dst in plan["moves"]:
        try:
            resolve(src); resolve(dst)                                   # both ends must still be in allowed folders
            if not os.path.exists(src): skipped.append(f"{os.path.basename(src)} (gone)"); continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            final = unique(dst)
            shutil.move(src, final); done.append([src, final]); touched.add(os.path.dirname(src))
        except NotAllowed: skipped.append(f"{os.path.basename(src)} (outside allowed folders)")
        except PermissionError: skipped.append(f"{os.path.basename(src)} (in use, or Windows said no)")
        except OSError as e: skipped.append(f"{os.path.basename(src)} ({e.strerror or e})")
    removed = []
    for d in sorted(touched, key=len, reverse=True):                     # tidy folders this left empty (never the root)
        while d and os.path.normcase(d) != os.path.normcase(plan["root"]) and _rel(plan["root"], d) != d:
            try:
                if os.listdir(d): break
                os.rmdir(d); removed.append(d); d = os.path.dirname(d)
            except OSError: break
    if done:
        os.makedirs(os.path.dirname(_log_path()), exist_ok=True)
        with open(_log_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps({"batch": plan["id"], "at": time.strftime("%Y-%m-%d %H:%M:%S"), "title": plan["title"],
                                "root": plan["root"], "moves": done, "removed_dirs": removed}) + "\n")
    log.info("plan %s (%s): %d moved, %d skipped", plan["id"], plan["title"], len(done), len(skipped))
    msg = f"Done: moved {len(done)} item{'s' * (len(done) != 1)}."
    if skipped: msg += f" Skipped {len(skipped)}: " + ", ".join(skipped[:8]) + (" …" if len(skipped) > 8 else "")
    return msg + " Say \"undo that\" to put everything back."

def batches():
    """every logged batch with whether it's been undone, newest first"""
    p = _log_path()
    if not os.path.exists(p): return []
    rows, undone = [], set()
    with open(p, encoding="utf-8") as f:
        for line in f:
            try: r = json.loads(line)
            except ValueError: continue
            if "undo" in r: undone.add(r["undo"])
            else: rows.append(r)
    return [dict(r, undone=r["batch"] in undone) for r in reversed(rows)]

# ---------------------------------------------------------------- scanning
def _skip(name, path):
    low = name.lower()
    if low in SKIP_NAMES or name.startswith(".") or name.startswith("~$") or low.endswith(PARTIAL): return True
    try: return time.time() - os.path.getmtime(path) < 120          # still downloading or being saved
    except OSError: return True

def loose_files(folder):
    """the files lying directly in a folder (not in its subfolders)"""
    out = []
    for e in os.scandir(folder):
        if e.is_file(follow_symlinks=False) and not _skip(e.name, e.path): out.append(e.path)
    return sorted(out, key=str.lower)

def all_files(folder, skip_dirs=()):
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in skip_dirs]
        for n in files:
            p = os.path.join(root, n)
            if not _skip(n, p): yield p

def rule_for(path):
    for r in C.get("organize.rules", []) or []:
        if fnmatch.fnmatch(os.path.basename(path).lower(), r["match"].lower()): return r
    return None

def plan_type(folder):
    plan = new_plan("Sort by type", folder)
    for p in loose_files(folder):
        r = rule_for(p)
        if r:
            try: dest = resolve(r["to"])
            except NotAllowed: plan["notes"].append(f"rule {r['match']} points outside allowed folders"); continue
        else:
            dest = os.path.join(folder, EXT_TO_TYPE.get(os.path.splitext(p)[1].lower(), "Other"))
        plan["moves"].append((p, os.path.join(dest, os.path.basename(p))))
    return plan

def plan_date(folder):
    plan = new_plan("Sort by date", folder)
    for p in loose_files(folder):
        t = time.localtime(os.path.getmtime(p))
        plan["moves"].append((p, os.path.join(folder, str(t.tm_year), MONTHS[t.tm_mon - 1], os.path.basename(p))))
    return plan

def plan_rules(folder):
    plan = new_plan("Apply your sorting rules", folder)
    if not C.get("organize.rules"): plan["notes"].append("you have no sorting rules yet (\"invoices go to Documents\\Finances\")")
    for p in loose_files(folder):
        r = rule_for(p)
        if not r: continue
        try: plan["moves"].append((p, os.path.join(resolve(r["to"]), os.path.basename(p))))
        except NotAllowed: plan["notes"].append(f"rule {r['match']} points outside allowed folders")
    return plan

def file_hash(path, quick=False):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        if quick: h.update(f.read(1 << 20))
        else:
            for chunk in iter(lambda: f.read(1 << 22), b""): h.update(chunk)
    return h.hexdigest()

def duplicate_groups(folder, min_size=1):
    """lists of identical files (same size, then same content), oldest first in each group"""
    by_size = {}
    for p in all_files(folder, skip_dirs=(TO_DELETE,)):
        try: s = os.path.getsize(p)
        except OSError: continue
        if s >= min_size: by_size.setdefault(s, []).append(p)
    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2: continue
        quick = {}
        for p in paths:
            try: quick.setdefault(file_hash(p, quick=True), []).append(p)
            except OSError: pass
        for same in quick.values():
            if len(same) < 2: continue
            full = {}
            for p in same:
                try: full.setdefault(file_hash(p) if size > (1 << 20) else "q", []).append(p)
                except OSError: pass
            for g in full.values():
                if len(g) > 1: groups.append(sorted(g, key=lambda p: (os.path.getmtime(p), len(p))))
    return sorted(groups, key=lambda g: -os.path.getsize(g[0]))

def plan_duplicates(folder):
    plan = new_plan("Move duplicate copies to \"To delete\"", folder)
    for g in duplicate_groups(folder):
        keep = g[0]
        for extra in g[1:]:
            plan["moves"].append((extra, os.path.join(folder, TO_DELETE, "Duplicates", _rel(folder, extra))))
        plan["notes"].append(f"keeping {os.path.basename(keep)}") if len(plan["notes"]) < 3 else None
    return plan

def make_plan(folder, how):
    try: d = resolve(folder)
    except NotAllowed as e: raise Skip(str(e))
    if not os.path.isdir(d): raise Skip(f"{d} isn't a folder.")
    how = (how or "type").lower().strip()
    if how == "media":
        from tools import media
        plan = media.plan_media(d)
    else:
        maker = {"type": plan_type, "date": plan_date, "duplicates": plan_duplicates, "rules": plan_rules}.get(how)
        if not maker: raise Skip(f"I don't know how to sort by {how!r}. Try type, date, media, duplicates or rules.")
        plan = maker(d)
    _plans[(how, os.path.normcase(d))] = plan
    return plan

# ---------------------------------------------------------------- skills
HOW = {"type": "object", "properties": {
    "folder": {"type": "string", "description": "The folder to tidy: a word like downloads, documents, videos, or a full path"},
    "how": {"type": "string", "enum": ["type", "date", "media", "duplicates", "rules"],
            "description": "type = by kind of file; date = Year/Month; media = movies and TV shows by genre (looks each title up); "
                           "duplicates = identical copies to a To delete folder; rules = the user's own rules"}},
    "required": ["folder", "how"]}

def _organize_preview(folder, how="type"):
    return preview(make_plan(folder, how))

@tool("organize_folder", "Tidy a folder: plan where every file goes, show the plan, and move them once the user allows it. "
      "Use how=media for movies and TV shows (sorted by genre).", HOW, dangerous=True, explain=_organize_preview)
def organize_folder(folder, how="type"):
    d = resolve(folder); plan = _plans.pop(((how or "type").lower().strip(), os.path.normcase(d)), None)
    if not plan or time.time() - plan["made"] > 900: plan = make_plan(folder, how)
    return execute(plan)

@tool("undo_last_organize", "Undo the last tidy-up or move: put every file back where it was.")
def undo_last_organize():
    todo = next((b for b in batches() if not b["undone"]), None)
    if not todo: return "There's nothing to undo."
    back, problems = 0, []
    for d in sorted(todo.get("removed_dirs", []), key=len): os.makedirs(d, exist_ok=True)
    for src, dst in reversed(todo["moves"]):
        try:
            if not os.path.exists(dst): problems.append(f"{os.path.basename(dst)} isn't there any more"); continue
            os.makedirs(os.path.dirname(src), exist_ok=True); shutil.move(dst, unique(src)); back += 1
        except OSError as e: problems.append(f"{os.path.basename(dst)}: {e.strerror or e}")
    for d in {os.path.dirname(dst) for _, dst in todo["moves"]}:       # remove folders the tidy-up made, if now empty
        while d and os.path.normcase(d) != os.path.normcase(todo["root"]) and d.startswith(todo["root"]):
            try:
                if os.listdir(d): break
                os.rmdir(d); d = os.path.dirname(d)
            except OSError: break
    with open(_log_path(), "a", encoding="utf-8") as f: f.write(json.dumps({"undo": todo["batch"], "at": time.strftime("%Y-%m-%d %H:%M:%S")}) + "\n")
    msg = f"Undid \"{todo['title']}\" from {todo['at']}: put {back} item{'s' * (back != 1)} back."
    return msg + (" Problems: " + "; ".join(problems[:6]) if problems else "")

@tool("create_folder", "Make a new folder (inside an allowed folder).", {"path": "Full path of the new folder"})
def create_folder(path):
    try: d = resolve(path)
    except NotAllowed as e: return str(e)
    if os.path.isdir(d): return f"{d} already exists."
    os.makedirs(d); return f"Made {d}."

def _move_preview(source, destination_folder):
    s, d = resolve(source), resolve(destination_folder)
    if not os.path.exists(s): raise Skip(f"{s} doesn't exist.")
    if os.path.normcase(d).startswith(os.path.normcase(s) + os.sep): raise Skip("A folder can't go inside itself.")
    p = new_plan("Move", os.path.dirname(s)); p["moves"].append((s, os.path.join(d, os.path.basename(s))))
    _plans[("move", os.path.normcase(s))] = p
    return f"Move {os.path.basename(s)}\nfrom {os.path.dirname(s)}\nto   {d}?"

@tool("move_item", "Move a file or folder into another folder.", {"source": "Full path of the file or folder",
      "destination_folder": "The folder to move it into"}, dangerous=True, explain=_move_preview)
def move_item(source, destination_folder):
    p = _plans.pop(("move", os.path.normcase(resolve(source))), None)
    if not p: _move_preview(source, destination_folder); p = _plans.pop(("move", os.path.normcase(resolve(source))))
    return execute(p)

BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

def _rename_preview(path, new_name):
    s = resolve(path)
    if not os.path.exists(s): raise Skip(f"{s} doesn't exist.")
    name = BAD_CHARS.sub("", new_name).strip().rstrip(".")
    if not name: raise Skip("That name has no usable letters.")
    if os.path.isfile(s) and not os.path.splitext(name)[1]: name += os.path.splitext(s)[1]     # keep the file's type
    p = new_plan("Rename", os.path.dirname(s)); p["moves"].append((s, os.path.join(os.path.dirname(s), name)))
    _plans[("rename", os.path.normcase(s))] = p
    return f"Rename\n  {os.path.basename(s)}\nto\n  {name}?"

@tool("rename_item", "Rename a file or folder.", {"path": "Full path of the file or folder", "new_name": "The new name"},
      dangerous=True, explain=_rename_preview)
def rename_item(path, new_name):
    p = _plans.pop(("rename", os.path.normcase(resolve(path))), None)
    if not p: _rename_preview(path, new_name); p = _plans.pop(("rename", os.path.normcase(resolve(path))))
    return execute(p)

@tool("find_duplicates", "Find identical copies of files in a folder (and its subfolders). Only reports; nothing moves.",
      {"folder": "The folder to check"})
def find_duplicates(folder):
    try: d = resolve(folder)
    except NotAllowed as e: return str(e)
    groups = duplicate_groups(d)
    if not groups: return f"No duplicates in {d}."
    waste = sum(os.path.getsize(g[0]) * (len(g) - 1) for g in groups)
    lines = [f"{len(groups)} sets of duplicates, {waste / 2**30:.2f} GB of extra copies:"]
    for g in groups[:15]: lines.append(f"- {os.path.basename(g[0])}: {len(g)} copies (" + ", ".join(_rel(d, p) for p in g[:3]) + ")")
    return "\n".join(lines) + "\nSay \"move the duplicates to To delete\" to tidy them (organize_folder how=duplicates)."

@tool("add_sort_rule", "Remember a sorting rule, e.g. files matching *invoice* always go to Documents\\Finances\\Invoices.",
      {"match": "A name pattern like *invoice* or *.stl", "destination": "The folder they belong in"})
def add_sort_rule(match, destination):
    try: dest = resolve(destination)
    except NotAllowed as e: return str(e)
    rules = [r for r in (C.get("organize.rules") or []) if r["match"].lower() != match.lower()]
    rules.append({"match": match, "to": dest}); C.set("organize.rules", rules)
    return f"Got it: {match} goes to {dest}. Say \"apply my sorting rules to downloads\" to use it now."

@tool("list_sort_rules", "The user's saved sorting rules.")
def list_sort_rules():
    rules = C.get("organize.rules") or []
    return "\n".join(f"- {r['match']} → {r['to']}" for r in rules) if rules else "No sorting rules yet."

@tool("organize_history", "What Scarlett has moved recently (the undo list).")
def organize_history():
    b = batches()[:10]
    if not b: return "I haven't moved anything yet."
    return "\n".join(f"- {r['at']}: {r['title']}, {len(r['moves'])} items{' (undone)' if r['undone'] else ''}" for r in b)
