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
import queue, os, json, time, re, threading
import config as C, logs, brain, router, history

log = logs.get(__name__)

def system_prompt():
    now = time.strftime("%A %d %B %Y, %H:%M")
    where = ("every drive and folder on this PC (except Windows' own system folders)" if (C.get("tools.access") or "everything") == "everything"
             else ", ".join(C.allowed_folders()))
    notes = memory_text()
    try:
        from tools import retro_tv
        retro = "\n\n" + retro_tv.GUIDE.replace("{user}", C.get("user_name") or "the user")
    except Exception: retro = ""
    return (C.persona() + "\n\n" + MEDIA_FOCUS.replace("{user}", C.get("user_name") or "the user") + retro
            + f"\n\nIt is now {now}. You may use {where}. You only change things on the PC by using a skill: "
            "never say something is done unless a skill did it and said so." + (f"\n\nThings {C.get('user_name') or 'the user'} asked you to remember:\n{notes}" if notes else ""))

# her main job, whatever the persona file says
MEDIA_FOCUS = ("Your main job is {user}'s videos (movies, TV shows, cartoons) and music: finding, naming, sorting, "
               "converting and cleaning them up. When you organize a folder, work on the video and music files and the "
               "folders that hold them. Other files are only there because of a video or song: subtitles, posters, .nfo "
               "and .txt files go with the video next to them or onto the Delete list. Don't sort, rename or report on "
               "documents, pictures or other files unless {user} asks for that by name. A name is the title (and year): "
               "everything after the first release tag (1080p, DVDRip, x264, BluRay…) is the uploader or more tags, "
               "even words you don't recognise.\n"
               "Your organizing skills (name_movie_files, tidy_media, sort_movies_by_genre, sort_cartoons_by_rating, "
               "group_movie_series, clean_folder_names…) go inside every folder and the folders inside those by themselves, "
               "and show {user} every item on the Review tab: call the one that fits on the top folder he named. Don't list "
               "folders one by one first. When {user} writes while a plan waits on the Review tab, the plan is still there: "
               "if he wants it different, call the skill again with what he asked (the new plan replaces it). How names look "
               "(years, numbering, episode titles, season folders, song numbers) follows his Naming choices: use set_naming "
               "when he asks to change one. After converting, to put the new copies where the originals were and move the "
               "originals to a delete folder, use replace_with_converted (it checks every copy first).")

def memory_text():
    try:
        from tools import everyday
        return everyday.memory_text()
    except Exception: return ""

THINK = re.compile(r"<think>.*?</think>\s*", re.S)

def strip_think(text):
    """the answer without the model's reasoning: <think>…</think> blocks, and everything before a closing </think> that
    never had an opening one (Qwen3 thinking models), or an unfinished <think> at the end"""
    text = THINK.sub("", text or "")
    if "</think>" in text: text = text.rsplit("</think>", 1)[1]
    if "<think>" in text: text = text.split("<think>", 1)[0]
    text = re.sub(r"\s*\[Skills I used for this:[^\]]*\]?", "", text)          # never her words, even if she copies one
    return text.lstrip()
# words that say something was done on the PC. If she says one of these but used no skill, nothing actually happened.
CLAIM = re.compile(r"\b(?:i'?ve|i have|done|all set|finished|renamed|moved|deleted|removed|converted|created|made the|opened|launched|"
                   r"organi[sz]ed|sorted|tidied|rolled|flipped|set (?:a|the|your|up) (?:reminder|timer|alarm)|saved|remembered|copied)\b", re.I)
# "No, I haven't done it yet", "Would you like me to…": not a claim that it's done
NOT_DONE = re.compile(r"\b(?:haven'?t|have not|hasn'?t|not yet|didn'?t|did not|can'?t|cannot|couldn'?t|wasn'?t able|won'?t|"
                      r"would you like|should i|shall i|do you want|want me to|let me know if)\b", re.I)
# "Next, I'll move them…", "Let's begin by…": a promise to act. If she ends her turn on one, nothing happens at all.
PROMISE = re.compile(r"\b(?:i'?ll|i will|i'?m going to|i am going to|i'?m about to|let me(?! know)|let'?s (?:begin|start|proceed|go|get|move|now)|"
                     r"next,? i|now,? i|i'?m (?:now |currently )?(?:working on|going through|checking|looking|moving|organi[sz]ing|sorting|"
                     r"renaming|starting)|i can (?:now )?(?:start|begin|proceed)|starting with|i need to (?:look|check|move|go|find))\b", re.I)
