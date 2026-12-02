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
        w_px = max(1, int(round(width * SS)))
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
def _fur_tuft_pts(x0, y0, x1, y1, nx_dir, ny_dir, height, steps=6):
    """Build organic curved fur tuft spike with slight hook curve."""
    pts = [(x0, y0)]
    mx = (x0 + x1) * 0.5 + nx_dir * height
    my = (y0 + y1) * 0.5 + ny_dir * height
    pts.append(((x0 + mx) * 0.5 + nx_dir * height * 0.15, (y0 + my) * 0.5 + ny_dir * height * 0.15))
    pts.append((mx, my))
    pts.append(((x1 + mx) * 0.5 - nx_dir * height * 0.08, (y1 + my) * 0.5 - ny_dir * height * 0.08))
    pts.append((x1, y1))
    return pts


def draw_hiss_cat_base(frame_idx: int) -> Image.Image:
    """Draw an 8-frame KuroCat-inspired expressive arch-back puffed-up hissing cat facing RIGHT.

    Frames 0..3 (f01..f04): Coil anticipation (f01) -> explosive upward spring & giant 1.32x puff-up
      with curved organic hackles, shaggy bottle-brush tail, puffed cheeks, and pinned ears.
    Frames 4..7 (f05..f08): Dynamic warning hiss cycle with alternating raised swatting forepaw,
      breathing arch surge, shivering fur tufts, fanged mouth & curled hissing tongue.
    """
    w, h = 368, 328
    im, d = _new(w, h)

    # f01=low coil anticipation -> f02 spring up -> f03 peak burst -> f04 settle arch -> f05..f08 dynamic cycle
    arch_curve = [0.18, 0.62, 0.96, 1.00, 1.04, 0.97, 1.06, 0.99]
    arch = arch_curve[frame_idx]
    coil_y = [10.0, -4.0, -10.0, -3.0, -5.0, 2.0, -8.0, 0.0][frame_idx]
    hackle_s = [0.20, 0.68, 0.98, 1.00, 1.06, 0.95, 1.10, 0.98][frame_idx]
    eye_anger = [0.22, 0.68, 0.96, 1.00, 1.00, 1.00, 1.00, 1.00][frame_idx]
    mouth_open = [0.05, 0.35, 0.85, 0.95, 1.00, 0.82, 1.00, 0.86][frame_idx]
    tail_wag = [0.0, -5.0, -8.0, 2.0, -6.0, 5.0, -7.0, 4.0][frame_idx]
    swat_lift = [0.0, 4.0, 10.0, 6.0, 26.0, 4.0, 32.0, 8.0][frame_idx]
    puff = 1.0 + 0.28 * arch
    ground_y = 314

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)
    ear_mint = (125, 211, 168, 255)
    straw_col = (241, 201, 125, 255)
    straw_band = (220, 168, 86, 255)

    # 1) Shaggy bottle-brush puffed tail (core + organic bristles around curve!)
    tail_lift = 62.0 * arch
    tb = 15.0 * puff
    t_base_y = 216 - 42 * arch + coil_y * 0.6
    tail_core = _catmull_rom([
        (102, t_base_y),
        (74, t_base_y - 14),
        (54, t_base_y - 54 - tail_lift * 0.4 + tail_wag),
        (52, 102 - tail_lift * 0.65 + tail_wag),
        (76, 74 - tail_lift * 0.55 + tail_wag * 1.2),
        (86 - tb * 0.3, 56 - tail_lift * 0.55 + tail_wag * 1.2),
        (54 - tb * 0.6, 48 - tail_lift * 0.55 + tail_wag * 1.2),
        (26 - tb * 0.5, 76 - tail_lift * 0.68 + tail_wag),
        (18 - tb * 0.4, 124 - tail_lift * 0.68 + tail_wag),
        (30 - tb * 0.2, 180 - tail_lift * 0.42 + tail_wag),
        (58, t_base_y + 16),
        (94, t_base_y + 24),
    ], 6)
    tail_spurs = []
    if arch > 0.35:
        spur_pts = [
            (22 - tb * 0.4, 124 - tail_lift * 0.68 + tail_wag, -1.0, -0.2, 15 * arch),
            (24 - tb * 0.5, 90 - tail_lift * 0.68 + tail_wag, -0.9, -0.5, 16 * arch),
            (46 - tb * 0.5, 52 - tail_lift * 0.55 + tail_wag * 1.1, -0.4, -0.9, 15 * arch),
            (32 - tb * 0.2, 160 - tail_lift * 0.5 + tail_wag, -0.9, 0.2, 13 * arch),
        ]
        for sx, sy, nx_d, ny_d, sh in spur_pts:
            tail_spurs.append(_fur_tuft_pts(sx - 4, sy + 10, sx + 4, sy - 10, nx_d, ny_d, sh))

    # 2) Rigid braced legs + animated threatening swat forepaw (f05, f07 lift paw toward opponent!)
    leg_top_y = 228 - 28 * arch + coil_y * 0.5
    far_hind = _catmull_rom([(116, leg_top_y), (132, 260), (128, ground_y - 10), (144, ground_y - 2), (116, ground_y), (108, 258)], 6)
    near_hind = _catmull_rom([(74, leg_top_y - 8), (98, 252), (94, ground_y - 10), (114, ground_y), (78, ground_y + 1), (68, 256)], 6)
    far_fore = _catmull_rom([(198, leg_top_y - 2), (216, 258), (228, ground_y - 6), (206, ground_y), (190, 256)], 6)
    near_fore = _catmull_rom([
        (172, leg_top_y - 4),
        (188 + swat_lift * 0.55, 256 - swat_lift * 0.8),
        (198 + swat_lift * 1.15, ground_y - 8 - swat_lift * 1.25),
        (172 + swat_lift * 1.05, ground_y - swat_lift * 1.10),
        (160, 254 - swat_lift * 0.35),
    ], 6)

    # 3) High puffed Halloween-cat arched spine + curved flame hackles!
    arch_peak_y = 176 - 78 * arch + coil_y
    torso_poly = _catmull_rom([
        (72, 238 - 18 * arch + coil_y * 0.5),
        (70, 186 - 34 * arch + coil_y * 0.7),
        (90, arch_peak_y + 22),
        (126, arch_peak_y),
        (168, arch_peak_y + 6),
        (206, 164 - 20 * arch + coil_y * 0.7),
        (216, 224 - 14 * arch + coil_y * 0.4),
        (164, 228 - 26 * arch + coil_y * 0.5),
        (110, 232 - 20 * arch + coil_y * 0.5),
    ], 8)

    hackle_polys = []
    if hackle_s > 0.14:
        for hx, hy, ang, rise in (
            (178, arch_peak_y + 11, -1.05, 24),
            (158, arch_peak_y + 3,  -1.25, 31),
            (136, arch_peak_y + 1,  -1.45, 34),
            (114, arch_peak_y + 4,  -1.65, 31),
            (96,  arch_peak_y + 13, -1.90, 25),
            (82,  arch_peak_y + 26, -2.15, 19),
        ):
            rl = rise * hackle_s
            tx_d, ty_d = math.cos(ang), math.sin(ang)
            px_d, py_d = -ty_d * 10.0, tx_d * 10.0
            hackle_polys.append([
                (hx - px_d, hy - py_d),
                (hx + tx_d * rl * 0.55 - px_d * 0.35, hy + ty_d * rl * 0.55 - py_d * 0.35),
                (hx + tx_d * rl, hy + ty_d * rl),
                (hx + tx_d * rl * 0.45 + px_d * 0.45, hy + ty_d * rl * 0.45 + py_d * 0.45),
                (hx + px_d, hy + py_d),
            ])

    # Far legs behind body
    _poly(d, far_hind, fur_col, width=5)
    _poly(d, far_fore, fur_col, width=5)

    # Unified outer outline pass + clean fill pass across tail, torso, hackles, near legs
    all_shapes = [tail_core, torso_poly, near_hind, near_fore] + hackle_polys + tail_spurs
    for poly_pts in all_shapes:
        _poly(d, poly_pts, fur_col, outline=OUTLINE, width=5)
    for poly_pts in all_shapes:
        _poly(d, poly_pts, fur_col, outline=None, width=0)

    # 4) Knitted mint sweater stretched across arched shoulders/chest
    sw_ctrl = [
        (138, arch_peak_y + 12),
        (180, arch_peak_y + 14),
        (220, 164 - 18 * arch + coil_y * 0.7),
        (216, 228 - 14 * arch + coil_y * 0.4),
        (162, 232 - 20 * arch + coil_y * 0.5),
        (132, 196 - 14 * arch + coil_y * 0.5),
    ]
    _poly(d, _catmull_rom(sw_ctrl, 8), sweater_col, width=5)
    for rx in range(158, 212, 10):
        d.line([rx * SS, (216 - 16 * arch + coil_y * 0.4) * SS, (rx + 2) * SS, (225 - 16 * arch + coil_y * 0.4) * SS], fill=sweater_rib, width=2 * SS)
    _poly(d, near_fore, fur_col, outline=OUTLINE, width=5)

    # 5) Puffed furious head + shaggy cheek ruffs + pinned airplane ears + detailed straw hat
    hcx = 244 + 8 * arch
    hcy = 160 + 4 * arch + coil_y * 0.7
    ear_pin = 20 * arch

    _poly(d, _catmull_rom([(204, hcy - 28), (174 - ear_pin, hcy - 68 + ear_pin * 0.6), (224, hcy - 50)], 6), fur_col, width=5)
    _poly(d, _catmull_rom([(204, hcy - 32), (184 - ear_pin * 0.8, hcy - 58 + ear_pin * 0.5), (218, hcy - 46)], 5), ear_mint, outline=None, width=0)

    head_rx = 60 + 7 * arch
    head_ry = 49 + 5 * arch
    _ellipse(d, hcx, hcy, head_rx, head_ry, fur_col, width=5)
    if arch > 0.35:
        for cy_off, tip_dx in ((4, -18), (19, -15), (32, -10)):
            _poly(d, [(hcx - head_rx + 10, hcy + cy_off - 8), (hcx - head_rx + tip_dx * arch, hcy + cy_off), (hcx - head_rx + 12, hcy + cy_off + 8)], fur_col, width=4)
        _ellipse(d, hcx, hcy, head_rx - 2, head_ry - 2, fur_col, outline=None, width=0)

    _poly(d, _catmull_rom([(212, hcy - 24), (170 - ear_pin, hcy - 60 + ear_pin * 0.8), (230, hcy - 44)], 6), fur_col, width=5)
    _poly(d, _catmull_rom([(212, hcy - 28), (182 - ear_pin * 0.8, hcy - 53 + ear_pin * 0.7), (224, hcy - 41)], 5), ear_mint, outline=None, width=0)

    # Straw hat with warm rim shading
    hat_cy = hcy - 44
    _ellipse(d, hcx - 3, hat_cy, 85, 18, straw_col, width=5, rot=-0.12)
    dome = _catmull_rom([
        (hcx - 48, hat_cy),
        (hcx - 38, hat_cy - 40),
        (hcx - 4, hat_cy - 48),
        (hcx + 32, hat_cy - 38),
        (hcx + 42, hat_cy),
    ], 8)
    _poly(d, dome, straw_col, width=5)
    _stroke_curve(d, [(hcx - 46, hat_cy - 3), (hcx + 40, hat_cy - 2)], thick=7, fill=straw_band, outline=None, outline_w=0)

    # Wide sclera + sharp vertical slit pupils + furious curved eyelid brow
    for ex, ey, rx, ry, side in ((hcx - 10, hcy - 2, 18.5, 19.5, 1), (hcx + 31, hcy - 3, 17.5, 19.0, -1)):
        _ellipse(d, ex, ey, rx, ry, (250, 245, 232, 255), width=4)
        pw = rx * (0.58 - 0.22 * eye_anger)
        ph = ry * (0.80 - 0.04 * eye_anger)
        _ellipse(d, ex + 2, ey + 4, pw, ph * 0.90, (16, 16, 16, 255), outline=None, width=0)
        # Sharp white eye glint!
        _ellipse(d, ex - 1, ey - 1, 2.8, 2.8, (255, 252, 245, 255), outline=None, width=0)
        if eye_anger > 0.12:
            drop_in = 13 * eye_anger
            drop_out = 2.5 * eye_anger
            lid = []
            for k in range(13):
                ang = math.pi + math.pi * k / 12.0
                lid.append((ex + (rx - 1) * math.cos(ang), ey + (ry - 1) * math.sin(ang)))
            if side == 1:
                lid.append((ex + rx - 1, ey - ry + drop_in + 4))
                lid.append((ex - rx + 1, ey - ry + drop_out + 2))
            else:
                lid.append((ex + rx - 1, ey - ry + drop_out + 2))
                lid.append((ex - rx + 1, ey - ry + drop_in + 4))
            _poly(d, lid, fur_col, outline=None, width=0)
            p_l = (ex - rx + 1, ey - ry + (drop_out + 2 if side == 1 else drop_in + 4))
            p_r = (ex + rx - 1, ey - ry + (drop_in + 4 if side == 1 else drop_out + 2))
            _stroke_curve(d, [p_l, p_r], thick=4.8, fill=OUTLINE, outline=None, outline_w=0)
            d.arc([(ex - rx) * SS, (ey - ry) * SS, (ex + rx) * SS, (ey + ry) * SS], 180, 360, fill=OUTLINE, width=4 * SS)

    # Wrinkled nose + wide pink hissing mouth, tongue & sharp upper+lower fangs
    _ellipse(d, hcx + 15, hcy + 12, 4.8, 3.0, (42, 24, 18, 255), outline=None, width=0)
    if mouth_open < 0.25:
        _stroke_curve(d, [(hcx + 5, hcy + 22), (hcx + 15, hcy + 18), (hcx + 25, hcy + 22)], thick=3.5, fill=OUTLINE, outline=None, outline_w=0)
    else:
        mh = 5.5 + 10.0 * mouth_open
        mw = 11.5 + 6.5 * mouth_open
        _ellipse(d, hcx + 15, hcy + 25, mw, mh, (224, 92, 98, 255), width=4)
        _ellipse(d, hcx + 15, hcy + 29, mw * 0.62, mh * 0.48, (245, 138, 142, 255), outline=None, width=0)
        if mouth_open > 0.45:
            _poly(d, [(hcx + 5, hcy + 17), (hcx + 9.5, hcy + 26), (hcx + 14, hcy + 17)], (252, 248, 240, 255), outline=OUTLINE, width=2)
            _poly(d, [(hcx + 17, hcy + 17), (hcx + 21.5, hcy + 26), (hcx + 26, hcy + 17)], (252, 248, 240, 255), outline=OUTLINE, width=2)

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


