"""
addons.py: everything Scarlett doesn't come with, in one list you can download from (the Downloads tab, or "download
all add-ons"). Each add-on knows how to tell whether it's already there and how to fetch it:

    pip      Python add-ons, installed into Scarlett's own Python (.venv)
    winget   Windows apps (Ollama, Git, Tailscale), installed with Windows' own installer (winget); Windows may ask
    model    brains for Ollama (pulled by Ollama, a few GB each)
    file     files downloaded into Scarlett's folder (her PC voices)
    pack     skill packs: fun skills that use free web services, nothing to install; "downloading" turns them on

    addons.CATALOG                         the list (group, name, what it's for, roughly how big)
    addons.status(a) -> "installed" | "missing" | "needs Ollama" …
    addons.install(a, job)                 does it (in a background job: jobs.submit)
    addons.install_all() -> [jobs]         everything that's missing, one job each
"""
import os, sys, json, shutil, importlib, importlib.util, subprocess, urllib.request
import config as C, logs

log = logs.get(__name__)
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
VOICES = C.path("addons", "voices")
HF = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"

class Addon(dict):
    __getattr__ = dict.get

def A(**k): return Addon(**k)

CATALOG = [
    # ------------------------------------------------------------ Essentials
    A(id="tray", group="Essentials", name="Tray icon", about="Scarlett sits by the clock when you close her window.", size="2 MB",
      kind="pip", pkgs=["pystray", "pillow"], mods=["pystray", "PIL"]),
    A(id="hotkey", group="Essentials", name="Show/hide hotkey", about="Ctrl+Alt+Space shows or hides her from any app.", size="1 MB",
      kind="pip", pkgs=["keyboard"], mods=["keyboard"]),
    A(id="picture", group="Essentials", name="Her animated picture", about="Draws Scarlett on the PC (same as the phone).", size="15 MB",
      kind="pip", pkgs=["mini-racer"], mods=["py_mini_racer"]),
    A(id="qr", group="Essentials", name="Phone pairing QR code", about="The code you scan to pair your phone.", size="1 MB",
      kind="pip", pkgs=["qrcode"], mods=["qrcode"]),
    A(id="media", group="Essentials", name="Movie & TV name reader", about="Reads names like Show.S02E05.1080p.mkv for tidying.", size="2 MB",
      kind="pip", pkgs=["guessit"], mods=["guessit"]),
    A(id="musictags", group="Essentials", name="Music tags & Recycle Bin", about="Tidying music reads and fixes song tags; converted originals go to the Recycle Bin.",
      size="2 MB", kind="pip", pkgs=["mutagen", "send2trash"], mods=["mutagen", "send2trash"]),
    A(id="docs", group="Essentials", name="PDF & Word reader", about="She can read PDFs and Word documents you give her.", size="3 MB",
      kind="pip", pkgs=["pypdf", "python-docx"], mods=["pypdf", "docx"]),
    A(id="ffmpeg", group="Essentials", name="Converter (FFmpeg)", about="Converts video and music, using your Intel Arc card.", size="80 MB",
      kind="pip", pkgs=["imageio-ffmpeg", "pillow-heif"], mods=["imageio_ffmpeg", "pillow_heif"]),
    # ------------------------------------------------------------ Brain
    A(id="ollama", group="Brain", name="Ollama", about="Runs her brain on your PC, free and private. Needed for the brains below.",
      size="1 GB", kind="winget", winget="Ollama.Ollama", check="ollama"),
    A(id="llama3.2", group="Brain", name="Llama 3.2 (3B): quick", about="Fast, but weaker at using her skills than Qwen 3.", size="2 GB",
      kind="model", model="llama3.2:3b"),
    A(id="qwen3", group="Brain", name="Qwen 3 (4B): her brain", about="Her default brain: good at using her skills, fits your graphics card.",
      size="2.6 GB", kind="model", model="qwen3:4b"),
    A(id="gemma3", group="Brain", name="Gemma 3 (4B): her eyes", about="Looks at pictures and your screen (downloads by itself the first time you send a picture).",
      size="3.3 GB", kind="model", model="gemma3:4b"),
    A(id="moondream", group="Brain", name="Moondream: small eyes", about="A tiny picture-reading brain: quick descriptions of photos.",
      size="1.7 GB", kind="model", model="moondream"),
    # ------------------------------------------------------------ Voice
    A(id="voice", group="Voice", name="Her voice on the PC", about="Scarlett reads her answers out loud on the PC (Piper, offline).",
      size="25 MB", kind="pip", pkgs=["piper-tts"], mods=["piper_tts|piper"]),
    A(id="voice-amy", group="Voice", name="Voice: Amy (American)", about="A clear, friendly American voice.", size="60 MB", kind="file",
      files=["en/en_US/amy/medium/en_US-amy-medium.onnx", "en/en_US/amy/medium/en_US-amy-medium.onnx.json"]),
    A(id="voice-jenny", group="Voice", name="Voice: Jenny (British)", about="A warm British voice.", size="60 MB", kind="file",
      files=["en/en_GB/jenny_dioco/medium/en_GB-jenny_dioco-medium.onnx", "en/en_GB/jenny_dioco/medium/en_GB-jenny_dioco-medium.onnx.json"]),
    A(id="voice-hfc", group="Voice", name="Voice: HFC (American)", about="A brighter American voice.", size="60 MB", kind="file",
      files=["en/en_US/hfc_female/medium/en_US-hfc_female-medium.onnx", "en/en_US/hfc_female/medium/en_US-hfc_female-medium.onnx.json"]),
    A(id="ocr", group="Media", name="Read text in videos", about="She reads title cards and end credits to tell what a "
      "video is when its name doesn't say (RapidOCR, offline).", size="60 MB", kind="pip", pkgs=["rapidocr-onnxruntime"],
      mods=["rapidocr_onnxruntime"]),
    A(id="ears", group="Voice", name="Talk to her on the PC", about="A 🎤 button in the chat: speak, and she writes down what you said (Whisper, offline).",
      size="250 MB", kind="pip", pkgs=["faster-whisper", "sounddevice"], mods=["faster_whisper", "sounddevice"], after="whisper"),
    # ------------------------------------------------------------ Fun skills
    A(id="fun-weather", group="Fun skills", name="Weather", about="\"What's the weather in Denver this weekend?\"", size="—", kind="pack"),
    A(id="fun-jokes", group="Fun skills", name="Jokes & random facts", about="\"Tell me a joke\", \"give me a random fact\".", size="—", kind="pack"),
    A(id="fun-trivia", group="Fun skills", name="Trivia quiz", about="\"Quiz me\": multiple-choice trivia questions.", size="—", kind="pack"),
    A(id="fun-wiki", group="Fun skills", name="Wikipedia & dictionary", about="\"Who was Ada Lovelace?\", \"define serendipity\".", size="—", kind="pack"),
    A(id="fun-space", group="Fun skills", name="NASA picture of the day", about="Today's space photo, with the story behind it.", size="—", kind="pack"),
    A(id="fun-money", group="Fun skills", name="Currency converter", about="\"How much is 50 euros in dollars?\"", size="—", kind="pack"),
    A(id="fun-games", group="Fun skills", name="Dice, coins & choices", about="Roll dice, flip a coin, or let her pick for you.", size="—", kind="pack"),
    # ------------------------------------------------------------ Apps
    A(id="git", group="Apps", name="Git", about="Needed to publish Scarlett to GitHub.", size="60 MB", kind="winget", winget="Git.Git", check="git"),
    A(id="tailscale", group="Apps", name="Tailscale", about="Use the phone app away from home, privately.", size="40 MB", kind="winget",
      winget="Tailscale.Tailscale", check="tailscale"),
]
BY_ID = {a.id: a for a in CATALOG}

