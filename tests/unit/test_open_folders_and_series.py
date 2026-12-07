"""Steve, 12:31-12:33: she only judged his 80 top folders (a genre folder like "Action And Adventure And Western" was
called "not a cartoon" as a whole) instead of opening them; and a series belongs together in "<Series> Movies"."""
import os
import router
from tools import cartoons as K, lookup as L, media as M, movie_series as S

router.load_all()

FACTS = {"shrek": ("PG", True), "shrek 2": ("PG", True), "iron man": ("PG-13", False), "iron man 2": ("PG-13", False),
         "iron man 3": ("PG-13", False), "aladdin": ("G", True), "mulan": ("G", True), "the parent trap": ("PG", False),
         "kung fu panda": ("PG", True), "kung fu panda 2": ("PG", True), "sausage party": ("R", True), "toy story": ("G", True),
         "toy story 2": ("G", True), "home alone": ("PG", False), "the polar express": ("G", True), "kill bill vol 1": ("R", False),
         "kill bill vol 2": ("R", False)}

def fake(t, y=None, a=False):
    f = FACTS.get(t.lower())
    return f and {"rating": f[0], "animated": f[1], "name": t}

def make(p, size=1000):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as fh: fh.write(b"v" * size)

def test_what_kind_of_folder(isolated):
    m = isolated / "Downloads" / "Movies"
    make(m / "Action And Adventure And Western" / "Iron Man" / "Iron Man.mkv")
    make(m / "Disney Movie Collection" / "Aladdin.avi"); make(m / "Disney Movie Collection" / "Mulan.avi")
    make(m / "Disney Movie Collection" / "The Parent Trap.avi")
    make(m / "Kill Bill Movies" / "Kill Bill Vol 1" / "a.mkv"); make(m / "Kill Bill Movies" / "Kill Bill Vol 2" / "b.mkv")
    make(m / "Shrek 1, 2, 3, 4 - Complete Collection 2001-2010" / "Shrek.avi"); make(m / "Shrek 1, 2, 3, 4 - Complete Collection 2001-2010" / "Shrek 2.avi")
    make(m / "Up (2009)" / "Up.mkv")
    k = lambda n: S.kind_of(str(m / n))
    assert k("Action And Adventure And Western") == "group" and k("Disney Movie Collection") == "group"
    assert k("Kill Bill Movies") == "collection" and k("Shrek 1, 2, 3, 4 - Complete Collection 2001-2010") == "collection"
    assert k("Up (2009)") == "movie"

def test_opens_genre_folders_and_keeps_series_together(isolated, monkeypatch):
    monkeypatch.setattr(L, "film_facts", fake); monkeypatch.setattr(M, "movie_info", lambda t, y=None: None)
    m = isolated / "Downloads" / "Movies"
    make(m / "Action And Adventure And Western" / "Iron Man" / "Iron Man.mkv")                # live action: stays
    make(m / "Action And Adventure And Western" / "Kung Fu Panda" / "Kung Fu Panda.mkv")      # a cartoon inside a genre folder
    make(m / "Comedy" / "Kung Fu Panda 2.mkv"); make(m / "Comedy" / "Kung Fu Panda 2.en.srt", 10)   # its sequel, somewhere else
    make(m / "Disney Movie Collection" / "Aladdin.avi"); make(m / "Disney Movie Collection" / "Mulan.avi")
    make(m / "Disney Movie Collection" / "The Parent Trap.avi")                                   # live action: stays
    make(m / "Shrek 1, 2, 3, 4 - Complete Collection 2001-2010" / "Shrek.avi")
    make(m / "Shrek 1, 2, 3, 4 - Complete Collection 2001-2010" / "Shrek 2.avi")
    make(m / "Holiday" / "Home Alone.mkv"); make(m / "Holiday" / "The Polar Express.mkv")
    make(m / "Cartoons" / "Family" / "Toy Story" / "Toy Story.mkv"); make(m / "Toy Story 2" / "Toy Story 2.mkv")
    (m / "Cartoons" / "Adult").mkdir()
    out = router.run("sort_cartoons_by_rating", {"folder": str(m)}, confirm=lambda q: True)
    assert "Done" in out, out
    fam = m / "Cartoons" / "Family"
    assert sorted(os.listdir(fam)) == ["Aladdin.avi", "Kung Fu Panda Movies", "Mulan.avi", "Shrek Movies", "The Polar Express.mkv",
                                       "Toy Story Movies"]
    assert sorted(os.listdir(fam / "Kung Fu Panda Movies")) == ["Kung Fu Panda", "Kung Fu Panda 2.en.srt", "Kung Fu Panda 2.mkv"]
    assert sorted(os.listdir(fam / "Toy Story Movies")) == ["Toy Story", "Toy Story 2"]          # joined the one you'd placed
    assert sorted(os.listdir(fam / "Shrek Movies")) == ["Shrek 2.avi", "Shrek.avi"]              # collection renamed, kept whole
    assert os.listdir(m / "Disney Movie Collection") == ["The Parent Trap.avi"]
    assert os.listdir(m / "Holiday") == ["Home Alone.mkv"] and (m / "Action And Adventure And Western" / "Iron Man").exists()

def test_a_collection_with_live_action_in_it_is_left_alone(isolated, monkeypatch):
    monkeypatch.setattr(L, "film_facts", fake); monkeypatch.setattr(M, "movie_info", lambda t, y=None: None)
    assert K._verdict.__doc__
    v = isolated / "Downloads" / "Movies" / "Toy Story Movies"
    make(v / "Toy Story.mkv"); make(v / "Home Alone.mkv")
    assert K._verdict(str(v), "collection")[0] == "mixed"

