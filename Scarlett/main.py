"""
Personal desktop AI assistant: chat, skills and your own scripts, with its own local brain (Ollama) or a cloud one.

    python main.py            the chat window
    python main.py --cli      in this terminal instead
    python main.py --check    check the setup (settings, skills, the brain) and print what's wrong
    python main.py --serve    phone access only, no window (for running in the background)
    python main.py --selftest every part loads (used after an update; exit code 0 = fine)
    python main.py --publish  publish this version to your GitHub repo (what publish.bat runs)
    python main.py --debug    log everything (full prompts, skill calls, timings) to logs/assistant.log and the terminal
"""
import os, sys, time, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
for sub in ("", "core", "ui"):
    p = os.path.join(HERE, sub)
    if p not in sys.path: sys.path.insert(0, p)

import config as C, logs

def check():
    """print a short health report; returns True when everything needed is there"""
    import router, local_ai, brain
    ok = True
    print(f"Settings      {C.SETTINGS_FILE}")
    print(f"Skills        {', '.join(sorted(router.TOOLS)) or 'none!'}")
    print(f"Brain         {brain.describe()}")
    if C.get("brain.engine") == "ollama":
        exe = local_ai.find_exe()
        if not exe: print("Ollama        PROBLEM: not installed. Get it from ollama.com, install it, then run this check again."); ok = False
        else:
            up = local_ai.running(); have = local_ai.installed()
            print(f"Ollama        {exe} ({'running' if up else 'not running yet; the assistant starts it'})")
            if up: print(f"Models        {', '.join(have) or 'none yet'}" + ("" if local_ai.has(C.get('brain.model')) else
                         f"  ({C.get('brain.model')} downloads on first start)"))
    print(f"Folders       {', '.join(C.allowed_folders())}")
    import phone_server
    print(f"Phone         {'on' if C.get('phone.enabled') else 'off'} ({C.get('phone.network')}); Tailscale: "
          f"{phone_server.tailscale_name() or ('installed, not signed in' if phone_server.tailscale_exe() else 'not installed')}")
    for mod, why in (("pystray", "tray icon"), ("PIL", "tray icon"), ("keyboard", "show/hide hotkey"), ("qrcode", "phone QR code")):
        try: __import__(mod); print(f"Add-on        {mod}: yes ({why})")
        except ImportError: print(f"Add-on        {mod}: not installed ({why} off)")
    try: import tkinter; print("Window        tkinter: yes")
    except ImportError: print("Window        tkinter: MISSING (reinstall Python with Tcl/Tk ticked)"); ok = False
    return ok

def main(argv=None):
    a = argparse.ArgumentParser(description="Personal assistant")
    a.add_argument("--cli", action="store_true"); a.add_argument("--check", action="store_true"); a.add_argument("--debug", action="store_true")
    a.add_argument("--serve", action="store_true"); a.add_argument("--selftest", action="store_true")
    a.add_argument("--publish", action="store_true")
    args = a.parse_args(argv)
    C.load(); debug = args.debug or C.get("debug"); logs.setup(debug)
    import sys as _sys; _sys.setswitchinterval(0.001)          # background work (scans, lookups) gives her window a turn more often
    log = logs.get("main"); log.info("starting (%s)", "cli" if args.cli else "check" if args.check else "window")
    if args.publish: sys.exit(publish_now())
    import router; router.load_all()
    if args.selftest: sys.exit(selftest())
    import updater
    try: updater.ensure_manifest()
    except OSError as e: log.warning("couldn't record installed files: %s", e)
    if args.check: sys.exit(0 if check() else 1)
    if args.cli:
        import cli; cli.run(); return
    import instance
    instance.claim(wait=bool(os.environ.pop("SCARLETT_RESTART", "")))       # after an update, wait for the old copy to close
    instance.crash_log()
    if C.get("phone.enabled") or args.serve:
        import phone_server
        try: log.info("phone access at %s", phone_server.start() or "(Tailscale address not set up yet)")
        except OSError as e: log.error("phone access didn't start: %s", e)
    if args.serve:
        import time, local_ai
        if C.get("brain.engine") == "ollama":
            try: local_ai.ensure(on_status=log.info)
            except Exception as e: log.error("brain: %s", e)
        print(f"{C.get('assistant_name')} is listening for your phone. Ctrl+C to stop.")
        try:
            while True: time.sleep(3600)
        except KeyboardInterrupt: return
    if os.name == "nt":                                   # her own taskbar button and icon (not Python's)
        try: import ctypes; ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(__import__("app_info").APP_ID)
        except Exception: pass
    try:
        import chat_window; chat_window.run()
    except Exception:
        start_failed()

