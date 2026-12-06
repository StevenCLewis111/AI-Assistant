"""Season folders become '<Show> Season N' and episodes '<Show> S01E01', across a folder of shows, in one go, with undo."""
import os
import router
from tools import episodes as E

router.load_all()

def make(p, data=b"v" * 100):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f: f.write(data)

def test_episode_numbers_from_all_sorts_of_names():
    assert E.episode_of("Aaahh.Real.Monsters.S01E03.DVDRip.avi") == (1, [3])
    assert E.episode_of("aarm_101_the_switch.avi", 1) == (1, [1])
    assert E.episode_of("Episode 12 - Monster Hunt.mkv", 2) == (2, [12])
    assert E.episode_of("03 - Spooky.mp4", 1) == (1, [3])
    assert E.episode_of("Rugrats 2x05 Reptar.mkv") == (2, [5])
    assert E.episode_of("Show S01E01-E02 Pilot 1080p.mkv") == (1, [1, 2])
    assert E.episode_of("Futurama 3000 - 04.mkv", 1, "Futurama 3000") == (1, [4])
    assert E.episode_of("Volume 2 extras.mkv", None) is None
    assert E.season_of("Season 1") == 1 and E.season_of("Aaahh!!! Real Monsters Season 03") == 3 and E.season_of("S02") == 2
    assert E.season_of("Aaahh!!! Real Monsters") is None

def test_a_whole_folder_of_shows_in_one_go(isolated):
    fam = isolated / "Downloads" / "Family"
    make(fam / "Aaahh!!! Real Monsters" / "Season 1" / "aarm_101_the_switch.avi")
    make(fam / "Aaahh!!! Real Monsters" / "Season 1" / "aarm_101_the_switch.en.srt", b"subs")
    make(fam / "Aaahh!!! Real Monsters" / "Season 1" / "Aaahh.Real.Monsters.S01E02.avi")
    make(fam / "Aaahh!!! Real Monsters" / "Season 2" / "Episode 1.mkv")
    make(fam / "Rugrats" / "S03" / "rugrats 3x07.mkv")
    make(fam / "Rugrats" / "S03" / "behind the scenes.mkv")
    asked = []
    out = router.run("name_seasons_and_episodes", {"folder": str(fam)}, confirm=lambda q: asked.append(q) or True)
    assert "3 season folder(s) and 5 episode file(s)" in out and "Left 1 alone" in out, out
    assert "Rename 3 season folder(s)" in asked[0]
    arm = fam / "Aaahh!!! Real Monsters"
    assert sorted(os.listdir(arm / "Aaahh!!! Real Monsters Season 1")) == [
        "Aaahh!!! Real Monsters S01E01.avi", "Aaahh!!! Real Monsters S01E01.en.srt", "Aaahh!!! Real Monsters S01E02.avi"]
    assert os.listdir(arm / "Aaahh!!! Real Monsters Season 2") == ["Aaahh!!! Real Monsters S02E01.mkv"]
    assert sorted(os.listdir(fam / "Rugrats" / "Rugrats Season 3")) == ["Rugrats S03E07.mkv", "behind the scenes.mkv"]
    # and undo puts every name back
    router.run("undo_last_organize", {})
    assert sorted(os.listdir(arm / "Season 1")) == ["Aaahh.Real.Monsters.S01E02.avi", "aarm_101_the_switch.avi", "aarm_101_the_switch.en.srt"]
    assert os.path.exists(fam / "Rugrats" / "S03" / "rugrats 3x07.mkv")

def test_one_season_folder_uses_the_show_above_it(isolated):
    s1 = isolated / "Downloads" / "Aaahh!!! Real Monsters" / "Aaahh!!! Real Monsters Season 1"
    make(s1 / "01.avi"); make(s1 / "02.avi")
    out = router.run("name_seasons_and_episodes", {"folder": str(s1)}, confirm=lambda q: True)
    assert "0 season folder(s) and 2 episode file(s)" in out
    assert sorted(os.listdir(s1)) == ["Aaahh!!! Real Monsters S01E01.avi", "Aaahh!!! Real Monsters S01E02.avi"]

