"""
avatar_model.py: Scarlett's full-body character and how she moves, without any window code (so it can be tested anywhere).
The phone app has the same model in phone/avatar.js; tests/unit/test_avatar.py checks the two draw exactly the same shapes,
so change both together.

    shapes(p, look)      the character at one moment, as drawable shapes (back to front)
    Brain                what she does over time: blinking, gaze, gestures per state, the camera (close / full / auto)
    camera(w, h, cam)    how to fit the camera's rectangle into a w x h canvas
"""
import math, random, time

LOOK = {"hair": "#b3122e", "eyes": "#2fbf71", "skin": "#f2c9a8", "outfit": "#28498c"}
LEGS, SHOES = "#2b2f3f", "#1b1d27"
VIEWS = {"close": (0, 4, 240, 280), "full": (-60, 0, 300, 690)}
MIC = {"idle": "#6b7280", "listen": "#22e05a", "think": "#f5c400", "work": "#f5c400", "speak": "#3b82f6", "happy": "#22e05a",
       "error": "#d9374b", "confirm": "#f5c400", "wave": "#22e05a"}
CLOSE_STATES = ("speak", "listen", "confirm")

def shade(c, f):
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    t, p = (0 if f < 0 else 255), abs(f)
    return "#%02x%02x%02x" % tuple(int(math.floor((t - v) * p + v + 0.5)) for v in (r, g, b))

def mirror(pts): return [(240 - x, y) for x, y in reversed(pts)]
def sym(right): return right + mirror(right)
def ellipse(cx, cy, rx, ry, n=14): return [(cx + rx * math.cos(i / n * 2 * math.pi), cy + ry * math.sin(i / n * 2 * math.pi)) for i in range(n)]
def direction(a, side): return (math.sin(a) * side, math.cos(a))

