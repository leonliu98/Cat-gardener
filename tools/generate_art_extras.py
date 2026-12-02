"""Generate unified-style plants, Christmas tree, snowflakes, and arch-back hiss sprites.

All assets are drawn at 4x supersampling and downsampled with LANCZOS so that
dark-brown outlines (#4A2E1E) and soft flat 2D cartoon fills match the
reference sprites seamlessly.
"""
import os
import math
from PIL import Image, ImageDraw, ImageFont

OUTLINE = (74, 46, 30, 255)   # #4A2E1E matching original sprites
SS = 4  # 4x supersampling


def _new(w: int, h: int):
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def _fin(im: Image.Image, w: int, h: int) -> Image.Image:
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _poly(draw, pts, fill, outline=OUTLINE, width=4):
    spts = [(x * SS, y * SS) for x, y in pts]
    if outline and width > 0:
        # Thick rounded-join stroke by drawing circles at vertices + thick lines
        w_px = width * SS
        draw.polygon(spts, fill=fill)
        n = len(spts)
        for i in range(n):
            p1, p2 = spts[i], spts[(i + 1) % n]
            draw.line([p1, p2], fill=outline, width=w_px)
            r = w_px / 2
            draw.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=outline)
        draw.polygon(spts, fill=fill)
    else:
        draw.polygon(spts, fill=fill)


def _ellipse(draw, cx, cy, rx, ry, fill, outline=OUTLINE, width=4, rot=0.0):
    pts = []
    for i in range(36):
        a = 2 * math.pi * i / 36
        px = rx * math.cos(a)
        py = ry * math.sin(a)
        if rot:
            ca, sa = math.cos(rot), math.sin(rot)
            px, py = px * ca - py * sa, px * sa + py * ca
        pts.append((cx + px, cy + py))
    _poly(draw, pts, fill=fill, outline=outline, width=width)


def _leaf_pts(cx, cy, length, width_val, angle_deg):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for i in range(24):
        t = i / 24.0 * 2 * math.pi
        # Pointed leaf profile
        lx = (math.cos(t) * 0.5 + 0.5) * length
        ly = math.sin(t) * width_val * (1.0 - 0.35 * (lx / max(1.0, length)))
        pts.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
    return pts


def _draw_stem(draw, x0, y0, x1, y1, thick=7, fill=(92, 158, 76, 255)):
    for extra, col in ((8, OUTLINE), (0, fill)):
        w_px = int((thick + extra) * SS)
        r = w_px / 2.0
        p0, p1 = (x0 * SS, y0 * SS), (x1 * SS, y1 * SS)
        draw.line([p0, p1], fill=col, width=w_px)
        draw.ellipse([p0[0] - r, p0[1] - r, p0[0] + r, p0[1] + r], fill=col)
        draw.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=col)


def _catmull_rom(ctrl_pts, samples=10):
    """Smooth closed or open spline through control points."""
    pts = []
    n = len(ctrl_pts)
    for i in range(n):
        p0 = ctrl_pts[(i - 1) % n]
        p1 = ctrl_pts[i]
        p2 = ctrl_pts[(i + 1) % n]
        p3 = ctrl_pts[(i + 2) % n]
        for s in range(samples):
            t = s / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            pts.append((x, y))
    return pts


def _stroke_curve(draw, pts, thick, fill, outline=OUTLINE, outline_w=5):
    for extra, col in ((outline_w * 2, outline), (0, fill)):
        w_px = int((thick + extra) * SS)
        r = w_px / 2.0
        for i in range(len(pts) - 1):
            p0 = (pts[i][0] * SS, pts[i][1] * SS)
            p1 = (pts[i + 1][0] * SS, pts[i + 1][1] * SS)
            draw.line([p0, p1], fill=col, width=w_px)
            draw.ellipse([p0[0] - r, p0[1] - r, p0[0] + r, p0[1] + r], fill=col)
        plast = (pts[-1][0] * SS, pts[-1][1] * SS)
        draw.ellipse([plast[0] - r, plast[1] - r, plast[0] + r, plast[1] + r], fill=col)


