"""Generate unified-style plants, Christmas tree, snowflakes, and arch-back hiss sprites.

All assets are drawn at 4x supersampling and downsampled with LANCZOS so that
dark-brown outlines (#4A2E1E) and soft flat 2D cartoon fills match the
reference sprites seamlessly.
"""
import os
import sys
import math
from PIL import Image, ImageDraw, ImageFont

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from draw_cat_anims import (
    draw_hiss_cat_base,
    draw_stretch_cat_base,
    draw_groom_cat_base,
    draw_play_cat_base,
    draw_yawn_cat_base,
    draw_loaf_cat_base,
    draw_knead_cat_base,
    draw_scratch_cat_base,
    draw_birdwatch_cat_base,
    draw_roll_cat_base,
    draw_harvest_cat_base,
    draw_fertilize_cat_base,
    draw_splash_cat_base,
    draw_fish_cat_base,
)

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

    # Generate unified chibi base_cat animations & pack all sprites (including scaled 'tend')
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
        "fertilize": (6, draw_fertilize_cat_base),
        "splash": (6, draw_splash_cat_base),
        "fish": (6, draw_fish_cat_base),
    }
    for act_name, (n_frames, fn_draw) in extra_anims.items():
        act_base = os.path.join(proj, "assets", "base_cat", act_name)
        os.makedirs(act_base, exist_ok=True)
        for fi in range(n_frames):
            fn_draw(fi).save(os.path.join(act_base, f"f{fi+1:02d}.png"))

    from fast_gen_cats import fast_generate_all
    target_actions = set(extra_anims.keys()) | {"tend"}
    fast_generate_all(os.path.join(proj, "assets", "base_cat"), os.path.join(proj, "assets", "cats"), only_actions=target_actions)

    print("Generated all plants, unified chibi cat animations, and packed sprites!")


if __name__ == "__main__":
    main()
