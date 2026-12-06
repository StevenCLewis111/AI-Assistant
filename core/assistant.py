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
import os, json, time, re, threading
import config as C, logs, brain, router, history

log = logs.get(__name__)

def system_prompt():
    now = time.strftime("%A %d %B %Y, %H:%M")
    where = ("every drive and folder on this PC (except Windows' own system folders)" if (C.get("tools.access") or "everything") == "everything"
             else ", ".join(C.allowed_folders()))
    notes = memory_text()
    return (C.persona() + f"\n\nIt is now {now}. You may use {where}. You only change things on the PC by using a skill: "
            "never say something is done unless a skill did it and said so." + (f"\n\nThings {C.get('user_name') or 'the user'} asked you to remember:\n{notes}" if notes else ""))

def memory_text():
    try:
        from tools import everyday
        return everyday.memory_text()
    except Exception: return ""

THINK = re.compile(r"<think>.*?</think>\s*", re.S)
# words that say something was done on the PC. If she says one of these but used no skill, nothing actually happened.
CLAIM = re.compile(r"\b(?:i'?ve|i have|done|all set|finished|renamed|moved|deleted|removed|converted|created|made the|opened|launched|"
                   r"organi[sz]ed|sorted|tidied|rolled|flipped|set (?:a|the|your|up) (?:reminder|timer|alarm)|saved|remembered|copied)\b", re.I)
NUDGE = ("(Checker: you said it was done, but you didn't use any skill, so nothing happened on the PC. "
         "Use the right skill now to actually do it. If no skill can do it, say plainly that you can't, and why.)")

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

def respond(text, confirm=None, brain_chat=None, attachments=None):
    """text: what the user said; attachments: paths of pictures / documents they gave with it"""
    if not _turn.acquire(timeout=90):
        yield "error", "I'm still busy with another question. Try again in a moment."; return
    try:
        if attachments:
            import attachments as A
            for p in attachments: yield "tool", {"name": "look_at_picture" if os.path.splitext(p)[1].lower() in A.IMAGES else "read_document",
                                                 "args": {"file": os.path.basename(p)}}
            try: text = A.expand(text, attachments)
            except Exception as e:
                log.exception("attachments"); yield "error", f"I couldn't open what you attached: {e}"; return
            yield "result", {"name": "attachments", "result": "ok"}
        yield from _respond(text, confirm, brain_chat)
    finally: _turn.release()

def _respond(text, confirm=None, brain_chat=None):
    chat = brain_chat or brain.chat
    history.add("user", text)
    messages = [{"role": "system", "content": system_prompt()}] + history.recent(C.get("history_turns", 16))
    answer = ""
    local = C.get("brain.engine") in ("ollama", "llama")
    offered = router.pick(text) if local and C.get("brain.pick_skills", True) else router.schemas()     # the skills that fit this request
    log.info("skills offered: %s", ", ".join(s["function"]["name"] for s in offered))
    used = nudged = False
    try:
        for round_ in range(C.get("tools.max_tool_rounds", 5) + 1):
            calls, said, hide = [], "", ThinkFilter()
            for kind, value in chat(messages, offered if round_ < C.get("tools.max_tool_rounds", 5) else None):
                if kind == "text":
                    said += value; shown = hide.feed(value)
                    if shown: yield "text", shown
                elif kind == "tool_call": calls.append(value)
            rest = hide.flush()
            if rest: yield "text", rest
            said = THINK.sub("", said)
            answer += said
            if calls: used = True
            if not calls:
                if not used and not nudged and offered and CLAIM.search(said or ""):
                    nudged = True; log.warning("she said it was done without using a skill: %r", said[:200])
                    yield "text", "\n\n(Hold on: I hadn't actually done that yet. Doing it now…)\n"
                    messages.append({"role": "assistant", "content": said}); messages.append({"role": "user", "content": NUDGE})
                    answer = ""; continue
                break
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
