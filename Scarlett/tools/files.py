"""files.py: look in your folders, find files, read text files, show the newest ones."""
import os, re, fnmatch, time
from router import tool
from tools.safe_paths import resolve, NotAllowed

def _size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024: return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"

@tool("list_folder", "List what's in a folder (newest first). Folder can be a word like downloads, documents, desktop, pictures, or a path.",
      {"folder": "The folder"})
def list_folder(folder):
    try: d = resolve(folder)
    except NotAllowed as e: return str(e)
    if not os.path.isdir(d): return f"{d} isn't a folder."
    every = sorted(os.scandir(d), key=lambda e: (not e.is_dir(), e.name.lower()))
    items = every[:200]
    lines = [f"{'[folder] ' if e.is_dir() else ''}{e.name}  ({time.strftime('%Y-%m-%d', time.localtime(e.stat().st_mtime))}"
             f"{'' if e.is_dir() else ', ' + _size(e.stat().st_size) + _video_info(e)})" for e in items]
    more = f"\n… and {len(every) - len(items)} more" if len(every) > len(items) else ""
    return f"{d} ({len(every)} items):\n" + "\n".join(lines) + more if lines else f"{d} is empty."

VIDEO = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".webm", ".flv", ".divx"}

def _video_info(e):
    """', 1080p, 1:31:02' for a video (read once, remembered by its size and date)"""
    if os.path.splitext(e.name)[1].lower() not in VIDEO: return ""
    try:
        from tools import media as M, convert as V
        st = e.stat(); key = f"vinfo:{e.path.lower()}|{st.st_size}|{int(st.st_mtime)}"
        c = M.cache(); hit = c.get(key)
        if hit is None:
            i = V.probe(e.path); s = int(i.get("duration") or 0); h, m = divmod(s // 60, 60)
            hit = {"res": f"{i['height']}p" if i.get("height") else "", "len": (f"{h}:{m:02d}:{s % 60:02d}" if h else f"{m}:{s % 60:02d}") if s else ""}
            c[key] = hit; M.save_cache()
        return "".join(f", {v}" for v in (hit["res"], hit["len"]) if v)
    except Exception: return ""

def _patterns(pattern):
    """'*.jpg, *.nfo; srt' -> ['*.jpg', '*.nfo', '*.srt'] (several at once; a bare extension means every file of that type)"""
    out = []
    for p in re.split(r"[,;|]+|\s+(?:or|and)\s+|\s+(?=\*|\.)", str(pattern or "")):
        p = p.strip().strip("'\"").lower()
        if not p: continue
        if re.fullmatch(r"\.?[a-z0-9]{1,5}", p): p = "*." + p.lstrip(".")
        out.append(p)
    return out or ["*"]

@tool("find_files", "Find files by name, e.g. *.pdf or *invoice*, inside a folder and all its subfolders. Several at once: "
      "'*.jpg, *.png, *.nfo'. Gives how many there are and lists them.",
      {"pattern": "One or more name patterns, e.g. *.pdf or '*.jpg, *.nfo, *.srt'", "folder": "Where to look (default: documents)"})
def find_files(pattern, folder="documents"):
    try: d = resolve(folder)
    except NotAllowed as e: return str(e)
    pats = _patterns(pattern)
    hits, total, t0, cut = [], {}, time.time(), False
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for f in files:
            low = f.lower()
            m = next((p for p in pats if fnmatch.fnmatch(low, p)), None)
            if m:
                total[m] = total.get(m, 0) + 1
                if len(hits) < 60: hits.append(os.path.join(root, f))
        if time.time() - t0 > 30: cut = True; break
    if not total: return f"No files matching {', '.join(pats)} in {d}."
    hits.sort(key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0, reverse=True)
    n = sum(total.values())
    head = f"Found {n} file(s) in {d}: " + ", ".join(f"{v} {k}" for k, v in sorted(total.items(), key=lambda x: -x[1]))
    if cut: head += " (stopped looking after 30 seconds; there may be more)"
    return head + "\n" + "\n".join(hits) + (f"\n… and {n - len(hits)} more" if n > len(hits) else "")

@tool("read_text_file", "Read a text file (txt, md, py, csv, json, log ...) so you can summarise or explain it. Long files are cut short.",
      {"path": "Full path of the file"})
def read_text_file(path):
    try: p = resolve(path)
    except NotAllowed as e: return str(e)
    if not os.path.isfile(p): return f"{p} isn't a file."
    if p.lower().endswith(".pdf"): return "PDF reading arrives in a later stage; ask me to open it instead."
    with open(p, encoding="utf-8", errors="replace") as f: text = f.read(12000)
    return text + ("\n[... cut short]" if os.path.getsize(p) > 12000 else "")

@tool("newest_files", "The most recently changed files in a folder.", {"folder": "The folder", "count": "How many (default 5)"})
def newest_files(folder, count="5"):
    try: d = resolve(folder)
    except NotAllowed as e: return str(e)
    files = [e for e in os.scandir(d) if e.is_file()]
    files.sort(key=lambda e: e.stat().st_mtime, reverse=True)
    n = max(1, min(30, int(count) if str(count).isdigit() else 5))
    return "\n".join(e.path for e in files[:n]) or f"No files in {d}."


# ---------------------------------------------------------------- writing
NOTES = os.path.join(os.path.expanduser("~"), "Documents", "Scarlett Notes")

def _free(path):
    root, ext = os.path.splitext(path); n, p = 2, path
    while os.path.exists(p): p = f"{root} ({n}){ext}"; n += 1
    return p

@tool("save_note", "Save a note, list or piece of writing as a text file in Documents\\Scarlett Notes (shopping lists, ideas, "
      "something she wrote for the user…). Opens it if asked.", {"text": "what to save", "title": "a short title for the file name",
      "open_it": "yes to open it afterwards (optional)"})
def save_note(text, title="", open_it=""):
    os.makedirs(NOTES, exist_ok=True)
    name = " ".join(re.sub(r'[<>:"/\\|?*]+', " ", title or time.strftime("Note %Y-%m-%d %H%M")).split())[:80] or "Note"
    path = _free(os.path.join(NOTES, name + ".txt"))
    with open(path, "w", encoding="utf-8") as f: f.write(str(text).rstrip() + "\n")
    if str(open_it).lower().startswith(("y", "t")): os.startfile(path) if hasattr(os, "startfile") else None
    return f"Saved: {path}"

@tool("write_text_file", "Create a text file (.txt, .md, .csv, .bat, .py, .html …) with the given content, or add to the end of one. "
      "It never overwrites a file: a new name like 'list (2).txt' is used instead, unless append is yes.",
      {"path": "where to save it, with the file name", "text": "the content", "append": "yes to add to the end of an existing file"})
def write_text_file(path, text, append=""):
    try: p = resolve(path)
    except NotAllowed as e: return str(e)
    add = str(append).lower().startswith(("y", "t"))
    if os.path.isdir(p): return f"{p} is a folder: give a file name too."
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if not add: p = _free(p)
    with open(p, "a" if add else "w", encoding="utf-8") as f: f.write(str(text) if not add else ("\n" + str(text)))
    return ("Added to " if add else "Saved ") + p
