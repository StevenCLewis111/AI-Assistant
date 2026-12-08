"""
swap.py: put converted copies where their originals were, after checking each one, and move the originals out.

    replace_with_converted(folder, delete_to, also_look_in="")
        folder        where the originals are (and its 'Converted (mp4)' folder), e.g. F:\\Videos\\Movies\\Cartoons
        delete_to     where the originals go (same folder layout inside), e.g. F:\\Videos\\Delete
        also_look_in  another folder where converted copies may be now (e.g. one they were moved to by mistake)

Each pair is checked before anything moves: the copy's length matches the original (within 2 seconds, or 1%), its last
minute plays, and it really is a video. The Review tab shows every file with both sizes (1080p, 720p…), both types and
lengths. A copy that fails its check is left unticked with the reason. Extra copies ("Name (2).mp4") are duplicates.
Every move is logged, so "undo that" puts everything back.
"""
import os, re, subprocess
import config as C, logs
from router import tool, Skip
import router
from tools.safe_paths import resolve
from tools import media as M, organize as O

log = logs.get(__name__)
DUP = re.compile(r"^(.*?)\s\((\d+)\)$")

def _probe(p):
    from tools import convert as V
    try: return V.probe(p)
    except Exception: return None

def plays_to_the_end(p, duration):
    """decode the last minute: a cut-off or broken copy fails here"""
    from tools import convert as V
    try:
        r = subprocess.run([V.ffmpeg(), "-hide_banner", "-v", "error", "-ss", str(max(0, duration - 60)), "-i", p, "-t", "50",
                            "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True, timeout=300, creationflags=V.NO_WINDOW)
        return r.returncode == 0 and "Invalid data" not in r.stderr
    except Exception: return False

def _res(i): return f"{i['height']}p" if i and i.get("height") else "?"
def _len(s):
    s = int(s or 0); h, m = divmod(s // 60, 60)
    return f"{h}:{m:02d}:{s % 60:02d}" if h else f"{m}:{s % 60:02d}"

def check(orig, copy, max_height=None):
    """(ok, why, details) for a converted copy against its original (max_height: the size the copy should be, e.g. 720)"""
    a, b = _probe(orig), _probe(copy)
    if not b or not b.get("video"): return False, "✗ the copy isn't a video that opens", ""
    if not a: return True, "the original couldn't be read (the copy plays)", ""
    da, db = a["duration"] or 0, b["duration"] or 0
    details = (f"{os.path.splitext(orig)[1][1:]} {_res(a)} {_len(da)} {M_size(orig)} → mp4 {_res(b)} {_len(db)} {M_size(copy)}")
    if da and abs(da - db) > max(2.0, da * 0.01):
        return False, f"✗ the copy is {_len(abs(da - db))} {'short' if db < da else 'long'}: keeping the original", details
    if max_height and (b.get("height") or 0) > max_height:
        return False, f"✗ the copy is {_res(b)}, not {max_height}p: convert again at {max_height}p first", details
    if not plays_to_the_end(copy, db): return False, "✗ the end of the copy doesn't play: keeping the original", details
    return True, "✓ checked: same length, plays to the end", details

def M_size(p):
    try: n = os.path.getsize(p)
    except OSError: return "?"
    return f"{n / 2**30:.1f} GB" if n >= 2**30 else f"{n / 2**20:.0f} MB"

def plan(folder, delete_to, also_look_in="", progress=lambda t: None, max_height=None):
    root = resolve(folder); bin_root = resolve(delete_to)
    conv_dirs = [os.path.join(root, d) for d in os.listdir(root) if d.lower().startswith("converted (")] if os.path.isdir(root) else []
    extra = [resolve(x.strip()) for x in re.split(r"[;|]", also_look_in or "") if x.strip()]
    copies = {}                                                          # name (lower, no ext) -> [paths]
    for d in conv_dirs + extra:
        for base, dirs, files in os.walk(d):
            for f in files:
                if f.lower().endswith(".mp4") and ".converting." not in f.lower():
                    copies.setdefault(os.path.splitext(f)[0].lower(), []).append(os.path.join(base, f))
    originals = []
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.lower().startswith("converted (") and os.path.join(base, d) not in extra]
        for f in files:
            if os.path.splitext(f)[1].lower() in M.VIDEO and not f.lower().endswith(".mp4"): originals.append(os.path.join(base, f))
    p = O.new_plan("Replace originals with converted copies", root)
    why, unticked, dups, n = {}, set(), [], 0
    for orig in sorted(originals):
        stem = os.path.splitext(os.path.basename(orig))[0]
        found = copies.get(stem.lower(), [])
        dup_copies = [c for k, v in copies.items() for c in v if DUP.match(k) and DUP.match(k).group(1) == stem.lower()]
        if not found: continue
        n += 1; progress(f"checking {n}: {os.path.basename(orig)}")
        copy = found[0]
        ok, reason, details = check(orig, copy, max_height)
        new_home = os.path.join(os.path.dirname(orig), stem + ".mp4")
        to_bin = os.path.join(bin_root, os.path.relpath(orig, os.path.dirname(root)))
        p["moves"].append((copy, new_home)); p["moves"].append((orig, to_bin))
        why[copy] = f"{reason} · {details}"; why[orig] = f"the original → your delete folder · {details}"
        if not ok: unticked.update({copy, orig})
        for c in found[1:] + dup_copies:                                  # the same copy twice: a duplicate
            p["moves"].append((c, os.path.join(bin_root, "Duplicate copies", os.path.basename(c)))); dups.append(c)
            why[c] = f"an extra copy of {stem}.mp4"
    if not p["moves"]: raise Skip(f"I didn't find any converted copies that match the originals in {root}.")
    return p, why, unticked, dups

_plans = {}

def _height(size):
    from tools import convert as V
    return V.height_of(size) if size else None

def _preview(folder, delete_to, also_look_in="", size=""):
    p, why, unticked, dups = plan(folder, delete_to, also_look_in, router.progress, _height(size))
    _plans[os.path.normcase(resolve(folder))] = p
    rv = router.review_pairs(p["moves"], why=why, root=os.path.dirname(resolve(folder)))
    for r in rv.rows:
        if r["src"] in unticked: r["skip"] = True
    rv.proposed = [(r["dst"], r["skip"]) for r in rv.rows]
    good = sum(1 for s, _ in p["moves"] if s in why and why[s].startswith("✓"))
    bad = len([s for s in unticked if s.lower().endswith(".mp4")])
    return (f"Put {good} checked mp4 cop{'ies' if good != 1 else 'y'} where the originals are, and move the originals to "
            f"{resolve(delete_to)}?" + (f" {bad} cop{'ies' if bad != 1 else 'y'} failed the check and stay unticked." if bad else "")
            + (f" {len(dups)} extra cop{'ies' if len(dups) != 1 else 'y'} go to 'Duplicate copies'." if dups else "")
            + "\n\nEvery file is listed with both sizes, types and lengths. \"Undo that\" puts it all back.")

@tool("replace_with_converted",
      "After converting: put each converted mp4 where its original was (same name), after checking the copy is good (same "
      "length, plays to the end), and move the originals to a delete folder keeping the folder layout. Extra copies "
      "('Name (2).mp4') go to 'Duplicate copies'. Use it for 'replace the originals with the converted ones', 'move the "
      "old copies to Delete and put the new ones where they were'. Shows every file on the Review tab first.",
      {"type": "object", "properties": {
          "folder": {"type": "string", "description": "where the originals are, e.g. F:\\Videos\\Movies\\Cartoons"},
          "delete_to": {"type": "string", "description": "where the originals go, e.g. F:\\Videos\\Delete"},
          "also_look_in": {"type": "string", "description": "optional: another folder the converted copies may be in now"},
          "size": {"type": "string", "enum": ["", "2160p", "1080p", "720p", "480p"],
                   "description": "optional: the size the copies should be (a bigger copy fails its check)"}},
       "required": ["folder", "delete_to"]}, dangerous=True, explain=_preview)
def replace_with_converted(folder, delete_to, also_look_in="", size=""):
    p = _plans.pop(os.path.normcase(resolve(folder)), None)
    if not p: p = plan(folder, delete_to, also_look_in, max_height=_height(size))[0]
    return O.execute(p)
