"""
voice.py: Scarlett reads her answers out loud on the PC, with a downloaded Piper voice (offline, free).
Needs the "Her voice on the PC" add-on and at least one voice (Downloads tab).

    voice.ready() -> True when a voice can speak     voice.say(text, on_start, on_word, on_end)     voice.stop()
"""
import os, re, wave, tempfile, threading, logging
import config as C

log = logging.getLogger("scarlett.voice")
_loaded, _lock, _stop = {}, threading.Lock(), threading.Event()

def _piper():
    try: from piper_tts import PiperVoice
    except ImportError: from piper import PiperVoice
    return PiperVoice

def available():
    import addons
    return addons.voices()

def ready():
    try: _piper()
    except ImportError: return False
    return bool(available())

def _voice():
    vs = available(); name = C.get("voice.name") or ""
    path = vs.get(name) or (next(iter(vs.values())) if vs else None)
    if not path: raise RuntimeError("No voice downloaded yet (Downloads tab > Voice).")
    if path not in _loaded: _loaded.clear(); _loaded[path] = _piper().load(path)
    return _loaded[path]

def clean(text):
    """what to read out: no markdown, links or code"""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "a link", text)
    return re.sub(r"[*_#`>|]+", " ", text).strip()

def _play(path):
    if os.name == "nt":
        import winsound; winsound.PlaySound(path, winsound.SND_FILENAME)
    else:
        import subprocess, shutil
        p = shutil.which("aplay") or shutil.which("paplay")
        if p: subprocess.run([p, path], capture_output=True)

def say(text, on_start=None, on_word=None, on_end=None):
    """speak in the background, a sentence at a time (so she starts quickly and Stop works between sentences)"""
    text = clean(text)
    if not text: return
    _stop.clear()
    def run():
        with _lock:
            try:
                v = _voice(); started = False
                for sentence in [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]:
                    if _stop.is_set(): break
                    fd, path = tempfile.mkstemp(suffix=".wav"); os.close(fd)
                    try:
                        with wave.open(path, "wb") as w:
                            try:
                                from piper_tts import SynthesisConfig
                                v.synthesize_wav(sentence, w, syn_config=SynthesisConfig(length_scale=1 / max(0.5, float(C.get("voice.speed") or 1))))
                            except ImportError: v.synthesize_wav(sentence, w)
                        if not started and on_start: on_start(); started = True
                        if on_word:
                            for _ in sentence.split()[:3]: on_word()
                        _play(path)
                    finally:
                        try: os.remove(path)
                        except OSError: pass
            except Exception as e: log.warning("voice: %s", e)
            finally:
                if on_end: on_end()
    threading.Thread(target=run, name="voice", daemon=True).start()

def stop():
    _stop.set()
    if os.name == "nt":
        try: import winsound; winsound.PlaySound(None, 0)
        except Exception: pass
