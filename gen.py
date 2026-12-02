#!/usr/bin/env python3
"""Peek & Reach -- a procedural kitten portrait rendered with the standard library only.

A cream kitten peeks over a soft knitted blanket and reaches one big paw
toward the viewer. The scene is painted at twice the final resolution and
box-averaged down, so every edge lands smooth. Output: entry.png, 1024x1024.
"""
import math
import random
import struct
import zlib

OUT = 1024
SS = 2
W = OUT * SS
H = OUT * SS
rng = random.Random(20261202)

canvas = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def put(x, y, r, g, b, a):
    if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    canvas[i] = clamp(canvas[i] * ia + r * a)
    canvas[i + 1] = clamp(canvas[i + 1] * ia + g * a)
    canvas[i + 2] = clamp(canvas[i + 2] * ia + b * a)


def S(v):
    return v * SS


# ---------------------------------------------------------------- shapes

def ellipse(cx, cy, rx, ry, color, alpha=1.0, feather=0.0, rot=0.0):
    cx, cy, rx, ry = S(cx), S(cy), S(rx), S(ry)
    feather = S(feather)
    r, g, b = color
    cr, sr = math.cos(rot), math.sin(rot)
    reach = max(rx, ry) + feather + 2
    x0, x1 = int(cx - reach), int(cx + reach) + 1
    y0, y1 = int(cy - reach), int(cy + reach) + 1
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            dx = x - cx
            lx = dx * cr + dy * sr
            ly = -dx * sr + dy * cr
            d = math.sqrt((lx / rx) ** 2 + (ly / ry) ** 2)
            if feather > 0:
                t = (1.0 - d) * min(rx, ry) / feather
                a = alpha * (1.0 if t >= 1 else (0.0 if t <= -1 else 0.5 + 0.5 * t))
            else:
                a = alpha if d <= 1.0 else 0.0
            if a > 0:
                put(x, y, r, g, b, a)


def glow(cx, cy, rad, color, peak):
    cx, cy, rad = S(cx), S(cy), S(rad)
    r, g, b = color
    x0, x1 = int(cx - rad), int(cx + rad) + 1
    y0, y1 = int(cy - rad), int(cy + rad) + 1
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            d = math.hypot(x - cx, y - cy) / rad
            if d < 1.0:
                put(x, y, r, g, b, peak * (1.0 - d) ** 1.6)


def stamp(cx, cy, rad, color, alpha):
    cx, cy, rad = S(cx), S(cy), max(0.6, S(rad))
    r, g, b = color
    x0, x1 = int(cx - rad - 1), int(cx + rad + 2)
    y0, y1 = int(cy - rad - 1), int(cy + rad + 2)
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            d = math.hypot(x - cx, y - cy) / rad
            if d < 1.0:
                put(x, y, r, g, b, alpha * (1.0 - d * d * 0.55))


def bez(p0, p1, p2, n=26):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1.0 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


def stroke(pts, width, color, alpha=1.0, taper=0.0, wobble=0.0):
    dense = []
    step = max(0.8, width * 0.32)
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        seg = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        for k in range(seg):
            t = k / seg
            dense.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    dense.append(pts[-1])
    n = len(dense)
    for i, (x, y) in enumerate(dense):
        t = i / max(1, n - 1)
        w = width * (1.0 - taper * abs(2 * t - 1))
        if wobble:
            w *= 1.0 + wobble * math.sin(t * 9.0 + x * 0.05)
        stamp(x, y, max(0.5, w * 0.5), color, alpha)


def fill_poly(pts, color, alpha=1.0, feather=2.0):
    r, g, b = color
    ys = [p[1] for p in pts]
    y_lo, y_hi = int(min(ys)), int(max(ys)) + 1
    n = len(pts)
    for yy in range(y_lo, y_hi):
        hits = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                hits.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        hits.sort()
        for k in range(0, len(hits) - 1, 2):
            xa, xb = hits[k], hits[k + 1]
            x = int(xa)
            while x <= int(xb):
                edge_d = min(x - xa, xb - x)
                a = alpha * min(1.0, 0.35 + edge_d / max(1.0, feather))
                put(S(x), S(yy), r, g, b, a)
                if SS == 2:
                    put(S(x) + 1, S(yy), r, g, b, a)
                    put(S(x), S(yy) + 1, r, g, b, a)
                    put(S(x) + 1, S(yy) + 1, r, g, b, a)
                x += 1


def heart(cx, cy, size, color, alpha):
    r, g, b = color
    rad = S(size)
    ccx, ccy = S(cx), S(cy)
    x0, x1 = int(ccx - rad * 1.3), int(ccx + rad * 1.3) + 1
    y0, y1 = int(ccy - rad * 1.3), int(ccy + rad * 1.3) + 1
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            px = (x - ccx) / rad
            py = -(y - ccy) / rad
            v = (px * px + py * py - 0.55) ** 3 - px * px * py ** 3
            if v < 0:
                edge = min(1.0, -v * 6.0)
                put(x, y, r, g, b, alpha * (0.35 + 0.65 * edge))


def sparkle(cx, cy, size, color, alpha):
    for ang in (0.0, math.pi / 2):
        pts = [(cx + math.cos(ang) * size * (t - 0.5) * 2,
                cy + math.sin(ang) * size * (t - 0.5) * 2) for t in
               [i / 12 for i in range(13)]]
        stroke(pts, size * 0.22, color, alpha, taper=0.85)


# ---------------------------------------------------------------- palette

