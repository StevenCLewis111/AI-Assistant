"""
voice.py: Scarlett reads her answers out loud on the PC, with a downloaded Piper voice (offline, free).
Needs the "Her voice on the PC" add-on and at least one voice (Downloads tab).

She talks while she types: the chat window feeds the answer in as it arrives, and each sentence is spoken as soon as it's
complete. The next sentence is turned into sound while the one before is still playing, so there are no gaps.

    s = voice.Stream(on_start, on_word, on_end, on_error)
    s.feed("Hello th"); s.feed("ere. How are you?")       # "Hello there." starts playing straight away
    s.finish()                                           # speak whatever's left, then on_end()
    voice.say(text, ...)                                 # the whole thing in one go (reminders, "this is my voice")
    voice.ready() -> True when a voice can speak        voice.why_not() -> what's missing, in plain words
    voice.stop()                                         # the Stop button: silence now
"""
import os, re, wave, queue, tempfile, threading, logging
import config as C

log = logging.getLogger("scarlett.voice")
_loaded, _load_lock = {}, threading.Lock()
_current = {"stream": None}

def _piper():
    try: from piper_tts import PiperVoice
    except ImportError: from piper import PiperVoice
    return PiperVoice

def available():
    import addons
    return addons.voices()

def ready():
    return not why_not()

def why_not():
    """'' when she can talk; otherwise what's missing"""
    try: _piper()
    except ImportError: return "To hear her, get \"Her voice on the PC\" in the Downloads tab."
    if not available(): return "To hear her, download a voice (Amy, Jenny or HFC) in the Downloads tab."
    return ""

def _voice():
    vs = available(); name = C.get("voice.name") or ""
    path = vs.get(name) or (next(iter(vs.values())) if vs else None)
    if not path: raise RuntimeError("No voice downloaded yet (Downloads tab > Voice).")
    with _load_lock:
        if path not in _loaded: _loaded.clear(); _loaded[path] = _piper().load(path)
        return _loaded[path]

def clean(text):
    """what to read out: no markdown, links or code"""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "a link", text)
    text = re.sub(r"\[Skills I used for this:[^\]]*\]", " ", text)
    text = re.sub(r"^\s*(?:[-•▸]|\d+[.)])\s+", "", text, flags=re.M)            # list bullets and numbers
    text = re.sub(r"[_#>|]+", " ", re.sub(r"[*`~]+", "", text))
    return re.sub(r"\s+([.,!?;:])", r"\1", re.sub(r"\s+", " ", text)).strip()

# a sentence ends at . ! ? (or … : ;) followed by a space, or at a line break. Not "e.g. ", "Mr. ", "3.5" or "C:\".
_END = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bvs)(?<!\bSt)[.!?…:;]+[\"')\]]*(?=\s)|\n+")
LONG = 220                                                # a run-on with no full stop is spoken at a comma once it gets this long

class Sentences:
    """text in as it streams; whole sentences out (code blocks skipped)"""
    def __init__(self): self.buf, self.raw, self.in_code = "", "", False

    def feed(self, piece):
        self.raw += piece; out = ""
        while self.raw:
            if self.in_code:
                i = self.raw.find("```")
                if i < 0: self.raw = self.raw[-2:] if self.raw.endswith("`") else ""; break
                self.raw = self.raw[i + 3:]; self.in_code = False
            else:
                i = self.raw.find("```")
                if i >= 0: out += self.raw[:i] + "\n"; self.raw = self.raw[i + 3:]; self.in_code = True; continue
                keep = len(self.raw) - len(self.raw.rstrip("`"))                      # might be the start of ```
                out += self.raw[:len(self.raw) - keep]; self.raw = self.raw[len(self.raw) - keep:]; break
        self.buf += out
        return self._take(False)

    def finish(self):
        if not self.in_code: self.buf += self.raw
        self.raw = ""; return self._take(True)

    def _take(self, final):
        done = []
        while True:
            m = _END.search(self.buf)
            if m:
                done.append(self.buf[:m.end()]); self.buf = self.buf[m.end():]; continue
            if len(self.buf) > LONG:
                cut = max(self.buf.rfind(", ", 0, LONG), self.buf.rfind(" ", 0, LONG))
                if cut > 40: done.append(self.buf[:cut + 1]); self.buf = self.buf[cut + 1:]; continue
            break
        if final and self.buf.strip(): done.append(self.buf); self.buf = ""
        return [s for s in (clean(d) for d in done) if re.search(r"\w", s)]

