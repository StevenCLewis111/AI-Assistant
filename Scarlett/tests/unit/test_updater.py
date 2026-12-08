"""Updating from a GitHub release: keeps settings and your own edits, backs up, self-tests, rolls back."""
import os, sys, io, json, shutil, zipfile, threading, http.server
import pytest
import config as C, updater

APP = C.APP

def copy_app(dst):
    shutil.copytree(APP, dst, ignore=shutil.ignore_patterns("logs", "backups", "__pycache__", ".pytest_cache", ".venv", "settings.json",
                                                             ".env", "theme.json", updater.MANIFEST, "*.new"))
    return str(dst)

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f: f.write(text)

def read(path):
    with open(path, encoding="utf-8") as f: return f.read()

def zip_dir(folder, top="StevenCLewis111-AI-Assistant-1a2b3c"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for d, _, files in os.walk(folder):
            for n in files:
                full = os.path.join(d, n); z.write(full, top + "/" + os.path.relpath(full, folder).replace(os.sep, "/"))
    return buf.getvalue()

@pytest.fixture
def world(tmp_path, monkeypatch):
    """an installed Scarlett 9.0.0 (with your settings and edits) and a GitHub with release 9.1.0"""
    inst = copy_app(tmp_path / "installed")
    write(os.path.join(inst, "docs", "old.txt"), "a file 9.1.0 drops")
    write(os.path.join(inst, "VERSION"), "9.0.0\n")                          # test versions, whatever the real one is
    updater.write_manifest(inst)                                            # "as installed"
    write(os.path.join(inst, "config", "settings.json"), '{"user_name": "Steve"}')
    write(os.path.join(inst, "config", ".env"), "TMDB_API_KEY=secret\n")
    write(os.path.join(inst, "config", "persona.md"), read(os.path.join(inst, "config", "persona.md")) + "\nAlways call me boss.\n")
    write(os.path.join(inst, "scripts", "mine.py"), "print('my script')")
    os.makedirs(os.path.join(inst, "logs")); write(os.path.join(inst, "logs", "history.db"), "history")

    rel = copy_app(tmp_path / "release")
    write(os.path.join(rel, "VERSION"), "9.1.0\n")
    write(os.path.join(rel, "core", "brain.py"), read(os.path.join(rel, "core", "brain.py")) + "\n# 9.1.0 change\n")
    write(os.path.join(rel, "tools", "new_skill.py"), "from router import tool\n@tool('say_hello', 'Say hello.')\ndef say_hello(): return 'hello'\n")
    write(os.path.join(rel, "config", "persona.md"), read(os.path.join(rel, "config", "persona.md")) + "\nNew 9.1.0 rule.\n")
    write(os.path.join(rel, "scripts", "mine.py"), "print('an example that happens to share your name')")
    zipped = zip_dir(rel)

    class GitHub(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            if self.path.startswith("/repos/StevenCLewis111/AI-Assistant/releases?"):
                import app_info
                other = "scarlett-v" if app_info.TAG != "scarlett-v" else "organizer-v"     # the other program in the same repo
                url = f"http://127.0.0.1:{self.server.server_address[1]}/zip"
                body = json.dumps([
                    {"tag_name": other + "99.0.0", "name": "the other program", "body": "not ours", "assets": [], "zipball_url": url + "/wrong"},
                    {"tag_name": app_info.TAG + "9.1.0", "name": "9.1.0", "body": "- Voice on the PC\n- Faster replies",
                     "html_url": "https://github.com/x", "published_at": "2026-12-10T00:00:00Z", "assets": [], "zipball_url": url},
                    {"tag_name": app_info.TAG + "9.0.5", "name": "older", "body": "", "assets": [], "zipball_url": url + "/wrong"}]).encode()
            elif self.path == "/zip": body = World.zip
            else: self.send_response(404); self.end_headers(); return
            self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    class World: zip = zipped
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), GitHub); threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(updater, "API", f"http://127.0.0.1:{s.server_address[1]}")
    World.inst = inst; World.rel = rel
    yield World
    s.shutdown()

ok = lambda root: (True, "SELFTEST OK")