NOT_A_PROMISE = re.compile(r"\b(?:i'?ll|i will) (?:let you know|tell you|keep you|report|wait|be here)[^.!?]*|"
                           r"(?:would you like|should i|shall i|do you want|want me to|is that ok|okay\?|ok\?)[^.!?]*\?", re.I)
KEEP_GOING = ("(Checker: you said what you'd do next, then stopped without using a skill, so nothing is happening on the PC "
              "and the user is waiting. Don't describe it again: call the skill that does it now. If no skill can do it, say "
              "plainly which part you can't do and why. Never end a reply on a promise.)")

def promised(said):
    """did she end on a promise to act ('Next, I'll move them') rather than an answer or a question to the user?"""
    if re.search(r"\?\W*$", (said or "").strip()): return False          # she ended by asking the user something: fine
    t = NOT_A_PROMISE.sub(" ", said or "")
    return bool(PROMISE.search(t))

NUDGE = ("(Checker: you said it was done, but you didn't use any skill, so nothing happened on the PC. "
         "Use the right skill now to actually do it. If no skill can do it, say plainly that you can't, and why.)")

# words that say the user is correcting her ("no, that's wrong", "I meant the other one", "put it back")
CORRECTION = re.compile(r"\b(?:no|nope|nah|wrong|not (?:what|that|right|it)|that'?s not|isn'?t right|undo|put (?:it|them|that|everything) back|"
                        r"instead|redo|do it again|try again|fix (?:it|that|this)|you (?:didn'?t|did not|missed|forgot|messed)|"
                        r"i (?:meant|said|wanted|asked)|should(?:n'?t)? (?:be|have)|stop doing|don'?t do)\b", re.I)
CORRECTING = ("The user is correcting what you did last time. Look at the skills you used last time (the skill calls and "
              "their results just before your last answer) to see exactly what you did. Then: 1) say in one short sentence what you got wrong; 2) if files were moved or "
              "renamed the wrong way, use undo_last_organize first (it also undoes renames); 3) redo it the way they want with the "
              "right skill; 4) if it's a lasting preference (a naming style, where things go), save it with remember or add_sort_rule "
              "so you get it right next time. If you can't tell what they want instead, ask one short question; don't guess again.")
ALWAYS_ON_CORRECTION = ["undo_last_organize", "organize_history", "add_sort_rule", "remember"]

def summarise_actions(done):
    """the skills used this turn, for history: [{name, args, result}] (results shortened)"""
    if not done: return ""
    return json.dumps([{"name": n, "args": {k: (v if isinstance(v, (bool, int, float)) else str(v)[:300]) for k, v in (a or {}).items()},
                        "result": " ".join(str(r).split())[:700]} for n, a, r in done[-12:]])

# how a brain sounds when it's reasoning to itself instead of talking to you ("Okay, let's see. Steve wants… the user…")
REASONING = re.compile(r"^\s*(?:okay|ok|alright|all right|hmm+|so|well|first|wait|now|let me|let's|let us|the user|"
                       r"\w+ (?:wants|is asking|asked|mentioned|said))\b.{0,400}?(?:\bthe user\b|\buser's\b|\b(?:wants|is asking) (?:me )?to\b|"
                       r"\bi (?:need|should|have) to\b|\blet me (?:check|think|figure|see|try|recall|break|parse)\b|\bfigure out\b|"
                       r"\bthe (?:function|tool|skill)s?\b|\btool call\b|\bparameters?\b)", re.I | re.S)
DECIDE_AT = 160            # characters to see before deciding whether an answer is reasoning
SHORT = 300                # "reasoning" that ends this soon was probably just a short answer after all

