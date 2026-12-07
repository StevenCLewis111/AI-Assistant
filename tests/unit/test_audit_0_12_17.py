"""The 0.12.17 audit: real-world names and conversions that used to come out wrong (checked against Plex, Jellyfin and
Windows naming rules and FFmpeg practice)."""
import os, shutil, subprocess
import pytest
import router
from tools.name_tags import strip_release, fix_mojibake
from tools import folder_names as F, episodes as E, media as M, tidy as T, movie_files as MF, convert as V

router.load_all()

@pytest.mark.parametrize("raw,want", [
    ("Blade Runner 2049 (2017)", "Blade Runner 2049"), ("Blade.Runner.2049.2017.1080p.BluRay", "Blade Runner 2049"),
    ("1984 (1984)", "1984"), ("2001.A.Space.Odyssey.1968.1080p", "2001 A Space Odyssey"),
    ("Fast.&.Furious.6.2013.1080p", "Fast & Furious 6"), ("Am√©lie.2001.FRENCH.1080p", "Amélie"), ("AmÃ©lie.2001.1080p", "Amélie"),
    ("Marvels.Agents.of.S.H.I.E.L.D.S01.1080p", "Marvels Agents of S.H.I.E.L.D"), ("Tom.and.Jerry.1940-1958.DVDRip", "Tom and Jerry")])
def test_titles(raw, want): assert F.clean_name(raw) == want

@pytest.mark.parametrize("raw,want", [
    ("The.Lord.of.the.Rings.The.Fellowship.of.the.Ring.2001.1080p", "The Lord of the Rings The Fellowship of the Ring"),
    ("Mad.Max.2.The.Road.Warrior.1981", "Mad Max 2 The Road Warrior"), ("monty python and the holy grail", "Monty Python and the Holy Grail"),
    ("back to the future", "Back to the Future"), ("live free or die hard", "Live Free or Die Hard"), ("iCarly 2007", "iCarly"),
    ("the office", "The Office"), ("Spider-Man.Across.the.Spider-Verse.2023", "Spider-Man Across the Spider-Verse"), ("what we do in the shadows", "What We Do in the Shadows")])
def test_title_case_like_the_film_databases(raw, want): assert F.clean_name(raw) == want

def test_good_names_are_left_alone():
    assert fix_mojibake("Pokémon") == "Pokémon" and fix_mojibake("Café Society") == "Café Society"

def test_music_brackets_are_never_cut_in_half():
    assert T._from_name("/Music/x/AC DC - Back In Black (Official 4K Video).mp3") == ("AC DC", "Back In Black")
    assert T._from_name("/Music/x/1-05 - Artist - Song.flac") == ("Artist", "Song")
    assert strip_release("Song (Lyric Video) [HD]", "music") == "Song"

def test_seasons_and_long_running_episodes():
    assert E.season_of("Specials") == 0 and E.season_of("Season 00") == 0
    assert E.season_of("Season One") == 1 and E.season_of("Series Twelve") == 12
    assert E.episode_of("One.Piece.E1071.1080p.mkv", 21, "One Piece") == (21, [1071])
    assert E.episode_of("One.Piece.S21E1071.mkv") == (21, [1071])

@pytest.mark.parametrize("raw,want", [("CON", "CON_"), ("aux.mkv", "aux_.mkv"), ("nul.srt", "nul_.srt"), ("Movie. ", "Movie"),
                                      ("Who? What: Why*", "Who What Why"), ("Console", "Console")])
def test_names_windows_accepts(raw, want): assert M.clean(raw) == want

def test_very_long_names_keep_their_extension():
    out = M.clean("A" * 300 + ".mkv")
    assert len(out) <= 180 and out.endswith(".mkv")

@pytest.mark.parametrize("raw,want", [("English", ".en"), ("2_English", ".en"), ("eng.forced", ".en.forced"), ("English [SDH]", ".en.sdh"),
                                      ("en.hi", ".en.sdh"), ("Spanish (Latin America)", ".es"), ("pt-br", ".pt"), ("blah", "")])
def test_subtitle_language_and_kind(raw, want): assert M.sub_tail(raw) == want

def make(p, size=1000):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f: f.write(b"v" * size)