def shapes(p, look=None):
    """the character at one moment: a list of dicts(pts, fill, line, width, closed, smooth, alpha), back to front"""
    L = dict(LOOK, **(look or {}))
    out = []
    skinD, hairD, hairL, top, topD = shade(L["skin"], -0.18), shade(L["hair"], -0.35), shade(L["hair"], 0.18), L["outfit"], shade(L["outfit"], -0.22)
    c, s = math.cos(p["tilt"]), math.sin(p["tilt"])
    def B(pts): return [(x + p["rx"], y + p["ry"]) for x, y in pts]
    def Hd(pts): return [(120 + (x - 120) * c - (y - 190) * s + p["hx"] + p["rx"],
                          190 + (x - 120) * s + (y - 190) * c + p["hy"] + p["ry"] + p["breathe"] * 0.5) for x, y in pts]
    def add(pts, **o): out.append({"pts": pts, "closed": True, "smooth": True, **o})
    def line(pts, col, w): out.append({"pts": pts, "closed": False, "smooth": True, "line": col, "width": w})
    def stroke(pts, col, w): out.append({"pts": pts, "closed": False, "smooth": False, "line": col, "width": w})
    by, sl = -p["breathe"], p["lift"]

    add(Hd([(x + p["sway"] * max(0, (y - 120) / 130) * 7, y) for x, y in
            sym([(120, 34), (158, 40), (186, 66), (198, 108), (200, 160), (204, 214), (196, 246), (178, 252), (166, 236), (146, 232)])]), fill=hairD)
    for side, hx, at, as_ in ((1, 143, p["rt"], p["rs"]), (-1, 97, p["lt"], p["ls"])):
        hip = (hx, 392); d1 = direction(at, side); knee = (hip[0] + d1[0] * 136, hip[1] + d1[1] * 136)
        d2 = direction(as_, side); ankle = (knee[0] + d2[0] * 132, knee[1] + d2[1] * 132)
        stroke(B([hip, knee]), LEGS, 34); stroke(B([knee, ankle]), LEGS, 28)
        add(B(ellipse(ankle[0] + side * 8, ankle[1] + 10, 24, 12, 14)), fill=SHOES)
        line(B([(ankle[0] + side * 8 - 21, ankle[1] + 18), (ankle[0] + side * 8, ankle[1] + 22), (ankle[0] + side * 8 + 21, ankle[1] + 18)]), "#4a4f63", 2)
    add(B([(68, 362), (172, 362), (178, 398), (152, 412), (120, 404), (88, 412), (62, 398)]), fill=LEGS)
    add(B([(x, y + by * 0.6) for x, y in [(106, 168), (106, 168), (105, 206), (120, 214), (135, 206), (134, 168), (134, 168)]]), fill=skinD, smooth=False)
    add(B([(x, y + (by + sl if y < 250 else 0)) for x, y in
           sym([(120, 211), (142, 201), (170, 207), (184, 222), (180, 262), (170, 300), (166, 338), (172, 370), (120, 376)])]), fill=top)
    add(B([(x, y + by + sl) for x, y in [(97, 200), (97, 200), (120, 228), (143, 200), (143, 200), (120, 215)]]), fill=shade(top, 0.28), smooth=False)
    line(B([(70, 366), (120, 370), (170, 366)]), "#1b1d27", 5)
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
        b = cy - 17 - p["brow"]
        line(Hd([(cx - 12 * side, b + 2), (cx, b - 2), (cx + 12 * side, b + 1 - p["browTilt"] * 3.5)]), hairD, 3.2)
    line(Hd([(121, 132), (117, 148), (123, 150)]), skinD, 1.8)
    sm, m, my = p["smile"], max(0.0, p["mouth"]), 163
    lc, rc = (106 - sm * 1.5, my - sm * 4), (134 + sm * 1.5, my - sm * 4)
    if m > 0.06:
        tp, bt = (120, my - 1.5 + m * 1.5 - sm), (120, my + 3 + m * 13 + sm * 2)
        add(Hd([lc, (113, tp[1] - 0.5), tp, (127, tp[1] - 0.5), rc, (128, bt[1] - 1), bt, (112, bt[1] - 1)]), fill="#5b1622", line="#a8434f", width=1.4)
        if m > 0.3: add(Hd([(112, tp[1] + 0.6), (128, tp[1] + 0.6), (127, tp[1] + 3.4), (113, tp[1] + 3.4)]), fill="#fbf3ee", smooth=False)
        if m > 0.45: add(Hd(ellipse(120, bt[1] - 3, 5, 2.4, 8)), fill="#d4606d")
    else:
        line(Hd([lc, (113, my + sm * 3.2), (127, my + sm * 3.2), rc]), "#a8434f", 2.4)
    add(Hd([(62, 118), (62, 86), (80, 56), (112, 40), (150, 44), (176, 66), (182, 100), (180, 124), (172, 104), (160, 84), (140, 80),
            (124, 70), (104, 86), (84, 98), (74, 112)]), fill=L["hair"])
    add(Hd([(140, 79), (152, 82), (162, 96), (164, 86), (156, 72)]), fill=hairL)
    def lock(pts): return [(x + p["sway"] * max(0, (y - 120 - p["ry"]) / 80) * 3, y) for x, y in Hd(pts)]
    add(lock([(64, 104), (70, 132), (68, 172), (62, 196), (56, 168), (56, 130)]), fill=L["hair"])
    add(lock([(176, 104), (182, 132), (186, 170), (192, 194), (174, 172), (170, 130)]), fill=L["hair"])
    line(Hd([(58, 128), (56, 70), (120, 26), (184, 70), (182, 128)]), "#262b3d", 4)
    add(Hd(ellipse(58, 132, 9, 13, 12)), fill="#262b3d", line="#11151f", width=1.5)
    line(Hd([(60, 140), (66, 166), (84, 176), (96, 174)]), "#262b3d", 3)
    add(Hd(ellipse(98, 173, 4.2, 3.4, 10)), fill=p["mic"], line="#11151f", width=1)
    if p["micGlow"] > 0.02: add(Hd(ellipse(98, 173, 9, 8, 12)), fill=p["mic"], alpha=0.28 * p["micGlow"])
    if p["panel"] > 0.03:
        add(B([(46, 352), (194, 352), (182, 300), (58, 300)]), fill="#22e05a", alpha=0.16 * p["panel"], line="#22e05a", width=1.5, smooth=False)
        for i in range(3): line(B([(72 + i * 4, 314 + i * 11), (150 - i * 18, 314 + i * 11)]), "#22e05a", 2)
    for side, sx, ua, fa in ((1, 172, p["ru"], p["rf"]), (-1, 68, p["lu"], p["lf"])):
        sh = (sx, 216 + by + sl); d1 = direction(ua, side); el = (sh[0] + d1[0] * 78, sh[1] + d1[1] * 78)
        d2 = direction(fa, side); wr = (el[0] + d2[0] * 70, el[1] + d2[1] * 70); hd = (wr[0] + d2[0] * 9, wr[1] + d2[1] * 9)
        stroke(B([sh, el]), top, 25); stroke(B([el, wr]), top, 21)
        stroke(B([(el[0] + d2[0] * 58, el[1] + d2[1] * 58), wr]), topD, 22)
        add(B(ellipse(hd[0], hd[1], 10.5, 11.5, 12)), fill=L["skin"], line=skinD, width=1.2)
    if p["dots"] >= 0:
        for i in range(3):
            a = max(0.0, math.sin(p["dots"] * math.pi * 2 - i * 0.9))
            add(B(ellipse(190 + i * 13, 44 - i * 7 - a * 4, 4 + a * 1.5, 4 + a * 1.5, 10)), fill="#f5c400", alpha=0.35 + 0.65 * a)
    return out