class ThinkFilter:
    """hides a model's working-out while the answer streams in (pieces can split a tag in two):
    <think>…</think> blocks; everything before a closing </think> that never opened (Qwen3 thinking models); and, with
    hold=True, reasoning written as plain text with no tags at all, which is held back and dropped (reasoned=True)."""
    def __init__(self, hold=False):
        self.buf, self.inside, self.hold, self.held = "", False, hold, ""
        self.leaked = self.reasoning = self.reasoned = False; self.thought = ""
    def feed(self, piece):
        if self.hold:
            self.held += piece
            h = self.held.lstrip()
            if h.startswith("<think>") or (len(h) < 7 and "<think>".startswith(h)):
                if len(h) < 7: return ""
                self.hold = False; piece, self.held = self.held, ""          # thinking that starts properly: the usual filter
            elif "</think>" in self.held:
                self.leaked = True; self.hold = self.reasoning = False
                piece = self.held.split("</think>", 1)[1].lstrip(); self.held = ""
            elif self.reasoning or len(h) < DECIDE_AT: return ""
            elif REASONING.search(h): self.reasoning = True; return ""
            else: self.hold = False; piece, self.held = self.held, ""
        if not self.inside and "</think>" in self.buf + piece and "<think>" not in self.buf + piece:     # an orphan close
            self.leaked = True; piece = (self.buf + piece).split("</think>", 1)[1].lstrip(); self.buf = ""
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
        if self.hold and self.held:
            h = self.held.strip()
            if self.reasoning and len(h) > SHORT: self.reasoned = True; self.thought = h; self.held = ""; return ""
            self.buf += self.held; self.held = ""
        out = "" if self.inside else self.buf; self.buf = ""; return out

_turn = threading.Lock()            # one question at a time, whether it comes from the PC window or the phone
_inbox = queue.Queue()              # what the user sends while she's still working on the last thing

def busy(): return _turn.locked()

_on_interrupt = []                  # e.g. close an open "Allow this?" box (sending a message instead of answering = No)

def on_interrupt(fn): _on_interrupt.append(fn)

def add_while_busy(text):
    """the user sent another message while she works: she reads it at the next chance (her writing stops there, a long
    lookup stops before anything moves), together with what she's done so far. False if she isn't busy (send it normally)."""
    if not busy(): return False
    _inbox.put(str(text)); brain.interrupt(); log.info("message while busy: %r", str(text)[:200])
    for fn in list(_on_interrupt):
        try: fn()
        except Exception: log.exception("interrupt listener")
    return True

def _take_inbox():
    got = []
    while True:
        try: got.append(_inbox.get_nowait())
        except queue.Empty: break
    return got

INTERRUPTED = ("(The user sent this while you were working, so what you were writing was cut off. Read it, then carry on "
               "with it in mind: change course if it says to, or answer it. Don't start over and don't repeat what's done.)\n\n")

def respond(text, confirm=None, brain_chat=None, attachments=None):
    """text: what the user said; attachments: paths of pictures / documents they gave with it"""
    if not _turn.acquire(timeout=90):
        yield "error", "I'm still busy with another question. Try again in a moment."; return
    _take_inbox()                                                  # nothing left over from before belongs to this question
    brain._stop["now"] = False                                     # nor a Stop pressed after the last one ended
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
        for _ in range(5):                                         # sent just as she finished (or during a plan): answer it now
            more = _take_inbox()
            if not more: break
            yield "text", "\n"
            yield from _respond("\n".join(more), confirm, brain_chat)
    finally: _turn.release()

# ---------------------------------------------------------------- big jobs, one step at a time
# A request with several parts ("find what's missing, fix the names and move the pictures to F:\delete") is too much for a
# small brain in one go: it loses track and runs out of memory. She first splits it with plan_steps, then each step runs
# on its own with a short, fresh conversation: the request, the plan, what earlier steps did, and only that step's skills.
MAX_STEPS = 8
MULTI_SPLIT = re.compile(r"(?:[.!?;\n]+\s*|\s+(?:and then|then|also|after that|plus|and)\s+)", re.I)

def several_parts(text):
    parts = [p for p in MULTI_SPLIT.split(text or "") if len(p.split()) >= 3]
    return len(text or "") > 140 and len(parts) >= 3

SEVERAL = ("This request has several parts. First call plan_steps with one short step per part, in order (each step one "
           "thing a skill can do, with the folder or file it's about). The steps are then done one at a time.")

