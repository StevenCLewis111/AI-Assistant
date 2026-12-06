"""Qwen3 'thinking' brains reason before answering and the reasoning arrives with only a closing </think>.
None of it should reach the screen, her voice, the history, or the "you said it was done" checker."""
import assistant, history, brain
import config as C

def brain_says(*pieces, calls=None):
    def chat(messages, tools=None):
        for p in pieces: yield "text", p
        yield "done", "stop"
    return chat

REASONING = ("Okay, let's see. Steve wants to rename folders. I renamed them already? No. "
             "So I should call clean_folder_names and then say it's done.\n</think>\n\n")

def test_an_unknown_model_is_held_back_until_its_thinking_ends():
    C.set("brain.think_mode", {})
    events = list(assistant.respond("rename my folders", brain_chat=brain_says(REASONING[:60], REASONING[60:], "Which folder do you mean?")))
    shown = "".join(v for k, v in events if k == "text")
    assert shown == "Which folder do you mean?"
    assert "Hold on" not in shown                                      # "renamed" in the reasoning didn't set off the checker
    assert history.recent(2)[-1]["content"] == "Which folder do you mean?"
    assert C.get("brain.think_mode")[C.get("brain.model")] == "separate"   # next time Ollama hands the thinking over separately

def test_a_model_that_doesnt_think_is_learned_and_then_streams():
    C.set("brain.think_mode", {})
    list(assistant.respond("hi", brain_chat=brain_says("Hello ", "there.")))
    assert C.get("brain.think_mode")[C.get("brain.model")] == "none"
    long = "Here's what I found in your Videos folder: three shows, two movies and a few odd files I couldn't place. "
    events = list(assistant.respond("hi", brain_chat=brain_says(long, long, "And ", "more.")))
    texts = [v for k, v in events if k == "text"]
    assert texts[-2:] == ["And ", "more."] and "".join(texts) == long * 2 + "And more."     # streams once it's clearly an answer

def test_a_leak_on_a_streaming_model_is_still_cut_and_then_held_next_time():
    C.set("brain.think_mode", {C.get("brain.model"): "separate"})
    events = list(assistant.respond("hi", brain_chat=brain_says(REASONING, "Hi Steve!")))
    assert "".join(v for k, v in events if k == "text") == "Hi Steve!"
    assert C.get("brain.think_mode")[C.get("brain.model")] == "hold"

def test_proper_think_tags_still_work_when_held():
    C.set("brain.think_mode", {})
    events = list(assistant.respond("hi", brain_chat=brain_says("<think>hmm, ", "done it</think>", "Hi!")))
    assert "".join(v for k, v in events if k == "text") == "Hi!"

def test_old_answers_saved_with_reasoning_are_cleaned_for_the_brain():
    history.add("user", "hi"); history.add("assistant", "lots of reasoning " * 200 + "</think>\n\nHello!")
    assert history.for_brain(5)[-1]["content"] == "Hello!"

def test_ollama_thinking_field_stays_off_screen():
    lines = ['{"message":{"thinking":"hmm"}}', '{"message":{"content":"Hi"}}', '{"done":true}']
    assert list(brain.parse_ollama_stream(lines)) == [("thinking", "hmm"), ("text", "Hi"), ("done", "stop")]

def test_a_crashed_brain_gets_one_more_go(monkeypatch):
    tries = []
    def flaky(messages, tools):
        tries.append(1)
        if len(tries) == 1: raise brain.BrainError("The brain said no (500): wsarecv: An existing connection was forcibly closed by the remote host.")
        yield "text", "ok"; yield "done", "stop"
    monkeypatch.setattr(brain, "_ollama", flaky); monkeypatch.setattr(brain.time if hasattr(brain, "time") else __import__("time"), "sleep", lambda s: None)
    assert list(brain.chat([{"role": "user", "content": "hi"}])) == [("text", "ok"), ("done", "stop")]

def test_a_brain_that_keeps_crashing_is_explained(monkeypatch):
    def broken(messages, tools):
        raise brain.BrainError("The brain said no (500): forcibly closed by the remote host")
        yield
    monkeypatch.setattr(brain, "_ollama", broken); monkeypatch.setattr(__import__("time"), "sleep", lambda s: None)
    try: list(brain.chat([{"role": "user", "content": "hi"}])); assert False
    except brain.BrainError as e: assert "graphics card" in str(e) and "/clear" in str(e)

