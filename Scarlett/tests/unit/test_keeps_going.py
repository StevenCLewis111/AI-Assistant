"""Steve, 11:37: she listed the Cartoons folder, said "Let's begin by moving the individual cartoon files", and stopped.
Now a reply that ends on a promise sends her back to actually do it; and she has the skill to do it."""
import os
import assistant, router
import config as C
from tools import cartoons as K, lookup as L, media as M

router.load_all()

def recorder(script):
    seen = []
    def chat(messages, tools=None):
        seen.append({"messages": [dict(m) for m in messages], "tools": [t["function"]["name"] for t in (tools or [])]})
        yield from script[min(len(seen), len(script)) - 1]
    return chat, seen

def test_a_promise_is_caught():
    for t in ["I've listed the contents. Next, I'll organize these items by rating. Let's begin by moving the individual cartoon files.",
              "I've opened the Cartoons folder. Now, I'll look for any cartoon movies and move them.",
              "I'm currently working on organizing the cartoons by rating. Let's start with the first file."]:
        assert assistant.promised(t), t
    for t in ["Done: moved 12 cartoons. Let me know if you need anything else!", "I've started the tidy. I'll let you know when it's done.",
              "Next, I'll move the .nfo files. Would you like me to proceed with that?", "Shrek is rated PG.",
              "I can't do that: no skill can read the ratings."]:
        assert not assistant.promised(t), t

def test_she_keeps_going_instead_of_stopping_on_a_promise(isolated):
    cart = isolated / "Downloads" / "Cartoons"; cart.mkdir(parents=True)
    script = [[("tool_call", {"id": "a", "name": "list_folder", "args": {"folder": str(cart)}}), ("done", "tool_calls")],
              [("text", "I've listed the folder. Next, I'll sort these by rating. Let's begin."), ("done", "stop")],
              [("text", "There's nothing in there to sort yet."), ("done", "stop")]]
    chat, seen = recorder(script)
    out = list(assistant.respond("sort the cartoons in downloads by rating", confirm=lambda q: True, brain_chat=chat))
    assert len(seen) == 3                                              # she was sent back once
    assert "Never end a reply on a promise" in seen[2]["messages"][-1]["content"]
    assert seen[2]["tools"]                                            # with her skills still on offer
    assert "(Keeping going…)" in "".join(v for k, v in out if k == "text")

def test_she_is_only_pushed_twice(isolated):
    chat, seen = recorder([[("text", "Let me start by looking at the files."), ("done", "stop")]])
    list(assistant.respond("sort my cartoons", brain_chat=chat))
    assert len(seen) == 3

# ---------------------------------------------------------------- the cartoon sort itself, with pretend lookups
FACTS = {"shrek": {"animated": True, "rating": "PG"}, "sausage party": {"animated": True, "rating": "R"},
         "the grinch": {"animated": True, "rating": "G"}, "monsters vs aliens": {"animated": True, "rating": "PG"},
         "heavy metal": {"animated": True, "adult_animation": True, "rating": None}, "the matrix": {"animated": False, "rating": "R"},
         "enchanted": {"animated": False, "rating": "PG"}, "toy story": {"animated": True, "rating": "G"},
         "toy story 2": {"animated": True, "rating": "G"}, "moonbeam tales": {"animated": True, "rating": None}}

def make(p, size=1000):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f: f.write(b"v" * size)

def test_finds_cartoons_everywhere_and_sorts_them_by_rating(isolated, monkeypatch):
    monkeypatch.setattr(L, "film_facts", lambda t, y=None, a=False: FACTS.get(t.lower()) and dict(FACTS[t.lower()], name=t))
    monkeypatch.setattr(M, "movie_info", lambda t, y=None: None)
    m = isolated / "Downloads" / "Movies"
    make(m / "Shrek (2001)" / "Shrek.mkv"); make(m / "Comedy" / "Sausage Party" / "Sausage Party.mkv")
    make(m / "The Matrix" / "The Matrix.mkv"); make(m / "Enchanted (2007)" / "Enchanted.mkv")
    make(m / "Toy Story Movies" / "Toy Story" / "Toy Story.mkv"); make(m / "Toy Story Movies" / "Toy Story 2" / "Toy Story 2.mkv")
    make(m / "Heavy Metal (1981)" / "Heavy Metal.avi"); make(m / "Moonbeam Tales" / "Moonbeam Tales.mkv")
    make(m / "Nobody Knows This" / "Nobody Knows This.mkv")
    make(m / "Cartoons" / "The Grinch.avi"); make(m / "Cartoons" / "Monsters Vs Aliens.avi")
    make(m / "Cartoons" / "Family" / "Bambi" / "Bambi.mkv"); (m / "Cartoons" / "Adult").mkdir()
    said = []
    out = router.run("sort_cartoons_by_rating", {"folder": str(m)}, confirm=lambda q: said.append(q) or True)
    assert "Done" in out, out
    fam, adu = m / "Cartoons" / "Family", m / "Cartoons" / "Adult"
    assert sorted(os.listdir(fam)) == ["Bambi", "Monsters Vs Aliens.avi", "Moonbeam Tales", "Shrek (2001)", "The Grinch.avi", "Toy Story Movies"]
    assert sorted(os.listdir(adu)) == ["Heavy Metal (1981)", "Sausage Party"]
    assert (m / "The Matrix").exists() and (m / "Enchanted (2007)").exists()            # not cartoons: untouched
    assert "guessed family" in said[0]                                                    # animated, no rating: decided, not asked
    assert (m / "Nobody Knows This").exists()                                           # not found, not in Cartoons: left alone
    assert "(PG)" in said[0] and "(R)" in said[0] and "Tell me" not in said[0]

