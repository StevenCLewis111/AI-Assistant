"""apps.py: open apps, websites, folders and files."""
import os, re, json, sys, glob, subprocess, webbrowser
from router import tool
from tools.safe_paths import resolve, NotAllowed

def _open(target):
    if sys.platform == "win32": os.startfile(target)                                  # noqa: the Windows way to "double-click"
    elif sys.platform == "darwin": subprocess.Popen(["open", target])
    else: subprocess.Popen(["xdg-open", target])

def start_menu_apps():
    """{lower-case name: shortcut path} of the apps in the Windows Start menu"""
    out = {}
    if sys.platform != "win32": return out
    for base in (os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"),
                 os.path.expandvars(r"%AppData%\Microsoft\Windows\Start Menu\Programs")):
        for lnk in glob.glob(os.path.join(base, "**", "*.lnk"), recursive=True):
            out.setdefault(os.path.splitext(os.path.basename(lnk))[0].lower(), lnk)
    return out

BUILT_IN = {"notepad": "notepad.exe", "calculator": "calc.exe", "calc": "calc.exe", "paint": "mspaint.exe", "file explorer": "explorer.exe",
            "explorer": "explorer.exe", "files": "explorer.exe", "file manager": "explorer.exe", "this pc": "explorer.exe",
            "task manager": "taskmgr.exe", "settings": "ms-settings:", "windows settings": "ms-settings:", "command prompt": "cmd.exe",
            "cmd": "cmd.exe", "terminal": "wt.exe", "powershell": "powershell.exe", "control panel": "control.exe",
            "snipping tool": "ms-screenclip:", "screenshot": "ms-screenclip:", "camera": "microsoft.windows.camera:", "clock": "ms-clock:",
            "alarms": "ms-clock:", "store": "ms-windows-store:", "microsoft store": "ms-windows-store:", "photos": "ms-photos:",
            "mail": "outlookmail:", "calendar": "outlookcal:", "maps": "bingmaps:", "weather app": "bingweather:",
            "sound settings": "ms-settings:sound", "display settings": "ms-settings:display", "bluetooth": "ms-settings:bluetooth",
            "wifi": "ms-settings:network-wifi", "wi-fi": "ms-settings:network-wifi", "windows update": "ms-settings:windowsupdate",
            "recycle bin": "shell:RecycleBinFolder", "downloads": "shell:Downloads", "device manager": "devmgmt.msc",
            "disk management": "diskmgmt.msc"}
FILLER = re.compile(r"\b(?:my|the|a|app|application|program|window|please|up|for me|open|launch|start|run)\b", re.I)

def store_apps():
    """{lower-case name: AppID} of every app Windows lists, Microsoft Store apps included (Spotify, Netflix, Xbox…)"""
    if sys.platform != "win32": return {}
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"], capture_output=True,
                           text=True, encoding="utf-8", timeout=20, creationflags=0x08000000)
        items = json.loads(r.stdout or "[]"); items = [items] if isinstance(items, dict) else items
        return {i["Name"].lower(): i["AppID"] for i in items if i.get("Name") and i.get("AppID")}
    except Exception: return {}

def _best(key, names):
    """the best name for what was asked: exact, then starts with, then contains, then all the words"""
    if key in names: return key
    for test in (lambda n: n.startswith(key), lambda n: key in n, lambda n: all(w in n for w in key.split())):
        hits = sorted((n for n in names if test(n)), key=len)
        if hits: return hits[0]
    inside = [(m.start(), -len(n), n) for n in names if len(n) > 3 for m in [re.search(r"\b" + re.escape(n) + r"\b", key)] if m]
    return min(inside)[2] if inside else None                     # the first thing named: "wifi settings" -> "wifi", not "settings"

@tool("open_app", "Open an app on this PC by name, e.g. File Explorer, Spotify, Notepad, Chrome, Steam, Settings, Calculator, Instant Easel.",
      {"name": "The app's name"})
def open_app(name):
    key = " ".join(FILLER.sub(" ", name.lower()).split()) or name.lower().strip()
    hit = _best(key, BUILT_IN)
    if hit: _open(BUILT_IN[hit]); return f"Opened {name}."
    apps = start_menu_apps(); hit = _best(key, apps)
    if hit: _open(apps[hit]); return f"Opened {os.path.splitext(os.path.basename(apps[hit]))[0]}."
    store = store_apps(); hit = _best(key, store)
    if hit: _open("shell:AppsFolder\\" + store[hit]); return f"Opened {hit.title()}."
    return f"I couldn't find an app called {name} on this PC (I looked in the Start menu and the Microsoft Store apps)."

@tool("open_website", "Open a website in the default browser.", {"url": "The address, e.g. youtube.com"})
def open_website(url):
    url = url.strip()
    if not url.startswith(("http://", "https://")): url = "https://" + url
    webbrowser.open(url); return f"Opened {url}."

@tool("open_folder_or_file", "Open a folder in File Explorer, or a file in its usual app. Folder words like downloads work.",
      {"path": "The folder or file"})
def open_folder_or_file(path):
    try: p = resolve(path)
    except NotAllowed as e: return str(e)
    if not os.path.exists(p): return f"{p} doesn't exist."
    _open(p); return f"Opened {p}."