def _step_prompt(text, steps, i, results):
    name = C.get("user_name") or "the user"
    plan = "\n".join(f"{n}. {s}" for n, s in enumerate(steps, 1))
    done = "\n".join(results) or "(none yet)"
    return (f"You're working through a bigger job for {name}, one step at a time.\nWhat {name} asked: {text}\n\nThe steps:\n{plan}\n\n"
            f"What the earlier steps did:\n{done}\n\nNow do ONLY step {i}: {steps[i - 1]}\nUse the right skill to do it (don't just "
            "describe it). When it's done, say in one or two sentences what happened. If it can't be done, say why in one sentence.")

# ---------------------------------------------------------------- one turn
def _add_user(messages, text):
    if messages and messages[-1]["role"] == "user": messages[-1]["content"] = (messages[-1]["content"] or "") + "\n\n" + text
    else: messages.append({"role": "user", "content": text})

def _work(messages, offered, chat, confirm, local, st):
    """the brain and its skills, round after round, until it answers. st collects: answer, skills, plan (if it made one)"""
    used = nudged = rethought = False
    rounds = C.get("tools.max_tool_rounds", 5)
    steers = 0
    for round_ in range(rounds + 1 + 3):
        if round_ > rounds + steers: break
        if st.get("steerable", True):
            more = _take_inbox()
            if more:
                steers += 1; brain._stop["now"] = False
                history.add("user", "\n".join(more))
                _add_user(messages, INTERRUPTED + "\n".join(more)); used = used or bool(st["skills"])
                yield "steered", more
        elif not _inbox.empty(): return                             # a step of a plan: stop here, the plan gives way to the message
        calls, said = [], ""
        hide = ThinkFilter(hold=local)
        for kind, value in chat(messages, offered if round_ < rounds + steers and st.get("repeats", 0) < 2 else None):
            if kind == "text":
                said += value; shown = hide.feed(value)
                if shown: yield "text", shown
            elif kind == "tool_call": calls.append(value)
        rest = hide.flush()
        if rest: yield "text", rest
        leaked = hide.leaked or ("</think>" in said and "<think>" not in said)
        if local and (said.strip() or leaked): brain.learn_think(leaked)
        said = "" if hide.reasoned else strip_think(said)
        plan = next((c for c in calls if c["name"] == "plan_steps"), None)
        if plan:
            steps = plan["args"].get("steps") or []
            if isinstance(steps, str): steps = [x.strip(" -•\t") for x in re.split(r"\n+|\s*\d+[.)]\s+", steps) if x.strip(" -•\t")]
            st["plan"] = [str(x).strip() for x in steps if str(x).strip()][:MAX_STEPS]
            if st["plan"]: return
            calls = [c for c in calls if c is not plan]
        if hide.reasoned and not calls and not st.get("salvaged"):
            call = salvage(hide.thought, st.get("asked", ""), offered or [])
            if call: st["salvaged"] = True; calls = [call]
        st["answer"] += said
        if calls: used = True
        if not _inbox.empty() and st.get("steerable", True):         # a message came in while she wrote this: read it first
            if said.strip(): messages.append({"role": "assistant", "content": said + " …"})
            continue                                                 # (and don't run what she was about to: it may be what they're correcting)
        if not calls:
            if hide.reasoned and not rethought:              # it thought out loud and never got to an answer: one more go
                rethought = True; log.warning("she thought out loud without answering; asking again")
                messages.append({"role": "user", "content": RETHINK}); continue
            if not used and not nudged and offered and CLAIM.search(said or "") and not NOT_DONE.search(said or ""):
                nudged = True; log.warning("she said it was done without using a skill: %r", said[:200])
                yield "text", "\n\n(Hold on: I hadn't actually done that yet. Doing it now…)\n"
                messages.append({"role": "assistant", "content": said}); messages.append({"role": "user", "content": NUDGE})
                st["answer"] = ""; continue
            if offered and st.get("pushed", 0) < 2 and promised(said) and round_ < rounds:
                st["pushed"] = st.get("pushed", 0) + 1; log.warning("she promised to act and stopped: %r", said[-200:])
                yield "text", "\n\n(Keeping going…)\n"
                messages.append({"role": "assistant", "content": said}); messages.append({"role": "user", "content": KEEP_GOING})
                continue
            if hide.reasoned and not st["answer"].strip():
                msg = "Sorry, I got tangled up thinking about that. Could you say it more simply, or one part at a time?"
                st["answer"] = msg; yield "text", msg
            break
        messages.append({"role": "assistant", "content": said,
                         "tool_calls": [{"id": c["id"], "type": "function",
                                         "function": {"name": c["name"], "arguments": json.dumps(c["args"])}} for c in calls]})
        for c in calls:
            sig = c["name"] + json.dumps(c["args"], sort_keys=True, default=str)
            if sig in st.setdefault("ran", {}):                   # the same skill with the same settings again: don't loop
                repeats = st["repeats"] = st.get("repeats", 0) + 1
                messages.append({"role": "tool", "tool_call_id": c["id"], "content":
                                 f"(Not run again: you already did exactly this, and it said: {st['ran'][sig][:600]} Doing it again "
                                 "won't change anything. Tell the user what happened, or try something different.)"})
                continue
            yield "tool", {"name": c["name"], "args": c["args"]}
            result = None
            for kind, value in _run_with_progress(c["name"], c["args"], confirm):
                if kind == "progress": yield "progress", value
                else: result = value
            st["ran"][sig] = str(result)
            st["skills"].append((c["name"], c["args"], result))
            yield "result", {"name": c["name"], "result": result}
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": result})

