#!/usr/bin/env python3
"""Proud Cat, Obvious Crime Scene - wordless picture entry.

Angle: "the evidence worn as a hat". A fat orange tabby sits upright and
smug in the middle of the frame, a green sprout and a clump of soil perched
on its head like a tilted hat, an overturned cracked terracotta pot beside
it, spilled soil, and a clear loop of muddy paw prints running from the pot
around and back to its front paws. No text anywhere.

Stdlib only. Draws procedurally at 2x supersampling, box-downscales to
1024x1024, encodes PNG by hand (zlib/struct), writes /output/entry.png
(falls back to ./entry.png only when /output is not writable).
Deterministic: no randomness, no time, no external assets.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
W = H = 1024                # final size
CW = CH = W * SS            # canvas size

# ---------------------------------------------------------------- palette
CREAM_WALL = (246, 231, 205)
WALL_SHADE = (238, 218, 188)
BASEBOARD = (214, 188, 152)
FLOOR = (176, 124, 78)
FLOOR_DARK = (150, 102, 62)
FLOOR_LINE = (128, 84, 50)
RUG = (122, 158, 140)
RUG_EDGE = (96, 132, 114)
WINDOW_GLASS = (205, 226, 224)
WINDOW_FRAME = (250, 244, 228)
SUN = (252, 222, 150)

OUTLINE = (92, 52, 30)
CAT = (238, 145, 58)        # orange tabby
CAT_LIGHT = (248, 172, 92)
CAT_DARK = (205, 105, 38)   # stripes
CREAM_FUR = (253, 238, 214)
INNER_EAR = (244, 160, 150)
NOSE = (226, 110, 118)
EYE_DARK = (48, 34, 26)
EYE_WHITE = (255, 252, 244)

TERRA = (196, 96, 58)
TERRA_DARK = (164, 72, 42)
TERRA_LIGHT = (216, 124, 80)
SOIL = (84, 58, 38)
SOIL_DARK = (62, 42, 28)
SOIL_LIGHT = (112, 80, 52)
LEAF = (86, 168, 84)
LEAF_DARK = (58, 134, 66)
LEAF_LIGHT = (126, 196, 104)
STEM = (70, 146, 72)
SHADOW = (90, 60, 40)


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    # -- low level -----------------------------------------------------
    def span(self, y, x0, x1, color, alpha=255):
        """Fill horizontal span [x0, x1) on row y (canvas coords)."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        i0 = (y * self.w + x0) * 3
        i1 = (y * self.w + x1) * 3
        if alpha >= 255:
            self.px[i0:i1] = bytes(color) * (x1 - x0)
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = color
            px = self.px
            for i in range(i0, i1, 3):
                px[i] = int(px[i] * ia + r * a)
                px[i + 1] = int(px[i + 1] * ia + g * a)
                px[i + 2] = int(px[i + 2] * ia + b * a)

    def blend_px(self, x, y, color, alpha):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            a = alpha / 255.0
            ia = 1.0 - a
            self.px[i] = int(self.px[i] * ia + color[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * ia + color[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * ia + color[2] * a)

    # -- shapes (all coords in final-image space, scaled by SS) --------
    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self.span(y, int(x0 * SS), int(x1 * SS), color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry) + 1
        for y in range(y0, y1):
            t = (y + 0.5 - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(y, int(cx - dx), int(cx + dx) + 1, color, alpha)

    def rot_ellipse(self, cx, cy, rx, ry, deg, color, alpha=255):
        """Rotated ellipse via per-pixel test inside its bounding box."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        th = math.radians(deg)
        c, s = math.cos(th), math.sin(th)
        ext = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
        ext_y = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        x0, x1 = int(cx - ext), int(cx + ext) + 1
        y0, y1 = int(cy - ext_y), int(cy + ext_y) + 1
        for y in range(max(0, y0), min(self.h, y1)):
            dy = y + 0.5 - cy
            run_start = None
            for x in range(max(0, x0), min(self.w, x1) + 1):
                inside = False
                if x < min(self.w, x1):
                    dx = x + 0.5 - cx
                    u = (dx * c + dy * s) / rx
                    v = (-dx * s + dy * c) / ry
                    inside = u * u + v * v <= 1.0
                if inside and run_start is None:
                    run_start = x
                elif not inside and run_start is not None:
                    self.span(y, run_start, x, color, alpha)
                    run_start = None

    def polygon(self, pts, color, alpha=255):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys)) + 1
        n = len(pts)
        for y in range(y0, y1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= yc < y_b) or (y_b <= yc < y_a):
                    nodes.append(x_a + (yc - y_a) / (y_b - y_a) * (x_b - x_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(nodes[i]), int(nodes[i + 1]) + 1, color, alpha)

    def thick_line(self, p0, p1, width, color, alpha=255):
        """Capsule segment."""
        x0, y0 = p0[0] * SS, p0[1] * SS
        x1, y1 = p1[0] * SS, p1[1] * SS
        r = width * SS / 2.0
        bx0, bx1 = int(min(x0, x1) - r), int(max(x0, x1) + r) + 1
        by0, by1 = int(min(y0, y1) - r), int(max(y0, y1) + r) + 1
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy or 1.0
        for y in range(max(0, by0), min(self.h, by1)):
            run_start = None
            for x in range(max(0, bx0), min(self.w, bx1) + 1):
                inside = False
                if x < min(self.w, bx1):
                    px_, py_ = x + 0.5, y + 0.5
                    t = max(0.0, min(1.0, ((px_ - x0) * dx + (py_ - y0) * dy) / length2))
                    ex, ey = x0 + t * dx - px_, y0 + t * dy - py_
                    inside = ex * ex + ey * ey <= r * r
                if inside and run_start is None:
                    run_start = x
                elif not inside and run_start is not None:
                    self.span(y, run_start, x, color, alpha)
                    run_start = None

    def polyline(self, pts, width, color, alpha=255):
        for a, b in zip(pts, pts[1:]):
            self.thick_line(a, b, width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255, steps=48):
        pts = []
        for i in range(steps + 1):
            t = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, width, color, alpha)


def paw_print(cv, cx, cy, deg, scale=1.0, color=SOIL_DARK, alpha=215):
    """One muddy paw print: main pad + three toe beans, rotated by deg
    (direction of travel; toes point along +x before rotation)."""
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)

    def place(dx, dy):
        return (cx + (dx * c - dy * s) * scale,
                cy + (dx * s + dy * c) * scale)

    x, y = place(0, 4)
    cv.rot_ellipse(x, y, 15 * scale, 12 * scale, deg, color, alpha)
    for dx, dy, r in ((13, -13, 6.5), (19, 0, 7.0), (13, 13, 6.5)):
        x, y = place(dx, dy)
        cv.ellipse(x, y, r * scale, r * scale, color, alpha)


def draw_scene(cv):
    # ---------------------------------------------------------- room
    cv.rect(0, 0, W, 660, CREAM_WALL)
    cv.rect(0, 0, W, 660, WALL_SHADE, alpha=60)
    # soft light wash from the window side
    cv.ellipse(850, 210, 420, 320, (255, 244, 214), alpha=70)

    # window, upper right, kept simple
    cv.rect(742, 66, 948, 392, WINDOW_FRAME)
    cv.rect(758, 82, 932, 376, WINDOW_GLASS)
    cv.ellipse(862, 158, 46, 46, SUN)
    cv.ellipse(806, 306, 40, 18, (226, 240, 232))
    cv.ellipse(884, 330, 38, 16, (218, 236, 226))
    cv.rect(838, 82, 852, 376, WINDOW_FRAME)
    cv.rect(758, 220, 932, 234, WINDOW_FRAME)
    cv.rect(730, 392, 960, 410, WINDOW_FRAME)
    # tiny intact plant on the sill (the survivor)
    cv.polygon([(886, 392), (922, 392), (916, 356), (892, 356)], TERRA)
    cv.rect(888, 348, 920, 360, TERRA_DARK)
    cv.rot_ellipse(892, 332, 20, 9, -38, LEAF)
    cv.rot_ellipse(918, 330, 20, 9, 30, LEAF_DARK)
    cv.rot_ellipse(904, 318, 10, 18, 4, LEAF_LIGHT)

    # floor planks
    cv.rect(0, 660, W, H, FLOOR)
    for i, y in enumerate(range(660, H, 72)):
        if i % 2:
            cv.rect(0, y, W, y + 72, FLOOR_DARK, alpha=70)
        cv.rect(0, y, W, y + 4, FLOOR_LINE)
    for x, y in ((180, 732), (560, 732), (900, 732), (60, 804), (430, 804),
                 (790, 804), (250, 876), (640, 876), (120, 948), (520, 948),
                 (880, 948)):
        cv.rect(x, y, x + 4, y + 72, FLOOR_LINE, alpha=150)
    cv.rect(0, 636, W, 662, BASEBOARD)
    cv.rect(0, 636, W, 642, (196, 168, 130))

    # rug under the crime scene
    cv.ellipse(512, 866, 452, 132, RUG_EDGE)
    cv.ellipse(512, 861, 434, 123, RUG)
    cv.ellipse(512, 861, 376, 100, RUG_EDGE, alpha=90)
    cv.ellipse(512, 861, 360, 93, RUG)

    # soft shadows
    cv.ellipse(545, 902, 290, 52, SHADOW, alpha=70)
    cv.ellipse(215, 852, 150, 34, SHADOW, alpha=70)

    # ------------------------------------------- spilled soil + pot
    # soil spill spreading from the pot toward the cat
    for (x, y, rx, ry, col) in (
            (300, 838, 120, 30, SOIL), (380, 862, 90, 24, SOIL),
            (240, 812, 84, 24, SOIL_DARK), (340, 820, 70, 20, SOIL_LIGHT),
            (430, 838, 52, 16, SOIL), (180, 856, 70, 20, SOIL)):
        cv.ellipse(x, y, rx, ry, col)
    for (x, y, r) in ((268, 800, 9), (330, 848, 7), (402, 822, 8),
                      (452, 856, 6), (216, 828, 7), (366, 800, 6)):
        cv.ellipse(x, y, r, r * 0.75, SOIL_DARK)

    # overturned terracotta pot on its side, mouth facing lower-left.
    # body: tapered quad from rim (left) to base (right), tilted.
    cv.polygon([(104, 688), (300, 730), (314, 844), (122, 862)], OUTLINE)
    cv.polygon([(112, 697), (294, 738), (305, 836), (130, 853)], TERRA)
    # shading band + highlight
    cv.polygon([(112, 697), (294, 738), (298, 772), (118, 738)], TERRA_LIGHT)
    cv.polygon([(124, 820), (303, 806), (305, 836), (130, 853)], TERRA_DARK)
    # rim lip (thick ring at the mouth)
    cv.rot_ellipse(112, 780, 38, 84, 8, OUTLINE)
    cv.rot_ellipse(114, 780, 34, 79, 8, TERRA_DARK)
    cv.rot_ellipse(116, 780, 24, 65, 8, (74, 44, 30))      # dark mouth
    cv.rot_ellipse(120, 802, 17, 38, 8, SOIL)              # soil inside
    # base ring at the far end
    cv.rot_ellipse(306, 788, 17, 52, 6, TERRA_DARK)
    # crack zig-zag across the body
    cv.polyline([(178, 722), (206, 758), (190, 788), (220, 824)],
                5, (96, 48, 30))
    cv.polyline([(206, 758), (244, 774)], 4, (96, 48, 30))
    # a broken shard beside the pot
    cv.polygon([(52, 892), (108, 870), (126, 906), (72, 918)], OUTLINE)
    cv.polygon([(60, 890), (104, 876), (116, 902), (76, 910)], TERRA)
    cv.polygon([(700, 916), (742, 902), (752, 928), (714, 936)], OUTLINE)
    cv.polygon([(706, 914), (740, 906), (746, 926), (716, 930)], TERRA_LIGHT)

    # ------------------------------- muddy paw-print loop (the evidence)
    # Explicit path so the loop reads at a glance: prints leave the pot,
    # sweep across the foreground rug, climb the right side, and the last
    # ones land right at the muddy front paw. (x, y, heading degrees)
    prints = [
        (268, 884, 128), (196, 922, 96), (268, 958, 52), (372, 976, 18),
        (482, 978, -2), (592, 966, -24), (690, 940, -48), (782, 898, -72),
        (848, 838, -96), (876, 762, -112), (352, 916, 74),
    ]
    for (x, y, r) in ((168, 884, 10), (214, 902, 8), (140, 862, 7),
                      (316, 894, 7), (428, 946, 6), (724, 922, 6)):
        cv.ellipse(x, y, r, r * 0.72, SOIL)
    for (x, y, deg) in prints:
        paw_print(cv, x, y, deg, scale=1.38, alpha=228)

    # ------------------------------------------------------------- body
    # haunches
    cv.ellipse(352, 782, 108, 128, OUTLINE)
    cv.ellipse(738, 782, 108, 128, OUTLINE)
    cv.ellipse(356, 780, 100, 120, CAT)
    cv.ellipse(734, 780, 100, 120, CAT)
    for (x0, y0, x1, y1) in ((300, 742, 352, 762), (306, 806, 356, 818),
                             (790, 742, 738, 762)):
        cv.thick_line((x0, y0), (x1, y1), 11, CAT_DARK)
    # main body (big pear)
    cv.ellipse(545, 652, 238, 262, OUTLINE)
    cv.ellipse(545, 650, 230, 254, CAT)
    cv.ellipse(545, 700, 168, 196, CREAM_FUR)          # belly
    cv.ellipse(545, 716, 150, 176, (255, 246, 228))
    # body side stripes
    for (x0, y0, x1, y1) in ((352, 560, 402, 586), (344, 626, 398, 644),
                             (738, 560, 688, 586), (746, 626, 692, 644),
                             (368, 700, 410, 712), (722, 700, 680, 712)):
        cv.thick_line((x0, y0), (x1, y1), 13, CAT_DARK)
    # dirt smudge on the chest (he was IN the pot)
    cv.ellipse(604, 644, 24, 15, SOIL_DARK, alpha=205)
    cv.ellipse(588, 662, 15, 10, SOIL, alpha=200)

    # ------------------------------------------------------------- tail
    # Tail wraps neatly around the right haunch and ends by the
    # front paws; drawn over the haunches, under the legs/paws.
    tail_pts = []
    for i in range(41):
        t = math.radians(-38 + i * (126.0 / 40))
        tail_pts.append((545 + 296 * math.cos(t), 748 + 172 * math.sin(t)))
    cv.polyline(tail_pts, 47, OUTLINE)
    cv.polyline(tail_pts, 38, CAT)
    for i in range(3, 40, 6):
        x, y = tail_pts[i]
        # stripe tick radial to the curl
        dx, dy = x - 545, (y - 748) * 1.7
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        cv.thick_line((x - ux * 16, y - uy * 16), (x + ux * 16, y + uy * 16),
                      9, CAT_DARK)
    tx, ty = tail_pts[-1]
    cv.ellipse(tx, ty, 21, 19, CREAM_FUR)

    # front legs, side by side, perfectly behaved: straight columns
    for lx in (484, 606):
        cv.rect(lx - 40, 700, lx + 40, 892, OUTLINE)
        cv.ellipse(lx, 700, 40, 34, OUTLINE)
        cv.rect(lx - 33, 700, lx + 33, 892, CAT)
        cv.ellipse(lx, 700, 33, 28, CAT)
        cv.rect(lx - 33, 700, lx - 14, 892, CAT_LIGHT, alpha=110)

    # front paws
    for lx in (484, 606):
        cv.ellipse(lx, 902, 56, 30, OUTLINE)
        cv.ellipse(lx, 900, 50, 25, CREAM_FUR)
        for dx in (-18, 0, 18):
            cv.thick_line((lx + dx, 884), (lx + dx, 902), 4, (196, 150, 110))
    # one paw is muddy. Obviously.
    cv.ellipse(618, 906, 36, 16, SOIL, alpha=165)
    cv.ellipse(600, 896, 15, 9, SOIL_DARK, alpha=170)
    for dx in (-18, 0, 18):
        cv.thick_line((612 + dx, 886), (612 + dx, 902), 4, (120, 84, 54))

    # ------------------------------------------------------------- head
    # ears
    cv.polygon([(398, 330), (372, 158), (512, 238)], OUTLINE)
    cv.polygon([(692, 330), (718, 158), (578, 238)], OUTLINE)
    cv.polygon([(406, 318), (388, 182), (498, 244)], CAT)
    cv.polygon([(684, 318), (702, 182), (592, 244)], CAT)
    cv.polygon([(416, 296), (406, 212), (470, 250)], INNER_EAR)
    cv.polygon([(674, 296), (684, 212), (620, 250)], INNER_EAR)

    cv.ellipse(545, 386, 196, 182, OUTLINE)
    cv.ellipse(545, 384, 188, 174, CAT)
    # cheek fluff
    cv.ellipse(392, 452, 62, 74, CAT)
    cv.ellipse(698, 452, 62, 74, CAT)
    # muzzle
    cv.ellipse(545, 478, 104, 72, CREAM_FUR)
    cv.ellipse(500, 466, 52, 44, CREAM_FUR)
    cv.ellipse(590, 466, 52, 44, CREAM_FUR)
    # forehead stripes
    for (x0, y0, x1, y1) in ((545, 228, 545, 282), (492, 238, 500, 288),
                             (598, 238, 590, 288), (448, 262, 466, 304),
                             (642, 262, 624, 304)):
        cv.thick_line((x0, y0), (x1, y1), 12, CAT_DARK)
    # cheek stripes
    for (x0, y0, x1, y1) in ((372, 420, 424, 432), (378, 464, 426, 466),
                             (718, 420, 666, 432), (712, 464, 664, 466)):
        cv.thick_line((x0, y0), (x1, y1), 10, CAT_DARK)

    # ---- face: half-lidded deadpan, staring straight at the camera
    for ex in (462, 628):
        cv.ellipse(ex, 392, 47, 40, OUTLINE)           # eye outline
        cv.ellipse(ex, 392, 42, 35, EYE_WHITE)
        cv.ellipse(ex, 398, 21, 27, (146, 96, 40))     # iris
        cv.ellipse(ex, 398, 10, 20, EYE_DARK)          # pupil
        cv.ellipse(ex - 7, 386, 6, 8, (255, 255, 255))  # glint
        # heavy upper eyelid covering the top half = smug
        cv.ellipse(ex, 362, 48, 30, CAT)
        cv.arc(ex, 392, 44, 36, 180, 360, 7, OUTLINE)  # lid line
        # under-eye smug crease
        cv.arc(ex, 398, 40, 34, 25, 155, 4, CAT_DARK)
    # raised, unbothered brows
    cv.arc(462, 330, 44, 20, 195, 330, 7, CAT_DARK)
    cv.arc(628, 330, 44, 20, 210, 345, 7, CAT_DARK)

    # nose + small satisfied mouth (slightly asymmetric smirk)
    cv.polygon([(522, 452), (568, 452), (545, 478)], OUTLINE)
    cv.polygon([(527, 455), (563, 455), (545, 473)], NOSE)
    cv.thick_line((545, 478), (545, 492), 5, OUTLINE)
    cv.arc(522, 490, 24, 16, 15, 150, 6, OUTLINE)
    cv.arc(574, 488, 26, 18, 5, 140, 6, OUTLINE)
    # whiskers
    for (x0, y0, x1, y1) in ((452, 462, 322, 438), (452, 482, 318, 482),
                             (452, 500, 330, 528), (638, 462, 768, 438),
                             (638, 482, 772, 482), (638, 500, 760, 528)):
        cv.thick_line((x0, y0), (x1, y1), 4, (255, 250, 238), alpha=225)

    # --------------------------------- the evidence, worn as a hat
    # tilted soil clump perched on top of the head
    cv.rot_ellipse(492, 216, 86, 40, -14, OUTLINE)
    cv.rot_ellipse(492, 214, 80, 35, -14, SOIL)
    cv.rot_ellipse(470, 202, 44, 20, -14, SOIL_LIGHT)
    for (x, y, r) in ((438, 228, 8), (520, 196, 7), (556, 222, 9),
                      (486, 188, 6)):
        cv.ellipse(x, y, r, r * 0.8, SOIL_DARK)
    # a couple of soil crumbs tumbling down the forehead
    cv.ellipse(596, 268, 7, 6, SOIL_DARK)
    cv.ellipse(622, 308, 5, 5, SOIL)
    # sprout stem curving up out of the clump
    cv.polyline([(488, 196), (482, 158), (488, 122), (502, 96)],
                11, STEM)
    # two big leaves + one small, like a jaunty feather
    cv.rot_ellipse(440, 104, 58, 26, -32, LEAF_DARK)
    cv.rot_ellipse(440, 104, 50, 20, -32, LEAF)
    cv.thick_line((478, 118), (412, 90), 5, LEAF_DARK)
    cv.rot_ellipse(568, 88, 60, 27, 24, LEAF_DARK)
    cv.rot_ellipse(568, 88, 52, 21, 24, LEAF_LIGHT)
    cv.thick_line((518, 100), (606, 76), 5, LEAF_DARK)
    cv.rot_ellipse(506, 66, 20, 34, -8, LEAF)
    cv.rot_ellipse(506, 66, 14, 27, -8, LEAF_LIGHT)


def downscale(cv):
    """Box-average the 2x canvas down to 1024x1024 RGB bytes."""
    src = cv.px
    sw = cv.w
    out = bytearray(W * H * 3)
    for y in range(H):
        row0 = (2 * y) * sw * 3
        row1 = (2 * y + 1) * sw * 3
        dst = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            j = dst + 3 * x
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return bytes(out)


def encode_png(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    cv = Canvas(CW, CH)
    draw_scene(cv)
    png = encode_png(downscale(cv))
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as fh:
            fh.write(png)
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(png)


if __name__ == "__main__":
    main()
