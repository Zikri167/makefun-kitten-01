#!/usr/bin/env python3
# Generator entry "kitten in a basket with a yarn ball".
# Pure stdlib: renders at 2x supersample, box-downscales, writes PNG by hand.
import math, struct, zlib, binascii, os

SS = 2
S = 1024 * SS
buf = bytearray(S * S * 3)

def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)

def fill_row(y, x0, x1, c):
    if y < 0 or y >= S:
        return
    x0 = clamp(x0, 0, S); x1 = clamp(x1, 0, S)
    if x1 <= x0:
        return
    a = (y * S + x0) * 3
    buf[a:a + (x1 - x0) * 3] = bytes(c) * (x1 - x0)

def blend_px(x, y, c, alpha):
    if x < 0 or x >= S or y < 0 or y >= S:
        return
    i = (y * S + x) * 3
    ia = 1.0 - alpha
    buf[i]     = int(buf[i]     * ia + c[0] * alpha)
    buf[i + 1] = int(buf[i + 1] * ia + c[1] * alpha)
    buf[i + 2] = int(buf[i + 2] * ia + c[2] * alpha)

def sc(v):
    return v * SS

def fill_ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = sc(cx), sc(cy), sc(rx), sc(ry)
    y0 = int(cy - ry); y1 = int(cy + ry) + 1
    for y in range(y0, y1):
        dy = (y + 0.5 - cy) / ry
        if dy <= -1.0 or dy >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        fill_row(y, int(cx - dx), int(cx + dx) + 1, c)

def blend_ellipse(cx, cy, rx, ry, c, alpha):
    cx, cy, rx, ry = sc(cx), sc(cy), sc(rx), sc(ry)
    x0 = int(cx - rx); x1 = int(cx + rx) + 1
    y0 = int(cy - ry); y1 = int(cy + ry) + 1
    for y in range(y0, y1):
        dy = (y + 0.5 - cy) / ry
        if dy <= -1.0 or dy >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        xa = int(cx - dx); xb = int(cx + dx) + 1
        for x in range(xa, xb):
            blend_px(x, y, c, alpha)

def fill_circle(cx, cy, r, c):
    fill_ellipse(cx, cy, r, r, c)

def fill_polygon(points, c):
    pts = [(sc(x), sc(y)) for (x, y) in points]
    ys = [p[1] for p in pts]
    y0 = int(min(ys)); y1 = int(max(ys)) + 1
    n = len(pts)
    for y in range(y0, y1):
        yy = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yy < yy2) or (yy2 <= yy < yy1):
                t = (yy - yy1) / (yy2 - yy1)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            fill_row(y, int(xs[k]), int(xs[k + 1]) + 1, c)

def thick_line(x0, y0, x1, y1, r, c):
    x0, y0, x1, y1, r = sc(x0), sc(y0), sc(x1), sc(y1), sc(r)
    xa = int(min(x0, x1) - r - 1); xb = int(max(x0, x1) + r + 2)
    ya = int(min(y0, y1) - r - 1); yb = int(max(y0, y1) + r + 2)
    dx = x1 - x0; dy = y1 - y0
    L2 = dx * dx + dy * dy
    r2 = r * r
    for y in range(ya, yb):
        py = y + 0.5
        for x in range(xa, xb):
            px = x + 0.5
            if L2 == 0:
                t = 0.0
            else:
                t = ((px - x0) * dx + (py - y0) * dy) / L2
                t = clamp(t, 0.0, 1.0)
            qx = x0 + t * dx - px
            qy = y0 + t * dy - py
            if qx * qx + qy * qy <= r2:
                i = (y * S + x) * 3
                if 0 <= x < S and 0 <= y < S:
                    buf[i] = c[0]; buf[i + 1] = c[1]; buf[i + 2] = c[2]

def stroke_arc(cx, cy, rx, ry, width, a0, a1, c):
    # angles in radians, screen coords (y down): 0 = right, pi/2 = bottom
    cx, cy, rx, ry, width = sc(cx), sc(cy), sc(rx), sc(ry), sc(width)
    xa = int(cx - rx - width); xb = int(cx + rx + width + 1)
    ya = int(cy - ry - width); yb = int(cy + ry + width + 1)
    avg = (rx + ry) * 0.5
    for y in range(ya, yb):
        dy = (y + 0.5 - cy) / ry
        for x in range(xa, xb):
            dx = (x + 0.5 - cx) / rx
            rn = math.sqrt(dx * dx + dy * dy)
            if abs(rn - 1.0) * avg > width * 0.5:
                continue
            ang = math.atan2(dy, dx)
            # normalize angle into [a0, a0+2pi) comparison space
            a = ang
            while a < a0:
                a += 2 * math.pi
            while a >= a0 + 2 * math.pi:
                a -= 2 * math.pi
            if a0 <= a <= a1:
                if 0 <= x < S and 0 <= y < S:
                    i = (y * S + x) * 3
                    buf[i] = c[0]; buf[i + 1] = c[1]; buf[i + 2] = c[2]