CREAM_TOP = (255, 243, 219)
PEACH_LOW = (255, 205, 158)
FUR = (253, 240, 218)
FUR_LIGHT = (255, 250, 238)
FUR_SHADE = (238, 210, 172)
GINGER = (242, 168, 92)
GINGER_DEEP = (224, 140, 66)
PINK = (250, 170, 178)
PINK_DEEP = (240, 128, 142)
BLANKET = (244, 172, 146)
BLANKET_DARK = (226, 140, 118)
BLANKET_LIGHT = (252, 196, 172)
INK = (58, 38, 28)
AMBER = (150, 88, 26)
AMBER_DEEP = (84, 44, 12)

# ---------------------------------------------------------------- background

for y in range(H):
    t = y / H
    r = CREAM_TOP[0] + (PEACH_LOW[0] - CREAM_TOP[0]) * t
    g = CREAM_TOP[1] + (PEACH_LOW[1] - CREAM_TOP[1]) * t
    b = CREAM_TOP[2] + (PEACH_LOW[2] - CREAM_TOP[2]) * t
    row = y * W * 3
    for x in range(W):
        i = row + x * 3
        canvas[i] = int(r)
        canvas[i + 1] = int(g)
        canvas[i + 2] = int(b)

glow(512, 420, 560, (255, 252, 236), 0.55)
# warm halo of light sitting behind the head, so the kitten glows against
# the room instead of pasting onto a flat wash
glow(512, 368, 448, (255, 233, 180), 0.34)
glow(512, 338, 262, (255, 247, 216), 0.26)
glow(512, 540, 520, (255, 220, 172), 0.12)
for bx, by, br, ba in [(120, 150, 70, 0.20), (880, 110, 55, 0.18), (930, 300, 42, 0.15),
                       (90, 360, 46, 0.14), (760, 180, 34, 0.16), (210, 90, 30, 0.15),
                       (640, 90, 26, 0.13), (60, 560, 38, 0.10), (960, 520, 40, 0.10),
                       (150, 250, 26, 0.12), (900, 430, 30, 0.11), (330, 120, 22, 0.11)]:
    glow(bx, by, br, (255, 255, 248), ba)
# a few faint bokeh rings drifting at the edges, kept well clear of the face
for bx, by, br in [(118, 148, 52), (884, 112, 40), (932, 302, 30), (88, 362, 34)]:
    ring = [(bx + math.cos(i / 28 * math.tau) * br, by + math.sin(i / 28 * math.tau) * br)
            for i in range(29)]
    stroke(ring, 3.0, (255, 252, 240), 0.08)

# vignette
for y in range(H):
    for x in range(W):
        dx = (x / W - 0.5) * 2
        dy = (y / H - 0.52) * 2
        d = math.sqrt(dx * dx + dy * dy)
        if d > 0.85:
            a = min(0.34, (d - 0.85) * 0.30)
            put(x, y, 166, 96, 54, a)

# ---------------------------------------------------------------- kitten body hints

HEAD = (512, 438)
HRX, HRY = 332, 292


def fur_tone(base, spread=14):
    d = rng.uniform(-spread, spread)
    return (clamp(base[0] + d), clamp(base[1] + d * 0.85), clamp(base[2] + d * 0.6))

# chest fluff behind the blanket line
ellipse(512, 720, 300, 190, FUR_SHADE, 0.85, feather=30)