def pose(st, t, talking):
    """where her arms go: (right upper arm, right forearm, left upper arm, left forearm) angles"""
    if st == "wave": return (2.25, 2.85 + math.sin(t * 9) * 0.38, 0.12, 0.05)
    if st == "think": return (-1.05, 2.75, 0.2, -1.45)
    if st == "work": return (0.18, -1.15 + math.sin(t * 13) * 0.08, 0.18, -1.15 + math.sin(t * 11 + 1) * 0.08)
    if st == "listen": return (0.08, -0.78, 0.08, -0.78)
    if st == "confirm": return (0.3, 2.75, 0.12, 0.05)
    if st == "happy": return (2.5, 2.8 + math.sin(t * 7) * 0.1, 2.5, 2.8 + math.sin(t * 7 + 1) * 0.1)
    if st == "error": return (0.28, 1.95, 0.28, 1.95)
    if st == "speak":
        return (0.22, -0.62 + math.sin(t * 2.6) * 0.45, 0.2, -0.38 + math.sin(t * 2.1 + 1.3) * 0.35) if talking else (0.14, -0.3, 0.12, 0.05)
    return (0.12 + math.sin(t * 0.6) * 0.03, 0.05 + math.sin(t * 0.6) * 0.05, 0.12 + math.sin(t * 0.6 + 2) * 0.03, 0.05)

def camera(cw, ch, cam):
    """fit the camera's rectangle into a cw x ch canvas: centred across, standing on the bottom edge -> (scale, x, y)"""
    x0, y0, x1, y1 = cam
    k = min(cw / (x1 - x0), ch / (y1 - y0))
    return k, (cw - (x1 - x0) * k) / 2 - x0 * k, ch - y1 * k

