"""Skills: registration, the ask-first rule, errors as text, and file skills staying inside the allowed folders."""
import os
import router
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
    assert "said no" in router.run("zap", {"what": "a"}, confirm=lambda q: False) and ran == []
    assert "said no" in router.run("zap", {"what": "a"}, confirm=None)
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
