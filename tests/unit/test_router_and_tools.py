"""Skills: registration, the ask-first rule, errors as text, and file skills staying inside the allowed folders."""
import os
import pytest
import config as C, router
from tools import safe_paths, files, scripts

router.load_all()

def test_every_skill_has_a_valid_schema():
    assert {"open_app", "open_website", "list_folder", "find_files", "read_text_file", "get_time", "system_status", "run_script"} <= set(router.TOOLS)
    for s in router.schemas():
        fn = s["function"]; assert fn["description"] and fn["parameters"]["type"] == "object"
        assert set(fn["parameters"]["required"]) <= set(fn["parameters"]["properties"])

def test_optional_parameters_are_not_required():
    req = router.TOOLS["find_files"]["schema"]["required"]
    assert req == ["pattern"]

def test_dangerous_skill_needs_a_yes(monkeypatch):
    ran = []
    @router.tool("zap", "test only", {"what": "x"}, dangerous=True)
    def zap(what): ran.append(what); return "zapped"
    assert "pressed No" in router.run("zap", {"what": "a"}, confirm=lambda q: False) and ran == []
    assert "no way to ask" in router.run("zap", {"what": "a"}, confirm=None)
    assert "Nobody answered" in router.run("zap", {"what": "a"}, confirm=lambda q: None) and ran == []
    assert router.run("zap", {"what": "b"}, confirm=lambda q: True) == "zapped" and ran == ["b"]
    router.TOOLS.pop("zap")

def test_errors_come_back_as_text():
    @router.tool("boom", "test only")
    def boom(): raise ValueError("kaput")
    assert router.run("boom", {}).startswith("Error: boom failed: kaput")
    assert router.run("nope", {}).startswith("Error: there's no skill")
    assert "wrong arguments" in router.run("get_time", {"surprise": 1})
    assert "valid JSON" in router.run("get_time", {"_raw": "{"})
    router.TOOLS.pop("boom")

def test_paths_inside_allowed_folders(isolated):
    docs = isolated / "Documents"
    assert safe_paths.resolve(str(docs / "a.txt")) == os.path.realpath(docs / "a.txt")
    for bad in (str(isolated), str(docs / ".." / ".." / "secret.txt"), "/etc/passwd", str(isolated / "Documents-evil")):
        try: safe_paths.resolve(bad); assert False, bad
        except safe_paths.NotAllowed: pass

def test_file_skills(isolated):
    d = isolated / "Documents"; (d / "notes.md").write_text("hello notes"); (d / "sub").mkdir(); (d / "sub" / "bill.pdf").write_text("x")
    assert "notes.md" in files.list_folder(str(d))
    assert files.find_files("*.pdf", str(d)).endswith("bill.pdf")
    assert files.read_text_file(str(d / "notes.md")) == "hello notes"
    assert "outside the folders" in files.read_text_file("/etc/hostname")

def test_scripts_folder_lists_the_example():
    assert "hello" in scripts.available()

def test_everything_is_the_default_except_system_folders(isolated, tmp_path):
    from tools.safe_paths import resolve, NotAllowed, system_folder
    C.set("tools.access", "everything")
    other = tmp_path / "F drive" / "Cartoons"; other.mkdir(parents=True)
    assert resolve(str(other)) == os.path.realpath(str(other))                     # any drive, nothing to add
    for bad in (r"C:\Windows\System32", r"C:\Program Files\Thing", r"D:\ProgramData", r"C:\$Recycle.Bin"):
        assert system_folder(bad)
        with pytest.raises(NotAllowed): resolve(bad)
    assert not system_folder(r"F:\Videos\Family Series\Cartoons") and not system_folder(r"C:\Users\steve\Videos")
    assert "the_powerpuff" not in router.run("list_folder", {"folder": str(other)})        # no question, no refusal

def test_open_app_understands_everyday_names(monkeypatch):
    from tools import apps
    opened = []; monkeypatch.setattr(apps, "_open", opened.append)
    monkeypatch.setattr(apps, "start_menu_apps", lambda: {"steam": "S.lnk", "google chrome": "C.lnk"})
    monkeypatch.setattr(apps, "store_apps", lambda: {"spotify": "SpotifyAB.SpotifyMusic_x!Spotify"})
    for asked, want in (("my file explorer", "explorer.exe"), ("the calculator app", "calc.exe"), ("chrome", "C.lnk"),
                        ("Spotify please", "shell:AppsFolder\\SpotifyAB.SpotifyMusic_x!Spotify"), ("wifi settings", "ms-settings:network-wifi")):
        apps.open_app(asked); assert opened[-1] == want, asked
    assert "couldn't find" in apps.open_app("photoshop")

def test_notes_and_files_never_overwrite(isolated, monkeypatch):
    from tools import files
    monkeypatch.setattr(files, "NOTES", str(isolated / "Documents" / "Scarlett Notes"))
    a = router.run("save_note", {"text": "milk\neggs", "title": "Shopping: list?"}); b = router.run("save_note", {"text": "bread", "title": "Shopping: list?"})
    assert a.endswith("Shopping list.txt") and b.endswith("Shopping list (2).txt")
    f = str(isolated / "Documents" / "todo.txt")
    router.run("write_text_file", {"path": f, "text": "one"}); router.run("write_text_file", {"path": f, "text": "two", "append": "yes"})
    assert open(f).read() == "one\ntwo"
    assert router.run("write_text_file", {"path": f, "text": "new"}).endswith("todo (2).txt") and open(f).read() == "one\ntwo"

def test_find_files_takes_several_patterns(isolated):
    d = isolated / "Downloads" / "Shows" / "InuYasha"; d.mkdir(parents=True)
    for n in ("poster.jpg", "fanart.png", "ep1.nfo", "ep1.srt", "ep1.mkv"): (d / n).write_bytes(b"x")
    out = router.run("find_files", {"folder": str(isolated / "Downloads"), "pattern": "*.jpg, *.jpeg, *.png, *.nfo, srt"})
    assert out.startswith("Found 4 file(s)") and "ep1.mkv" not in out, out