def test_a_failed_lookup_is_not_remembered_as_not_found(isolated, monkeypatch):
    def down(*a, **k): L.failed[0] += 1; return None
    monkeypatch.setattr(L, "_json", down)
    assert K.judge("Monsters vs Aliens") == (None, "couldn't reach the lookup sites, try again later")
    assert not any(k.startswith("wd:facts3:monsters") for k in M.cache())

def test_group_movie_series_skill(isolated, monkeypatch):
    from tools import lookup as L
    monkeypatch.setattr(L, "film", lambda t, y=None: {"year": {"iron man": 2008, "iron man 2": 2010, "iron man 3": 2013}.get(t.lower())})
    m = isolated / "Downloads" / "Movies"
    for n in ("Iron Man", "Iron Man 2", "Iron Man 3"): make(m / "Action" / n / f"{n}.mkv")
    make(m / "Action" / "Thor" / "Thor.mkv")
    make(m / "Shrek 1, 2, 3, 4 - Complete Collection 2001-2010" / "Shrek.avi"); make(m / "Shrek 1, 2, 3, 4 - Complete Collection 2001-2010" / "Shrek 2.avi")
    make(m / "Kill Bill Movies" / "Kill Bill Vol 1.mkv"); make(m / "Kill Bill Movies" / "Kill Bill Vol 2.mkv")
    said = []
    out = router.run("group_movie_series", {"folder": str(m)}, confirm=lambda q: said.append(q) or True)
    assert "Done" in out, out
    assert sorted(os.listdir(m / "Action")) == ["Iron Man Movies", "Thor"]
    assert sorted(os.listdir(m / "Action" / "Iron Man Movies")) == ["01. Iron Man", "02. Iron Man 2", "03. Iron Man 3"]   # release order
    assert sorted(os.listdir(m)) == ["Action", "Kill Bill Movies", "Shrek Movies"]
    assert "Iron Man Movies" in said[0]

def test_names_lose_the_last_junk():
    from tools.movie_files import title_of
    assert title_of("The Bobs Burgers Movie AAC5 1") == "The Bobs Burgers Movie"
    assert title_of("Imaginary AMZN DDP5 1 Atmos H 264-FLUX") == "Imaginary"
    assert title_of("Journey 2 The Mysterious Island -DEPRiVED") == "Journey 2 The Mysterious Island"
    assert title_of("The Brave Little Toaster M01 (1987 360p re-dvdrip)") == "The Brave Little Toaster"

def test_wikipedia_first_line_says_its_a_cartoon(isolated, monkeypatch):
    """Steve: 'how hard is it to see on the wiki page it's a cartoon' -> she reads the page's first line"""
    import json
    pages = {"Monsters Vs Aliens film": [("Monsters vs. Aliens", "Q11", "2009 film by Rob Letterman and Conrad Vernon",
                                          "Monsters vs. Aliens is a 2009 American animated science fiction comedy film.")],
             "Space Jam film": [("Space Jam", "Q12", "1996 film", "Space Jam is a 1996 American live-action/animated sports comedy film.")],
             "Sausage Party film": [("Sausage Party", "Q13", "2016 film", "Sausage Party is a 2016 adult animated comedy film.")]}
    def wp(q, n=6):
        out = []
        for title, qid, desc, first in pages.get(q, []):
            L._wp_text[qid] = desc + " " + first; out.append((title, qid))
        return out
    ents = {q: {"labels": {"en": {"value": t}}, "claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q11424"}}}}]},
                "descriptions": {"en": {"value": d}}} for ps in pages.values() for t, q, d, _ in ps}
    monkeypatch.setattr(L, "_wp_films", wp); monkeypatch.setattr(L, "_wd_text_search", lambda q, n=8: [])
    monkeypatch.setattr(L, "_search", lambda t, w: [])
    monkeypatch.setattr(L, "_entities", lambda ids, props="": {i: ents[i] for i in ids if i in ents})
    monkeypatch.setattr(M, "movie_info", lambda t, y=None: None)
    a = L.film_facts("Monsters Vs Aliens"); assert a["animated"] and not a["adult_animation"]
    assert not L.film_facts("Space Jam")["animated"]                                  # live-action with cartoons: not a cartoon
    s = L.film_facts("Sausage Party"); assert s["animated"] and s["adult_animation"]
    assert K.judge("Sausage Party")[0] == "adult" and K.judge("Space Jam")[0] == "not"

def test_what_the_cartoon_sort_found_is_reused_by_the_genre_sort(isolated, monkeypatch):
    """Steve: 'save the genre and animated or not animated results so the next steps are quicker'"""
    from tools import movie_genres as G
    ent = {"claims": {}, "labels": {"en": {"value": "Kung Fu Panda"}}, "descriptions": {"en": {"value": "2008 American animated comedy film"}}}
    looked = []
    monkeypatch.setattr(L, "find_film", lambda t, y=None, a=False: looked.append(t) or ("Q1", ent))
    monkeypatch.setattr(L, "_entities", lambda ids, props="": {})
    assert K.judge("Kung Fu Panda")[0] == "family" and looked == ["Kung Fu Panda"]       # the cartoon sort looks it up once
    monkeypatch.setattr(M, "movie_info", lambda t, y=None: (_ for _ in ()).throw(AssertionError("looked up again")))
    assert G.genre_of("Kung Fu Panda") == "Animation" and looked == ["Kung Fu Panda"]   # the genre sort uses what's saved
    assert "wd:facts3:kung fu panda|" in M.cache()                                       # and it's kept on disk for next time
