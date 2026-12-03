"""The animated avatar: the shapes are sane, she blinks, talks, reacts, and the phone and PC versions draw the same thing."""
import os, json, math, shutil, subprocess
import pytest
import config as C

import avatar_model as A

def run(brain, seconds, start=1000.0, dt=1 / 30):
    t = start
    while t < start + seconds: brain.step(t, dt); t += dt
    return t

def test_every_shape_is_drawable():
    b = A.Brain(); run(b, 3)
    for st in ("idle", "listen", "think", "work", "speak", "happy", "error", "confirm", "wave"):
        b.set_state(st); b.talking = st == "speak"; run(b, 1)
        for s in A.shapes(b.p, {}):
            assert len(s["pts"]) >= 2 and (s.get("fill") or s.get("line"))
            assert all(math.isfinite(v) and -120 < v < 760 for xy in s["pts"] for v in xy)

def test_she_talks_only_while_speaking():
    b = A.Brain(); run(b, 2); assert b.p["mouth"] < 0.05
    b.talking = True; mouths = []
    t = 2000.0
    for _ in range(60): b.step(t, 1 / 30); mouths.append(b.p["mouth"]); t += 1 / 30
    assert max(mouths) > 0.35 and min(mouths) < max(mouths) - 0.15          # it opens and closes, not stuck
    b.talking = False; run(b, 1, start=t); assert b.p["mouth"] < 0.05

def test_she_blinks():
    import random; random.seed(3)
    b = A.Brain(); b.blink_at = 0; seen = []
    t = 3000.0
    for _ in range(30): b.step(t, 1 / 60); seen.append(b.p["open"]); t += 1 / 60
    low = seen.index(min(seen))
    assert min(seen) < 0.2 and 1.0 in seen[low:]                               # closes, then opens again

def test_happy_goes_back_to_idle_and_thinking_shows_dots():
    b = A.Brain(); b.state = "idle"; b.set_state("happy"); assert b.state == "happy"
    b.since -= 3; b.step(b.since + 3.1, 1 / 30); assert b.state == "idle"
    b.set_state("think"); b.step(4000, 1 / 30); assert b.p["dots"] >= 0
    assert any(s.get("fill") == "#f5c400" for s in A.shapes(b.p, {}))

def test_colours_come_from_settings():
    b = A.Brain(); run(b, 1)
    fills = {s.get("fill") for s in A.shapes(b.p, {"hair": "#d9a441", "outfit": "#1f8a3c"})}
    assert "#d9a441" in fills and "#1f8a3c" in fills and "#b3122e" not in fills

@pytest.mark.skipif(not shutil.which("node"), reason="needs node to run the phone's avatar.js")
def test_phone_and_pc_draw_the_same_character():
    params = dict(tilt=0.05, hx=1.5, hy=-2, rx=2.5, ry=-3, breathe=0.8, lift=-4, gx=-2, gy=1, open=1.0, brow=2, browTilt=0.5, mouth=0.5,
                  smile=0.4, sway=0.7, blush=0.6, mic="#22e05a", micGlow=0.5, dots=0.3, panel=0.8,
                  ru=-1.05, rf=2.75, lu=0.2, lf=-1.45, rt=0.08, rs=0.02, lt=0.05, ls=0.04)
    look = {"hair": "#6b2b16", "eyes": "#3b82f6", "skin": "#d9a07a", "outfit": "#7a4fd6"}
    js = f"""
      global.window = {{}}; global.document = {{ addEventListener() {{}} }}; global.performance = {{ now: () => 0 }};
      require({json.dumps(os.path.join(C.APP, "phone", "avatar.js"))});
      window.Avatar.setLook({json.dumps(look)});
      console.log(JSON.stringify(window.Avatar._shapes({json.dumps(params)})));
    """
    phone = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    pc = A.shapes(dict(params), look)
    assert len(phone) == len(pc)
    for a, b in zip(phone, pc):
        assert a.get("fill") == b.get("fill") and a.get("line") == b.get("line") and a["closed"] == b["closed"] and a["smooth"] == b["smooth"]
        assert len(a["pts"]) == len(b["pts"])
        for (x1, y1), (x2, y2) in zip(a["pts"], b["pts"]): assert abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6

def test_auto_camera_zooms_in_to_talk_and_out_otherwise():
    b = A.Brain(); b.state = "idle"; t = run(b, 4)
    assert b.cam[3] > 600                                                    # whole body
    b.set_state("speak"); b.talking = True; t = run(b, 3, start=t)
    assert b.cam[3] < 300                                                    # close-up
    b.talking = False; b.set_state("idle"); t = run(b, 0.5, start=t)
    assert b.cam[3] < 320                                                    # waits a moment before zooming out
    run(b, 4, start=t); assert b.cam[3] > 600
    b.view = "close"; run(b, 4, start=t + 4); assert b.cam[3] < 300

def test_gestures_move_her_arms():
    import random; random.seed(1)
    b = A.Brain(); b.state = "idle"; t = run(b, 2); idle = b.p["ru"]
    b.set_state("happy"); run(b, 1, start=t); assert b.p["ru"] > 2.0 and b.p["lu"] > 2.0            # arms up
    b.state = "think"; run(b, 2, start=t + 1); assert b.p["ru"] < -0.8 and b.p["rf"] > 2.4            # hand to chin
    b.state = "work"; run(b, 2, start=t + 3); assert b.p["panel"] > 0.9                               # her screen appears
    assert idle < 0.3

def test_tapping_her_makes_her_wave():
    b = A.Brain(); b.state = "idle"; b.react(); assert b.state == "wave"
