#!/usr/bin/env python3
"""The 3 A.M. Cake Heist — one image for make.fun's fridge bounty.

Writes a single 1024x1024 PNG to /output/entry.png: inside a dark
fridge at 3 a.m., a masked pickle rappels down a spaghetti rope to
steal the cherry off the cake while the cheese holds the flashlight,
the milk anchors the rope, the eggs watch, and the ketchup guard
sleeps through the whole thing.

Pure standard library: a tiny scanline rasteriser renders the scene
at 2x and box-downsamples it, so the PNG is byte-identical on every
run and needs nothing installed.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor


def hx(s):
    return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))


# Palette: cold fridge blues against one warm bulb and loud food.
INK = hx("#14202e")
KITCHEN_TOP = hx("#070d1d")
KITCHEN_BOT = hx("#101b30")
STEEL = hx("#b9d2dc")
STEEL_DK = hx("#7fa3b2")
CAVITY_TOP = hx("#1d4258")
CAVITY_BOT = hx("#0d2438")
WALL_LINE = hx("#2a546e")
SHELF = hx("#a8dcea")
SHELF_EDGE = hx("#e8fbff")
BULB = hx("#ffe9a8")
GLOW = hx("#ffd97a")
CREAM = hx("#fff4dc")
CAKE_PINK = hx("#ff8fab")
CAKE_PINK_DK = hx("#e56b8c")
FROSTING = hx("#fff1f2")
CHERRY = hx("#e63950")
CHERRY_DK = hx("#b81f38")
PICKLE = hx("#58b368")
PICKLE_DK = hx("#2e7d46")
PICKLE_LT = hx("#8fd694")
SPAGHETTI = hx("#f6c453")
CHEESE = hx("#ffb703")
CHEESE_DK = hx("#e08e00")
MILK = hx("#f4f8fb")
MILK_BLUE = hx("#3a86c8")
EGG = hx("#fff8ec")
CARROT = hx("#f4842c")
LEAF = hx("#4caf6d")
KETCHUP = hx("#d62828")
JAM = hx("#9d4edd")
LEMON = hx("#ffd60a")
WHITE = hx("#ffffff")
BLUSH = hx("#ffb3c1")


_LUTS = {}


def _lut(value, alpha):
    key = (value, alpha)
    lut = _LUTS.get(key)
    if lut is None:
        a = alpha / 255.0
        lut = bytes(int(i * (1 - a) + value * a) for i in range(256))
        _LUTS[key] = lut
    return lut


class Canvas:
    """RGB planes at SSx resolution; spans are slice assignments."""

    def __init__(self):
        self.w = W * SS
        self.h = H * SS
        self.planes = [bytearray(self.w * self.h) for _ in range(3)]

    def _span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        base = y * self.w
        n = x1 - x0
        if alpha >= 255:
            for c in range(3):
                self.planes[c][base + x0:base + x1] = bytes([color[c]]) * n
        else:
            for c in range(3):
                lut = _lut(color[c], alpha)
                seg = bytes(self.planes[c][base + x0:base + x1])
                self.planes[c][base + x0:base + x1] = seg.translate(lut)

    def vgradient(self, x0, y0, x1, y1, top, bottom):
        for y in range(int(y0), int(y1)):
            t = (y - y0) / max(1.0, (y1 - y0))
            col = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
            for yy in range(y * SS, (y + 1) * SS):
                self._span(yy, int(x0 * SS), int(x1 * SS), col)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            self._span(yy, int(x0 * SS), int(x1 * SS), color, alpha)

    def polygon(self, pts, color, alpha=255):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            yc = yy + 0.5
            xs = []
            for i in range(len(p)):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i]), int(xs[i + 1]) + 1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, rot=0.0):
        if rot == 0.0:
            for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
                dy = (yy / SS + 0.5 / SS - cy) / ry
                if abs(dy) >= 1:
                    continue
                dx = rx * math.sqrt(1 - dy * dy)
                self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS) + 1,
                           color, alpha)
            return
        # Rotated ellipse: scanline roots of the conic.
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
        exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
        A = (cr / rx) ** 2 + (sr / ry) ** 2
        for yy in range(int((cy - exty) * SS), int((cy + exty) * SS) + 1):
            dy = yy / SS + 0.5 / SS - cy
            B = 2 * dy * cr * sr * (1 / rx ** 2 - 1 / ry ** 2)
            C = dy * dy * ((sr / rx) ** 2 + (cr / ry) ** 2) - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            root = math.sqrt(disc)
            xa = cx + (-B - root) / (2 * A)
            xb = cx + (-B + root) / (2 * A)
            self._span(yy, int(xa * SS), int(xb * SS) + 1, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=255):
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=255, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for i in range(len(seq) - 1):
            self.line(seq[i][0], seq[i][1], seq[i + 1][0], seq[i + 1][1],
                      width, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=255):
        prev = p0
        for i in range(1, 41):
            t = i / 40
            mt = 1 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            self.line(prev[0], prev[1], x, y, width, color, alpha)
            prev = (x, y)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], pt[0], pt[1], width, color, alpha)
            prev = pt

    def downsample(self):
        """2x box filter to interleaved RGB rows."""
        rows = []
        w2 = self.w
        for y in range(H):
            top = (2 * y) * w2
            bot = (2 * y + 1) * w2
            row = bytearray(W * 3)
            for c in range(3):
                p = self.planes[c]
                row[c::3] = bytes(
                    (p[top + 2 * x] + p[top + 2 * x + 1]
                     + p[bot + 2 * x] + p[bot + 2 * x + 1]) >> 2
                    for x in range(W))
            rows.append(bytes(row))
        return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ---------------------------------------------------------------- scene

def eye(cv, cx, cy, r, look=(0.35, -0.2)):
    cv.circle(cx, cy, r + 2.5, INK)
    cv.circle(cx, cy, r, WHITE)
    px, py = cx + look[0] * r, cy + look[1] * r
    cv.circle(px, py, r * 0.48, INK)
    cv.circle(px - r * 0.16, py - r * 0.16, r * 0.16, WHITE)


def closed_eye(cv, cx, cy, r):
    cv.arc(cx, cy - r * 0.4, r, r * 0.75, math.radians(25),
           math.radians(155), 5, INK)


def sparkle(cv, cx, cy, r, color=BULB):
    cv.polygon([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
                (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
                (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
                (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)], color)


def shelf(cv, y):
    cv.rect(96, y, 928, y + 13, SHELF, 110)
    cv.line(96, y + 13, 928, y + 13, 6, SHELF_EDGE, 200)
    cv.line(96, y, 928, y, 3, WHITE, 120)


def shadow(cv, cx, cy, rx, ry=13):
    cv.ellipse(cx, cy, rx, ry, hx("#04101e"), 120)


def draw_fridge(cv):
    cv.vgradient(0, 0, W, H, KITCHEN_TOP, KITCHEN_BOT)
    # faint kitchen tiles behind the fridge
    for i in range(9):
        cv.line(0, 90 + i * 115, W, 90 + i * 115, 2, hx("#16233c"), 160)
    # fridge body and cavity
    cv.rrect(34, 24, 990, 1000, 42, STEEL_DK)
    cv.rrect(44, 34, 980, 990, 36, STEEL)
    cv.rrect(74, 60, 950, 962, 26, CAVITY_BOT)
    cv.vgradient(84, 70, 940, 952, CAVITY_TOP, CAVITY_BOT)
    # side walls catching the light
    cv.polygon([(84, 70), (140, 108), (140, 918), (84, 952)], hx("#2b5a74"), 150)
    cv.polygon([(940, 70), (888, 108), (888, 918), (940, 952)], hx("#081a2a"), 170)
    # back-wall panel seams
    for x in (300, 512, 724):
        cv.line(x, 92, x, 940, 3, WALL_LINE, 130)
    # door handle + hinges on the frame
    cv.rrect(958, 300, 972, 560, 7, STEEL_DK)
    for y in (180, 800):
        cv.rrect(48, y, 66, y + 54, 6, STEEL_DK)
    # vent, top left, with slats
    cv.rrect(118, 84, 268, 132, 10, hx("#0c2a3f"))
    cv.rrect(118, 84, 268, 132, 10, WALL_LINE, 90)
    for i in range(4):
        cv.line(134, 96 + i * 10, 252, 96 + i * 10, 5, hx("#3d7396"))
    # bulb and its cone of light
    cv.polygon([(392, 96), (220, 700), (860, 700)], GLOW, 26)
    cv.polygon([(392, 96), (320, 660), (780, 660)], GLOW, 26)
    for r, a in ((120, 22), (82, 34), (52, 52)):
        cv.circle(392, 96, r, GLOW, a)
    cv.rect(376, 62, 408, 84, STEEL_DK)
    cv.circle(392, 100, 27, INK)
    cv.circle(392, 100, 23, BULB)
    cv.circle(383, 91, 7, WHITE)
    # wall clock: exactly 3:00
    cv.circle(876, 152, 54, INK)
    cv.circle(876, 152, 48, CREAM)
    for i in range(12):
        a = i * math.pi / 6
        r0 = 38 if i % 3 else 34
        cv.line(876 + r0 * math.cos(a), 152 + r0 * math.sin(a),
                876 + 43 * math.cos(a), 152 + 43 * math.sin(a), 4, INK)
    cv.line(876, 152, 876, 118, 7, INK)          # minute hand up
    cv.line(876, 152, 902, 152, 9, CHERRY)       # hour hand on 3
    cv.circle(876, 152, 6, INK)
    # snowflake magnet, top right of the back wall
    for i in range(3):
        a = i * math.pi / 3
        cv.line(806 - 16 * math.cos(a), 96 - 16 * math.sin(a),
                806 + 16 * math.cos(a), 96 + 16 * math.sin(a), 5, SHELF_EDGE, 220)


def draw_cake(cv):
    # plate and shadow on the top shelf
    shadow(cv, 692, 362, 185, 15)
    cv.ellipse(692, 352, 188, 24, INK)
    cv.ellipse(692, 348, 182, 22, hx("#dfeef5"))
    cv.ellipse(692, 346, 140, 16, hx("#bcd9e6"))
    # body: two pink layers with a cream stripe
    cv.rrect(548, 222, 836, 348, 20, INK)
    cv.rrect(554, 228, 830, 344, 16, CAKE_PINK)
    cv.rect(554, 282, 830, 300, FROSTING)
    cv.rect(554, 318, 830, 344, CAKE_PINK_DK, 120)
    # frosting cap with drips
    cv.ellipse(692, 232, 142, 34, INK)
    cv.ellipse(692, 228, 138, 32, FROSTING)
    for x, ln in ((575, 34), (625, 52), (680, 30), (735, 48), (790, 32)):
        cv.line(x, 238, x, 238 + ln, 26, FROSTING)
        cv.circle(x, 238 + ln, 13, FROSTING)
    # sprinkles
    sprinkles = [(600, 252, CHERRY), (650, 240, MILK_BLUE), (745, 246, LEAF),
                 (795, 258, SPAGHETTI), (705, 262, JAM), (565, 268, LEAF),
                 (820, 286, CHERRY), (585, 312, SPAGHETTI), (800, 322, MILK_BLUE)]
    for x, y, col in sprinkles:
        cv.line(x - 7, y + 4, x + 7, y - 4, 6, col)
    # the cake sleeps through its own robbery
    closed_eye(cv, 648, 312, 15)
    closed_eye(cv, 712, 312, 15)
    cv.arc(680, 322, 11, 9, math.radians(15), math.radians(165), 5, INK)
    cv.ellipse(618, 326, 15, 9, BLUSH, 170)
    cv.ellipse(742, 326, 15, 9, BLUSH, 170)
    # the cherry: the prize
    cv.bezier((692, 158), (700, 128), (724, 118), (742, 104), 7, PICKLE_DK)
    cv.ellipse(742, 102, 17, 9, LEAF, 255, -0.6)
    cv.circle(692, 186, 37, INK)
    cv.circle(692, 186, 33, CHERRY)
    cv.ellipse(692, 204, 26, 14, CHERRY_DK, 130)
    cv.circle(678, 172, 10, WHITE, 235)
    cv.circle(706, 198, 5, WHITE, 160)
    sparkle(cv, 752, 150, 17)
    sparkle(cv, 636, 138, 12)


def draw_pickle(cv):
    # spaghetti rope: vent -> pickle -> the crew below (drawn first)
    cv.bezier((262, 104), (340, 92), (420, 108), (472, 148), 13, INK)
    cv.bezier((262, 104), (340, 92), (420, 108), (472, 148), 8, SPAGHETTI)
    cv.bezier((498, 262), (420, 400), (330, 500), (262, 556), 13, INK)
    cv.bezier((498, 262), (420, 400), (330, 500), (262, 556), 8, SPAGHETTI)
    # meatball anchor wedged in the vent
    cv.circle(258, 104, 24, INK)
    cv.circle(258, 104, 20, hx("#8a4b2a"))
    cv.circle(250, 96, 6, hx("#b06a3b"))
    cv.circle(266, 112, 5, hx("#6e3a1f"))
    # loot sack on its back
    cv.circle(436, 282, 46, INK)
    cv.circle(436, 282, 41, hx("#c99a5b"))
    cv.polygon([(436, 240), (416, 212), (456, 212)], INK)
    cv.polygon([(436, 242), (424, 220), (448, 220)], hx("#a87c42"))
    cv.arc(436, 290, 24, 19, math.radians(20), math.radians(160), 5, hx("#a87c42"))
    # kicking legs, dangling clear of the shelf
    for pts in (((492, 300), (446, 330), (412, 312)),
                ((522, 306), (518, 338), (484, 336))):
        cv.polyline(pts, 21, INK)
        cv.polyline(pts, 14, PICKLE)
        cv.ellipse(pts[-1][0] - 6, pts[-1][1], 17, 10, INK, 255, -0.4)
    # body, leaning toward the cherry
    cv.ellipse(512, 228, 45, 92, INK, 255, 0.42)
    cv.ellipse(512, 228, 39, 86, PICKLE, 255, 0.42)
    cv.ellipse(496, 228, 15, 70, PICKLE_LT, 150, 0.42)
    for x, y in ((492, 190), (528, 246), (498, 282), (545, 205), (478, 238)):
        cv.circle(x, y, 6, PICKLE_DK, 200)
    # burglar mask across the eyes
    cv.line(508, 168, 578, 140, 34, INK)
    cv.line(578, 140, 594, 132, 9, INK)  # mask knot tails
    cv.line(578, 140, 592, 152, 9, INK)
    eye(cv, 532, 158, 13, (0.55, -0.1))
    eye(cv, 562, 146, 13, (0.55, -0.1))
    # determined grin + sweat drop
    cv.arc(548, 178, 15, 11, math.radians(-10), math.radians(150), 6, INK)
    cv.polygon([(500, 128), (488, 152), (512, 152)], hx("#7fd4f7"))
    cv.circle(500, 150, 12, hx("#7fd4f7"))
    # arm up to the rope, arm stretched to the cherry
    cv.line(500, 205, 472, 150, 21, INK)
    cv.line(500, 205, 472, 150, 14, PICKLE)
    cv.circle(472, 148, 13, INK)
    cv.circle(472, 148, 10, PICKLE)
    cv.line(548, 212, 640, 196, 21, INK)
    cv.line(548, 212, 640, 196, 14, PICKLE)
    for dx, dy in ((18, -12), (22, 0), (18, 12)):
        cv.line(640, 196, 640 + dx, 196 + dy, 9, INK)
        cv.line(640, 196, 640 + dx, 196 + dy, 6, PICKLE)
    # motion arcs by the feet
    cv.arc(416, 330, 34, 20, math.radians(100), math.radians(215), 6, SHELF_EDGE, 180)
    cv.arc(486, 368, 36, 20, math.radians(80), math.radians(200), 6, SHELF_EDGE, 150)


def draw_crew(cv):
    # --- milk carton, leaning back, anchoring the rope
    shadow(cv, 208, 668, 86)
    for pts in (((188, 646), (158, 676), (132, 676)),
                ((232, 646), (248, 676), (276, 676))):
        cv.polyline(pts, 19, INK)
        cv.polyline(pts, 12, MILK)
        cv.ellipse(pts[-1][0], pts[-1][1], 17, 9, INK)
    cv.polygon([(150, 512), (208, 462), (266, 512)], INK)
    cv.polygon([(158, 510), (208, 472), (258, 510)], MILK_BLUE)
    cv.rrect(146, 506, 270, 652, 14, INK)
    cv.rrect(152, 512, 264, 646, 10, MILK)
    cv.rect(152, 586, 264, 622, MILK_BLUE)
    cv.ellipse(178, 548, 20, 14, hx("#d7e6ef"))
    cv.ellipse(240, 634, 22, 12, hx("#d7e6ef"))
    # straining face: eyes locked on the pickle, gritted teeth
    eye(cv, 186, 544, 12, (0.55, -0.5))
    eye(cv, 228, 544, 12, (0.55, -0.5))
    cv.line(174, 528, 198, 533, 6, INK)
    cv.line(240, 528, 216, 533, 6, INK)
    cv.rrect(192, 564, 224, 578, 4, INK)
    cv.rrect(195, 567, 221, 575, 3, WHITE)
    cv.line(208, 567, 208, 575, 3, INK)
    # arms hauling the rope
    cv.line(252, 556, 276, 540, 20, INK)
    cv.line(252, 556, 276, 540, 13, MILK)
    cv.circle(262, 556, 14, INK)
    cv.circle(262, 556, 11, MILK)

    # --- cheese wedge with the flashlight
    shadow(cv, 428, 668, 96)
    # beam first, so it washes over the shelf behind the pickle
    cv.polygon([(486, 560), (596, 250), (700, 300)], BULB, 42)
    cv.polygon([(486, 560), (620, 290), (678, 322)], BULB, 42)
    cv.polygon([(336, 652), (516, 652), (516, 516)], INK)
    cv.polygon([(346, 644), (508, 644), (508, 532)], CHEESE)
    cv.polygon([(508, 532), (508, 644), (472, 644), (472, 566)], CHEESE_DK, 160)
    for x, y, r in ((468, 606, 17), (428, 630, 12), (486, 566, 11), (392, 640, 8)):
        cv.circle(x, y, r, CHEESE_DK, 200)
        cv.circle(x - 3, y - 3, r * 0.55, hx("#ffc93c"), 200)
    eye(cv, 452, 588, 12, (0.4, -0.55))
    eye(cv, 484, 580, 12, (0.4, -0.55))
    cv.circle(468, 610, 8, INK)  # awed little "o"
    cv.circle(468, 610, 5, hx("#7a3b12"))
    # flashlight in its hand, aimed up at the pickle
    cv.line(500, 600, 486, 566, 19, INK)
    cv.line(500, 600, 486, 566, 12, CHEESE)
    cv.polygon([(472, 578), (492, 540), (512, 550), (494, 588)], INK)
    cv.polygon([(478, 574), (494, 546), (506, 552), (492, 582)], hx("#5b6b7a"))
    cv.circle(500, 550, 11, BULB)

    # --- eggs in their carton, watching with popcorn
    shadow(cv, 668, 668, 118)
    for cx, look in ((600, (0.1, -0.6)), (668, (-0.15, -0.6)), (736, (-0.4, -0.6))):
        cv.ellipse(cx, 584, 38, 50, INK)
        cv.ellipse(cx, 584, 33, 45, EGG)
        eye(cv, cx - 13, 574, 9, look)
        eye(cv, cx + 13, 574, 9, look)
        cv.circle(cx, 598, 6, INK)
        cv.ellipse(cx - 24, 594, 9, 6, BLUSH, 170)
        cv.ellipse(cx + 24, 594, 9, 6, BLUSH, 170)
    cv.polygon([(556, 612), (780, 612), (762, 664), (574, 664)], INK)
    cv.polygon([(564, 618), (772, 618), (756, 658), (580, 658)], hx("#c8a165"))
    for x in (634, 702):
        cv.line(x, 620, x - 4, 656, 5, hx("#a87c42"))
    # popcorn bucket in front of the middle egg
    for x, y, r in ((646, 606, 15), (668, 598, 17), (690, 606, 15)):
        cv.circle(x, y, r, INK)
        cv.circle(x, y, r - 3, CREAM)
    cv.polygon([(640, 612), (696, 612), (686, 660), (650, 660)], INK)
    cv.polygon([(646, 616), (690, 616), (682, 654), (654, 654)], WHITE)
    cv.polygon([(660, 616), (676, 616), (672, 654), (664, 654)], KETCHUP)

    # --- ketchup guard, fast asleep on duty
    shadow(cv, 866, 668, 62)
    cv.rrect(822, 478, 910, 656, 26, INK)
    cv.rrect(828, 484, 904, 650, 21, KETCHUP)
    cv.ellipse(848, 560, 13, 62, hx("#ef6461"), 170)
    cv.rrect(838, 540, 894, 606, 10, CREAM)
    cv.circle(866, 573, 17, CHERRY)
    cv.bezier((866, 558), (872, 546), (882, 542), (888, 536), 5, PICKLE_DK)
    # guard cap, slipped sideways
    cv.polygon([(824, 492), (866, 448), (912, 486), (884, 500), (846, 502)], INK)
    cv.polygon([(832, 488), (866, 456), (902, 484), (882, 494), (848, 496)], MILK_BLUE)
    cv.ellipse(906, 492, 22, 8, INK, 255, 0.35)
    cv.circle(866, 452, 8, LEMON)
    closed_eye(cv, 848, 522, 11)
    closed_eye(cv, 884, 522, 11)
    cv.arc(866, 528, 9, 8, math.radians(10), math.radians(170), 5, INK)
    # Zzz drifting up
    for x, y, s in ((898, 452, 10), (908, 420, 13), (916, 384, 16)):
        cv.polyline([(x - s, y - s), (x + s, y - s), (x - s, y + s),
                     (x + s, y + s)], 7, SHELF_EDGE, 230)


def draw_extras(cv):
    # top shelf, left: jam jar and a jar of pickles watching their cousin
    shadow(cv, 190, 364, 62, 11)
    cv.rrect(142, 262, 238, 356, 16, INK)
    cv.rrect(148, 268, 232, 350, 12, JAM)
    cv.rrect(152, 240, 228, 268, 8, INK)
    cv.rrect(158, 246, 222, 262, 6, LEMON)
    cv.ellipse(190, 312, 34, 26, CREAM)
    cv.circle(178, 306, 7, CHERRY)
    cv.circle(200, 316, 7, CHERRY)
    eye(cv, 172, 290, 8, (0.6, -0.3))
    eye(cv, 206, 290, 8, (0.6, -0.3))
    shadow(cv, 352, 364, 58, 11)
    cv.rrect(306, 248, 398, 356, 16, INK)
    cv.rrect(312, 254, 392, 350, 12, hx("#cfe8d8"), 235)
    for x in (332, 360, 384):
        cv.ellipse(x, 306, 15, 44, PICKLE)
        cv.ellipse(x - 4, 306, 6, 34, PICKLE_LT, 160)
    eye(cv, 352, 282, 8, (0.5, -0.5))
    eye(cv, 378, 282, 8, (0.5, -0.5))
    cv.rrect(314, 226, 390, 252, 8, INK)
    cv.rrect(320, 232, 384, 246, 6, CHEESE_DK)
    # bottom: crisper drawer with lettuce, leftovers, lemon halves
    cv.rrect(110, 736, 914, 940, 18, hx("#16425e"))
    cv.polyline([(128, 738), (896, 738), (912, 754), (912, 922),
                 (896, 938), (128, 938), (112, 922), (112, 754)],
                4, WALL_LINE, 200, close=True)
    cv.rrect(430, 754, 594, 772, 9, STEEL_DK)
    for x, y, r in ((196, 748, 46), (252, 730, 54), (310, 750, 44)):
        cv.circle(x, y, r, INK)
        cv.circle(x, y, r - 5, LEAF)
        cv.arc(x, y, r * 0.55, r * 0.55, 0.4, 4.4, 5, PICKLE_DK, 180)
    eye(cv, 238, 728, 9, (0.3, -0.6))
    eye(cv, 268, 728, 9, (0.3, -0.6))
    # leftover spaghetti tub, lid ajar, one noodle escaping
    shadow(cv, 540, 946, 110, 12)
    cv.rrect(438, 824, 642, 938, 16, INK)
    cv.rrect(444, 830, 636, 932, 12, hx("#e8f2f6"), 240)
    cv.ellipse(540, 838, 88, 26, SPAGHETTI)
    for i in range(5):
        cv.arc(492 + i * 24, 838, 17, 11, 0.2, 5.6, 6, hx("#e8a93c"))
    cv.circle(512, 830, 15, hx("#8a4b2a"))
    cv.circle(572, 842, 13, hx("#8a4b2a"))
    cv.rrect(430, 792, 650, 822, 12, INK)
    cv.rrect(436, 798, 644, 816, 9, MILK_BLUE)
    cv.bezier((630, 824), (676, 812), (690, 848), (664, 878), 9, INK)
    cv.bezier((630, 824), (676, 812), (690, 848), (664, 878), 6, SPAGHETTI)
    eye(cv, 516, 886, 10, (0.2, -0.7))
    eye(cv, 556, 886, 10, (0.2, -0.7))
    cv.arc(536, 900, 12, 9, math.radians(0), math.radians(180), 5, INK)
    # lemon halves
    for cx in (760, 848):
        shadow(cv, cx, 940, 52, 10)
        cv.ellipse(cx, 892, 50, 46, INK)
        cv.ellipse(cx, 892, 45, 41, LEMON)
        cv.ellipse(cx, 892, 36, 32, hx("#fff3b0"))
        for i in range(6):
            a = i * math.pi / 3 + 0.4
            cv.line(cx, 892, cx + 34 * math.cos(a), 892 + 30 * math.sin(a),
                    5, LEMON)
    eye(cv, 748, 884, 8, (-0.3, -0.6))
    eye(cv, 772, 884, 8, (-0.3, -0.6))


def render():
    cv = Canvas()
    draw_fridge(cv)
    shelf(cv, 358)
    shelf(cv, 660)
    draw_extras(cv)
    draw_cake(cv)
    draw_crew(cv)
    draw_pickle(cv)
    # cold mist pooling at the bottom + frost sparkles
    for cx, cy, rx in ((300, 946, 260), (700, 954, 300), (512, 716, 340)):
        cv.ellipse(cx, cy, rx, 30, WHITE, 26)
    for x, y in ((150, 180), (330, 420), (880, 300), (180, 720),
                 (820, 720), (460, 140), (120, 520), (920, 560)):
        sparkle(cv, x, y, 9, SHELF_EDGE)
    return cv


def main():
    cv = render()
    rows = cv.downsample()
    output_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "entry.png")
    size = write_png(path, rows)
    assert 0 < size <= 1024 * 1024, size
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
