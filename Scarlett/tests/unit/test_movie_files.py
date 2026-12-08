"""Going into every folder and naming each movie's file after the movie (Steve: 'rename all videos inside F:\\Videos\\Movies')."""
import os
import router
from tools import movie_files as MF

router.load_all()

def make(p, size=1000):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f: f.write(b"v" * size)

def test_every_movie_folder_gets_its_file_named_after_it(isolated):
    m = isolated / "Downloads" / "Movies"
    make(m / "The Matrix" / "the.matrix.1999.1080p.BluRay-GRP.mkv", 100000)
    make(m / "The Matrix" / "the.matrix.1999.1080p.BluRay-GRP.en.srt", 10)
    make(m / "The Matrix" / "sample-the.matrix.mkv", 500)
    make(m / "Alien (1979)" / "Alien.1979.Directors.Cut.720p.mp4", 100000)
    make(m / "Alien (1979)" / "English.srt", 10)
    make(m / "Kill Bill" / "kb.cd1.avi", 100000); make(m / "Kill Bill" / "kb.cd2.avi", 90000)
    make(m / "Disney Collection" / "Aladdin.1992.DVDRip.avi", 100000); make(m / "Disney Collection" / "Mulan_1998.avi", 100000)
    make(m / "Star Wars" / "A New Hope" / "star.wars.1977.mkv", 100000)                       # a folder inside a folder
    make(m / "Up.2009.1080p.mkv", 100000)                                                   # loose in the top folder
    make(m / "Some Show" / "Some Show Season 1" / "Some Show S01E01.mkv", 100000)           # TV: not this skill's job
    make(m / "The Matrix" / "Extras" / "making of.mkv", 50000)
    asked = []
    out = router.run("name_movie_files", {"folder": str(m)}, confirm=lambda q: asked.append(q) or True)
    assert "Done: renamed 8 movie file(s) and 2 subtitle file(s)" in out, out
    assert sorted(os.listdir(m / "The Matrix")) == ["Extras", "The Matrix.en.srt", "The Matrix.mkv", "sample-the.matrix.mkv"]
    assert sorted(os.listdir(m / "Alien (1979)")) == ["Alien.en.srt", "Alien.mp4"]
    assert sorted(os.listdir(m / "Kill Bill")) == ["Kill Bill - Part 1.avi", "Kill Bill - Part 2.avi"]
    assert sorted(os.listdir(m / "Disney Collection")) == ["Aladdin (1992).avi", "Mulan (1998).avi"]   # remakes share the names: years kept
    assert os.listdir(m / "Star Wars" / "A New Hope") == ["A New Hope.mkv"]
    assert "Up.mkv" in os.listdir(m)
    assert os.listdir(m / "Some Show" / "Some Show Season 1") == ["Some Show S01E01.mkv"]
    assert os.listdir(m / "The Matrix" / "Extras") == ["making of.mkv"]
    assert "1 sample/trailer/extra" in asked[0] and "1 TV season folder" in asked[0] and "several films" in asked[0]
    router.run("undo_last_organize", {})
    assert "the.matrix.1999.1080p.BluRay-GRP.mkv" in os.listdir(m / "The Matrix") and "kb.cd1.avi" in os.listdir(m / "Kill Bill")

def test_already_named_says_so(isolated):
    m = isolated / "Downloads" / "Movies"; make(m / "Heat" / "Heat.mkv")
    assert "already named" in router.run("name_movie_files", {"folder": str(m)}, confirm=lambda q: True)

def test_she_is_offered_it_for_steves_words():
    for ask in ("rename all videos inside F:\\Videos\\Movies\\ look in that folder and all folders inside of it",
                "go back to that folder, then look inside each folder inside that folder and rename all video files to just their movie name"):
        assert "name_movie_files" in [s["function"]["name"] for s in router.pick(ask)], ask
