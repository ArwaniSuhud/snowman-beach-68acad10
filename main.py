#!/usr/bin/env python3
"""Snowman on his first beach job: a melting ice-cream seller.

Pure-stdlib procedural picture (1024x1024 PNG).  The scene is drawn at
twice the final size on an RGB buffer and box-downsampled, which gives
clean anti-aliased edges without any imaging library.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
SW, SH = W * S, H * S
buf = bytearray(SW * SH * 3)


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


# palette
INK = C('#173f52')
SKY_TOP, SKY_BOT = C('#35b6e8'), C('#c9f2f7')
SEA_TOP, SEA_BOT = C('#1493b8'), C('#37c8c0')
SAND_TOP, SAND_BOT = C('#ffe3a3'), C('#f7bd6b')
SNOW, SNOW_SH = C('#ffffff'), C('#cfeaf7')
CORAL, CORAL_D = C('#ff6b5e'), C('#e04a3f')
CREAM = C('#fff6e3')
MINT, MINT_D = C('#57c9a9'), C('#2f9e82')
TEAL = C('#147d8c')
PINK = C('#ff9ec4')
CHOC = C('#8a5638')
LEMON = C('#ffd94d')
BROWN = C('#7a4a2b')
ORANGE = C('#ff8c2e')


def put(x, y, col, alpha=1.0):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        if alpha >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = col
        elif alpha > 0.0:
            buf[i] = round(buf[i] * (1 - alpha) + col[0] * alpha)
            buf[i + 1] = round(buf[i + 1] * (1 - alpha) + col[1] * alpha)
            buf[i + 2] = round(buf[i + 2] * (1 - alpha) + col[2] * alpha)


def vgrad(y0, y1, top, bot):
    for yy in range(int(y0 * S), int(y1 * S)):
        t = (yy / S - y0) / max(1.0, (y1 - y0))
        col = mix(top, bot, min(1.0, max(0.0, t)))
        row = bytes(col) * SW
        buf[yy * SW * 3:(yy + 1) * SW * 3] = row


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    x0, x1 = int((cx - rx) * S), int((cx + rx) * S) + 1
    y0, y1 = int((cy - ry) * S), int((cy + ry) * S) + 1
    for yy in range(max(0, y0), min(SH, y1)):
        dy = (yy / S - cy) / ry
        if abs(dy) >= 1:
            continue
        half = rx * math.sqrt(1 - dy * dy)
        xa, xb = int((cx - half) * S), int((cx + half) * S)
        if alpha >= 1.0:
            row = bytes(col) * max(0, xb - xa)
            i = (yy * SW + max(0, xa)) * 3
            buf[i:i + len(row)] = row
        else:
            for xx in range(max(0, xa), min(SW, xb)):
                put(xx, yy, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def poly(points, col, alpha=1.0):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(max(0, int(min(ys))), min(SH, int(max(ys)) + 1)):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            xa, xb = int(nodes[i]), int(nodes[i + 1])
            if alpha >= 1.0:
                xa_c, xb_c = max(0, xa), min(SW, xb)
                if xb_c > xa_c:
                    row = bytes(col) * (xb_c - xa_c)
                    j = (yy * SW + xa_c) * 3
                    buf[j:j + len(row)] = row
            else:
                for xx in range(max(0, xa), min(SW, xb)):
                    put(xx, yy, col, alpha)


def line(x1, y1, x2, y2, w, col, alpha=1.0):
    r = w / 2
    xa, xb = int((min(x1, x2) - r - 1) * S), int((max(x1, x2) + r + 1) * S)
    ya, yb = int((min(y1, y2) - r - 1) * S), int((max(y1, y2) + r + 1) * S)
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for yy in range(max(0, ya), min(SH, yb)):
        py = yy / S
        for xx in range(max(0, xa), min(SW, xb)):
            px = xx / S
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length2))
            ddx, ddy = px - (x1 + t * dx), py - (y1 + t * dy)
            if ddx * ddx + ddy * ddy <= r * r:
                put(xx, yy, col, alpha)


def arc(cx, cy, r, a0, a1, w, col, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * r / 4))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col, alpha)
        prev = p


def rrect(x, y, w, h, r, col, alpha=1.0):
    poly([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
          (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col, alpha)


def outlined_ellipse(cx, cy, rx, ry, col, ow=6):
    ellipse(cx, cy, rx + ow, ry + ow, INK)
    ellipse(cx, cy, rx, ry, col)


def drip(x, y, length, w, col):
    """A melting drip: a tapering streak ending in a round drop."""
    poly([(x - w / 2, y), (x + w / 2, y), (x + w * 0.22, y + length),
          (x - w * 0.22, y + length)], col)
    circle(x, y + length, w * 0.42, col)


def star(cx, cy, r, col, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.48
        a = rot + i * math.pi / 5
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    poly(pts, col)


FONT = {
    'I': ["111", "010", "010", "010", "010", "010", "111"],
    'C': ["011", "100", "100", "100", "100", "100", "011"],
    'E': ["111", "100", "110", "100", "100", "100", "111"],
    'R': ["110", "101", "110", "101", "101", "101", "101"],
    'A': ["010", "101", "101", "111", "101", "101", "101"],
    'M': ["101", "111", "111", "101", "101", "101", "101"],
    ' ': ["000"] * 7,
}


def text(s, cx, cy, px, col):
    w = len(s) * 4 * px - px
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == '1':
                    rrect(x + c * px, cy - 3.5 * px + r * px, px * 0.92, px * 0.92, px * 0.25, col)
        x += 4 * px


def cone(cx, cy, scale, scoop, drip_col=None):
    """Ice-cream cone, scoop centred at (cx, cy)."""
    w = 34 * scale
    poly([(cx - w, cy + 18 * scale), (cx + w, cy + 18 * scale),
          (cx, cy + 105 * scale)], C('#e0a458'))
    poly([(cx - w, cy + 18 * scale), (cx + w, cy + 18 * scale),
          (cx, cy + 105 * scale)], C('#c9853e'), 0.0)
    for t in (-0.55, 0.0, 0.55):
        line(cx + t * w, cy + 24 * scale, cx + t * w * 0.25, cy + 78 * scale,
             3.5 * scale, C('#b97a35'), 0.75)
    line(cx - w * 0.8, cy + 42 * scale, cx + w * 0.8, cy + 42 * scale, 3.5 * scale, C('#b97a35'), 0.6)
    # scoop with a wavy melting rim
    circle(cx, cy, 42 * scale, scoop)
    for dx in (-30, -10, 12, 30):
        circle(cx + dx * scale, cy + 30 * scale, 13 * scale, scoop)
    circle(cx - 14 * scale, cy - 16 * scale, 11 * scale, C('#ffffff'), 0.45)
    if drip_col:
        drip(cx + 26 * scale, cy + 34 * scale, 44 * scale, 13 * scale, drip_col)
        drip(cx - 30 * scale, cy + 30 * scale, 26 * scale, 10 * scale, drip_col)


def cloud(cx, cy, scale, alpha=0.95):
    for dx, dy, r in ((-55, 8, 34), (-18, -12, 46), (28, -6, 40), (62, 10, 30)):
        circle(cx + dx * scale, cy + dy * scale, r * scale, C('#ffffff'), alpha)
    ellipse(cx, cy + 16 * scale, 92 * scale, 26 * scale, C('#ffffff'), alpha)


def draw():
    # ---- sky, sun, sea, sand -------------------------------------------
    vgrad(0, 560, SKY_TOP, SKY_BOT)
    # sun with rays, top right: the villain of the piece
    for i in range(12):
        a = i * math.pi / 6 + 0.25
        line(888 + 102 * math.cos(a), 128 + 102 * math.sin(a),
             888 + 148 * math.cos(a), 128 + 148 * math.sin(a), 13, C('#ffb62e'))
    circle(888, 128, 92, C('#ffb62e'))
    circle(888, 128, 78, C('#ffd94d'))
    circle(862, 112, 9, INK)
    circle(914, 112, 9, INK)
    arc(888, 128, 34, 0.25, math.pi - 0.25, 8, INK)          # sun grins
    circle(838, 140, 13, C('#ff9d5c'), 0.8)
    circle(938, 140, 13, C('#ff9d5c'), 0.8)

    cloud(150, 105, 0.95)
    cloud(660, 78, 0.7, 0.9)
    # seagulls
    for gx, gy, gs in ((300, 150, 1.0), (385, 105, 0.75), (105, 235, 0.8)):
        arc(gx - 20 * gs, gy, 20 * gs, math.pi * 1.05, math.pi * 1.95, 6, INK, 0.75)
        arc(gx + 20 * gs, gy, 20 * gs, math.pi * 1.05, math.pi * 1.95, 6, INK, 0.75)

    vgrad(438, 668, SEA_TOP, SEA_BOT)
    for i, (wy, off) in enumerate(((486, 0), (534, 80), (582, 30), (626, 100))):
        for x in range(-40 + off, 1060, 165):
            arc(x + 38, wy, 38, math.pi * 1.12, math.pi * 1.88, 5,
                C('#ffffff'), 0.32 if i % 2 else 0.5)
    for sx, sy in ((90, 505), (940, 500), (855, 575), (150, 600), (965, 625)):
        star(sx, sy, 13, C('#ffffff'), 0.4)
    # little sailboat on the horizon
    poly([(118, 452), (196, 452), (178, 476), (134, 476)], CORAL_D)
    line(157, 452, 157, 392, 6, BROWN)
    poly([(163, 396), (163, 446), (200, 446)], C('#ffffff'))
    poly([(151, 404), (151, 446), (124, 446)], LEMON)

    # sand with a curving shoreline
    shore = [(0, 668), (180, 642), (420, 664), (700, 640), (1024, 662),
              (1024, 1024), (0, 1024)]
    poly(shore, SAND_TOP)
    for yy in range(700, 1024, 4):                            # soft shading bands
        t = (yy - 668) / 356
        poly([(0, yy), (1024, yy), (1024, yy + 4), (0, yy + 4)],
             mix(SAND_TOP, SAND_BOT, t), 0.55)
    arc(512, 640, 560, 0.12, math.pi - 0.12, 10, C('#ffffff'), 0.0)
    for i in range(260):                                      # sand speckles
        x = (i * 173 + 41) % 1024
        y = 690 + (i * 97 + 13) % 320
        circle(x, y, 2.6, C('#e8a856'), 0.55)

    # surfboard stuck in the sand, right side
    poly([(862, 980), (838, 700), (866, 612), (902, 612), (928, 700), (918, 980)], TEAL)
    poly([(876, 980), (862, 700), (880, 630), (898, 630), (910, 700), (902, 980)], LEMON)
    poly([(888, 980), (882, 720), (890, 660), (900, 720), (894, 980)], CORAL)

    # ---- awning poles (behind the snowman) ------------------------------
    line(196, 252, 196, 760, 13, BROWN)
    line(756, 252, 756, 760, 13, BROWN)

    # ---- the snowman -----------------------------------------------------
    # twig arms first so the body overlaps their roots
    line(345, 585, 244, 500, 15, BROWN)                       # waving arm
    line(244, 500, 212, 452, 10, BROWN)
    line(244, 500, 254, 442, 10, BROWN)
    line(244, 500, 292, 466, 10, BROWN)
    line(598, 592, 728, 528, 15, BROWN)                       # arm holding a cone
    line(728, 528, 760, 492, 10, BROWN)
    line(728, 528, 700, 486, 10, BROWN)

    outlined_ellipse(472, 798, 188, 152, SNOW)                # base
    ellipse(540, 830, 120, 105, SNOW_SH, 0.55)
    outlined_ellipse(472, 612, 152, 148, SNOW)                # torso
    ellipse(535, 650, 95, 105, SNOW_SH, 0.5)
    outlined_ellipse(472, 412, 120, 116, SNOW)                # head
    ellipse(528, 448, 62, 72, SNOW_SH, 0.28)

    # melting drips running down head and torso
    drip(366, 462, 52, 18, C('#dff3fd'))
    drip(580, 446, 70, 20, C('#dff3fd'))
    drip(352, 640, 74, 20, C('#dff3fd'))
    drip(600, 628, 58, 18, C('#dff3fd'))
    drip(430, 516, 40, 15, C('#dff3fd'))

    # apron + bow tie: dressed for work
    line(428, 552, 446, 516, 10, MINT_D)                      # apron straps
    line(516, 552, 498, 516, 10, MINT_D)
    poly([(416, 552), (528, 552), (576, 738), (368, 738)], CREAM)
    line(416, 552, 368, 738, 6, MINT_D)
    line(528, 552, 576, 738, 6, MINT_D)
    line(368, 738, 576, 738, 6, MINT_D)
    line(416, 552, 528, 552, 6, MINT_D)
    rrect(432, 618, 80, 56, 10, MINT)                         # pocket
    line(432, 618, 512, 618, 6, MINT_D)
    circle(472, 584, 21, LEMON)                               # first-day star badge
    star(472, 584, 14, CORAL_D)
    poly([(472, 528), (424, 506), (424, 550)], CORAL)         # bow tie
    poly([(472, 528), (520, 506), (520, 550)], CORAL)
    circle(472, 528, 13, CORAL_D)

    # face: brave grin, worried brows, drooping carrot
    circle(428, 402, 13, INK)
    circle(516, 402, 13, INK)
    circle(433, 397, 4.5, C('#ffffff'))
    circle(521, 397, 4.5, C('#ffffff'))
    line(404, 366, 448, 356, 9, INK)                          # brows up in the middle
    line(540, 366, 496, 356, 9, INK)
    poly([(466, 420), (580, 450), (468, 452)], ORANGE)        # carrot, wilting down
    line(512, 431, 510, 446, 5, C('#d96a12'))
    line(548, 440, 546, 450, 5, C('#d96a12'))
    arc(458, 452, 42, 0.35, math.pi - 0.75, 9, INK)           # determined smile
    circle(396, 452, 20, PINK, 0.75)                          # flushed cheeks
    circle(540, 468, 18, PINK, 0.7)

    # paper soda-jerk hat, tilting as it softens
    poly([(392, 330), (402, 252), (540, 238), (556, 322)], C('#ffffff'))
    poly([(392, 330), (556, 322), (554, 292), (394, 300)], CORAL)
    line(402, 252, 540, 238, 7, SNOW_SH)
    drip(548, 318, 34, 13, C('#dff3fd'))

    # sweat drops flying off
    for dx, dy, s in ((-148, -52, 1.0), (-128, 28, 0.8), (142, -70, 0.9),
                      (158, 8, 0.75), (-96, -118, 0.7), (104, -126, 0.8)):
        x, y = 472 + dx, 412 + dy
        poly([(x, y - 20 * s), (x + 12 * s, y + 8 * s), (x - 12 * s, y + 8 * s)], C('#4fc3f7'))
        circle(x, y + 8 * s, 12 * s, C('#4fc3f7'))
        circle(x - 4 * s, y + 4 * s, 4 * s, C('#ffffff'), 0.8)

    for hx in (322, 628):                                     # heat shimmer
        pts = [(hx + 10 * math.sin(i * 1.4), 352 - i * 13) for i in range(6)]
        for a, b in zip(pts, pts[1:]):
            line(a[0], a[1], b[0], b[1], 6, C('#ff9d5c'), 0.85)

    # the cone he is proudly serving, already melting
    cone(762, 452, 1.05, PINK, C('#ff7eb0'))

    # ---- striped awning over the cart ------------------------------------
    awn_top, awn_bot = 152, 244
    x_left, x_right, stripes = 140, 812, 12
    sw = (x_right - x_left) / stripes
    for i in range(stripes):
        col = CORAL if i % 2 == 0 else CREAM
        xa, xb = x_left + i * sw, x_left + (i + 1) * sw
        inset = 26 * (i / stripes)
        inset_b = 26 * ((i + 1) / stripes)
        poly([(xa + inset, awn_top), (xb + inset_b, awn_top),
              (xb, awn_bot), (xa, awn_bot)], col)
        circle((xa + xb) / 2, awn_bot, sw / 2, col)           # scalloped hem
    line(x_left + 2, awn_bot, x_right - 2, awn_bot, 5, CORAL_D, 0.35)
    ellipse(476, awn_top - 4, 330, 16, C('#ffffff'), 0.35)    # sunny highlight

    # ---- ice-cream cart ----------------------------------------------------
    ellipse(476, 958, 330, 42, C('#d98e3f'), 0.55)            # ground shadow
    # melt puddle spreading from under the cart
    ellipse(472, 952, 300, 40, C('#a8ddf2'))
    ellipse(300, 968, 120, 26, C('#a8ddf2'))
    ellipse(660, 966, 130, 24, C('#a8ddf2'))
    ellipse(472, 944, 210, 26, C('#cdeffb'))

    rrect(212, 716, 528, 212, 26, INK)                        # cart outline
    rrect(220, 724, 512, 196, 22, MINT)
    rrect(220, 724, 512, 52, 22, CREAM)                       # counter band
    poly([(220, 758), (732, 758), (732, 776), (220, 776)], MINT_D)
    for i in range(6):                                        # panel stripes
        x = 252 + i * 82
        line(x, 792, x, 900, 7, MINT_D, 0.55)
    # sign
    rrect(322, 792, 308, 104, 18, INK)
    rrect(330, 800, 292, 88, 14, CREAM)
    text("ICE CREAM", 476, 844, 8.2, TEAL)
    # tubs of scoops on the counter
    for tx, col in ((286, PINK), (372, C('#fff3d6')), (458, C('#9be15d'))):
        circle(tx, 700, 40, col)
        circle(tx - 24, 716, 20, col)
        circle(tx + 24, 716, 20, col)
        circle(tx - 13, 684, 10, C('#ffffff'), 0.5)
        poly([(tx - 44, 724), (tx + 44, 724), (tx + 34, 758), (tx - 34, 758)], C('#bfe6f2'))
        line(tx - 44, 724, tx + 44, 724, 6, TEAL)
    drip(300, 736, 40, 12, C('#ff7eb0'))
    # cone rack on the right of the counter
    for i, col in enumerate((CHOC, LEMON, PINK)):
        cone(578 + i * 62, 676, 0.62, col)
    # wheels and legs
    for wx in (300, 652):
        circle(wx, 938, 46, INK)
        circle(wx, 938, 34, C('#5b4632'))
        circle(wx, 938, 13, CREAM)
        for a in (0.4, 1.9, 3.5, 5.0):
            line(wx, 938, wx + 30 * math.cos(a), 938 + 30 * math.sin(a), 7, CREAM)
    line(476, 920, 476, 962, 12, BROWN)

    # ice cubes he keeps around his feet, melting too
    for ix, iy, s in ((150, 946, 30), (196, 962, 22), (792, 950, 28), (838, 966, 20)):
        rrect(ix - s / 2, iy - s / 2, s, s, 7, C('#cdeffb'))
        line(ix - s / 2 + 5, iy - s / 2 + 5, ix + s / 4, iy - s / 2 + 5, 5, C('#ffffff'))

    # beach ball + bucket and starfish, bottom corners
    circle(104, 918, 58, CORAL)
    ellipse(104, 918, 30, 58, C('#ffffff'))
    ellipse(104, 918, 13, 58, TEAL)
    circle(104, 862, 11, LEMON)
    poly([(902, 896), (972, 896), (960, 968), (914, 968)], CORAL)
    line(902, 896, 972, 896, 10, CORAL_D)
    arc(937, 896, 34, math.pi, math.pi * 2, 7, BROWN)
    star(872, 986, 30, ORANGE, 0.3)
    circle(872, 986, 6, C('#d96a12'))
    # shells
    for sx, sy in ((238, 992), (716, 994), (120, 700)):
        ellipse(sx, sy, 20, 13, C('#ffd9e8'))
        arc(sx, sy + 6, 15, math.pi * 1.1, math.pi * 1.9, 4, C('#e58bb1'))


def downsample_and_encode():
    raw = bytearray()
    for y in range(H):
        raw.append(1)                                         # Sub filter
        prev = (0, 0, 0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(S):
                base = ((y * S + dy) * SW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    acc[0] += buf[i]
                    acc[1] += buf[i + 1]
                    acc[2] += buf[i + 2]
            px = tuple(a // (S * S) for a in acc)
            raw += bytes(((px[0] - prev[0]) & 255,
                          (px[1] - prev[1]) & 255,
                          (px[2] - prev[2]) & 255))
            prev = px

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    ihdr = struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
            chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))


def main():
    draw()
    png = downsample_and_encode()
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, 'entry.png')
    with open(path, 'wb') as f:                               # direct write, no rename
        f.write(png)
    os.chmod(path, 0o644)
    print(path, len(png), 'bytes')


if __name__ == '__main__':
    main()