# ears (behind head): low, plump and round-tipped, tucked into the crown
# so they read as fur and cartilage, never as triangles of card
def ear(side):
    sx = HEAD[0] + side * 196
    base_y = HEAD[1] - 104
    tip = (sx + side * 34, base_y - 116)
    base_out = (sx + side * 104, base_y + 72)
    base_in = (sx - side * 100, base_y + 64)
    tip_out = (sx + side * 58, base_y - 100)
    tip_in = (sx + side * 6, base_y - 106)
    # both flanks bow outward and the tip rolls over in one wide curve,
    # so the silhouette stays plump all the way around
    outer = bez(base_out, (sx + side * 112, base_y - 34), tip_out, 16)
    crown = bez(tip_out, (sx + side * 40, base_y - 130), tip_in, 12)
    inner_side = bez(tip_in, (sx - side * 74, base_y - 44), base_in, 16)
    bottom = bez(base_in, (sx - side * 6, base_y + 104), base_out, 12)
    outline = outer + crown[1:] + inner_side[1:] + bottom[1:]
    ear_base = (248, 214, 162)
    # a soft shadow copy first, nudged down, so the ear lifts off the room
    fill_poly([(x, y + 7) for x, y in outline], (228, 172, 118), 0.35, feather=7.0)
    fill_poly(outline, ear_base, 1.0, feather=6.0)
    # feather the silhouette with two wide, faint passes of its own colour
    # instead of a drawn outline; the edge dissolves like short fur
    stroke(outline + [outline[0]], 15, ear_base, 0.22)
    stroke(outline + [outline[0]], 8, (240, 196, 136), 0.28)
    # colour settles in layers: ginger warmth up top, cream melting down
    # into the crown at the base
    wash = bez((sx - side * 84, base_y - 22), (sx - side * 52, base_y - 88), tip_in, 12) + \
        bez(tip_in, (sx + side * 44, base_y - 104), (sx + side * 78, base_y - 24), 12)[1:] + \
        bez((sx + side * 78, base_y - 24), (sx, base_y + 8), (sx - side * 84, base_y - 22), 10)[1:]
    fill_poly(wash, GINGER, 0.34, feather=8.0)
    # one soft ginger line along the outer rim keeps the ear readable
    # at a glance without bringing back the cardboard edge
    stroke(outer + crown[1:], 6, GINGER_DEEP, 0.27, taper=0.3)
    ellipse(sx + side * 30, base_y - 78, 52, 40, GINGER_DEEP, 0.16, feather=22)
    ellipse(sx, base_y + 52, 96, 44, FUR, 0.5, feather=26)
    ellipse(sx, base_y + 66, 78, 30, FUR_LIGHT, 0.35, feather=22)
    # inner ear: a rounded teardrop whose pink deepens toward its heart
    # and fades out at every edge, the way real ear skin catches light
    inner = bez((sx - side * 50, base_y + 36), (sx - side * 58, base_y - 28),
                (sx + side * 14, base_y - 84), 12) + \
        bez((sx + side * 14, base_y - 84), (sx + side * 52, base_y - 26),
            (sx + side * 50, base_y + 40), 12)[1:] + \
        bez((sx + side * 50, base_y + 40), (sx, base_y + 58), (sx - side * 50, base_y + 36), 10)[1:]
    fill_poly(inner, (252, 198, 200), 0.92, feather=6.0)
    heart_c = (sx + side * 2, base_y - 12)
    smaller = [(heart_c[0] + (x - heart_c[0]) * 0.7, heart_c[1] + (y - heart_c[1]) * 0.7)
               for x, y in inner]
    fill_poly(smaller, PINK, 0.62, feather=8.0)
    ellipse(sx, base_y + 2, 24, 32, PINK_DEEP, 0.34, feather=13)
    ellipse(sx - side * 8, base_y - 34, 15, 20, (255, 222, 222), 0.4, feather=10)
    # cream fringe lapping over the pink rim, so no hard edge survives
    for k in range(34):
        t = rng.random()
        edge_x = sx + side * rng.uniform(-52, 52)
        edge_y = base_y + 34 - t * 96
        lean = side * rng.uniform(-7, 7)
        stroke(bez((edge_x, edge_y + 12), (edge_x + lean * 0.5, edge_y + 2),
                   (edge_x + lean, edge_y - rng.uniform(7, 15)), 5),
               rng.uniform(1.8, 2.8), fur_tone(FUR_LIGHT, 6), rng.uniform(0.3, 0.55), taper=0.55)
    # fur flowing up the whole ear, denser than before and mixed in tone
    for k in range(64):
        t = rng.random()
        bx = sx + side * rng.uniform(-78, 78) * (1 - t * 0.42) + side * 16 * t
        by = base_y + 40 - t * 138
        ln = rng.uniform(13, 27)
        tone = fur_tone(GINGER, 12) if rng.random() < 0.32 else fur_tone(ear_base, 12)
        stroke(bez((bx, by), (bx + side * rng.uniform(0, 6), by - ln * 0.55),
                   (bx + side * rng.uniform(2, 10), by - ln), 5),
               rng.uniform(1.9, 3.0), tone, rng.uniform(0.26, 0.5), taper=0.5)
    # short strokes crossing the outer silhouette fuzz the ear's rim
    for k in range(26):
        t = k / 25
        # walk the upper rim by hand: from outer base, over the tip, down inside
        if t < 0.5:
            u = t * 2
            ex = base_out[0] + (tip_out[0] - base_out[0]) * u + side * math.sin(u * math.pi) * 14
            ey = base_out[1] + (tip_out[1] - base_out[1]) * u
        else:
            u = (t - 0.5) * 2
            ex = tip_out[0] + (tip_in[0] - tip_out[0]) * u
            ey = tip_out[1] + (tip_in[1] - tip_out[1]) * u - math.sin(u * math.pi) * 16
        ln = rng.uniform(8, 17)
        stroke(bez((ex - side * 6, ey + 5), (ex, ey - ln * 0.5),
                   (ex + side * rng.uniform(0, 7), ey - ln), 5),
               rng.uniform(2.0, 3.2), fur_tone(ear_base, 10), rng.uniform(0.35, 0.6), taper=0.55)
    # a fine fan of tuft hairs curling off the rounded tip
    for k in range(9):
        a = -0.55 + k * 0.14
        p0 = (tip[0], tip[1] + 16)
        p1 = (tip[0] + math.sin(a + side * 0.35) * 17, tip[1] - 3)
        p2 = (tip[0] + math.sin(a + side * 0.35) * 29, tip[1] - 17 - (k % 3) * 4)
        stroke(bez(p0, p1, p2, 8), 2.2, FUR_LIGHT, 0.55, taper=0.7)

# head base with a slightly squarish-cheek silhouette: two stacked ellipses
ellipse(HEAD[0], HEAD[1] - 26, HRX - 22, HRY - 30, FUR, 1.0, feather=6)
ellipse(HEAD[0], HEAD[1] + 44, HRX, HRY - 62, FUR, 1.0, feather=6)

# ears planted into the crown so their bases melt into the head fur
ear(-1)
ear(1)

# melt each ear base into the crown: layered washes, then long strokes
# woven both ways across the seam until no join can be found
for side in (-1, 1):
    sx = HEAD[0] + side * 196
    ellipse(sx, HEAD[1] - 26, 126, 54, FUR, 0.55, feather=30)
    ellipse(sx, HEAD[1] - 44, 104, 38, (244, 212, 160), 0.32, feather=26)
    ellipse(sx, HEAD[1] - 6, 112, 34, FUR_LIGHT, 0.3, feather=24)
    # crown fur sweeping down over the ear's lower edge
    for k in range(120):
        bx = sx + rng.uniform(-108, 108)
        by = HEAD[1] - 92 + rng.uniform(-8, 30)
        ln = rng.uniform(30, 58)
        tone = fur_tone((240, 196, 138), 12) if rng.random() < 0.3 else fur_tone(FUR, 12)
        stroke(bez((bx, by), (bx + rng.uniform(-6, 6), by + ln * 0.55),
                   (bx + rng.uniform(-9, 9), by + ln), 6),
               rng.uniform(2.2, 3.8), tone, rng.uniform(0.28, 0.55), taper=0.5)
    # ear fur reaching back down into the crown, against the first weave
    for k in range(52):
        bx = sx + rng.uniform(-84, 84)
        by = HEAD[1] - 30 + rng.uniform(-6, 18)
        ln = rng.uniform(20, 38)
        stroke(bez((bx, by), (bx + rng.uniform(-5, 5), by + ln * 0.5),
                   (bx + rng.uniform(-8, 8), by + ln), 5),
               rng.uniform(2.0, 3.2), fur_tone((246, 208, 150), 12),
               rng.uniform(0.3, 0.55), taper=0.5)
    # a last scatter of pale flyaways right on the old seam line
    for k in range(36):
        bx = sx + rng.uniform(-96, 96)
        by = HEAD[1] - 52 + rng.uniform(-6, 10)
        stroke(bez((bx, by), (bx + rng.uniform(-4, 4), by + 11), (bx + rng.uniform(-7, 7), by + 22), 5),
               2.4, fur_tone(FUR_LIGHT, 6), rng.uniform(0.35, 0.6), taper=0.5)

