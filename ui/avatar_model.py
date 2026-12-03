"""
avatar_model.py: Scarlett's character and how she moves, without any window code (so it can be tested anywhere).
The phone app has the same model in phone/avatar.js; tests/unit/test_avatar.py checks the two draw exactly the same shapes.
"""
import math, random, time

W, H = 240, 280
LOOK = {"hair": "#b3122e", "eyes": "#2fbf71", "skin": "#f2c9a8", "outfit": "#28498c"}
MIC = {"idle": "#6b7280", "listen": "#22e05a", "think": "#f5c400", "speak": "#3b82f6", "happy": "#22e05a", "error": "#d9374b", "confirm": "#f5c400"}

def shade(c, f):
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    t, p = (0 if f < 0 else 255), abs(f)
    return "#%02x%02x%02x" % tuple(round((t - v) * p + v) for v in (r, g, b))

def mirror(pts): return [(W - x, y) for x, y in reversed(pts)]
def sym(right): return right + mirror(right)
def ellipse(cx, cy, rx, ry, n=14): return [(cx + rx * math.cos(i / n * 2 * math.pi), cy + ry * math.sin(i / n * 2 * math.pi)) for i in range(n)]

def shapes(p, look):
    """the character at one moment: a list of dicts(pts, fill, line, width, closed, smooth, alpha), back to front"""
    L = dict(LOOK, **(look or {}))
    out = []
    skinD, hairD, hairL = shade(L["skin"], -0.18), shade(L["hair"], -0.35), shade(L["hair"], 0.18)
    c, s = math.cos(p["tilt"]), math.sin(p["tilt"]); dx, dy = p["hx"], p["hy"] + p["breathe"] * 0.5
    def Hd(pts): return [(120 + (x - 120) * c - (y - 190) * s + dx, 190 + (x - 120) * s + (y - 190) * c + dy) for x, y in pts]
    def add(pts, **o): out.append({"pts": pts, "closed": True, "smooth": True, **o})
    def line(pts, col, w): out.append(dict(pts=pts, closed=False, smooth=True, line=col, width=w))

    back = [(x + p["sway"] * max(0, (y - 120) / 130) * 7, y) for x, y in
            sym([(120, 34), (158, 40), (186, 66), (198, 108), (200, 160), (204, 214), (196, 246), (178, 252), (166, 236), (146, 232)])]
    add(Hd(back), fill=hairD)
    by = -p["breathe"]
    add([(x, y + by * 0.6) for x, y in [(106, 168), (106, 168), (105, 206), (120, 214), (135, 206), (134, 168), (134, 168)]], fill=skinD, smooth=False)
    add([(x, y + (by if y < 270 else 0)) for x, y in [(18, 280), (18, 280), (26, 238), (58, 214), (98, 201), (120, 211), (142, 201), (182, 214),
                                                          (214, 238), (222, 280), (222, 280)]], fill=L["outfit"])
    add([(x, y + by) for x, y in [(97, 200), (97, 200), (120, 228), (143, 200), (143, 200), (120, 215)]], fill=shade(L["outfit"], 0.28), smooth=False)
    add(Hd(sym([(120, 58), (150, 62), (168, 84), (172, 116), (166, 146), (152, 168), (134, 182), (120, 185)])), fill=L["skin"])
    if p["blush"] > 0.02:
        for cx in (92, 148): add(Hd(ellipse(cx, 150, 11, 6, 10)), fill="#ff6f8a", alpha=0.35 * p["blush"])
    for side in (-1, 1):
        cx, cy, op = 120 + side * 22, 124, max(0.0, min(1.0, p["open"]))
        if op > 0.12:
            h = 9.5 * op
            add(Hd([(cx - 14, cy + 1), (cx - 7, cy - h), (cx + 7, cy - h), (cx + 14, cy + 1), (cx + 7, cy + h * 0.75), (cx - 7, cy + h * 0.75)]), fill="#ffffff")
            ix, iy, r = cx + p["gx"], cy + p["gy"] * 0.8 + 1, min(7.2, 2 + h * 0.75)
            add(Hd(ellipse(ix, iy, r * 0.92, r, 12)), fill=L["eyes"])
            add(Hd(ellipse(ix, iy, r * 0.45, r * 0.5, 10)), fill="#1a1020")
            add(Hd(ellipse(ix - 2.2, iy - 2.6, 1.9, 1.9, 8)), fill="#ffffff")
            o = side
            line(Hd([(cx - 15 * o, cy + 2), (cx - 7 * o, cy - h - 1.5), (cx + 7 * o, cy - h - 1.5), (cx + 15 * o, cy - 1), (cx + 19 * o, cy - 5)]), "#2a1418", 2.6)
        else:
            line(Hd([(cx - 14, cy + 1), (cx, cy + 5), (cx + 14, cy + 1)]), "#2a1418", 2.6)
        b, inner = cy - 17 - p["brow"], -side
        line(Hd([(cx + 12 * inner, b + 2), (cx, b - 2), (cx - 12 * inner, b + 1 - p["browTilt"] * 3.5)]), hairD, 3.2)
    line(Hd([(121, 132), (117, 148), (123, 150)]), skinD, 1.8)
    sm, m, my = p["smile"], max(0.0, p["mouth"]), 163
    lc, rc = (106 - sm * 1.5, my - sm * 4), (134 + sm * 1.5, my - sm * 4)
    if m > 0.06:
        top, bot = (120, my - 1.5 + m * 1.5 - sm), (120, my + 3 + m * 13 + sm * 2)
        add(Hd([lc, (113, top[1] - 0.5), top, (127, top[1] - 0.5), rc, (128, bot[1] - 1), bot, (112, bot[1] - 1)]), fill="#5b1622", line="#a8434f", width=1.4)
        if m > 0.3: add(Hd([(112, top[1] + 0.6), (128, top[1] + 0.6), (127, top[1] + 3.4), (113, top[1] + 3.4)]), fill="#fbf3ee", smooth=False)
        if m > 0.45: add(Hd(ellipse(120, bot[1] - 3, 5, 2.4, 8)), fill="#d4606d")
    else:
        line(Hd([lc, (113, my + sm * 3.2), (127, my + sm * 3.2), rc]), "#a8434f", 2.4)
    add(Hd([(62, 118), (62, 86), (80, 56), (112, 40), (150, 44), (176, 66), (182, 100), (180, 124), (172, 104), (160, 84), (140, 80),
            (124, 70), (104, 86), (84, 98), (74, 112)]), fill=L["hair"])
    add(Hd([(140, 79), (152, 82), (162, 96), (164, 86), (156, 72)]), fill=hairL)
    sw = p["sway"]
    add([(x + sw * max(0, (y - 120) / 80) * 3, y) for x, y in Hd([(64, 104), (70, 132), (68, 172), (62, 196), (56, 168), (56, 130)])], fill=L["hair"])
    add([(x + sw * max(0, (y - 120) / 80) * 3, y) for x, y in Hd([(176, 104), (182, 132), (186, 170), (192, 194), (174, 172), (170, 130)])], fill=L["hair"])
    line(Hd([(58, 128), (56, 70), (120, 26), (184, 70), (182, 128)]), "#262b3d", 4)
    add(Hd(ellipse(58, 132, 9, 13, 12)), fill="#262b3d", line="#11151f", width=1.5)
    line(Hd([(60, 140), (66, 166), (84, 176), (96, 174)]), "#262b3d", 3)
    add(Hd(ellipse(98, 173, 4.2, 3.4, 10)), fill=p["mic"], line="#11151f", width=1)
    if p["micGlow"] > 0.02: add(Hd(ellipse(98, 173, 9, 8, 12)), fill=p["mic"], alpha=0.28 * p["micGlow"])
    if p["dots"] >= 0:
        for i in range(3):
            a = max(0.0, math.sin(p["dots"] * math.pi * 2 - i * 0.9))
            add(ellipse(190 + i * 13, 44 - i * 7 - a * 4, 4 + a * 1.5, 4 + a * 1.5, 10), fill="#f5c400", alpha=0.35 + 0.65 * a)
    return out