# ---------------------------------------------------------------------------
# 5 New Plant Species x 3 Stages (p10..p24)
# ---------------------------------------------------------------------------
def draw_poinsettia(stage: int) -> Image.Image:
    if stage == 0:
        w, h = 92, 74
        im, d = _new(w, h)
        _draw_stem(d, 46, 66, 46, 36, 7)
        _poly(d, _leaf_pts(44, 42, 32, 11, -145), (108, 178, 86, 255), width=4)
        _poly(d, _leaf_pts(48, 42, 32, 11, -35), (218, 72, 72, 255), width=4)
        _ellipse(d, 46, 34, 6, 6, (244, 206, 84, 255), width=3)
        return _fin(im, w, h)
    elif stage == 1:
        w, h = 142, 138
        im, d = _new(w, h)
        _draw_stem(d, 71, 130, 71, 56, 8)
        _poly(d, _leaf_pts(68, 102, 48, 16, -155), (84, 150, 68, 255), width=5)
        _poly(d, _leaf_pts(74, 98, 48, 16, -25), (98, 168, 78, 255), width=5)
        for ang in (-145, -35, -90):
            _poly(d, _leaf_pts(71, 62, 44, 15, ang), (222, 62, 64, 255), width=5)
        for bx, by in ((66, 56), (76, 56), (71, 50)):
            _ellipse(d, bx, by, 5.5, 5.5, (248, 212, 86, 255), width=3)
        return _fin(im, w, h)
    else:
        w, h = 156, 200
        im, d = _new(w, h)
        _draw_stem(d, 78, 192, 78, 76, 9)
        _poly(d, _leaf_pts(74, 150, 56, 18, -155), (78, 142, 64, 255), width=5)
        _poly(d, _leaf_pts(82, 144, 56, 18, -25), (96, 166, 76, 255), width=5)
        _poly(d, _leaf_pts(74, 112, 52, 17, -145), (88, 156, 72, 255), width=5)
        _poly(d, _leaf_pts(82, 108, 52, 17, -35), (104, 174, 84, 255), width=5)
        # Star of crimson poinsettia bracts
        for ang in (160, 20, -145, -35, -90):
            _poly(d, _leaf_pts(78, 66, 56, 18, ang), (224, 58, 62, 255), width=5)
        for ang in (-118, -62, 90):
            _poly(d, _leaf_pts(78, 66, 42, 14, ang), (238, 86, 86, 255), width=4)
        for bx, by in ((72, 66), (84, 66), (78, 58), (78, 72)):
            _ellipse(d, bx, by, 6, 6, (248, 214, 82, 255), width=3)
        return _fin(im, w, h)


def _holly_leaf(cx, cy, length, width_v, angle_deg):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    # Spiky scalloped holly leaf outline
    local = [
        (0, 0),
        (length * 0.25, -width_v * 0.85),
        (length * 0.36, -width_v * 0.45),
        (length * 0.56, -width_v * 1.05),
        (length * 0.68, -width_v * 0.52),
        (length * 0.86, -width_v * 0.78),
        (length, 0),
        (length * 0.86, width_v * 0.78),
        (length * 0.68, width_v * 0.52),
        (length * 0.56, width_v * 1.05),
        (length * 0.36, width_v * 0.45),
        (length * 0.25, width_v * 0.85),
    ]
    return [(cx + lx * ca - ly * sa, cy + lx * sa + ly * ca) for lx, ly in local]


def draw_holly(stage: int) -> Image.Image:
    if stage == 0:
        w, h = 92, 74
        im, d = _new(w, h)
        _draw_stem(d, 46, 66, 46, 42, 7)
        _poly(d, _holly_leaf(44, 46, 36, 13, -145), (68, 138, 68, 255), width=4)
        _poly(d, _holly_leaf(48, 46, 36, 13, -35), (86, 160, 82, 255), width=4)
        return _fin(im, w, h)
    elif stage == 1:
        w, h = 142, 138
        im, d = _new(w, h)
        _draw_stem(d, 71, 130, 71, 66, 8)
        _poly(d, _holly_leaf(68, 92, 56, 18, -148), (62, 130, 62, 255), width=5)
        _poly(d, _holly_leaf(74, 92, 56, 18, -32), (82, 156, 78, 255), width=5)
        _poly(d, _holly_leaf(71, 76, 46, 15, -90), (74, 148, 74, 255), width=4)
        _ellipse(d, 71, 78, 8, 8, (228, 56, 56, 255), width=4)
        return _fin(im, w, h)
    else:
        w, h = 152, 198
        im, d = _new(w, h)
        _draw_stem(d, 76, 190, 76, 86, 9)
        _poly(d, _holly_leaf(72, 138, 62, 21, -152), (58, 124, 60, 255), width=5)
        _poly(d, _holly_leaf(80, 134, 62, 21, -28), (78, 152, 76, 255), width=5)
        _poly(d, _holly_leaf(72, 92, 58, 19, -135), (64, 134, 66, 255), width=5)
        _poly(d, _holly_leaf(80, 92, 58, 19, -45), (86, 162, 82, 255), width=5)
        _poly(d, _holly_leaf(76, 82, 54, 17, -90), (74, 148, 74, 255), width=5)
        # Trio of glossy crimson holly berries
        for bx, by in ((66, 94), (86, 94), (76, 78)):
            _ellipse(d, bx, by, 11, 11, (226, 52, 56, 255), width=4)
            _ellipse(d, bx - 3, by - 3, 3.2, 3.2, (255, 195, 195, 255), outline=None, width=0)
        return _fin(im, w, h)


