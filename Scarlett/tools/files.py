"""files.py: look in your folders, find files, read text files, show the newest ones."""
import os, fnmatch, time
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
    items = sorted(os.scandir(d), key=lambda e: e.stat().st_mtime, reverse=True)[:40]
    lines = [f"{'[folder] ' if e.is_dir() else ''}{e.name}  ({time.strftime('%Y-%m-%d', time.localtime(e.stat().st_mtime))}"
             f"{'' if e.is_dir() else ', ' + _size(e.stat().st_size)})" for e in items]
    return f"{d} ({len(lines)} shown):\n" + "\n".join(lines) if lines else f"{d} is empty."

@tool("find_files", "Find files by name pattern, e.g. *.pdf or *invoice*, inside a folder and its subfolders.",
      {"pattern": "A name pattern like *.pdf", "folder": "Where to look (default: documents)"})
def find_files(pattern, folder="documents"):
    try: d = resolve(folder)
    except NotAllowed as e: return str(e)
    hits, t0 = [], time.time()
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for f in files:
            if fnmatch.fnmatch(f.lower(), pattern.lower()): hits.append(os.path.join(root, f))
        if len(hits) >= 50 or time.time() - t0 > 10: break
    hits.sort(key=os.path.getmtime, reverse=True)
    return "\n".join(hits) if hits else f"No files matching {pattern} in {d}."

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
