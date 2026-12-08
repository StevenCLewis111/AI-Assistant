"""
publisher.py: Scarlett publishes herself to GitHub from your PC, using your PC's own GitHub sign-in.

    plan()        what would happen (version, repo folder, how many files change) -> dict
    publish()     put this copy's files in its own folder of your repo clone (Scarlett/ or Retro TV Emulator Organizer/),
                  commit "<name> <version>", tag <prefix><version> (scarlett-v… / organizer-v…), push. The other
                  program's folder is never touched; the shared .github/workflows go at the top of the repo.
    status()      what GitHub has: latest commit, tags, release, and whether the automatic tests passed

Your private files are never published: config/settings.json, config/.env, config/theme.json, logs/, backups/, .venv/,
.update_manifest.json and *.new (the same list the updater keeps safe).

Sign-in: git on your PC signs in the usual way (Git Credential Manager pops up a GitHub window the first time).
To use a token instead, put GITHUB_TOKEN=... in config/.env (a fine-grained token for this repo with Contents: write
and Workflows: write).
"""
import os, re, sys, json, base64, shutil, subprocess, urllib.request, urllib.error
import config as C, logs
import updater, app_info as APPI

log = logs.get(__name__)
NO_WINDOW = 0x08000000 if os.name == "nt" else 0

class PublishError(RuntimeError): pass

def repo_folder():
    return os.path.abspath(os.path.expanduser(C.get("github.folder") or os.path.join("~", C.get("updates.repo", "x/AI-Assistant").split("/")[-1])))

def remote_url():
    return C.get("github.remote") or f"https://github.com/{C.get('updates.repo')}.git"

def git(args, cwd=None, check=True, timeout=300, auth=False, rc=False):
    """run git; returns its output (or its exit code with rc=True). auth=True adds GITHUB_TOKEN (if you saved one) for this one command."""
    exe = shutil.which("git")
    if not exe: raise PublishError("Git isn't installed. Get it from git-scm.com, then try again.")
    pre = []
    token = C.env("GITHUB_TOKEN")
    if auth and token:
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        pre = ["-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {basic}"]
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")              # never wait for typing in a hidden window; the sign-in window still works
    r = subprocess.run([exe] + pre + args, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env, creationflags=NO_WINDOW)
    out = (r.stdout + r.stderr).strip()
    if token: out = out.replace(token, "***")
    log.info("git %s -> %s", " ".join(a for a in args if "AUTHORIZATION" not in a)[:200], r.returncode)
    if r.returncode != 0 and out: log.warning("git said: %s", out[-1500:])
    if rc: return r.returncode
    if check and r.returncode != 0: raise PublishError(f"git {args[0]} failed:\n{out[-1500:]}")
    return out

def _identity(repo):
    """a name and email for the commit if git doesn't have one set up yet"""
    if git(["config", "user.email"], cwd=repo, check=False).strip(): return []
    return ["-c", "user.name=" + (C.get("user_name") or "Scarlett"), "-c", "user.email=scarlett@users.noreply.github.com"]

def ensure_clone():
    repo = repo_folder()
    if not os.path.isdir(os.path.join(repo, ".git")):
        if os.path.exists(repo) and os.listdir(repo):
            raise PublishError(f"{repo} exists but isn't a git copy of the repo. Move it aside, or set github.folder in settings.")
        os.makedirs(os.path.dirname(repo), exist_ok=True)
        git(["clone", remote_url(), repo], auth=True)
    return repo

