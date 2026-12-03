"""
commands.py: slash commands, the same in the chat window and the terminal.
    handle("/help") -> the reply text, or None if it isn't a command. "/quit" returns QUIT.
"""
import os
import config as C, router, history, brain, logs

QUIT = object()
HELP = """Commands:
  /help            this list
  /clear           start a fresh conversation (old messages stay saved)
  /skills          what I can do
  /engine          which brain I'm using
  /engine <name>   switch: ollama, llama, openai, anthropic
  /model <name>    switch model, e.g. /model qwen3:8b (Ollama downloads it on first use)
  /debug on|off    log full prompts and tool calls to logs/assistant.log
  /log             the last lines of the log
  /version         which version this is (and whether there's a newer one)
  /quit            close the assistant"""

def handle(text):
    if not text.startswith("/"): return None
    cmd, _, arg = text[1:].strip().partition(" "); cmd, arg = cmd.lower(), arg.strip()
    if cmd in ("help", "?"): return HELP
    if cmd in ("quit", "exit"): return QUIT
    if cmd == "clear": history.clear_session(); return "Fresh start. (Earlier messages are still saved in logs/history.db.)"
    if cmd == "skills":
        return "\n".join(f"  {t['name']}{' (asks first)' if t['dangerous'] else ''}: {t['description']}" for t in router.TOOLS.values())
    if cmd == "engine":
        if arg:
            if arg not in ("ollama", "llama", "openai", "anthropic"): return f"Unknown engine {arg}."
            C.set("brain.engine", arg)
        return f"Brain: {brain.describe()}" + (f", model {C.get('brain.model')}" if C.get("brain.model") and C.get("brain.engine") != "ollama" else "")
    if cmd == "model":
        if arg: C.set("brain.model", arg)
        return f"Model: {C.get('brain.model') or '(the engine default)'}"
    if cmd == "debug":
        on = arg.lower() in ("on", "1", "true", "yes"); C.set("debug", on)
        import logging; logging.getLogger("assistant").setLevel(logging.DEBUG if on else logging.INFO)
        return f"Debug logging {'on' if on else 'off'}."
    if cmd == "version":
        import updater
        return f"Version {updater.current_version()}" + (f". {C.get('updates.available')} is available: say \"update yourself\"." if C.get("updates.available") else ".")
    if cmd == "log":
        p = C.path("logs", "assistant.log")
        if not os.path.exists(p): return "No log yet."
        with open(p, encoding="utf-8", errors="replace") as f: return "".join(f.readlines()[-25:]).rstrip()
    return f"Unknown command /{cmd}. Type /help."