# ginger crown patch, settled into the top of the head
ellipse(512, 252, 150, 78, GINGER, 0.55, feather=52)
ellipse(420, 268, 80, 52, GINGER_DEEP, 0.28, feather=44)
ellipse(616, 262, 72, 48, GINGER, 0.3, feather=42)

# face shading: gentle side shadows and a lit muzzle
glow(196, 470, 190, FUR_SHADE, 0.42)
glow(828, 470, 190, FUR_SHADE, 0.42)
glow(512, 716, 260, FUR_SHADE, 0.30)
ellipse(512, 600, 196, 128, FUR_LIGHT, 0.9, feather=52)
ellipse(512, 268, 210, 110, FUR_LIGHT, 0.55, feather=60)

# ---------------------------------------------------------------- fur strokes

def fur_tone(base, spread=14):
    d = rng.uniform(-spread, spread)
    return (clamp(base[0] + d), clamp(base[1] + d * 0.85), clamp(base[2] + d * 0.6))


# silhouette fluff: short strokes sweeping outward around the head rim
for k in range(340):
    ang = rng.uniform(0, math.tau)
    if 0.35 * math.pi < ang < 0.72 * math.pi:
        continue  # leave the chin to the blanket shadow
    ex = HEAD[0] + math.cos(ang) * (HRX - 6)
    ey = HEAD[1] + 10 + math.sin(ang) * (HRY - 40)
    length = rng.uniform(12, 30)
    if math.sin(ang) < -0.72:
        length *= 0.45  # keep the crown soft, not spiky
    sway = rng.uniform(-0.35, 0.35)
    p0 = (ex - math.cos(ang) * 10, ey - math.sin(ang) * 10)
    p1 = (ex + math.cos(ang + sway) * length * 0.6, ey + math.sin(ang + sway) * length * 0.6)
    p2 = (ex + math.cos(ang + sway * 1.6) * length, ey + math.sin(ang + sway * 1.6) * length + 4)
    tone = fur_tone((240, 196, 138), 14) if (ey < 320 and rng.random() < 0.28) else fur_tone(FUR, 16)
    stroke(bez(p0, p1, p2, 7), rng.uniform(2.8, 4.8), tone, rng.uniform(0.42, 0.74), taper=0.55)

# cheek tufts
for side in (-1, 1):
    for k in range(46):
        t = k / 45
        bx = HEAD[0] + side * (HRX - 26 - t * 30)
        by = HEAD[1] + 60 + t * 150
        ln = rng.uniform(26, 52) * (1 - t * 0.35)
        p0 = (bx, by)
        p1 = (bx + side * ln * 0.55, by + ln * 0.38)
        p2 = (bx + side * ln * 0.85, by + ln * 0.85)
        stroke(bez(p0, p1, p2, 7), rng.uniform(3.2, 5.4), fur_tone(FUR, 14),
               rng.uniform(0.55, 0.9), taper=0.6)

# forehead and face fur: many fine strokes flowing outward and down
for k in range(920):
    ang = rng.uniform(0, math.tau)
    rad = math.sqrt(rng.random()) * 0.92
    fx = HEAD[0] + math.cos(ang) * HRX * rad
    fy = HEAD[1] + math.sin(ang) * (HRY - 40) * rad
    if fy > 540 and abs(fx - 512) < 190:
        continue  # keep the muzzle clean
    if abs(fy - 470) < 96 and (abs(fx - 398) < 86 or abs(fx - 626) < 86):
        continue  # keep the eyes clean
    vx = math.cos(ang) + rng.uniform(-0.25, 0.25)
    vy = math.sin(ang) + 0.62 + rng.uniform(-0.2, 0.2)
    norm = max(0.3, math.hypot(vx, vy))
    ln = rng.uniform(8, 19)
    p0 = (fx, fy)
    p1 = (fx + vx / norm * ln * 0.5, fy + vy / norm * ln * 0.5)
    p2 = (fx + vx / norm * ln, fy + vy / norm * ln + 3)
    tone = fur_tone((240, 196, 138), 12) if (fy < 320 and rng.random() < 0.3) else fur_tone(FUR, 15)
    stroke(bez(p0, p1, p2, 6), rng.uniform(2.0, 3.4), tone, rng.uniform(0.18, 0.4), taper=0.5)

# crown tabby hints: three wide, whisper-soft ginger stripes
for off, wd in [(-56, 34), (0, 38), (56, 34)]:
    pts = bez((512 + off * 0.8, 216), (512 + off, 256), (512 + off * 1.12, 308), 14)
    stroke(pts, wd, GINGER_DEEP, 0.065, taper=0.6)

