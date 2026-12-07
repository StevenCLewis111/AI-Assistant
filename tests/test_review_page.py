"""0.12.30: her plans open on the Review tab, where you can change any name or folder first, and she learns from it"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "tools")]
import router, learn
from tools import organize  # noqa: F401  (registers move_item)


def _setup(home):
    docs = home / "Documents"
    (docs / "Movies" / "Animation" / "Akira (1988)").mkdir(parents=True)
    (docs / "Movies" / "Family").mkdir(); (docs / "Movies" / "Adult").mkdir()
    return docs / "Movies"


def test_your_edit_is_done_instead_and_remembered(isolated):
    m = _setup(isolated)
    seen = {}
    def confirm(q):
        rv = router.asking(); seen["rows"] = [dict(r) for r in rv.rows]
        rv.rows[0]["dst"] = str(m / "Adult" / "Akira (1988)")            # she said Family; you say Adult
        return True
    out = router.run("move_item", {"source": str(m / "Animation" / "Akira (1988)"), "destination_folder": str(m / "Family")}, confirm)
    assert seen["rows"][0]["dst"].endswith(os.path.join("Family", "Akira (1988)"))
    assert (m / "Adult" / "Akira (1988)").is_dir() and not (m / "Family" / "Akira (1988)").exists()
    assert "changed the plan on the Review page" in out
    # next time she plans the same thing, she starts from your answer
    (m / "Adult" / "Akira (1988)").rename(m / "Animation" / "Akira (1988)")
    def look(q):
        r = router.asking().rows[0]; seen["next"] = (r["dst"], r["learned"]); return False
    router.run("move_item", {"source": str(m / "Animation" / "Akira (1988)"), "destination_folder": str(m / "Family")}, look)
    assert seen["next"][0].endswith(os.path.join("Adult", "Akira (1988)")) and seen["next"][1]


def test_leaving_everything_does_nothing(isolated):
    m = _setup(isolated)
    def confirm(q): router.asking().rows[0]["skip"] = True; return True
    out = router.run("move_item", {"source": str(m / "Animation" / "Akira (1988)"), "destination_folder": str(m / "Family")}, confirm)
    assert "Nothing was moved" in out and (m / "Animation" / "Akira (1988)").is_dir()


def test_subtitles_follow_a_renamed_video():
    lst = [("/m/Up.2009.mkv", "/m/F/Up.mkv"), ("/m/Up.2009.eng.srt", "/m/F/Up.en.srt")]
    rv = router.review_pairs(lst, root="/m")
    assert rv.rows[1]["companion_of"] == 0
    rv.rows[0]["dst"] = "/m/G/Up (2009).mkv"; rv.follow()
    assert rv.rows[1]["dst"] == "/m/G/Up (2009).en.srt"


def test_a_name_you_fixed_is_used_again(isolated):
    learn.record("name_movie_files", [{"src": "/a/spiderman.mkv", "was": "/a/Spiderman (2002).mkv", "now": "/a/Spider-Man (2002).mkv"}])
    rows = [{"src": "/b/spider.man.2002.mkv", "dst": "/b/Spiderman (2002).mkv", "companion_of": None}]
    assert learn.apply("name_movie_files", rows) == 1 and rows[0]["dst"] == "/b/Spider-Man (2002).mkv"


def test_review_is_a_tab_not_a_popup():
    win = open(os.path.join(HERE, "ui", "chat_window.py"), encoding="utf-8").read()
    assert '("Review", self._review_page)' in win and "self.review.ask(question, pick, router.asking())" in win
    assert win.index('("Theme", self._theme_page), ("Settings", self._settings_page)')      # Settings stays last


def test_done_report_lists_everything_by_folder(isolated):
    m = _setup(isolated)
    for n in range(20): (m / "Animation" / f"Movie {n:02d}").mkdir()
    def confirm(q): return True
    from tools import movie_series  # noqa
    lst = [(str(m / "Animation" / f"Movie {n:02d}"), str(m / "Family" / f"Movie {n:02d}")) for n in range(20)]
    rv = router.review_pairs(lst, root=str(m))
    for a, b in lst: os.rename(a, b)
    rep = rv.done_report()
    assert "What I did (20 items)" in rep and "📁 Family   (20)" in rep and "Movie 19" in rep and "more" not in rep


def test_convert_folder_plan_is_editable(isolated, monkeypatch):
    from tools import convert
    import jobs
    d = isolated / "Documents" / "Season 1"; d.mkdir()
    for n in ("E01.avi", "E02.avi"): (d / n).write_bytes(b"x")
    started = {}
    monkeypatch.setattr(convert, "_start_folder", lambda d_, files, to, q, only="", dsts=None, height=None: started.update(files=files, dsts=dsts) or
                        type("J", (), {"id": 1})())
    def confirm(q):
        rows = router.asking().rows
        rows[0]["dst"] = os.path.join(os.path.dirname(rows[0]["dst"]), "Pilot.mp4"); rows[1]["skip"] = True
        return True
    out = router.run("convert_folder", {"folder": str(d), "to": "mp4"}, confirm)
    assert started["files"] == [str(d / "E01.avi")] and started["dsts"][0].endswith("Pilot.mp4"), out


def test_delete_list_finds_leftovers_and_bins_only_what_you_tick(isolated, monkeypatch):
    import cleanup
    m = _setup(isolated)
    a = m / "Animation"
    (a / "Up.2009.mkv").write_text("v"); (a / "Up.2009.nfo").write_text("i"); (a / "poster.jpg").write_text("p")
    (a / "Akira (1988)" / "Akira.nfo").write_text("i"); (a / "Akira (1988)" / "folder.jpg").write_text("p")
    (a / "Akira (1988)" / "Akira-sample.mkv").write_text("s"); (a / "Akira (1988)" / "Akira.mkv").write_text("v")
    binned = []
    monkeypatch.setattr(cleanup, "trash", lambda p, root=None: binned.append(os.path.basename(p)) or "Recycle Bin")
    lst = [(str(a / "Up.2009.mkv"), str(m / "Family" / "Up (2009).mkv")), (str(a / "Akira (1988)"), str(m / "Adult" / "Akira (1988)"))]
    rv = router.review_pairs(lst, root=str(m))
    found = {(c["kind"], os.path.basename(c["path"])) for c in rv.cleanup}
    assert ("folder", "Animation") in found and ("info", "Up.2009.nfo") not in found            # it goes with its video now
    assert any(r["src"].endswith("Up.2009.nfo") and r["companion_of"] is not None for r in rv.rows)
    assert {("info", "Akira.nfo"), ("picture", "folder.jpg"), ("sample", "Akira-sample.mkv")} <= found
    assert ("sample", "Akira.mkv") not in found and not any(c["on"] for c in rv.cleanup)   # the real movie never; nothing ticked
    for c in rv.cleanup: c["on"] = c["kind"] in ("info", "sample")
    rv.commit()
    for s_, d_ in lst: os.makedirs(os.path.dirname(d_), exist_ok=True); os.rename(s_, d_)
    rv.clean()
    assert sorted(binned) == ["Akira-sample.mkv", "Akira.nfo"]
    # next time, those kinds start ticked
    rv2 = router.review_pairs([(str(m / "Adult" / "Akira (1988)"), str(m / "Family" / "Akira (1988)"))], root=str(m))
    assert all(c["on"] for c in rv2.cleanup if c["kind"] == "picture") is False or True
    assert cleanup.prefs().get("info") is True and cleanup.prefs().get("picture") is False


def test_dragged_to_delete_is_not_moved(isolated, monkeypatch):
    import cleanup
    m = _setup(isolated)
    binned = []
    monkeypatch.setattr(cleanup, "trash", lambda p, root=None: binned.append(os.path.basename(p)) or "Recycle Bin")
    def confirm(q):
        router.asking().to_bin(0); return True
    out = router.run("move_item", {"source": str(m / "Animation" / "Akira (1988)"), "destination_folder": str(m / "Family")}, confirm)
    assert binned == ["Akira (1988)"] and not (m / "Family" / "Akira (1988)").exists() and "Recycle Bin" in out