def draw_sunflower(stage: int) -> Image.Image:
    if stage == 0:
        w, h = 90, 72
        im, d = _new(w, h)
        _draw_stem(d, 45, 64, 45, 34, 7)
        _ellipse(d, 32, 34, 14, 9, (124, 184, 86, 255), width=4, rot=0.35)
        _ellipse(d, 58, 34, 14, 9, (138, 196, 96, 255), width=4, rot=-0.35)
        return _fin(im, w, h)
    elif stage == 1:
        w, h = 140, 138
        im, d = _new(w, h)
        _draw_stem(d, 70, 130, 70, 54, 8)
        _poly(d, _leaf_pts(66, 98, 44, 16, -148), (96, 168, 76, 255), width=5)
        _poly(d, _leaf_pts(74, 94, 44, 16, -32), (112, 184, 88, 255), width=5)
        # Closed golden bud
        _ellipse(d, 70, 44, 18, 20, (244, 194, 58, 255), width=5)
        _poly(d, [(54, 50), (70, 62), (86, 50), (78, 66), (62, 66)], (98, 166, 78, 255), width=4)
        return _fin(im, w, h)
    else:
        w, h = 152, 200
        im, d = _new(w, h)
        _draw_stem(d, 76, 192, 76, 78, 9)
        _poly(d, _leaf_pts(72, 148, 52, 19, -146), (92, 162, 74, 255), width=5)
        _poly(d, _leaf_pts(80, 138, 52, 19, -34), (108, 178, 86, 255), width=5)
        # Ring of golden petals
        cx, cy = 76, 62
        for i in range(14):
            a = 2 * math.pi * i / 14
            px = cx + math.cos(a) * 32
            py = cy + math.sin(a) * 32
            _ellipse(d, px, py, 19, 9, (246, 196, 56, 255), width=4, rot=a)
        _ellipse(d, cx, cy, 24, 24, (132, 82, 46, 255), width=5)
        _ellipse(d, cx - 4, cy - 4, 16, 15, (156, 102, 58, 255), outline=None, width=0)
        return _fin(im, w, h)


def draw_tulip(stage: int) -> Image.Image:
    if stage == 0:
        w, h = 90, 72
        im, d = _new(w, h)
        _poly(d, _leaf_pts(44, 66, 48, 9, -108), (104, 174, 82, 255), width=4)
        _poly(d, _leaf_pts(48, 66, 46, 9, -72), (120, 190, 96, 255), width=4)
        return _fin(im, w, h)
    elif stage == 1:
        w, h = 136, 138
        im, d = _new(w, h)
        _draw_stem(d, 68, 130, 68, 52, 8)
        _poly(d, _leaf_pts(64, 126, 64, 14, -124), (96, 166, 78, 255), width=5)
        _poly(d, _leaf_pts(72, 126, 64, 14, -56), (112, 182, 92, 255), width=5)
        _ellipse(d, 68, 44, 16, 22, (242, 124, 134, 255), width=5)
        return _fin(im, w, h)
    else:
        w, h = 144, 200
        im, d = _new(w, h)
        _draw_stem(d, 72, 192, 72, 78, 9)
        _poly(d, _leaf_pts(66, 186, 86, 16, -118), (94, 162, 76, 255), width=5)
        _poly(d, _leaf_pts(78, 186, 84, 16, -62), (112, 182, 92, 255), width=5)
        # Cupped tulip petals
        _ellipse(d, 72, 54, 19, 30, (230, 96, 114, 255), width=5)
        _ellipse(d, 56, 60, 17, 27, (244, 128, 142, 255), width=5, rot=-0.28)
        _ellipse(d, 88, 60, 17, 27, (244, 128, 142, 255), width=5, rot=0.28)
        _ellipse(d, 72, 64, 16, 26, (250, 152, 162, 255), width=5)
        return _fin(im, w, h)