# a whisper of rim light kept strictly inside the crown silhouette,
# fading out toward both cheeks; nothing floats above the head any more
for i in range(36):
    t0 = i / 36
    t1 = (i + 1) / 36
    fade = math.sin(t0 * math.pi) ** 1.4
    seg = []
    for t in (t0, (t0 + t1) / 2, t1):
        ang = math.pi * (1.16 + 0.68 * t)
        seg.append((512 + math.cos(ang) * 288, 414 + math.sin(ang) * 240))
    stroke(seg, 11, (255, 238, 196), 0.13 * fade)
    stroke(seg, 5, (255, 248, 222), 0.12 * fade)

# ---------------------------------------------------------------- face

# blush first so features sit on top
glow(322, 586, 82, PINK, 0.42)
glow(702, 586, 82, PINK, 0.42)
glow(322, 586, 42, PINK_DEEP, 0.2)
glow(702, 586, 42, PINK_DEEP, 0.2)

def eye(cx, cy, side):
    # soft socket shadow
    ellipse(cx, cy + 6, 74, 88, FUR_SHADE, 0.35, feather=20)
    # iris: radial amber gradient, dark rim to warm center
    for step in range(16, -1, -1):
        t = step / 16
        col = (clamp(AMBER_DEEP[0] + (AMBER[0] - AMBER_DEEP[0]) * (1 - t) + 46 * (1 - t) ** 2),
               clamp(AMBER_DEEP[1] + (AMBER[1] - AMBER_DEEP[1]) * (1 - t) + 30 * (1 - t) ** 2),
               clamp(AMBER_DEEP[2] + (AMBER[2] - AMBER_DEEP[2]) * (1 - t) + 8 * (1 - t) ** 2))
        ellipse(cx, cy, 60 * t + 4, 76 * t + 4, col, 1.0, feather=2)
    # pupil, tall oval
    ellipse(cx, cy + 4, 30, 46, (24, 12, 8), 1.0, feather=2)
    ellipse(cx, cy + 4, 20, 36, (8, 4, 3), 1.0, feather=2)
    # pleading upward gaze: highlights sit high
    ellipse(cx - 16, cy - 26, 17, 21, (255, 255, 255), 0.98, feather=3)
    ellipse(cx + 18, cy + 26, 8, 10, (255, 244, 214), 0.85, feather=3)
    ellipse(cx + 8, cy - 44, 5, 6, (255, 255, 255), 0.7, feather=2)
    # upper lid: firm dark arc, thicker toward the outer corner
    lid = []
    for i in range(31):
        t = i / 30
        ang = math.pi * (1.02 + 0.96 * t)
        lid.append((cx + math.cos(ang) * 64, cy + math.sin(ang) * 80))
    stroke(lid, 9, INK, 0.92, taper=0.25)
    # outer flick
    flick = bez((cx + side * 62, cy - 18), (cx + side * 78, cy - 30), (cx + side * 92, cy - 44), 8)
    stroke(flick, 5, INK, 0.8, taper=0.7)
    # lower waterline glint
    low = []
    for i in range(21):
        t = i / 20
        ang = math.pi * (0.12 + 0.76 * t)
        low.append((cx + math.cos(ang) * 58, cy + math.sin(ang) * 74))
    stroke(low, 3.4, (255, 236, 196), 0.75, taper=0.4)
    # inner brow raised in a plea: a clear arc tilting up toward the nose
    brow = bez((cx + side * 50, cy - 110), (cx + side * 4, cy - 132), (cx - side * 50, cy - 144), 14)
    stroke(brow, 7.5, (200, 142, 88), 0.48, taper=0.45)
    brow2 = bez((cx + side * 42, cy - 98), (cx + side * 0, cy - 116), (cx - side * 42, cy - 126), 14)
    stroke(brow2, 5, (214, 160, 104), 0.34, taper=0.45)

eye(398, 472, -1)
eye(626, 472, 1)

# nose: small rounded pink triangle with a soft shine
ellipse(512, 574, 30, 20, PINK_DEEP, 1.0, feather=3)
ellipse(512, 580, 22, 13, PINK, 0.85, feather=3)
ellipse(502, 566, 9, 6, (255, 220, 222), 0.8, feather=2)
# philtrum + w mouth
stroke([(512, 592), (512, 604)], 4.0, (170, 96, 92), 0.85)
mouth_l = bez((512, 604), (496, 620), (474, 612), 12)
mouth_r = bez((512, 604), (528, 620), (550, 612), 12)
stroke(mouth_l, 5.0, (146, 78, 76), 0.95, taper=0.35)
stroke(mouth_r, 5.0, (146, 78, 76), 0.95, taper=0.35)
# tiny tongue tip peeking out, a fresh little moment
ellipse(512, 624, 13, 9, PINK, 0.95, feather=2)
stroke(bez((512, 618), (512, 626), (512, 630), 6), 2.2, PINK_DEEP, 0.6)

# whiskers: thin, curved, with a warm shadow under each pale line
for side in (-1, 1):
    for k, (dy, lift, ln) in enumerate([(-18, -30, 225), (0, -6, 248), (18, 20, 218)]):
        p0 = (512 + side * 92, 582 + dy)
        p1 = (512 + side * (92 + ln * 0.55), 582 + dy + lift * 0.4)
        p2 = (512 + side * (92 + ln), 582 + dy + lift)
        pts = bez(p0, p1, p2, 22)
        stroke([(x, y + 3) for x, y in pts], 3.4 - k * 0.3, (198, 162, 122), 0.45, taper=0.6)
        stroke(pts, 2.8 - k * 0.3, (255, 253, 246), 0.95, taper=0.6)

# ---------------------------------------------------------------- blanket

