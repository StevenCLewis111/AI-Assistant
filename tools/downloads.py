"""downloads.py: "what add-ons can I get?", "download the weather skill", "download all the add-ons"."""
import addons
from router import tool

def _find(name):
    n = name.lower().strip()
    return addons.BY_ID.get(n) or next((a for a in addons.CATALOG if n in a.name.lower() or n in a.id), None)

@tool("list_addons", "List the add-ons Scarlett can download (brains, voices, fun skills, apps) and which ones are already there.")
def list_addons():
    out, group = [], None
    for a in addons.CATALOG:
        if a.group != group: group = a.group; out.append(f"\n{group}:")
        out.append(f"  {'✓' if addons.status(a) == 'installed' else '·'} {a.name} ({a.size}): {a.about}")
    return "\n".join(out).strip()

def _preview_one(name):
    a = _find(name)
    if not a: return f"Download an add-on? (I don't know one called {name!r}: say \"list add-ons\".)"
    return f"Download {a.name} ({a.size})?\n{a.about}"

@tool("download_addon", "Download (or turn on) one add-on from the Downloads list, in the background.", {"name": "which add-on"},
      dangerous=True, explain=_preview_one)
def download_addon(name):
    a = _find(name)
    if not a: return f"There's no add-on called {name}. Say \"list add-ons\" to see them."
    if addons.status(a) == "installed": return f"{a.name} is already there."
    addons.submit(a); return f"Downloading {a.name} in the background. I'll tell you when it's done."

def _preview_all():
    todo = [a for a in addons.CATALOG if addons.status(a) != "installed"]
    if not todo:
        from router import Skip; raise Skip("Everything on the Downloads list is already there.")
    return "Download everything that's missing?\n\n" + "\n".join(f"• {a.name} ({a.size})" for a in todo) + \
           "\n\nThe brains are a few GB each; Windows may ask to allow Ollama, Git and Tailscale."

@tool("download_all_addons", "Download every add-on that's missing (brains, voices, fun skills, apps), in the background.",
      dangerous=True, explain=_preview_all)
def download_all_addons():
    started = addons.install_all()
    return f"Started {len(started)} downloads in the background, one after another. I'll tell you as each one finishes."