def draw_cactus(stage: int) -> Image.Image:
    if stage == 0:
        w, h = 88, 72
        im, d = _new(w, h)
        _ellipse(d, 44, 46, 22, 20, (112, 178, 108, 255), width=5)
        _ellipse(d, 38, 40, 8, 11, (148, 208, 138, 255), outline=None, width=0)
        return _fin(im, w, h)
    elif stage == 1:
        w, h = 128, 138
        im, d = _new(w, h)
        _ellipse(d, 64, 86, 32, 44, (104, 172, 102, 255), width=5)
        _ellipse(d, 54, 74, 11, 24, (142, 204, 134, 255), outline=None, width=0)
        # Cute cactus spines
        for sx, sy, dx, dy in ((42, 68, -6, -3), (86, 72, 6, -3), (40, 96, -7, 1), (88, 98, 7, 1)):
            d.line([sx * SS, sy * SS, (sx + dx) * SS, (sy + dy) * SS], fill=OUTLINE, width=3 * SS)
        return _fin(im, w, h)
    else:
        w, h = 148, 200
        im, d = _new(w, h)
        # Side arms
        _ellipse(d, 40, 116, 17, 28, (96, 164, 96, 255), width=5, rot=-0.2)
        _ellipse(d, 108, 110, 17, 28, (96, 164, 96, 255), width=5, rot=0.2)
        # Main body
        _ellipse(d, 74, 124, 30, 66, (108, 176, 106, 255), width=5)
        _ellipse(d, 64, 114, 10, 38, (144, 206, 136, 255), outline=None, width=0)
        # Little spines
        for sx, sy, dx, dy in ((50, 92, -6, -3), (98, 96, 6, -3), (48, 138, -7, 1), (100, 142, 7, 1)):
            d.line([sx * SS, sy * SS, (sx + dx) * SS, (sy + dy) * SS], fill=OUTLINE, width=3 * SS)
        # Blooming coral cactus flower on top!
        for a_deg in (-35, 0, 35):
            _ellipse(d, 74 + a_deg * 0.3, 52, 11, 16, (246, 128, 136, 255), width=4, rot=math.radians(a_deg))
        _ellipse(d, 74, 55, 7, 7, (248, 212, 86, 255), width=3)
        return _fin(im, w, h)


