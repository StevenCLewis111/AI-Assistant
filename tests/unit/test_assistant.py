"""A whole turn with a pretend brain: it asks for a skill, gets the result, then answers."""
import assistant, history, router, commands, local_ai
import config as C

router.load_all()

def fake_brain(script):
    """a brain that replays one list of events per call"""
    calls = []
    def chat(messages, tools=None):
        calls.append([dict(m) for m in messages]); yield from script[len(calls) - 1]
    return chat, calls

def test_tool_then_answer():
    chat, calls = fake_brain([[("tool_call", {"id": "c1", "name": "get_time", "args": {}}), ("done", "tool_calls")],
                              [("text", "It is "), ("text", "noon."), ("done", "stop")]])
    events = list(assistant.respond("what time is it?", brain_chat=chat))
    kinds = [k for k, _ in events]
    assert [k for k in kinds if k != "text"] == ["tool", "result", "done"] and events[-1][1] == "It is noon."     # (a short answer shows in one piece)
    assert "".join(v for k, v in events if k == "text") == "It is noon."
    assert calls[1][-1]["role"] == "tool" and calls[1][-1]["content"].startswith("It's")
    assert [m["role"] for m in history.recent(10)] == ["user", "assistant"]

def test_tool_rounds_are_limited():
    C.set("tools.max_tool_rounds", 2)
    loop = [("tool_call", {"id": "c", "name": "get_time", "args": {}}), ("done", "tool_calls")]
    chat, calls = fake_brain([loop, loop, [("text", "done"), ("done", "stop")]])
    events = list(assistant.respond("loop forever", brain_chat=chat))
    assert len(calls) == 3 and events[-1] == ("done", "done")

def test_brain_errors_become_a_message():
    import brain
    def broken(messages, tools=None):
        raise brain.BrainError("Couldn't reach the brain"); yield
    assert list(assistant.respond("hi", brain_chat=broken)) == [("error", "Couldn't reach the brain")]

def test_think_blocks_are_hidden_even_when_split():
    f = assistant.ThinkFilter()
    shown = "".join(f.feed(p) for p in ["Hi <thi", "nk>secret pl", "an</thi", "nk>there", " friend"]) + f.flush()
    assert shown == "Hi there friend"

def test_commands():
    assert "Commands" in commands.handle("/help") and commands.handle("hello") is None
    assert commands.handle("/quit") is commands.QUIT
    assert "ollama" in commands.handle("/engine ollama").lower() and C.get("brain.engine") == "ollama"

def test_ollama_start_and_download(monkeypatch):
    """the local brain: running, model check and a download with progress, against a pretend Ollama"""
    import json, threading, http.server
    pulled = []
    class FakeOllama(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            body = {"/api/version": {"version": "0.13"}, "/api/tags": {"models": [{"name": m} for m in pulled]}}[self.path]
            self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(body).encode())
        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200); self.end_headers()
            for ev in ({"status": "pulling"}, {"total": 100, "completed": 50}, {"status": "success"}):
                self.wfile.write((json.dumps(ev) + "\n").encode())
            pulled.append(req["model"])
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama); threading.Thread(target=s.serve_forever, daemon=True).start()
    C.set("brain.ollama_url", f"http://127.0.0.1:{s.server_address[1]}/v1"); C.set("brain.model", "llama3.2:3b")
    heard = []
    assert local_ai.running() and not local_ai.has("llama3.2:3b")
    assert local_ai.ensure(heard.append) == "llama3.2:3b ready"
    assert pulled == ["llama3.2:3b"] and any("downloading" in h for h in heard) and local_ai.has("llama3.2:3b")
    s.shutdown()

def test_ollama_missing_is_explained(monkeypatch):
    C.set("brain.ollama_url", "http://127.0.0.1:9/v1")
    monkeypatch.setattr(local_ai, "find_exe", lambda: None)
    try: local_ai.start(); assert False
    except local_ai.NotInstalled as e: assert "ollama.com" in str(e)
