"""apps.py: open apps, websites, folders and files."""
import os, sys, glob, subprocess, webbrowser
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

BUILT_IN = {"notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe", "file explorer": "explorer.exe",
            "explorer": "explorer.exe", "task manager": "taskmgr.exe", "settings": "ms-settings:", "command prompt": "cmd.exe",
            "terminal": "wt.exe"}

@tool("open_app", "Open an app on this PC by name, e.g. Spotify, Notepad, Chrome, Instant Easel.", {"name": "The app's name"})
def open_app(name):
    key = name.lower().strip()
    if key in BUILT_IN: _open(BUILT_IN[key]); return f"Opened {name}."
    apps = start_menu_apps()
    match = apps.get(key) or next((p for n, p in apps.items() if key in n), None)
    if not match: return f"I couldn't find an app called {name} in the Start menu."
    _open(match); return f"Opened {os.path.splitext(os.path.basename(match))[0]}."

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