def release_notes(version, root=None):
    try:
        with open(os.path.join(root or C.APP, "CHANGELOG.md"), encoding="utf-8") as f: text = f.read()
    except OSError: return ""
    m = re.search(rf"^## {re.escape(version)}\b.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""

def _legacy_cleanup(repo):
    """before the split the repo held Scarlett's files at the top: those go (her copy now lives in Scarlett/)"""
    ours = {d for d, _ in APPI.ALL.values()} | {".git", ".github"}
    removed = 0
    for name in os.listdir(repo):
        if name in ours: continue
        p = os.path.join(repo, name)
        if os.path.isdir(p): removed += sum(len(f) for _, _, f in os.walk(p)); shutil.rmtree(p)
        else: os.remove(p); removed += 1
    return removed

def _shared(src, repo):
    """the release/test workflows serve both programs, so they live at the top of the repo"""
    changed = 0
    wf = os.path.join(src, ".github", "workflows")
    for f in sorted(os.listdir(wf)) if os.path.isdir(wf) else []:
        a, b = os.path.join(wf, f), os.path.join(repo, ".github", "workflows", f)
        if os.path.exists(b) and updater.sha(a) == updater.sha(b): continue
        os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copy2(a, b); changed += 1
    readme = os.path.join(repo, "README.md")
    text = ("# AI-Assistant\n\nTwo programs live here, each in its own folder with its own versions and releases:\n\n" +
            "".join(f"- **{d}/**: releases tagged `{t}<version>`, download `{z}-<version>.zip`\n" for t, (d, z) in APPI.ALL.items()))
    if not os.path.exists(readme) or open(readme, encoding="utf-8").read() != text:
        with open(readme, "w", encoding="utf-8") as f: f.write(text)
        changed += 1
    return changed

def _sync(src, repo_top):
    """make this program's folder in the repo exactly this copy's app files (keeps .git; never copies private files). Returns counts."""
    repo = os.path.join(repo_top, APPI.REPO_DIR); os.makedirs(repo, exist_ok=True)
    keep = {r for r in updater.tracked(src) if not r.startswith(".github/")}
    have = set(updater.tracked(repo))
    removed = 0
    for rel in sorted(have - keep):
        os.remove(os.path.join(repo, rel)); removed += 1
    for d, dirs, files in os.walk(repo, topdown=False):                  # empty folders left behind (e.g. the old Scarlett/)
        if ".git" in d.split(os.sep): continue
        if d != repo and not os.listdir(d): os.rmdir(d)
    changed = 0
    for rel in sorted(keep):
        a, b = os.path.join(src, rel), os.path.join(repo, rel)
        if os.path.exists(b) and updater.sha(a) == updater.sha(b): continue
        os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copy2(a, b); changed += 1
    return changed, removed, len(keep)

def plan(src=None):
    src = src or C.APP
    version = updater.current_version(src)
    return {"version": version, "tag": f"{APPI.TAG}{version}", "repo": repo_folder(), "remote": remote_url(),
            "exists": os.path.isdir(os.path.join(repo_folder(), ".git")), "notes": release_notes(version, src)}

def publish(src=None, say=None):
    """the whole job; returns a plain-English report"""
    say = say or (lambda t: None); src = src or C.APP
    p = plan(src); tag = p["tag"]
    say("getting your GitHub copy ready…")
    repo = ensure_clone()
    git(["fetch", "origin", "--tags", "--prune", "--prune-tags"], cwd=repo, auth=True)
    branch = (git(["rev-parse", "--abbrev-ref", "origin/HEAD"], cwd=repo, check=False).strip().split("/")[-1]
              or git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=repo).strip() or "main")
    if branch == "HEAD": branch = "main"
    # This folder is only a copy for publishing (the real files are Scarlett's own folder), so it's brought exactly up to
    # GitHub's latest first. A copy that had fallen behind, or kept a half-finished publish, is why GitHub refused before.
    git(["checkout", "-q", "-B", branch, f"origin/{branch}"], cwd=repo)
    git(["reset", "-q", "--hard", f"origin/{branch}"], cwd=repo); git(["clean", "-q", "-fd"], cwd=repo)
    tags = set(git(["tag", "--list"], cwd=repo).split())
    if tag in tags:
        at = git(["rev-list", "-n", "1", tag], cwd=repo).strip()
        on_main = git(["merge-base", "--is-ancestor", at, f"origin/{branch}"], cwd=repo, check=False, rc=True) == 0
        if on_main:
            raise PublishError(f"Version {p['version']} is already on GitHub. Put a new number in VERSION (and a CHANGELOG.md section) to publish again.")
        say(f"removing a half-finished {tag} left on GitHub by an earlier try…")              # a tag whose code never arrived
        git(["push", "origin", f":refs/tags/{tag}"], cwd=repo, auth=True); git(["tag", "-d", tag], cwd=repo, check=False)
    say("copying my files…")
    removed = _legacy_cleanup(repo)
    changed, gone, total = _sync(src, repo); removed += gone
    changed += _shared(src, repo)
    git(["add", "-A"], cwd=repo)
    if git(["status", "--porcelain"], cwd=repo).strip():
        msg = f"{APPI.NAME} {p['version']}" + (f"\n\n{p['notes']}" if p["notes"] else "")
        git(_identity(repo) + ["commit", "-q", "-m", msg], cwd=repo)
    git(_identity(repo) + ["tag", "-a", tag, "-m", f"{APPI.NAME} {p['version']}"], cwd=repo)
    say("uploading to GitHub (a sign-in window may pop up)…")
    try:
        git(["push", "--atomic", "origin", f"HEAD:{branch}", tag], cwd=repo, auth=True, timeout=600)     # all or nothing
    except PublishError as e:
        git(["tag", "-d", tag], cwd=repo, check=False)                     # so the next try can make it again
        hint = ("Git couldn't sign in to GitHub. Run publish.bat (or try again) and complete the GitHub sign-in window, "
                "or put GITHUB_TOKEN=... in config/.env." if re.search(r"auth|credential|403|401|terminal prompts", str(e), re.I) else "")
        raise PublishError(f"{e}\n{hint}".strip()) from None
    log.info("published %s to %s", tag, p["remote"])
    return (f"Published {APPI.NAME} {p['version']} to github.com/{C.get('updates.repo')} (folder {APPI.REPO_DIR}): {changed} files updated, {removed} removed "
            f"({total} in all). GitHub is now testing it and building the {tag} release; that takes a few minutes. "
            "Ask me to check GitHub to see when it's ready.")

