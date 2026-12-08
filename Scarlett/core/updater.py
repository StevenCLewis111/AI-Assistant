"""
updater.py: Scarlett updates herself from GitHub releases.

    check()          is there a newer release? -> dict(current, latest, newer, notes, url)
    install()        download it, check it, back up what it replaces, put it in place, test it, and roll back if the test fails
    rollback()       put the previous version back (the last backup)

What an update never touches
    config/settings.json, config/.env, config/theme.json   your settings, keys and colours
    logs/, backups/, .venv/, .git/                         history, undo log, caches, Python
    your own scripts in scripts/                           (new example scripts are added, yours are kept)
Files you've edited yourself (e.g. config/persona.md) are kept as they are; the new version is saved next to them as
<name>.new for you to compare. Scarlett knows which files you've edited from .update_manifest.json (the fingerprint of
every file as it was installed).

Releases: https://github.com/<updates.repo>/releases. A private repo needs GITHUB_TOKEN in config/.env.
"""
import os, re, sys, json, time, shutil, hashlib, zipfile, tempfile, subprocess, urllib.request, urllib.error
import config as C, logs, app_info as APPI

log = logs.get(__name__)
API = "https://api.github.com"
KEEP = ("config/settings.json", "config/.env", "config/theme.json", "config/memory.json", "config/reminders.json")
KEEP_DIRS = ("config/avatar/", "addons/", "uploads/")                    # your 3D model of Scarlett: never part of the app, never touched by updates
SKIP_DIRS = ("logs", "backups", ".venv", "venv", ".git", "__pycache__", ".pytest_cache")
MANIFEST = ".update_manifest.json"
KNOWN = "core/known_files.json"          # fingerprints of every file in every released version (made when a version is built)
ALWAYS_OURS = ("VERSION", "README.md", "CHANGELOG.md", KNOWN)              # never "yours": always the new version's
def _always_ours(rel): return rel in ALWAYS_OURS or rel.startswith("tests/")

class UpdateError(RuntimeError): pass

# ---------------------------------------------------------------- versions
def current_version(root=None):
    try:
        with open(os.path.join(root or C.APP, "VERSION"), encoding="utf-8") as f: return f.read().strip()
    except OSError: return "0.0.0"

def vtuple(v):
    parts = []
    for x in v.lstrip("vV").split("-")[0].split("."):
        try: parts.append(int(x))
        except ValueError: parts.append(0)
    return tuple(parts + [0] * (3 - len(parts)))

def newer(a, b): return vtuple(a) > vtuple(b)

# ---------------------------------------------------------------- fingerprints
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()

def tracked(root):
    """every app file (relative, with / separators), leaving out settings, logs, Python and caches"""
    out = []
    for d, dirs, files in os.walk(root):
        rel_d = os.path.relpath(d, root).replace(os.sep, "/")
        if rel_d == ".": rel_d = ""
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not (rel_d == "" and x in SKIP_DIRS)]
        for n in files:
            rel = f"{rel_d}/{n}" if rel_d else n
            if rel in KEEP or rel == MANIFEST or rel.startswith(KEEP_DIRS) or n.endswith((".pyc", ".new")): continue
            out.append(rel)
    return sorted(out)