def blanket_edge(x):
    return 706 + 16 * math.sin(x / 1024 * math.pi * 1.6 + 0.4) + 8 * math.sin(x / 1024 * math.pi * 4.2)

# shadow the chin casts on the blanket
glow(512, 724, 240, (196, 104, 78), 0.30)

for y in range(H):
    yy = y / SS
    if yy < 660:
        continue
    row = y * W * 3
    for x in range(W):
        xx = x / SS
        edge = blanket_edge(xx)
        if yy >= edge:
            t = min(1.0, (yy - edge) / 300)
            r = BLANKET_LIGHT[0] + (BLANKET_DARK[0] - BLANKET_LIGHT[0]) * t
            g = BLANKET_LIGHT[1] + (BLANKET_DARK[1] - BLANKET_LIGHT[1]) * t
            b = BLANKET_LIGHT[2] + (BLANKET_DARK[2] - BLANKET_LIGHT[2]) * t
            i = row + x * 3
            canvas[i] = clamp(r)
            canvas[i + 1] = clamp(g)
            canvas[i + 2] = clamp(b)

# rolled top edge of the blanket: a soft bright band following the curve
edge_pts = [(x, blanket_edge(x)) for x in range(0, 1025, 16)]
stroke(edge_pts, 26, BLANKET_LIGHT, 0.85)
stroke([(x, blanket_edge(x) + 16) for x in range(0, 1025, 16)], 10, BLANKET_DARK, 0.35)
stroke([(x, blanket_edge(x) - 8) for x in range(0, 1025, 16)], 5, (255, 224, 200), 0.5)

# soft fold shadows so the blanket drapes instead of sitting flat
for fx, fw in [(170, 60), (430, 44), (880, 66)]:
    fold = [(fx + 14 * math.sin((y - 720) / 90), y) for y in range(724, 1024, 24)]
    stroke(fold, fw, BLANKET_DARK, 0.13)
    stroke([(x - fw * 0.42, y) for x, y in fold], fw * 0.4, BLANKET_LIGHT, 0.16)

# knit texture: quiet rows of little v stitches
for row_i in range(9):
    yy = 748 + row_i * 34
    for col_i in range(22):
        xx = 26 + col_i * 48 + (24 if row_i % 2 else 0)
        if yy < blanket_edge(xx) + 26:
            continue
        tone = BLANKET_DARK if (row_i + col_i) % 2 else BLANKET_LIGHT
        stroke(bez((xx - 11, yy - 7), (xx - 4, yy + 5), (xx, yy + 9), 6), 3.4, tone, 0.30, taper=0.3)
        stroke(bez((xx + 11, yy - 7), (xx + 4, yy + 5), (xx, yy + 9), 6), 3.4, tone, 0.30, taper=0.3)

# the head's own shadow pooled on the blanket under the chin, laid down
# after the knit so the kitten sits in the scene instead of hovering
ellipse(512, 744, 274, 31, (196, 104, 78), 0.30, feather=22)
ellipse(512, 736, 198, 19, (176, 90, 64), 0.20, feather=15)
ellipse(300, 742, 120, 16, (190, 100, 74), 0.16, feather=16)
ellipse(724, 742, 120, 16, (190, 100, 74), 0.16, feather=16)

# ---------------------------------------------------------------- paws

# small paw resting on the blanket edge, left side
glow(292, 734, 100, (196, 104, 78), 0.45)
ellipse(292, 744, 84, 22, (190, 100, 76), 0.35, feather=14)
ellipse(292, 716, 78, 48, FUR_SHADE, 0.9, feather=6, rot=-0.12)
ellipse(292, 708, 74, 45, FUR, 1.0, feather=5, rot=-0.12)
for tx in (250, 292, 334):
    ellipse(tx, 682, 26, 20, FUR, 1.0, feather=5)
ellipse(290, 698, 64, 36, FUR_LIGHT, 0.85, feather=8, rot=-0.12)
# shade tucked under each toe and along the paw's lower edge, so the
# little paw has form instead of floating as a pale mitten
for tx in (250, 292, 334):
    ellipse(tx, 702, 23, 12, FUR_SHADE, 0.3, feather=8)
ellipse(292, 742, 66, 16, FUR_SHADE, 0.35, feather=10)
for off in (-32, 0, 32):
    stroke(bez((292 + off, 688), (292 + off + 2, 708), (292 + off + 3, 730), 6),
           4.6, (196, 152, 108), 0.9, taper=0.3)
for k in range(40):
    ang = rng.uniform(math.pi * 0.9, math.pi * 1.9)
    fx = 292 + math.cos(ang) * rng.uniform(40, 70)
    fy = 712 + math.sin(ang) * rng.uniform(24, 42)
    stroke(bez((fx, fy), (fx + rng.uniform(-4, 4), fy - 6), (fx + rng.uniform(-6, 6), fy - 12), 5),
           2.2, fur_tone(FUR_LIGHT, 6), 0.45, taper=0.5)

# a small ball of yarn left on the blanket near the little paw, one loose
# strand wandering up toward it: the kitten was playing a moment ago
YARN = (238, 158, 102)
YARN_DEEP = (198, 108, 68)
YARN_LIGHT = (255, 222, 178)
BALL = (154, 910)
# the loose strand lies in a lazy S across the blanket and ends in a
# small hook just under the little paw, as if dropped mid-bat
strand = bez((186, 874), (226, 854), (240, 824), 12) + \
    bez((240, 824), (250, 798), (268, 780), 10)[1:] + \
    bez((268, 780), (282, 768), (276, 756), 8)[1:]