def _draw_cat_head_hat(d, hcx: float, hcy: float, ear_droop: float = 0.0,
                       eye_mode: str = "open", mouth_mode: str = "smile",
                       mouth_scale: float = 1.0, hat_tilt: float = -0.06,
                       front_facing: bool = False):
    """Shared cat head, ears, straw hat, eyes, and expressions for new actions."""
    fur_col = (28, 28, 28, 255)
    ear_mint = (125, 211, 168, 255)
    straw_col = (241, 201, 125, 255)
    straw_band = (220, 168, 86, 255)

    # Far & near ears (matching reference proportions)
    ed = ear_droop * 12.0
    if front_facing:
        ear_l = _catmull_rom([(hcx - 42, hcy - 18), (hcx - 46 - ed, hcy - 54 + ed * 0.7), (hcx - 16, hcy - 36)], 6)
        ear_r = _catmull_rom([(hcx + 16, hcy - 36), (hcx + 46 + ed, hcy - 54 + ed * 0.7), (hcx + 42, hcy - 18)], 6)
        _poly(d, ear_l, fur_col, width=5)
        _poly(d, ear_r, fur_col, width=5)
        _poly(d, _catmull_rom([(hcx - 38, hcy - 22), (hcx - 41 - ed * 0.7, hcy - 47 + ed * 0.6), (hcx - 21, hcy - 35)], 5), ear_mint, outline=None, width=0)
        _poly(d, _catmull_rom([(hcx + 21, hcy - 35), (hcx + 41 + ed * 0.7, hcy - 47 + ed * 0.6), (hcx + 38, hcy - 22)], 5), ear_mint, outline=None, width=0)
    else:
        ear_f = _catmull_rom([(hcx - 18, hcy - 28), (hcx - 38 - ed, hcy - 58 + ed * 0.6), (hcx + 2, hcy - 42)], 6)
        _poly(d, ear_f, fur_col, width=5)
        _poly(d, _catmull_rom([(hcx - 16, hcy - 31), (hcx - 32 - ed * 0.7, hcy - 51 + ed * 0.5), (hcx - 2, hcy - 39)], 5), ear_mint, outline=None, width=0)

    # Chubby round head
    _ellipse(d, hcx, hcy, 51, 43, fur_col, width=5)

    if not front_facing:
        ear_n = _catmull_rom([(hcx - 34, hcy - 16), (hcx - 52 - ed, hcy - 48 + ed * 0.7), (hcx - 16, hcy - 36)], 6)
        _poly(d, ear_n, fur_col, width=5)
        _poly(d, _catmull_rom([(hcx - 32, hcy - 20), (hcx - 44 - ed * 0.7, hcy - 43 + ed * 0.6), (hcx - 20, hcy - 33)], 5), ear_mint, outline=None, width=0)

    # Straw hat resting snugly between ears
    hat_cy = hcy - 37
    _ellipse(d, hcx + (0 if front_facing else -2), hat_cy, 73, 15, straw_col, width=5, rot=hat_tilt)
    dome = _catmull_rom([
        (hcx - 40, hat_cy),
        (hcx - 32, hat_cy - 34),
        (hcx - 2, hat_cy - 40),
        (hcx + 28, hat_cy - 32),
        (hcx + 36, hat_cy),
    ], 8)
    _poly(d, dome, straw_col, width=5)
    _stroke_curve(d, [(hcx - 38, hat_cy - 2), (hcx + 34, hat_cy - 2)], thick=6, fill=straw_band, outline=None, outline_w=0)

    # Eyes
    eye_specs = (
        ((hcx - 20, hcy + 1, 15, 16), (hcx + 20, hcy + 1, 15, 16))
        if front_facing else
        ((hcx - 4, hcy, 15.5, 16.5), (hcx + 28, hcy - 1, 13.5, 15.5))
    )
    for idx_e, (ex, ey, rx, ry) in enumerate(eye_specs):
        if eye_mode in ("open", "excited"):
            _ellipse(d, ex, ey, rx, ry, (250, 245, 232, 255), width=4)
            prx = rx * (0.76 if eye_mode == "excited" else 0.66)
            pry = ry * (0.80 if eye_mode == "excited" else 0.72)
            ox = 0.0 if front_facing else 2.5
            _ellipse(d, ex + ox, ey + 1.5, prx, pry, (16, 16, 16, 255), outline=None, width=0)
            if eye_mode == "excited":
                _ellipse(d, ex + ox - 3, ey - 3, 3.2, 3.2, (250, 245, 232, 255), outline=None, width=0)
        elif eye_mode == "happy":
            # Happy curved upward squint '^ ^'
            arc = [(ex - rx * 0.72, ey + 4), (ex - rx * 0.25, ey - 5), (ex + rx * 0.25, ey - 5), (ex + rx * 0.72, ey + 4)]
            _stroke_curve(d, arc, thick=4.2, fill=OUTLINE, outline=None, outline_w=0)
        elif eye_mode == "tight":
            # Tight '> <' squeeze during yawn
            sgn = 1.0 if idx_e == 0 else -1.0
            pts = [(ex - sgn * rx * 0.55, ey - 5), (ex + sgn * rx * 0.50, ey + 1), (ex - sgn * rx * 0.55, ey + 6)]
            _stroke_curve(d, pts, thick=4.2, fill=OUTLINE, outline=None, outline_w=0)
        elif eye_mode == "half":
            _ellipse(d, ex, ey + 2, rx * 0.9, ry * 0.72, (250, 245, 232, 255), width=4)
            _ellipse(d, ex + (0 if front_facing else 2), ey + 3, rx * 0.56, ry * 0.45, (16, 16, 16, 255), outline=None, width=0)
            _poly(d, [(ex - rx, ey - ry), (ex + rx, ey - ry), (ex + rx, ey + 1), (ex - rx, ey + 1)], fur_col, outline=None, width=0)
            _stroke_curve(d, [(ex - rx * 0.85, ey + 1), (ex + rx * 0.85, ey + 1)], thick=4, fill=OUTLINE, outline=None, outline_w=0)

    # Nose + Mouth
    nx = hcx if front_facing else hcx + 14
    ny = hcy + 12
    _ellipse(d, nx, ny, 4.2, 2.6, (42, 24, 18, 255), outline=None, width=0)
    if mouth_mode == "smile":
        _stroke_curve(d, [(nx - 7, ny + 6), (nx - 2, ny + 9), (nx, ny + 5), (nx + 2, ny + 9), (nx + 7, ny + 6)], thick=2.6, fill=OUTLINE, outline=None, outline_w=0)
    elif mouth_mode == "o":
        s = mouth_scale
        _ellipse(d, nx, ny + 9, 6.5 * s, 6.5 * s, (224, 92, 98, 255), width=3.5)
    elif mouth_mode == "yawn":
        s = mouth_scale
        _ellipse(d, nx, ny + 11, 11.5 * s, 14.5 * s, (224, 92, 98, 255), width=4)
        _ellipse(d, nx, ny + 16, 7.5 * s, 6.5 * s, (245, 136, 140, 255), outline=None, width=0)