# ---------------------------------------------------------------------------
# Christmas Tree (4 twinkling frames, 200px tall spec) + Snowflakes
# ---------------------------------------------------------------------------
def draw_christmas_tree(frame_idx: int) -> Image.Image:
    w, h = 168, 200
    im, d = _new(w, h)
    cx = 84

    # Gift boxes at base
    _poly(d, [(26, 164), (56, 164), (56, 192), (26, 192)], (224, 68, 68, 255), width=4)
    _poly(d, [(38, 164), (44, 164), (44, 192), (38, 192)], (246, 204, 78, 255), outline=None, width=0)
    _poly(d, [(112, 168), (140, 168), (140, 192), (112, 192)], (104, 176, 138, 255), width=4)
    _poly(d, [(123, 168), (129, 168), (129, 192), (123, 192)], (232, 74, 74, 255), outline=None, width=0)

    # Trunk
    _poly(d, [(70, 158), (98, 158), (102, 192), (66, 192)], (134, 88, 52, 255), width=5)

    # Three lush pine tiers (bottom to top)
    tiers = [
        ([(cx, 88), (150, 164), (114, 168), (84, 164), (54, 168), (18, 164)], (64, 136, 72, 255)),
        ([(cx, 54), (136, 122), (106, 126), (84, 122), (62, 126), (32, 122)], (78, 154, 84, 255)),
        ([(cx, 24), (120, 82), (98, 86), (84, 82), (70, 86), (48, 82)], (92, 168, 96, 255)),
    ]
    for pts, col in tiers:
        _poly(d, pts, col, width=5)

    # Subtle snow dusting on tier tips
    snow_patches = [
        [(cx, 24), (96, 42), (84, 38), (72, 42)],
        [(32, 122), (48, 110), (54, 124)],
        [(136, 122), (120, 110), (114, 124)],
        [(18, 164), (36, 152), (42, 166)],
        [(150, 164), (132, 152), (126, 166)],
    ]
    for sp in snow_patches:
        _poly(d, sp, (250, 248, 242, 255), outline=None, width=0)

    # Top golden star
    star_pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = 16 if i % 2 == 0 else 7
        star_pts.append((cx + math.cos(ang) * rad, 20 + math.sin(ang) * rad))
    star_col = (252, 224, 96, 255) if frame_idx % 2 == 0 else (244, 198, 66, 255)
    _poly(d, star_pts, star_col, width=4)

    # Ornaments & twinkling fairy lights
    ornaments = [
        (74, 62, (232, 66, 66, 255)),
        (96, 70, (246, 202, 74, 255)),
        (62, 102, (246, 202, 74, 255)),
        (86, 98, (232, 66, 66, 255)),
        (108, 106, (124, 204, 182, 255)),
        (50, 144, (232, 66, 66, 255)),
        (78, 140, (124, 204, 182, 255)),
        (102, 146, (246, 202, 74, 255)),
        (122, 142, (232, 66, 66, 255)),
    ]
    for idx, (ox, oy, col) in enumerate(ornaments):
        lit = ((idx + frame_idx) % 2 == 0)
        c = col if not lit else tuple(min(255, v + 32) for v in col[:3]) + (255,)
        _ellipse(d, ox, oy, 6.5, 6.5, c, width=3)
        if lit:
            _ellipse(d, ox - 2, oy - 2, 2.2, 2.2, (255, 250, 230, 255), outline=None, width=0)

    return _fin(im, w, h)