stroke([(x + 3, y + 5) for x, y in strand], 7.5, (186, 98, 74), 0.22)
stroke(strand, 6.5, YARN_DEEP, 0.9)
stroke([(x - 1, y - 2) for x, y in strand], 2.4, YARN_LIGHT, 0.6)
ellipse(156, 958, 58, 13, (178, 92, 66), 0.32, feather=9)
ellipse(BALL[0], BALL[1], 56, 52, YARN, 1.0, feather=4)
ellipse(170, 926, 44, 37, (220, 132, 84), 0.5, feather=14)
ellipse(134, 888, 31, 25, YARN_LIGHT, 0.6, feather=12)
# wraps wind around the ball at drifting angles, each a soft band with
# its own highlight, never a tidy grid
for a1, a2, bow, al in [(190, 350, 16, 0.4), (175, 15, 24, 0.44), (160, 32, 19, 0.4),
                        (205, 333, 30, 0.36), (148, 44, 12, 0.3)]:
    p1 = (BALL[0] + 54 * math.cos(math.radians(a1)), BALL[1] + 50 * math.sin(math.radians(a1)))
    p2 = (BALL[0] + 54 * math.cos(math.radians(a2)), BALL[1] + 50 * math.sin(math.radians(a2)))
    mid = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + bow)
    wrap = bez(p1, mid, p2, 14)
    stroke(wrap, 7, YARN_DEEP, al)
    stroke([(x, y - 3) for x, y in wrap], 2.6, YARN_LIGHT, 0.5)
for a1, a2, bow in [(252, 68, -13), (232, 50, -9)]:
    p1 = (BALL[0] + 54 * math.cos(math.radians(a1)), BALL[1] + 50 * math.sin(math.radians(a1)))
    p2 = (BALL[0] + 54 * math.cos(math.radians(a2)), BALL[1] + 50 * math.sin(math.radians(a2)))
    mid = ((p1[0] + p2[0]) / 2 + bow, (p1[1] + p2[1]) / 2)
    wrap = bez(p1, mid, p2, 14)
    stroke(wrap, 6, YARN_DEEP, 0.3)
    stroke([(x - 3, y) for x, y in wrap], 2.2, YARN_LIGHT, 0.42)
stroke(bez((172, 866), (184, 852), (196, 850), 8), 4.2, YARN_DEEP, 0.75, taper=0.4)

# the big reaching paw: foreground, lower right, coming at the viewer
glow(672, 884, 210, (178, 92, 66), 0.42)
ellipse(676, 956, 170, 40, (186, 98, 74), 0.3, feather=20)
# forearm sweeping in from the lower right corner: a tapering, rounded
# limb built from stacked ellipses, lit from above and shaded below,
# so it carries volume instead of reading as a flat ribbon
arm_p0, arm_p1, arm_p2 = (1036, 1054), (916, 950), (766, 872)
arm = bez(arm_p0, arm_p1, arm_p2, 30)
# the shadow the arm lays across the blanket
stroke([(x + 12, y + 40) for x, y in arm], 148, (186, 98, 74), 0.20)
ARM_ROT = 0.59


def arm_radius(t):
    return 82 - 27 * t


for layer in range(4):
    for i, (ax, ay) in enumerate(arm):
        t = i / (len(arm) - 1)
        r = arm_radius(t)
        if layer == 0:
            ellipse(ax, ay, r * 1.32, r * 0.84, FUR_SHADE, 0.95, feather=10, rot=ARM_ROT)
        elif layer == 1:
            ellipse(ax - 7, ay - 9, r * 1.24, r * 0.76, FUR, 1.0, feather=10, rot=ARM_ROT)
        elif layer == 2:
            ellipse(ax + 15, ay + 23, r * 0.92, r * 0.44, FUR_SHADE, 0.34, feather=15, rot=ARM_ROT)
        else:
            ellipse(ax - 17, ay - 21, r * 0.96, r * 0.5, FUR_LIGHT, 0.5, feather=15, rot=ARM_ROT)
# a faint ginger wash along the forearm echoes the crown patch
ellipse(868, 934, 66, 34, GINGER, 0.16, feather=20, rot=ARM_ROT)
ellipse(806, 900, 44, 24, GINGER, 0.12, feather=18, rot=ARM_ROT)
# fur streaming along the limb, pale on the lit upper edge, warmer below
for k in range(190):
    t = rng.random()
    u = 1 - t
    ax = u * u * arm_p0[0] + 2 * u * t * arm_p1[0] + t * t * arm_p2[0]
    ay = u * u * arm_p0[1] + 2 * u * t * arm_p1[1] + t * t * arm_p2[1]
    r = arm_radius(t)
    off = rng.uniform(-0.72, 0.72) * r
    fx = ax + 0.56 * off
    fy = ay - 0.83 * off
    ln = rng.uniform(12, 25)
    sway = rng.uniform(-4, 4)
    tone = fur_tone(FUR_LIGHT, 6) if off > 6 else fur_tone(FUR, 13)
    if off < -r * 0.4:
        tone = fur_tone(FUR_SHADE, 10)
    if rng.random() < 0.14:
        tone = fur_tone((240, 198, 140), 12)
    stroke(bez((fx, fy), (fx - 0.83 * ln * 0.5 + sway, fy - 0.56 * ln * 0.5),
               (fx - 0.83 * ln + sway * 1.6, fy - 0.56 * ln), 5),
           rng.uniform(1.9, 3.2), tone, rng.uniform(0.28, 0.55), taper=0.5)
