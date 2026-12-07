"""0.12.34: when the name doesn't say, she listens (lyrics, dialogue) and watches (title card, credits)"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "tools")]
from tools import identify as ID, lookup as L, media as M


def test_song_names_from_lyrics_search_results():
    res = [("Queen - Bohemian Rhapsody Lyrics | Genius Lyrics", "u", ""), ("Bohemian Rhapsody Lyrics - Queen", "u", ""),
           ("Bohemian Rhapsody by Queen", "u", "")]
    assert ("Queen", "Bohemian Rhapsody") in ID._song_guesses(res)


def test_she_hears_the_lyrics_and_finds_the_song(monkeypatch):
    monkeypatch.setattr(ID, "duration", lambda p: 300.0)
    monkeypatch.setattr(ID, "hear", lambda p, start, seconds=40: "Is this the real life? Is this just fantasy? Caught in a landslide")
    monkeypatch.setattr(L, "web_search", lambda q, n=6: [("Queen - Bohemian Rhapsody Lyrics | Genius Lyrics", "u", "")])
    monkeypatch.setattr(L, "song", lambda a, t: {"artist": "Queen", "title": "Bohemian Rhapsody", "album": "A Night at the Opera", "genre": "Rock"}
                        if (a, t) == ("Queen", "Bohemian Rhapsody") else None)
    monkeypatch.setattr(ID, "fingerprint", lambda p: None)
    r = ID.identify_song("track07.wav")
    assert r["artist"] == "Queen" and "heard the lyrics" in r["how"]


def test_she_reads_the_title_card(monkeypatch):
    monkeypatch.setattr(ID, "duration", lambda p: 5400.0)
    monkeypatch.setattr(ID, "frame", lambda p, at: b"png")
    monkeypatch.setattr(ID, "can_read", lambda: True)
    cards = iter([[("A PIXAR ANIMATION STUDIOS FILM", 30)], [("Directed by Pete Docter", 20)], [("UP", 120)]])
    monkeypatch.setattr(ID, "read", lambda png: next(cards, []))
    monkeypatch.setattr(L, "film_facts", lambda t, y=None, *a, **k: {"name": "Up", "year": 2009} if t.lower() == "up" else None)
    monkeypatch.setattr(M, "show_info", lambda t, y=None: None)
    r = ID.identify_video("mystery.avi")
    assert r == {"kind": "movie", "name": "Up", "year": 2009, "how": 'read "Up" on screen'}


def test_credits_boilerplate_is_not_a_title():
    got = ID._title_candidates([("Directed by Someone", 20), ("© 2009 Disney", 10), ("THE INCREDIBLES", 90), ("www.site.com", 5)])
    assert got == ["The Incredibles"]