def load_manifest(root=None):
    root = root or C.APP
    try:
        with open(os.path.join(root, MANIFEST), encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return None

def write_manifest(root=None):
    """fingerprint the files as they are now (done at install time, so later changes = your own edits)"""
    root = root or C.APP
    m = {"version": current_version(root), "files": {rel: sha(os.path.join(root, rel)) for rel in tracked(root)}}
    with open(os.path.join(root, MANIFEST), "w", encoding="utf-8") as f: json.dump(m, f, indent=1)
    return m

def ensure_manifest(root=None):
    """first run of a fresh install: record what was installed. If the record is for another version than the one that's
    here, the files were replaced by hand (a copied-over zip), so they're all the new version's: record them again."""
    m = load_manifest(root)
    if m and m.get("version") not in (None, current_version(root)):
        log.info("files were replaced by hand (%s -> %s): recording them again", m.get("version"), current_version(root))
        return write_manifest(root)
    return m or write_manifest(root)

def known_hashes(root=None):
    """{file: [fingerprints of that file in every released version]}"""
    try:
        with open(os.path.join(root or C.APP, KNOWN), encoding="utf-8") as f: return {k: set(v) for k, v in json.load(f).items()}
    except (OSError, ValueError): return {}

# ---------------------------------------------------------------- GitHub
def _get(url, raw=False):
    headers = {"User-Agent": "Scarlett-updater", "Accept": "application/vnd.github+json"}
    token = C.env("GITHUB_TOKEN")
    if token: headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.read() if raw else json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404: raise UpdateError(f"No releases found at github.com/{C.get('updates.repo')} (is the repo private? add GITHUB_TOKEN).") from None
        if e.code in (401, 403): raise UpdateError(f"GitHub said no ({e.code}). Check GITHUB_TOKEN, or wait an hour if it's a rate limit.") from None
        raise UpdateError(f"GitHub error {e.code}.") from None
    except (urllib.error.URLError, OSError) as e:
        raise UpdateError(f"Couldn't reach GitHub: {getattr(e, 'reason', e)}") from None

def words(info):
    """the check's result in plain words"""
    if info["newer"]: return f"Version {info['latest']} is out (you have {info['current']})."
    if info.get("ahead"):
        return (f"You have {info['current']}, which is newer than anything on GitHub (newest there: {info['latest']}). "
                "Nothing to update. Publish to GitHub (Settings > GitHub) so your phone, other PCs and future updates get it.")
    return f"You're up to date: version {info['current']}."

def check(root=None):
    """the newest release vs this copy"""
    if (C.get("updates.repo") or "").lower() == "stevenclewis111/scarlett":          # the name used before the repo existed
        C.set("updates.repo", "StevenCLewis111/AI-Assistant")
    rel = latest_release(_get(f"{API}/repos/{C.get('updates.repo')}/releases?per_page=50"))
    tag = version_of_tag(rel.get("tag_name") or "") or "0.0.0"
    asset = next((a for a in rel.get("assets") or [] if is_our_zip(a["name"])), None)
    info = {"current": current_version(root), "latest": tag.lstrip("vV"), "notes": (rel.get("body") or "").strip(),
            "name": rel.get("name") or tag, "url": rel.get("html_url"), "published": (rel.get("published_at") or "")[:10],
            "zip": asset["browser_download_url"] if asset else rel.get("zipball_url")}
    info["newer"] = newer(info["latest"], info["current"])
    info["ahead"] = newer(info["current"], info["latest"])          # this copy is newer than anything on GitHub (not published yet)
    C.set("updates.last_check", time.strftime("%Y-%m-%d %H:%M"))
    if info["newer"]: C.set("updates.available", info["latest"])
    else: C.set("updates.available", "")
    return info

def version_of_tag(tag):
    """'scarlett-v0.12.38' -> '0.12.38' for this program's tags (and plain 'v0.12.30' before the split, for Scarlett); else None"""
    t = tag or ""
    if t.lower().startswith(APPI.TAG): return t[len(APPI.TAG):]
    if APPI.OLD_TAGS and re.match(r"^v?\d+(\.\d+)+$", t): return t.lstrip("vV")
    return None

def _squash(s): return re.sub(r"[^a-z0-9]", "", s.lower())

def is_our_zip(name):
    """this program's download (GitHub turns spaces in names into dots, so only letters and digits are compared)"""
    n = _squash(os.path.splitext(name)[0])
    return name.lower().endswith(".zip") and n.startswith(_squash(APPI.ZIP)) and n[len(_squash(APPI.ZIP)):].isdigit()

def latest_release(releases):
    """the newest of this program's releases (the other program in the same repo has its own)"""
    best = None
    for r in releases if isinstance(releases, list) else []:
        if r.get("draft") or r.get("prerelease"): continue
        v = version_of_tag(r.get("tag_name"))
        if v and (best is None or newer(v, version_of_tag(best["tag_name"]))): best = r
    if best is None: raise UpdateError(f"No {APPI.NAME} releases on github.com/{C.get('updates.repo')} yet.")
    return best

# ---------------------------------------------------------------- installing
def _app_root(folder):
    """the folder inside a release zip that holds main.py and VERSION"""
    for d, dirs, files in os.walk(folder):
        if "main.py" in files and "VERSION" in files: return d
        if d.count(os.sep) - folder.count(os.sep) > 2: dirs[:] = []
    raise UpdateError(f"That download doesn't look like {APPI.NAME} (no main.py / VERSION in it).")

def apply(new_root, root=None, say=None):
    """put the files from new_root (an unpacked release) into root. Returns a report dict; backs everything up first."""
    say = say or (lambda t: None); root = root or C.APP
    old_v, new_v = current_version(root), current_version(new_root)
    old = (load_manifest(root) or write_manifest(root))["files"]
    backup = os.path.join(root, "backups", f"{old_v} {time.strftime('%Y%m%d-%H%M%S')}")
    report = {"from": old_v, "to": new_v, "updated": [], "added": [], "removed": [], "kept_yours": [], "backup": backup}
    def keep_copy(rel):
        src = os.path.join(root, rel)
        if os.path.exists(src):
            dst = os.path.join(backup, "files", rel); os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst)
    new_files = tracked(new_root)
    known = known_hashes(new_root)                         # a file that matches any released version isn't your own edit
    say(f"installing {new_v}…")
    for rel in new_files:
        src, dst = os.path.join(new_root, rel), os.path.join(root, rel)
        new_hash = sha(src)
        if os.path.exists(dst):
            have = sha(dst)
            if have == new_hash: continue
            user_edited = rel in old and have != old[rel] and have not in known.get(rel, ()) and not _always_ours(rel)
            if user_edited or (rel.startswith("scripts/") and rel not in old):
                shutil.copy2(src, dst + ".new"); report["kept_yours"].append(rel); continue
            keep_copy(rel); report["updated"].append(rel)
        else:
            report["added"].append(rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst)
    for rel in old:                                          # files the new version no longer has (unless you changed them)
        p = os.path.join(root, rel)
        if rel not in new_files and os.path.exists(p) and not rel.startswith("scripts/") and (sha(p) == old[rel] or sha(p) in known.get(rel, ())):
            keep_copy(rel); os.remove(p); report["removed"].append(rel)
    os.makedirs(backup, exist_ok=True)
    with open(os.path.join(backup, "update.json"), "w", encoding="utf-8") as f: json.dump(report, f, indent=1)
    shutil.copy2(os.path.join(root, MANIFEST), os.path.join(backup, MANIFEST)) if os.path.exists(os.path.join(root, MANIFEST)) else None
    m = write_manifest(root)
    for rel in report["kept_yours"]: m["files"][rel] = old.get(rel, m["files"].get(rel))   # your edit stays "yours" next time too
    with open(os.path.join(root, MANIFEST), "w", encoding="utf-8") as f: json.dump(m, f, indent=1)
    prune_backups(root)
    log.info("updated %s -> %s: %d updated, %d added, %d removed, %d kept yours", old_v, new_v,
             len(report["updated"]), len(report["added"]), len(report["removed"]), len(report["kept_yours"]))
    return report

