"""Tidying folders (plan, allow, move, undo, never overwrite or delete) and the movie/TV library (lookups, genres, report)."""
import os, json, time, threading, http.server, urllib.parse
import pytest
import config as C, router, brain
from tools import organize as O, media as M

router.load_all()
OLD = time.time() - 3 * 86400

def make(path, data=b"x", age=OLD):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f: f.write(data if isinstance(data, bytes) else data.encode())
    os.utime(path, (age, age)); return str(path)

@pytest.fixture(autouse=True)
def logs_here(tmp_path, monkeypatch, isolated):
    monkeypatch.setattr(O, "MOVES_LOG", str(tmp_path / "moves.jsonl"))
    monkeypatch.setattr(M, "_cache_path", lambda: str(tmp_path / "media_cache.json")); monkeypatch.setattr(M, "_cache", None)
    monkeypatch.setattr(M, "_last_call", [0.0]); monkeypatch.setenv("HOME", str(isolated)); monkeypatch.setenv("USERPROFILE", str(isolated))
    (isolated / "Videos").mkdir(exist_ok=True)
    C.set("tools.allowed_folders", [str(isolated / "Documents"), str(isolated / "Downloads"), str(isolated / "Videos")])
    O._plans.clear()

def ask(answer, seen=None):
    def confirm(q):
        if seen is not None: seen.append(q)
        return answer
    return confirm

# ---------------------------------------------------------------- tidying
def test_sort_by_type_plan_allow_and_undo(isolated):
    dl = isolated / "Downloads"
    files = [make(dl / n) for n in ("bill.pdf", "cat.jpg", "stuff.zip", "setup.exe", "weird.xyz")]
    make(dl / "still-downloading.mp4", age=time.time())                     # changed seconds ago: left alone
    make(dl / "movie.mp4.crdownload")                                       # unfinished download: left alone
    (dl / "Old folder").mkdir()
    seen = []
    out = router.run("organize_folder", {"folder": "downloads", "how": "type"}, confirm=ask(True, seen))
    assert "moved 5 items" in out
    q = seen[0]; assert "Sort by type: 5 items" in q and "PDFs" in q and "Installers" in q and "undo" in q
    assert os.path.exists(dl / "PDFs" / "bill.pdf") and os.path.exists(dl / "Other" / "weird.xyz")
    assert os.path.exists(dl / "still-downloading.mp4") and os.path.exists(dl / "movie.mp4.crdownload")
    out = router.run("undo_last_organize", {})
    assert "put 5 items back" in out and all(os.path.exists(f) for f in files)
    assert not os.path.exists(dl / "PDFs") and os.path.isdir(dl / "Old folder")
    assert router.run("undo_last_organize", {}) == "There's nothing to undo."

def test_saying_no_moves_nothing(isolated):
    f = make(isolated / "Downloads" / "a.pdf")
    assert "pressed No" in router.run("organize_folder", {"folder": "downloads", "how": "type"}, confirm=ask(False))
    assert os.path.exists(f) and not os.path.exists(isolated / "Downloads" / "PDFs")

def test_never_overwrites(isolated):
    dl = isolated / "Downloads"; make(dl / "PDFs" / "a.pdf", b"old"); make(dl / "a.pdf", b"new")
    router.run("organize_folder", {"folder": "downloads", "how": "type"}, confirm=ask(True))
    assert open(dl / "PDFs" / "a.pdf", "rb").read() == b"old" and open(dl / "PDFs" / "a (2).pdf", "rb").read() == b"new"

def test_by_date(isolated):
    t = time.mktime((2024, 7, 4, 12, 0, 0, 0, 0, -1)); make(isolated / "Downloads" / "pic.jpg", age=t)
    router.run("organize_folder", {"folder": "downloads", "how": "date"}, confirm=ask(True))
    assert os.path.exists(isolated / "Downloads" / "2024" / "07 July" / "pic.jpg")