def test_subtitles_get_plex_names_and_come_out_of_the_subs_folder(isolated):
    m = isolated / "Downloads" / "Movies"
    d = m / "The.Matrix.1999.1080p.BluRay.x264-GRP"
    make(d / "The.Matrix.1999.1080p.BluRay.x264-GRP.mkv", 100000)
    for n in ("2_English.srt", "3_English [SDH].srt", "4_Spanish.srt", "5_English Forced.srt"): make(d / "Subs" / n, 10)
    make(m / "Up (2009)" / "up.2009.720p.mkv", 100000); make(m / "Up (2009)" / "up.2009.720p.English.HI.srt", 10)
    out = router.run("name_movie_files", {"folder": str(m)}, confirm=lambda q: True)
    assert "Done" in out, out
    assert sorted(x for x in os.listdir(d) if x != "Subs") == ["The Matrix.en.forced.srt", "The Matrix.en.sdh.srt", "The Matrix.en.srt",
                                                                "The Matrix.es.srt", "The Matrix.mkv"]
    assert sorted(os.listdir(m / "Up (2009)")) == ["Up.en.sdh.srt", "Up.mkv"]

def test_a_specials_folder_keeps_its_name(isolated):
    s = isolated / "Downloads" / "Shows" / "Futurama"
    make(s / "Specials" / "Futurama.S00E01.Into.the.Wild.Green.Yonder.mkv", 1000)
    p = E.plan(str(isolated / "Downloads" / "Shows"))
    assert not any(os.path.basename(n).startswith("Futurama Season 0") for _, n in p.get("dirs", []) + p.get("renames", []))

# ---------------------------------------------------------------- conversions (plans only; the real run is in test_convert)
INFO = {"duration": 60.0, "video": "h264", "width": 1920, "height": 1080, "fps": 24.0, "audio": ["dts", "aac"], "channels": [6, 2],
        "subs": ["subrip", "hdmv_pgs_subtitle", "ass"], "cover": False, "bitrate": 8000}

def test_mkv_with_dts_keeps_the_picture_and_every_track():
    args = V.plans("a.mkv", "a.mp4", "mp4", INFO, gpu=False)[0][1]
    assert "-c:v" in args and args[args.index("-c:v") + 1] == "copy"
    assert ["-map", "0:a?"] == args[args.index("0:v:0") + 1: args.index("0:v:0") + 3]
    assert args[args.index("-c:a:0") + 1] == "aac" and args[args.index("-b:a:0") + 1] == "384k"     # 5.1 gets room
    assert args[args.index("-c:a:1") + 1] == "copy"                                               # AAC already fits
    assert "0:s:0" in args and "0:s:2" in args and "0:s:1" not in args                           # text subs only
    assert "+faststart" in args

def test_reencode_keeps_all_sound_tracks_and_subtitles():
    args = V.plans("a.avi", "a.mkv", "mkv", dict(INFO, video="mpeg4"), quality="best", gpu=False)[-1][1]
    assert "0:a?" in args and "0:s?" in args and "0:t?" in args
    assert args[args.index("-c:a:0") + 1] == "copy"                                               # mkv holds DTS as it is

def test_a_size_limit_keeps_one_stereo_track():
    args = V.plans("a.mkv", "a.mp4", "mp4", INFO, target_mb=25, gpu=False)[-1][1]
    assert "0:a:0?" in args and "-ac" in args

def test_says_what_a_format_cant_hold():
    assert "picture subtitle" in V.left_out(INFO, "mp4") and V.left_out(INFO, "mkv") == ""
    assert "left out" in V.left_out(dict(INFO, subs=["subrip"]), "avi")

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_real_file_with_surround_flac_and_two_tracks(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "ffmpeg", lambda: shutil.which("ffmpeg"))
    srt = tmp_path / "a.srt"; srt.write_text("1\n00:00:00,500 --> 00:00:02,000\nHello\n")
    src = str(tmp_path / "t.mkv")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=d=2:s=160x120", "-f", "lavfi", "-i", "sine=d=2",
                    "-f", "lavfi", "-i", "sine=f=660:d=2", "-i", str(srt), "-filter_complex", "[1]pan=5.1|c0=c0|c1=c0|c2=c0|c3=c0|c4=c0|c5=c0[s]",
                    "-map", "0", "-map", "[s]", "-map", "2", "-map", "3", "-c:v", "libx264", "-c:a:0", "flac", "-c:a:1", "aac", "-c:s", "srt", src],
                   check=True)
    info = V.probe(src); assert info["channels"] == [6, 1]
    class Job:
        cancelled, proc, percent = False, None, 0
        def check(self): pass
    dst = str(tmp_path / "t.mp4")
    how = V.run_ffmpeg(Job(), src, dst, V.plans(src, dst, "mp4", info, gpu=False), info["duration"])
    assert "only the sound" in how
    got = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,channels", "-of", "csv=p=0", dst],
                         capture_output=True, text=True).stdout.split()
    assert got.count("audio,6") == 1 and got.count("audio,1") == 1 and "subtitle" in got