def test_check_sees_the_new_version(world):
    info = updater.check(world.inst)
    assert info["newer"] and info["current"] == "9.0.0" and info["latest"] == "9.1.0" and "Voice on the PC" in info["notes"]

def test_update_keeps_settings_and_your_edits(world):
    inst = world.inst
    msg = updater.install(root=inst, test=ok)
    assert "Updated from 9.0.0 to 9.1.0" in msg and "config/persona.md" in msg
    assert updater.current_version(inst) == "9.1.0"
    assert read(os.path.join(inst, "core", "brain.py")).endswith("# 9.1.0 change\n")
    assert os.path.exists(os.path.join(inst, "tools", "new_skill.py"))
    assert not os.path.exists(os.path.join(inst, "docs", "old.txt"))                          # dropped by 9.1.0
    assert "Always call me boss." in read(os.path.join(inst, "config", "persona.md"))           # your edit kept
    assert "New 9.1.0 rule." in read(os.path.join(inst, "config", "persona.md.new"))            # theirs next to it
    assert read(os.path.join(inst, "scripts", "mine.py")) == "print('my script')"              # your script kept
    assert read(os.path.join(inst, "config", "settings.json")) == '{"user_name": "Steve"}'
    assert read(os.path.join(inst, "config", ".env")) == "TMDB_API_KEY=secret\n"
    assert read(os.path.join(inst, "logs", "history.db")) == "history"
    assert updater.install(root=inst, test=ok).startswith("Already up to date")

def test_undo_update_puts_the_old_version_back(world):
    inst = world.inst; before = read(os.path.join(inst, "core", "brain.py"))
    updater.install(root=inst, test=ok)
    rep = updater.rollback(inst)
    assert rep["from"] == "9.0.0" and updater.current_version(inst) == "9.0.0"
    assert read(os.path.join(inst, "core", "brain.py")) == before
    assert not os.path.exists(os.path.join(inst, "tools", "new_skill.py")) and os.path.exists(os.path.join(inst, "docs", "old.txt"))
    assert not os.path.exists(os.path.join(inst, "config", "persona.md.new"))
    assert "Always call me boss." in read(os.path.join(inst, "config", "persona.md"))
    with pytest.raises(updater.UpdateError): updater.rollback(inst)

def test_failed_self_test_rolls_back_by_itself(world):
    inst = world.inst
    msg = updater.install(root=inst, test=lambda root: (False, "SELFTEST FAILED: brain: boom"))
    assert "didn't pass its self-test" in msg and updater.current_version(inst) == "9.0.0"
    assert not os.path.exists(os.path.join(inst, "tools", "new_skill.py"))

def test_the_real_self_test_passes_on_the_new_version(world):
    inst = world.inst
    updater.install(root=inst, test=lambda root: (True, ""))
    passed, out = updater.self_test(inst)
    assert passed, out
    assert "SELFTEST OK" in out

def test_a_broken_release_is_caught_by_the_real_self_test(world):
    write(os.path.join(world.rel, "tools", "new_skill.py"), "this is not python (")
    world.zip = zip_dir(world.rel)
    msg = updater.install(root=world.inst)                                  # the real self-test
    assert "didn't pass its self-test" in msg and updater.current_version(world.inst) == "9.0.0"

def test_unsafe_downloads_are_refused(world):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z: z.writestr("../../evil.py", "x")
    world.zip = buf.getvalue()
    with pytest.raises(updater.UpdateError, match="unsafe"): updater.install(root=world.inst, test=ok)
    assert updater.current_version(world.inst) == "9.0.0"

def test_versions():
    assert updater.newer("0.10.0", "0.9.9") and updater.newer("v1.0", "0.99.0") and not updater.newer("9.0.0", "9.0.0")

