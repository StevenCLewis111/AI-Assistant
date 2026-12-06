"""The real HTTP path, against a pretend llama-server on this PC that streams like the real one (a skill call, then an answer)."""
import json, threading, http.server
import pytest
import config as C, assistant, router

router.load_all()

class FakeLlama(http.server.BaseHTTPRequestHandler):
    seen = []
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); FakeLlama.seen.append(body)
        has_tool_result = any(m["role"] == "tool" for m in body["messages"])
        if has_tool_result:
            chunks = [{"choices": [{"delta": {"content": "Your PC is fine."}}]}, {"choices": [{"delta": {}, "finish_reason": "stop"}]}]
        else:
            chunks = [{"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c9", "function": {"name": "system_status", "arguments": ""}}]}}]},
                      {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": "{}"}}]}}]},
                      {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]}]
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for c in chunks: self.wfile.write(f"data: {json.dumps(c)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")

@pytest.fixture
def server():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeLlama); t = threading.Thread(target=s.serve_forever, daemon=True); t.start()
    C.set("brain.engine", "llama"); C.set("brain.url", f"http://127.0.0.1:{s.server_address[1]}/v1"); FakeLlama.seen.clear()
    yield s
    s.shutdown()

def test_full_turn_over_http(server):
    events = list(assistant.respond("how's my pc?"))
    assert ("done", "Your PC is fine.") in events and any(k == "tool" and v["name"] == "system_status" for k, v in events)
    first = FakeLlama.seen[0]
    assert first["stream"] is True and first["tools"] and first["chat_template_kwargs"] == {"enable_thinking": False}
    assert first["messages"][0]["role"] == "system" and "Scarlett" in first["messages"][0]["content"]

def test_unreachable_brain_says_so():
    C.set("brain.engine", "llama"); C.set("brain.url", "http://127.0.0.1:9/v1")
    events = list(assistant.respond("hello"))
    assert events[0][0] == "error" and "Couldn't reach the brain" in events[0][1]

class FakeOllama(http.server.BaseHTTPRequestHandler):
    """Ollama's own /api/chat: newline-delimited JSON, tool calls with arguments as objects"""
    seen = []
    def log_message(self, *a): pass
    def do_POST(self):
        assert self.path == "/api/chat"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); FakeOllama.seen.append(body)
        if any(m["role"] == "tool" for m in body["messages"]):
            lines = [{"message": {"role": "assistant", "content": "Opened "}, "done": False},
                     {"message": {"role": "assistant", "content": "File Explorer."}, "done": False}, {"done": True, "done_reason": "stop"}]
        else:
            lines = [{"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "open_folder_or_file",
                      "arguments": {"path": "documents"}}}]}, "done": False}, {"done": True, "done_reason": "stop"}]
        self.send_response(200); self.send_header("Content-Type", "application/x-ndjson"); self.end_headers()
        for l in lines: self.wfile.write((json.dumps(l) + "\n").encode())

def test_ollama_spoken_to_directly(monkeypatch):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama); threading.Thread(target=s.serve_forever, daemon=True).start()
    import local_ai; monkeypatch.setattr(local_ai, "running", lambda: True)
    C.set("brain.engine", "ollama"); C.set("brain.ollama_url", f"http://127.0.0.1:{s.server_address[1]}/v1"); FakeOllama.seen.clear()
    opened = []
    import tools.apps as A; monkeypatch.setattr(A, "_open", lambda p: opened.append(p)) if hasattr(A, "_open") else None
    events = list(assistant.respond("open my file explorer"))
    first, second = FakeOllama.seen[0], FakeOllama.seen[1]
    assert first["options"]["num_ctx"] >= 8192 and first["think"] is False
    names = [t["function"]["name"] for t in first["tools"]]
    assert "open_folder_or_file" in names and len(names) <= 16                     # only the skills that fit
    assert any(k == "tool" and v["name"] == "open_folder_or_file" for k, v in events)
    call = next(m for m in second["messages"] if m.get("tool_calls"))
    assert call["tool_calls"][0]["function"]["arguments"] == {"path": "documents"}          # objects, the way Ollama wants them
    assert any(m["role"] == "tool" and m.get("tool_name") == "open_folder_or_file" for m in second["messages"])
    assert ("done", "Opened File Explorer.") in events
    s.shutdown()
