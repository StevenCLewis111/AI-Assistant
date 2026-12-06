"""She talks while she types: sentences are spoken as soon as they're complete, in order, with code left out."""
import time, threading
import voice

def test_sentences_come_out_as_soon_as_theyre_complete():
    s = voice.Sentences()
    assert s.feed("Hello th") == []
    assert s.feed("ere. How are") == ["Hello there."]
    assert s.feed(" you? I renamed 3.5 GB, e.g. the movies") == ["How are you?"]
    assert s.finish() == ["I renamed 3.5 GB, e.g. the movies"]

def test_code_and_markdown_are_not_read_out():
    s = voice.Sentences()
    out = s.feed("Here's the fix:\n``") + s.feed("`python\nprint('x. y')\n``") + s.feed("`\nRun it **again**. ") + s.finish()
    assert out == ["Here's the fix:", "Run it again."]

def test_long_run_ons_are_split_at_a_comma():
    s = voice.Sentences()
    out = s.feed(("word, " * 60)) + s.finish()
    assert len(out) > 1 and all(len(x) <= 230 for x in out)

def test_a_stream_speaks_while_text_is_still_arriving():
    played, made = [], []
    first_played = threading.Event()
    def play(path): played.append(path); first_played.set()
    def synth(v, sentence): made.append(sentence); return f"/nonexistent/{len(made)}.wav"
    ended = threading.Event()
    st = voice.Stream(on_end=ended.set, synth=synth, play=play)
    st.feed("First sentence. Second ")
    assert first_played.wait(2)                       # spoken before the answer has finished arriving
    st.feed("one! And the end"); st.finish()
    assert ended.wait(2)
    assert made == ["First sentence.", "Second one!", "And the end"] and len(played) == 3

def test_stop_goes_quiet_and_a_new_answer_replaces_the_old():
    played = []
    def slow_play(path): played.append(path); time.sleep(0.2)
    a_end = threading.Event()
    a = voice.Stream(on_end=a_end.set, synth=lambda v, s: s, play=slow_play)
    a.feed("One. Two. Three. Four. Five. ")
    time.sleep(0.05)
    b = voice.Stream(synth=lambda v, s: s, play=lambda p: played.append(p))      # a new question: the old answer stops
    assert a_end.wait(2) and a.stopped.is_set() and len([p for p in played if p != "New."]) < 5
    b.feed("New."); b.finish(); time.sleep(0.2)
    assert played[-1] == "New."