def test_duplicates_go_to_to_delete_keeping_the_oldest(isolated):
    dl = isolated / "Downloads"
    keep = make(dl / "photo.jpg", b"same picture" * 1000, age=OLD - 1000)
    make(dl / "photo (1).jpg", b"same picture" * 1000); make(dl / "sub" / "copy.jpg", b"same picture" * 1000)
    make(dl / "different.jpg", b"another picture" * 1000)
    assert "1 sets of duplicates" in router.run("find_duplicates", {"folder": "downloads"})
    router.run("organize_folder", {"folder": "downloads", "how": "duplicates"}, confirm=ask(True))
    assert os.path.exists(keep) and os.path.exists(dl / "different.jpg")
    assert os.path.exists(dl / "To delete" / "Duplicates" / "photo (1).jpg") and os.path.exists(dl / "To delete" / "Duplicates" / "sub" / "copy.jpg")

def test_rules(isolated):
    out = router.run("add_sort_rule", {"match": "*invoice*", "destination": str(isolated / "Documents" / "Finances")})
    assert "Got it" in out and "*invoice*" in router.run("list_sort_rules", {})
    make(isolated / "Downloads" / "March invoice.pdf"); make(isolated / "Downloads" / "other.pdf")
    router.run("organize_folder", {"folder": "downloads", "how": "rules"}, confirm=ask(True))
    assert os.path.exists(isolated / "Documents" / "Finances" / "March invoice.pdf") and os.path.exists(isolated / "Downloads" / "other.pdf")

def test_rename_and_move_ask_first(isolated):
    f = make(isolated / "Downloads" / "IMG_4821.jpg"); seen = []
    router.run("rename_item", {"path": f, "new_name": "Beach day"}, confirm=ask(True, seen))
    assert "IMG_4821.jpg" in seen[0] and os.path.exists(isolated / "Downloads" / "Beach day.jpg")
    router.run("move_item", {"source": str(isolated / "Downloads" / "Beach day.jpg"), "destination_folder": "documents"}, confirm=ask(True))
    assert os.path.exists(isolated / "Documents" / "Beach day.jpg")
    assert "undo" in router.run("organize_history", {}).lower() or "Move" in router.run("organize_history", {})

def test_outside_allowed_folders_asks_first(isolated, tmp_path):
    out = router.run("organize_folder", {"folder": str(tmp_path), "how": "type"}, confirm=ask(False))   # said no to the folder
    assert "not allowed to use" in out and str(tmp_path) not in C.get("tools.allowed_folders")
    f = make(isolated / "Downloads" / "a.txt")
    assert "not allowed to use" in router.run("move_item", {"source": f, "destination_folder": str(tmp_path)}, confirm=ask(False))
    assert os.path.exists(f)

def test_nothing_to_do_does_not_ask(isolated):
    seen = []
    out = router.run("organize_folder", {"folder": "downloads", "how": "type"}, confirm=ask(True, seen))
    assert out.startswith("Nothing to do") and seen == []

# ---------------------------------------------------------------- movies and TV
TODAY = time.strftime("%Y-%m-%d")
def eps(season, n, past=True): return [{"season": season, "number": i, "name": f"Ep {season}.{i}", "airdate": "2016-01-01" if past else "2099-01-01"} for i in range(1, n + 1)]
SHOWS = {
    "the expanse": {"id": 1825, "name": "The Expanse", "genres": ["Drama", "Science-Fiction", "Thriller"], "status": "Ended",
                    "premiered": "2015-12-14", "ended": "2022-01-14", "_embedded": {"episodes": eps(1, 10) + eps(2, 13) + eps(3, 13)}},
    "breaking bad": {"id": 169, "name": "Breaking Bad", "genres": ["Drama", "Crime", "Thriller"], "status": "Ended", "premiered": "2008-01-20",
                     "_embedded": {"episodes": eps(1, 7)}},
    "severance": {"id": 44933, "name": "Severance", "genres": ["Drama", "Mystery", "Science-Fiction"], "status": "Running", "premiered": "2022-02-18",
                  "_embedded": {"episodes": eps(1, 9) + eps(2, 2) + eps(3, 1, past=False),
                                "nextepisode": {"season": 3, "number": 1, "name": "Ep 3.1", "airdate": "2099-01-01"}}},
}
MOVIES = {"arrival": {"id": 329865, "title": "Arrival", "release_date": "2016-11-10", "genre_ids": [18, 878]},
          "dune part 2": {"id": 693134, "title": "Dune: Part Two", "release_date": "2024-02-27", "genre_ids": [878, 12]},
          "the notebook": {"id": 11036, "title": "The Notebook", "release_date": "2004-06-25", "genre_ids": [10749, 18]}}

