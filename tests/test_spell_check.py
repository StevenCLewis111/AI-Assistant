"""0.12.30: spell check in the message box"""
import os, sys
import pytest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "core"), os.path.join(HERE, "ui")]
pytest.importorskip("spellchecker")
import spell


def words(t): return [w for _, _, w in spell.misspelled(t)]


def test_finds_typos():
    assert words("can you convrt the movei folder please") == ["convrt", "movei"]


def test_leaves_names_numbers_paths_and_files_alone():
    t = r"put Shrek and Akira in F:\Videos\Movies\Cartoons, then convert The.Expanse.S02E05.1080p.mkv to mp4 for Plex"
    assert words(t) == []
    assert words("Yeah thats fine, gonna wait") == []


def test_first_word_of_a_sentence_is_checked():
    assert words("Pleese sort them. Thnaks") == ["Pleese", "Thnaks"]


def test_suggestions_and_your_own_words():
    assert "convert" in spell.suggestions("convrt")
    assert spell.suggestions("Movei")[0][0].isupper()
    spell.add_word("Scarlettverse")
    assert words("open the scarlettverse folder") == []


def test_message_box_has_it():
    win = open(os.path.join(HERE, "ui", "chat_window.py"), encoding="utf-8").read()
    assert "spell.attach(self.entry, self.root)" in win