def draw_stretch_cat_base(frame_idx: int) -> Image.Image:
    """6-frame cozy cat bow-stretch (butt lifted high, chest & paws stretched forward)."""
    w, h = 296, 244
    im, d = _new(w, h)
    # t = stretch depth across 6 frames
    k_stretch = [0.18, 0.62, 1.00, 0.96, 0.56, 0.15][frame_idx]
    eye_mode = "open" if frame_idx in (0, 5) else ("half" if frame_idx in (1, 4) else "happy")

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)

    rump_y = 148 - 22 * k_stretch
    chest_y = 160 + 28 * k_stretch
    ground_y = 228

    # Upright curved tail waving gently at top-left
    tail_wag = [0, -4, -6, 3, 2, 0][frame_idx]
    tail_poly = _catmull_rom([
        (68, rump_y + 18), (44, rump_y - 4), (32, rump_y - 46 + tail_wag),
        (46, rump_y - 78 + tail_wag), (66, rump_y - 72 + tail_wag),
        (54, rump_y - 42 + tail_wag), (58, rump_y - 4), (82, rump_y + 22),
    ], 6)

    # Tall hind legs planted at left
    far_hind = _catmull_rom([(88, rump_y + 22), (96, 198), (94, ground_y - 4), (112, ground_y), (86, ground_y + 2), (76, 194)], 6)
    near_hind = _catmull_rom([(64, rump_y + 18), (68, 196), (68, ground_y - 2), (90, ground_y + 2), (58, ground_y + 3), (52, 192)], 6)

    # Long bowed torso dipping from high rump down to resting chest
    torso_poly = _catmull_rom([
        (58, rump_y + 34), (62, rump_y + 4), (92, rump_y - 6),
        (134, rump_y + 16 + 22 * k_stretch), (174, chest_y - 10),
        (182, chest_y + 26), (132, chest_y + 26 - 10 * k_stretch), (88, rump_y + 46),
    ], 8)

    # Stretched forelegs extending rightward along sill
    paw_ext = 48 * k_stretch
    far_fore = _catmull_rom([
        (168, chest_y + 8), (196 + paw_ext * 0.7, ground_y - 12),
        (216 + paw_ext, ground_y - 8), (218 + paw_ext, ground_y + 1),
        (190 + paw_ext * 0.6, ground_y + 2), (162, chest_y + 24),
    ], 6)
    near_fore = _catmull_rom([
        (152, chest_y + 12), (186 + paw_ext * 0.7, ground_y - 8),
        (212 + paw_ext, ground_y - 4), (214 + paw_ext, ground_y + 4),
        (180 + paw_ext * 0.6, ground_y + 5), (144, chest_y + 28),
    ], 6)

    _poly(d, far_hind, fur_col, width=5)
    _poly(d, far_fore, fur_col, width=5)
    for p in (tail_poly, torso_poly, near_hind):
        _poly(d, p, fur_col, width=5)
    for p in (tail_poly, torso_poly, near_hind):
        _poly(d, p, fur_col, outline=None, width=0)

    # Mint sweater across dipping chest
    sw_poly = _catmull_rom([
        (124, rump_y + 14 + 18 * k_stretch), (168, chest_y - 16),
        (188, chest_y + 12), (172, chest_y + 32),
        (128, chest_y + 28 - 8 * k_stretch), (118, chest_y + 4),
    ], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(134, 174, 9):
        d.line([rx * SS, (chest_y + 18) * SS, (rx + 2) * SS, (chest_y + 26) * SS], fill=sweater_rib, width=2 * SS)
    _poly(d, near_fore, fur_col, width=5)

    # Head bobbing comfortably with the stretch
    hcx = 188 + 14 * k_stretch
    hcy = 128 + 26 * k_stretch
    _draw_cat_head_hat(d, hcx, hcy, ear_droop=0.15 * k_stretch, eye_mode=eye_mode, mouth_mode="smile", hat_tilt=-0.10)
    return _fin(im, w, h)


def draw_groom_cat_base(frame_idx: int) -> Image.Image:
    """6-frame cute sitting cat licking paw and wiping cheek/ear."""
    w, h = 248, 240
    im, d = _new(w, h)
    paw_h = [0.25, 0.65, 1.00, 0.72, 1.05, 0.30][frame_idx]
    lick_lick = frame_idx in (1, 3)
    tail_wag = [0, 4, 7, 4, -3, -2][frame_idx]

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)
    ground_y = 228

    # Sitting curled tail on right side
    tail_poly = _catmull_rom([
        (146, 206), (178, 210), (206, 200 + tail_wag), (218, 178 + tail_wag),
        (202, 168 + tail_wag), (188, 186 + tail_wag), (168, 196), (144, 194),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Plump upright sitting body
    body_poly = _catmull_rom([
        (84, 212), (82, 168), (98, 138), (150, 138), (164, 172), (160, 216), (122, 224),
    ], 8)
    _poly(d, body_poly, fur_col, width=5)

    # Mint sweater on sitting torso
    sw_poly = _catmull_rom([
        (84, 184), (92, 138), (154, 138), (162, 186), (122, 194),
    ], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(96, 152, 9):
        d.line([rx * SS, 180 * SS, rx * SS, 188 * SS], fill=sweater_rib, width=2 * SS)

    # Left hind/front grounded paw + planted left arm
    _ellipse(d, 98, ground_y - 4, 16, 9, fur_col, width=4)
    _ellipse(d, 144, ground_y - 4, 16, 9, fur_col, width=4)
    _poly(d, _catmull_rom([(136, 156), (148, 188), (146, ground_y - 2), (130, ground_y - 2), (128, 166)], 6), fur_col, width=4)

    # Head tilted gently toward raised grooming paw
    hcx = 120 - 4 * paw_h
    hcy = 104 + 4 * paw_h
    _draw_cat_head_hat(
        d, hcx, hcy,
        ear_droop=0.12 * paw_h,
        eye_mode="open" if frame_idx in (0, 5) else "happy",
        mouth_mode="o" if lick_lick else "smile",
        mouth_scale=0.65,
        hat_tilt=-0.04 * paw_h,
        front_facing=True,
    )

    # Raised grooming paw rubbing cheek/whiskers (drawn OVER edge of face cleanly!)
    px = 96 + 10 * paw_h
    py = 172 - 54 * paw_h
    arm_poly = _catmull_rom([
        (92, 168), (88, 142), (px - 8, py + 6), (px + 4, py - 8),
        (px + 13, py + 2), (px + 4, py + 20), (104, 174),
    ], 6)
    _poly(d, arm_poly, fur_col, width=5)
    _ellipse(d, px + 3, py - 1, 9, 8, fur_col, width=4)
    return _fin(im, w, h)


def draw_play_cat_base(frame_idx: int) -> Image.Image:
    """6-frame playful pounce batting upward at floating snow/sparkles."""
    w, h = 270, 252
    im, d = _new(w, h)
    # 0 crouch -> 1 leap up -> 2 swipe R -> 3 swipe L -> 4 bounce land -> 5 crouch smile
    jump_y = [0, -14, -22, -16, -2, 0][frame_idx]
    bat_l = [0.1, 0.75, 0.65, 1.00, 0.25, 0.1][frame_idx]
    bat_r = [0.1, 0.90, 1.05, 0.60, 0.25, 0.1][frame_idx]
    tail_lift = [12, 24, 30, 20, 8, 12][frame_idx]
    ground_y = 236

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)

    by = ground_y + jump_y
    # Swishing excited tail
    tail_poly = _catmull_rom([
        (82, by - 26), (56, by - 26 - tail_lift * 0.4), (42, by - 58 - tail_lift),
        (58, by - 72 - tail_lift), (64, by - 50 - tail_lift), (70, by - 26 - tail_lift * 0.2), (90, by - 16),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Hind paws pushing off
    _poly(d, _catmull_rom([(88, by - 30), (80, by - 6), (98, min(ground_y, by + 2)), (112, min(ground_y, by + 2)), (106, by - 24)], 6), fur_col, width=5)
    _poly(d, _catmull_rom([(136, by - 30), (132, by - 6), (150, min(ground_y, by + 2)), (164, min(ground_y, by + 2)), (152, by - 24)], 6), fur_col, width=5)

    # Springy torso leaning eagerly upward
    torso_poly = _catmull_rom([
        (80, by - 14), (84, by - 56), (112, by - 88), (158, by - 86), (168, by - 46), (156, by - 12),
    ], 8)
    _poly(d, torso_poly, fur_col, width=5)
    sw_poly = _catmull_rom([(88, by - 42), (104, by - 86), (158, by - 84), (166, by - 40), (126, by - 34)], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(100, 154, 9):
        d.line([rx * SS, (by - 44) * SS, rx * SS, (by - 36) * SS], fill=sweater_rib, width=2 * SS)

    # Far batting arm
    ry = by - 58 - 44 * bat_r
    _poly(d, _catmull_rom([(148, by - 70), (176, by - 78 - 18 * bat_r), (194, ry), (204, ry + 10), (180, by - 62)], 6), fur_col, width=5)

    # Excited tilted-up head
    _draw_cat_head_hat(
        d, 138, by - 118,
        ear_droop=0.0,
        eye_mode="excited" if frame_idx in (1, 2, 3) else ("happy" if frame_idx == 4 else "open"),
        mouth_mode="o" if frame_idx in (1, 2, 3) else "smile",
        mouth_scale=0.85,
        hat_tilt=-0.10,
        front_facing=False,
    )

    # Near batting paw reaching up happily
    ly = by - 54 - 44 * bat_l
    _poly(d, _catmull_rom([(108, by - 66), (132, by - 76 - 16 * bat_l), (154, ly), (164, ly + 12), (136, by - 54)], 6), fur_col, width=5)
    return _fin(im, w, h)


def draw_yawn_cat_base(frame_idx: int) -> Image.Image:
    """5-frame sleepy cat big round yawn before napping."""
    w, h = 244, 236
    im, d = _new(w, h)
    # 0 half-open -> 1 opening -> 2 big peak yawn -> 3 hold yawn -> 4 sleepy close
    yawn_s = [0.25, 0.72, 1.00, 0.90, 0.15][frame_idx]
    eye_mode = ["half", "tight", "tight", "tight", "happy"][frame_idx]
    mouth_mode = "smile" if frame_idx == 4 else ("yawn" if frame_idx >= 1 else "o")

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)
    ground_y = 224

    # Cozy curled tail
    tail_poly = _catmull_rom([
        (146, 204), (178, 208), (202, 198), (210, 180), (196, 174), (182, 190), (156, 196),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Compact loaf/sit body (stretches chest slightly upward at peak yawn)
    rise = 4.0 * yawn_s
    body_poly = _catmull_rom([
        (82, 208), (82, 166), (98, 136 - rise), (150, 136 - rise), (164, 168), (158, 214), (120, 222),
    ], 8)
    _poly(d, body_poly, fur_col, width=5)
    sw_poly = _catmull_rom([(84, 184), (92, 136 - rise), (154, 136 - rise), (160, 184), (122, 192)], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(96, 150, 9):
        d.line([rx * SS, 178 * SS, rx * SS, 186 * SS], fill=sweater_rib, width=2 * SS)

    # Tidy front paws tucked on sill
    _ellipse(d, 102, ground_y - 4, 15, 8, fur_col, width=4)
    _ellipse(d, 140, ground_y - 4, 15, 8, fur_col, width=4)

    _draw_cat_head_hat(
        d, 122, 104 - rise * 1.4,
        ear_droop=0.45 * yawn_s,
        eye_mode=eye_mode,
        mouth_mode=mouth_mode,
        mouth_scale=max(0.55, yawn_s),
        hat_tilt=-0.04 * yawn_s,
        front_facing=True,
    )
    return _fin(im, w, h)


def draw_loaf_cat_base(frame_idx: int) -> Image.Image:
    """6-frame real cat loaf (both paws tucked underneath + affectionate slow blink)."""
    w, h = 256, 224
    im, d = _new(w, h)
    # Slow-blink cycle: half-open -> closing -> closed blissful -> opening -> gentle ear twitch
    eye_mode = ["open", "half", "happy", "happy", "half", "open"][frame_idx]
    breathe = [0.0, 1.2, 2.0, 1.5, 0.5, 0.0][frame_idx]
    ear_droop = [0.15, 0.25, 0.35, 0.30, 0.20, 0.08][frame_idx]

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)
    ground_y = 216

    # Tail tucked tightly around left flank of the loaf
    tail_poly = _catmull_rom([
        (68, 198), (52, 204), (44, 192), (56, 176), (76, 182), (82, 200),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Plump bread-loaf body flat on sill (paws tucked cleanly underneath)
    loaf_body = _catmull_rom([
        (62, ground_y - 2), (56, 172), (78, 134 - breathe),
        (134, 128 - breathe), (180, 140 - breathe), (192, 178),
        (184, ground_y - 1), (124, ground_y + 2),
    ], 8)
    _poly(d, loaf_body, fur_col, width=5)

    # Cozy sweater draping smoothly over rounded back
    sw_poly = _catmull_rom([
        (98, 134 - breathe), (148, 130 - breathe), (180, 146 - breathe),
        (182, 192), (118, 196), (96, 174),
    ], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(114, 174, 9):
        d.line([rx * SS, 184 * SS, (rx + 2) * SS, 192 * SS], fill=sweater_rib, width=2 * SS)

    # Subtle tucked-paw fold crease under chest
    _stroke_curve(d, [(134, ground_y - 4), (154, ground_y - 8), (170, ground_y - 4)], thick=3, fill=OUTLINE, outline=None, outline_w=0)

    _draw_cat_head_hat(
        d, 146, 114 - breathe * 0.7,
        ear_droop=ear_droop,
        eye_mode=eye_mode,
        mouth_mode="smile",
        hat_tilt=-0.05,
        front_facing=False,
    )
    return _fin(im, w, h)


def draw_knead_cat_base(frame_idx: int) -> Image.Image:
    """6-frame real cat making biscuits (alternating rhythmic paw kneading + purring eyes)."""
    w, h = 256, 236
    im, d = _new(w, h)
    # Alternating left / right paw press depth
    lift_l = [0.0, 0.85, 1.0, 0.25, 0.0, 0.0][frame_idx]
    lift_r = [0.95, 0.20, 0.0, 0.15, 0.85, 1.0][frame_idx]
    sway_y = (lift_l + lift_r) * 2.0
    tail_wag = [0, 5, 8, 4, -4, -6][frame_idx]

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)
    ground_y = 228

    # Gentle swaying relaxed tail
    tail_poly = _catmull_rom([
        (148, 206), (178, 208), (206, 194 + tail_wag), (218, 172 + tail_wag),
        (202, 162 + tail_wag), (188, 184 + tail_wag), (168, 196), (144, 194),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Purring crouching torso
    body_poly = _catmull_rom([
        (82, 212), (82, 168), (98, 138 + sway_y), (152, 138 + sway_y),
        (166, 172), (160, 216), (122, 224),
    ], 8)
    _poly(d, body_poly, fur_col, width=5)
    sw_poly = _catmull_rom([(84, 186), (92, 138 + sway_y), (154, 138 + sway_y), (162, 186), (122, 194)], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(96, 152, 9):
        d.line([rx * SS, 180 * SS, rx * SS, 188 * SS], fill=sweater_rib, width=2 * SS)

    # Hind feet steady on ground
    _ellipse(d, 86, ground_y - 3, 14, 7, fur_col, width=4)
    _ellipse(d, 158, ground_y - 3, 14, 7, fur_col, width=4)

    _draw_cat_head_hat(
        d, 122, 108 + sway_y * 0.8,
        ear_droop=0.22,
        eye_mode="happy" if frame_idx in (1, 2, 4, 5) else "half",
        mouth_mode="smile",
        hat_tilt=0.04 * (lift_l - lift_r),
        front_facing=True,
    )

    # Alternating left & right kneading paws in front of sweater
    for px_base, lift in ((104, lift_l), (140, lift_r)):
        py = ground_y - 4 - 18.0 * lift
        spread = 3.0 * lift
        _poly(d, _catmull_rom([
            (px_base - 9, 178), (px_base - 11 - spread, py + 2),
            (px_base, py + 7), (px_base + 11 + spread, py + 2), (px_base + 9, 178),
        ], 5), fur_col, width=4)
        # Cute splayed toe notch when lifted!
        if lift > 0.4:
            _stroke_curve(d, [(px_base - 4, py - 1), (px_base - 4, py + 5)], thick=2, fill=OUTLINE, outline=None, outline_w=0)
            _stroke_curve(d, [(px_base + 4, py - 1), (px_base + 4, py + 5)], thick=2, fill=OUTLINE, outline=None, outline_w=0)

    return _fin(im, w, h)


def draw_scratch_cat_base(frame_idx: int) -> Image.Image:
    """6-frame real cat lifting hind leg high to scratch behind ear."""
    w, h = 264, 240
    im, d = _new(w, h)
    # 0 sit lean -> 1..4 rapid hind kick behind ear -> 5 set paw down
    kick_phase = [0.0, 0.80, 1.00, 0.68, 1.00, 0.15][frame_idx]
    kick_osc = [0.0, -4.0, 5.0, -5.0, 5.0, 0.0][frame_idx]
    lean_x = 12.0 * kick_phase
    head_dip = 12.0 * kick_phase

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)
    ground_y = 228

    # Tail braced outward on ground for balance
    tail_poly = _catmull_rom([
        (158, 212), (192, 222), (226, 218), (238, 202), (222, 196), (200, 208), (168, 204),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Planted far hind paw & leaning torso
    _ellipse(d, 154, ground_y - 4, 16, 8, fur_col, width=4)
    torso_poly = _catmull_rom([
        (96 + lean_x * 0.4, 214), (90 + lean_x * 0.5, 168), (108 + lean_x, 134),
        (156 + lean_x, 138), (170 + lean_x * 0.4, 176), (164, 216), (124, 222),
    ], 8)
    _poly(d, torso_poly, fur_col, width=5)

    sw_poly = _catmull_rom([
        (98 + lean_x * 0.5, 186), (106 + lean_x, 134), (158 + lean_x, 138),
        (164 + lean_x * 0.4, 188), (124, 194),
    ], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(110, 156, 9):
        d.line([(rx + lean_x * 0.4) * SS, 182 * SS, (rx + lean_x * 0.4) * SS, 190 * SS], fill=sweater_rib, width=2 * SS)

    # Bracing front legs planted firmly on sill
    _poly(d, _catmull_rom([(138 + lean_x * 0.7, 168), (146, ground_y - 2), (160, ground_y - 2), (154 + lean_x * 0.5, 174)], 6), fur_col, width=4)
    _poly(d, _catmull_rom([(112 + lean_x * 0.7, 168), (118, ground_y - 2), (132, ground_y - 2), (126 + lean_x * 0.5, 174)], 6), fur_col, width=4)

    # Head tilted down-left toward scratching hind foot
    hcx = 128 + lean_x * 1.15
    hcy = 104 + head_dip
    _draw_cat_head_hat(
        d, hcx, hcy,
        ear_droop=0.42 * kick_phase,
        eye_mode="tight" if kick_phase > 0.4 else "open",
        mouth_mode="smile",
        hat_tilt=0.14 * kick_phase,
        front_facing=False,
    )

    # Scratching near hind leg swinging up beside cheek/ear!
    foot_x = 92 + kick_osc * 0.5 if kick_phase > 0.35 else 88
    foot_y = ground_y - 6 - 110 * kick_phase + kick_osc
    hind_kick = _catmull_rom([
        (92, 208), (74, 186 - 30 * kick_phase),
        (foot_x - 10, foot_y + 10), (foot_x + 4, foot_y - 8),
        (foot_x + 14, foot_y + 4), (98, 176 - 20 * kick_phase), (108, 212),
    ], 6)
    _poly(d, hind_kick, fur_col, width=5)
    return _fin(im, w, h)


def draw_birdwatch_cat_base(frame_idx: int) -> Image.Image:
    """6-frame focused window-watching / bug-tracking pose with ekekek chatter & twitching tail."""
    w, h = 256, 244
    im, d = _new(w, h)
    # Alert head scan + rapid jaw chatter + rhythmic tail tip flick
    head_y = [0, -2, -4, -3, -1, 0][frame_idx]
    head_x = [0, 3, 5, 4, 2, 0][frame_idx]
    chatter = frame_idx in (1, 3, 4)
    tail_flick = [-8, 6, 14, -4, 12, 2][frame_idx]

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)
    ground_y = 232

    # Alert tail with twitching tip
    tail_poly = _catmull_rom([
        (80, 210), (54, 204), (34, 182 + tail_flick * 0.4), (26, 148 + tail_flick),
        (42, 142 + tail_flick), (46, 174 + tail_flick * 0.3), (66, 194), (88, 198),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Alert upright crouched torso leaning slightly forward
    body_poly = _catmull_rom([
        (78, 218), (76, 174), (96, 140), (146, 134),
        (164, 168), (158, 222), (118, 226),
    ], 8)
    _poly(d, body_poly, fur_col, width=5)
    sw_poly = _catmull_rom([
        (88, 186), (96, 140), (148, 134), (164, 174), (124, 188),
    ], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(96, 152, 9):
        d.line([rx * SS, 178 * SS, rx * SS, 186 * SS], fill=sweater_rib, width=2 * SS)

    # Alert front paws planted neatly forward
    _poly(d, _catmull_rom([(132, 174), (142, 206), (142, ground_y - 2), (160, ground_y - 1), (156, 176)], 6), fur_col, width=4)
    _poly(d, _catmull_rom([(112, 176), (118, 208), (118, ground_y - 2), (136, ground_y - 1), (132, 178)], 6), fur_col, width=4)

    # Big dilated hunter eyes + cute ekekek chatter mouth
    _draw_cat_head_hat(
        d, 134 + head_x, 102 + head_y,
        ear_droop=-0.12,  # ears perked extra sharp!
        eye_mode="excited",
        mouth_mode="o" if chatter else "smile",
        mouth_scale=0.52,
        hat_tilt=-0.12,
        front_facing=False,
    )
    return _fin(im, w, h)


def draw_roll_cat_base(frame_idx: int) -> Image.Image:
    """6-frame real cat sunbathing belly-roll on its back/side waving curled paws!"""
    w, h = 292, 232
    im, d = _new(w, h)
    # 0 tilt onto side -> 1..4 cozy belly-up stretch w/ waving paws -> 5 curl back gently
    belly_t = [0.25, 0.72, 1.00, 0.96, 0.85, 0.35][frame_idx]
    paw_wave = [0, 8, -6, 10, -4, 2][frame_idx]
    eye_mode = "open" if frame_idx == 0 else ("happy" if frame_idx in (2, 3, 4) else "half")
    ground_y = 222

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)

    # Curled tail playfully flicking along sill behind rump
    tail_poly = _catmull_rom([
        (206, 198), (236, 196), (258, 178 - paw_wave * 0.8),
        (254, 156 - paw_wave * 0.8), (238, 164 - paw_wave * 0.6), (228, 184), (204, 188),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Low rounded back & hips resting along the sill (flipped tummy facing up!)
    body_lift = 10.0 * belly_t
    body_poly = _catmull_rom([
        (114, 206), (118, 168 - body_lift * 0.4), (156, 154 - body_lift * 0.5),
        (202, 162 - body_lift * 0.4), (218, 192), (206, ground_y - 2), (144, ground_y + 1),
    ], 8)
    _poly(d, body_poly, fur_col, width=5)

    # Mint sweater rolled comfortably over upper belly/chest
    sw_poly = _catmull_rom([
        (114, 192), (124, 152 - body_lift * 0.4), (168, 150 - body_lift * 0.5),
        (178, 188), (146, 204),
    ], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for ry in range(158, 192, 9):
        d.line([164 * SS, ry * SS, 172 * SS, (ry + 2) * SS], fill=sweater_rib, width=2 * SS)

    # Raised hind "bunny paw" kicking playfully at right
    hind_up = 20.0 * belly_t + paw_wave * 0.6
    _poly(d, _catmull_rom([
        (194, 176), (206, 152 - hind_up * 0.5), (222, 146 - hind_up),
        (212, 134 - hind_up), (192, 150 - hind_up * 0.5), (180, 178),
    ], 6), fur_col, width=5)

    # Curled forepaws floating happily above chest
    for bx, by_o, amp in ((130, 146, 1.0), (152, 142, -0.8)):
        py = by_o - 14.0 * belly_t + paw_wave * amp
        _poly(d, _catmull_rom([
            (bx - 10, 164), (bx - 8, py + 4), (bx, py - 8),
            (bx + 12, py - 2), (bx + 10, py + 12), (bx + 4, 166),
        ], 6), fur_col, width=5)

    # Happy tilted head resting cozily on left side of sill (hat upright enough for Santa pom-pom!)
    _draw_cat_head_hat(
        d, 96, 152 + 8 * belly_t,
        ear_droop=0.28 * belly_t,
        eye_mode=eye_mode,
        mouth_mode="smile",
        hat_tilt=-0.26 * belly_t,
        front_facing=False,
    )
    return _fin(im, w, h)


def draw_wheat(stage: int) -> Image.Image:
    """Golden wheat stalks (stages 0..2 -> p25..p27)."""
    if stage == 0:
        w, h = 92, 74
        im, d = _new(w, h)
        for bx, ang, length in ((40, -108, 42), (46, -88, 50), (52, -70, 40)):
            _poly(d, _leaf_pts(bx, 66, length, 6.5, ang), (124, 188, 86, 255), width=4)
        return _fin(im, w, h)
    elif stage == 1:
        w, h = 144, 140
        im, d = _new(w, h)
        for sx, tx, col_ear in ((62, 54, (176, 206, 94, 255)), (72, 72, (194, 214, 98, 255)), (82, 92, (176, 206, 94, 255))):
            _stroke_curve(d, [(sx, 132), ((sx + tx) / 2, 92), (tx, 46)], thick=5, fill=(138, 184, 74, 255))
            _poly(d, _leaf_pts(sx, 114, 46, 8, -130 if tx < 72 else -50), (112, 178, 78, 255), width=4)
            # Young wheat ear segments
            ang = math.atan2(tx - sx, -56)
            for k in range(4):
                ey = 56 - k * 8
                ex = tx + k * math.sin(ang) * 3
                _ellipse(d, ex - 4, ey, 6, 4.5, col_ear, width=3, rot=-0.4)
                _ellipse(d, ex + 4, ey, 6, 4.5, col_ear, width=3, rot=0.4)
        return _fin(im, w, h)
    else:
        w, h = 166, 200
        im, d = _new(w, h)
        stalks = [
            (74, 42, 42, -0.35),
            (80, 62, 30, -0.15),
            (84, 84, 26, 0.0),
            (88, 106, 32, 0.18),
            (94, 126, 46, 0.35),
        ]
        # Arching golden-green base blades
        for ang, ln in ((-138, 78), (-118, 84), (-62, 82), (-42, 76)):
            _poly(d, _leaf_pts(84, 186, ln, 10, ang), (168, 188, 76, 255), width=4)
        for bx, tx, top_y, lean in stalks:
            mx = (bx + tx) / 2 + lean * 8
            _stroke_curve(d, [(bx, 190), (mx, 124), (tx, top_y + 34)], thick=5.5, fill=(216, 178, 68, 255))
            # Delicate golden awns (whiskers)
            for ax in (-5, 0, 5):
                _stroke_curve(d, [(tx + ax, top_y + 4), (tx + ax * 1.8 + lean * 6, top_y - 12)], thick=2, fill=OUTLINE, outline=None, outline_w=0)
            # Plump braided wheat grain ear
            for k in range(5):
                ky = top_y + 34 - k * 8
                kx = tx + lean * (k - 2) * 2.2
                col = (246, 198, 70, 255) if k % 2 == 0 else (234, 178, 52, 255)
                _ellipse(d, kx - 5.5, ky, 7, 4.8, col, width=3.5, rot=-0.55 + lean * 0.4)
                _ellipse(d, kx + 5.5, ky, 7, 4.8, col, width=3.5, rot=0.55 + lean * 0.4)
            _ellipse(d, tx + lean * 4, top_y + 1, 5.5, 6.5, (248, 208, 82, 255), width=3.5)
        return _fin(im, w, h)


def _draw_fruit_tree(stage: int, leaf_dk, leaf_lt, blossom_col, fruit_drawer):
    """Shared hand-drawn mini orchard tree across sapling, blossom, and fruiting stages."""
    bark = (146, 94, 58, 255)
    bark_hi = (172, 114, 72, 255)
    if stage == 0:
        w, h = 92, 74
        im, d = _new(w, h)
        _stroke_curve(d, [(46, 66), (46, 38)], thick=7, fill=bark)
        _poly(d, _leaf_pts(44, 42, 28, 10, -142), leaf_dk, width=4)
        _poly(d, _leaf_pts(48, 38, 30, 10.5, -35), leaf_lt, width=4)
        return _fin(im, w, h)
    elif stage == 1:
        w, h = 152, 144
        im, d = _new(w, h)
        _stroke_curve(d, [(76, 136), (76, 86)], thick=11, fill=bark)
        _stroke_curve(d, [(76, 104), (54, 82)], thick=6, fill=bark)
        _stroke_curve(d, [(76, 98), (98, 78)], thick=6, fill=bark)
        puffs = [(76, 48, 36, 28), (48, 66, 26, 22), (104, 66, 26, 22), (76, 72, 32, 22)]
        for px, py, rx, ry in puffs:
            _ellipse(d, px, py, rx, ry, leaf_dk, width=5)
        for px, py, rx, ry in puffs:
            _ellipse(d, px, py, rx - 2, ry - 2, leaf_dk, outline=None, width=0)
        _ellipse(d, 68, 46, 24, 17, leaf_lt, outline=None, width=0)
        _ellipse(d, 96, 62, 16, 13, leaf_lt, outline=None, width=0)
        # Cute spring blossoms
        for bx, by in ((52, 62), (78, 42), (100, 60), (70, 74)):
            _ellipse(d, bx, by, 7, 7, blossom_col, width=3)
            _ellipse(d, bx, by, 2.8, 2.8, (250, 214, 92, 255), outline=None, width=0)
        return _fin(im, w, h)
    else:
        w, h = 176, 200
        im, d = _new(w, h)
        # Trunk & roots
        trunk = _catmull_rom([
            (72, 192), (78, 166), (79, 118), (97, 118), (98, 166), (106, 192), (88, 193),
        ], 6)
        _poly(d, trunk, bark, width=5)
        _stroke_curve(d, [(84, 184), (85, 132)], thick=4, fill=bark_hi, outline=None, outline_w=0)
        _stroke_curve(d, [(86, 132), (56, 102)], thick=7, fill=bark)
        _stroke_curve(d, [(90, 128), (120, 98)], thick=7, fill=bark)
        # Lush multi-puff canopy
        puffs = [
            (88, 46, 42, 30), (48, 76, 32, 28), (128, 76, 32, 28),
            (66, 98, 34, 24), (110, 98, 34, 24), (88, 72, 46, 32),
        ]
        for px, py, rx, ry in puffs:
            _ellipse(d, px, py, rx, ry, leaf_dk, width=5)
        for px, py, rx, ry in puffs:
            _ellipse(d, px, py, rx - 2, ry - 2, leaf_dk, outline=None, width=0)
        _ellipse(d, 78, 46, 30, 20, leaf_lt, outline=None, width=0)
        _ellipse(d, 50, 72, 18, 15, leaf_lt, outline=None, width=0)
        _ellipse(d, 120, 68, 20, 16, leaf_lt, outline=None, width=0)
        fruit_drawer(d)
        return _fin(im, w, h)


def draw_apple_tree(stage: int) -> Image.Image:
    """Mini apple tree with crisp shiny red apples (p28..p30)."""
    def _fruits(d):
        for fx, fy in ((54, 72), (86, 48), (118, 66), (72, 98), (110, 102)):
            _stroke_curve(d, [(fx, fy - 12), (fx + 1, fy - 17)], thick=2.5, fill=OUTLINE, outline=None, outline_w=0)
            _ellipse(d, fx, fy, 11.5, 11, (226, 56, 56, 255), width=4)
            _ellipse(d, fx - 3.5, fy - 3.5, 3.5, 3.0, (255, 198, 192, 255), outline=None, width=0)
    return _draw_fruit_tree(stage, (74, 152, 72, 255), (104, 182, 90, 255), (255, 224, 232, 255), _fruits)


def draw_orange_tree(stage: int) -> Image.Image:
    """Mini citrus / orange tree with bright tangerines (p31..p33)."""
    def _fruits(d):
        for fx, fy in ((52, 76), (82, 46), (122, 70), (74, 102), (108, 96)):
            _ellipse(d, fx, fy, 11, 10.5, (246, 146, 42, 255), width=4)
            _ellipse(d, fx - 3, fy - 3, 3.2, 2.8, (255, 226, 148, 255), outline=None, width=0)
            _ellipse(d, fx + 4, fy - 10, 4.5, 2.5, (86, 168, 72, 255), width=2, rot=-0.4)
    return _draw_fruit_tree(stage, (64, 142, 68, 255), (92, 170, 82, 255), (255, 250, 234, 255), _fruits)


def draw_cherry_tree(stage: int) -> Image.Image:
    """Mini cherry tree with dangling twin glossy cherries (p34..p36)."""
    def _fruits(d):
        for cx, cy in ((54, 70), (92, 44), (124, 68), (84, 96)):
            _stroke_curve(d, [(cx - 6, cy + 4), (cx, cy - 10), (cx + 7, cy + 5)], thick=2.4, fill=OUTLINE, outline=None, outline_w=0)
            _ellipse(d, cx - 6, cy + 7, 7.5, 7.5, (214, 38, 66, 255), width=3.5)
            _ellipse(d, cx + 7, cy + 8, 7.5, 7.5, (226, 48, 74, 255), width=3.5)
            _ellipse(d, cx - 8, cy + 4.5, 2.2, 2.2, (255, 198, 210, 255), outline=None, width=0)
            _ellipse(d, cx + 5, cy + 5.5, 2.2, 2.2, (255, 198, 210, 255), outline=None, width=0)
    return _draw_fruit_tree(stage, (82, 158, 82, 255), (114, 188, 102, 255), (252, 194, 214, 255), _fruits)


def draw_harvest_cat_base(frame_idx: int) -> Image.Image:
    """6-frame harvest animation: cat stands up excitedly & shakes/bats tree/wheat to gather fruits."""
    w, h = 276, 248
    im, d = _new(w, h)
    # 0 crouch reach -> 1..4 tiptoe alternating paw shake upward -> 5 happy land
    reach_y = [0, -10, -14, -12, -14, -2][frame_idx]
    bat_l = [0.2, 1.0, 0.55, 1.05, 0.50, 0.15][frame_idx]
    bat_r = [0.2, 0.55, 1.05, 0.50, 1.00, 0.15][frame_idx]
    eye_mode = "open" if frame_idx == 0 else ("happy" if frame_idx == 5 else "excited")
    mouth_mode = "o" if frame_idx in (1, 2, 3, 4) else "smile"
    ground_y = 238

    fur_col = (28, 28, 28, 255)
    sweater_col = (140, 216, 176, 255)
    sweater_rib = (114, 186, 148, 255)

    by = ground_y + reach_y
    # Happy curled tail balancing behind
    tail_wag = [0, 6, -5, 7, -4, 0][frame_idx]
    tail_poly = _catmull_rom([
        (74, by - 26), (48, by - 26 + tail_wag * 0.4), (32, by - 56 + tail_wag),
        (46, by - 72 + tail_wag), (56, by - 52 + tail_wag), (62, by - 28), (84, by - 18),
    ], 6)
    _poly(d, tail_poly, fur_col, width=5)

    # Hind legs stretching up on tiptoes to reach branches
    _poly(d, _catmull_rom([(84, by - 32), (80, by - 4), (96, ground_y - 2), (112, ground_y), (104, by - 24)], 6), fur_col, width=5)
    _poly(d, _catmull_rom([(128, by - 32), (126, by - 4), (144, ground_y - 2), (160, ground_y), (148, by - 24)], 6), fur_col, width=5)

    # Upright torso
    torso_poly = _catmull_rom([
        (76, by - 14), (80, by - 64), (108, by - 96), (154, by - 92), (164, by - 48), (150, by - 14),
    ], 8)
    _poly(d, torso_poly, fur_col, width=5)
    sw_poly = _catmull_rom([(82, by - 46), (98, by - 94), (154, by - 90), (162, by - 44), (120, by - 38)], 8)
    _poly(d, sw_poly, sweater_col, width=5)
    for rx in range(92, 148, 9):
        d.line([rx * SS, (by - 48) * SS, rx * SS, (by - 40) * SS], fill=sweater_rib, width=2 * SS)

    # Far paw reaching right-upward to harvest branch
    ry = by - 68 - 44 * bat_r
    _poly(d, _catmull_rom([(146, by - 78), (176, by - 88 - 18 * bat_r), (200, ry), (212, ry + 10), (182, by - 66)], 6), fur_col, width=5)

    # Excited head looking up toward harvest
    _draw_cat_head_hat(
        d, 134, by - 126,
        ear_droop=0.0,
        eye_mode=eye_mode,
        mouth_mode=mouth_mode,
        mouth_scale=0.65,
        hat_tilt=-0.10,
        front_facing=False,
    )

    # Near paw reaching high right-upward (cleanly to the right of cheek so expression stays clear)
    ly = by - 58 - 38 * bat_l
    _poly(d, _catmull_rom([(132, by - 72), (160, by - 76 - 14 * bat_l), (186, ly), (198, ly + 10), (162, by - 56)], 6), fur_col, width=5)
    return _fin(im, w, h)


def main():
    proj = r"d:\Antigravity\window-gardener"
    plants_dir = os.path.join(proj, "assets", "plants")
    os.makedirs(plants_dir, exist_ok=True)
    new_plants = [
        draw_poinsettia,   # sp 3: p10..p12
        draw_holly,        # sp 4: p13..p15
        draw_sunflower,    # sp 5: p16..p18
        draw_tulip,        # sp 6: p19..p21
        draw_cactus,       # sp 7: p22..p24
        draw_wheat,        # sp 8: p25..p27
        draw_apple_tree,   # sp 9: p28..p30
        draw_orange_tree,  # sp 10: p31..p33
        draw_cherry_tree,  # sp 11: p34..p36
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

    # Generate base_cat/{hiss,stretch,groom,play,yawn,loaf,knead,scratch,birdwatch,roll} and rebuild sprites!
    extra_anims = {
        "hiss": (8, draw_hiss_cat_base),
        "stretch": (6, draw_stretch_cat_base),
        "groom": (6, draw_groom_cat_base),
        "play": (6, draw_play_cat_base),
        "yawn": (5, draw_yawn_cat_base),
        "loaf": (6, draw_loaf_cat_base),
        "knead": (6, draw_knead_cat_base),
        "scratch": (6, draw_scratch_cat_base),
        "birdwatch": (6, draw_birdwatch_cat_base),
        "roll": (6, draw_roll_cat_base),
        "harvest": (6, draw_harvest_cat_base),
    }
    for act_name, (n_frames, fn_draw) in extra_anims.items():
        act_base = os.path.join(proj, "assets", "base_cat", act_name)
        os.makedirs(act_base, exist_ok=True)
        for fi in range(n_frames):
            fn_draw(fi).save(os.path.join(act_base, f"f{fi+1:02d}.png"))

    import sys
    sys.path.insert(0, os.path.join(proj, "tools"))
    from fast_gen_cats import fast_generate_all
    fast_generate_all(os.path.join(proj, "assets", "base_cat"), os.path.join(proj, "assets", "cats"), only_actions=set(extra_anims.keys()))

    print("Generated all new plants, Christmas tree, bubbles, hiss, stretch, groom, play, yawn animations!")


if __name__ == "__main__":
    main()
