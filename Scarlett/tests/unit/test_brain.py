"""The brain's stream reading, without any model: fixed chunks in, events out."""
import json
import brain

def chunk(**delta): return json.dumps({"choices": [{"delta": delta}]})

def test_text_arrives_in_pieces():
    events = list(brain.parse_openai_stream([chunk(content="Hel"), chunk(content="lo"),
                                             json.dumps({"choices": [{"delta": {}, "finish_reason": "stop"}]})]))
    assert events == [("text", "Hel"), ("text", "lo"), ("done", "stop")]

def test_tool_call_put_back_together():
    parts = [chunk(tool_calls=[{"index": 0, "id": "c1", "function": {"name": "open_", "arguments": '{"na'}}]),
             chunk(tool_calls=[{"index": 0, "function": {"name": "app", "arguments": 'me": "Notepad"}'}}]),
             json.dumps({"choices": [{"delta": {}, "finish_reason": "tool_calls"}]})]
    events = list(brain.parse_openai_stream(parts))
    assert events == [("tool_call", {"id": "c1", "name": "open_app", "args": {"name": "Notepad"}}), ("done", "tool_calls")]

def test_bad_json_arguments_are_flagged_not_crashed():
    events = list(brain.parse_openai_stream([chunk(tool_calls=[{"index": 0, "id": "x", "function": {"name": "f", "arguments": "{oops"}}])]))
    assert events[0][1]["args"] == {"_raw": "{oops"} and events[-1] == ("done", "tool_calls")

def test_sse_lines_stop_at_done():
    lines = [b"data: {\"a\":1}\n", b"\n", b": comment\n", b"data: [DONE]\n", b"data: {\"b\":2}\n"]
    assert list(brain.sse_lines(lines)) == ['{"a":1}']

def test_anthropic_translation():
    msgs = [{"role": "system", "content": "be nice"}, {"role": "user", "content": "time?"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "t1", "type": "function", "function": {"name": "get_time", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "t1", "content": "12:00"}]
    tools = [{"type": "function", "function": {"name": "get_time", "description": "time", "parameters": {"type": "object", "properties": {}}}}]
    system, out, atools = brain.to_anthropic(msgs, tools)
    assert system == "be nice"
    assert out[1] == {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "get_time", "input": {}}]}
    assert out[2]["content"][0]["type"] == "tool_result" and atools[0]["input_schema"]["type"] == "object"