def prune_backups(root, keep=3):
    d = os.path.join(root, "backups")
    if not os.path.isdir(d): return
    olds = sorted((os.path.join(d, x) for x in os.listdir(d)), key=os.path.getmtime)
    for p in olds[:-keep]: shutil.rmtree(p, ignore_errors=True)

def rollback(root=None):
    """undo the last update: put back every file it changed or removed, and take away the files it added"""
    root = root or C.APP; d = os.path.join(root, "backups")
    backs = sorted((os.path.join(d, x) for x in os.listdir(d) if os.path.exists(os.path.join(d, x, "update.json"))),
                   key=os.path.getmtime) if os.path.isdir(d) else []
    if not backs: raise UpdateError("There's no earlier version to go back to.")
    b = backs[-1]
    with open(os.path.join(b, "update.json"), encoding="utf-8") as f: rep = json.load(f)
    for rel in rep["added"]:
        p = os.path.join(root, rel)
        if os.path.exists(p): os.remove(p)
    files = os.path.join(b, "files")
    for rel in rep["updated"] + rep["removed"]:
        src = os.path.join(files, rel)
        if os.path.exists(src): os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True); shutil.copy2(src, os.path.join(root, rel))
    for rel in rep["kept_yours"]:
        p = os.path.join(root, rel + ".new")
        if os.path.exists(p): os.remove(p)
    if os.path.exists(os.path.join(b, MANIFEST)): shutil.copy2(os.path.join(b, MANIFEST), os.path.join(root, MANIFEST))
    shutil.rmtree(b, ignore_errors=True)
    log.info("rolled back %s -> %s", rep["to"], rep["from"])
    return rep