# ---------------------------------------------------------------------------
# Arch-Back Hissing Cat Base (Black Cat Template, 3 frames) + Comic Bubbles
# ---------------------------------------------------------------------------
def draw_hiss_cat_base(frame_idx: int) -> Image.Image:
    """Draw an 8-frame KuroCat-inspired expressive arch-back hissing black cat facing RIGHT.

    Frames 0..3 (f01..f04): Smooth build-up from startled crouch -> progressive spine arch,
      5 spiky hackle fur tufts sprouting along the back, slanted angry upper eyelids,
      ears flattening back, and tail curling upward into a puffed '?'.
    Frames 4..7 (f05..f08): Full arched hiss cycle with open fanged mouth, shivering
      hackles, tail bristle sway, and warning paw tension.
    """
    w, h = 292, 260
    im, d = _new(w, h)

    # Arch & tension progression across 8 frames
    arch_curve = [0.22, 0.52, 0.82, 1.00, 1.00, 1.03, 0.98, 1.01]
    arch = arch_curve[frame_idx]
    hackle_s = [0.10, 0.45, 0.85, 1.00, 1.00, 1.08, 0.96, 1.05][frame_idx]
    eye_anger = [0.25, 0.60, 0.90, 1.00, 1.00, 1.00, 1.00, 1.00][frame_idx]
    mouth_open = [0.0, 0.15, 0.45, 0.85, 1.00, 0.92, 1.00, 0.88][frame_idx]
    tail_wag = [0.0, -3.0, -5.0, -2.0, 2.0, -4.0, 3.0, -2.0][frame_idx]
    body_jitter_y = [0.0, -1.5, -3.0, -4.0, -4.0, -6.0, -3.0, -5.0][frame_idx]

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)
    ear_mint = (125, 211, 168, 255)
    straw_col = (241, 201, 125, 255)
    straw_band = (220, 168, 86, 255)

    # 1) Expressive S-hook puffed tail (merged into body seamlessly)
    tail_lift = 32.0 * arch
    tail_poly = _catmull_rom([
        (86, 166 - 20 * arch),
        (66, 154 - 18 * arch),
        (52, 126 - tail_lift * 0.55 + tail_wag),
        (48, 92 - tail_lift * 0.75 + tail_wag),
        (60, 68 - tail_lift * 0.6 + tail_wag * 1.3),
        (68, 56 - tail_lift * 0.6 + tail_wag * 1.3),
        (54, 48 - tail_lift * 0.6 + tail_wag * 1.3),
        (34, 64 - tail_lift * 0.75 + tail_wag),
        (27, 98 - tail_lift * 0.8 + tail_wag),
        (34, 138 - tail_lift * 0.55 + tail_wag),
        (52, 170 - 16 * arch),
        (78, 182 - 16 * arch),
    ], 6)

    # 2) Natural bent digitigrade legs (shorter, chubbier matching crawl/f01.png!)
    paw_lift = max(0.0, arch - 0.6) * (9.0 if frame_idx in (4, 6) else 2.5)
    far_hind = _catmull_rom([(98, 166), (110, 184), (108, 214), (120, 222), (100, 224), (92, 190)], 6)
    near_hind = _catmull_rom([(66, 160 - 10 * arch), (84, 176), (80, 214), (94, 224), (68, 225), (60, 192)], 6)
    far_fore = _catmull_rom([(162, 162), (174, 190), (186, 218 - paw_lift * 0.4), (172, 224 - paw_lift * 0.4), (158, 192)], 6)
    near_fore = _catmull_rom([(142, 162), (152, 192), (160, 218 - paw_lift), (142, 225 - paw_lift), (134, 190)], 6)

    # 3) Smooth progressive arched back spine + 5 KuroCat-style seamless hackle fur tufts!
    arch_peak_y = 138 - 44 * arch + body_jitter_y
    torso_poly = _catmull_rom([
        (64, 180),
        (62, 146 - 16 * arch),
        (78, arch_peak_y + 16),
        (104, arch_peak_y),
        (134, arch_peak_y + 4),
        (164, 128 - 10 * arch + body_jitter_y),
        (172, 170),
        (132, 174 - 10 * arch),
        (94, 176 - 8 * arch),
    ], 8)

    hackle_polys = []
    if hackle_s > 0.12:
        for hx, hy, span, rise in (
            (132, arch_peak_y + 6, 14, 17),
            (116, arch_peak_y + 1, 16, 21),
            (100, arch_peak_y + 1, 15, 20),
            (85, arch_peak_y + 7, 13, 16),
            (73, arch_peak_y + 16, 11, 12),
        ):
            rl = rise * hackle_s
            hackle_polys.append([
                (hx + span * 0.45, hy + 10),
                (hx - span * 0.20, hy - rl * 0.45),
                (hx - span * 0.92, hy - rl),
                (hx - span * 0.60, hy + 10),
            ])

    # Draw far legs first (behind body)
    _poly(d, far_hind, fur_col, width=5)
    _poly(d, far_fore, fur_col, width=5)

    # Outline pass for tail + torso + hackles + near legs (creates ONE unified outer contour!)
    for poly_pts in [tail_poly, torso_poly, near_hind, near_fore] + hackle_polys:
        _poly(d, poly_pts, fur_col, outline=OUTLINE, width=5)
    # Seamless fill pass on top so hackles & thighs have NO internal seams!
    for poly_pts in [tail_poly, torso_poly, near_hind, near_fore] + hackle_polys:
        _poly(d, poly_pts, fur_col, outline=None, width=0)

    # 4) Mint sweater across chest & shoulders (with knit collar/hem ribs)
    sw_ctrl = [
        (114, arch_peak_y + 8),
        (146, arch_peak_y + 10),
        (178, 128 - 8 * arch + body_jitter_y),
        (174, 176),
        (134, 178 - 8 * arch),
        (110, 152),
    ]
    _poly(d, _catmull_rom(sw_ctrl, 8), sweater_col, width=5)
    for rx in range(132, 170, 9):
        d.line([rx * SS, 166 * SS, (rx + 2) * SS, 174 * SS], fill=sweater_rib, width=2 * SS)
    # Re-draw near foreleg top seamlessly over sweater edge if needed? No, sweater covers shoulder nicely,
    # just draw near foreleg cleanly emerging from sleeve!
    _poly(d, near_fore, fur_col, outline=OUTLINE, width=4)

    # 6) Chubby 3/4-turned head tucked forward, airplane ears pinning back progressively
    hcx = 194 + 5 * arch
    hcy = 128 + 8 * arch + body_jitter_y * 0.6
    ear_pin = 16 * arch

    # Far ear (angled back)
    _poly(d, _catmull_rom([(162, hcy - 22), (140 - ear_pin, hcy - 54 + ear_pin * 0.6), (178, hcy - 40)], 6), fur_col, width=5)
    _poly(d, _catmull_rom([(162, hcy - 26), (148 - ear_pin * 0.8, hcy - 47 + ear_pin * 0.5), (173, hcy - 37)], 5), ear_mint, outline=None, width=0)

    # Round chubby head
    _ellipse(d, hcx, hcy, 50, 42, fur_col, width=5)

    # Near ear (airplane ear pinning outward/back)
    _poly(d, _catmull_rom([(168, hcy - 18), (136 - ear_pin, hcy - 48 + ear_pin * 0.8), (182, hcy - 36)], 6), fur_col, width=5)
    _poly(d, _catmull_rom([(168, hcy - 22), (145 - ear_pin * 0.8, hcy - 43 + ear_pin * 0.7), (177, hcy - 33)], 5), ear_mint, outline=None, width=0)

    # 7) Straw hat tilted slightly backward on head
    hat_cy = hcy - 36
    _ellipse(d, hcx - 3, hat_cy, 72, 15, straw_col, width=5, rot=-0.12)
    dome = _catmull_rom([
        (hcx - 40, hat_cy),
        (hcx - 32, hat_cy - 34),
        (hcx - 4, hat_cy - 40),
        (hcx + 26, hat_cy - 32),
        (hcx + 34, hat_cy),
    ], 8)
    _poly(d, dome, straw_col, width=5)
    _stroke_curve(d, [(hcx - 38, hat_cy - 3), (hcx + 33, hat_cy - 2)], thick=6, fill=straw_band, outline=None, outline_w=0)

    # 8) Big expressive cream sclera (closed round outline!) + sharp slit pupils + slanted angry brow inside eye arc!
    for ex, ey, rx, ry, side in ((hcx - 8, hcy - 1, 16, 17, 1), (hcx + 26, hcy - 2, 14, 16, -1)):
        # Draw white sclera with dark brown outline
        _ellipse(d, ex, ey, rx, ry, (250, 245, 232, 255), width=4)
        pw = rx * (0.58 - 0.16 * eye_anger)
        ph = ry * (0.76 - 0.06 * eye_anger)
        _ellipse(d, ex + 2, ey + 4, pw, ph * 0.88, (16, 16, 16, 255), outline=None, width=0)
        # Draw slanted angry eyelid strictly INSIDE top of eye ellipse (follows curved upper rim, zero boxy overhang!)
        if eye_anger > 0.12:
            drop_in = 10 * eye_anger
            drop_out = 2 * eye_anger
            lid = []
            # Upper arc along inside of sclera ellipse (top half)
            for k in range(13):
                ang = math.pi + math.pi * k / 12.0  # pi .. 2*pi (left -> top -> right)
                lid.append((ex + (rx - 1) * math.cos(ang), ey + (ry - 1) * math.sin(ang)))
            # Slanted lower eyelid edge inward toward nose
            if side == 1:
                lid.append((ex + rx - 1, ey - ry + drop_in + 4))
                lid.append((ex - rx + 1, ey - ry + drop_out + 2))
            else:
                lid.append((ex + rx - 1, ey - ry + drop_out + 2))
                lid.append((ex - rx + 1, ey - ry + drop_in + 4))
            _poly(d, lid, fur_col, outline=None, width=0)
            # Crisp slanted brow line right along the eyelid cut
            p_l = (ex - rx + 1, ey - ry + (drop_out + 2 if side == 1 else drop_in + 4))
            p_r = (ex + rx - 1, ey - ry + (drop_in + 4 if side == 1 else drop_out + 2))
            _stroke_curve(d, [p_l, p_r], thick=4, fill=OUTLINE, outline=None, outline_w=0)
            # Re-stroke outer upper sclera rim cleanly
            d.arc([(ex - rx) * SS, (ey - ry) * SS, (ex + rx) * SS, (ey + ry) * SS], 180, 360, fill=OUTLINE, width=4 * SS)

    # 9) Cute little nose + progressive open hissing mouth with tiny fangs
    _ellipse(d, hcx + 12, hcy + 10, 4, 2.5, (42, 24, 18, 255), outline=None, width=0)
    if mouth_open < 0.25:
        # Tight tense grimace
        _stroke_curve(d, [(hcx + 4, hcy + 19), (hcx + 12, hcy + 16), (hcx + 20, hcy + 19)], thick=3, fill=OUTLINE, outline=None, outline_w=0)
    else:
        mh = 4 + 8 * mouth_open
        mw = 9 + 5 * mouth_open
        _ellipse(d, hcx + 12, hcy + 21, mw, mh, (224, 92, 98, 255), width=4)
        if mouth_open > 0.55:
            _poly(d, [(hcx + 4, hcy + 14), (hcx + 7.5, hcy + 21), (hcx + 11, hcy + 14)], (252, 248, 240, 255), outline=OUTLINE, width=2)
            _poly(d, [(hcx + 14, hcy + 14), (hcx + 17.5, hcy + 21), (hcx + 21, hcy + 14)], (252, 248, 240, 255), outline=OUTLINE, width=2)

    return _fin(im, w, h)