def enabled(pack_id):
    """is this skill pack turned on? (they all are, unless you turned one off: they need no download)"""
    return pack_id not in (C.get("addons.packs_off") or [])

# ---------------------------------------------------------------- is it there?
def _exe(name):
    if name == "ollama":
        import local_ai; return local_ai.find_exe()
    if name == "tailscale":
        import phone_server; return phone_server.tailscale_exe()
    exe = shutil.which(name)
    if not exe and os.name == "nt" and name == "git":
        for p in (r"C:\Program Files\Git\cmd\git.exe", os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\cmd\git.exe")):
            if os.path.isfile(p): return p
    return exe

def status(a):
    importlib.invalidate_caches()
    if a.kind == "pip":                                     # "a|b": either name will do (a package that was renamed)
        return "installed" if all(any(importlib.util.find_spec(x) for x in m.split("|")) for m in a.mods) else "missing"
    if a.kind == "winget": return "installed" if _exe(a.check) else "missing"
    if a.kind == "file": return "installed" if all(os.path.isfile(os.path.join(VOICES, os.path.basename(f))) for f in a.files) else "missing"
    if a.kind == "pack": return "installed" if enabled(a.id) else "missing"
    if a.kind == "model":
        import local_ai
        if not local_ai.find_exe(): return "needs Ollama"
        if not local_ai.running(): return "unknown"            # can't ask Ollama yet; it starts when she does
        return "installed" if local_ai.has(a.model) else "missing"
    return "missing"

def voices():
    """the PC voices that are downloaded: {name: path to .onnx}"""
    out = {}
    if os.path.isdir(VOICES):
        for n in sorted(os.listdir(VOICES)):
            if n.endswith(".onnx") and os.path.isfile(os.path.join(VOICES, n + ".json")): out[n[:-5]] = os.path.join(VOICES, n)
    return out

# ---------------------------------------------------------------- getting it
def _python():
    """the console python next to pythonw (pip prints to it; pythonw has nowhere to print)"""
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        alt = exe[:-len("pythonw.exe")] + "python.exe"
        if os.path.isfile(alt): return alt
    return exe

def _run(cmd, job, timeout=3600):
    job.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, creationflags=NO_WINDOW,
                                encoding="utf-8", errors="replace")
    tail = []
    for line in job.proc.stdout:
        line = line.strip()
        if line: tail = (tail + [line])[-12:]; job.message = line[:120]
        job.check()
    rc = job.proc.wait(timeout)
    if rc != 0: raise RuntimeError("\n".join(tail[-6:]) or f"exit code {rc}")