# fuzz along both edges so the limb's silhouette stays furry, not cut
for k in range(44):
    t = rng.random()
    u = 1 - t
    ax = u * u * arm_p0[0] + 2 * u * t * arm_p1[0] + t * t * arm_p2[0]
    ay = u * u * arm_p0[1] + 2 * u * t * arm_p1[1] + t * t * arm_p2[1]
    side = 1 if rng.random() < 0.5 else -1
    r = arm_radius(t) * 0.8
    fx = ax + 0.56 * r * side
    fy = ay - 0.83 * r * side
    ln = rng.uniform(8, 16)
    stroke(bez((fx, fy), (fx + 0.56 * ln * 0.5 * side, fy - 0.83 * ln * 0.5 * side),
               (fx + 0.56 * ln * side, fy - 0.83 * ln * side), 5),
           rng.uniform(2.0, 3.2), fur_tone(FUR, 11), rng.uniform(0.35, 0.6), taper=0.55)
# a soft crease of shadow where the wrist disappears behind the paw
ellipse(756, 886, 44, 27, FUR_SHADE, 0.32, feather=12, rot=ARM_ROT)
ellipse(672, 852, 158, 128, FUR, 1.0, feather=6, rot=-0.18)
# toe bumps along the top of the paw so it reads as toes, not an egg
for tx, ty in [(586, 806), (640, 780), (698, 778), (748, 800)]:
    ellipse(tx, ty, 34, 30, FUR, 1.0, feather=5)
ellipse(656, 828, 138, 108, FUR_LIGHT, 0.7, feather=16, rot=-0.18)
# toe beans: four small pads over one big pad, soft pink
ellipse(672, 892, 52, 36, PINK, 0.95, feather=4, rot=-0.1)
ellipse(660, 882, 30, 20, (255, 196, 200), 0.8, feather=4)
for tx, ty, tr in [(596, 812, 21), (648, 788, 24), (702, 786, 24), (750, 806, 20)]:
    ellipse(tx, ty, tr, tr * 1.18, PINK, 0.95, feather=3, rot=-0.15)
    ellipse(tx - 4, ty - 6, tr * 0.5, tr * 0.5, (255, 208, 210), 0.75, feather=2)
# toe separations, soft shadows under each bean, and paw fur
for tx, ty in [(596, 812), (648, 788), (702, 786), (750, 806)]:
    stroke(bez((tx - 16, ty + 22), (tx, ty + 30), (tx + 16, ty + 22), 8), 5, FUR_SHADE, 0.5, taper=0.4)
for tx in (622, 676, 726):
    stroke(bez((tx, 812), (tx + 3, 832), (tx + 5, 850), 6), 3.2, FUR_SHADE, 0.65, taper=0.3)
ellipse(680, 940, 130, 44, FUR_SHADE, 0.35, feather=24, rot=-0.1)
for k in range(150):
    ang = rng.uniform(0, math.tau)
    rad = math.sqrt(rng.random())
    fx = 672 + math.cos(ang) * 150 * rad
    fy = 852 + math.sin(ang) * 120 * rad
    if fy > 852 and abs(fx - 672) < 70:
        continue
    if fy < 830 and 580 < fx < 770:
        continue
    ln = rng.uniform(9, 20)
    stroke(bez((fx, fy), (fx + rng.uniform(-5, 5), fy + ln * 0.5),
               (fx + rng.uniform(-8, 8), fy + ln), 5),
           rng.uniform(1.8, 3.0), fur_tone(FUR, 10), rng.uniform(0.25, 0.5), taper=0.5)

# ---------------------------------------------------------------- finishing touches

heart(150, 210, 20, PINK_DEEP, 0.5)
heart(884, 240, 16, PINK, 0.45)
heart(838, 150, 11, PINK_DEEP, 0.4)
sparkle(196, 320, 16, (255, 240, 200), 0.7)
sparkle(852, 380, 13, (255, 240, 200), 0.6)
sparkle(760, 96, 10, (255, 246, 216), 0.55)

# one last warm wash so the whole frame feels sunlit
glow(512, 300, 720, (255, 214, 150), 0.10)

# ---------------------------------------------------------------- downscale + png

small = bytearray(OUT * OUT * 3)
for y in range(OUT):
    for x in range(OUT):
        sr = sg = sb = 0
        for dy in range(SS):
            base = ((y * SS + dy) * W + x * SS) * 3
            for dx in range(SS):
                i = base + dx * 3
                sr += canvas[i]
                sg += canvas[i + 1]
                sb += canvas[i + 2]
        o = (y * OUT + x) * 3
        n = SS * SS
        small[o] = sr // n
        small[o + 1] = sg // n
        small[o + 2] = sb // n


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def filtered_rows():
    stride = OUT * 3
    prev = bytes(stride)
    out = bytearray()
    for y in range(OUT):
        row = bytes(small[y * stride:(y + 1) * stride])
        candidates = []
        candidates.append((0, row))
        sub = bytearray(stride)
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            sub[i] = (row[i] - left) & 0xFF
        candidates.append((1, bytes(sub)))
        up = bytes((row[i] - prev[i]) & 0xFF for i in range(stride))
        candidates.append((2, up))
        pae = bytearray(stride)
        for i in range(stride):
            a = row[i - 3] if i >= 3 else 0
            b = prev[i]
            c = prev[i - 3] if i >= 3 else 0
            pae[i] = (row[i] - paeth(a, b, c)) & 0xFF
        candidates.append((4, bytes(pae)))
        best = min(candidates, key=lambda kv: sum(v if v < 128 else 256 - v for v in kv[1]))
        out.append(best[0])
        out += best[1]
        prev = row
    return bytes(out)


def chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


png = bytearray(b"\x89PNG\r\n\x1a\n")
png += chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(filtered_rows(), 9))
png += chunk(b"IEND", b"")

with open("entry.png", "wb") as fh:
    fh.write(png)
print("entry.png", OUT, "x", OUT, len(png), "bytes")
