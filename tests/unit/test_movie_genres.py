"""Genre folders in the movie folder; whole movie folders and collection folders move into them (Steve's request)."""
import os
import router
from tools import movie_genres as G

router.load_all()
GENRES = {"the matrix": "Sci-Fi", "alien": "Horror", "up": "Animation", "aladdin": "Animation", "mulan": "Animation",
          "toy story": "Animation", "heat": "Crime"}

def make(p, size=1000):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f: f.write(b"v" * size)

def test_movies_sorted_into_genre_folders_whole_folders_move(isolated, monkeypatch):
    monkeypatch.setattr(G, "genre_of", lambda title, year=None: GENRES.get(title.lower()))
    m = isolated / "Downloads" / "Movies"
    make(m / "The Matrix" / "The Matrix.mkv", 100000); make(m / "The Matrix" / "The Matrix.srt", 10)
    make(m / "The Matrix" / "Extras" / "making of.mkv", 50000)
    make(m / "Alien (1979)" / "Alien.mp4", 100000)
    make(m / "Disney Collection" / "Aladdin.avi", 100000); make(m / "Disney Collection" / "Mulan.avi", 100000)
    make(m / "Disney Collection" / "Heat.avi", 100000)                       # the odd one out doesn't split the folder
    make(m / "Pixar" / "Toy Story" / "Toy Story.mkv", 100000); make(m / "Pixar" / "Up" / "Up.mkv", 100000)   # films in their own folders
    make(m / "Up.mkv", 100000); make(m / "Up.en.srt", 10)                    # loose, with its subtitles
    make(m / "Home Video 2003" / "birthday.mp4", 100000)                     # no genre: stays
    make(m / "Some Show" / "Some Show Season 1" / "Some Show S01E01.mkv")    # TV: skipped
    make(m / "Comedy" / "Already Sorted" / "Already Sorted.mkv")            # a genre folder that's there already
    asked = []
    out = router.run("sort_movies_by_genre", {"folder": str(m)}, confirm=lambda q: asked.append(q) or True)
    assert "Done: moved" in out and "Home Video 2003" in out, out
    assert sorted(os.listdir(m / "Sci-Fi" / "The Matrix")) == ["Extras", "The Matrix.mkv", "The Matrix.srt"]
    assert os.listdir(m / "Horror") == ["Alien (1979)"]
    assert sorted(os.listdir(m / "Animation")) == ["Disney Collection", "Pixar", "Up.en.srt", "Up.mkv"]
    assert sorted(os.listdir(m / "Animation" / "Disney Collection")) == ["Aladdin.avi", "Heat.avi", "Mulan.avi"]
    assert os.path.isdir(m / "Home Video 2003") and os.path.isdir(m / "Some Show")
    assert os.listdir(m / "Comedy") == ["Already Sorted"]
    assert "Animation (3)" in asked[0] and "Whole folders move" in asked[0] and "TV shows" in asked[0]
    router.run("undo_last_organize", {})
    assert os.path.isdir(m / "The Matrix") and os.path.isdir(m / "Disney Collection") and os.path.isfile(m / "Up.mkv")

def test_nothing_found_says_so(isolated, monkeypatch):
    monkeypatch.setattr(G, "genre_of", lambda title, year=None: None)
    m = isolated / "Downloads" / "Movies"; make(m / "Mystery Film" / "x.mkv")
    assert "couldn't find a genre" in router.run("sort_movies_by_genre", {"folder": str(m)}, confirm=lambda q: True)

def test_she_is_offered_it():
    ask = "make genre folders in my movie folder and organize my movies based on genre, move the whole folder"
    assert "sort_movies_by_genre" in [s["function"]["name"] for s in router.pick(ask)]

def test_you_see_each_lookup_as_it_happens(isolated, monkeypatch):
    """the chat gets '1 of 3: The Matrix -> Sci-Fi' lines while she works, before the Allow-this box"""
    import assistant
    monkeypatch.setattr(G, "genre_of", lambda title, year=None: GENRES.get(title.lower()))
    m = isolated / "Downloads" / "Movies"
    make(m / "The Matrix" / "The Matrix.mkv"); make(m / "Alien" / "Alien.mkv"); make(m / "Home Movie" / "x.mkv")
    def chat(messages, tools=None):
        if messages[-1]["role"] == "tool": yield "text", "Sorted."; yield "done", "stop"; return
        yield "tool_call", {"id": "1", "name": "sort_movies_by_genre", "args": {"folder": str(m)}}; yield "done", "tool_calls"
    order = []
    events = list(assistant.respond("sort my movies by genre", confirm=lambda q: order.append("asked") or True, brain_chat=chat))
    progress = [v for k, v in events if k == "progress" and not v.startswith("What I did")]          # (the full report comes last)
    assert progress == ["1 of 3: Alien  ->  Horror", "2 of 3: Home Movie  ->  not found", "3 of 3: The Matrix  ->  Sci-Fi"], progress
    kinds = [k for k, _ in events]
    assert kinds.index("progress") < kinds.index("result")

def test_your_correction_wins_and_is_remembered(isolated, monkeypatch):
    import config as C
    monkeypatch.setattr(G.M, "movie_info", lambda t, y=None: {"genres": ["Animation", "Comedy"]} if t.lower() == "shrek" else None)
    monkeypatch.setattr(G.L, "film", lambda t, y=None: None)
    m = isolated / "Downloads" / "Movies"
    make(m / "Shrek (2001)" / "Shrek.mkv")
    asked = []
    router.run("sort_movies_by_genre", {"folder": str(m)}, confirm=lambda q: asked.append(q) or False)   # you press No
    assert "Shrek (2001)  ->  Animation" in asked[0] and "put Shrek in Comedy" in asked[0]
    assert "goes in Comedy" in router.run("set_movie_genre", {"title": "Shrek", "genre": "comedy"})
    asked.clear()
    router.run("sort_movies_by_genre", {"folder": str(m)}, confirm=lambda q: asked.append(q) or True)
    assert "Shrek (2001)  ->  Comedy" in asked[0] and os.path.isdir(m / "Comedy" / "Shrek (2001)")
    assert C.get("media.genre_overrides") == {"shrek": "Comedy"}
    # already sorted, then changed your mind: it moves from one genre folder to the other
    router.run("set_movie_genre", {"title": "Shrek", "genre": "kids"})
    asked.clear()
    router.run("sort_movies_by_genre", {"folder": str(m)}, confirm=lambda q: asked.append(q) or True)
    assert "you said (was in Comedy)" in asked[0] and os.path.isdir(m / "Children" / "Shrek (2001)")
    assert "online" in router.run("set_movie_genre", {"title": "Shrek", "genre": "auto"}) and C.get("media.genre_overrides") == {}

def test_genre_names_are_tidied():
    assert G.nice_genre_name("sci fi") == "Sci-Fi" and G.nice_genre_name("science fiction") == "Sci-Fi"
    assert G.nice_genre_name("kids") == "Children" and G.nice_genre_name("christmas movies") == "Christmas Movies"