class Brain:
    """what she does over time (the same rules as the phone)"""
    def __init__(self):
        t = time.time()
        self.state, self.since, self.talking, self.pulse_ = "idle", t, False, 0.0
        self.blink_at, self.blink_t, self.gaze_at, self.tg, self.bounce = t + 2, -1.0, 0.0, (0.0, 0.0), -9.0
        self.p = dict(tilt=0.0, hx=0.0, hy=0.0, breathe=0.0, gx=0.0, gy=0.0, open=1.0, brow=0.0, browTilt=0.0, mouth=0.0, smile=0.35,
                      sway=0.0, blush=0.4, mic=MIC["idle"], micGlow=0.0, dots=-1.0)

    def set_state(self, s):
        s = {"ready": "idle"}.get(s, s)
        if s != self.state:
            self.state, self.since, self.gaze_at = s, time.time(), 0.0
            if s == "happy": self.bounce = time.time()

    def step(self, t, dt):
        P, st = self.p, self.state
        e = lambda cur, target, rate: cur + (target - cur) * min(1.0, dt * rate)
        if t >= self.blink_at and self.blink_t < 0: self.blink_t = 0.0
        if self.blink_t >= 0:
            self.blink_t += dt; k = self.blink_t / 0.16
            P["open"] = 1 - k * 2 if k < 0.5 else min(1.0, (k - 0.5) * 2)
            if k >= 1: self.blink_t, P["open"], self.blink_at = -1.0, 1.0, t + (0.25 if random.random() < 0.15 else 2 + random.random() * 4)
        if t >= self.gaze_at:
            self.gaze_at = t + 0.8 + random.random() * 2.6
            if st == "think": self.tg = (-3.2 + random.random() * 1.2, -4.0)
            elif st in ("listen", "confirm"): self.tg = ((random.random() - 0.5) * 1.2, 0.0)
            else: self.tg = ((random.random() - 0.5) * 6, (random.random() - 0.5) * 3)
        P["gx"], P["gy"] = e(P["gx"], self.tg[0], 14), e(P["gy"], self.tg[1], 14)
        want = {"listen": 0.07, "think": -0.06, "speak": 0.015, "happy": 0.03, "error": -0.03, "confirm": 0.08}.get(st, 0.0)
        nod = math.sin(t * 2.2) * 1.2 if st == "listen" else 0.0
        P["tilt"] = e(P["tilt"], want + math.sin(t * 0.37) * 0.035 + (math.sin(t * 2.1) * 0.02 if self.talking else 0), 3)
        P["hx"] = e(P["hx"], math.sin(t * 0.5) * 2.2, 3)
        b = t - self.bounce
        bounce = -abs(math.sin(b * 8.5)) * 5 * (1 - b / 1.1) if 0 <= b < 1.1 else 0.0
        P["hy"] = e(P["hy"] - (P.get("_b", 0.0)), math.sin(t * 0.8) * 0.8 + nod, 6) + bounce; P["_b"] = bounce
        P["breathe"] = math.sin(t * 1.7) * 1.3
        P["sway"] = e(P["sway"], -P["tilt"] * 18 + math.sin(t * 0.9) * 0.4, 2.2)
        brow = {"listen": 2.5, "think": 3.5, "speak": 1, "happy": 2, "error": 1.5, "confirm": 4}.get(st, 0)
        P["brow"] = e(P["brow"], brow + (max(0.0, math.sin(t * 3.1)) * 1.2 if self.talking else 0), 6)
        P["browTilt"] = e(P["browTilt"], {"error": 1, "think": 0.5, "confirm": -0.4}.get(st, 0), 5)
        P["smile"] = e(P["smile"], {"idle": 0.35, "listen": 0.5, "think": 0.05, "speak": 0.4, "happy": 0.95, "error": -0.45, "confirm": 0.15}.get(st, 0.3), 4)
        P["blush"] = e(P["blush"], 0.9 if st == "happy" else 0.4, 3)
        self.pulse_ = max(0.0, self.pulse_ - dt * 4)
        syl = 0.12 + 0.5 * abs(math.sin(t * 10.5 + math.sin(t * 3.7) * 2)) * (0.6 + 0.4 * math.sin(t * 2.3)) if self.talking else 0.0
        P["mouth"] = e(P["mouth"], max(syl, self.pulse_ * 0.75), 22)
        P["mic"] = MIC.get(st, MIC["idle"])
        P["micGlow"] = 0.5 + 0.5 * math.sin(t * 6) if st == "listen" else (0.4 if st == "speak" else 0.0)
        P["dots"] = (t * 0.9) % 1 if st == "think" else -1.0
        if st == "happy" and t - self.since > 2.2: self.set_state("idle")