def _run_with_progress(name, args, confirm):
    """run a skill on its own thread so the lines it reports while working reach the chat as they happen"""
    q, box, end = queue.Queue(), {}, object()
    def work():
        router.listen_for_progress(q.put)
        try: box["r"] = router.run(name, args, confirm)
        except Exception as e: box["r"] = f"Error: {e}"
        finally: router.listen_for_progress(None); q.put(end)
    threading.Thread(target=work, name=f"skill {name}", daemon=True).start()
    while True:
        item = q.get()
        if item is end: break
        yield "progress", item
    yield "result", box.get("r", "Error: the skill stopped without an answer.")

# ---------------------------------------------------------------- when she works out what to do but runs out of room
WINPATH = re.compile(r"(?:[A-Za-z]:[\\/]|(?<![\w.])/(?=\w))[^\n\"<>|?*]*")
PATHY = {"folder", "path", "source", "file", "folder_path", "file_path"}

def real_path(text):
    """the longest real folder/file at the start of each path in the text ('F:\\Videos\\Family and make sure…' -> F:\\Videos\\Family)"""
    found = []
    for m in WINPATH.finditer(text or ""):
        words = m.group(0).rstrip().split(" ")
        for n in range(len(words), 0, -1):
            cand = " ".join(words[:n]).rstrip(" .,;:'\"")
            if cand and os.path.exists(cand): found.append(cand); break
    return found[0] if found else None

def salvage(thought, asked, offered):
    """a skill call from reasoning that ran out of room: the last offered skill it names, with the folder from the request"""
    by = {o["function"]["name"]: o["function"] for o in offered if o["function"]["name"] != "plan_steps"}
    hits = [(m.start(), n) for n in by for m in re.finditer(r"\b" + re.escape(n) + r"\b", thought or "")]
    if not hits: return None
    name = max(hits)[1]; params = by[name].get("parameters") or {}; props = params.get("properties") or {}
    args, where = {}, real_path(asked) or real_path(thought)
    for k in params.get("required") or []:
        if k in PATHY and where: args[k] = where
        else: return None
    for k, spec in props.items():
        if spec.get("type") == "boolean":
            m = list(re.finditer(re.escape(k) + r"\W{0,3}(?:=|to|:|is|as)?\W{0,3}(true|false)", thought, re.I))
            if m: args[k] = m[-1].group(1).lower() == "true"
    log.warning("she ran out of room thinking; doing what she'd decided: %s(%s)", name, args)
    return {"id": "salvaged", "name": name, "args": args}

RETHINK = ("(Checker: you were thinking out loud and never answered. {name} can't see your thinking. Don't explain your reasoning: "
           "call the right skill now, or reply to {name} in one to three short sentences.)")

