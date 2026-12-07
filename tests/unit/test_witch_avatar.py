"""Steve: witch clothes and accessories, a flying broom she sits on, a room instead of a void (outside, bedroom, office,
living room…), the hat over her hair, and hands instead of circle nubs."""
import json, os, shutil, subprocess
import pytest
import config as C

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node to run avatar.js")

def run(js):
    code = ("global.window={};global.performance={now:()=>Date.now()};require(%s);const A=window.Avatar;" % json.dumps(os.path.join(APP, "phone", "avatar.js"))) + js
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)

def frame(look, state="idle", steps=90):
    return run("A.setLook(%s);A._S.state=%s;A._S.since=-100;for(let i=0;i<%d;i++)A._step(i/30,1/30);process.stdout.write(A._frame(300,600));"
               % (json.dumps(look), json.dumps(state), steps))

WITCH = {"hat": "witch", "top": "robe", "cape": "cape", "legwear": "striped", "shoes": "witchboots", "necklace": "moon", "prop": "wand"}

def test_every_room_draws_and_stays_light_enough_for_the_pc():
    for r in ["witch", "outside", "bedroom", "office", "living", "none"]:
        f = frame(dict(WITCH, room=r, broom="always"))
        pts = [p for s in f["shapes"] for p in s["pts"]]
        assert pts and all(isinstance(v, (int, float)) and v == v for p in pts for v in p), r      # no NaN anywhere
        assert len(f["shapes"]) < 700, (r, len(f["shapes"]))

def test_the_witch_look_and_new_choices_are_offered():
    o = run("process.stdout.write(JSON.stringify({o: A.OPTIONS, p: A.PRESETS, s: A.sanitize(%s)}))" % json.dumps(dict(WITCH, room="office", broom="busy")))
    assert "Scene" in o["o"]["groups"] and {"witch", "outside", "bedroom", "office", "living", "none"} <= {c[0] for c in o["o"]["styles"]["room"]["choices"]}
    assert "Witch" in o["p"] and o["s"]["hat"] == "witch" and o["s"]["broom"] == "busy" and o["s"]["shoes"] == "witchboots"

def test_she_flies_only_when_busy_with_the_busy_setting():
    idle = frame(dict(WITCH, broom="busy", room="none"), "idle")
    busy = frame(dict(WITCH, broom="busy", room="none"), "work", 150)
    top = lambda f: min(p[1] for s in f["shapes"] for p in s["pts"])
    assert top(busy) < top(idle) - 60                                                     # up on the broom while she works

def test_hands_not_nubs():
    f = frame({"room": "none", "top": "tee"})
    skin = run("process.stdout.write(JSON.stringify(A.DEFAULT.skin))")
    fingers = [s for s in f["shapes"] if s.get("line") == skin and not s["closed"] and len(s["pts"]) == 2 and s.get("width", 0) < 8]
    assert len(fingers) >= 10                                                              # 4 fingers and a thumb on each hand

def test_witch_hat_sits_over_her_hair():
    f = frame({"hat": "witch", "hairStyle": "wavy", "room": "none", "hatColour": "#3a1f5c", "hair": "#b3122e"})
    hat = [i for i, s in enumerate(f["shapes"]) if s.get("fill") == "#3a1f5c"]
    hair = [i for i, s in enumerate(f["shapes"]) if s.get("fill") == "#b3122e"]
    assert hat and hair and min(hat) > max(hair)                                           # drawn after every piece of hair

def test_his_look_becomes_a_witch_once_keeping_his_face(isolated):
    d = C._upgrade(C._merge(C.DEFAULTS, {"avatar": {"look": {"hair": "#7a4fd6", "eyeSize": 0.4, "hat": "cap"}}, "upgraded": []}))
    look = d["avatar"]["look"]
    assert look["hair"] == "#7a4fd6" and look["eyeSize"] == 0.4 and look["hat"] == "witch" and look["room"] == "witch"
