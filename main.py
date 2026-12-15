#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Draws one editorial cartoon to /output/entry.png: a golden
retriever sitting proudly in the exploded fluff of a sofa cushion,
one paw raised in a "wasn't me" gesture, eyes slid sideways,
wearing a wig of stuffing. Pure standard library: shapes are
rasterised by hand at twice size and box-downsampled for clean
edges, then written as a PNG with zlib. Deterministic.

Gag notes (clarity first, then charm, then craft):
  - The dog sits dead centre in the burst cushion, enthroned in
    the evidence, which is the whole denial in one placement.
  - Raised paw + side-eye + smug little smile sell "nothing
    happened here" without a caption.
  - Stuffing everywhere: a fluff wig, a puff on the nose, drifts
    across the floor, and one escaped sofa spring for punctuation.
"""

import math
import os
import struct
import zlib

W = H = 1024
S = 2  # supersample factor
IW, IH = W * S, H * S

INK = (38, 50, 56)
CREAM = (255, 243, 214)
WALL_DOT = (247, 226, 182)
FLOOR = (238, 196, 154)
RUG = (214, 96, 84)
RUG_IN = (228, 122, 106)
SOFA = (31, 122, 122)
SOFA_DARK = (22, 92, 96)
SOFA_LIGHT = (52, 152, 148)
FABRIC_TORN = (18, 76, 82)
GOLD = (232, 163, 61)
GOLD_DARK = (196, 120, 38)
GOLD_LIGHT = (247, 196, 106)
MUZZLE = (252, 226, 178)
FLUFF = (255, 253, 247)
FLUFF_SHADE = (232, 228, 214)
PINK = (240, 140, 140)
NOSE = (52, 42, 44)
SPRING = (120, 130, 138)


class Canvas:
    def __init__(self):
        self.px = bytearray(IW * IH * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= IH:
            return
        x0 = max(0, int(x0))
        x1 = min(IW - 1, int(x1))
        if x1 < x0:
            return
        i = (y * IW + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def poly(self, pts, color):
        """Scanline polygon fill; pts in design (1024) coordinates."""
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        y0, y1 = max(0, int(min(ys))), min(IH - 1, int(max(ys)))
        n = len(p)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, yy1 = p[i]
                x2, yy2 = p[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, math.ceil(xs[i] - 0.5), math.floor(xs[i + 1] - 0.5), color)

    def ellipse_pts(self, cx, cy, rx, ry, rot=0.0, n=72):
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(n):
            t = 2 * math.pi * i / n
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        return pts

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, outline=None, ow=7):
        if outline is not None:
            self.poly(self.ellipse_pts(cx, cy, rx + ow, ry + ow, rot), outline)
        self.poly(self.ellipse_pts(cx, cy, rx, ry, rot), color)

    def circle(self, cx, cy, r, color, outline=None, ow=6):
        self.ellipse(cx, cy, r, r, color, outline=outline, ow=ow)

    def rounded_rect(self, x, y, w, h, r, color, outline=None, ow=7):
        if outline is not None:
            self.rounded_rect(x - ow, y - ow, w + 2 * ow, h + 2 * ow,
                              r + ow, outline)
        pts = []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                           (x + r, y + h - r, 90), (x + r, y + r, 180)):
            for i in range(13):
                t = math.radians(a0 + 90 * i / 12)
                pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
        self.poly(pts, color)

    def line(self, x1, y1, x2, y2, width, color):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                   (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        self.circle(x1, y1, width / 2, color)
        self.circle(x2, y2, width / 2, color)

    def polyline(self, pts, width, color):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            self.line(x1, y1, x2, y2, width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, n=28):
        pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
               for i in range(n + 1)]
        self.polyline(pts, width, color)

    def blob(self, cx, cy, scale, color=FLUFF, outline=INK, ow=6):
        """A puff of stuffing: overlapping circles, outlined as a group."""
        puffs = [(0, 0, 46), (-42, 10, 34), (42, 8, 36), (-20, -24, 32),
                 (24, -22, 30), (0, 20, 38)]
        if outline is not None:
            for dx, dy, r in puffs:
                self.circle(cx + dx * scale, cy + dy * scale,
                            r * scale + ow, outline)
        for dx, dy, r in puffs:
            self.circle(cx + dx * scale, cy + dy * scale, r * scale, color)
        # a soft shade crescent so the puff reads round, not flat
        self.arc(cx, cy + 6 * scale, 34 * scale, 30 * scale, 25, 130,
                 max(4, 6 * scale), FLUFF_SHADE)


def draw(c):
    # --- room -------------------------------------------------------
    c.poly([(0, 0), (W, 0), (W, H), (0, H)], CREAM)
    for gy in range(70, 720, 92):  # quiet halftone wall dots
        for gx in range(60 + (gy // 92 % 2) * 46, W, 92):
            c.circle(gx, gy, 7, WALL_DOT)
    c.poly([(0, 768), (W, 768), (W, H), (0, H)], FLOOR)
    c.line(0, 768, W, 768, 7, INK)
    c.ellipse(512, 892, 430, 104, RUG, outline=INK, ow=6)
    c.ellipse(512, 892, 352, 76, RUG_IN)

    # --- sofa -------------------------------------------------------
    for lx in (196, 828):  # legs
        c.rounded_rect(lx - 18, 786, 36, 64, 10, INK)
    c.rounded_rect(158, 268, 708, 392, 64, SOFA, outline=INK, ow=8)
    c.rounded_rect(196, 300, 300, 300, 44, SOFA_LIGHT)
    c.rounded_rect(528, 300, 300, 300, 44, SOFA_LIGHT)
    c.line(512, 292, 512, 610, 7, SOFA_DARK)
    # intact side seat cushions; the middle one has exploded
    c.rounded_rect(196, 596, 252, 118, 36, SOFA_LIGHT, outline=INK, ow=6)
    c.rounded_rect(576, 596, 252, 118, 36, SOFA_LIGHT, outline=INK, ow=6)
    c.rounded_rect(150, 700, 724, 104, 34, SOFA_DARK, outline=INK, ow=7)
    c.rounded_rect(104, 452, 150, 330, 58, SOFA, outline=INK, ow=8)   # arms
    c.rounded_rect(770, 452, 150, 330, 58, SOFA, outline=INK, ow=8)
    c.ellipse(179, 478, 62, 34, SOFA_LIGHT)
    c.ellipse(845, 478, 62, 34, SOFA_LIGHT)

    # torn cushion fabric: jagged burst of dark teal petals
    burst = []
    for i in range(28):
        t = 2 * math.pi * i / 28
        r = 1.0 if i % 2 == 0 else 0.62
        burst.append((512 + 292 * r * math.cos(t), 656 + 128 * r * math.sin(t)))
    c.poly(burst, FABRIC_TORN)
    c.polyline(burst + [burst[0]], 6, INK)
    # white stuffing spilling over the seat front
    c.blob(330, 716, 1.15)
    c.blob(512, 742, 1.35)
    c.blob(694, 716, 1.15)
    c.blob(420, 668, 1.0)
    c.blob(604, 668, 1.0)

    # escaped sofa spring, boinging at the left of the wreck
    spring = [(300 + 26 * math.sin(i * 1.9), 640 - i * 17) for i in range(8)]
    c.polyline(spring, 9, SPRING)
    c.polyline(spring, 4, INK)

    # --- dog: tail, haunches, chest --------------------------------
    c.ellipse(300, 716, 118, 52, GOLD, rot=-0.45, outline=INK, ow=7)
    c.ellipse(222, 748, 52, 34, MUZZLE, rot=-0.45, outline=INK, ow=6)
    c.ellipse(512, 664, 196, 142, GOLD, outline=INK, ow=8)      # haunches
    c.ellipse(372, 726, 86, 52, GOLD_LIGHT, rot=0.25, outline=INK, ow=6)
    c.ellipse(652, 726, 86, 52, GOLD_LIGHT, rot=-0.25, outline=INK, ow=6)
    for px in (330, 694):  # hind paws with toe lines
        c.ellipse(px, 766, 62, 34, MUZZLE, outline=INK, ow=6)
        for tx in (-22, 0, 22):
            c.line(px + tx, 744, px + tx, 766, 5, INK)
    c.ellipse(512, 552, 150, 176, GOLD, outline=INK, ow=8)      # chest
    c.ellipse(512, 596, 92, 122, MUZZLE)                        # cream bib

    # straight front leg (viewer left), planted with dignity
    c.rounded_rect(428, 600, 62, 158, 28, GOLD, outline=INK, ow=7)
    c.ellipse(459, 766, 54, 32, MUZZLE, outline=INK, ow=6)
    for tx in (-20, 0, 20):
        c.line(459 + tx, 746, 459 + tx, 768, 5, INK)

    # raised front paw (viewer right): the universal "wasn't me"
    c.line(586, 600, 684, 562, 58, INK)
    c.line(586, 600, 684, 562, 44, GOLD)
    c.ellipse(712, 528, 58, 66, MUZZLE, rot=0.2, outline=INK, ow=7)
    c.ellipse(712, 550, 26, 20, PINK)                           # main pad
    for tx, ty in ((-36, 492), (-13, 476), (13, 476), (36, 492)):
        c.ellipse(712 + tx, ty, 13, 17, PINK, outline=INK, ow=4)

    # --- head --------------------------------------------------------
    c.ellipse(372, 372, 62, 128, GOLD_DARK, rot=0.28, outline=INK, ow=7)
    c.ellipse(652, 372, 62, 128, GOLD_DARK, rot=-0.28, outline=INK, ow=7)
    c.ellipse(384, 396, 34, 92, GOLD, rot=0.28)
    c.ellipse(640, 396, 34, 92, GOLD, rot=-0.28)
    c.ellipse(512, 340, 156, 138, GOLD, outline=INK, ow=8)
    c.ellipse(512, 286, 104, 74, GOLD_LIGHT)                    # forehead sheen
    c.ellipse(512, 414, 88, 62, MUZZLE, outline=INK, ow=6)     # muzzle
    c.ellipse(512, 386, 40, 27, NOSE, outline=INK, ow=5)
    c.ellipse(496, 376, 13, 8, (255, 255, 255))
    c.line(512, 410, 512, 432, 6, INK)
    c.arc(478, 424, 34, 22, 15, 150, 7, INK)                    # smug smile,
    c.arc(546, 424, 34, 22, 30, 165, 7, INK)                    # slightly lopsided
    c.circle(408, 420, 24, PINK)                                # innocent blush
    c.circle(616, 420, 24, PINK)
    # side-eye: pupils slid hard left, away from the evidence
    for ex in (448, 576):
        c.ellipse(ex, 326, 30, 34, (255, 255, 255), outline=INK, ow=6)
        c.circle(ex - 13, 330, 15, NOSE)
        c.circle(ex - 18, 324, 5, (255, 255, 255))
    c.arc(448, 292, 36, 20, 195, 335, 9, INK)                   # raised brows
    c.arc(576, 292, 36, 20, 205, 345, 9, INK)

    # --- evidence, worn proudly -------------------------------------
    c.blob(512, 196, 1.05)                                      # fluff wig
    c.blob(414, 228, 0.62)
    c.blob(612, 224, 0.58)
    c.blob(566, 372, 0.34)                                      # puff on cheek
    c.blob(438, 610, 0.5)                                       # stuffing on chest
    for fx, fy, fs in ((150, 862, 0.9), (268, 916, 1.1), (420, 884, 0.8),
                       (640, 906, 1.0), (792, 868, 0.9), (884, 928, 0.75),
                       (120, 700, 0.55), (904, 690, 0.55), (196, 560, 0.5),
                       (836, 548, 0.5), (296, 424, 0.42), (788, 404, 0.42)):
        c.blob(fx, fy, fs)                                      # drifts + floaters
    # foreground wreckage: the exploded cushion itself, in front of
    # and around the dog, so he is unmistakably sitting IN it
    for tri in (((196, 742), (330, 700), (252, 800)),
                ((828, 742), (694, 700), (772, 800)),
                ((300, 806), (420, 752), (392, 836)),
                ((724, 806), (604, 752), (632, 836))):
        c.poly(list(tri), FABRIC_TORN)
        c.polyline(list(tri) + [tri[0]], 6, INK)
    c.blob(286, 764, 1.25)
    c.blob(738, 764, 1.25)
    c.blob(512, 806, 1.15)
    c.blob(398, 792, 0.85)
    c.blob(626, 792, 0.85)


def downsample(c):
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * IW * 3
        r1 = (2 * y + 1) * IW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (c.px[i0] + c.px[i0 + 3] + c.px[i1] + c.px[i1 + 3]) // 4
            out[j + 1] = (c.px[i0 + 1] + c.px[i0 + 4] +
                          c.px[i1 + 1] + c.px[i1 + 4]) // 4
            out[j + 2] = (c.px[i0 + 2] + c.px[i0 + 5] +
                          c.px[i1 + 2] + c.px[i1 + 5]) // 4
    return out


def png_bytes(rgb):
    raw = b"".join(b"\x00" + bytes(rgb[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main() -> None:
    canvas = Canvas()
    draw(canvas)
    data = png_bytes(downsample(canvas))
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(data) <= 1024 * 1024, len(data)
    output_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "entry.png")
    with open(path, "wb") as handle:
        handle.write(data)
    print(f"wrote {path}: {W}x{H} PNG, {len(data)} bytes")


if __name__ == "__main__":
    main()
