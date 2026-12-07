"""Steve: 'it is too hard to stop her. can I just send the next message anyway to explain while she thinks?'
A message sent while she works goes into what she's doing: she reads it at once, with what she's done so far."""
import os, threading
import assistant, brain, router, history, phone_server
import config as C

router.load_all()

def test_not_busy_means_send_normally():
    assert assistant.add_while_busy("hello") is False

def test_a_message_mid_answer_reaches_her_in_the_same_turn(isolated):
    seen = []
    def chat(messages, tools=None):
        seen.append([dict(m) for m in messages]); brain._stop["now"] = False
        if len(seen) == 1:
            yield "text", "I'll sort them by genre, starting with"
            assistant.add_while_busy("no, by rating, not genre")         # Steve types while she's writing
            if brain._stop["now"]: yield "done", "stopped"; return       # the brain stops at the next piece
            yield "text", " Action movies…"
        else:
            yield "text", "Got it, by rating then."
        yield "done", "stop"
    out = list(assistant.respond("sort my cartoons", brain_chat=chat))
    assert len(seen) == 2
    last = seen[1][-1]
    assert last["role"] == "user" and "no, by rating, not genre" in last["content"] and "while you were working" in last["content"]
    assert any(m["role"] == "assistant" and "starting with" in (m["content"] or "") for m in seen[1])   # she sees where she was
    assert "Action movies" not in "".join(v for k, v in out if k == "text")
    assert any(k == "steered" for k, _ in out)
    assert "no, by rating" in " ".join(m["content"] or "" for m in history.for_brain(6))            # it's in the history too

def test_a_skill_she_was_about_to_run_waits_for_the_message(isolated):
    f = isolated / "Downloads" / "a.txt"; f.write_text("x")
    calls = []
    def chat(messages, tools=None):
        calls.append(1); brain._stop["now"] = False
        if len(calls) == 1:
            assistant.add_while_busy("wait, call it b instead")
            yield "tool_call", {"id": "c1", "name": "rename_item", "args": {"path": str(f), "new_name": "WRONG"}}
        else:
            yield "text", "Okay."
        yield "done", "stop"
    list(assistant.respond("rename a.txt", confirm=lambda q: True, brain_chat=chat))
    assert f.exists() and not (isolated / "Downloads" / "WRONG.txt").exists()          # what she was about to do didn't happen

def test_sent_just_as_she_finished_gets_its_own_answer(isolated):
    n = []
    def chat(messages, tools=None):
        n.append(messages[-1]["content"]); brain._stop["now"] = False
        yield "text", f"answer {len(n)}"
        if len(n) == 1: assistant.add_while_busy("one more thing")
        yield "done", "stop"
    out = "".join(v for k, v in assistant.respond("first", brain_chat=chat) if k == "text")
    assert "answer 1" in out and "answer 2" in out and any("one more thing" in x for x in n)

def test_sending_instead_of_answering_allow_this_counts_as_no(isolated):
    got = {}
    ev = threading.Event(); phone_server._pending["x"] = {"event": ev, "yes": True}
    import queue; assistant._turn.acquire()
    try: assert assistant.add_while_busy("no wait")
    finally: assistant._turn.release(); assistant._take_inbox(); brain._stop["now"] = False
    assert ev.is_set() and phone_server._pending["x"]["yes"] is False
    phone_server._pending.clear()

def test_two_user_turns_in_a_row_become_one_for_claude():
    _, msgs, _ = brain.to_anthropic([{"role": "user", "content": "sort them"}, {"role": "assistant", "content": "", "tool_calls": [
        {"id": "t", "type": "function", "function": {"name": "list_folder", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "t", "content": "3 files"}, {"role": "user", "content": "by rating"}], [])
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert msgs[-1]["content"][0]["type"] == "tool_result" and msgs[-1]["content"][1]["text"] == "by rating"
