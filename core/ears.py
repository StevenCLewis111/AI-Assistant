"""
ears.py: talk to Scarlett on the PC. Records the microphone until you press the button again (or 30 s, or a long
pause), then writes down what you said with Whisper (offline, free). Needs the "Talk to her on the PC" add-on.

    ears.ready()        ears.listen(on_text, on_error, on_level)        ears.stop()  (finish and write it down)
"""
import threading, logging, time

log = logging.getLogger("scarlett.ears")
RATE, LIMIT, QUIET_AFTER = 16000, 30, 1.6
_model, _stop = None, threading.Event()

def ready():
    import importlib.util
    return bool(importlib.util.find_spec("faster_whisper") and importlib.util.find_spec("sounddevice"))

def model():
    """the speech model (base.en: small, quick, good English); downloaded the first time"""
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel("base.en", device="cpu", compute_type="int8")
    return _model

def listen(on_text, on_error=None, on_level=None):
    _stop.clear()
    def run():
        try:
            import numpy as np, sounddevice as sd
            chunks, heard, quiet_since, t0 = [], False, None, time.time()
            with sd.InputStream(samplerate=RATE, channels=1, dtype="float32") as mic:
                while not _stop.is_set() and time.time() - t0 < LIMIT:
                    block, _ = mic.read(RATE // 10); chunks.append(block.copy())
                    level = float(np.sqrt(np.mean(block ** 2)))
                    if on_level: on_level(level)
                    if level > 0.02: heard, quiet_since = True, None
                    elif heard:
                        quiet_since = quiet_since or time.time()
                        if time.time() - quiet_since > QUIET_AFTER: break
            audio = np.concatenate(chunks)[:, 0] if chunks else np.zeros(1, "float32")
            segments, _ = model().transcribe(audio, language="en", vad_filter=True)
            text = " ".join(s.text.strip() for s in segments).strip()
            on_text(text)
        except Exception as e:
            log.warning("ears: %s", e)
            if on_error: on_error(str(e))
    threading.Thread(target=run, name="ears", daemon=True).start()

def stop(): _stop.set()
