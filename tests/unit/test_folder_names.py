"""Clean folder names (only the subfolders' names change), and asking to use a folder she isn't allowed in yet."""
import os
import pytest
import config as C, router
from tools import folder_names as F, media as M, organize as O

router.load_all()

@pytest.mark.parametrize("raw,want", [
    ("the_simpsons_(1989-2024)_[Complete.Series].1080p-GRP", "The Simpsons"), ("Tom.and.Jerry.1940-1958.DVDRip.XviD", "Tom and Jerry"),
    ("SpongeBob SquarePants [Complete Series]", "SpongeBob SquarePants"), ("avatar the last airbender 2005-2008 1080p", "Avatar The Last Airbender"),
    ("Looney Tunes Golden Collection", "Looney Tunes Golden Collection"), ("Rugrats - The Complete Series", "Rugrats"),
    ("Recess.S01-S06.DVDRip", "Recess"), ("The.Complete.Collection.Of.Garfield", "Garfield"), ("hey arnold! 1996", "Hey Arnold!"),
    ("Teenage_Mutant_Ninja_Turtles_1987_Season_1-10", "Teenage Mutant Ninja Turtles"), ("DuckTales (2017) S01-S03 WEB-DL x264", "DuckTales")])
def test_clean_name(raw, want): assert F.clean_name(raw) == want

def test_rename_only_the_folders_and_undo(isolated, monkeypatch):
    root = isolated / "Videos" / "Cartoons"
    for n in ("the_simpsons_(1989)", "Recess.S01-S06.DVDRip", "Hey Arnold!", "Recess"):
        (root / n).mkdir(parents=True); (root / n / "ep1.mkv").write_text("x")
    (root / "loose file 1999.txt").write_text("not a folder")
    monkeypatch.setattr(M, "show_info", lambda name, year=None: {"name": "The Simpsons"} if "simpsons" in name.lower() else None)
    from tools import lookup as L; monkeypatch.setattr(L, "series", lambda t: None); monkeypatch.setattr(L, "film", lambda t, y=None: None)
    asked = []
    out = router.run("clean_folder_names", {"folder": str(root)}, confirm=lambda q: asked.append(q) or True)
    assert "the_simpsons_(1989)  ->  The Simpsons" in asked[-1] and "already there: skipped" in asked[-1]
    names = sorted(os.listdir(root))
    assert names == ["Hey Arnold!", "Recess", "Recess.S01-S06.DVDRip", "The Simpsons", "loose file 1999.txt"]   # files untouched; clash skipped
    assert os.path.exists(root / "The Simpsons" / "ep1.mkv") and "Renamed 1 folder" in out
    O.undo_last_organize(); assert "the_simpsons_(1989)" in os.listdir(root)

def test_asks_to_use_a_folder_outside_the_allowed_ones(isolated, tmp_path):
    other = tmp_path / "F drive" / "Cartoons"; (other / "the_powerpuff_girls_1998").mkdir(parents=True)
    C.set("tools.allowed_folders", [str(isolated / "Videos")])
    assert "Settings > Folders" in router.run("list_folder", {"folder": str(other)}, confirm=lambda q: False)
    asked = []
    out = router.run("list_folder", {"folder": str(other)}, confirm=lambda q: asked.append(q) or True)
    assert "not allowed to use" in asked[0] and str(other) in C.get("tools.allowed_folders") and "the_powerpuff_girls_1998" in out

def test_never_system_folders():
    assert router._folder_for(r"C:\Windows\System32") is None and router._folder_for(r"C:\Program Files\App") is None