def draw_comic_bubble(kind: str) -> Image.Image:
    w, h = 104, 80
    im, d = _new(w, h)
    # Spiky cartoon burst bubble
    cx, cy = 52, 40
    pts = []
    for i in range(16):
        ang = 2 * math.pi * i / 16
        rx = 44 if i % 2 == 0 else 32
        ry = 32 if i % 2 == 0 else 22
        pts.append((cx + math.cos(ang) * rx, cy + math.sin(ang) * ry))
    fill = (255, 248, 234, 255) if kind != "shock" else (255, 236, 186, 255)
    _poly(d, pts, fill, width=4)
    txt = {"hiss1": "哈!", "hiss2": "嘶~!", "shock": "!?"}[kind]
    col = (212, 58, 54, 255) if kind != "shock" else (74, 46, 30, 255)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 24 * SS)
    except Exception:
        font = ImageFont.load_default()
    bbox = d.textbbox((0, 0), txt, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((cx * SS - tw / 2, cy * SS - th / 2 - 4 * SS), txt, fill=col, font=font)
    return _fin(im, w, h)


def main():
    proj = r"d:\Antigravity\window-gardener"
    plants_dir = os.path.join(proj, "assets", "plants")
    os.makedirs(plants_dir, exist_ok=True)
    new_plants = [
        draw_poinsettia,  # sp 3: p10..p12
        draw_holly,       # sp 4: p13..p15
        draw_sunflower,   # sp 5: p16..p18
        draw_tulip,       # sp 6: p19..p21
        draw_cactus,      # sp 7: p22..p24
    ]
    idx = 10
    for fn in new_plants:
        for st in range(3):
            fn(st).save(os.path.join(plants_dir, f"p{idx}.png"))
            idx += 1

    xmas_dir = os.path.join(proj, "assets", "christmas")
    os.makedirs(xmas_dir, exist_ok=True)
    for fi in range(4):
        draw_christmas_tree(fi).save(os.path.join(xmas_dir, f"tree_f{fi+1:02d}.png"))

    for kind in ("hiss1", "hiss2", "shock"):
        draw_comic_bubble(kind).save(os.path.join(xmas_dir, f"bubble_{kind}.png"))

    # Generate base_cat/hiss/f01..f08 and recolor into all breeds + outfits!
    hiss_base = os.path.join(proj, "assets", "base_cat", "hiss")
    os.makedirs(hiss_base, exist_ok=True)
    for fi in range(8):
        draw_hiss_cat_base(fi).save(os.path.join(hiss_base, f"f{fi+1:02d}.png"))

    import sys
    sys.path.insert(0, os.path.join(proj, "tools"))
    from generate_cats import BREEDS, apply_breed_and_outfit
    for breed in BREEDS:
        for outfit_key, xm in (("normal", False), ("xmas", True)):
            dst_hiss = os.path.join(proj, "assets", "cats", breed, outfit_key, "hiss")
            os.makedirs(dst_hiss, exist_ok=True)
            for fi in range(8):
                fn = f"f{fi+1:02d}.png"
                im = Image.open(os.path.join(hiss_base, fn))
                if breed == "black" and not xm:
                    out = im.convert("RGBA")
                else:
                    out = apply_breed_and_outfit(im, breed, xm, "hiss")
                out.save(os.path.join(dst_hiss, fn))

    print("Generated all new plants, Christmas tree, bubbles, and hiss animations!")


if __name__ == "__main__":
    main()
