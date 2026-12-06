"""Everyday skills (memory, calculator, reminders, web pages) and the check that stops her saying 'done' when nothing was done."""
import datetime, threading, http.server, functools
import pytest
import config as C, router, assistant
from tools import everyday as E

router.load_all()

def test_memory_goes_into_her_instructions():
    assert "Remembered" in router.run("remember", {"fact": "Steve's cartoons are on F:\\Videos\\Family Series\\Cartoons"})
    assert "F:\\Videos\\Family Series\\Cartoons" in assistant.system_prompt()
    assert "Forgot 1" in router.run("forget", {"about": "cartoons"}) and "Cartoons" not in assistant.system_prompt()

@pytest.mark.parametrize("q,want", [("15% of 240", "36"), ("72 f in c", "22.2°C"), ("3.5 miles in km", "5.6327 km"), ("2^10", "1,024"),
                                    ("what is 12*(3+4)", "84"), ("__import__('os')", "couldn't")])
def test_calculator(q, want): assert want in router.run("calculate", {"expression": q})

def test_when():
    now = datetime.datetime(2026, 12, 5, 14, 0)                       # a Saturday afternoon
    assert E.parse_when("in 20 minutes", now) == datetime.datetime(2026, 12, 5, 14, 20)
    assert E.parse_when("tomorrow at 9am", now) == datetime.datetime(2026, 12, 6, 9, 0)
    assert E.parse_when("at 5", now) == datetime.datetime(2026, 12, 5, 17, 0)
    assert E.parse_when("friday at noon", now) == datetime.datetime(2026, 12, 11, 12, 0)

def test_reminders_go_off():
    heard = []; E.listeners.append(heard.append)
    try:
        assert "Timer #" in router.run("set_timer", {"length": "1 second", "label": "pasta"})
        assert "Reminder #" in router.run("set_reminder", {"when": "tomorrow at 9am", "about": "call mum"})
        assert "pasta" in router.run("list_reminders", {}) and "call mum" in router.run("list_reminders", {})
        for _ in range(40):
            if heard: break
            threading.Event().wait(0.1)
        assert heard and "pasta" in heard[0] and "Time's up" in heard[0]
        assert "pasta" not in router.run("list_reminders", {})
        assert "Cancelled 1" in router.run("cancel_reminder", {"which": "mum"})
    finally: E.listeners.remove(heard.append)

def test_read_web_page(tmp_path):
    (tmp_path / "p.html").write_text("<html><head><title>Pokémon</title><script>x()</script></head><body><p>Gotta catch 'em all.</p></body></html>")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    t = router.run("read_web_page", {"url": f"http://127.0.0.1:{srv.server_address[1]}/p.html"})
    assert t.startswith("Pokémon") and "Gotta catch 'em all." in t and "x()" not in t; srv.shutdown()

def test_she_cannot_just_say_it_is_done():
    rounds = []
    def fake_brain(messages, tools):
        rounds.append(messages[-1]["content"])
        if len(rounds) == 1: yield "text", "Done! I've rolled the dice: you got a 6."; yield "done", "stop"            # a made-up answer
        elif len(rounds) == 2: yield "tool_call", {"id": "c1", "name": "roll_dice", "args": {"dice": "1d6"}}; yield "done", "tool_calls"
        else: yield "text", "You rolled it for real this time."; yield "done", "stop"
    C.set("brain.engine", "ollama")
    events = list(assistant.respond("roll a dice", brain_chat=fake_brain))
    texts = "".join(v for k, v in events if k == "text")
    assert "Hold on: I hadn't actually done that" in texts and "Checker" in rounds[1]
    assert any(k == "tool" and v["name"] == "roll_dice" for k, v in events)

def test_real_answers_are_left_alone():
    def chatty(messages, tools): yield "text", "Hi Steve! How can I help?"; yield "done", "stop"
    events = list(assistant.respond("hello", brain_chat=chatty))
    assert not any("Hold on" in str(v) for k, v in events)