class Brain:
    """what she does over time (the same rules as the phone)"""
    def __init__(self, clock=time.time):
        self.clock = clock; t = clock()
        self.state, self.since, self.talking, self.pulse_ = "wave", t, False, 0.0
        self.blink_at, self.blink_t, self.gaze_at, self.tg = t + 2, -1.0, 0.0, (0.0, 0.0)
        self.bounce, self.last_bounce, self.view, self.cam, self.cam_want, self.cam_since = -9.0, 0.0, "auto", list(VIEWS["full"]), "full", 0.0
        self.p = dict(tilt=0.0, hx=0.0, hy=0.0, rx=0.0, ry=0.0, breathe=0.0, lift=0.0, gx=0.0, gy=0.0, open=1.0, brow=0.0, browTilt=0.0,
                      mouth=0.0, smile=0.35, sway=0.0, blush=0.4, mic=MIC["idle"], micGlow=0.0, dots=-1.0, panel=0.0,
                      ru=0.12, rf=0.05, lu=0.12, lf=0.05, rt=0.07, rs=0.03, lt=0.07, ls=0.03)

    def set_state(self, s):
        s = {"ready": "idle"}.get(s, s)
        if s == self.state: return
        if s == "idle" and self.state in ("wave", "happy") and self.clock() - self.since < 1.6: return
        self.state, self.since, self.gaze_at = s, self.clock(), 0.0
        if s == "happy": self.bounce = self.clock()

    def react(self):
        if self.state == "idle": self.state, self.since = "wave", self.clock()
        self.blink_at = self.clock()

    def step(self, t, dt):
        P, st = self.p, self.state
        e = lambda cur, target, rate: cur + (target - cur) * min(1.0, dt * rate)
        since = t - self.since
        if t >= self.blink_at and self.blink_t < 0: self.blink_t = 0.0
        if self.blink_t >= 0:
            self.blink_t += dt; k = self.blink_t / 0.16
            P["open"] = 1 - k * 2 if k < 0.5 else min(1.0, (k - 0.5) * 2)
            if k >= 1: self.blink_t, P["open"], self.blink_at = -1.0, 1.0, t + (0.25 if random.random() < 0.15 else 2 + random.random() * 4)
        if t >= self.gaze_at:
            self.gaze_at = t + 0.8 + random.random() * 2.6
            if st == "think": self.tg = (-3.2 + random.random() * 1.2, -4.0)
            elif st == "work": self.tg = ((random.random() - 0.5) * 2, 3.5)
            elif st in ("listen", "confirm"): self.tg = ((random.random() - 0.5) * 1.2, 0.0)
            else: self.tg = ((random.random() - 0.5) * 6, (random.random() - 0.5) * 3)
        P["gx"], P["gy"] = e(P["gx"], self.tg[0], 14), e(P["gy"], self.tg[1], 14)
        want = {"listen": 0.07, "think": -0.06, "work": 0.04, "speak": 0.015, "happy": 0.03, "error": -0.08, "confirm": 0.08, "wave": 0.05}.get(st, 0.0)
        nod = math.sin(t * 2.2) * 1.2 if st == "listen" else 0.0
        P["tilt"] = e(P["tilt"], want + math.sin(t * 0.37) * 0.035 + (math.sin(t * 2.1) * 0.02 if self.talking else 0), 3)
        P["hx"] = e(P["hx"], math.sin(t * 0.5) * 2.2, 3)
        P["hy"] = e(P["hy"], math.sin(t * 0.8) * 0.8 + nod + (3 if st == "work" else 0), 6)
        b = t - self.bounce
        bounce = -abs(math.sin(b * 8.5)) * 9 * (1 - b / 1.1) if 0 <= b < 1.1 else 0.0
        P["rx"] = e(P["rx"], math.sin(t * 0.42) * 3, 2)
        P["ry"] = e(P["ry"] - self.last_bounce, 0, 6) + bounce; self.last_bounce = bounce
        P["breathe"] = math.sin(t * 1.7) * 1.3
        P["lift"] = e(P["lift"], -7 if st == "error" else 0, 6)
        P["sway"] = e(P["sway"], -P["tilt"] * 18 + math.sin(t * 0.9) * 0.4, 2.2)
        shift = math.sin(t * 0.42) * 0.025
        P["rt"], P["lt"] = e(P["rt"], 0.07 - shift, 3), e(P["lt"], 0.07 + shift, 3)
        P["rs"], P["ls"] = e(P["rs"], 0.03 - shift * 0.5, 3), e(P["ls"], 0.03 + shift * 0.5, 3)
        ru, rf, lu, lf = pose(st, t, self.talking); ar = 7 if st in ("wave", "happy") else 5
        P["ru"], P["rf"], P["lu"], P["lf"] = e(P["ru"], ru, ar), e(P["rf"], rf, ar), e(P["lu"], lu, ar), e(P["lf"], lf, ar)
        P["panel"] = e(P["panel"], 1 if st == "work" else 0, 5)
        brow = {"listen": 2.5, "think": 3.5, "work": 1, "speak": 1, "happy": 2, "error": 3, "confirm": 4, "wave": 2}.get(st, 0)
        P["brow"] = e(P["brow"], brow + (max(0.0, math.sin(t * 3.1)) * 1.2 if self.talking else 0), 6)
        P["browTilt"] = e(P["browTilt"], {"error": 1, "think": 0.5, "confirm": -0.4}.get(st, 0), 5)
        smile = {"idle": 0.35, "listen": 0.5, "think": 0.05, "work": 0.15, "speak": 0.4, "happy": 0.95, "error": -0.45, "confirm": 0.15, "wave": 0.85}.get(st, 0.3)
        P["smile"] = e(P["smile"], smile, 4)
        P["blush"] = e(P["blush"], 0.9 if st in ("happy", "wave") else 0.4, 3)
        self.pulse_ = max(0.0, self.pulse_ - dt * 4)
        syl = 0.12 + 0.5 * abs(math.sin(t * 10.5 + math.sin(t * 3.7) * 2)) * (0.6 + 0.4 * math.sin(t * 2.3)) if self.talking else 0.0
        P["mouth"] = e(P["mouth"], max(syl, self.pulse_ * 0.75), 22)
        P["mic"] = MIC.get(st, MIC["idle"])
        P["micGlow"] = 0.5 + 0.5 * math.sin(t * 6) if st == "listen" else (0.4 if st == "speak" else 0.0)
        P["dots"] = (t * 0.9) % 1 if st == "think" else -1.0
        if (st == "happy" and since > 2.2) or (st == "wave" and since > 2.4): self.state, self.since, self.gaze_at = "idle", t, 0.0
        close = self.view == "close" or (self.view == "auto" and (st in CLOSE_STATES or self.talking))
        want_cam = "close" if close else "full"
        if want_cam != self.cam_want: self.cam_want, self.cam_since = want_cam, t
        if self.view != "auto" or want_cam == "close" or t - self.cam_since > 1.4:
            v = VIEWS[want_cam]
            self.cam = [e(self.cam[i], v[i], 2.6) for i in range(4)]
