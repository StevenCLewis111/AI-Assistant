"""safe_paths.py: file skills may only touch the folders in settings tools.allowed_folders (no @tool here: a helper)."""
import os
import config as C

NAMES = {"downloads": "~/Downloads", "documents": "~/Documents", "docs": "~/Documents", "desktop": "~/Desktop",
         "pictures": "~/Pictures", "photos": "~/Pictures", "music": "~/Music", "videos": "~/Videos", "home": "~"}

class NotAllowed(ValueError): pass

def resolve(path):
    """a folder word ("downloads") or a path -> a full path inside an allowed folder, or NotAllowed"""
    p = (path or "").strip().strip('"')
    p = NAMES.get(p.lower(), p)
    full = os.path.realpath(os.path.abspath(os.path.expanduser(p)))
    for root in C.allowed_folders():
        root = os.path.realpath(root)
        if full == root or full.startswith(root.rstrip(os.sep) + os.sep): return full
    raise NotAllowed(f"{path} is outside the folders I'm allowed to use ({', '.join(C.get('tools.allowed_folders'))}). "
                     "You can add it in config/settings.json under tools.allowed_folders.")
