"""
attachments.py: pictures and documents given to her in chat (📎 or Ctrl+V on the PC, the 📎 button on the phone),
the picture on your screen, and files she's asked to read.

Pictures are looked at by a picture-reading brain on this PC (Gemma 3 through Ollama; downloaded by itself the first
time, 3.3 GB) or by the Claude brain if that's the one in use. Documents (PDF, Word, text, CSV…) are read as text.
Either way her brain gets the result in the message, so every brain can work with them, and skills get the file's path
(to rename it, move it, convert it…).
"""
import os, io, re, json, time, base64, tempfile, urllib.request
import config as C, logs

log = logs.get(__name__)
IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".heic"}
DOCS = {".pdf", ".docx", ".txt", ".md", ".csv", ".json", ".log", ".ini", ".py", ".js", ".html", ".htm", ".xml", ".srt", ".nfo", ".rtf"}
EYES = ("qwen3-vl:8b", "qwen3-vl:4b", "gemma3:4b", "gemma3:12b", "llava:7b", "moondream")
DEFAULT_EYES = "gemma3:4b"

def uploads():
    d = C.path("uploads"); os.makedirs(d, exist_ok=True); return d

def save_upload(name, data):
    """a file sent from the phone (or pasted): kept in Scarlett's uploads folder; returns its path"""
    base = re.sub(r"[^\w.\- ]+", "_", os.path.basename(name or "picture.jpg"))[-80:] or "file"
    path = os.path.join(uploads(), time.strftime("%Y%m%d-%H%M%S-") + base)
    with open(path, "wb") as f: f.write(data)
    return path

# ---------------------------------------------------------------- pictures
def _jpeg(path, size=1280):
    """the picture as JPEG bytes, no bigger than `size` on its long side (much quicker to look at)"""
    try:
        from PIL import Image
        try: import pillow_heif; pillow_heif.register_heif_opener()
        except ImportError: pass
        im = Image.open(path); im.thumbnail((size, size)); im = im.convert("RGB")
        b = io.BytesIO(); im.save(b, "JPEG", quality=88); return b.getvalue()
    except Exception:
        with open(path, "rb") as f: return f.read()

def eyes(on_status=None):
    """the picture-reading brain to use (downloading it the first time)"""
    import local_ai
    if not local_ai.running(): local_ai.start()
    chosen = C.get("brain.eyes")
    if chosen and local_ai.has(chosen): return chosen
    for m in EYES:
        if local_ai.has(m): return m
    if on_status: on_status(f"Downloading my eyes ({DEFAULT_EYES}, about 3.3 GB, first time only)…")
    local_ai.pull(DEFAULT_EYES, on_status)
    return DEFAULT_EYES

def look(path, question="", on_status=None):
    """what's in the picture (an answer to `question`, or a description)"""
    q = question.strip() or "Describe this picture in detail: what and who is in it, any text in it, and anything notable."
    img = base64.b64encode(_jpeg(path)).decode()
    if C.get("brain.engine") == "anthropic" and __import__("accounts").key():
        import brain
        return brain.anthropic_look(img, q)
    import local_ai
    model = eyes(on_status)
    body = {"model": model, "stream": False, "think": False, "options": {"num_ctx": 8192},
            "messages": [{"role": "user", "content": q, "images": [img]}]}
    req = urllib.request.Request(local_ai.base() + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r: return json.loads(r.read())["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        if e.code == 400 and "think" in e.read().decode(errors="replace").lower():
            body.pop("think"); req = urllib.request.Request(req.full_url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as r: return json.loads(r.read())["message"]["content"].strip()
        raise

def screenshot():
    """a picture of the whole screen, saved in the uploads folder"""
    from PIL import ImageGrab
    im = ImageGrab.grab(all_screens=True)
    path = os.path.join(uploads(), time.strftime("screen-%Y%m%d-%H%M%S.png")); im.save(path); return path

def clipboard_picture():
    """a picture copied to the clipboard (Print Screen, Snipping Tool, Copy image), saved as a file; or None"""
    try:
        from PIL import ImageGrab, Image
        got = ImageGrab.grabclipboard()
    except Exception: return None
    if isinstance(got, list):                                       # files copied in Explorer
        return next((p for p in got if os.path.splitext(p)[1].lower() in IMAGES | DOCS), None)
    if got is None: return None
    path = os.path.join(uploads(), time.strftime("pasted-%Y%m%d-%H%M%S.png")); got.save(path); return path

# ---------------------------------------------------------------- documents
def read(path, limit=15000):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        try: from pypdf import PdfReader
        except ImportError: return "(I need the PDF reader add-on: run setup.bat, or Downloads > Essentials.)"
        r = PdfReader(path); parts = []
        for i, page in enumerate(r.pages):
            parts.append(page.extract_text() or "")
            if sum(map(len, parts)) > limit: break
        text = "\n".join(parts).strip() or "(This PDF has no text in it: it may be scanned pictures.)"
        text = f"({len(r.pages)} pages)\n" + text
    elif ext == ".docx":
        try: import docx
        except ImportError: return "(I need the Word reader add-on: run setup.bat, or Downloads > Essentials.)"
        d = docx.Document(path)
        text = "\n".join(p.text for p in d.paragraphs)
        for t in d.tables:
            for row in t.rows: text += "\n" + " | ".join(c.text for c in row.cells)
    else:
        with open(path, "rb") as f: raw = f.read(limit * 4)
        text = raw.decode("utf-8", "replace") if b"\0" not in raw[:2000] else "(That file isn't text.)"
        if ext in (".html", ".htm"): text = re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text[:limit] + ("\n… (it goes on)" if len(text) > limit else "")

# ---------------------------------------------------------------- into the message
def expand(text, paths, on_status=None):
    """the user's message with what's in each attached file added, so any brain can work with it"""
    parts = []
    for p in paths or []:
        name = os.path.basename(p); ext = os.path.splitext(p)[1].lower()
        try:
            if ext in IMAGES:
                if on_status: on_status(f"looking at {name}…")
                seen = look(p, f"The user sent this picture and said: \"{text}\". Describe what's in it in detail (people, things, text, "
                               "setting), so someone who can't see it can help with the request.", on_status)
                parts.append(f"[Picture attached: {p}]\n[What's in the picture: {seen}]")
            elif ext in DOCS:
                if on_status: on_status(f"reading {name}…")
                parts.append(f"[Document attached: {p}]\n[Its text:]\n{read(p)}")
            else:
                parts.append(f"[File attached: {p} ({os.path.getsize(p) / 1048576:.1f} MB)]")
        except Exception as e:
            log.warning("attachment %s: %s", p, e); parts.append(f"[Attached {p}, but I couldn't open it: {e}]")
    return (text + "\n\n" + "\n\n".join(parts)).strip() if parts else text
