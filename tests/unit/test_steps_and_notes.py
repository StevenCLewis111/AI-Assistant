"""Big jobs are split into steps that run one at a time with a short conversation each; older turns are condensed."""
import os
import assistant, history, router
import config as C

router.load_all()
BIG = (r"now find any missing episodes in F:\Videos\Family. then rename the files that are still mislabeled. "
       r"also locate all image files, .nfo files and metadata folders and put them in F:\delete")

def test_a_big_request_is_planned_then_done_step_by_step():
    seen = []
    def chat(messages, tools=None):
        seen.append(([dict(m) for m in messages], [t["function"]["name"] for t in tools or []]))
        if len(seen) == 1:
            yield "tool_call", {"id": "p", "name": "plan_steps", "args": {"steps": ["Find missing episodes", "Move pictures to F:\\delete"]}}
            yield "done", "tool_calls"
        elif messages[-1]["role"] == "tool": yield "text", "Done that."; yield "done", "stop"
        else: yield "tool_call", {"id": str(len(seen)), "name": "get_time", "args": {}}; yield "done", "tool_calls"
    events = list(assistant.respond(BIG, brain_chat=chat))
    assert "plan_steps" in seen[0][1] and "several parts" in seen[0][0][0]["content"]
    text = "".join(v for k, v in events if k == "text")
    assert "Here's my plan:" in text and "Step 1 of 2" in text and "Step 2 of 2" in text
    step2 = [m for m, _ in seen if "Now do ONLY step 2" in m[0]["content"]][0]
    assert len(step2) == 2 and "1. Find missing episodes: Done that." in step2[0]["content"]     # short and fresh, with step 1's result
    assert all("plan_steps" not in t for m, t in seen[1:])
    assert events[-1][0] == "done" and "I did it in steps" in events[-1][1]

def test_a_short_request_isnt_offered_planning():
    seen = []
    def chat(messages, tools=None): seen.append([t["function"]["name"] for t in tools or []]); yield "text", "Hi!"; yield "done", "stop"
    list(assistant.respond("open my downloads", brain_chat=chat))
    assert "plan_steps" not in seen[0]

def test_older_turns_are_condensed_into_notes():
    for i in range(6):
        history.add("user", f"rename the season folders in F:\\Videos\\Series\\Cartoons\\Family number {i}")
        history.add_actions(f"name_seasons_and_episodes(folder='F:\\\\Videos\\\\Series\\\\Cartoons\\\\Family') -> Done: renamed {i} season folder(s)")
        history.add("assistant", "Okay, let me think about this for a long time. " * 30 + "</think>Done!")
    n = history.notes(skip_last=4)
    assert "Folder we've been working in: F:\\Videos\\Series\\Cartoons\\Family" in n
    assert "- Asked: rename the season folders" in n and "Did: name_seasons_and_episodes" in n and "think about this" not in n
    assert "number 5" not in n                                     # the last turns are given in full instead
    assert len([m for m in history.for_brain(4) if m["role"] in ("user", "assistant") and not m.get("tool_calls")]) == 4

def test_settings_from_before_see_fewer_messages_in_full():
    assert C._upgrade({"history_turns": 16})["history_turns"] == 6
