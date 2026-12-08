"""0.12.35: a message doesn't throw her plan away; and the Naming choices"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "tools")]
import router, config as C
from tools import organize  # noqa: F401


def test_a_message_keeps_the_plan_and_do_it_still_works(isolated):
    m = isolated / "Documents" / "Movies"; (m / "Animation" / "Akira (1988)").mkdir(parents=True); (m / "Adult").mkdir()
    out = router.run("move_item", {"source": str(m / "Animation" / "Akira (1988)"), "destination_folder": str(m / "Adult")},
                     confirm=lambda q: "parked")
    assert "still waiting on the Review tab" in out and (m / "Animation" / "Akira (1988)").is_dir()     # nothing done yet
    assert router.parked()["name"] == "move_item"
    said = []
    done = router.run_parked(said.append)
    assert "Done" in done and (m / "Adult" / "Akira (1988)").is_dir() and router.parked() is None


def test_a_new_plan_replaces_the_waiting_one(isolated):
    m = isolated / "Documents" / "Movies"; (m / "A").mkdir(parents=True); (m / "B").mkdir(); (m / "C").mkdir()
    router.run("move_item", {"source": str(m / "A"), "destination_folder": str(m / "B")}, confirm=lambda q: "parked")
    router.run("move_item", {"source": str(m / "A"), "destination_folder": str(m / "C")}, confirm=lambda q: False)
    assert router.parked() is None


def test_messages_park_instead_of_cancel():
    win = open(os.path.join(HERE, "ui", "chat_window.py"), encoding="utf-8").read()
    assert "assistant.on_interrupt(lambda: self.q.put((\"call\", (self._park_ask,))))" in win


def test_naming_choices(isolated):
    from tools import retro_tv as RT
    assert RT.movie_name("Shrek", 2001) == "Shrek"                          # no remake: no year
    assert RT.movie_name("The Lion King", 1994) == "The Lion King (1994)"   # a remake: the year tells them apart
    assert RT.movie_name("Shrek", 2001, others=["Shrek", "Shrek"]) == "Shrek (2001)"
    router.run("set_naming", {"movie_years": "always", "season_folders": "padded", "episode_titles": "false"})
    assert RT.movie_name("Shrek", 2001) == "Shrek (2001)" and RT.season_folder("Show", 1) == "Season 01"
    assert RT.episode_name("Show", 1, [5], "Title") == "Show S01E05"
    C.set("media.movie_years", "never"); assert RT.movie_name("The Lion King", 1994) == "The Lion King"
