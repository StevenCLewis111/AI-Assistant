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
import os, sys, argparse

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
    single_copy()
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
    import chat_window; chat_window.run()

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

def selftest():
    """after an update: does every part of the new version load?"""
    import importlib, router
    bad = list(router.FAILED)
    for mod in ("config", "logs", "brain", "assistant", "history", "commands", "cli", "local_ai", "phone_server", "updater", "avatar_model", "publisher"):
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

def single_copy():
    """only one window at a time: a second start just exits (the first is in the tray; press the hotkey)"""
    import socket
    s = socket.socket()
    import time
    tries = 40 if os.environ.pop("SCARLETT_RESTART", "") else 1          # after an update, wait for the old copy to close
    for i in range(tries):
        try: s.bind(("127.0.0.1", 47821)); s.listen(1); globals()["_single"] = s; return
        except OSError: time.sleep(0.5)
    print("The assistant is already running (look in the tray, or press the hotkey)."); sys.exit(0)

if __name__ == "__main__":
    main()
