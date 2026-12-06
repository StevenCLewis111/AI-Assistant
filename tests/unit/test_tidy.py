"""Tidy media, end to end with real (generated) files: names and tags read, looked up (faked here), short clean names,
Show > Season folders (S01M01 at the end of season 1), genre folders, converted to mp4/mp3, checked, originals recycled,
missing episodes and related movies reported, nothing done until run()."""
import os, shutil, subprocess
import pytest
import config as C, router, jobs
from tools import convert as V, media as M, lookup as L, tidy as T

router.load_all()
pytestmark = pytest.mark.skipif(not (shutil.which("ffmpeg") or __import__("importlib").util.find_spec("imageio_ffmpeg")), reason="needs ffmpeg")

def ff(*args): subprocess.run([V.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", *args], check=True)

POKEMON = {"id": 1, "name": "Pokémon", "genres": ["Anime", "Adventure"], "status": "Ended", "next": None,
           "episodes": [[1, 1, "Pokémon - I Choose You!", "1997-04-01"], [1, 2, "Pokémon Emergency!", "1997-04-08"],
                        [1, 3, "Ash Catches a Pokémon", "1997-04-15"], [2, 1, "Pallet Party Panic", "1999-01-28"]]}

@pytest.fixture
def library(isolated, monkeypatch):
    d = isolated / "Videos" / "Downloads stuff"; d.mkdir(parents=True)
    C.set("tools.allowed_folders", [str(isolated / "Videos")])
    vid = lambda name, secs=2: ff("-f", "lavfi", "-i", f"testsrc=size=320x240:rate=25:duration={secs}", "-f", "lavfi", "-i",
                                  f"sine=duration={secs}", "-c:v", "mpeg4", "-c:a", "mp3", str(d / name))
    vid("Pokemon.S01E01.DVDRip.XviD-GROUP.avi"); vid("Pokemon.S01E03.480p.DVDrip.avi"); vid("Pokemon S01M01.avi")
    ff("-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=2", "-f", "lavfi", "-i", "sine=duration=2", "-c:v", "libx264",
       "-c:a", "aac", str(d / "The.Matrix.1999.1080p.BluRay.x264-RARBG.mkv"))
    vid("kids birthday party.avi")
    (d / "Pokemon.S01E01.DVDRip.XviD-GROUP.srt").write_text("1\n00:00:00,500 --> 00:00:01,000\nHi\n")
    (d / "RARBG.txt").write_text("junk")
    ff("-f", "lavfi", "-i", "sine=frequency=440:duration=3", str(d / "01 - daft punk - one more time (Official Video) [320kbps].flac"))
    ff("-f", "lavfi", "-i", "sine=frequency=550:duration=3", "-metadata", "artist=Queen", "-metadata", "title=Bohemian Rhapsody", str(d / "track07.wav"))
    import time
    for f in d.iterdir(): os.utime(f, (time.time() - 3600, time.time() - 3600))          # not "still downloading"
    monkeypatch.setattr(M, "show_info", lambda t, y=None: POKEMON if "pokemon" in t.lower() else None)
    monkeypatch.setattr(M, "movie_info", lambda t, y=None: None)
    monkeypatch.setattr(L, "series", lambda t: None)
    films = {"the matrix": {"name": "The Matrix", "year": 1999, "genres": ["Sci-Fi", "Action"], "series": "The Matrix",
                            "related": [("The Matrix", 1999), ("The Matrix Reloaded", 2003), ("The Matrix Revolutions", 2003)]}}
    monkeypatch.setattr(L, "film", lambda t, y=None: films.get(t.lower()))
    songs = {("daft punk", "one more time"): {"artist": "Daft Punk", "title": "One More Time", "album": "Discovery", "genre": "Electronic"},
             ("queen", "bohemian rhapsody"): {"artist": "Queen", "title": "Bohemian Rhapsody", "album": "A Night at the Opera", "genre": "Rock"}}
    monkeypatch.setattr(L, "song", lambda a, t: songs.get((a.lower(), t.lower())))
    binned = []; monkeypatch.setattr(T, "recycle", lambda p, lib: (binned.append(os.path.basename(p)), os.remove(p), "Recycle Bin")[2])
    return d, binned

def test_plan_then_run(library, isolated):
    d, binned = library
    p = T.plan(str(d))
    assert os.path.exists(d / "Pokemon S01M01.avi")                                        # planning moves nothing
    where = {os.path.basename(i["src"]): T.O._rel(p["library"], i.get("final") or i["dest"]) for i in p["items"] if i["kind"] != "junk"}
    sep = os.sep
    assert where["Pokemon.S01E01.DVDRip.XviD-GROUP.avi"] == sep.join(["TV Shows", "Anime", "Pokémon", "Season 01", "Pokémon - S01E01 - Pokémon - I Choose You!.mp4"])
    assert where["Pokemon S01M01.avi"] == sep.join(["TV Shows", "Anime", "Pokémon", "Season 01", "Pokémon - S01M01.mp4"])
    assert where["The.Matrix.1999.1080p.BluRay.x264-RARBG.mkv"] == sep.join(["Movies", "Sci-Fi", "The Matrix (1999)", "The Matrix (1999).mp4"])
    assert "kids birthday party.avi" not in where and any("birthday" in u for u in p["unknown"])
    report = "\n".join(p["report"])
    assert "Season 1 is missing E02" in report and "season 2" in report.lower() and "S01M01" in report
    assert "The Matrix Reloaded (2003)" in report and "The Matrix Revolutions (2003)" in report
    # sorting: the season's movie comes after its episodes
    s1 = sorted(n for n in where.values() if "Season 01" in n and n.endswith(".mp4")); assert s1[-1].endswith("S01M01.mp4")

    job = jobs.submit("tidy test", lambda job: T.run(p, job), kind="tidy"); jobs.wait(job, 180)
    assert job.status == "done", job.message
    lib = p["library"]
    ep1 = os.path.join(lib, "TV Shows", "Anime", "Pokémon", "Season 01", "Pokémon - S01E01 - Pokémon - I Choose You!.mp4")
    assert os.path.exists(ep1) and V.probe(ep1)["duration"] > 1.8
    assert os.path.exists(os.path.join(lib, "TV Shows", "Anime", "Pokémon", "Season 01", "Pokémon - S01E01 - Pokémon - I Choose You!.srt"))
    assert os.path.exists(os.path.join(lib, "Movies", "Sci-Fi", "The Matrix (1999)", "The Matrix (1999).mp4"))
    song = os.path.join(lib, "Music", "Electronic", "Daft Punk", "Daft Punk - One More Time.mp3")
    assert os.path.exists(song) and os.path.exists(os.path.join(lib, "Music", "Rock", "Queen", "Queen - Bohemian Rhapsody.mp3"))
    import mutagen; tags = mutagen.File(song, easy=True).tags
    assert tags["artist"] == ["Daft Punk"] and tags["genre"] == ["Electronic"]
    assert "Pokemon S01M01.avi" not in os.listdir(d) and os.path.exists(d / "kids birthday party.avi")      # unknown stays
    assert {"Pokémon - S01M01.avi", "The Matrix (1999).mkv", "Daft Punk - One More Time.flac"} <= set(binned)    # originals recycled
    assert "Recycle Bin" in job.message and os.path.exists(p["report_file"])

def test_keep_originals_and_quality(library):
    d, binned = library
    p = T.plan(str(d), {"recycle": False, "keep_quality": True, "music": False, "genres": False})
    where = {os.path.basename(i["src"]): i["final"] for i in p["items"] if i["kind"] in ("episode", "movie")}
    assert where["The.Matrix.1999.1080p.BluRay.x264-RARBG.mkv"].endswith(os.path.join("Movies", "The Matrix (1999)", "The Matrix (1999) [1080p].mp4"))
    job = jobs.submit("tidy", lambda job: T.run(p, job), kind="tidy"); jobs.wait(job, 180)
    assert job.status == "done" and not binned

def test_song_names():
    assert T._from_name("x/01 - daft punk - one more time (Official Video) [320kbps].flac") == ("daft punk", "one more time")
    assert T._from_name("Music/Queen/A Night at the Opera/11 Bohemian Rhapsody.mp3") == ("Queen", "Bohemian Rhapsody")
