"""
extras.py: the tray icon and the global hotkey. Both are optional: if their add-ons (pystray + Pillow, keyboard) aren't
installed, the assistant runs without them and says so in the log.
"""
import os, threading
import config as C, logs

log = logs.get(__name__)

def start_tray(show, hide, quit_):
    try:
        import pystray
        from PIL import Image, ImageDraw
    except ImportError:
        log.info("tray icon off: pip install pystray pillow to turn it on"); return None
    try: img = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")).convert("RGBA").resize((64, 64))
    except OSError:                                              # her face is missing: a plain square instead
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        d.rounded_rectangle((2, 2, 62, 62), 12, fill="#1a2033", outline="#22e05a", width=4)
    menu = pystray.Menu(pystray.MenuItem("Show", lambda: show(), default=True), pystray.MenuItem("Hide", lambda: hide()),
                        pystray.Menu.SEPARATOR, pystray.MenuItem("Quit", lambda icon: (icon.stop(), quit_())))
    icon = pystray.Icon("personal-assistant", img, C.get("assistant_name", "Scarlett"), menu)
    threading.Thread(target=icon.run, name="tray", daemon=True).start()
    return icon

def start_hotkey(toggle):
    combo = C.get("ui.hotkey")
    if not combo: return False
    try:
        import keyboard
        keyboard.add_hotkey(combo, toggle); log.info("hotkey %s ready", combo); return True
    except ImportError:
        log.info("hotkey off: pip install keyboard to turn it on")
    except Exception as e:
        log.warning("hotkey %s couldn't be set: %s", combo, e)
    return False