class FakeWeb(http.server.BaseHTTPRequestHandler):
    calls = []
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); FakeWeb.calls.append(u.path)
        body = None
        if u.path == "/tv/singlesearch/shows": body = SHOWS.get(q["q"].lower())
        elif u.path == "/tmdb/genre/movie/list": body = {"genres": [{"id": 18, "name": "Drama"}, {"id": 878, "name": "Science Fiction"},
                                                                    {"id": 12, "name": "Adventure"}, {"id": 10749, "name": "Romance"}]}
        elif u.path == "/tmdb/search/movie":
            m = MOVIES.get(q["query"].lower()); body = {"results": [m] if m else []}
        elif u.path == "/tmdb/movie/693134": body = {"belongs_to_collection": {"id": 726871, "name": "Dune Collection"}}
        elif u.path.startswith("/tmdb/movie/"): body = {"belongs_to_collection": None}
        elif u.path == "/tmdb/collection/726871": body = {"parts": [{"id": 438631, "title": "Dune", "release_date": "2021-09-15"},
                                                                   {"id": 693134, "title": "Dune: Part Two", "release_date": "2024-02-27"}]}
        if body is None: self.send_response(404); self.end_headers(); return
        data = json.dumps(body).encode(); self.send_response(200); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

@pytest.fixture
def web(monkeypatch, isolated):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeWeb); threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{s.server_address[1]}"
    monkeypatch.setattr(M, "TVMAZE", base + "/tv"); monkeypatch.setattr(M, "TMDB", base + "/tmdb"); FakeWeb.calls.clear()
    with open(C.ENV_FILE, "w") as f: f.write("TMDB_API_KEY=abc123\n")
    yield base
    s.shutdown()

def test_sorts_movies_and_shows_by_genre(isolated, web):
    v = isolated / "Videos"
    make(v / "The.Expanse.S02E05.1080p.WEB.mkv", b"v" * 5000); make(v / "The.Expanse.S02E05.1080p.WEB.en.srt", b"subs")
    rel = v / "Arrival.2016.720p.BluRay-GRP"
    make(rel / "Arrival.2016.720p.BluRay-GRP.mkv", b"v" * 5000); make(rel / "GRP.nfo", b"info"); make(rel / "sample-arrival.mkv", b"s")
    make(v / "Breaking Bad - 1x03.avi", b"v" * 4000)
    make(v / "Dune.Part.Two.2024.2160p.mkv", b"v" * 9000)
    make(v / "holiday clip.mp4", b"v" * 100); make(v / "kids birthday 2019.mp4", b"v" * 100)
    seen = []
    out = router.run("organize_folder", {"folder": "videos", "how": "media"}, confirm=ask(True, seen))
    assert "Sort movies and TV shows by genre" in seen[0] and "moved" in out
    assert os.path.exists(v / "TV Shows" / "Sci-Fi" / "The Expanse" / "Season 02" / "The Expanse - S02E05 - Ep 2.5 [1080p].mkv")
    assert os.path.exists(v / "TV Shows" / "Sci-Fi" / "The Expanse" / "Season 02" / "The Expanse - S02E05 - Ep 2.5 [1080p].en.srt")
    assert os.path.exists(v / "TV Shows" / "Crime" / "Breaking Bad" / "Season 01" / "Breaking Bad - S01E03 - Ep 1.3.avi")
    assert os.path.exists(v / "Movies" / "Sci-Fi" / "Arrival (2016)" / "Arrival (2016) [720p].mkv")
    assert os.path.exists(v / "Movies" / "Sci-Fi" / "Dune Part Two (2024)" / "Dune Part Two (2024) [2160p].mkv")
    assert os.path.exists(v / "To delete" / "Samples" / "sample-arrival.mkv") and os.path.exists(v / "To delete" / "Leftovers" / rel.name / "GRP.nfo")
    assert not os.path.exists(rel)                                    # the emptied release folder is tidied away
    assert os.path.exists(v / "holiday clip.mp4") and os.path.exists(v / "kids birthday 2019.mp4")   # not movies: left alone
    router.run("undo_last_organize", {})
    assert os.path.exists(rel / "Arrival.2016.720p.BluRay-GRP.mkv") and os.path.exists(v / "The.Expanse.S02E05.1080p.WEB.en.srt")
    n = len(FakeWeb.calls); M.identify(str(v / "The.Expanse.S02E05.1080p.WEB.mkv")); assert len(FakeWeb.calls) == n   # cached