def start_failed():
    """the window couldn't start: keep the reason in logs/crash.log, and offer to go back to the version before the update"""
    import traceback, logging
    why = traceback.format_exc()
    logging.getLogger("scarlett.main").error("the window couldn't start:\n%s", why)
    try:
        os.makedirs(C.path("logs"), exist_ok=True)
        with open(C.path("logs", "crash.log"), "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + why + "\n")
    except OSError: pass
    last = why.strip().splitlines()[-1]
    try:
        import tkinter as tk
        from tkinter import messagebox
        import updater
        r = tk.Tk(); r.withdraw()
        if messagebox.askyesno("Scarlett couldn't start",
                f"Something's wrong with my files, so my window couldn't open:\n\n{last}\n\n"
                "Go back to the version I was before my last update? (Your settings, chats and notes stay.)"):
            try:
                msg = updater.rollback(); messagebox.showinfo(C.get("assistant_name", "Scarlett"), msg + "\n\nI'll start again now."); r.destroy(); updater.restart()
            except Exception as e:
                messagebox.showerror(C.get("assistant_name", "Scarlett"), f"I couldn't go back: {e}\n\nCopy a fresh Scarlett zip over my folder to fix me.")
        else:
            messagebox.showerror(C.get("assistant_name", "Scarlett"), f"My window couldn't open:\n\n{last}\n\nThe details are in logs\\crash.log. "
                                             "Copying a fresh Scarlett zip over my folder fixes it.")
        r.destroy()
    except Exception: pass
    sys.exit(1)

def publish_now():
    """publish.bat: publish this copy to GitHub from a console window, with plain progress messages"""
    import publisher
    p = publisher.plan()
    print(f"Publishing Scarlett {p['version']} to {p['remote']}")
    print(f"Local copy of the repo: {p['repo']}\n")
    try:
        print("\n" + publisher.publish(say=lambda t: print("  " + t)))
    except publisher.PublishError as e:
        print(f"\nIt didn't finish:\n{e}"); return 1
    return 0

def missing_imports(root=None):
    """modules her code imports that aren't there (e.g. a page an update removed while an older window still uses it).
    Imports inside try/except ImportError are optional add-ons and don't count."""
    import ast
    root = root or os.path.dirname(os.path.abspath(__file__))
    own = {os.path.splitext(f)[0] for d in ("core", "ui", "tools", "") for f in os.listdir(os.path.join(root, d) or root)
           if f.endswith(".py")} | {"tools"}
    missing = []
    for d in ("core", "ui", "tools"):
        for f in sorted(os.listdir(os.path.join(root, d))):
            if not f.endswith(".py"): continue
            path = os.path.join(root, d, f)
            try: tree = ast.parse(open(path, encoding="utf-8").read())
            except SyntaxError as e: missing.append(f"{d}/{f}: can't be read ({e})"); continue
            optional = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Try) and any(isinstance(h.type, ast.Name) and h.type.id in ("ImportError", "ModuleNotFoundError", "Exception")
                                                     or isinstance(h.type, ast.Tuple) or h.type is None for h in node.handlers):
                    for sub in node.body:
                        for n in ast.walk(sub): optional.add(id(n))
            for node in ast.walk(tree):
                if id(node) in optional: continue
                names = []
                if isinstance(node, ast.Import): names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                    names = [node.module] + ([f"{node.module}.{a.name}" for a in node.names] if node.module == "tools" else [])
                for n in names:
                    top = n.split(".")[0]
                    if n.startswith("tools."):
                        if not os.path.exists(os.path.join(root, "tools", n.split(".")[1] + ".py")): missing.append(f"{d}/{f} needs {n}")
                    elif top in _OWN_NAMES and top not in own: missing.append(f"{d}/{f} needs {top}.py")
    return missing

# names that are Scarlett's own files (if one of these is imported but isn't there, the install is broken)
_OWN_NAMES = {"accounts", "addons", "assistant", "attachments", "avatar", "brain", "chat_window", "cli", "commands", "config",
              "ears", "extras", "history", "instance", "jobs", "local_ai", "logs", "look_page", "phone_server", "publisher",
              "router", "skin", "theme", "tidy_page", "updater", "voice"}

def selftest():
    """after an update: does every part of the new version load, and is every file it uses there?"""
    import importlib, router
    bad = list(router.FAILED) + missing_imports()
    for mod in ("config", "logs", "brain", "assistant", "history", "commands", "cli", "local_ai", "phone_server", "updater", "publisher"):
        try: importlib.import_module(mod)
        except Exception as e: bad.append(f"{mod}: {e}")
    try:
        import tkinter  # noqa: the window needs it
        for mod in ("theme", "extras", "avatar", "chat_window"): importlib.import_module(mod)
    except ImportError: pass
    except Exception as e: bad.append(f"window: {e}")
    if len(router.TOOLS) < 10: bad.append(f"only {len(router.TOOLS)} skills loaded")
    print("SELFTEST", "FAILED: " + "; ".join(bad) if bad else f"OK ({len(router.TOOLS)} skills)")
    return 1 if bad else 0

if __name__ == "__main__":
    main()
