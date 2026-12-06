"""
local_ai.py: the assistant's own local brain, run by Ollama (ollama.com). Ollama drives the Intel Arc A380 through Vulkan.

    import local_ai
    local_ai.running()                  is Ollama answering?
    local_ai.ensure(on_status)          start Ollama if it's installed but not running, then download the model if it's missing
    local_ai.installed()                the models already downloaded, e.g. ["llama3.2:3b"]
    local_ai.pull("qwen3:4b", on_status) download a model, reporting progress
"""
import os, sys, json, time, shutil, subprocess, urllib.request, urllib.error
import config as C, logs

log = logs.get(__name__)

class NotInstalled(RuntimeError): pass

def base(): return C.get("brain.ollama_url").rstrip("/").removesuffix("/v1")

def _get(path, timeout=3):
    with urllib.request.urlopen(base() + path, timeout=timeout) as r: return json.load(r)

def running():
    try: _get("/api/version"); return True
    except (urllib.error.URLError, OSError, ValueError): return False

def installed():
    try: return [m["name"] for m in _get("/api/tags").get("models", [])]
    except (urllib.error.URLError, OSError, ValueError): return []

def has(model):
    names = installed()
    return model in names or (":" not in model and f"{model}:latest" in names)

def find_exe():
    exe = shutil.which("ollama")
    if exe: return exe
    if sys.platform == "win32":
        p = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
        if os.path.exists(p): return p
    return None

# ---------------------------------------------------------------- using less graphics memory (free)
# The A380 has 6 GB. These Ollama settings stop her crashing when it fills up:
#   OLLAMA_MAX_LOADED_MODELS=1   only one brain in memory at a time (her picture-reading model swaps in and out)
#   OLLAMA_FLASH_ATTENTION=1     a leaner way of working through the conversation
#   OLLAMA_KV_CACHE_TYPE=q8_0    keeps the conversation in about half the memory, with barely any difference in answers
# (settings brain.low_memory: false turns them off; anything you've set yourself in Windows wins)
LOW_MEMORY = {"OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0"}

def memory_env():
    """the Ollama settings to use: the low-memory ones, unless switched off or you've set your own"""
    if not C.get("brain.low_memory", True): return {}
    return {k: v for k, v in LOW_MEMORY.items() if not os.environ.get(k)}

def _signature():
    return ";".join(f"{k}={v}" for k, v in sorted(memory_env().items()))

def remember_for_windows():
    """save the settings for your Windows account too, so the Ollama app that starts at log-on uses them as well"""
    if sys.platform != "win32": return
    for k, v in memory_env().items():
        try: subprocess.run(["setx", k, v], capture_output=True, timeout=20, creationflags=0x08000000)
        except (OSError, subprocess.SubprocessError) as e: log.warning("setx %s: %s", k, e)

def stop_ollama(wait=15):
    """close Ollama (the app in the tray and its server) so it can start again with new settings"""
    if sys.platform == "win32":
        for name in ("ollama app.exe", "ollama.exe"):
            subprocess.run(["taskkill", "/F", "/IM", name], capture_output=True, creationflags=0x08000000)
    else:
        subprocess.run(["pkill", "-f", "ollama serve"], capture_output=True)
    t0 = time.time()
    while running() and time.time() - t0 < wait: time.sleep(0.5)
    return not running()

def apply_memory_settings(on_status=None):
    """once (and whenever the settings change): make sure Ollama runs with the low-memory settings, restarting it if needed"""
    sig = _signature()
    if C.get("brain.memory_applied") == sig: return False
    say = on_status or (lambda t: None)
    if sig: remember_for_windows()
    if running():
        say("restarting Ollama to use less graphics memory (once)…")
        if not stop_ollama(): log.warning("couldn't close Ollama to apply the memory settings"); return False
    start()
    C.set("brain.memory_applied", sig); log.info("Ollama memory settings: %s", sig or "(Ollama's own)")
    return True

def start(wait=30):
    """start Ollama's server in the background (normally the Ollama app already does this at log-on)"""
    if running(): return True
    exe = find_exe()
    if not exe:
        raise NotInstalled("Ollama isn't installed. Get it from ollama.com (Windows download), install it, then press Test the brain.")
    log.info("starting %s serve", exe)
    subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, **memory_env()),
                     creationflags=0x08000000 if sys.platform == "win32" else 0)
    t0 = time.time()
    while time.time() - t0 < wait:
        if running(): return True
        time.sleep(0.5)
    raise RuntimeError("Ollama is installed but didn't start. Open the Ollama app from the Start menu, then try again.")

def pull(model, on_status=None):
    """download a model (a few GB, once). on_status(text) hears '42% of 2.0 GB'."""
    say = on_status or (lambda t: None)
    req = urllib.request.Request(base() + "/api/pull", data=json.dumps({"model": model, "stream": True}).encode(),
                                 headers={"Content-Type": "application/json"})
    last = 0
    with urllib.request.urlopen(req, timeout=3600) as r:
        for line in r:
            try: ev = json.loads(line)
            except ValueError: continue
            if ev.get("error"): raise RuntimeError(f"Download of {model} failed: {ev['error']}")
            total, done = ev.get("total"), ev.get("completed")
            if total and done and time.time() - last > 0.5:
                say(f"downloading {model}: {100 * done // total}% of {total / 2**30:.1f} GB"); last = time.time()
            elif ev.get("status") == "success": say(f"{model} downloaded")
    log.info("pulled %s", model)

def ensure(on_status=None):
    """everything the local brain needs, ready: Ollama running and the chosen model downloaded"""
    say = on_status or (lambda t: None)
    if not running(): say("starting Ollama…")
    if not apply_memory_settings(say) and not running(): start()
    model = C.get("brain.model") or "llama3.2:3b"
    if not has(model): say(f"downloading {model} (first time only)…"); pull(model, say)
    return f"{model} ready"
