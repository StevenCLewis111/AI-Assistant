"""Steve: 'fix her mouth moving all the time. it should only move when she is actually talking'."""
import threading, time
import voice

def test_lips_move_only_while_sound_plays():
    events, playing = [], threading.Event()
    def synth(v, s): return "/tmp/no-such-sound.wav"
    def play(path):
        events.append(("sound", voice.playing())); time.sleep(0.05)
    s = voice.Stream(on_talk=lambda on: events.append(("lips", on)), synth=synth, play=play, on_end=lambda: playing.set())
    s.feed("First sentence here. Second one now. "); s.finish()
    assert playing.wait(3)
    lips = [e for e in events if e[0] == "lips"]
    assert lips == [("lips", True), ("lips", False), ("lips", True), ("lips", False)]   # on for each sentence, off between and after
    assert all(on for kind, on in events if kind == "sound")                            # sound only ever plays with lips moving
    assert not voice.playing()

def test_lips_stop_even_when_playing_fails():
    talk, done = [], threading.Event()
    def play(path): raise OSError("no speakers")
    s = voice.Stream(on_talk=talk.append, synth=lambda v, s: "/tmp/no-such-sound.wav", play=play, on_end=done.set, on_error=lambda m: None)
    s.feed("Hello there. "); s.finish()
    assert done.wait(3) and talk[-1] is False

def test_say_passes_the_lip_hook():
    talk, done = [], threading.Event()
    real = voice._synth, voice._play, voice._voice
    voice._synth, voice._play, voice._voice = (lambda v, s: "/tmp/no-such-sound.wav"), (lambda p: None), (lambda: None)
    try:
        voice.say("Hello there, how are you today? ", on_talk=talk.append, on_end=done.set)
        assert done.wait(3) and talk == [True, False]
    finally: voice._synth, voice._play, voice._voice = real