def _synth(v, sentence):
    fd, path = tempfile.mkstemp(suffix=".wav"); os.close(fd)
    with wave.open(path, "wb") as w:
        try:
            from piper_tts import SynthesisConfig
            v.synthesize_wav(sentence, w, syn_config=SynthesisConfig(length_scale=1 / max(0.5, float(C.get("voice.speed") or 1))))
        except ImportError: v.synthesize_wav(sentence, w)
    return path

def _play(path):
    if os.name == "nt":
        import winsound; winsound.PlaySound(path, winsound.SND_FILENAME)
    else:
        import subprocess, shutil
        p = shutil.which("aplay") or shutil.which("paplay")
        if p: subprocess.run([p, path], capture_output=True)

def _remove(path):
    try: os.remove(path)
    except OSError: pass

class Stream:
    """one answer being read out as it's written. Starting a new one silences the one before."""
    def __init__(self, on_start=None, on_word=None, on_end=None, on_error=None, synth=None, play=None, on_talk=None):
        old = _current["stream"]
        if old: old.stop()
        _current["stream"] = self
        self.on_start, self.on_word, self.on_end, self.on_error = on_start, on_word, on_end, on_error
        self.on_talk = on_talk                             # on_talk(True/False): sound is (or stops) coming out right now
        self._synth, self._play = synth or _synth, play or _play
        self.text, self.sounds, self.stopped = queue.Queue(), queue.Queue(maxsize=2), threading.Event()
        self.split, self.started, self.finished, self.talking = Sentences(), False, False, False
        self.spoken = []
        threading.Thread(target=self._make, name="voice-make", daemon=True).start()
        threading.Thread(target=self._say, name="voice-play", daemon=True).start()

    def feed(self, piece):
        if self.finished or self.stopped.is_set(): return
        for s in self.split.feed(piece or ""): self.text.put(s)

    def finish(self):
        if self.finished: return
        self.finished = True
        for s in self.split.finish(): self.text.put(s)
        self.text.put(None)

    def stop(self):
        self.stopped.set(); self.text.put(None)
        try: self.sounds.put_nowait(None)
        except queue.Full: pass

    def _make(self):                                       # sentences -> sound files (one ahead of what's playing)
        try:
            v = None
            while not self.stopped.is_set():
                s = self.text.get()
                if s is None or self.stopped.is_set(): break
                if v is None and self._synth is _synth: v = _voice()
                path = self._synth(v, s)
                while not self.stopped.is_set():
                    try: self.sounds.put((s, path), timeout=0.2); break
                    except queue.Full: continue
                else: _remove(path)
        except Exception as e:
            log.warning("voice: %s", e); self.stopped.set()
            if self.on_error: self.on_error(f"Her voice didn't work: {e}")
        finally:
            try: self.sounds.put(None, timeout=1)
            except queue.Full: pass

    def _say(self):                                        # sound files -> the speakers, in order
        try:
            while True:
                item = self.sounds.get()
                if item is None: break
                s, path = item
                try:
                    if self.stopped.is_set(): continue
                    if not self.started:
                        self.started = True
                        if self.on_start: self.on_start()
                    self.talking = True
                    if self.on_talk: self.on_talk(True)
                    if self.on_word:
                        for _ in s.split()[:3]: self.on_word()
                    try: self._play(path); self.spoken.append(s)
                    finally:
                        self.talking = False                # quiet between sentences, while the next one is being made
                        if self.on_talk: self.on_talk(False)
                finally: _remove(path)
        except Exception as e:
            log.warning("voice: %s", e)
            if self.on_error: self.on_error(f"Her voice didn't play: {e}")
        finally:
            while True:                                     # anything left over after a Stop
                try: item = self.sounds.get_nowait()
                except queue.Empty: break
                if item: _remove(item[1])
            self.talking = False
            if _current["stream"] is self: _current["stream"] = None
            if self.on_end: self.on_end()

def say(text, on_start=None, on_word=None, on_end=None, on_error=None, on_talk=None):
    """speak a whole text in the background (still sentence by sentence, so she starts quickly)"""
    if not clean(text): return None
    s = Stream(on_start, on_word, on_end, on_error, on_talk=on_talk); s.feed(text); s.finish(); return s

def playing():
    """is sound coming out of her right now?"""
    s = _current["stream"]
    return bool(s and s.talking and not s.stopped.is_set())

def stop():
    s = _current["stream"]
    if s: s.stop()
    if os.name == "nt":
        try: import winsound; winsound.PlaySound(None, 0)
        except Exception: pass