def bezier(p0, p1, p2, r, c, steps=140):
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
        y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        fill_circle(x, y, r, c)

# ---------------- palette ----------------
FUR      = (247, 169, 92)
FUR_LT   = (250, 184, 112)
FUR_DK   = (217, 123, 47)
OUTLINE  = (138, 75, 31)
CREAM    = (255, 241, 221)
EAR_IN   = (250, 183, 165)
EAR_IN2  = (244, 150, 140)
NOSE     = (232, 106, 122)
DARK     = (43, 26, 18)
YARN     = (221, 90, 74)
YARN_DK  = (183, 58, 46)
YARN_LT  = (240, 138, 122)

# ---------------- background ----------------
top = (250, 236, 214); bot = (237, 202, 160)
for y in range(S):
    t = y / S
    c = (int(top[0] + (bot[0] - top[0]) * t),
         int(top[1] + (bot[1] - top[1]) * t),
         int(top[2] + (bot[2] - top[2]) * t))
    fill_row(y, 0, S, c)
blend_ellipse(512, 420, 440, 390, (255, 247, 232), 0.27)
blend_ellipse(512, 938, 365, 46, (120, 80, 50), 0.22)
blend_ellipse(865, 958, 125, 26, (120, 80, 50), 0.22)

# ---------------- basket back rim + blanket ----------------
fill_ellipse(512, 658, 332, 68, (122, 74, 38))
fill_ellipse(512, 654, 305, 54, (84, 50, 26))
fill_ellipse(512, 668, 292, 46, (246, 222, 192))

# ---------------- ears (behind head so bases merge into the skull) ----------------
# ear tips are short flat edges, so the tip reads rounded without a knob
fill_polygon([(272, 312), (314, 142), (342, 136), (486, 222)], OUTLINE)
fill_polygon([(280, 304), (320, 150), (340, 145), (478, 218)], FUR)
fill_polygon([(752, 312), (710, 142), (682, 136), (538, 222)], OUTLINE)
fill_polygon([(744, 304), (704, 150), (684, 145), (546, 218)], FUR)

# ---------------- shoulders / chest ----------------
fill_ellipse(512, 665, 238, 128, OUTLINE)
fill_ellipse(512, 662, 230, 120, FUR)
fill_ellipse(512, 678, 150, 92, CREAM)

# ---------------- head ----------------
fill_ellipse(512, 455, 283, 253, OUTLINE)
fill_ellipse(512, 455, 275, 245, FUR)
# inner ears, drawn over the head edge so they read as part of the ear
fill_polygon([(322, 266), (346, 178), (434, 226)], EAR_IN)
fill_polygon([(338, 248), (356, 200), (414, 228)], EAR_IN2)
fill_polygon([(702, 266), (678, 178), (590, 226)], EAR_IN)
fill_polygon([(686, 248), (668, 200), (610, 228)], EAR_IN2)
# forehead tuft
fill_polygon([(490, 230), (512, 192), (535, 230)], FUR)

# muzzle + blush
fill_ellipse(512, 578, 148, 88, CREAM)
blend_ellipse(338, 582, 54, 31, (244, 140, 140), 0.35)
blend_ellipse(686, 582, 54, 31, (244, 140, 140), 0.35)

# tabby stripes
thick_line(512, 252, 512, 302, 9, FUR_DK)
thick_line(464, 262, 476, 308, 8, FUR_DK)
thick_line(560, 262, 548, 308, 8, FUR_DK)
thick_line(298, 518, 346, 530, 6, FUR_DK)
thick_line(726, 518, 678, 530, 6, FUR_DK)

# pleading brows
stroke_arc(405, 412, 56, 30, 7, math.pi * 1.08, math.pi * 1.92, (190, 110, 55))
stroke_arc(619, 412, 56, 30, 7, math.pi * 1.08, math.pi * 1.92, (190, 110, 55))

# ---------------- eyes: big, glossy, strong catchlights ----------------
for ex in (405, 619):
    fill_ellipse(ex, 475, 67, 85, DARK)
    fill_ellipse(ex, 478, 58, 76, (122, 72, 32))
    blend_ellipse(ex, 512, 44, 34, (205, 135, 62), 0.55)
    fill_ellipse(ex, 480, 31, 53, (20, 10, 6))
    stroke_arc(ex, 475, 67, 85, 11, math.pi * 1.04, math.pi * 1.96, DARK)
    fill_circle(ex - 19, 444, 19, (255, 255, 255))
    fill_circle(ex + 20, 502, 8, (255, 255, 255))
    fill_circle(ex + 26, 452, 5, (255, 255, 255))

