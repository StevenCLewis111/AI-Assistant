"""Telling her she got it wrong: she can see what she did last turn, the skills to fix it are still offered, and she's told how to fix it."""
import os
import assistant, history, router
import config as C

router.load_all()

def recorder(script):
    """a pretend brain that replays one list of events per call and records what it was given"""
    seen = []
    def chat(messages, tools=None):
        seen.append({"messages": [dict(m) for m in messages], "tools": [t["function"]["name"] for t in (tools or [])]})
        yield from script[len(seen) - 1]
    return chat, seen

def test_a_correction_sees_what_she_did_and_can_undo_and_redo(isolated, monkeypatch):
    C.set("brain.engine", "ollama")                                    # a local brain: she's only offered some skills
    f = isolated / "Downloads" / "holiday.jpg"; f.write_bytes(b"x")
    chat, seen = recorder([[("tool_call", {"id": "c1", "name": "rename_item", "args": {"path": str(f), "new_name": "Beach"}}), ("done", "tool_calls")],
                           [("text", "Renamed it to Beach.jpg."), ("done", "stop")]])
    list(assistant.respond("rename the holiday picture in downloads", confirm=lambda q: True, brain_chat=chat))
    assert os.path.exists(isolated / "Downloads" / "Beach.jpg")

    chat2, seen2 = recorder([[("text", "Sorry, I'll put it back."), ("done", "stop")]])
    list(assistant.respond("no that's wrong, I wanted it called Mexico 2025", brain_chat=chat2))
    first = seen2[0]
    # she can see what she did, with the real path and the result
    msgs = first["messages"]
    call = next(m for m in msgs if m.get("tool_calls"))                 # what she did, as the skill call it really was
    assert call["tool_calls"][0]["function"]["name"] == "rename_item" and "holiday.jpg" in call["tool_calls"][0]["function"]["arguments"]
    result = msgs[msgs.index(call) + 1]
    assert result["role"] == "tool" and "Done" in result["content"]
    assert not any("Skills I used" in (m.get("content") or "") for m in msgs)
    # the skills to fix it are still on offer, though "no that's wrong" names none of them
    assert {"rename_item", "undo_last_organize"} <= set(first["tools"])
    # and she's told she's being corrected
    assert "correcting what you did" in first["messages"][0]["content"]

def test_an_ordinary_follow_up_isnt_treated_as_a_correction():
    chat, seen = recorder([[("text", "Hi!"), ("done", "stop")]])
    list(assistant.respond("what's the weather like", brain_chat=chat))
    assert "correcting what you did" not in seen[0]["messages"][0]["content"]

def test_the_phone_still_only_sees_the_conversation():
    history.add("user", "hi"); history.add_actions('[{"name": "get_time", "args": {}, "result": "It\'s noon"}]'); history.add("assistant", "It's noon.")
    assert history.recent(10) == [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "It's noon."}]
    b = history.for_brain(10)
    assert [m["role"] for m in b] == ["user", "assistant", "tool", "assistant"] and b[-1]["content"] == "It's noon."
    assert b[1]["tool_calls"][0]["function"]["name"] == "get_time" and b[2]["content"] == "It's noon"
    assert history.recent_skills() == ["get_time"]

def test_picking_uses_the_message_before():
    names = [s["function"]["name"] for s in router.pick("no, the mkv one", context="convert my video to mp4")]
    assert "convert_file" in names

def test_she_doesnt_loop_on_the_same_skill():
    """the transcript: 'Let me fix that' + the same call, over and over"""
    runs = []
    router.TOOLS["get_time"]["fn"], real = (lambda: runs.append(1) or "It's noon"), router.TOOLS["get_time"]["fn"]
    try:
        n = [0]
        def chat(messages, tools=None):
            n[0] += 1
            if tools: yield "tool_call", {"id": str(n[0]), "name": "get_time", "args": {}}; yield "done", "tool_calls"
            else: yield "text", "It's noon, and doing it again won't change that."; yield "done", "stop"
        events = list(assistant.respond("what time is it", brain_chat=chat))
        assert len(runs) == 1 and len([e for e in events if e[0] == "tool"]) == 1
        assert events[-1] == ("done", "It's noon, and doing it again won't change that.")
    finally: router.TOOLS["get_time"]["fn"] = real

def test_a_blank_answer_says_what_happened():
    def chat(messages, tools=None):
        if messages[-1]["role"] == "tool": yield "done", "stop"; return
        yield "tool_call", {"id": "1", "name": "get_time", "args": {}}; yield "done", "tool_calls"
    events = list(assistant.respond("what time is it", brain_chat=chat))
    assert events[-1][0] == "done" and events[-1][1]
    def nothing(messages, tools=None): yield "done", "stop"
    assert "didn't give me an answer" in list(assistant.respond("hm", brain_chat=nothing))[-1][1]

def test_a_copied_note_is_never_shown_as_her_words():
    def chat(messages, tools=None):
        yield "text", "All renamed!\n\n[Skills I used for this: name_seasons_and_episodes(folder=\"F:\\x\") -> Done]"; yield "done", "stop"
    assert list(assistant.respond("thanks", brain_chat=chat))[-1][1] == "All renamed!"

def test_saying_it_isnt_done_yet_isnt_a_false_claim():
    def chat(messages, tools=None):
        yield "text", "No, I haven't done it yet. Would you like me to rename them now?"; yield "done", "stop"
    events = list(assistant.respond("did you do it", brain_chat=chat))
    assert "Hold on" not in "".join(v for k, v in events if k == "text")
