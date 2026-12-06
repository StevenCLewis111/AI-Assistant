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
    earlier = [m["content"] for m in first["messages"] if m["role"] == "assistant"][-1]
    assert "[Skills I used for this: rename_item(" in earlier and "holiday.jpg" in earlier and "Done" in earlier
    # the skills to fix it are still on offer, though "no that's wrong" names none of them
    assert {"rename_item", "undo_last_organize"} <= set(first["tools"])
    # and she's told she's being corrected
    assert "correcting what you did" in first["messages"][0]["content"]

def test_an_ordinary_follow_up_isnt_treated_as_a_correction():
    chat, seen = recorder([[("text", "Hi!"), ("done", "stop")]])
    list(assistant.respond("what's the weather like", brain_chat=chat))
    assert "correcting what you did" not in seen[0]["messages"][0]["content"]

def test_the_phone_still_only_sees_the_conversation():
    history.add("user", "hi"); history.add_actions("get_time() -> It's noon"); history.add("assistant", "It's noon.")
    assert history.recent(10) == [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "It's noon."}]
    assert history.for_brain(10)[-1]["content"].endswith("[Skills I used for this: get_time() -> It's noon]")
    assert history.recent_skills() == ["get_time"]

def test_picking_uses_the_message_before():
    names = [s["function"]["name"] for s in router.pick("no, the mkv one", context="convert my video to mp4")]
    assert "convert_file" in names