UNTAGGED = ("Okay, let me try to figure out what the user needs here. They want me to go into the folder and rename the "
            "season folders. First, I need to check what tools I have. The function name_seasons_and_episodes takes a folder "
            "path and options for episodes and seasons. Wait, the user's example shows the season folder names. So the "
            "parameters should be seasons true. Let me check the function's parameters again. The")

def test_reasoning_with_no_tags_is_hidden_and_she_is_asked_again():
    C.set("brain.think_mode", {})
    calls = []
    def chat(messages, tools=None):
        calls.append(messages)
        if len(calls) == 1:
            for i in range(0, len(UNTAGGED), 40): yield "text", UNTAGGED[i:i + 40]
            yield "done", "length"
        else: yield "text", "Which folder should I start with?"; yield "done", "stop"
    events = list(assistant.respond("rename the season folders", brain_chat=chat))
    shown = "".join(v for k, v in events if k == "text")
    assert shown == "Which folder should I start with?" and "Hold on" not in shown
    assert "thinking out loud" in calls[1][-1]["content"]

def test_reasoning_before_a_skill_is_dropped_and_the_skill_runs():
    def chat(messages, tools=None):
        if messages[-1]["role"] == "tool": yield "text", "It's noon."; yield "done", "stop"; return
        yield "text", UNTAGGED; yield "tool_call", {"id": "1", "name": "get_time", "args": {}}; yield "done", "tool_calls"
    events = list(assistant.respond("what time is it", brain_chat=chat))
    assert "".join(v for k, v in events if k == "text") == "It's noon."
    assert ("tool", {"name": "get_time", "args": {}}) in events

def test_a_normal_answer_starting_with_okay_is_shown():
    events = list(assistant.respond("thanks", brain_chat=brain_says("Okay, you're welcome! Anything else?")))
    assert "".join(v for k, v in events if k == "text") == "Okay, you're welcome! Anything else?"

def test_reasoning_that_runs_out_of_room_still_gets_the_job_done(isolated):
    """Steve's request from the transcript: she works out the right skill while thinking out loud, then runs out of room"""
    import os
    fam = isolated / "Downloads" / "Family"
    os.makedirs(fam / "Rugrats" / "Season 2"); open(fam / "Rugrats" / "Season 2" / "rugrats.2x05.avi", "wb").close()
    asked = (f"look in {fam} and make sure they all follow this example format. Aaahh!!! Real Monsters\\Aaahh!!! Real Monsters "
             "Season 1\\Aaahh!!! Real Monsters S01E01 tell me which ones do not meet this standard of naming")
    thought = ("Okay, let me try to figure out what the user needs. They want me to check the folders. The function "
               "name_seasons_and_episodes renames things, but the user only wants a check, so check_show_names is the right "
               "one. The folder parameter should be the Family folder. Wait, the user also gave an example. So I should call "
               "check_show_names with the folder. Let me check the parameters again. The")
    calls = []
    def chat(messages, tools=None):
        calls.append([dict(m) for m in messages])
        if messages[-1]["role"] == "tool": yield "text", "3 shows don't follow it: Rugrats needs its season folder and episodes renamed."; yield "done", "stop"; return
        yield "text", thought; yield "done", "length"
    events = list(assistant.respond(asked, brain_chat=chat))
    assert ("tool", {"name": "check_show_names", "args": {"folder": str(fam)}}) in events
    result = next(v for k, v in events if k == "result")["result"]
    assert "Rugrats" in result and "should be" in result
    assert "tangled" not in "".join(v for k, v in events if k == "text")

def test_salvage_needs_a_real_folder_and_a_named_skill():
    offered = [{"function": {"name": "check_show_names", "parameters": {"type": "object", "properties": {"folder": {"type": "string"}}, "required": ["folder"]}}}]
    assert assistant.salvage("Okay, the user wants something. I should call check_show_names.", "check Z:\\Nope\\Gone please", offered) is None
    assert assistant.salvage("Okay, the user wants something vague.", "hi", offered) is None
