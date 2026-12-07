"""0.12.34: she knows titles already (her offline list), asks you when two could be it, and takes your answer"""
import os, sys, sqlite3
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "tools")]
from tools import title_index as TI, library as LB, lookup as L
import config as C

ROWS = [("tt0091064", "movie", "The Fly", 1986, 96, "Horror,Sci-Fi", 180000), ("tt0051622", "movie", "The Fly", 1958, 94, "Horror,Sci-Fi", 20000),
        ("tt0126029", "movie", "Shrek", 2001, 90, "Animation,Comedy", 750000), ("tt0096697", "show", "The Simpsons", 1989, 22, "Animation,Comedy", 450000),
        ("tt0110357", "movie", "The Lion King", 1994, 88, "Animation,Drama", 1100000), ("tt6105098", "movie", "The Lion King", 2019, 118, "Adventure", 260000)]

def _make():
    con = TI._db(); con.execute("DELETE FROM t")
    for tc, k, title, y, rt, g, v in ROWS:
        n = TI.norm(title)
        con.execute("INSERT INTO t VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (tc, k, title, title, y, None, rt, g, v, n, "", n.split()[0]))
    con.commit()
    con.execute("CREATE TABLE IF NOT EXISTS pad (x BLOB)"); con.execute("INSERT INTO pad VALUES (?)", (b"x" * 1_100_000,)); con.commit(); con.close()


def test_she_knows_and_she_asks(isolated):
    _make()
    v, best = TI.decide(TI.match("Shrek", 2001, "movie"), 2001); assert v == "sure" and best["tconst"] == "tt0126029"
    v, best = TI.decide(TI.match("the.fly", None, "movie")); assert v == "ask" and best[0]["year"] == 1986    # no year: she asks (1986 first)
    v, best = TI.decide(TI.match("The Fly", 1958, "movie"), 1958); assert v == "sure" and best["tconst"] == "tt0051622"
    v, best = TI.decide(TI.match("The Lion King", None, "movie")); assert v == "ask" and {c["year"] for c in best} == {1994, 2019}
    assert TI.decide(TI.match("Shrk", 2001, "movie"), 2001)[0] in ("sure", "ask")                             # a typo is still close


def _lib(home, files):
    for f in files:
        p = home / "lib" / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b"x")
    return str(home / "lib")


def test_unsure_goes_to_needs_you_and_your_pick_is_kept(isolated, monkeypatch):
    _make()
    monkeypatch.setattr(L, "qid_for_imdb", lambda tc: "Q" + tc[2:])
    monkeypatch.setattr(L, "film_details", lambda t, y=None, qid=None, **k: {"qid": qid, "name": t, "year": y, "rating": "G"})
    root = _lib(isolated, ["Movies/The.Lion.King.mkv", "Movies/Shrek (2001)/Shrek.2001.mkv"])
    LB.scan([root]); LB.gather()
    by = {r["title"]: r for r in LB.items("movie")}
    assert by["Shrek"]["status"] == "found" and by["Shrek"]["view"]["imdb"] == "tt0126029"          # knew it: no asking
    lk = by["The Lion King"]; assert lk["status"] == "ask" and len(lk["view"]["choices"]) == 2
    assert [r["title"] for r in LB.needs_you()] == ["The Lion King"]
    LB.choose(lk["id"], "tt0110357")
    got = LB.get(lk["id"]); assert got["status"] == "found" and got["view"]["year"] == 1994 and "choices" not in got["view"]
    assert LB.your_answer("movie", "The Lion King", None) == "tt0110357"                               # remembered for next time


def test_type_it_or_paste_a_link(isolated, monkeypatch):
    _make()
    monkeypatch.setattr(L, "qid_for_imdb", lambda tc: "Q1")
    monkeypatch.setattr(L, "film_details", lambda t, y=None, qid=None, **k: {"qid": qid, "name": "The Lion King", "year": 2019})
    root = _lib(isolated, ["Movies/Lion.Remake.mkv"])
    LB.scan([root]); it = LB.items("movie")[0]
    LB.search_again(it["id"], "https://www.imdb.com/title/tt6105098/")
    assert LB.get(it["id"])["view"]["imdb"] == "tt6105098"
    assert L.from_link("https://en.wikipedia.org/wiki/The_Fly_(1986_film)") == ("wikipedia", "The Fly (1986 film)")
    assert L.from_link("https://www.tvmaze.com/shows/83/the-simpsons") == ("tvmaze", 83)
