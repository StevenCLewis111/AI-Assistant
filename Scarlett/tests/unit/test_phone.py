"""The phone link: the app's files, the pairing key, streamed answers, 'Allow this?' answered on the phone, and lock-out."""
import json, socket, threading, urllib.request, urllib.error
import pytest
import config as C, brain, router, phone_server, assistant

router.load_all()

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

@pytest.fixture
def phone(monkeypatch):
    C.set("phone.network", "tailscale"); C.set("phone.port", free_port()); C.set("phone.token", "")
    monkeypatch.setattr(phone_server, "tailscale_name", lambda: "my-pc.tail1234.ts.net")
    phone_server._fails.clear(); phone_server.start()
    yield f"http://127.0.0.1:{C.get('phone.port')}"
    phone_server.stop()

def call(url, body=None, key=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
    return urllib.request.urlopen(req, timeout=10)

def test_serves_the_app_without_a_key(phone):
    html = call(phone + "/").read().decode()
    assert "<title>The Scarlett Witch</title>" in html and "/app.js" in html
    assert call(phone + "/manifest.webmanifest").headers["Content-Type"] == "application/manifest+json"
    assert call(phone + "/fonts/CourierPrime-Bold.ttf").status == 200
    for sneaky in ("/../config/settings.json", "/..%2fconfig/settings.json", "/fonts/../../config/settings.json"):
        with pytest.raises(urllib.error.HTTPError) as e: call(phone + sneaky)
        assert e.value.code == 404

def test_api_needs_the_pairing_key(phone):
    with pytest.raises(urllib.error.HTTPError) as e: call(phone + "/api/status")
    assert e.value.code == 401
    with pytest.raises(urllib.error.HTTPError) as e: call(phone + "/api/status", key="wrong")
    assert e.value.code == 401
    s = json.load(call(phone + "/api/status", key=C.get("phone.token")))
    assert s["name"] == "The Scarlett Witch" and "lock_pc" in s["skills"]

def test_pairing_link_carries_the_key(phone):
    assert phone_server.pairing_link() == f"https://my-pc.tail1234.ts.net/#pair={C.get('phone.token')}"
    old = C.get("phone.token"); phone_server.token(new=True)
    with pytest.raises(urllib.error.HTTPError): call(phone + "/api/status", key=old)

def test_streamed_answer(phone, monkeypatch):
    def fake(messages, tools=None):
        if messages[-1]["role"] == "tool": yield "text", "It's "; yield "text", "noon."; yield "done", "stop"
        else: yield "tool_call", {"id": "1", "name": "get_time", "args": {}}; yield "done", "tool_calls"
    monkeypatch.setattr(brain, "chat", fake)
    heard = []; phone_server.listeners.append(lambda q, a: heard.append((q, a)))
    lines = [json.loads(l) for l in call(phone + "/api/chat", {"text": "time?"}, C.get("phone.token"))]
    assert [t for t in (l["type"] for l in lines) if t != "text"] == ["tool", "result", "done"] and lines[-1]["text"] == "It's noon."
    assert "".join(l["text"] for l in lines if l["type"] == "text") == "It's noon."
    assert heard == [("time?", "It's noon.")]; phone_server.listeners.clear()

def test_slash_commands_work_from_the_phone(phone):
    lines = [json.loads(l) for l in call(phone + "/api/chat", {"text": "/skills"}, C.get("phone.token"))]
    assert lines[0]["type"] == "command" and "lock_pc" in lines[0]["text"]

@pytest.mark.parametrize("answer", [True, False])
def test_allow_this_is_answered_on_the_phone(phone, monkeypatch, answer):
    ran = []
    @router.tool("zap_test", "test only", dangerous=True)
    def zap_test(): ran.append(1); return "zapped"
    def fake(messages, tools=None):
        if messages[-1]["role"] == "tool": yield "text", messages[-1]["content"]; yield "done", "stop"
        else: yield "tool_call", {"id": "1", "name": "zap_test", "args": {}}; yield "done", "tool_calls"
    monkeypatch.setattr(brain, "chat", fake)
    key = C.get("phone.token"); events = []
    for raw in call(phone + "/api/chat", {"text": "zap it"}, key):
        ev = json.loads(raw); events.append(ev)
        if ev["type"] == "confirm":
            assert ev["question"] == "test only?"
            threading.Thread(target=lambda: call(phone + "/api/confirm", {"id": ev["id"], "yes": answer}, key)).start()
    assert events[-1]["text"] == ("zapped" if answer else "The user pressed No on \"Allow this?\", so it wasn't done.")
    assert ran == ([1] if answer else [])
    router.TOOLS.pop("zap_test")

def test_too_many_wrong_keys_locks_out(phone):
    codes = []
    for _ in range(12):
        try: call(phone + "/api/status", key="guess")
        except urllib.error.HTTPError as e: codes.append(e.code)
    assert codes[:10] == [401] * 10 and codes[-1] == 429

def test_tailscale_mode_listens_only_on_this_pc(phone):
    assert phone_server._server.server_address[0] == "127.0.0.1"

def test_avatar_colours_are_saved_on_the_pc(phone):
    assert b"window.Avatar" in call(phone + "/avatar.js").read()
    key = C.get("phone.token")
    r = json.load(call(phone + "/api/avatar", {"look": {"hair": "#d9a441", "eyes": "red; drop", "skin": "#f7d9c4", "hat": "beanie"},
                                                          "saved": {"Cosy": {"top": "hoodie"}}}, key))
    assert r["look"] == {"hair": "#d9a441", "skin": "#f7d9c4", "hat": "beanie"} and C.get("avatar.look") == r["look"]
    assert r["saved"] == {"Cosy": {"top": "hoodie"}}
    assert b"Avatar.OPTIONS" in call(phone + "/creator.js").read() and b"Create-a-" in call(phone + "/creator.html").read()
    assert json.load(call(phone + "/api/status", key=key))["avatar"]["look"]["hair"] == "#d9a441"
    with pytest.raises(urllib.error.HTTPError) as e: call(phone + "/api/avatar", {"look": {"hair": "#000000"}}, "wrong")
    assert e.value.code == 401

def test_status_lists_background_jobs(phone):
    import jobs
    j = jobs.submit("demo → mp3", lambda job: setattr(job, "message", "demo.mp3, 1 MB") or "x"); jobs.wait(j, 5)
    s = json.load(call(phone + "/api/status", key=C.get("phone.token")))
    assert any(x["id"] == j.id and x["status"] == "done" and x["message"] == "demo.mp3, 1 MB" for x in s["jobs"])

def test_avatar_look_is_cleaned_and_saved_looks_kept():
    import phone_server as P
    clean = P.clean_look({"hair": "#ABCDEF", "hairStyle": "bob", "height": 7, "bad key": 1, "x": "<script>", "ok": True, "nan": float("nan")})
    assert clean == {"hair": "#ABCDEF", "hairStyle": "bob", "height": 1.0}
    assert P.clean_look("nope") == {}

def test_change_my_look_skill():
    import router, config as C
    router.load_all()
    out = router.run("change_my_look", {"changes": {"hairStyle": "bun", "glasses": "round", "evil": "<b>"}})
    assert "hairStyle" in out and C.get("avatar.look")["glasses"] == "round" and "evil" not in C.get("avatar.look")
    router.run("change_my_look", {"changes": {}, "reset": True}); assert C.get("avatar.look") == {}

def test_3d_model_upload_and_download(phone):
    import phone_server as P
    key = C.get("phone.token")
    with pytest.raises(urllib.error.HTTPError) as e: call(phone + "/api/model", key=key)
    assert e.value.code == 404
    glb = b"glTF" + (2).to_bytes(4, "little") + (28).to_bytes(4, "little") + b"\0" * 16
    req = urllib.request.Request(phone + "/api/model", data=glb, method="POST", headers={"Authorization": "Bearer " + key})
    assert json.load(urllib.request.urlopen(req))["model"]["size"] == len(glb)
    assert call(phone + "/api/model", key=key).read() == glb and C.get("avatar.mode") == "3d"
    assert json.load(call(phone + "/api/status", key=key))["avatar"]["model"]["size"] == len(glb)
    bad = urllib.request.Request(phone + "/api/model", data=b"not a model at all....", method="POST", headers={"Authorization": "Bearer " + key})
    with pytest.raises(urllib.error.HTTPError) as e: urllib.request.urlopen(bad)
    assert e.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as e: call(phone + "/api/model")             # no key: no model
    assert e.value.code == 401
    urllib.request.urlopen(urllib.request.Request(phone + "/api/model", data=b"", method="POST", headers={"Authorization": "Bearer " + key}))
    assert P.model_info() is None and C.get("avatar.mode") == "cartoon"

def test_use_3d_model_skill_finds_the_newest_download(isolated):
    import router, phone_server as P
    router.load_all()
    assert "couldn't find" in router.run("use_3d_model", {})
    glb = b"glTF" + (2).to_bytes(4, "little") + (28).to_bytes(4, "little") + b"\0" * 16
    (isolated / "Downloads" / "scarlett_metaperson.glb").write_bytes(glb)
    assert "scarlett_metaperson.glb" in router.run("use_3d_model", {}) and P.model_info()["size"] == len(glb)
    assert "cartoon" in router.run("set_avatar_mode", {"mode": "cartoon"}) and C.get("avatar.mode") == "cartoon"
