#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Draws one 1024x1024 storybook picture with only the standard library:
a tiny owl in a cafe apron, one eye half-shut, standing on a stack of
books to reach a huge ceramic mug, pouring steamed milk that has landed
as one hilariously crooked heart. Rendered at 2x and box-downsampled
for clean edges, then written as a PNG to the output directory.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS

INK = (74, 44, 32)
CREAM = (255, 243, 222)
PAPER = (250, 226, 190)


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(W - 1, int(round(x1)))
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 1.0:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            inv = 1.0 - alpha
            r, g, b = color
            buf = self.px
            for i in range(base, base + n * 3, 3):
                buf[i] = int(buf[i] * inv + r * alpha)
                buf[i + 1] = int(buf[i + 1] * inv + g * alpha)
                buf[i + 2] = int(buf[i + 2] * inv + b * alpha)

    def rect(self, x, y, w, h, color, alpha=1.0):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS - 1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        y0 = int((cy - ry) * SS)
        y1 = int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(yy, (cx - dx) * SS, (cx + dx) * SS, color, alpha)

    def disc(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        scaled = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in scaled]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(scaled)):
                x1, y1 = scaled[i]
                x2, y2 = scaled[(i + 1) % len(scaled)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], color, alpha)

    def blob(self, cx, cy, rx, ry, rot, color, alpha=1.0):
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(48):
            a = 2.0 * math.pi * i / 48
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.polygon(pts, color, alpha)

    def stroke(self, pts, width, color, alpha=1.0):
        r = width / 2.0
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / (r * 0.55)))
            for s in range(steps + 1):
                t = s / steps
                self.disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color, alpha)

    def curve(self, p0, p1, p2, p3, width, color, alpha=1.0, taper=1.0):
        pts = []
        for i in range(49):
            t = i / 48
            u = 1.0 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        if taper == 1.0:
            self.stroke(pts, width, color, alpha)
        else:
            for i in range(len(pts) - 1):
                w = width * (1.0 + (taper - 1.0) * i / (len(pts) - 1))
                self.stroke([pts[i], pts[i + 1]], w, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        pts = []
        steps = max(8, int(abs(a1 - a0) * 40))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.stroke(pts, width, color, alpha)

    def outlined_ellipse(self, cx, cy, rx, ry, color, line=5.0):
        self.ellipse(cx, cy, rx + line, ry + line, INK)
        self.ellipse(cx, cy, rx, ry, color)

    def outlined_polygon(self, pts, color, line=5.0):
        self.polygon(pts, color)
        self.stroke(pts + [pts[0]], line, INK)


GLYPHS = {
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    " ": ("00000",) * 7,
}


def draw_text(cv, text, x, y, cell, color):
    cx = x
    for ch in text:
        glyph = GLYPHS[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    cv.rect(cx + col * cell, y + row * cell, cell * 0.92, cell * 0.92, color)
        cx += cell * 6
    return cx - x


def heart_points(cx, cy, scale, rot, squash=1.0, lopsided=0.0):
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(72):
        t = 2.0 * math.pi * i / 72
        hx = 16.0 * math.sin(t) ** 3
        hy = 13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t)
        if hx < 0:
            hx *= 1.0 + lopsided
        else:
            hx *= 1.0 - lopsided * 0.75
            hy -= lopsided * 6.0
        hx *= scale
        hy *= -scale * squash
        pts.append((cx + hx * cr - hy * sr, cy + hx * sr + hy * cr))
    return pts


def draw_room(cv):
    top = (252, 231, 199)
    bottom = (244, 196, 152)
    for yy in range(H):
        cv.span(yy, 0, W - 1, mix(top, bottom, yy / H))
    # arched dawn window, left
    cv.polygon([(64, 560), (64, 240), (110, 130), (200, 78), (300, 78),
                (390, 130), (436, 240), (436, 560)], (122, 78, 52))
    cv.polygon([(84, 544), (84, 248), (124, 150), (204, 100), (296, 100),
                (376, 150), (416, 248), (416, 544)], (255, 183, 140))
    cv.ellipse(250, 300, 150, 190, (255, 205, 150), 0.55)
    cv.disc(250, 330, 62, (255, 224, 150))
    cv.disc(250, 330, 50, (255, 238, 180))
    cv.polygon([(84, 544), (84, 470), (180, 420), (280, 462), (416, 430),
                (416, 544)], (196, 116, 96))
    cv.polygon([(84, 544), (84, 505), (220, 462), (416, 500), (416, 544)],
               (150, 92, 84))
    for bx, by, s in ((150, 190, 16), (205, 160, 12), (330, 205, 14)):
        cv.arc(bx - s, by, s, s * 0.55, math.pi * 1.15, math.pi * 1.95, 4, INK)
        cv.arc(bx + s, by, s, s * 0.55, math.pi * 1.05, math.pi * 1.85, 4, INK)
    cv.rect(242, 96, 14, 448, (122, 78, 52))
    cv.rect(84, 316, 332, 13, (122, 78, 52))
    cv.rect(52, 548, 396, 24, (146, 94, 60))
    cv.rect(52, 548, 396, 7, (176, 120, 76))
    # tiny plant on the sill
    cv.polygon([(368, 548), (376, 508), (420, 508), (428, 548)], (198, 96, 74))
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        tip = (398 + 46 * math.sin(ang), 470 - 34 * math.cos(ang))
        cv.stroke([(398, 512), ((398 + tip[0]) / 2, 492), tip], 7, (92, 138, 92))
        cv.blob(tip[0], tip[1], 15, 8, ang, (110, 158, 104))
    # chalkboard, right: the whole story in four words
    cv.rect(688, 66, 282, 224, (122, 78, 52))
    cv.rect(702, 80, 254, 196, (52, 84, 82))
    chalk = (240, 244, 228)
    draw_text(cv, "MY FIRST", 726, 104, 4.6, chalk)
    draw_text(cv, "LATTE!", 752, 152, 5.6, (255, 214, 150))
    cv.polygon(heart_points(829, 238, 1.55, 0.42, 0.9, 0.38), chalk)
    for i, wlen in enumerate((64, 44, 56)):
        cv.rect(726, 222 + i * 18, wlen, 5, chalk)
        cv.rect(902, 222 + i * 18, 34, 5, chalk)
    # hanging lamp with a warm pool of light
    cv.disc(585, 210, 210, (255, 214, 140), 0.20)
    cv.disc(585, 210, 130, (255, 220, 155), 0.20)
    cv.stroke([(585, 0), (585, 118)], 6, INK)
    cv.polygon([(520, 196), (556, 116), (614, 116), (650, 196)], (214, 102, 80))
    cv.polygon([(520, 196), (650, 196), (638, 214), (532, 214)], (176, 76, 62))
    cv.disc(585, 216, 17, (255, 232, 170))
    # string lights across the top corners
    rng = random.Random(7)
    for x0, x1, sag in ((0, 470, 54), (560, 1024, 60)):
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((x0 + (x1 - x0) * t, 14 + sag * 4 * t * (1 - t)))
        cv.stroke(pts, 3, (120, 84, 58))
        for i in range(1, 10):
            t = i / 10
            bx = x0 + (x1 - x0) * t
            by = 14 + sag * 4 * t * (1 - t)
            warm = [(255, 196, 110), (255, 160, 130), (255, 222, 150)][i % 3]
            cv.disc(bx, by + 13, 15, warm, 0.35)
            cv.disc(bx, by + 13, 7, warm)
    # counter
    cv.rect(0, 786, 1024, 238, (150, 96, 62))
    cv.rect(0, 758, 1024, 34, (196, 138, 90))
    cv.rect(0, 758, 1024, 8, (222, 168, 116))
    for gx in range(40, 1024, 118):
        cv.rect(gx, 800, 5, 224, (128, 80, 50))
    for gy in (852, 932):
        cv.rect(0, gy, 1024, 4, (134, 86, 54))
    rng.random()


def draw_books(cv):
    # the owl is tiny: two cookbooks are its step-stool
    cv.ellipse(405, 792, 150, 16, (90, 52, 34), 0.35)
    cv.outlined_polygon([(282, 752), (528, 752), (528, 792), (282, 792)],
                        (92, 138, 140), 5)
    cv.rect(296, 760, 218, 24, (250, 240, 216))
    cv.rect(282, 752, 26, 40, (74, 116, 118))
    cv.outlined_polygon([(300, 716), (512, 716), (512, 754), (300, 754)],
                        (204, 104, 84), 5)
    cv.rect(314, 724, 184, 22, (252, 242, 220))
    cv.rect(300, 716, 24, 38, (172, 82, 66))
    draw_text(cv, "LATTE", 392, 726, 2.2, (150, 84, 60))


def draw_owl(cv):
    body = (150, 102, 70)
    dark = (116, 76, 50)
    # tail feathers peeking behind, left
    for i, ang in enumerate((-0.5, -0.15, 0.2)):
        cv.blob(238, 640 + i * 26, 62, 20, ang, dark)
    # ruffled ear tufts: one up, one flopped clean over
    cv.outlined_polygon([(282, 318), (252, 228), (306, 272), (300, 206),
                         (348, 282), (366, 300)], body, 5)
    cv.outlined_polygon([(478, 292), (540, 252), (512, 318), (566, 322),
                         (506, 362), (486, 338)], body, 5)
    cv.stroke([(292, 300), (300, 240)], 5, dark)
    cv.stroke([(510, 320), (548, 300)], 5, dark)
    # round little body
    cv.outlined_ellipse(402, 500, 178, 218, body, 6)
    # speckled feather scallops on the shoulders
    rng = random.Random(11)
    for _ in range(46):
        a = rng.uniform(math.pi * 0.95, math.pi * 2.05)
        rr = rng.uniform(0.78, 0.97)
        sx = 402 + 178 * rr * math.cos(a)
        sy = 500 + 218 * rr * math.sin(a)
        if sy < 545:
            cv.arc(sx, sy, 13, 9, math.pi * 0.15, math.pi * 0.85, 4, dark)
    # cream face disc: two lobes and a chin
    cv.ellipse(402, 452, 138, 128, (246, 224, 188))
    cv.ellipse(338, 428, 76, 84, (250, 232, 200))
    cv.ellipse(466, 428, 76, 84, (250, 232, 200))
    # sleepy Z's drifting off the flopped tuft, clear of lamp and board
    draw_text(cv, "Z", 548, 292, 3.2, (110, 130, 168))
    draw_text(cv, "Z", 592, 252, 4.4, (110, 130, 168))
    draw_text(cv, "Z", 644, 204, 5.6, (110, 130, 168))
    # one sweat drop of pure concentration
    cv.polygon([(238, 352), (256, 392), (220, 392)], (150, 205, 235))
    cv.disc(238, 392, 18, (150, 205, 235))
    cv.disc(231, 388, 6, (225, 245, 255))
    # wide-awake eye (viewer left), pupil locked on the mug
    cv.outlined_ellipse(338, 438, 47, 54, (255, 252, 244), 5)
    cv.disc(352, 452, 27, (92, 54, 34))
    cv.disc(352, 452, 16, (38, 24, 20))
    cv.disc(361, 441, 8, (255, 255, 255))
    cv.disc(343, 463, 4, (255, 255, 255))
    cv.arc(338, 402, 52, 30, math.pi * 1.12, math.pi * 1.78, 8, INK)
    # half-shut eye (viewer right): lid down, lashes out
    cv.outlined_ellipse(468, 438, 47, 54, (255, 252, 244), 5)
    cv.disc(480, 458, 24, (92, 54, 34))
    cv.disc(480, 458, 14, (38, 24, 20))
    cv.disc(488, 449, 6, (255, 255, 255))
    cv.polygon([(418, 420), (430, 386), (468, 372), (506, 386), (518, 420),
                (500, 448), (468, 458), (436, 448)], (150, 102, 70))
    cv.arc(468, 424, 50, 34, math.pi * 0.12, math.pi * 0.88, 8, INK)
    for lx, ly, dx, dy in ((432, 446, -14, 10), (468, 458, -2, 15), (504, 446, 13, 10)):
        cv.stroke([(lx, ly), (lx + dx, ly + dy)], 6, INK)
    cv.arc(468, 398, 52, 28, math.pi * 1.18, math.pi * 1.72, 7, INK)
    # blush
    cv.blob(292, 510, 30, 17, -0.25, (244, 150, 130), 0.65)
    cv.blob(516, 510, 30, 17, 0.25, (244, 150, 130), 0.65)
    # beak, with the tip of a tongue poking out in concentration
    cv.blob(428, 512, 17, 10, 0.5, (246, 150, 160))
    cv.outlined_polygon([(376, 496), (428, 496), (402, 534)], (240, 158, 66), 5)
    cv.stroke([(382, 504), (422, 504)], 4, (196, 116, 44))
    # coral bowtie under the chin
    cv.outlined_polygon([(402, 562), (356, 540), (356, 586)], (222, 104, 88), 4)
    cv.outlined_polygon([(402, 562), (448, 540), (448, 586)], (222, 104, 88), 4)
    cv.disc(402, 562, 11, (190, 76, 66))
    # cafe apron: bib straps over the shoulders, skirt hugging the belly,
    # waist ties knotted at the side so it can never read as a shopping bag
    cv.stroke([(336, 596), (318, 540), (348, 524)], 13, (52, 116, 118))
    cv.stroke([(468, 596), (486, 540), (456, 524)], 13, (52, 116, 118))
    apron = [(330, 592), (474, 592), (496, 656), (478, 706), (402, 722),
             (326, 706), (308, 656)]
    cv.outlined_polygon(apron, (66, 140, 140), 5)
    cv.stroke([(314, 640), (490, 640)], 9, (52, 116, 118))
    cv.blob(306, 646, 20, 11, 0.7, (52, 116, 118))
    cv.blob(306, 646, 20, 11, -0.7, (66, 140, 140))
    cv.polygon(heart_points(402, 618, 1.05, 0.3, 1.0, 0.3), (255, 214, 150))
    cv.outlined_polygon([(362, 668), (442, 668), (436, 706), (368, 706)],
                        (88, 162, 160), 4)
    cv.stroke([(394, 668), (388, 644)], 7, (210, 216, 222))
    cv.ellipse(390, 638, 10, 13, (210, 216, 222))
    # left wing hanging limp with sleep, clear of the face
    cv.blob(232, 556, 30, 88, 0.38, dark)
    cv.blob(232, 556, 22, 78, 0.38, body)
    for i in range(3):
        cv.stroke([(212 + i * 15, 612), (200 + i * 17, 652)], 5, dark)
    # little orange feet planted on the top book, toes splayed for balance
    for fx in (338, 466):
        cv.ellipse(fx, 722, 36, 15, (240, 158, 66))
        for toe in (-22, 0, 22):
            cv.stroke([(fx + toe, 712), (fx + toe, 730)], 4, (196, 116, 44))


def draw_pitcher_and_pour(cv):
    # right wing reaching out, holding the milk pitcher with both care and hope
    cv.blob(548, 540, 92, 34, -0.42, (116, 76, 50))
    cv.blob(548, 536, 84, 27, -0.42, (150, 102, 70))
    for i in range(3):
        cv.stroke([(596 + i * 12, 492 + i * 8), (622 + i * 10, 512 + i * 8)], 5,
                  (116, 76, 50))
    # steel pitcher, tipped toward the mug
    cv.arc(566, 452, 42, 52, math.pi * 0.55, math.pi * 1.55, 13, (150, 160, 170))
    cv.outlined_polygon([(548, 404), (648, 372), (664, 492), (640, 548),
                         (566, 548), (540, 486)], (196, 206, 216), 5)
    cv.polygon([(548, 404), (648, 372), (656, 428), (552, 456)], (226, 233, 240))
    cv.blob(600, 402, 52, 15, -0.3, (255, 250, 238))
    cv.polygon([(648, 372), (700, 392), (656, 428)], (196, 206, 216))
    cv.stroke([(648, 372), (700, 392), (656, 428)], 5, INK)
    cv.stroke([(576, 452), (584, 532)], 12, (240, 246, 252))
    cv.stroke([(622, 440), (630, 520)], 7, (160, 172, 184))
    # the milk stream: one brave white ribbon arcing into the mug
    cv.curve((694, 396), (742, 470), (726, 560), (706, 640), 13,
             (255, 252, 244), taper=0.45)
    cv.curve((694, 396), (742, 470), (726, 560), (706, 640), 5,
             (255, 255, 255), taper=0.45)
    for dx, dy, r in ((-26, 18, 6), (20, 30, 5), (-12, 52, 4), (30, 66, 4)):
        cv.disc(706 + dx, 612 + dy, r, (255, 252, 244))


def draw_mug(cv):
    # saucer and shadow on the counter
    cv.ellipse(712, 928, 252, 34, (90, 52, 34), 0.35)
    cv.outlined_ellipse(712, 912, 238, 36, (246, 232, 208), 5)
    cv.ellipse(712, 908, 178, 24, (232, 212, 182))
    # handle first, behind the body
    cv.arc(922, 772, 66, 92, -math.pi * 0.52, math.pi * 0.52, 34, INK)
    cv.arc(922, 772, 66, 92, -math.pi * 0.52, math.pi * 0.52, 22, (238, 120, 96))
    # huge ceramic mug: the owl is tiny, the mug is not
    cv.outlined_polygon([(496, 648), (928, 648), (900, 884), (852, 912),
                         (572, 912), (524, 884)], (238, 120, 96), 6)
    cv.polygon([(496, 648), (590, 648), (566, 884), (524, 884)], (250, 150, 122))
    cv.polygon([(838, 648), (928, 648), (900, 884), (856, 884)], (214, 96, 76))
    for row_y in (748, 812):
        for dx in range(-150, 151, 50):
            cv.disc(712 + dx, row_y + abs(dx) * 0.10, 7, (255, 226, 200), 0.85)
    # coffee surface
    cv.outlined_ellipse(712, 648, 216, 64, (96, 54, 34), 6)
    cv.ellipse(712, 648, 196, 54, (116, 68, 42))
    cv.ellipse(640, 632, 90, 26, (140, 88, 56), 0.7)
    # THE crooked heart: one fat lobe, one shy lobe, tipped clean sideways,
    # with a toasted-foam edge so the gag reads at a glance
    cv.polygon(heart_points(700, 646, 6.5, 0.30, 0.52, 0.34), (238, 208, 168))
    cv.polygon(heart_points(700, 646, 5.9, 0.30, 0.52, 0.34), (255, 250, 238))
    cv.stroke(heart_points(700, 646, 6.5, 0.30, 0.52, 0.34), 3, (214, 178, 132))
    # foam splats that escaped the heart entirely
    for dx, dy, r in ((-168, -16, 13), (158, 22, 11), (-120, 34, 9),
                      (96, -38, 8), (176, -6, 7)):
        cv.blob(712 + dx, 648 + dy, r * 1.5, r * 0.62, 0.3, (255, 244, 224))
    cv.disc(706, 640, 9, (255, 255, 255))
    # steam curls rising off the masterpiece, clear of the milk stream
    for sx, phase in ((596, 0.0), (824, 2.6)):
        pts = []
        for i in range(33):
            t = i / 32
            pts.append((sx + 24 * math.sin(phase + t * 5.2), 596 - 118 * t))
        cv.stroke(pts, 8, (255, 252, 246), 0.6)
    # scattered coffee beans and a spoon on the counter
    rng = random.Random(23)
    for _ in range(14):
        bx = rng.uniform(60, 980)
        by = rng.uniform(946, 996)
        if 470 < bx < 960:
            continue
        rot = rng.uniform(0, math.pi)
        cv.blob(bx, by, 15, 10, rot, (96, 54, 34))
        cv.stroke([(bx - 11 * math.cos(rot), by - 11 * math.sin(rot)),
                   (bx + 11 * math.cos(rot), by + 11 * math.sin(rot))],
                  3, (64, 36, 24))
    cv.stroke([(120, 918), (252, 892)], 10, (196, 206, 216))
    cv.blob(282, 886, 34, 16, -0.2, (210, 218, 226))
    cv.blob(282, 886, 24, 10, -0.2, (232, 238, 244))


def render():
    cv = Canvas()
    draw_room(cv)
    draw_books(cv)
    draw_owl(cv)
    draw_mug(cv)
    draw_pitcher_and_pour(cv)
    # soft vignette to settle the corners
    for i in range(26):
        inset = i * 3
        a = 0.012
        cv.rect(0, inset, 1024, 3, (120, 70, 44), a)
        cv.rect(0, 1021 - inset, 1024, 3, (120, 70, 44), a)
        cv.rect(inset, 0, 3, 1024, (120, 70, 44), a)
        cv.rect(1021 - inset, 0, 3, 1024, (120, 70, 44), a)
    return cv


def downsample(cv):
    src = cv.px
    out = bytearray(SIZE * SIZE * 3)
    row = W * 3
    for y in range(SIZE):
        top = (2 * y) * row
        bot = top + row
        dst = y * SIZE * 3
        for x in range(SIZE):
            s = top + x * 6
            d = dst + x * 3
            out[d] = (src[s] + src[s + 3] + src[s + row] + src[s + row + 3] + 2) >> 2
            out[d + 1] = (src[s + 1] + src[s + 4] + src[s + row + 1] + src[s + row + 4] + 2) >> 2
            out[d + 2] = (src[s + 2] + src[s + 5] + src[s + row + 2] + src[s + row + 5] + 2) >> 2
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(png_bytes(downsample(render())))
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
