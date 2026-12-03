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