def test_corrections_win_and_move_ones_already_sorted(isolated, monkeypatch):
    monkeypatch.setattr(L, "film_facts", lambda t, y=None, a=False: FACTS.get(t.lower()) and dict(FACTS[t.lower()], name=t))
    monkeypatch.setattr(M, "movie_info", lambda t, y=None: None)
    m = isolated / "Downloads" / "Movies"
    make(m / "Cartoons" / "Family" / "Shrek" / "Shrek.mkv"); make(m / "Enchanted" / "Enchanted.mkv"); (m / "Cartoons" / "Adult").mkdir()
    assert "adult cartoon" in router.run("set_movie_rating", {"title": "Shrek", "kind": "adult"})
    assert "a family cartoon" in router.run("set_movie_rating", {"title": "Enchanted", "kind": "family"})
    router.run("sort_cartoons_by_rating", {"folder": str(m)}, confirm=lambda q: True)
    assert os.listdir(m / "Cartoons" / "Adult") == ["Shrek"] and os.listdir(m / "Cartoons" / "Family") == ["Enchanted"]
    assert "online" in router.run("set_movie_rating", {"title": "Shrek", "kind": "auto"})
    assert K.your_call("Shrek") is None

def test_where_family_ends_is_a_setting():
    assert K.bucket_of("PG") == "family" and K.bucket_of("PG-13") == "adult"
    C.set("media.family_up_to", "PG-13")
    assert K.bucket_of("PG-13") == "family" and K.bucket_of("R") == "adult"

def test_rating_labels():
    assert [L._rating_from(x) for x in ["PG-13", "MPA rating PG", "Rated R", "G", "NC-17", "X", "something"]] == \
           ["PG-13", "PG", "R", "G", "NC-17", "NC-17", None]

def test_txt_junk_goes_with_the_extras(isolated):
    v = isolated / "Downloads" / "Videos"
    make(v / "Smile (2022)" / "Smile.mkv", 5000); make(v / "Smile (2022)" / "[TGx]Downloaded from torrentgalaxy.to .txt", 10)
    make(v / "Smile (2022)" / "RARBG.exe", 10); make(v / "Smile (2022)" / "notes.log", 10)
    out = router.run("move_extras_out", {"folder": str(v), "to": str(isolated / "Downloads" / "Delete"), "also": "*.log"}, confirm=lambda q: True)
    assert "Done" in out, out
    assert os.listdir(v / "Smile (2022)") == ["Smile.mkv"]

def test_pointed_at_the_cartoon_folder_itself(isolated, monkeypatch):
    monkeypatch.setattr(L, "film_facts", lambda t, y=None, a=False: FACTS.get(t.lower()) and dict(FACTS[t.lower()], name=t))
    monkeypatch.setattr(M, "movie_info", lambda t, y=None: None)
    c = isolated / "Downloads" / "Cartoons"
    make(c / "The Grinch.avi"); make(c / "Family" / "Sausage Party" / "Sausage Party.mkv"); make(c / "Family" / "Moonbeam Tales.mkv")
    make(c / "Adult" / "Shrek" / "Shrek.mkv")
    router.run("sort_cartoons_by_rating", {"folder": str(c)}, confirm=lambda q: True)
    assert not (c / "Cartoons").exists()                                               # not a Cartoons folder inside Cartoons
    assert sorted(os.listdir(c / "Family")) == ["Moonbeam Tales.mkv", "Shrek", "The Grinch.avi"]   # rated PG: moved out of Adult
    assert sorted(os.listdir(c / "Adult")) == ["Sausage Party"]                         # rated R: moved out of Family
    # a guess never moves what you placed: Moonbeam Tales (no rating) stayed in Family, and would stay in Adult too

def test_a_name_with_extra_words_still_finds_the_film(monkeypatch):
    ents = {"Q1": {"labels": {"en": {"value": "How the Grinch Stole Christmas!"}}, "claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q202866"}}}}]},
                   "descriptions": {"en": {"value": "1966 animated television special"}}},
            "Q2": {"labels": {"en": {"value": "How the Grinch Stole Christmas"}}, "claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q7725634"}}}}]},
                   "descriptions": {"en": {"value": "1957 book by Dr. Seuss"}}}}
    monkeypatch.setattr(L, "_wd_text_search", lambda q, n=8: ["Q2", "Q1"])
    monkeypatch.setattr(L, "_wp_films", lambda q, n=6: [])
    monkeypatch.setattr(L, "_search", lambda t, want: [])
    monkeypatch.setattr(L, "_entities", lambda ids, props="": {i: ents[i] for i in ids if i in ents})
    assert L.find_film("Dr Seuss How The Grinch Stole Christmas")[0] == "Q1"          # the film, not the book
    assert L.find_film("Cars")[0] is None                                              # a short name must match closely

def test_names_alike():
    assert L._alike("Monsters Vs Aliens", "Monsters vs. Aliens") == 1.0
    assert L._alike("Wallace and Gromit in the Curse of the Were-Rabbit", "Wallace & Gromit: The Curse of the Were-Rabbit") > 0.9
    assert L._alike("Shrek", "Shrek 2") < 0.72 and L._alike("Cars", "Scars") < 0.72