def _no_think(messages):
    """Qwen3 brains take '/no_think' as 'answer straight away' (when thinking is off in Settings)"""
    m = (C.get("brain.model") or "").lower()
    if C.get("brain.engine") in ("ollama", "llama") and "qwen3" in m and "instruct" not in m and not C.get("brain.thinking", False):
        for msg in reversed(messages):
            if msg["role"] == "user": msg["content"] = (msg["content"] or "") + " /no_think"; break
    return messages

def _respond(text, confirm=None, brain_chat=None):
    global RETHINK
    RETHINK = RETHINK.replace("{name}", C.get("user_name") or "the user")
    chat = brain_chat or brain.chat
    correcting = bool(CORRECTION.search(text))
    multi = several_parts(text) and not correcting
    before = history.recent_user_text(2)                       # what they asked just before (a follow-up rarely repeats it)
    keep = history.recent_skills(2) + (ALWAYS_ON_CORRECTION if correcting else []) + (["plan_steps"] if multi else [])
    recent_n = C.get("history_turns", 6)
    notes = history.notes(skip_last=recent_n)                  # older turns, condensed: what was asked and what got done
    history.add("user", text)
    system = (system_prompt() + (f"\n\nWhere we are (earlier in this conversation):\n{notes}" if notes else "")
              + ("\n\n" + CORRECTING if correcting else "") + ("\n\n" + SEVERAL if multi else ""))
    messages = _no_think([{"role": "system", "content": system}] + history.for_brain(recent_n))
    local = C.get("brain.engine") in ("ollama", "llama")
    offered = (router.pick(text, context=before, keep=keep) if local and C.get("brain.pick_skills", True)
               else router.schemas())                            # the skills that fit this request (and the ones still in play)
    if not multi: offered = [o for o in offered if o["function"]["name"] != "plan_steps"] or offered
    log.info("skills offered: %s", ", ".join(o["function"]["name"] for o in offered))
    st = {"answer": "", "skills": [], "plan": None, "asked": text}
    try:
        yield from _work(messages, offered, chat, confirm, local, st)
        if st["plan"]:
            steps, results, parts = st["plan"], [], []
            yield "text", "Here's my plan:\n" + "\n".join(f"{n}. {s}" for n, s in enumerate(steps, 1)) + "\n"
            for i, step in enumerate(steps, 1):
                if not _inbox.empty(): yield "text", "\n(You sent a message, so I've stopped the plan here to read it.)"; break
                if brain._stop["now"]: yield "text", "\n(Stopped.)"; break
                yield "text", f"\n▸ Step {i} of {len(steps)}: {step}\n"
                sub = {"answer": "", "skills": [], "plan": None, "asked": step + " " + text, "steerable": False}
                msgs = _no_think([{"role": "system", "content": system_prompt() + "\n\n" + _step_prompt(text, steps, i, results)},
                                  {"role": "user", "content": step}])
                tools = [o for o in (router.pick(step, context=text) if local and C.get("brain.pick_skills", True) else router.schemas())
                         if o["function"]["name"] != "plan_steps"]
                yield from _work(msgs, tools, chat, confirm, local, sub)
                st["skills"] += sub["skills"]
                said = " ".join(strip_think(sub["answer"]).split())
                results.append(f"{i}. {step}: " + (said[:300] or "; ".join(f"{n} -> {' '.join(str(r).split())[:160]}" for n, _, r in sub["skills"]) or "nothing happened"))
                parts.append(f"{i}. {step}: {said[:400]}")
            st["answer"] = "I did it in steps:\n" + "\n".join(parts)
    except brain.BrainError as e:
        log.error("brain error: %s", e); history.add_actions(summarise_actions(st["skills"])); yield "error", str(e); return
    except Exception as e:
        log.exception("turn failed"); history.add_actions(summarise_actions(st["skills"])); yield "error", f"Something went wrong: {e}"; return
    answer = strip_think(st["answer"]).strip()
    if not answer:                                    # the brain gave nothing back: say what happened rather than nothing
        if st["skills"]:
            n, _, r = st["skills"][-1]
            answer = " ".join(str(r).split())[:600]
        else: answer = "Sorry, my brain didn't give me an answer that time. Could you ask again, maybe a bit more simply?"
        yield "text", answer
    history.add_actions(summarise_actions(st["skills"]))
    history.add("assistant", answer)
    yield "done", answer
