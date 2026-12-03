"""
assistant.py: one turn of the conversation, the part the chat window and the terminal both use.

    for kind, value in assistant.respond("open my downloads folder", confirm=ask_yes_no):
        "text"     a piece of the answer
        "tool"     dict(name, args): a skill is about to run (show "Opening downloads…")
        "result"   dict(name, result): what it returned
        "error"    a plain-English problem (the brain couldn't be reached, ...)
        "done"     the full answer text

The brain may use skills several times in a row (up to tools.max_tool_rounds) before it answers.
"""
import json, time, re, threading
import config as C, logs, brain, router, history

log = logs.get(__name__)

def system_prompt():
    now = time.strftime("%A %d %B %Y, %H:%M")
    return (C.persona() + f"\n\nIt is now {now}. The user's folders you may use: " + ", ".join(C.allowed_folders()) + ".")

THINK = re.compile(r"<think>.*?</think>\s*", re.S)

class ThinkFilter:
    """hides a model's <think>…</think> working-out while the answer streams in (pieces can split a tag in two)"""
    def __init__(self): self.buf, self.inside = "", False
    def feed(self, piece):
        self.buf += piece; out = ""
        while True:
            if self.inside:
                i = self.buf.find("</think>")
                if i < 0: self.buf = self.buf[-8:]; return out
                self.buf = self.buf[i + 8:].lstrip(); self.inside = False
            else:
                i = self.buf.find("<think>")
                if i >= 0: out += self.buf[:i]; self.buf = self.buf[i + 7:]; self.inside = True; continue
                keep = next((k for k in range(min(6, len(self.buf)), 0, -1) if "<think>".startswith(self.buf[-k:])), 0)
                out += self.buf[:len(self.buf) - keep]; self.buf = self.buf[len(self.buf) - keep:]; return out
    def flush(self):
        out = "" if self.inside else self.buf; self.buf = ""; return out

_turn = threading.Lock()            # one question at a time, whether it comes from the PC window or the phone

def respond(text, confirm=None, brain_chat=None):
    if not _turn.acquire(timeout=90):
        yield "error", "I'm still busy with another question. Try again in a moment."; return
    try: yield from _respond(text, confirm, brain_chat)
    finally: _turn.release()

def _respond(text, confirm=None, brain_chat=None):
    chat = brain_chat or brain.chat
    history.add("user", text)
    messages = [{"role": "system", "content": system_prompt()}] + history.recent(C.get("history_turns", 16))
    answer = ""
    try:
        for round_ in range(C.get("tools.max_tool_rounds", 5) + 1):
            calls, said, hide = [], "", ThinkFilter()
            for kind, value in chat(messages, router.schemas() if round_ < C.get("tools.max_tool_rounds", 5) else None):
                if kind == "text":
                    said += value; shown = hide.feed(value)
                    if shown: yield "text", shown
                elif kind == "tool_call": calls.append(value)
            rest = hide.flush()
            if rest: yield "text", rest
            said = THINK.sub("", said)
            answer += said
            if not calls: break
            messages.append({"role": "assistant", "content": said,
                             "tool_calls": [{"id": c["id"], "type": "function",
                                             "function": {"name": c["name"], "arguments": json.dumps(c["args"])}} for c in calls]})
            for c in calls:
                yield "tool", {"name": c["name"], "args": c["args"]}
                result = router.run(c["name"], c["args"], confirm)
                yield "result", {"name": c["name"], "result": result}
                messages.append({"role": "tool", "tool_call_id": c["id"], "content": result})
    except brain.BrainError as e:
        log.error("brain error: %s", e); yield "error", str(e); return
    except Exception as e:
        log.exception("turn failed"); yield "error", f"Something went wrong: {e}"; return
    answer = THINK.sub("", answer).strip()
    history.add("assistant", answer)
    yield "done", answer