def test_two_files_wanting_the_same_name_are_both_left_alone(isolated):
    s = isolated / "Downloads" / "Show" / "Season 1"
    make(s / "Show S01E01.avi"); make(s / "show.s01e01.mkv"); make(s / "e01 copy.mkv")
    p = E.plan(str(isolated / "Downloads" / "Show"))
    assert any("e01 copy" in o for o, _ in p["clashes"])

def test_nothing_to_do_says_so(isolated):
    s = isolated / "Downloads" / "Show" / "Show Season 1"
    make(s / "Show S01E01.avi")
    assert "already has those names" in router.run("name_seasons_and_episodes", {"folder": str(isolated / "Downloads" / "Show")}, confirm=lambda q: True)

def test_the_skill_is_offered_for_season_requests():
    names = [s["function"]["name"] for s in router.pick("go into each folder and name the season folders and episodes S01E01")]
    assert "name_seasons_and_episodes" in names

def test_parts_a_and_b_and_number_codes(isolated):
    assert E.episode_of("ed edd n eddy 306a X marks the Ed.avi", 3, "Ed Edd N' Eddy") == (3, [6])
    assert E.part_of("ed edd n eddy 306a X marks the Ed.avi", "Ed Edd N' Eddy") == 1
    assert E.part_of("ed edd n eddy 306b Ed or Ed.avi", "Ed Edd N' Eddy") == 2
    assert E.part_of("Show S01E04 Part 2.mkv") == 2 and E.part_of("Show S01E04.mkv") is None
    assert E.episode_of("Aladdin 101 Getting the Bugs Out.avi", 1, "Aladdin") == (1, [1])
    s = isolated / "Downloads" / "Ed Edd N' Eddy" / "Season 3"
    make(s / "ed edd n eddy 306a X marks the Ed.avi"); make(s / "ed edd n eddy 306b Ed or Ed.avi")
    out = router.run("name_seasons_and_episodes", {"folder": str(s.parent)}, confirm=lambda q: True)
    assert sorted(os.listdir(s.parent / "Ed Edd N' Eddy Season 3")) == ["Ed Edd N' Eddy S03E06 Part 1.avi", "Ed Edd N' Eddy S03E06 Part 2.avi"], out

def test_checking_lists_what_doesnt_follow_the_format_and_changes_nothing(isolated):
    fam = isolated / "Downloads" / "Family"
    good = fam / "Aaahh!!! Real Monsters" / "Aaahh!!! Real Monsters Season 1"
    make(good / "Aaahh!!! Real Monsters S01E01.avi"); make(good / "Aaahh!!! Real Monsters S01E02.avi")
    make(fam / "Rugrats" / "Season 2" / "rugrats.2x05.avi")
    make(fam / "Doug" / "Doug Season 1" / "Doug S01E01.avi"); make(fam / "Doug" / "Doug Season 1" / "bonus clip.avi")
    make(fam / "Ed Edd N' Eddy" / "Ed Edd N' Eddy S01E01.avi")
    before = sorted(str(p) for p in fam.rglob("*"))
    out = router.run("check_show_names", {"folder": str(fam)})
    assert sorted(str(p) for p in fam.rglob("*")) == before                     # nothing changed
    assert "4 show(s)" in out and "1 follow it, 3 don't" in out, out
    assert "Rugrats" in out and "should be \"Rugrats Season 2\"" in out and "should be \"Rugrats S02E05.avi\"" in out
    assert "Doug" in out and "bonus clip.avi" in out
    assert "Ed Edd N' Eddy" in out and "not inside a season folder" in out
    assert "- Aaahh!!! Real Monsters" not in out
    names = [s["function"]["name"] for s in router.pick("look in F:\\Videos\\Family and make sure they all follow this format, tell me which ones do not meet this standard of naming")]
    assert "check_show_names" in names