# ---------------- nose + mouth ----------------
fill_ellipse(512, 548, 23, 12, NOSE)
fill_polygon([(491, 548), (533, 548), (512, 572)], NOSE)
blend_ellipse(503, 545, 7, 4, (255, 255, 255), 0.8)
thick_line(512, 569, 512, 580, 3, (160, 70, 80))
stroke_arc(496, 580, 17, 13, 5, 0.15, math.pi - 0.15, (160, 70, 80))
stroke_arc(528, 580, 17, 13, 5, 0.15, math.pi - 0.15, (160, 70, 80))

# whiskers
for (a, b) in [((362, 552), (282, 538)), ((362, 572), (284, 574)), ((368, 590), (300, 610))]:
    thick_line(a[0], a[1], b[0], b[1], 3, (190, 155, 125))
for (a, b) in [((662, 552), (742, 538)), ((662, 572), (740, 574)), ((656, 590), (724, 610))]:
    thick_line(a[0], a[1], b[0], b[1], 3, (190, 155, 125))

# ---------------- basket front: woven texture, per-pixel ----------------
def basket_inside(x, y):
    # x,y in 1024-space floats; trapezoid with rounded bottom corners
    if y < 652 or y > 928:
        return False
    t = (y - 652) / 276.0
    lx = 182 + (254 - 182) * t
    rx = 842 - (842 - 770) * t
    if y > 884:
        # round the bottom: shrink toward center with an ellipse-ish falloff
        k = (y - 884) / 44.0
        shrink = 70 * (1 - math.sqrt(max(0.0, 1 - k * k)))
        lx += shrink; rx -= shrink
    return lx <= x <= rx

