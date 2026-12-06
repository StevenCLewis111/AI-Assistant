"""Publishing to GitHub, against a local stand-in for GitHub (a bare git repo): files at the top, private files left out."""
import os, shutil, subprocess
import pytest
import config as C, updater, publisher

pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="needs git")

def sh(*args, cwd=None):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout

@pytest.fixture
def github(tmp_path, monkeypatch):
    """a 'GitHub' that has only the first upload (everything inside Scarlett/), like the real repo had"""
    remote = tmp_path / "remote.git"; sh("init", "-q", "--bare", "-b", "main", str(remote))
    seed = tmp_path / "seed"; sh("clone", "-q", str(remote), str(seed))
    os.makedirs(seed / "Scarlett"); (seed / "Scarlett" / "main.py").write_text("old"); (seed / "README.md").write_text("old readme")
    sh("add", "-A", cwd=seed); sh("commit", "-q", "-m", "f", cwd=seed); sh("push", "-q", "origin", "main", cwd=seed)
    app = tmp_path / "Scarlett"
    shutil.copytree(C.APP, app, ignore=shutil.ignore_patterns("logs", "backups", "__pycache__", ".pytest_cache", ".venv", ".git"))
    (app / "config" / "settings.json").write_text('{"secret": true}'); (app / "config" / ".env").write_text("TMDB_API_KEY=secret")
    (app / "VERSION").write_text("7.0.0\n")
    C.set("github.folder", str(tmp_path / "clone")); C.set("github.remote", str(remote))
    return remote, app, tmp_path

def files_on(remote, ref="main"):
    return set(sh("--git-dir", str(remote), "ls-tree", "-r", "--name-only", ref).split())

def test_publish_puts_files_at_the_top_and_keeps_secrets_out(github):
    remote, app, tmp = github
    msg = publisher.publish(src=str(app))
    assert "Published Scarlett 7.0.0" in msg
    on = files_on(remote)
    assert {"main.py", "VERSION", ".github/workflows/release.yml", "phone/avatar.js", "core/publisher.py"} <= on
    assert not any(f.startswith("Scarlett/") for f in on)                                   # the old folder is gone
    assert "config/settings.json" not in on and "config/.env" not in on and not any(f.startswith("logs/") for f in on)
    assert "v7.0.0" in sh("--git-dir", str(remote), "tag", "--list")
    assert sh("--git-dir", str(remote), "show", "main:VERSION").strip() == "7.0.0"

def test_half_finished_manual_attempt_is_fine(github):
    remote, app, tmp = github
    clone = tmp / "clone"; sh("clone", "-q", str(remote), str(clone)); sh("rm", "-r", "-q", "Scarlett", cwd=clone)   # what Steve had done
    publisher.publish(src=str(app))
    assert "main.py" in files_on(remote) and not any(f.startswith("Scarlett/") for f in files_on(remote))

def test_same_version_twice_is_refused(github):
    remote, app, tmp = github
    publisher.publish(src=str(app))
    with pytest.raises(publisher.PublishError, match="already on GitHub"): publisher.publish(src=str(app))
    (app / "VERSION").write_text("7.0.1\n"); (app / "core" / "new_bit.py").write_text("x = 1\n")
    publisher.publish(src=str(app))
    assert "core/new_bit.py" in files_on(remote) and "v7.0.1" in sh("--git-dir", str(remote), "tag", "--list")

def test_a_failed_push_leaves_no_tag_behind(github, monkeypatch):
    remote, app, tmp = github
    publisher.ensure_clone(); C.set("github.remote", str(tmp / "nowhere.git"))
    sh("remote", "set-url", "origin", str(tmp / "nowhere.git"), cwd=tmp / "clone")
    with pytest.raises(publisher.PublishError): publisher.publish(src=str(app))
    assert "v7.0.0" not in sh("tag", "--list", cwd=tmp / "clone")

def test_release_notes_come_from_the_changelog():
    v = updater.current_version()
    assert publisher.release_notes(v)                        # the current version has a CHANGELOG section

def test_a_copy_that_fell_behind_still_publishes(github):
    """what happened on Steve's PC: his copy was behind GitHub and had a leftover commit, so GitHub refused the code"""
    remote, app, tmp = github
    clone = tmp / "clone"; sh("clone", "-q", str(remote), str(clone))
    (clone / "leftover.txt").write_text("old attempt"); sh("add", "-A", cwd=clone); sh("commit", "-q", "-m", "old local publish", cwd=clone)
    other = tmp / "other"; sh("clone", "-q", str(remote), str(other))                     # meanwhile GitHub moved on
    (other / "NEWS.md").write_text("x"); sh("add", "-A", cwd=other); sh("commit", "-q", "-m", "on github", cwd=other); sh("push", "-q", "origin", "main", cwd=other)
    (clone / "junk.tmp").write_text("not committed")
    assert "Published Scarlett 7.0.0" in publisher.publish(src=str(app))
    assert sh("--git-dir", str(remote), "show", "main:VERSION").strip() == "7.0.0" and "leftover.txt" not in files_on(remote)

def test_a_half_finished_tag_on_github_is_replaced(github):
    """the v0.8.0 case: the tag reached GitHub but the code didn't"""
    remote, app, tmp = github
    stray = tmp / "stray"; sh("clone", "-q", str(remote), str(stray))
    (stray / "x.txt").write_text("x"); sh("add", "-A", cwd=stray); sh("commit", "-q", "-m", "never reached main", cwd=stray)
    sh("tag", "-a", "v7.0.0", "-m", "stray", cwd=stray); sh("push", "-q", "origin", "v7.0.0", cwd=stray)
    assert "Published Scarlett 7.0.0" in publisher.publish(src=str(app))
    tagged = sh("--git-dir", str(remote), "rev-list", "-n", "1", "v7.0.0").strip()
    assert tagged == sh("--git-dir", str(remote), "rev-parse", "main").strip()                  # the tag now points at the real code
