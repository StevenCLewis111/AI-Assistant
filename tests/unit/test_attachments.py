"""Pictures and documents: looked at by the eyes brain (a pretend Ollama here), read, put into the message; phone uploads."""
import os, json, base64, threading, http.server, urllib.request
import pytest
import config as C, router, assistant, attachments as A, local_ai

router.load_all()

class FakeEyes(http.server.BaseHTTPRequestHandler):
    seen = []
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); FakeEyes.seen.append(body)
        out = {"message": {"role": "assistant", "content": "A cartoon yellow mouse with red cheeks (Pikachu) on a green field."}, "done": True}
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(json.dumps(out).encode())

@pytest.fixture
def eyes(monkeypatch, tmp_path):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeEyes); threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(local_ai, "running", lambda: True); monkeypatch.setattr(local_ai, "has", lambda m: m == "gemma3:4b")
    monkeypatch.setattr(local_ai, "base", lambda: f"http://127.0.0.1:{s.server_address[1]}")
    monkeypatch.setattr(A, "uploads", lambda: (tmp_path / "up").mkdir(exist_ok=True) or str(tmp_path / "up"))
    FakeEyes.seen.clear(); yield tmp_path; s.shutdown()

def picture(path):
    from PIL import Image
    Image.new("RGB", (3000, 2000), (250, 220, 40)).save(path); return str(path)

def test_picture_goes_into_the_message(eyes):
    p = picture(eyes / "pika.png")
    text = A.expand("what pokemon is this?", [p])
    assert "Pikachu" in text and f"[Picture attached: {p}]" in text
    sent = FakeEyes.seen[0]
    assert sent["model"] == "gemma3:4b" and "what pokemon is this?" in sent["messages"][0]["content"]
    from PIL import Image; import io
    assert max(Image.open(io.BytesIO(base64.b64decode(sent["messages"][0]["images"][0]))).size) == 1280    # made smaller first

def test_documents_are_read(tmp_path):
    import docx
    d = docx.Document(); d.add_paragraph("Shopping list: milk, eggs."); t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text = "Pokémon"; t.rows[0].cells[1].text = "S01"; d.save(tmp_path / "list.docx")
    out = A.read(str(tmp_path / "list.docx")); assert "milk, eggs" in out and "Pokémon | S01" in out
    (tmp_path / "n.txt").write_text("hello\n\n\n\nworld"); assert A.read(str(tmp_path / "n.txt")) == "hello\n\nworld"
    from pypdf import PdfWriter
    w = PdfWriter(); w.add_blank_page(100, 100); w.write(str(tmp_path / "scan.pdf"))
    assert "no text" in A.read(str(tmp_path / "scan.pdf"))

def test_respond_with_an_attachment(eyes):
    p = picture(eyes / "p.png"); got = []
    def brain_(messages, tools): got.append(messages[-1]["content"]); yield "text", "That's Pikachu!"; yield "done", "stop"
    events = list(assistant.respond("who is this", brain_chat=brain_, attachments=[p]))
    assert ("done", "That's Pikachu!") in events and "Pikachu" in got[0] and any(k == "tool" and v["name"] == "look_at_picture" for k, v in events)

def test_phone_upload_then_chat(eyes, monkeypatch):
    from tests.unit.test_phone import free_port
    import phone_server
    C.set("phone.network", "tailscale"); C.set("phone.port", free_port()); C.set("phone.token", "")
    monkeypatch.setattr(phone_server, "tailscale_name", lambda: "pc"); phone_server._fails.clear(); phone_server.start()
    try:
        url, key = f"http://127.0.0.1:{C.get('phone.port')}", C.get("phone.token")
        data = open(picture(eyes / "x.png"), "rb").read()
        req = urllib.request.Request(url + "/api/upload", data=data, headers={"Authorization": "Bearer " + key, "X-Filename": "my%20photo.png"})
        up = json.load(urllib.request.urlopen(req)); assert up["name"] == "my photo.png" and os.path.isfile(up["path"])
        seen = []
        monkeypatch.setattr(assistant, "respond", lambda text, confirm=None, attachments=None: iter([("done", f"{text}|{len(attachments)}")]) if not seen.append(attachments) else None)
        body = json.dumps({"text": "", "attachments": [up["path"], "C:\\\\Windows\\\\win.ini"]}).encode()
        r = urllib.request.urlopen(urllib.request.Request(url + "/api/chat", data=body, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}))
        lines = [json.loads(l) for l in r.read().decode().splitlines() if l.strip()]
        assert seen[0] == [up["path"]]                                     # only files the phone uploaded, never other paths
        assert any("What's this?|1" in json.dumps(l) for l in lines)
    finally: phone_server.stop()