bx0, bx1 = int(sc(170)), int(sc(855))
by0, by1 = int(sc(650)), int(sc(930))
for yy in range(by0, by1):
    yv = yy / SS
    for xx in range(bx0, bx1):
        xv = xx / SS
        if not basket_inside(xv, yv):
            continue
        row = int((yv - 652) // 46)
        base = (181, 118, 58) if row % 2 == 0 else (165, 101, 47)
        off = 36 if row % 2 else 0
        seg = int((xv + off) // 72) % 2
        f = 1.07 if seg else 0.93
        if (yv - 652) % 46 < 5:
            f *= 0.72
        if (xv + off) % 72 < 4:
            f *= 0.82
        # gentle vertical shading: darker toward the bottom
        f *= 1.0 - 0.16 * ((yv - 652) / 276.0)
        i = (yy * S + xx) * 3
        buf[i]     = clamp(int(base[0] * f), 0, 255)
        buf[i + 1] = clamp(int(base[1] * f), 0, 255)
        buf[i + 2] = clamp(int(base[2] * f), 0, 255)
# basket outline: redraw silhouette edge by stroking the trapezoid sides
thick_line(182, 654, 250, 900, 5, (110, 66, 32))
thick_line(842, 654, 774, 900, 5, (110, 66, 32))

# cream chest bib curving over the basket top, tucked behind the front rim
fill_ellipse(512, 664, 118, 42, CREAM)

# front rim: thick wicker band on the lower half of the rim ellipse,
# ends tucked in so they do not stick out past the basket sides
stroke_arc(512, 658, 330, 70, 40, 0.22, math.pi - 0.22, (122, 74, 38))
stroke_arc(512, 658, 330, 70, 30, 0.22, math.pi - 0.22, (201, 138, 75))
for k in range(11):
    a = 0.48 + k * 0.22
    x1 = 512 + 316 * math.cos(a); y1 = 658 + 58 * math.sin(a)
    x2 = 512 + 342 * math.cos(a); y2 = 658 + 81 * math.sin(a)
    thick_line(x1, y1, x2, y2, 3, (160, 100, 50))

# ---------------- yarn: loose strand on the ground, then the ball ----------------
bezier((788, 922), (706, 956), (618, 928), 10, (140, 40, 32))
bezier((788, 922), (706, 956), (618, 928), 7, YARN)

# yarn ball with wrap bands, per-pixel
bcx, bcy, br = 872.0, 862.0, 100.0
x0 = int(sc(bcx - br - 2)); x1 = int(sc(bcx + br + 3))
y0 = int(sc(bcy - br - 2)); y1 = int(sc(bcy + br + 3))
for yy in range(y0, y1):
    yv = yy / SS
    for xx in range(x0, x1):
        xv = xx / SS
        dx = xv - bcx; dy = yv - bcy
        d = math.sqrt(dx * dx + dy * dy)
        if d > br:
            continue
        u = xv * 0.80 + yv * 0.60
        v = xv * -0.52 + yv * 0.86
        c = YARN
        shade = 1.0
        if u % 34 < 7:
            c = YARN_DK
        elif v % 46 < 6:
            shade = 0.93
        # soft top-left highlight
        hd = math.sqrt((xv - (bcx - 34)) ** 2 + (yv - (bcy - 38)) ** 2)
        f = shade * (1.0 + 0.18 * max(0.0, 1 - hd / 95.0))
        if d > br - 6:
            f *= 0.78
        i = (yy * S + xx) * 3
        buf[i]     = clamp(int(c[0] * f), 0, 255)
        buf[i + 1] = clamp(int(c[1] * f), 0, 255)
        buf[i + 2] = clamp(int(c[2] * f), 0, 255)

# curved wrap lines over the ball so it reads as wound yarn, not a grid
stroke_arc(872, 862, 88, 50, 7, 0.1, math.pi - 0.1, YARN_DK)
stroke_arc(872, 862, 70, 38, 6, math.pi + 0.2, 2 * math.pi - 0.2, YARN_DK)
stroke_arc(872, 862, 50, 86, 7, -1.2, 1.2, YARN_DK)

# ---------------- reaching arm toward the yarn ball ----------------
# two segments with a soft elbow bend, base tucked behind the rim
blend_ellipse(718, 798, 78, 18, (90, 50, 20), 0.15)
thick_line(652, 674, 716, 722, 53, OUTLINE)
thick_line(652, 674, 716, 722, 46, FUR)
thick_line(716, 722, 752, 768, 51, OUTLINE)
thick_line(716, 722, 752, 768, 44, FUR)
stroke_arc(512, 658, 330, 70, 40, 0.95, 1.35, (122, 74, 38))
stroke_arc(512, 658, 330, 70, 30, 0.95, 1.35, (201, 138, 75))

# yarn strand from the ball up over the rim into the basket,
# drawn across the arm so the play story stays readable
bezier((848, 776), (755, 752), (706, 670), 10, (140, 40, 32))
bezier((848, 776), (755, 752), (706, 670), 7, YARN)
bezier((706, 670), (672, 652), (640, 668), 8, (140, 40, 32))
bezier((706, 670), (672, 652), (640, 668), 5, YARN)

# paw resting on the yarn ball
fill_ellipse(762, 784, 61, 51, OUTLINE)
fill_ellipse(762, 784, 54, 44, FUR_LT)
thick_line(804, 762, 820, 768, 4, (160, 90, 40))
thick_line(810, 784, 826, 786, 4, (160, 90, 40))
thick_line(804, 804, 818, 802, 4, (160, 90, 40))

# ---------------- draped paw hanging over the rim ----------------
# forearm emerges from behind the rim; the paw itself hangs in front of it
thick_line(368, 650, 340, 690, 53, OUTLINE)
thick_line(368, 650, 340, 690, 46, FUR)
stroke_arc(512, 658, 330, 70, 40, 1.90, 2.42, (122, 74, 38))
stroke_arc(512, 658, 330, 70, 30, 1.90, 2.42, (201, 138, 75))
blend_ellipse(330, 798, 58, 14, (90, 50, 20), 0.18)
fill_ellipse(330, 718, 59, 67, OUTLINE)
fill_ellipse(330, 718, 52, 60, FUR_LT)
for tx in (306, 330, 354):
    fill_circle(tx, 772, 17, OUTLINE)
    fill_circle(tx, 772, 14, FUR_LT)
blend_ellipse(330, 724, 17, 13, (244, 150, 150), 0.9)
for (bx, by) in [(312, 703), (330, 697), (348, 703)]:
    blend_ellipse(bx, by, 7, 6, (244, 150, 150), 0.9)
for tx in (318, 342):
    thick_line(tx, 758, tx, 776, 4, (160, 90, 40))

# ---------------- downscale 2x2 -> 1024 ----------------
out = bytearray(1024 * 1024 * 3)
src = buf
for oy in range(1024):
    r0 = (oy * 2) * S * 3
    r1 = (oy * 2 + 1) * S * 3
    orow = oy * 1024 * 3
    for ox in range(1024):
        i0 = r0 + ox * 6
        i1 = r1 + ox * 6
        o = orow + ox * 3
        out[o]     = (src[i0]     + src[i0 + 3] + src[i1]     + src[i1 + 3]) >> 2
        out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
        out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2

# ---------------- write PNG ----------------
def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF)

raw = bytearray()
for y in range(1024):
    raw.append(0)
    raw.extend(out[y * 3072:(y + 1) * 3072])
png = b"\x89PNG\r\n\x1a\n"
png += chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
png += chunk(b"IEND", b"")

here = os.path.dirname(os.path.abspath(__file__))
path = os.path.join(here, "entry.png")
with open(path, "wb") as f:
    f.write(png)
print(path, len(png))