def test_guesses_movie_genres_without_a_key(isolated, web, monkeypatch):
    os.remove(C.ENV_FILE)
    def fake_brain(messages, tools=None):
        assert "The Notebook (2004)" in messages[-1]["content"]; yield "text", "The Notebook (2004) | Romance\n"; yield "done", "stop"
    monkeypatch.setattr(brain, "chat", fake_brain)
    make(isolated / "Videos" / "The.Notebook.2004.1080p.mkv", b"v" * 100); seen = []
    router.run("organize_folder", {"folder": "videos", "how": "media"}, confirm=ask(True, seen))
    assert os.path.exists(isolated / "Videos" / "Movies" / "Romance" / "The Notebook (2004)" / "The Notebook (2004) [1080p].mkv")
    assert "best guess" in seen[0]

def test_library_report(isolated, web):
    v = isolated / "Videos"
    for e in list(range(1, 11)) + [1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13]:          # S01 complete, S02 missing E04-E05; S03 not at all
        s = 1 if len([x for x in os.listdir(v) if "S01" in x]) < 10 else 2
        make(v / f"The.Expanse.S{s:02d}E{e:02d}.1080p.mkv", b"v" * 10)
    make(v / "The.Expanse.S01E01.480p.mkv", b"v" * 5)                            # a second, worse copy
    for e in range(1, 8): make(v / f"Breaking.Bad.S01E{e:02d}.480p.mkv", b"v" * 10)
    make(v / "Severance.S01E01.mkv", b"v" * 10)
    make(v / "Dune.Part.Two.2024.2160p.mkv", b"v" * 99)
    make(v / "random video.mp4", b"v")
    out = router.run("media_report", {"folder": "videos"})
    assert "1 movies, 3 shows" in out
    assert "The Expanse: S02 E04–E05; S03 whole season" in out
    assert "Severance: S01 E02–E09; S02 whole season" in out
    assert "Complete: Breaking Bad" in out
    assert "Coming up: Severance S03E01 on 2099-01-01" in out
    assert "Dune Collection: you have 1 of 2, missing Dune (2021)" in out
    assert "1 titles have more than one copy" in out and "files are below 720p" in out and "1 files weren't recognised" in out
    path = out.split("Full report: ")[1].splitlines()[0]
    page = open(path, encoding="utf-8").read()
    assert "Missing episodes" in page and "whole season" in page and "Dune Collection" in page and "TVmaze" in page

def test_show_info_and_identify(isolated, web):
    assert "Status: Running" in router.run("tv_show_info", {"title": "Severance"}) and "Next: S03E01" in router.run("tv_show_info", {"title": "Severance"})
    assert router.run("identify_video", {"path": "Arrival.2016.720p.mkv"}).startswith("Movie: Arrival (2016), genre Sci-Fi")
    assert "The Expanse S02E05, genre Sci-Fi" in router.run("identify_video", {"path": "the.expanse.s02e05.mkv"})

def test_genre_choice():
    assert M.nice_genre(["Drama", "Science-Fiction"]) == "Sci-Fi" and M.nice_genre(["Drama"]) == "Drama"
    assert M.nice_genre([]) == "Unsorted" and M.ranges([1, 2, 3, 5, 7, 8]) == "E01–E03, E05, E07–E08"

def test_tidying_twice_changes_nothing(isolated, web):
    v = isolated / "Videos"
    make(v / "The.Expanse.S02E05.1080p.WEB.mkv", b"v"); make(v / "Arrival.2016.720p.mkv", b"v"); make(v / "Dune.Part.Two.2024.2160p.mkv", b"v")
    router.run("organize_folder", {"folder": "videos", "how": "media"}, confirm=ask(True))
    for p in O.all_files(str(v)): os.utime(p, (OLD, OLD))
    seen = []
    out = router.run("organize_folder", {"folder": "videos", "how": "media"}, confirm=ask(True, seen))
    assert out.startswith("Nothing to do") and seen == []
