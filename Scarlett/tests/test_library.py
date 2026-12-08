"""0.12.34: the Library: every movie, show and album, looked up once, with your fixes winning"""
import os, sys, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "tools")]
from tools import library as LB, lookup as L


def _lib(home, files):
    for f in files:
        p = home / "lib" / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b"x")
    return str(home / "lib")


def test_scan_finds_movies_shows_and_skips_samples_and_ads(isolated):
    root = _lib(isolated, ["Movies/Shrek (2001)/Shrek.2001.DVDrip.mkv", "Movies/Shrek (2001)/Shrek-sample.mkv",
                           "TV Shows/The Simpsons/Season 1/The.Simpsons.S01E01.mkv", "TV Shows/The Simpsons/Season 1/The.Simpsons.S01E02.mkv",
                           "Commercials/Coke 1985.mp4", "Movies/Mystery.Home.Video.mkv"])
    assert LB.scan([root])["items"] == 3
    kinds = sorted((r["kind"], r["title"], len(r["files"])) for r in LB.items())
    assert kinds == [("movie", "Mystery Home Video", 1), ("movie", "Shrek", 1), ("show", "The Simpsons", 2)]


def test_lookup_fills_it_in_and_your_fix_wins(isolated, monkeypatch):
    root = _lib(isolated, ["Movies/Shrek (2001)/Shrek.2001.mkv"])
    LB.scan([root]); it = LB.items("movie")[0]
    monkeypatch.setattr(L, "film_details", lambda t, y=None, **k: {"qid": "Q1", "name": "Shrek", "year": 2001, "rating": "PG",
                                                                    "genres": ["Animation"], "runtime": 90, "cover_url": None})
    LB.gather()
    got = LB.get(it["id"]); assert got["status"] == "found" and got["view"]["rating"] == "PG" and got["view"]["runtime"] == 90
    told = []
    from tools import cartoons
    monkeypatch.setattr(cartoons, "set_movie_rating", lambda title, kind: told.append((title, kind)))
    LB.fix(it["id"], rating="PG-13")
    assert LB.get(it["id"])["view"]["rating"] == "PG-13" and told == [("Shrek", "adult")]     # the cartoon sort hears it too
    LB.look_up(it["id"])                                                                     # looked up again: your fix stays
    assert LB.get(it["id"])["view"]["rating"] == "PG-13"


def test_not_found_is_listed_and_search_again_uses_your_name(isolated, monkeypatch):
    root = _lib(isolated, ["Movies/The.Lion.Kng.mkv"])
    LB.scan([root]); it = LB.items("movie")[0]
    asked = []
    def details(t, y=None, **k):
        asked.append((t, y)); return {"qid": "Q2", "name": "The Lion King", "year": 1994} if "King" in t else None
    monkeypatch.setattr(L, "film_details", details)
    LB.gather(); assert LB.get(it["id"])["status"] == "unknown"
    LB.search_again(it["id"], "The Lion King", 1994)
    assert LB.get(it["id"])["view"]["name"] == "The Lion King" and asked[-1] == ("The Lion King", 1994)


def test_ask_her_about_the_library(isolated, monkeypatch):
    root = _lib(isolated, ["Movies/Shrek (2001)/Shrek.2001.mkv", "Movies/Alien (1979)/Alien.1979.mkv"])
    LB.scan([root])
    for it in LB.items("movie"):
        LB.fix(it["id"], rating="PG" if it["title"] == "Shrek" else "R")
    out = LB.search_library(rating="PG")
    assert "Shrek" in out and "Alien" not in out


def test_emulator_rules():
    from tools import retro_tv as R
    assert R.episode_name("The Simpsons", 1, [2], "Bart the Genius") == "The Simpsons S01E02 - Bart the Genius"
    assert R.season_folder("The Simpsons", 1) == "The Simpsons Season 1"
    assert R.numbered(1, "Iron Man (2008)") == "01. Iron Man (2008)"
    assert R.season_movie_name("Pokemon", 1, 1) == "Pokemon S01M01"
    assert R.needs_converting("x.vob") and R.needs_converting("x.opus") and not R.needs_converting("x.avi") and not R.needs_converting("x.flac")
    assert R.clashes(["/a/Show S01E01.avi", "/a/Show S01E01.mp4", "/a/Show S01E02.mp4"]) == [["/a/Show S01E01.avi", "/a/Show S01E01.mp4"]]


def test_covers_go_beside_each_video_with_its_name(isolated, monkeypatch):
    import config as C
    root = _lib(isolated, ["Movies/Shrek (2001)/Shrek (2001).mkv"])
    LB.scan([root]); it = LB.items("movie")[0]
    from PIL import Image
    import io
    buf = io.BytesIO(); Image.new("RGB", (40, 60), "green").save(buf, "JPEG")
    monkeypatch.setattr(L, "film_details", lambda t, y=None, **k: {"qid": "Q1", "name": "Shrek", "year": 2001, "cover_url": "http://x/poster.jpg"})
    monkeypatch.setattr(L, "fetch_bytes", lambda url, **k: buf.getvalue())
    LB.look_up(it["id"]); assert not (isolated / "lib/Movies/Shrek (2001)/Shrek (2001).jpg").exists()     # off by default
    C.set("library.grab_covers", True); LB.look_up(it["id"])
    assert (isolated / "lib/Movies/Shrek (2001)/Shrek (2001).jpg").exists()


def test_a_video_takes_its_own_files_along(tmp_path):
    import router
    d = tmp_path / "Animation"; d.mkdir()
    for n in ("Up.2009.mkv", "Up.2009.en.srt", "Up.2009.jpg", "Up.2009.nfo", "poster.jpg"): (d / n).write_bytes(b"x")
    lst = [(str(d / "Up.2009.mkv"), str(tmp_path / "Family" / "Up (2009).mkv"))]
    rv = router.review_pairs(lst, root=str(tmp_path))
    rv.commit()
    got = sorted(os.path.basename(b) for _, b in lst)
    assert got == ["Up (2009).en.srt", "Up (2009).jpg", "Up (2009).mkv", "Up (2009).nfo"]     # poster.jpg isn't its own: stays


def test_odd_disc_tags_dont_stop_the_scan():
    assert LB._num("Bonus CD", 1) == 1 and LB._num("2/3", 1) == 2 and LB._num(None, 0) == 0