def _download(url, dest, job, share=(0, 100)):
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "Scarlett"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total, got = int(r.headers.get("Content-Length") or 0), 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk: break
            f.write(chunk); got += len(chunk); job.check()
            if total: job.percent = share[0] + (share[1] - share[0]) * got / total
    os.replace(tmp, dest)

def install(a, job):
    """do it; raises with a plain message if it didn't work"""
    if a.kind == "pip":
        job.message = "installing " + ", ".join(a.pkgs)
        _run([_python(), "-m", "pip", "install", "--disable-pip-version-check", "--upgrade"] + a.pkgs, job)
        importlib.invalidate_caches()
        if a.after == "whisper":
            job.message = "downloading the speech model…"; job.percent = 70
            import ears; ears.model()
        return f"{a.name} is installed."
    if a.kind == "winget":
        if not shutil.which("winget"): raise RuntimeError("Windows' app installer (winget) isn't here. Install it from the Microsoft Store (\"App Installer\").")
        job.message = f"installing {a.name} (Windows may ask you to allow it)…"
        _run(["winget", "install", "--id", a.winget, "-e", "--silent", "--accept-package-agreements", "--accept-source-agreements"], job)
        return f"{a.name} is installed."
    if a.kind == "model":
        import local_ai
        if not local_ai.find_exe(): raise RuntimeError("Download Ollama first (it's in the Brain group).")
        if not local_ai.running(): job.message = "starting Ollama…"; local_ai.start()
        def said(t):
            job.message = t
            try: job.percent = float(t.split("%")[0])
            except ValueError: pass
            job.check()
        local_ai.pull(a.model, on_status=said)
        return f"{a.name} is downloaded. Pick it in Settings > Brain."
    if a.kind == "file":
        os.makedirs(VOICES, exist_ok=True)
        n = len(a.files)
        for i, f in enumerate(a.files):
            job.message = "downloading " + os.path.basename(f)
            _download(HF + f, os.path.join(VOICES, os.path.basename(f)), job, (100 * i / n, 100 * (i + 1) / n))
        if not C.get("voice.name"): C.set("voice.name", os.path.basename(a.files[0])[:-5])
        return f"{a.name} is downloaded."
    if a.kind == "pack":
        C.set("addons.packs_off", [p for p in (C.get("addons.packs_off") or []) if p != a.id])
        return f"{a.name} is turned on."
    raise RuntimeError("I don't know how to get that.")

def remove(a):
    """turn a skill pack off, or delete a downloaded voice (programs are removed in Windows' Settings > Apps)"""
    if a.kind == "pack":
        C.set("addons.packs_off", sorted(set(C.get("addons.packs_off") or []) | {a.id})); return f"{a.name} is turned off."
    if a.kind == "file":
        for f in a.files:
            p = os.path.join(VOICES, os.path.basename(f))
            if os.path.exists(p): os.remove(p)
        return f"{a.name} is removed."
    return "Remove that one in Windows Settings > Apps."

ORDER = {"pip": 0, "pack": 1, "winget": 2, "file": 3, "model": 4}          # Ollama before its brains, small things first

def submit(a):
    import jobs
    def work(job):
        job.message = install(a, job); job.percent = 100; return job.message
    return jobs.submit(f"Download {a.name}", work, kind="download")

def install_all(only_missing=True):
    """everything that's missing, one background job each (they run one after another)"""
    todo = [a for a in CATALOG if not only_missing or status(a) != "installed"]
    todo.sort(key=lambda a: ORDER.get(a.kind, 9))
    return [submit(a) for a in todo]