def self_test(root=None):
    """start the installed version in test mode: every module imports and every skill loads. (ok, output)"""
    root = root or C.APP
    r = subprocess.run([sys.executable, os.path.join(root, "main.py"), "--selftest"], capture_output=True, text=True, timeout=180,
                       cwd=root, creationflags=0x08000000 if os.name == "nt" else 0)
    return r.returncode == 0, (r.stdout + r.stderr)[-2000:]

def pip_install(root=None):
    root = root or C.APP
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", os.path.join(root, "requirements.txt")],
                       capture_output=True, text=True, timeout=900, creationflags=0x08000000 if os.name == "nt" else 0)
    return r.returncode == 0, (r.stdout + r.stderr)[-1500:]

def install(info=None, say=None, root=None, test=self_test):
    """the whole update from GitHub: download, unpack, back up, put in place, add-ons, self-test (and roll back if it fails)"""
    say = say or (lambda t: None); root = root or C.APP
    info = info or check(root)
    if not info["newer"]: return f"Already up to date (version {info['current']})."
    say(f"downloading {info['latest']}…")
    data = _get(info["zip"], raw=True)
    tmp = tempfile.mkdtemp(prefix="scarlett-update-")
    try:
        zp = os.path.join(tmp, "update.zip")
        with open(zp, "wb") as f: f.write(data)
        return _install_zip(zp, tmp, root, say, test, expect=info["latest"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- updating from a zip on this PC (no GitHub needed)
LOCAL_ZIP = re.compile(r"^" + re.escape(APPI.ZIP).replace("\\ ", " ").replace(" ", "[-_. ]") + r"[-_ ]v?(\d+(?:\.\d+)+)(?:\s*\(\d+\))?\.zip$", re.I)

def zip_version(path):
    """the version inside a Scarlett zip (from its VERSION file), or None if it isn't one"""
    try:
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                parts = n.replace("\\", "/").split("/")
                if parts[-1] == "VERSION" and len(parts) <= 3:
                    return z.read(n).decode("utf-8", "replace").strip().lstrip("vV") or None
    except (OSError, zipfile.BadZipFile): return None
    return None

def zip_places():
    """where a downloaded Scarlett zip usually ends up: Downloads, the Desktop, and the folder Scarlett lives in"""
    home = os.path.expanduser("~")
    return [os.path.join(home, "Downloads"), os.path.join(home, "Desktop"), os.path.dirname(C.APP)]

def find_zip(root=None):
    """the newest Scarlett-x.y.z.zip in Downloads / Desktop / next to Scarlett that's newer than this one: (path, version) or None"""
    cur, best = current_version(root or C.APP), None
    for d in zip_places():
        try: names = os.listdir(d)
        except OSError: continue
        for n in names:
            if not LOCAL_ZIP.match(n): continue
            p = os.path.join(d, n); v = zip_version(p)
            if v and newer(v, cur) and (not best or newer(v, best[1])): best = (p, v)
    return best

def install_zip(path=None, say=None, root=None, test=self_test):
    """update from a Scarlett zip on this PC (the newest one in Downloads when no path is given): unzip, back up, replace her
    files, add-ons, self-test, and go back automatically if the test fails. Settings, keys, history and your edits stay."""
    say = say or (lambda t: None); root = root or C.APP
    if not path:
        found = find_zip(root)
        if not found: raise UpdateError(f"I didn't find a Scarlett zip newer than {current_version(root)} in Downloads, on the Desktop "
                                        f"or next to my folder ({os.path.dirname(C.APP)}).")
        path = found[0]
    path = os.path.abspath(os.path.expanduser(str(path).strip().strip('"')))
    if not os.path.isfile(path): raise UpdateError(f"There's no file at {path}.")
    v = zip_version(path)
    if not v: raise UpdateError(f"{os.path.basename(path)} doesn't look like a Scarlett version (no VERSION file inside).")
    cur = current_version(root)
    if not newer(v, cur): return f"{os.path.basename(path)} is version {v}, and I'm already on {cur}, so there's nothing to install."
    say(f"unpacking {os.path.basename(path)}…")
    tmp = tempfile.mkdtemp(prefix="scarlett-update-")
    try: return _install_zip(path, tmp, root, say, test, expect=v)
    finally: shutil.rmtree(tmp, ignore_errors=True)

def _install_zip(zp, tmp, root, say, test, expect):
    with zipfile.ZipFile(zp) as z:
        for n in z.namelist():
            if n.startswith("/") or ".." in n.replace("\\", "/").split("/") or ":" in n: raise UpdateError("The zip has unsafe file names.")
        z.extractall(os.path.join(tmp, "x"))
    new_root = _app_root(os.path.join(tmp, "x"))
    if current_version(new_root).lstrip("vV") != expect:
        raise UpdateError(f"The zip says it's {current_version(new_root)}, not {expect}.")
    old_req = open(os.path.join(root, "requirements.txt"), "rb").read() if os.path.exists(os.path.join(root, "requirements.txt")) else b""
    rep = apply(new_root, root, say)
    notes = []
    if os.path.exists(os.path.join(root, "requirements.txt")) and open(os.path.join(root, "requirements.txt"), "rb").read() != old_req:
        say("installing new add-ons…"); ok, out = pip_install(root)
        if not ok: notes.append("some add-ons didn't install (see the log)"); log.warning("pip: %s", out)
    say("testing the new version…")
    ok, out = test(root)
    if not ok:
        log.error("self-test failed after update:\n%s", out); rollback(root)
        return f"Version {expect} didn't pass its self-test, so I put {rep['from']} back. Nothing else changed. (Details in the log.)"
    C.set("updates.available", "")
    msg = f"Updated from {rep['from']} to {rep['to']}: {len(rep['updated'])} files updated, {len(rep['added'])} added."
    if rep["kept_yours"]: msg += " I kept your own edits to " + ", ".join(rep["kept_yours"]) + " (the new versions are saved next to them as .new)."
    if notes: msg += " Note: " + "; ".join(notes) + "."
    return msg + " Restart me to use it."

def restart():
    """start a fresh copy (it waits for this one to close), then this one exits"""
    env = dict(os.environ, SCARLETT_RESTART="1")
    args = [sys.executable, os.path.join(C.APP, "main.py")] + [a for a in sys.argv[1:] if a.startswith("--") and a != "--selftest"]
    subprocess.Popen(args, cwd=C.APP, env=env, creationflags=0x08000000 if os.name == "nt" else 0)
    log.info("restarting: %s", " ".join(args))
    os._exit(0)

def due():
    """time for the daily automatic check?"""
    if not C.get("updates.auto_check", True): return False
    last = C.get("updates.last_check") or ""
    return not last.startswith(time.strftime("%Y-%m-%d"))
