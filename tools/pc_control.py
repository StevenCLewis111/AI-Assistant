"""pc_control.py: remote-control skills, handy from the phone: lock, media keys, volume, sleep, restart, shut down."""
import os, sys, subprocess, ctypes
from router import tool

WIN = sys.platform == "win32"
KEYS = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2, "volume_up": 0xAF, "volume_down": 0xAE, "mute": 0xAD}

def _press(vk, times=1):
    for _ in range(times):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0); ctypes.windll.user32.keybd_event(vk, 0, 2, 0)

@tool("lock_pc", "Lock the PC (the Windows lock screen). Safe: nothing closes.")
def lock_pc():
    if not WIN: return "Locking only works on Windows."
    ctypes.windll.user32.LockWorkStation(); return "Locked the PC."

@tool("media_control", "Control music/video playing on the PC: play_pause, next, previous, stop, volume_up, volume_down, mute.",
      {"type": "object", "properties": {"action": {"type": "string", "enum": list(KEYS)},
                                        "steps": {"type": "integer", "description": "For volume: how many 2% steps (default 5)"}},
       "required": ["action"]})
def media_control(action, steps=5):
    if not WIN: return "Media keys only work on Windows."
    if action not in KEYS: return f"Unknown action {action}."
    _press(KEYS[action], max(1, min(50, int(steps))) if action.startswith("volume_") else 1)
    return {"play_pause": "Play/pause pressed.", "mute": "Mute toggled."}.get(action, f"Done: {action.replace('_', ' ')}.")

@tool("set_volume", "Set the PC's volume to a level from 0 to 100 (e.g. 30).", {"type": "object", "properties": {
      "percent": {"type": "integer", "description": "0 to 100"}}, "required": ["percent"]})
def set_volume(percent):
    if not WIN: return "Volume control only works on Windows."
    try: v = max(0, min(100, int(float(str(percent).strip().rstrip("%")))))
    except ValueError: return f"{percent!r} isn't a volume level."
    _press(KEYS["volume_down"], 50); _press(KEYS["volume_up"], round(v / 2))        # each key press is 2%
    return f"Volume set to {v}%."

@tool("sleep_pc", "Put the PC to sleep.", dangerous=True)
def sleep_pc():
    if not WIN: return "Only on Windows."
    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]); return "Going to sleep."

@tool("restart_pc", "Restart the PC in 60 seconds (say cancel_shutdown to stop it).", dangerous=True)
def restart_pc():
    if not WIN: return "Only on Windows."
    subprocess.run(["shutdown", "/r", "/t", "60"]); return "Restarting in 60 seconds. Ask me to cancel if you change your mind."

@tool("shutdown_pc", "Shut the PC down in 60 seconds (say cancel_shutdown to stop it).", dangerous=True)
def shutdown_pc():
    if not WIN: return "Only on Windows."
    subprocess.run(["shutdown", "/s", "/t", "60"]); return "Shutting down in 60 seconds. Ask me to cancel if you change your mind."

@tool("cancel_shutdown", "Cancel a restart or shutdown that's counting down.")
def cancel_shutdown():
    if not WIN: return "Only on Windows."
    r = subprocess.run(["shutdown", "/a"], capture_output=True, text=True)
    return "Cancelled." if r.returncode == 0 else "There was nothing to cancel."