# ---------------------------------------------------------------- updating from a zip you downloaded yourself
def test_update_from_a_zip_on_this_pc(world, tmp_path, monkeypatch):
    inst = world.inst
    dl = tmp_path / "Downloads"; dl.mkdir()
    (dl / "Scarlett-9.1.0.zip").write_bytes(world.zip); (dl / "Scarlett-8.0.0.zip").write_bytes(world.zip.replace(b"9.1.0", b"8.0.0"))
    (dl / "holiday.zip").write_bytes(b"not a zip")
    monkeypatch.setattr(updater, "zip_places", lambda: [str(dl)])
    found = updater.find_zip(inst)
    assert found == (str(dl / "Scarlett-9.1.0.zip"), "9.1.0")
    msg = updater.install_zip(None, root=inst, test=ok)                              # no path: the newest one in Downloads
    assert "Updated from 9.0.0 to 9.1.0" in msg and updater.current_version(inst) == "9.1.0"
    assert read(os.path.join(inst, "config", "settings.json")) == '{"user_name": "Steve"}'           # settings kept
    assert "Always call me boss." in read(os.path.join(inst, "config", "persona.md"))                # your edit kept
    assert "already on 9.1.0" in updater.install_zip(str(dl / "Scarlett-9.1.0.zip"), root=inst, test=ok)
    assert updater.find_zip(inst) is None
    updater.rollback(inst); assert updater.current_version(inst) == "9.0.0"                          # and undo works the same

def test_a_zip_that_isnt_scarlett_is_refused(world, tmp_path):
    bad = tmp_path / "Scarlett-9.9.9.zip"
    with zipfile.ZipFile(bad, "w") as z: z.writestr("readme.txt", "hi")
    with pytest.raises(updater.UpdateError): updater.install_zip(str(bad), root=world.inst, test=ok)
    with pytest.raises(updater.UpdateError): updater.install_zip(str(tmp_path / "missing.zip"), root=world.inst, test=ok)

def test_a_zip_that_fails_its_self_test_is_rolled_back(world, tmp_path):
    z = tmp_path / "Scarlett-9.1.0.zip"; z.write_bytes(world.zip)
    msg = updater.install_zip(str(z), root=world.inst, test=lambda root: (False, "boom"))
    assert "put 9.0.0 back" in msg and updater.current_version(world.inst) == "9.0.0"

# ---------------------------------------------------------------- what broke Steve's 0.12.10 update
def test_files_copied_over_by_hand_are_not_mistaken_for_your_edits(world, tmp_path):
    """the manifest was from 9.0.0, then a newer release was copied over by hand: those files are released ones, not edits"""
    inst, rel = world.inst, world.rel
    hand = os.path.join(inst, "core", "brain.py")
    write(hand, read(hand) + "\n# 9.0.5, copied over by hand\n")                       # a released version, not an edit
    known = {"core/brain.py": [updater.sha(hand)]}
    write(os.path.join(rel, updater.KNOWN), json.dumps(known))
    z = tmp_path / "Scarlett-9.1.0.zip"; z.write_bytes(zip_dir(rel))
    msg = updater.install_zip(str(z), root=inst, test=ok)
    assert "core/brain.py" not in msg.split("kept your own edits")[-1] if "kept your own edits" in msg else True
    assert "# 9.1.0 change" in read(hand)                                               # it was updated
    assert "New 9.1.0 rule." not in read(os.path.join(inst, "config", "persona.md"))    # a real edit is still kept
    assert updater.current_version(inst) == "9.1.0"                                     # VERSION is always replaced

def test_a_hand_copied_version_is_recorded_again(world):
    inst = world.inst
    write(os.path.join(inst, "VERSION"), "9.0.7\n")                                     # copied over by hand
    m = updater.ensure_manifest(inst)
    assert m["version"] == "9.0.7" and updater.load_manifest(inst)["version"] == "9.0.7"

def test_selftest_catches_a_missing_page(tmp_path):
    import shutil, main
    app = tmp_path / "app"; shutil.copytree(C.APP, app, ignore=shutil.ignore_patterns("__pycache__", ".venv", "logs", "tests"))
    assert main.missing_imports(str(app)) == []
    with open(app / "ui" / "chat_window.py", "a", encoding="utf-8") as f: f.write("\ndef _old_tab():\n    from tidy_page import build\n")
    assert main.missing_imports(str(app)) == ["ui/chat_window.py needs tidy_page.py"]
