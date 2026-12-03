"""scripts.py: run your own automations from the scripts/ folder (.py, .bat, .ps1). Always asks first."""
import os, sys, subprocess
import config as C
from router import tool

KINDS = {".py": [sys.executable], ".bat": ["cmd", "/c"], ".cmd": ["cmd", "/c"],
         ".ps1": ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]}

def available():
    d = C.path("scripts")
    return {os.path.splitext(f)[0].lower(): os.path.join(d, f) for f in sorted(os.listdir(d))
            if os.path.splitext(f)[1].lower() in KINDS and not f.startswith("_")} if os.path.isdir(d) else {}

@tool("list_scripts", "List the user's own scripts that can be run.")
def list_scripts():
    s = available()
    return "Scripts: " + ", ".join(s) if s else "There are no scripts in the scripts folder yet."

@tool("run_script", "Run one of the user's scripts by name (see list_scripts).", {"name": "The script's name, without .py/.bat"}, dangerous=True)
def run_script(name):
    s = available(); path = s.get(name.lower().strip())
    if not path: return f"No script called {name}. Available: {', '.join(s) or 'none'}."
    cmd = KINDS[os.path.splitext(path)[1].lower()] + [path]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=C.path("scripts"),
                           creationflags=0x08000000 if sys.platform == "win32" else 0)
    except subprocess.TimeoutExpired: return f"{name} was still running after 2 minutes, so I stopped it."
    out = (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip()
    return f"{name} finished (exit code {r.returncode}).\n{out[-3000:]}" if out else f"{name} finished (exit code {r.returncode})."
