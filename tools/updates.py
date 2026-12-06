"""updates.py: "check for updates", "update yourself", "go back to the last version"."""
import threading
import config as C
from router import tool, Skip
import updater

def _install_preview():
    try: info = updater.check()
    except updater.UpdateError as e: raise Skip(str(e))
    if not info["newer"]: raise Skip(updater.words(info))
    notes = info["notes"][:900] + ("…" if len(info["notes"]) > 900 else "")
    return (f"Update Scarlett from {info['current']} to {info['latest']}?\n\n{notes or '(no release notes)'}\n\n"
            "Your settings, keys, history and your own edits are kept. I'll back up first, test the new version, "
            "go back automatically if the test fails, then restart.")

@tool("check_for_updates", "Check GitHub for a newer version of Scarlett and say what's new.")
def check_for_updates():
    try: info = updater.check()
    except updater.UpdateError as e: return str(e)
    if not info["newer"]: return updater.words(info)
    return f"Version {info['latest']} is out (you have {info['current']}). What's new:\n{info['notes'][:1200]}\nSay \"update yourself\" to install it."

@tool("install_update", "Install the newest version of Scarlett from GitHub, then restart.", dangerous=True, explain=_install_preview)
def install_update():
    try: msg = updater.install()
    except updater.UpdateError as e: return f"The update didn't happen: {e}"
    if msg.endswith("Restart me to use it."):
        threading.Timer(12, updater.restart).start()
        msg = msg.replace("Restart me to use it.", "I'll restart in a few seconds.")
    return msg

@tool("undo_update", "Go back to the version of Scarlett from before the last update, then restart.", dangerous=True)
def undo_update():
    try: rep = updater.rollback()
    except updater.UpdateError as e: return str(e)
    threading.Timer(12, updater.restart).start()
    return f"Went back from {rep['to']} to {rep['from']}. I'll restart in a few seconds."

def _zip_preview(path=""):
    try:
        if not path:
            found = updater.find_zip()
            if not found: raise Skip(f"I didn't find a Scarlett zip newer than {updater.current_version()} in Downloads, on the Desktop "
                                     "or next to my folder. Tell me where the zip is.")
            path, v = found
        else: v = updater.zip_version(path)
    except updater.UpdateError as e: raise Skip(str(e))
    if not v: raise Skip(f"{path} doesn't look like a Scarlett zip.")
    if not updater.newer(v, updater.current_version()): raise Skip(f"That zip is version {v}; I'm already on {updater.current_version()}.")
    return (f"Update Scarlett from {updater.current_version()} to {v}\nusing {path}?\n\n"
            "I unzip it and replace my files. Your settings, keys, history and your own edits are kept. I back up first, test "
            "the new version, go back automatically if the test fails, then restart.")

@tool("update_from_zip", "Update Scarlett from a Scarlett-x.y.z.zip on this PC (no GitHub needed): unzip it and replace her files, "
      "then restart. With no path, uses the newest one in Downloads / Desktop.",
      {"type": "object", "properties": {"path": {"type": "string", "description": "the zip, e.g. C:\\Users\\steve\\Downloads\\Scarlett-0.12.6.zip (optional)"}}, "required": []},
      dangerous=True, explain=_zip_preview)
def update_from_zip(path=""):
    try: msg = updater.install_zip(path or None)
    except updater.UpdateError as e: return f"The update didn't happen: {e}"
    if msg.endswith("Restart me to use it."):
        threading.Timer(12, updater.restart).start()
        msg = msg.replace("Restart me to use it.", "I'll restart in a few seconds.")
    return msg
