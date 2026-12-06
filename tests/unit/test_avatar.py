"""The animated avatar (phone/avatar.js, which the PC window runs too): the shapes are sane for every look, she blinks,
talks and reacts, and the character creator's options are all usable and checked."""
import json, math
import pytest

pytest.importorskip("py_mini_racer")
import avatar as A          # ui/avatar.py (needs tkinter for the view, but Engine works without a window)

@pytest.fixture
def js():
    e = A.Engine()
    e.ev = lambda code: e.js.eval(code)
    e.get = lambda code: json.loads(e.js.eval("JSON.stringify(%s)" % code))
    return e

def run(js, seconds, start=1000.0, dt=1 / 30):
    js.ev(f"(function(){{ for (var t = {start}; t < {start + seconds}; t += {dt}) window.Avatar._step(t, {dt}); }})()")
    return start + seconds

def shapes(js, look=None):
    return js.get("window.Avatar._shapes(window.Avatar._P%s)" % ("" if look is None else ", window.Avatar.sanitize(%s)" % json.dumps(look)))

def sane(list_):
    assert list_
    for s in list_:
        assert len(s["pts"]) >= 2 and (s.get("fill") or s.get("line"))
        assert all(math.isfinite(v) and -200 < v < 800 for xy in s["pts"] for v in xy)

def test_every_state_is_drawable(js):
    run(js, 3)
    for st in ("idle", "listen", "think", "work", "speak", "happy", "error", "confirm", "wave"):
        js.ev(f"window.Avatar._S.state = '{st}'; window.Avatar.speaking({'true' if st == 'speak' else 'false'})"); run(js, 1)
        sane(shapes(js))

def test_every_option_and_preset_draws(js):
    opts = js.get("window.Avatar.OPTIONS")
    for key, o in opts["styles"].items():
        for value, _label in o["choices"]: sane(shapes(js, {key: value}))
    for key, o in opts["sliders"].items():
        for v in (o["min"], o["max"]): sane(shapes(js, {key: v, "hairStyle": "braid", "glasses": "cateye", "top": "dress"}))
    for name, look in js.get("window.Avatar.PRESETS").items(): sane(shapes(js, look))
    for _ in range(40): sane(js.get("window.Avatar._shapes(window.Avatar._P, window.Avatar.random())"))

def test_bad_looks_are_cleaned_up(js):
    clean = js.get('window.Avatar.sanitize({hair: "red", hairStyle: "mohawk", height: 99, eyes: "#ABCDEF", glasses: "round", junk: 1})')
    d = js.get("window.Avatar.DEFAULT")
    assert clean["hair"] == d["hair"] and clean["hairStyle"] == d["hairStyle"] and clean["height"] == 1
    assert clean["eyes"] == "#abcdef" and clean["glasses"] == "round" and "junk" not in clean

def test_taller_keeps_her_feet_on_the_floor_and_in_frame(js):
    for h in (-1, 1):
        pts = [xy for s in shapes(js, {"height": h, "hairStyle": "bun"}) for xy in s["pts"]]
        assert 640 < max(y for _x, y in pts) < 700
        full = js.get(f"window.Avatar._views(window.Avatar.sanitize({{height: {h}, hairStyle: 'bun'}})).full")
        assert full[1] <= min(y for _x, y in pts)

def test_she_talks_only_while_speaking(js):
    t = run(js, 2); assert js.get("window.Avatar._P.mouth") < 0.05
    js.ev("window.Avatar.speaking(true)"); mouths = []
    for _ in range(60): t = run(js, 1 / 30, start=t); mouths.append(js.get("window.Avatar._P.mouth"))
    assert max(mouths) > 0.35 and min(mouths) < max(mouths) - 0.15
    js.ev("window.Avatar.speaking(false)"); run(js, 1, start=t); assert js.get("window.Avatar._P.mouth") < 0.05

def test_she_blinks(js):
    js.ev("window.Avatar._S.blinkAt = 0; window.Avatar._S.blinkT = -1"); seen, t = [], 3000.0
    for _ in range(30): t = run(js, 1 / 60, start=t, dt=1 / 60); seen.append(js.get("window.Avatar._P.open"))
    low = seen.index(min(seen)); assert min(seen) < 0.2 and 1.0 in seen[low:]

def test_frame_for_the_pc_window(js):
    js.look({"hairStyle": "ponytail", "hat": "cap"}); f = js.frame(300, 500)
    assert f["k"] > 0 and len(f["shapes"]) > 30; sane(f["shapes"])

def test_still_picture_for_the_pc_creator(js):
    f = js.get("JSON.parse(window.Avatar._still({hairStyle: 'bun', glasses: 'round'}, 'close', 84, 92))")
    assert f["k"] > 0 and len(f["shapes"]) > 30; sane(f["shapes"])
