#!/usr/bin/env python3
"""Editorial cartoon: a golden retriever denies everything.

Pure-stdlib deterministic rasterizer. Draws at 2x and box-downsamples
to a 1024x1024 PNG at /output/entry.png (falls back to ./entry.png).
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
SW = W * SS
buf = bytearray(SW * SW * 3)

INK = (43, 32, 38)
CREAM = (250, 238, 205)
WALL = (246, 226, 178)
FLOOR = (196, 128, 74)
FLOOR_D = (170, 104, 58)
RUG = (178, 62, 58)
RUG_D = (146, 44, 46)
TEAL = (24, 116, 118)
TEAL_L = (42, 148, 146)
TEAL_D = (15, 82, 88)
GOLD = (232, 164, 62)
GOLD_L = (246, 196, 102)
GOLD_D = (196, 120, 38)
EAR = (176, 102, 34)
MUZZLE = (252, 230, 184)
FLUFF = (255, 253, 248)
FLUFF_SH = (214, 222, 228)
PINK = (244, 130, 140)
RED = (204, 48, 52)


def _set(x, y, c):
    if 0 <= x < SW and 0 <= y < SW:
        i = (y * SW + x) * 3
        buf[i:i + 3] = bytes(c)


def span(y, x0, x1, c):
    y = int(round(y * SS))
    if y < 0 or y >= SW:
        return
    a = max(0, int(round(x0 * SS)))
    b = min(SW - 1, int(round(x1 * SS)))
    if b < a:
        return
    row = bytes(c) * (b - a + 1)
    i = (y * SW + a) * 3
    buf[i:i + len(row)] = row


def rect(x0, y0, x1, y1, c):
    for y in range(int(y0 * SS), int(y1 * SS)):
        span(y / SS, x0, x1, c)


def ellipse(cx, cy, rx, ry, c):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        y = yy / SS
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, cx - dx, cx + dx, c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def poly(pts, c):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        xs = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], c)


def line(x0, y0, x1, y1, w, c):
    d = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(d / max(1.0, w * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, c)


def polyline(pts, w, c, close=False):
    seq = list(pts) + ([pts[0]] if close else [])
    for a, b in zip(seq, seq[1:]):
        line(a[0], a[1], b[0], b[1], w, c)


def bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def arc(cx, cy, rx, ry, a0, a1, w, c, n=48):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
            cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    polyline(pts, w, c)


def rrect(x0, y0, x1, y1, r, c, outline=0):
    if outline:
        rrect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
              r + outline, INK)
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, c)


def ell_o(cx, cy, rx, ry, c, o=6):
    ellipse(cx, cy, rx + o, ry + o, INK)
    ellipse(cx, cy, rx, ry, c)


def poly_o(pts, c, o=7):
    poly(pts, c)
    polyline(pts, o, INK, close=True)


def cloud(cx, cy, scale=1.0, shadow=True):
    """One puff of cushion stuffing: overlapping outlined circles."""
    puffs = [(-38, 6, 30), (-14, -14, 36), (16, -16, 34), (40, 4, 28),
             (2, 10, 34), (-26, 16, 26), (28, 16, 26)]
    if shadow:
        for dx, dy, r in puffs:
            circle(cx + dx * scale, cy + (dy + 7) * scale, r * scale, FLUFF_SH)
    for dx, dy, r in puffs:
        circle(cx + dx * scale, cy + dy * scale, (r + 4) * scale, INK)
    for dx, dy, r in puffs:
        circle(cx + dx * scale, cy + dy * scale, r * scale, FLUFF)
    arc(cx - 12 * scale, cy - 4 * scale, 20 * scale, 13 * scale,
        math.pi * 0.15, math.pi * 0.85, 3.5 * scale, FLUFF_SH)


def room():
    rect(0, 0, W, 800, WALL)
    rect(0, 800, W, H, FLOOR)
    for x in range(-200, 1200, 170):  # floorboards
        line(x, 1024, x + 90, 800, 4, FLOOR_D)
    line(0, 800, 1024, 800, 7, INK)
    # wonky picture frame, knocked crooked by the blast
    poly_o([(96, 96), (286, 74), (302, 238), (112, 262)], CREAM, 8)
    circle(198, 150, 34, GOLD_L)
    poly([(128, 244), (196, 168), (244, 216), (276, 188), (288, 240)], TEAL_L)
    # rug
    ellipse(512, 928, 430, 78, INK)
    ellipse(512, 924, 424, 74, RUG)
    ellipse(512, 924, 340, 54, RUG_D)
    ellipse(512, 924, 322, 48, RUG)


def sofa():
    # legs
    for x in (150, 830):
        poly_o([(x, 790), (x + 44, 790), (x + 36, 852), (x + 8, 852)], FLOOR_D, 6)
    # backrest
    rrect(128, 292, 896, 640, 70, TEAL, outline=8)
    rrect(160, 322, 864, 610, 54, TEAL_L)
    # back cushions either side of the crime scene
    rrect(178, 348, 438, 612, 44, TEAL, outline=7)
    rrect(586, 348, 846, 612, 44, TEAL, outline=7)
    for cx in (308, 716):  # buttons
        circle(cx, 470, 11, TEAL_D)
        circle(cx, 470, 5, INK)
    # the exploded middle cushion: jagged dark hole in the backrest
    hole = [(512, 356), (560, 402), (626, 386), (606, 448), (664, 478),
            (612, 520), (648, 576), (574, 580), (560, 640), (500, 598),
            (438, 636), (436, 568), (366, 566), (404, 512), (352, 472),
            (414, 444), (398, 386), (464, 404)]
    poly_o(hole, (38, 30, 34), 8)
    # torn fabric flaps curling out of the hole
    flaps = [[(464, 404), (398, 386), (430, 330), (492, 362)],
             [(626, 386), (664, 478), (712, 420), (664, 352)],
             [(366, 566), (436, 568), (404, 640), (336, 622)],
             [(648, 576), (574, 580), (612, 656), (684, 636)]]
    for f in flaps:
        poly_o(f, TEAL_L, 6)
        polyline(f[:2], 4, CREAM)  # pale lining on the torn edge
    # cushion springs sprung loose, boinging out either side of the dog
    for sx, lean in ((318, -1), (706, 1)):
        coil = []
        for i in range(41):
            t = i / 40
            coil.append((sx + lean * 46 * t + 26 * math.sin(t * math.pi * 7),
                         636 - 168 * t))
        polyline(coil, 13, INK)
        polyline(coil, 7, (196, 202, 210))
        circle(coil[-1][0], coil[-1][1], 15, INK)
        circle(coil[-1][0], coil[-1][1], 10, (196, 202, 210))
    # seat base and surviving seat cushions
    rrect(150, 624, 874, 806, 40, TEAL_D, outline=8)
    rrect(196, 596, 452, 700, 36, TEAL_L, outline=7)
    rrect(572, 596, 828, 700, 36, TEAL_L, outline=7)
    # burst seat cushion under the dog: split halves splayed apart
    poly_o([(452, 700), (512, 640), (500, 724), (430, 724)], TEAL, 6)
    poly_o([(572, 700), (512, 640), (524, 724), (594, 724)], TEAL, 6)
    # arms
    rrect(84, 452, 238, 792, 62, TEAL, outline=8)
    rrect(786, 452, 940, 792, 62, TEAL, outline=8)
    ellipse(161, 470, 66, 34, TEAL_L)
    ellipse(863, 470, 66, 34, TEAL_L)
    # claw scratches on the left arm: evidence
    for i in range(3):
        polyline(bez((120 + i * 26, 560), (140 + i * 26, 610),
                     (128 + i * 26, 650), (150 + i * 26, 692)), 5, CREAM)


def dog():
    # tail thumping happily against the wreckage, right side
    tail = bez((612, 676), (726, 700), (768, 612), (724, 548))
    polyline(tail, 64, INK)
    polyline(tail, 50, GOLD)
    polyline(tail[18:], 50, GOLD_L)
    # haunches spread wide, planted in the fluff
    ell_o(388, 668, 104, 88, GOLD, 7)
    ell_o(636, 668, 104, 88, GOLD, 7)
    # hind paws turned out, toes up, utterly unbothered
    for cx, s in ((330, -1), (694, 1)):
        ell_o(cx, 742, 72, 36, GOLD_L, 7)
        for i in (-1, 0, 1):
            line(cx + i * 34, 722, cx + i * 38, 748, 5, GOLD_D)
    # torso: chest out, proud as a statue
    body = bez((512, 402), (398, 430), (380, 600), (404, 724)) + \
        bez((404, 724), (470, 756), (554, 756), (620, 724))[1:] + \
        bez((620, 724), (644, 600), (626, 430), (512, 402))[1:]
    poly_o(body, GOLD, 8)
    # cream chest bib with a zigzag feathering edge
    chest = [(512, 448), (578, 520), (548, 560), (584, 616), (540, 656),
             (556, 716), (512, 742), (468, 716), (484, 656), (440, 616),
             (476, 560), (446, 520)]
    poly(chest, MUZZLE)
    # front legs straight down like columns, paws crossed in innocence
    for x0, x1 in ((446, 500), (524, 578)):
        poly_o([(x0, 600), (x1, 600), (x1 - 2, 700), (x0 + 2, 700)], GOLD_L, 7)
    ell_o(496, 708, 58, 30, GOLD_L, 7)   # left paw over right, atop fluff
    ell_o(544, 720, 58, 30, GOLD, 7)
    for cx, cy in ((496, 708), (544, 720)):
        for i in (-1, 1):
            line(cx + i * 26, cy - 12, cx + i * 26, cy + 12, 5, GOLD_D)
    # red collar with a tag: a respectable citizen
    arc(512, 420, 108, 62, math.pi * 0.08, math.pi * 0.92, 30, RED)
    arc(512, 420, 108, 62, math.pi * 0.08, math.pi * 0.92, 4, INK)
    circle(512, 486, 17, INK)
    circle(512, 486, 13, (250, 204, 64))
    circle(512, 482, 4, INK)
    # long floppy ears framing the face
    for cx, tilt in ((378, -1), (646, 1)):
        ear = bez((cx - tilt * 30, 238), (cx + tilt * 66, 300),
                  (cx + tilt * 58, 452), (cx, 496)) + \
            bez((cx, 496), (cx - tilt * 58, 452),
                (cx - tilt * 52, 320), (cx - tilt * 30, 238))[1:]
        poly_o(ear, EAR, 8)
        inner = bez((cx - tilt * 6, 300), (cx + tilt * 34, 356),
                    (cx + tilt * 26, 440), (cx, 462))
        polyline(inner, 16, GOLD_D)
    # head held high
    ell_o(512, 318, 148, 128, GOLD_L, 8)
    # forehead blaze
    poly([(486, 202), (538, 202), (530, 286), (494, 286)], MUZZLE)
    # muzzle
    ell_o(512, 386, 88, 62, MUZZLE, 7)
    ell_o(512, 356, 40, 28, INK, 0)          # nose
    ellipse(498, 346, 13, 8, (120, 110, 118))  # nose shine
    line(512, 382, 512, 404, 6, INK)
    # smug little smirk, one corner lifted
    polyline(bez((512, 404), (478, 430), (446, 428), (430, 408)), 7, INK)
    polyline(bez((512, 404), (546, 434), (584, 430), (598, 402)), 7, INK)
    # tongue tip poking out sideways: zero remorse
    tongue = bez((566, 424), (606, 428), (614, 466), (588, 482)) + \
        bez((588, 482), (566, 472), (558, 446), (566, 424))[1:]
    poly_o(tongue, PINK, 6)
    # eyes shut in serene denial, brows raised high
    arc(446, 318, 34, 20, math.pi * 1.08, math.pi * 1.92, 9, INK)
    arc(578, 318, 34, 20, math.pi * 1.08, math.pi * 1.92, 9, INK)
    arc(446, 288, 38, 18, math.pi * 1.12, math.pi * 1.88, 8, GOLD_D)
    arc(578, 288, 38, 18, math.pi * 1.12, math.pi * 1.88, 8, GOLD_D)
    # cheek blush of pure innocence
    ellipse(414, 368, 26, 15, (246, 178, 128))
    ellipse(610, 368, 26, 15, (246, 178, 128))


FONT = {
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "?": ["01110", "10001", "00001", "00010", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def text(s, cx, cy, px, c):
    w = len(s) * 6 * px - px
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for r, row in enumerate(glyph):
            for col, bit in enumerate(row):
                if bit == "1":
                    rect(x + col * px, cy + r * px,
                         x + (col + 1) * px - 1, cy + (r + 1) * px - 1, c)
        x += 6 * px


def speech():
    # tail first, bubble over it
    poly_o([(700, 196), (616, 330), (770, 226)], FLUFF, 7)
    rrect(648, 52, 982, 216, 46, FLUFF, outline=8)
    text("WHAT", 815, 72, 7, INK)
    text("CUSHION?", 815, 140, 6, RED)


def fluff_storm():
    # blast lines radiating from the burst cushion
    for ang in (192, 218, 322, 348):
        a = math.radians(ang)
        x0, y0 = 512 + 255 * math.cos(a), 540 + 255 * math.sin(a)
        x1, y1 = 512 + 325 * math.cos(a), 540 + 325 * math.sin(a)
        line(x0, y0, x1, y1, 7, GOLD_D)
    # airborne tufts, still settling
    for cx, cy, s in ((150, 330, 0.62), (252, 196, 0.8), (120, 540, 0.55),
                      (884, 330, 0.6), (930, 560, 0.52), (716, 268, 0.5),
                      (330, 120, 0.55), (70, 720, 0.6), (958, 748, 0.58)):
        cloud(cx, cy, s)
    # drift piled on both arms and the seat
    cloud(160, 452, 0.85)
    cloud(864, 452, 0.85)
    cloud(268, 648, 1.05)
    cloud(756, 648, 1.05)
    # the great drift the dog is enthroned in, spilling over the front
    cloud(392, 726, 1.25)
    cloud(632, 726, 1.25)
    cloud(512, 764, 1.35)
    cloud(300, 792, 1.0)
    cloud(724, 792, 1.0)
    # floor drifts and stray balls rolling away
    cloud(196, 902, 1.15)
    cloud(828, 902, 1.15)
    cloud(512, 946, 0.9)
    for cx, cy, r in ((96, 856, 26), (940, 856, 24), (356, 968, 20),
                      (676, 972, 18), (64, 640, 18), (966, 646, 17)):
        circle(cx, cy + 5, r, FLUFF_SH)
        circle(cx, cy, r + 4, INK)
        circle(cx, cy, r, FLUFF)
    # one tuft worn as a wig, one stuck to the nose
    cloud(512, 182, 0.78)
    circle(548, 344, 17, INK)
    circle(548, 344, 13, FLUFF)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in (0, 1):
                base = ((2 * y + dy) * SW + 2 * x) * 3
                for dx in (0, 1):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            raw += bytes((r // 4, g // 4, b // 4))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    room()
    sofa()
    dog()
    fluff_storm()
    speech()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    write_png(out)
    print(out)


if __name__ == "__main__":
    main()