def _api(path):
    req = urllib.request.Request(f"https://api.github.com/repos/{C.get('updates.repo')}{path}",
                                 headers={"User-Agent": "Scarlett", "Accept": "application/vnd.github+json",
                                          **({"Authorization": f"Bearer {C.env('GITHUB_TOKEN')}"} if C.env("GITHUB_TOKEN") else {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        return None if e.code == 404 else {"_error": e.code}
    except (urllib.error.URLError, OSError): return {"_error": "offline"}

def status():
    """what's on GitHub right now, in words"""
    repo = C.get("updates.repo"); lines = [f"github.com/{repo}:"]
    commits = _api("/commits?per_page=1")
    if isinstance(commits, list) and commits:
        c = commits[0]; lines.append(f"- latest change: {c['commit']['message'].splitlines()[0]} ({c['commit']['author']['date'][:10]})")
    elif isinstance(commits, dict) and commits.get("_error"): return f"I couldn't reach GitHub ({commits['_error']})."
    rels = _api("/releases?per_page=50")
    try: rel = updater.latest_release(rels) if isinstance(rels, list) else None
    except updater.UpdateError: rel = None
    if rel:
        assets = ", ".join(a["name"] for a in rel.get("assets", [])) or "no download attached yet"
        lines.append(f"- newest release: {rel.get('tag_name')} ({assets})")
    else: lines.append("- no release published yet")
    runs = _api("/actions/runs?per_page=4")
    for r in (runs or {}).get("workflow_runs", [])[:4] if isinstance(runs, dict) else []:
        state = r["conclusion"] or r["status"]
        lines.append(f"- {r['name']} on {r['head_branch']}: {state.replace('_', ' ')}")
    if isinstance(runs, dict) and not runs.get("workflow_runs") and not runs.get("_error"):
        lines.append("- no automatic test runs yet")
    return "\n".join(lines)
