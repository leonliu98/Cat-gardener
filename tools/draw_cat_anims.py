"""Unified chibi cat animation generator matching base_cat/idle art style & proportions.

Every idle, gardening, and hissing animation shares the exact reference silhouette:
  - Chubby mochi head (rx=72, ry=48) & charcoal fur (#1D1C1B) with #4A2E1E outline
  - Wide curved braided straw sunhat (brim rx=100) with underside shadow & weave texture
  - Big triangular ears poking UP through cutouts on both sides of the hat crown
  - Giant owl-like eyes (rx=21, ry=22) or pet1/rest-matched closed/half-lidded eyes
  - Compact knitted turtleneck mint sweater (w~96) & short chubby paws with cream toe-beans
"""
import math
from PIL import Image, ImageDraw

OUTLINE = (74, 46, 30, 255)
FUR = (29, 28, 27, 255)
EAR_MINT = (125, 211, 168, 255)
STRAW_TOP = (241, 201, 125, 255)
STRAW_UND = (224, 174, 98, 255)
STRAW_BAND = (218, 164, 82, 255)
STRAW_WEAVE = (205, 150, 74, 255)
SWEATER = (140, 216, 176, 255)
SWEATER_RIB = (114, 186, 148, 255)
SCLERA = (250, 245, 232, 255)
PUPIL = (18, 18, 18, 255)
MOUTH_PINK = (224, 92, 98, 255)
TONGUE_PINK = (245, 138, 142, 255)
POUCH_KRAFT = (206, 156, 102, 255)
POUCH_SHADE = (182, 132, 82, 255)
POUCH_LEAF = (112, 188, 92, 255)

SS = 4


def _new(w: int, h: int):
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def _fin(im: Image.Image, w: int, h: int) -> Image.Image:
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _catmull_rom(ctrl_pts, samples=8):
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


def _poly(d, pts, fill, outline=OUTLINE, width=4.8):
    spts = [(x * SS, y * SS) for x, y in pts]
    if outline and width > 0:
        w_px = max(1, int(round(width * SS)))
        r = w_px / 2.0
        d.polygon(spts, fill=fill)
        n = len(spts)
        for i in range(n):
            p1, p2 = spts[i], spts[(i + 1) % n]
            d.line([p1, p2], fill=outline, width=w_px)
            d.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=outline)
        d.polygon(spts, fill=fill)
    else:
        d.polygon(spts, fill=fill)


def _ellipse(d, cx, cy, rx, ry, fill, outline=OUTLINE, width=4.8, rot=0.0):
    pts = []
    ca, sa = math.cos(rot), math.sin(rot)
    for i in range(36):
        a = 2 * math.pi * i / 36
        px, py = rx * math.cos(a), ry * math.sin(a)
        if rot:
            px, py = px * ca - py * sa, px * sa + py * ca
        pts.append((cx + px, cy + py))
    _poly(d, pts, fill, outline=outline, width=width)


def _stroke(d, pts, thick, fill, outline=OUTLINE, outline_w=4.5):
    passes = ((outline_w * 2, outline), (0, fill)) if outline and outline_w > 0 else ((0, fill),)
    for extra, col in passes:
        w_px = max(1, int(round((thick + extra) * SS)))
        r = w_px / 2.0
        for i in range(len(pts) - 1):
            p0, p1 = (pts[i][0] * SS, pts[i][1] * SS), (pts[i + 1][0] * SS, pts[i + 1][1] * SS)
            d.line([p0, p1], fill=col, width=w_px)
            d.ellipse([p0[0] - r, p0[1] - r, p0[0] + r, p0[1] + r], fill=col)
        plast = (pts[-1][0] * SS, pts[-1][1] * SS)
        d.ellipse([plast[0] - r, plast[1] - r, plast[0] + r, plast[1] + r], fill=col)


def _rot_pts(pts, cx, cy, rad):
    if abs(rad) < 1e-4:
        return pts
    ca, sa = math.cos(rad), math.sin(rad)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def _draw_paw_beans(d, px: float, py: float, s: float = 1.0):
    """Draw cute 3 tiny toes + 1 pad bean matching reference chibi paws."""
    for ox, oy, r in ((-5.5, -3.5, 2.0), (0.0, -5.5, 2.1), (5.5, -3.5, 2.0), (0.0, 2.2, 3.2)):
        _ellipse(d, px + ox * s, py + oy * s, r * s, r * s * 0.85, SCLERA, outline=None, width=0)


def _draw_chibi_sweater(d, scx: float, scy: float, w_sw: float = 96.0, h_sw: float = 52.0, tilt: float = 0.0):
    """Chunky knitted turtleneck mint sweater matching idle/f01.png & rest/f01.png."""
    hw, hh = w_sw * 0.5, h_sw * 0.5
    body = _catmull_rom([
        (scx - hw * 0.88, scy - hh * 0.85),
        (scx, scy - hh * 0.96),
        (scx + hw * 0.88, scy - hh * 0.85),
        (scx + hw * 1.04, scy + hh * 0.55),
        (scx + hw * 0.88, scy + hh * 0.96),
        (scx, scy + hh * 1.02),
        (scx - hw * 0.88, scy + hh * 0.96),
        (scx - hw * 1.04, scy + hh * 0.55),
    ], 7)
    _poly(d, _rot_pts(body, scx, scy, tilt), SWEATER, width=4.8)

    # Folded turtleneck collar ring at top
    col_pts = _catmull_rom([
        (scx - hw * 0.84, scy - hh * 0.84),
        (scx, scy - hh * 0.68),
        (scx + hw * 0.84, scy - hh * 0.84),
        (scx + hw * 0.78, scy - hh * 0.44),
        (scx, scy - hh * 0.30),
        (scx - hw * 0.78, scy - hh * 0.44),
    ], 6)
    _poly(d, _rot_pts(col_pts, scx, scy, tilt), SWEATER, width=3.5)

    # Delicate vertical knit stitch ribs on collar & bottom hem
    for rx_off in range(-int(hw * 0.65), int(hw * 0.70), 11):
        p_t = _rot_pts([(scx + rx_off, scy - hh * 0.74), (scx + rx_off, scy - hh * 0.44)], scx, scy, tilt)
        p_b = _rot_pts([(scx + rx_off, scy + hh * 0.68), (scx + rx_off, scy + hh * 0.94)], scx, scy, tilt)
        d.line([(p_t[0][0] * SS, p_t[0][1] * SS), (p_t[1][0] * SS, p_t[1][1] * SS)], fill=SWEATER_RIB, width=2 * SS)
        d.line([(p_b[0][0] * SS, p_b[0][1] * SS), (p_b[1][0] * SS, p_b[1][1] * SS)], fill=SWEATER_RIB, width=2 * SS)


def _draw_chibi_head_hat(
    d,
    hcx: float,
    hcy: float,
    ear_droop: float = 0.0,
    eye_mode: str = "open",
    mouth_mode: str = "smile",
    mouth_scale: float = 1.0,
    hat_tilt: float = 0.0,
    front_facing: bool = True,
    head_rx: float = 72.0,
    head_ry: float = 48.0,
    hat_rx: float = 100.0,
    ear_back: float = 0.0,
    eye_anger: float = 0.0,
):
    """Exact chibi wide mochi head + curved straw hat + poke-through triangular ears matching idle/f01.png."""
    # 1) Chubby wide mochi head (harmonized tilt so tilted poses hug hat like pet1)
    head_rot = hat_tilt * 0.72
    _ellipse(d, hcx, hcy, head_rx, head_ry, FUR, width=4.8, rot=head_rot)

    # 2) Giant owl-like eyes + nose + mouth
    if front_facing:
        eye_specs = (
            (hcx - 33, hcy + 2, 21.0, 22.0, 1),
            (hcx + 33, hcy + 2, 21.0, 22.0, -1),
        )
        nx, ny = hcx, hcy + 18
    else:
        eye_specs = (
            (hcx - 10, hcy + 2, 21.0, 22.0, 1),
            (hcx + 42, hcy + 1, 18.0, 21.0, -1),
        )
        nx, ny = hcx + 18, hcy + 18

    if abs(head_rot) > 1e-3:
        ca, sa = math.cos(head_rot), math.sin(head_rot)
        def _rot(px, py):
            return hcx + (px - hcx) * ca - (py - hcy) * sa, hcy + (px - hcx) * sa + (py - hcy) * ca
    else:
        def _rot(px, py):
            return px, py

    for idx_e, (ex0, ey0, rx, ry, side) in enumerate(eye_specs):
        ex, ey = _rot(ex0, ey0)
        if eye_mode in ("open", "excited", "angry"):
            _ellipse(d, ex, ey, rx, ry, SCLERA, outline=OUTLINE, width=4.0)
            if eye_mode == "angry":
                pw = rx * (0.68 - 0.22 * eye_anger)
                ph = ry * (0.76 - 0.05 * eye_anger)
            elif eye_mode == "excited":
                pw = rx * 0.70
                ph = ry * 0.74
            else:
                pw = rx * 0.69
                ph = ry * 0.73
            ox = 0.0 if front_facing else 1.5
            _ellipse(d, ex + ox, ey + 1.0, pw, ph, PUPIL, outline=None, width=0)
            if eye_mode == "excited":
                _ellipse(d, ex + ox - 5, ey - 5, 3.8, 3.8, SCLERA, outline=None, width=0)
            if eye_mode == "angry" and eye_anger > 0.12:
                drop_in = 14.0 * eye_anger
                drop_out = 3.0 * eye_anger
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
                _poly(d, lid, FUR, outline=None, width=0)
                p_l = (ex - rx + 1, ey - ry + (drop_out + 2 if side == 1 else drop_in + 4))
                p_r = (ex + rx - 1, ey - ry + (drop_in + 4 if side == 1 else drop_out + 2))
                _stroke(d, [p_l, p_r], thick=4.2, fill=OUTLINE, outline=None, outline_w=0)
                d.arc([(ex - rx) * SS, (ey - ry) * SS, (ex + rx) * SS, (ey + ry) * SS], 180, 360, fill=OUTLINE, width=4 * SS)
        elif eye_mode == "half":
            # Matching rest/f01 & pet2/f01 cozy half-closed sclera!
            _ellipse(d, ex, ey + 2, rx * 0.94, ry * 0.76, SCLERA, outline=OUTLINE, width=4.0)
            _ellipse(d, ex + (0 if front_facing else 3), ey + 3, rx * 0.64, ry * 0.56, PUPIL, outline=None, width=0)
            _poly(d, [(ex - rx - 2, ey - ry), (ex + rx + 2, ey - ry), (ex + rx + 2, ey - 2), (ex - rx - 2, ey - 2)], FUR, outline=None, width=0)
            _stroke(d, [(ex - rx * 0.88, ey - 2), (ex + rx * 0.88, ey - 2)], thick=4.2, fill=OUTLINE, outline=None, outline_w=0)
        elif eye_mode == "happy":
            # Matching pet1/f02 cheerful closed arch '^ ^'
            _stroke(d, [(ex - rx * 0.74, ey + 4), (ex, ey - 7), (ex + rx * 0.74, ey + 4)], thick=4.6, fill=OUTLINE, outline=None, outline_w=0)
        elif eye_mode == "tight":
            sgn = 1.0 if idx_e == 0 else -1.0
            pts = [(ex - sgn * rx * 0.56, ey - 7), (ex + sgn * rx * 0.45, ey + 1), (ex - sgn * rx * 0.56, ey + 8)]
            _stroke(d, pts, thick=4.6, fill=OUTLINE, outline=None, outline_w=0)

    # Cute tiny nose & mouth
    rnx, rny = _rot(nx, ny)
    _ellipse(d, rnx, rny, 4.6, 2.8, (48, 28, 20, 255), outline=None, width=0)
    if mouth_mode == "smile":
        m_pts = _rot_pts([(nx - 7, ny + 6), (nx - 2, ny + 9), (nx, ny + 5), (nx + 2, ny + 9), (nx + 7, ny + 6)], hcx, hcy, head_rot)
        _stroke(d, m_pts, thick=2.8, fill=OUTLINE, outline=None, outline_w=0)
    elif mouth_mode == "o":
        s = mouth_scale
        _ellipse(d, rnx, rny + 9, 6.5 * s, 6.8 * s, MOUTH_PINK, width=3.5)
    elif mouth_mode == "yawn":
        s = mouth_scale
        _ellipse(d, rnx, rny + 11, 13.5 * s, 16.5 * s, MOUTH_PINK, width=4.2)
        _ellipse(d, rnx, rny + 17, 9.0 * s, 7.5 * s, TONGUE_PINK, outline=None, width=0)
    elif mouth_mode == "hiss":
        s = mouth_scale
        _ellipse(d, rnx, rny + 11, 13.0 * s, 13.0 * s, MOUTH_PINK, width=4.0)
        _ellipse(d, rnx, rny + 15, 8.2 * s, 6.0 * s, TONGUE_PINK, outline=None, width=0)
        if s > 0.45:
            _poly(d, [(rnx - 9 * s, rny + 2), (rnx - 5 * s, rny + 10 * s), (rnx - 1 * s, rny + 2)], SCLERA, outline=OUTLINE, width=2.2)
            _poly(d, [(rnx + 2 * s, rny + 2), (rnx + 6 * s, rny + 10 * s), (rnx + 10 * s, rny + 2)], SCLERA, outline=OUTLINE, width=2.2)

    # 3) Soft Pillowed Sunhat Brim + Dome (rounded floppy tips & woven texture matching idle/f01!)
    hat_y = hcy - 44
    hr = hat_rx
    brim_pts = _catmull_rom([
        (hcx - hr * 0.99, hat_y + 15),
        (hcx - hr * 0.84, hat_y + 2),
        (hcx - hr * 0.56, hat_y - 6),
        (hcx, hat_y - 12),
        (hcx + hr * 0.56, hat_y - 6),
        (hcx + hr * 0.84, hat_y + 2),
        (hcx + hr * 0.99, hat_y + 15),
        (hcx + hr * 0.94, hat_y + 24),
        (hcx + hr * 0.62, hat_y + 15),
        (hcx, hat_y + 7),
        (hcx - hr * 0.62, hat_y + 15),
        (hcx - hr * 0.94, hat_y + 24),
    ], 8)
    _poly(d, _rot_pts(brim_pts, hcx, hcy, hat_tilt), STRAW_TOP, width=4.6)

    # Warm shaded underside brim along rounded front lips
    und_l = _rot_pts(_catmull_rom([
        (hcx - hr * 0.95, hat_y + 17), (hcx - hr * 0.62, hat_y + 8),
        (hcx - hr * 0.42, hat_y + 11), (hcx - hr * 0.88, hat_y + 21),
    ], 5), hcx, hcy, hat_tilt)
    und_r = _rot_pts(_catmull_rom([
        (hcx + hr * 0.88, hat_y + 21), (hcx + hr * 0.42, hat_y + 11),
        (hcx + hr * 0.62, hat_y + 8), (hcx + hr * 0.95, hat_y + 17),
    ], 5), hcx, hcy, hat_tilt)
    _poly(d, und_l, STRAW_UND, outline=None, width=0)
    _poly(d, und_r, STRAW_UND, outline=None, width=0)

    # Smooth rounded crown dome between the poke-through ears
    dome_pts = _catmull_rom([
        (hcx - hr * 0.52, hat_y + 2),
        (hcx - hr * 0.43, hat_y - 31),
        (hcx, hat_y - 39),
        (hcx + hr * 0.43, hat_y - 31),
        (hcx + hr * 0.52, hat_y + 2),
        (hcx, hat_y + 6),
    ], 8)
    _poly(d, _rot_pts(dome_pts, hcx, hcy, hat_tilt), STRAW_TOP, width=4.6)

    # Flush curved straw hatband + subtle arched weave strokes matching idle/f01.png
    band_top = _catmull_rom([
        (hcx - hr * 0.51, hat_y - 2), (hcx, hat_y + 3), (hcx + hr * 0.51, hat_y - 2),
        (hcx + hr * 0.50, hat_y + 4), (hcx, hat_y + 8), (hcx - hr * 0.50, hat_y + 4),
    ], 5)
    _poly(d, _rot_pts(band_top, hcx, hcy, hat_tilt), STRAW_BAND, outline=OUTLINE, width=2.2)
    for ay, aw in ((-26, 0.24), (-16, 0.36)):
        arc_pts = _rot_pts(_catmull_rom([
            (hcx - hr * aw, hat_y + ay + 2),
            (hcx, hat_y + ay),
            (hcx + hr * aw, hat_y + ay + 2),
        ], 4)[:8], hcx, hcy, hat_tilt)
        for j in range(len(arc_pts) - 1):
            d.line([(arc_pts[j][0] * SS, arc_pts[j][1] * SS), (arc_pts[j + 1][0] * SS, arc_pts[j + 1][1] * SS)], fill=STRAW_WEAVE, width=max(1, int(1.6 * SS)))

    # 4) BIG TRIANGULAR EARS POKING OUT THROUGH THE STRAW HAT BRIM (signature cat trait!)
    ed = ear_droop * 14.0
    eb = ear_back * 16.0
    if front_facing:
        l_pts = [
            (hcx - 72, hat_y + 4),
            (hcx - 66 - ed - eb, hat_y - 31 + ed * 0.65),
            (hcx - 33, hat_y - 4),
        ]
        r_pts = [
            (hcx + 33, hat_y - 4),
            (hcx + 66 + ed + eb, hat_y - 31 + ed * 0.65),
            (hcx + 72, hat_y + 4),
        ]
        l_in = [(hcx - 64, hat_y + 1), (hcx - 61 - ed * 0.8 - eb * 0.8, hat_y - 21 + ed * 0.55), (hcx - 41, hat_y - 2)]
        r_in = [(hcx + 41, hat_y - 2), (hcx + 61 + ed * 0.8 + eb * 0.8, hat_y - 21 + ed * 0.55), (hcx + 64, hat_y + 1)]
    else:
        l_pts = [
            (hcx - 68, hat_y + 4),
            (hcx - 62 - ed - eb, hat_y - 32 + ed * 0.65),
            (hcx - 28, hat_y - 4),
        ]
        r_pts = [
            (hcx + 32, hat_y - 5),
            (hcx + 58 + ed - eb * 0.5, hat_y - 29 + ed * 0.65),
            (hcx + 66, hat_y + 4),
        ]
        l_in = [(hcx - 60, hat_y + 1), (hcx - 57 - ed * 0.8 - eb * 0.8, hat_y - 22 + ed * 0.55), (hcx - 37, hat_y - 2)]
        r_in = [(hcx + 39, hat_y - 3), (hcx + 54 + ed * 0.8 - eb * 0.4, hat_y - 20 + ed * 0.55), (hcx + 59, hat_y + 1)]

    _poly(d, _rot_pts(l_pts, hcx, hcy, hat_tilt), FUR, width=4.6)
    _poly(d, _rot_pts(r_pts, hcx, hcy, hat_tilt), FUR, width=4.6)
    _poly(d, _rot_pts(l_in, hcx, hcy, hat_tilt), EAR_MINT, outline=OUTLINE, width=2.4)
    _poly(d, _rot_pts(r_in, hcx, hcy, hat_tilt), EAR_MINT, outline=OUTLINE, width=2.4)


# ---------------------------------------------------------------------------
# All 12 Unified Chibi Cat Animations (exact idle/f01 proportions & style!)
# ---------------------------------------------------------------------------

def draw_stretch_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi bow-stretch with exact reference mochi head & poking-through ears."""
    w, h = 288, 232
    im, d = _new(w, h)
    k = [0.18, 0.62, 1.00, 0.96, 0.55, 0.15][frame_idx]
    eye_mode = "open" if frame_idx in (0, 5) else ("half" if frame_idx in (1, 4) else "happy")
    ground_y = 224
    rump_y = 144 - 16 * k
    chest_y = 152 + 22 * k

    # Curved happy tail rising on left
    wag = [0, -4, -6, 3, 2, 0][frame_idx]
    tail = _catmull_rom([(52, rump_y + 18), (30, rump_y - 6), (22, rump_y - 44 + wag), (36, rump_y - 70 + wag), (52, rump_y - 62 + wag), (42, rump_y - 38 + wag), (48, rump_y + 2), (66, rump_y + 22)], 6)
    _poly(d, tail, FUR, width=4.8)

    # Stubby planted hind legs at left
    far_h = _catmull_rom([(74, rump_y + 22), (84, 198), (84, ground_y - 3), (100, ground_y), (74, ground_y + 2), (62, 194)], 6)
    near_h = _catmull_rom([(48, rump_y + 18), (54, 196), (54, ground_y - 2), (76, ground_y + 2), (46, ground_y + 2), (38, 192)], 6)
    _poly(d, far_h, FUR, width=4.8)

    # Plump bowed torso
    torso = _catmull_rom([(44, rump_y + 30), (48, rump_y + 2), (82, rump_y - 6), (124, rump_y + 12 + 16 * k), (162, chest_y - 8), (168, chest_y + 28), (118, chest_y + 28 - 8 * k), (74, rump_y + 42)], 8)
    _poly(d, torso, FUR, width=4.8)
    _poly(d, near_h, FUR, width=4.8)

    # Stretched forelegs extending forward on sill + cozy wrapped turtleneck sweater
    ext = 44 * k
    _poly(d, _catmull_rom([(154, chest_y + 8), (180 + ext * 0.7, ground_y - 10), (200 + ext, ground_y - 6), (202 + ext, ground_y + 2), (176 + ext * 0.6, ground_y + 2), (148, chest_y + 22)], 6), FUR, width=4.8)
    sw = _catmull_rom([(112, rump_y + 10 + 14 * k), (156, chest_y - 14), (174, chest_y + 10), (156, chest_y + 30), (114, chest_y + 26 - 6 * k), (104, chest_y + 2)], 8)
    _poly(d, sw, SWEATER, width=4.8)
    for rx in range(120, 158, 10):
        d.line([rx * SS, (chest_y + 17) * SS, (rx + 2) * SS, (chest_y + 25) * SS], fill=SWEATER_RIB, width=2 * SS)
    _poly(d, _catmull_rom([(142, chest_y + 10), (174 + ext * 0.7, ground_y - 6), (196 + ext, ground_y - 2), (198 + ext, ground_y + 4), (166 + ext * 0.6, ground_y + 5), (134, chest_y + 26)], 6), FUR, width=4.8)

    _draw_chibi_head_hat(d, 178 + 10 * k, 110 + 20 * k, ear_droop=0.14 * k, eye_mode=eye_mode, mouth_mode="smile", hat_tilt=-0.06, front_facing=False)
    return _fin(im, w, h)


def draw_groom_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi sitting cat licking paw & washing cheek (1:1 idle proportions)."""
    w, h = 230, 232
    im, d = _new(w, h)
    paw_h = [0.25, 0.70, 1.00, 0.75, 1.02, 0.25][frame_idx]
    lick = frame_idx in (1, 3)
    wag = [0, 5, 8, 4, -4, -2][frame_idx]
    ground_y = 224

    # Tail curled smoothly on right matching idle/f01
    _poly(d, _catmull_rom([(142, 200), (178, 198), (200, 172 + wag), (196, 152 + wag), (182, 160 + wag), (172, 184), (144, 190)], 6), FUR, width=4.8)
    # Stubby legs + tucked belly matching idle/f01 width (96px)
    _ellipse(d, 90, ground_y - 7, 17, 10, FUR, width=4.8)
    _ellipse(d, 132, ground_y - 7, 17, 10, FUR, width=4.8)
    _poly(d, _catmull_rom([(72, 208), (70, 166), (82, 140), (140, 140), (150, 168), (148, 212), (110, 216)], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, 111, 166, w_sw=96, h_sw=54)

    # Planted right arm with cute paw beans
    _poly(d, _catmull_rom([(136, 154), (152, 178), (148, 194), (130, 192), (124, 168)], 6), FUR, width=4.5)
    _draw_paw_beans(d, 139, 184, s=0.95)

    # Head matches idle/f01 center (111, 96)
    _draw_chibi_head_hat(
        d, 111 - 3 * paw_h, 96 + 3 * paw_h,
        ear_droop=0.10 * paw_h,
        eye_mode="open" if frame_idx in (0, 5) else "happy",
        mouth_mode="o" if lick else "smile",
        mouth_scale=0.65,
        hat_tilt=-0.04 * paw_h,
        front_facing=True,
    )

    # Chubby raised grooming paw rubbing cheek cleanly
    px = 78 + 14 * paw_h
    py = 178 - 64 * paw_h
    _poly(d, _catmull_rom([(74, 166), (72, 144), (px - 11, py + 8), (px + 4, py - 10), (px + 15, py + 4), (px + 4, py + 22), (88, 174)], 6), FUR, width=4.8)
    _ellipse(d, px + 2, py, 11, 10, FUR, width=4.5)
    _draw_paw_beans(d, px + 2, py, s=0.85)
    return _fin(im, w, h)


def draw_play_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi playful pounce with matching big mochi head & paw beans."""
    w, h = 250, 236
    im, d = _new(w, h)
    jump_y = [0, -10, -16, -12, -2, 0][frame_idx]
    bat_l = [0.1, 0.78, 0.65, 1.00, 0.25, 0.1][frame_idx]
    bat_r = [0.1, 0.92, 1.05, 0.60, 0.25, 0.1][frame_idx]
    ground_y = 228
    by = ground_y + jump_y

    _poly(d, _catmull_rom([(74, by - 24), (44, by - 26), (30, by - 64), (48, by - 76), (54, by - 52), (58, by - 28), (82, by - 16)], 6), FUR, width=4.8)
    _poly(d, _catmull_rom([(82, by - 28), (76, by - 6), (92, min(ground_y, by + 2)), (108, min(ground_y, by + 2)), (100, by - 22)], 6), FUR, width=4.8)
    _poly(d, _catmull_rom([(130, by - 28), (126, by - 6), (142, min(ground_y, by + 2)), (158, min(ground_y, by + 2)), (146, by - 22)], 6), FUR, width=4.8)
    _poly(d, _catmull_rom([(72, by - 16), (72, by - 64), (156, by - 64), (158, by - 16)], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, 115, by - 56, w_sw=96, h_sw=52)

    ry = by - 52 - 34 * bat_r
    _poly(d, _catmull_rom([(142, by - 66), (170, by - 72 - 12 * bat_r), (192, ry), (200, ry + 12), (170, by - 54)], 6), FUR, width=4.8)

    _draw_chibi_head_hat(
        d, 120, by - 124,
        eye_mode="excited" if frame_idx in (1, 2, 3) else ("happy" if frame_idx == 4 else "open"),
        mouth_mode="o" if frame_idx in (1, 2, 3) else "smile",
        mouth_scale=0.80,
        hat_tilt=-0.08,
        front_facing=False,
    )

    ly = by - 48 - 34 * bat_l
    _poly(d, _catmull_rom([(88, by - 60), (118, by - 66 - 10 * bat_l), (144, ly), (154, ly + 12), (120, by - 48)], 6), FUR, width=4.8)
    _draw_paw_beans(d, 146, ly + 4, s=0.85)
    return _fin(im, w, h)


def draw_yawn_cat_base(frame_idx: int) -> Image.Image:
    """5-frame sleepy chibi yawn matching idle/f01 proportions."""
    w, h = 230, 232
    im, d = _new(w, h)
    yawn_s = [0.25, 0.72, 1.00, 0.90, 0.15][frame_idx]
    eye_mode = ["half", "tight", "tight", "tight", "happy"][frame_idx]
    mouth_mode = "smile" if frame_idx == 4 else ("yawn" if frame_idx >= 1 else "o")
    ground_y = 224
    rise = 3.0 * yawn_s

    _poly(d, _catmull_rom([(142, 200), (178, 198), (200, 172), (196, 154), (182, 162), (172, 184), (144, 190)], 6), FUR, width=4.8)
    _ellipse(d, 90, ground_y - 7, 17, 10, FUR, width=4.8)
    _ellipse(d, 132, ground_y - 7, 17, 10, FUR, width=4.8)
    _poly(d, _catmull_rom([(72, 208), (70, 166), (82, 138 - rise), (140, 138 - rise), (150, 168), (148, 212), (110, 216)], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, 111, 165 - rise * 0.5, w_sw=96, h_sw=54)

    for px in (82, 140):
        _ellipse(d, px, 178, 12, 11, FUR, width=4.5)
        _draw_paw_beans(d, px, 178, s=0.9)

    _draw_chibi_head_hat(
        d, 111, 95 - rise * 1.2,
        ear_droop=0.40 * yawn_s,
        eye_mode=eye_mode,
        mouth_mode=mouth_mode,
        mouth_scale=max(0.55, yawn_s),
        hat_tilt=-0.03 * yawn_s,
        front_facing=True,
    )
    return _fin(im, w, h)


def draw_loaf_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi cat loaf with tucked paws & affectionate slow blink (matching rest/f01)."""
    w, h = 248, 216
    im, d = _new(w, h)
    eye_mode = ["open", "half", "happy", "happy", "half", "open"][frame_idx]
    breathe = [0.0, 1.5, 2.5, 1.8, 0.6, 0.0][frame_idx]
    ear_droop = [0.12, 0.22, 0.30, 0.26, 0.16, 0.06][frame_idx]
    ground_y = 208

    # Tail wrapped tightly around left flank
    _poly(d, _catmull_rom([(52, 188), (34, 194), (24, 180), (38, 164), (58, 170), (66, 188)], 6), FUR, width=4.8)
    # Plump oval cat loaf flat on sill
    _poly(d, _catmull_rom([(46, ground_y - 2), (40, 162), (66, 124 - breathe), (138, 120 - breathe), (192, 134 - breathe), (204, 172), (194, ground_y - 1), (120, ground_y + 2)], 8), FUR, width=4.8)
    # Sweater wrapped smoothly around the loaf torso & cute tucked-under paw curve
    _draw_chibi_sweater(d, 138, 162 - breathe * 0.6, w_sw=96, h_sw=46, tilt=0.03)
    _ellipse(d, 138, ground_y - 5, 16, 7, FUR, width=3.8)
    _ellipse(d, 168, ground_y - 5, 15, 7, FUR, width=3.8)

    _draw_chibi_head_hat(
        d, 138, 102 - breathe * 0.7,
        ear_droop=ear_droop,
        eye_mode=eye_mode,
        mouth_mode="smile",
        hat_tilt=-0.04,
        front_facing=False,
    )
    return _fin(im, w, h)


def draw_knead_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi making biscuits (alternating splayed paw beans + purring eyes)."""
    w, h = 236, 232
    im, d = _new(w, h)
    lift_l = [0.0, 0.85, 1.0, 0.25, 0.0, 0.0][frame_idx]
    lift_r = [0.95, 0.20, 0.0, 0.15, 0.85, 1.0][frame_idx]
    sway_y = (lift_l + lift_r) * 2.0
    wag = [0, 5, 8, 4, -4, -6][frame_idx]
    ground_y = 224

    _poly(d, _catmull_rom([(146, 200), (180, 198), (204, 172 + wag), (198, 152 + wag), (184, 160 + wag), (174, 184), (148, 190)], 6), FUR, width=4.8)
    _ellipse(d, 86, ground_y - 6, 16, 9, FUR, width=4.8)
    _ellipse(d, 146, ground_y - 6, 16, 9, FUR, width=4.8)
    _poly(d, _catmull_rom([(70, 208), (68, 166), (82, 138 + sway_y), (144, 138 + sway_y), (156, 170), (150, 212), (112, 216)], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, 113, 164 + sway_y * 0.5, w_sw=96, h_sw=54)

    _draw_chibi_head_hat(
        d, 113, 96 + sway_y * 0.7,
        ear_droop=0.18,
        eye_mode="happy" if frame_idx in (1, 2, 4, 5) else "half",
        mouth_mode="smile",
        hat_tilt=0.04 * (lift_l - lift_r),
        front_facing=True,
    )

    for px_base, lift in ((90, lift_l), (136, lift_r)):
        py = ground_y - 8 - 18.0 * lift
        _poly(d, _catmull_rom([(px_base - 11, 172), (px_base - 13 - 2 * lift, py + 2), (px_base, py + 8), (px_base + 13 + 2 * lift, py + 2), (px_base + 11, 172)], 5), FUR, width=4.5)
        _draw_paw_beans(d, px_base, py + 1, s=0.95)
    return _fin(im, w, h)


def draw_scratch_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi sitting cat scratching behind big ear with hind paw."""
    w, h = 254, 232
    im, d = _new(w, h)
    kick_p = [0.0, 0.80, 1.00, 0.68, 1.00, 0.15][frame_idx]
    kick_o = [0.0, -4.0, 5.0, -5.0, 5.0, 0.0][frame_idx]
    lean = 12.0 * kick_p
    ground_y = 224

    _poly(d, _catmull_rom([(156, 206), (192, 214), (224, 204), (232, 184), (216, 180), (198, 200), (164, 198)], 6), FUR, width=4.8)
    _ellipse(d, 152, ground_y - 6, 17, 9, FUR, width=4.8)
    _poly(d, _catmull_rom([(82 + lean * 0.4, 208), (78 + lean * 0.5, 166), (92 + lean, 138), (150 + lean, 140), (162 + lean * 0.4, 174), (156, 212), (118, 216)], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, 122 + lean * 0.6, 166, w_sw=96, h_sw=54, tilt=0.05 * kick_p)

    # Planted stubby front legs
    _poly(d, _catmull_rom([(130 + lean * 0.7, 166), (138, ground_y - 3), (154, ground_y - 3), (148 + lean * 0.5, 170)], 6), FUR, width=4.5)
    _poly(d, _catmull_rom([(102 + lean * 0.7, 166), (108, ground_y - 3), (124, ground_y - 3), (118 + lean * 0.5, 170)], 6), FUR, width=4.5)

    _draw_chibi_head_hat(
        d, 124 + lean, 96 + 10 * kick_p,
        ear_droop=0.35 * kick_p,
        eye_mode="tight" if kick_p > 0.4 else "open",
        mouth_mode="smile",
        hat_tilt=0.14 * kick_p,
        front_facing=False,
    )

    fx = 74 + kick_o * 0.5 if kick_p > 0.35 else 72
    fy = ground_y - 8 - 108 * kick_p + kick_o
    # Chunky haunch hip curve supporting the hind paw scratching behind the ear
    _poly(d, _catmull_rom([(86, 212), (60, 206), (52, 182 - 22 * kick_p), (68, 164 - 24 * kick_p), (92, 188), (94, 212)], 6), FUR, width=4.8)
    _poly(d, _catmull_rom([(72, 190 - 18 * kick_p), (58, 174 - 26 * kick_p), (fx - 12, fy + 10), (fx + 4, fy - 10), (fx + 16, fy + 4), (82, 174 - 18 * kick_p), (90, 198 - 14 * kick_p)], 6), FUR, width=4.8)
    _draw_paw_beans(d, fx + 2, fy + 1, s=0.90)
    return _fin(im, w, h)


def draw_birdwatch_cat_base(frame_idx: int) -> Image.Image:
    """6-frame alert bug/snowflake tracking with giant hunter pupils & ekekek chatter."""
    w, h = 248, 232
    im, d = _new(w, h)
    hx = [0, 3, 5, 4, 2, 0][frame_idx]
    hy = [0, -2, -4, -3, -1, 0][frame_idx]
    chat = frame_idx in (1, 3, 4)
    flick = [-8, 6, 14, -4, 12, 2][frame_idx]
    ground_y = 224

    _poly(d, _catmull_rom([(68, 202), (42, 198), (24, 172 + flick * 0.4), (18, 140 + flick), (34, 134 + flick), (38, 166 + flick * 0.3), (56, 188), (78, 192)], 6), FUR, width=4.8)
    _ellipse(d, 90, ground_y - 7, 17, 10, FUR, width=4.8)
    _ellipse(d, 136, ground_y - 7, 17, 10, FUR, width=4.8)
    _poly(d, _catmull_rom([(72, 208), (70, 166), (86, 138), (144, 136), (156, 168), (150, 212), (112, 216)], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, 115, 165, w_sw=96, h_sw=54)

    for px in (100, 136):
        _poly(d, _catmull_rom([(px - 10, 168), (px - 11, ground_y - 4), (px + 11, ground_y - 4), (px + 10, 168)], 5), FUR, width=4.5)

    _draw_chibi_head_hat(
        d, 122 + hx, 96 + hy,
        ear_droop=-0.10,
        eye_mode="excited",
        mouth_mode="o" if chat else "smile",
        mouth_scale=0.55,
        hat_tilt=-0.06,
        front_facing=False,
    )
    return _fin(im, w, h)


def draw_roll_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi sunbathing belly-roll waving stubby bean-paws."""
    w, h = 280, 214
    im, d = _new(w, h)
    bt = [0.25, 0.72, 1.00, 0.96, 0.85, 0.35][frame_idx]
    wave = [0, 7, -6, 8, -4, 2][frame_idx]
    eye_mode = "open" if frame_idx == 0 else ("happy" if frame_idx in (2, 3, 4) else "half")
    ground_y = 206

    _poly(d, _catmull_rom([(204, 184), (234, 182), (254, 164 - wave * 0.8), (250, 144 - wave * 0.8), (234, 152 - wave * 0.6), (226, 170), (202, 174)], 6), FUR, width=4.8)
    _poly(d, _catmull_rom([(108, 192), (112, 154 - 5 * bt), (156, 140 - 6 * bt), (202, 148 - 5 * bt), (216, 176), (204, ground_y - 2), (140, ground_y + 1)], 8), FUR, width=4.8)
    _draw_chibi_sweater(d, 148, 162 - 4 * bt, w_sw=92, h_sw=50, tilt=-1.15)

    hu = 18.0 * bt + wave * 0.6
    _poly(d, _catmull_rom([(192, 162), (206, 138 - hu * 0.5), (222, 132 - hu), (210, 120 - hu), (190, 136 - hu * 0.5), (178, 164)], 6), FUR, width=4.8)
    _draw_paw_beans(d, 212, 128 - hu, s=0.85)

    for bx, by_o, amp in ((132, 136, 1.0), (158, 132, -0.8)):
        py = by_o - 14.0 * bt + wave * amp
        _poly(d, _catmull_rom([(bx - 11, 156), (bx - 9, py + 4), (bx, py - 9), (bx + 12, py - 2), (bx + 11, py + 12), (bx + 4, 158)], 6), FUR, width=4.8)
        _draw_paw_beans(d, bx + 1, py + 1, s=0.85)

    _draw_chibi_head_hat(
        d, 96, 126 + 8 * bt,
        ear_droop=0.22 * bt,
        eye_mode=eye_mode,
        mouth_mode="smile",
        hat_tilt=-0.22 * bt,
        front_facing=False,
    )
    return _fin(im, w, h)


def draw_harvest_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi harvest animation: standing excitedly shaking tree/wheat with bean paws."""
    w, h = 258, 236
    im, d = _new(w, h)
    ry = [0, -7, -10, -8, -10, -2][frame_idx]
    bat_l = [0.2, 1.0, 0.55, 1.05, 0.50, 0.15][frame_idx]
    bat_r = [0.2, 0.55, 1.05, 0.50, 1.00, 0.15][frame_idx]
    eye_mode = "open" if frame_idx == 0 else ("happy" if frame_idx == 5 else "excited")
    mouth_mode = "o" if frame_idx in (1, 2, 3, 4) else "smile"
    ground_y = 228
    by = ground_y + ry

    _poly(d, _catmull_rom([(64, by - 26), (38, by - 26), (24, by - 56), (38, by - 70), (48, by - 50), (54, by - 28), (74, by - 18)], 6), FUR, width=4.8)
    _ellipse(d, 86, ground_y - 6, 16, 9, FUR, width=4.8)
    _ellipse(d, 134, ground_y - 6, 16, 9, FUR, width=4.8)
    _poly(d, _catmull_rom([(68, by - 16), (68, by - 64), (154, by - 64), (156, by - 16)], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, 112, by - 56, w_sw=96, h_sw=54)

    p_ry = by - 58 - 32 * bat_r
    _poly(d, _catmull_rom([(142, by - 70), (170, by - 76 - 12 * bat_r), (194, p_ry), (204, p_ry + 10), (174, by - 56)], 6), FUR, width=4.8)

    _draw_chibi_head_hat(
        d, 114, by - 124,
        eye_mode=eye_mode,
        mouth_mode=mouth_mode,
        mouth_scale=0.65,
        hat_tilt=-0.07,
        front_facing=False,
    )

    p_ly = by - 52 - 30 * bat_l
    _poly(d, _catmull_rom([(120, by - 64), (150, by - 68 - 10 * bat_l), (178, p_ly), (188, p_ly + 10), (152, by - 50)], 6), FUR, width=4.8)
    _draw_paw_beans(d, 180, p_ly + 4, s=0.85)
    return _fin(im, w, h)


def draw_fertilize_cat_base(frame_idx: int) -> Image.Image:
    """6-frame chibi fertilizing animation holding a warm kraft fertilizer pouch (matches water/f01)."""
    w, h = 258, 236
    im, d = _new(w, h)
    # 0 hold bag upright -> 1..4 tilt & shake fertilizer granules toward crop -> 5 return upright
    tilt_p = [0.0, 0.55, 1.00, 0.85, 1.00, 0.15][frame_idx]
    shake_y = [0, -3, 3, -4, 2, 0][frame_idx]
    eye_mode = "open" if frame_idx in (0, 5) else ("happy" if frame_idx in (2, 4) else "open")
    ground_y = 228

    _poly(d, _catmull_rom([(62, 202), (38, 198), (24, 170), (36, 152), (48, 160), (48, 184), (72, 192)], 6), FUR, width=4.8)
    _ellipse(d, 86, ground_y - 7, 17, 10, FUR, width=4.8)
    _ellipse(d, 134, ground_y - 7, 17, 10, FUR, width=4.8)
    _poly(d, _catmull_rom([(68, 210), (66, 166), (80, 138), (144, 138), (154, 168), (148, 212), (110, 216)], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, 111, 165, w_sw=96, h_sw=54)

    # Mint sweater sleeve reaching arm out to grip kraft pouch (matching water/f01!)
    _poly(d, _catmull_rom([(136, 148), (160, 156 + shake_y * 0.7), (162, 174 + shake_y * 0.7), (136, 172)], 6), SWEATER, width=4.2)

    # Warm kraft fertilizer pouch held on right side (x ~ 162..234, y ~ 120..208)
    bcx, bcy = 194, 166 + shake_y
    b_rot = 0.62 * tilt_p
    bag_pts = _rot_pts([
        (bcx - 20, bcy - 26), (bcx + 20, bcy - 26),
        (bcx + 26, bcy + 26), (bcx, bcy + 30), (bcx - 26, bcy + 26),
    ], bcx, bcy, b_rot)
    _poly(d, bag_pts, POUCH_KRAFT, width=4.5)
    # Rolled sack top cuff
    cuff = _rot_pts([
        (bcx - 23, bcy - 22), (bcx - 18, bcy - 34),
        (bcx + 18, bcy - 34), (bcx + 23, bcy - 22),
    ], bcx, bcy, b_rot)
    _poly(d, cuff, POUCH_SHADE, width=4.0)
    # Green leaf sprout badge right in center of fertilizer sack
    leaf_pt = _rot_pts([(bcx, bcy + 8), (bcx - 9, bcy - 4), (bcx, bcy - 10), (bcx + 9, bcy - 4)], bcx, bcy, b_rot)
    _poly(d, leaf_pt, POUCH_LEAF, width=2.8)

    # Near paw gripping pouch cleanly
    _ellipse(d, 164, 170 + shake_y, 12, 10, FUR, width=4.5)
    _draw_paw_beans(d, 164, 170 + shake_y, s=0.85)

    _draw_chibi_head_hat(
        d, 112, 96 + shake_y * 0.3,
        ear_droop=0.0,
        eye_mode=eye_mode,
        mouth_mode="smile",
        hat_tilt=0.05 * tilt_p,
        front_facing=False,
    )
    return _fin(im, w, h)


def draw_hiss_cat_base(frame_idx: int) -> Image.Image:
    """8-frame chibi arch-back puffed hiss sharing exact idle/f01 head, ears & braided straw hat!

    Starts near idle/crawl height in f01 (~232px), swells cleanly up to ~1.25x puffed arch (~280px)
    with organic arched hackles, shaggy bottle-brush tail, raised warning paw & fierce slit eyes.
    """
    w, h = 336, 290
    im, d = _new(w, h)

    arch_c = [0.18, 0.58, 0.94, 1.00, 1.04, 0.97, 1.06, 0.99]
    arch = arch_c[frame_idx]
    coil_y = [8.0, -3.0, -8.0, -2.0, -4.0, 2.0, -6.0, 0.0][frame_idx]
    hackle_s = [0.18, 0.65, 0.98, 1.00, 1.05, 0.95, 1.10, 0.98][frame_idx]
    eye_anger = [0.22, 0.66, 0.95, 1.00, 1.00, 1.00, 1.00, 1.00][frame_idx]
    mouth_s = [0.0, 0.38, 0.85, 0.95, 1.00, 0.82, 1.00, 0.86][frame_idx]
    wag = [0.0, -5.0, -7.0, 2.0, -6.0, 4.0, -7.0, 3.0][frame_idx]
    swat = [0.0, 4.0, 10.0, 6.0, 24.0, 4.0, 30.0, 8.0][frame_idx]
    ground_y = 280

    # 1) Shaggy bottle-brush S-hook tail
    t_lift = 46.0 * arch
    tb = 14.0 * (1.0 + 0.25 * arch)
    t_by = 200 - 34 * arch + coil_y * 0.5
    tail_core = _catmull_rom([
        (92, t_by), (64, t_by - 14), (48, t_by - 50 - t_lift * 0.35 + wag),
        (46, 98 - t_lift * 0.6 + wag), (68, 72 - t_lift * 0.5 + wag),
        (78 - tb * 0.3, 56 - t_lift * 0.5 + wag), (48 - tb * 0.5, 50 - t_lift * 0.5 + wag),
        (24 - tb * 0.4, 78 - t_lift * 0.6 + wag), (18 - tb * 0.4, 122 - t_lift * 0.6 + wag),
        (30 - tb * 0.2, 174 - t_lift * 0.4 + wag), (54, t_by + 16), (86, t_by + 24),
    ], 6)
    tail_spurs = []
    if arch > 0.35:
        for sx, sy, nxd, nyd, sh in (
            (22 - tb * 0.4, 122 - t_lift * 0.6 + wag, -1.0, -0.2, 14 * arch),
            (24 - tb * 0.4, 88 - t_lift * 0.6 + wag, -0.9, -0.5, 15 * arch),
            (44 - tb * 0.4, 54 - t_lift * 0.5 + wag, -0.4, -0.9, 14 * arch),
        ):
            tail_spurs.append([(sx - 4, sy + 10), (sx + nxd * sh, sy + nyd * sh), (sx + 4, sy - 10)])

    # 2) Braced rigid legs & threatening raised swat paw
    lt_y = 212 - 22 * arch + coil_y * 0.5
    far_h = _catmull_rom([(106, lt_y), (118, 236), (116, ground_y - 8), (132, ground_y - 2), (106, ground_y), (98, 234)], 6)
    near_h = _catmull_rom([(68, lt_y - 6), (88, 230), (86, ground_y - 8), (104, ground_y), (72, ground_y), (62, 232)], 6)
    far_f = _catmull_rom([(174, lt_y), (190, 236), (202, ground_y - 5), (182, ground_y), (168, 234)], 6)
    near_f = _catmull_rom([
        (150, lt_y - 2), (164 + swat * 0.5, 234 - swat * 0.7),
        (174 + swat * 1.1, ground_y - 7 - swat * 1.2),
        (150 + swat, ground_y - swat), (140, 232 - swat * 0.3),
    ], 6)

    # 3) High arched spine + curved flame hackles
    peak_y = 166 - 62 * arch + coil_y
    torso = _catmull_rom([
        (64, 218 - 14 * arch + coil_y * 0.4),
        (62, 174 - 28 * arch + coil_y * 0.6),
        (82, peak_y + 18), (116, peak_y), (154, peak_y + 6),
        (188, 156 - 16 * arch + coil_y * 0.6),
        (196, 208 - 12 * arch + coil_y * 0.4),
        (146, 212 - 20 * arch + coil_y * 0.4),
        (98, 214 - 16 * arch + coil_y * 0.4),
    ], 8)
    hackles = []
    if hackle_s > 0.14:
        for hx, hy, ang, rise in (
            (166, peak_y + 12, -0.95, 22),
            (144, peak_y + 3,  -1.22, 29),
            (122, peak_y + 1,  -1.48, 32),
            (100, peak_y + 5,  -1.72, 28),
            (82,  peak_y + 16, -2.02, 22),
        ):
            rl = rise * hackle_s
            tx_d, ty_d = math.cos(ang), math.sin(ang)
            px_d, py_d = -ty_d * 11.5, tx_d * 11.5
            hackles.append(_catmull_rom([
                (hx - px_d, hy - py_d),
                (hx + tx_d * rl * 0.45 - px_d * 0.55, hy + ty_d * rl * 0.45 - py_d * 0.55),
                (hx + tx_d * rl, hy + ty_d * rl),
                (hx + tx_d * rl * 0.42 + px_d * 0.55, hy + ty_d * rl * 0.42 + py_d * 0.55),
                (hx + px_d, hy + py_d),
            ], 4))

    _poly(d, far_h, FUR, width=4.8)
    _poly(d, far_f, FUR, width=4.8)
    for sh in [tail_core, torso, near_h, near_f] + hackles + tail_spurs:
        _poly(d, sh, FUR, outline=OUTLINE, width=4.8)
    for sh in [tail_core, torso, near_h, near_f] + hackles + tail_spurs:
        _poly(d, sh, FUR, outline=None, width=0)

    # Knitted sweater across puffed arched torso
    sw = _catmull_rom([
        (124, peak_y + 12), (164, peak_y + 14),
        (198, 156 - 14 * arch + coil_y * 0.6), (196, 212 - 12 * arch + coil_y * 0.4),
        (146, 214 - 16 * arch + coil_y * 0.4), (118, 184 - 12 * arch + coil_y * 0.4),
    ], 8)
    _poly(d, sw, SWEATER, width=4.8)
    for rx in range(140, 192, 10):
        d.line([rx * SS, (200 - 12 * arch + coil_y * 0.4) * SS, (rx + 2) * SS, (208 - 12 * arch + coil_y * 0.4) * SS], fill=SWEATER_RIB, width=2 * SS)
    _poly(d, near_f, FUR, outline=OUTLINE, width=4.8)

    # Cheek fluff tufts on back cheek + SAME iconic 74x50 head + 100px braided hat + pinned poke-through ears!
    hcx = 218 + 6 * arch
    hcy = 148 + 4 * arch + coil_y * 0.6
    if arch > 0.35:
        for cy_o, dx_t in ((4, -15), (18, -12)):
            _poly(d, [(hcx - 64, hcy + cy_o - 8), (hcx - 72 + dx_t * arch, hcy + cy_o), (hcx - 64, hcy + cy_o + 8)], FUR, width=4.2)

    _draw_chibi_head_hat(
        d, hcx, hcy,
        ear_droop=0.15 * arch,
        eye_mode="angry",
        mouth_mode="hiss" if mouth_s >= 0.2 else "smile",
        mouth_scale=max(0.5, mouth_s),
        hat_tilt=-0.06,
        front_facing=False,
        head_rx=74.0,
        head_ry=49.0,
        hat_rx=100.0,
        ear_back=0.85 * arch,
        eye_anger=eye_anger,
    )
    return _fin(im, w, h)


def _draw_splash_fx(d, cx: float, cy: float, power: float = 1.0, flip: bool = False, crown: bool = True):
    """Draw expressive curved cartoon water-crown arcs & droplets (protected from breed recolor)."""
    if power <= 0.05:
        return
    S_EDGE = (52, 136, 198, 255)   # rich cerulean water rim (max>88 so protected from fur mask)
    S_CYAN = (82, 196, 246, 255)
    S_LITE = (168, 236, 255, 255)
    sx = -1.0 if flip else 1.0

    if crown:
        fan_pts = _catmull_rom([
            (cx - 18 * sx * power, cy + 4),
            (cx - 24 * sx * power, cy - 16 * power),
            (cx - 11 * sx * power, cy - 11 * power),
            (cx - 2 * sx * power, cy - 26 * power),
            (cx + 8 * sx * power, cy - 12 * power),
            (cx + 24 * sx * power, cy - 20 * power),
            (cx + 22 * sx * power, cy + 5),
            (cx, cy + 8),
        ], 5)
        _poly(d, fan_pts, S_CYAN, outline=S_EDGE, width=2.8)
        hi_pts = _catmull_rom([
            (cx - 10 * sx * power, cy - 2),
            (cx - 2 * sx * power, cy - 17 * power),
            (cx + 10 * sx * power, cy - 6 * power),
            (cx + 8 * sx * power, cy + 3),
        ], 5)
        _poly(d, hi_pts, S_LITE, outline=None, width=0)

    # Flying water teardrops along ballistic arcs (always crisp & distinct)
    drops = [
        (-28, -24, 4.8, -0.5),
        (-10, -34, 4.2, -0.15),
        (16, -32, 5.0, 0.35),
        (32, -21, 4.4, 0.65),
    ]
    for dx_d, dy_d, r_d, rot_d in drops:
        bx = cx + dx_d * sx * power
        by = cy + dy_d * power
        _ellipse(d, bx, by, r_d * 0.72, r_d * 1.15, S_LITE, outline=S_EDGE, width=2.2, rot=rot_d * sx)


def _draw_cuffed_forearm(d, sh_x: float, sh_y: float, paw_x: float, paw_y: float, with_beans: bool = True):
    """Draw short cozy mint sweater cuff near shoulder + soft dark furry forearm & paw."""
    # Upper arm sleeve cuff (short ~38% reach from shoulder toward paw)
    cx_e = sh_x + (paw_x - sh_x) * 0.42
    cy_e = sh_y + (paw_y - sh_y) * 0.42
    dx, dy = paw_x - sh_x, paw_y - sh_y
    L = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    # Dark furry forearm extending cleanly from sleeve cuff to paw
    _poly(d, _catmull_rom([
        (cx_e - nx * 8, cy_e - ny * 8),
        (paw_x - nx * 7, paw_y - ny * 7),
        (paw_x + nx * 7, paw_y + ny * 7),
        (cx_e + nx * 8, cy_e + ny * 8),
    ], 5), FUR, width=4.4)
    _poly(d, _catmull_rom([
        (sh_x - nx * 10, sh_y - ny * 10),
        (cx_e - nx * 10, cy_e - ny * 10),
        (cx_e + nx * 10, cy_e + ny * 10),
        (sh_x + nx * 10, sh_y + ny * 10),
    ], 5), SWEATER, width=4.2)
    _ellipse(d, paw_x, paw_y, 12.2, 10.2, FUR, width=4.5)
    if with_beans:
        _draw_paw_beans(d, paw_x, paw_y + 1, s=0.80)


def draw_splash_cat_base(frame_idx: int) -> Image.Image:
    """6-frame dynamic pond-edge water splashing: wind-up -> right slap splash -> left slap splash -> joyful hop!"""
    w, h = 266, 238
    im, d = _new(w, h)
    ground_y = 228

    dip = [2.0, 11.0, 4.0, 12.0, -7.0, 1.0][frame_idx]
    fwd = [0.0, 8.0, 3.0, 11.0, 4.0, 1.0][frame_idx]
    wag = [-4.0, 10.0, -8.0, 14.0, -6.0, 0.0][frame_idx]
    slap_pow = [0.0, 0.95, 0.55, 1.12, 0.62, 0.0][frame_idx]
    has_crown = frame_idx in (1, 3)

    _poly(d, _catmull_rom([
        (68, 208), (40, 200), (22, 162 + wag), (38, 134 + wag),
        (52, 146 + wag), (52, 182), (78, 194),
    ], 6), FUR, width=4.8)

    _ellipse(d, 86, ground_y - 7, 18, 10, FUR, width=4.8)
    _ellipse(d, 130, ground_y - 7, 17, 10, FUR, width=4.8)

    scx = 112.0 + fwd * 0.55
    scy = 166.0 + dip * 0.45
    _poly(d, _catmull_rom([
        (66, 212), (66, 168 + dip * 0.3), (84 + fwd * 0.4, 136 + dip * 0.5),
        (146 + fwd * 0.7, 138 + dip * 0.5), (156 + fwd * 0.4, 176 + dip * 0.3),
        (148, 214), (108, 218),
    ], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, scx, scy, w_sw=96, h_sw=52, tilt=0.04 + dip * 0.008)

    r_arm_pos = [
        (158, 148),
        (192, 214),
        (170, 178),
        (164, 186),
        (168, 176),
        (158, 198),
    ][frame_idx]
    l_arm_pos = [
        (146, 202),
        (154, 192),
        (162, 146),
        (202, 215),
        (184, 168),
        (172, 202),
    ][frame_idx]

    _draw_cuffed_forearm(d, scx + 24, scy - 6, r_arm_pos[0], r_arm_pos[1], with_beans=(frame_idx != 1))

    eye_m = "happy" if frame_idx in (1, 3, 4) else ("excited" if frame_idx in (0, 2) else "open")
    mouth_m = "o" if frame_idx in (1, 2, 3, 4) else "smile"
    _draw_chibi_head_hat(
        d, 118 + fwd * 0.85, 96 + dip * 0.65,
        ear_droop=0.08 if frame_idx in (0, 2) else 0.0,
        eye_mode=eye_m,
        mouth_mode=mouth_m,
        mouth_scale=0.72,
        hat_tilt=0.06 if frame_idx in (1, 3) else -0.04,
        front_facing=False,
    )

    _draw_cuffed_forearm(d, scx + 12, scy + 2, l_arm_pos[0], l_arm_pos[1], with_beans=(frame_idx != 3))

    if slap_pow > 0.05:
        imp_x = 196.0 if frame_idx != 3 else 206.0
        imp_y = ground_y - 10.0 if has_crown else ground_y - 20.0
        _draw_splash_fx(d, imp_x, imp_y, power=slap_pow, flip=(frame_idx == 2), crown=has_crown)

    return _fin(im, w, h)


def _draw_held_koi(d, fx: float, fy: float, angle_rad: float, bend: float = 0.0, scale: float = 1.0):
    """Draw a flexible curved coral-gold koi whose outline (>88 RGB) is preserved across breeds."""
    KOI_EDGE = (94, 52, 34, 255)   # R=94 avoids segment_sprite dark_raw (<88) fur classification
    FISH_CORAL = (246, 114, 52, 255)
    FISH_PEACH = (252, 188, 120, 255)
    FISH_GOLD = (252, 206, 86, 255)
    FISH_SPOT = (254, 240, 218, 255)

    def T(pts):
        spts = []
        for x, y in pts:
            dx = (x - fx) * scale
            dy = (y - fy) * scale + bend * ((x - fx) * 0.055) ** 2 * 10.0 * scale
            spts.append((fx + dx, fy + dy))
        return _rot_pts(spts, fx, fy, angle_rad)

    dorsal = _catmull_rom(T([(fx - 4, fy - 11), (fx + 4, fy - 22), (fx + 16, fy - 17), (fx + 18, fy - 7)]), 6)
    tail = _catmull_rom(T([
        (fx + 19, fy - 3), (fx + 32, fy - 14), (fx + 44, fy - 15),
        (fx + 36, fy - 1), (fx + 44, fy + 12), (fx + 31, fy + 12), (fx + 19, fy + 4),
    ]), 6)
    body = _catmull_rom(T([
        (fx - 26, fy), (fx - 18, fy - 11), (fx - 2, fy - 14),
        (fx + 14, fy - 8), (fx + 22, fy - 3), (fx + 22, fy + 4),
        (fx + 13, fy + 11), (fx - 4, fy + 13), (fx - 19, fy + 10),
    ]), 7)
    belly = _catmull_rom(T([
        (fx - 16, fy + 3), (fx - 4, fy + 10), (fx + 11, fy + 8),
        (fx + 16, fy + 3), (fx, fy + 3),
    ]), 5)
    spot = _catmull_rom(T([
        (fx, fy - 11), (fx + 10, fy - 9), (fx + 12, fy - 2), (fx + 1, fy - 4),
    ]), 5)
    pec = _catmull_rom(T([(fx - 3, fy + 2), (fx + 4, fy + 12), (fx + 10, fy + 8), (fx + 3, fy + 1)]), 5)

    _poly(d, tail, FISH_GOLD, outline=KOI_EDGE, width=3.0)
    _poly(d, dorsal, FISH_GOLD, outline=KOI_EDGE, width=2.8)
    _poly(d, body, FISH_CORAL, outline=KOI_EDGE, width=3.4)
    _poly(d, belly, FISH_PEACH, outline=None, width=0)
    _poly(d, spot, FISH_SPOT, outline=None, width=0)
    _poly(d, pec, FISH_GOLD, outline=KOI_EDGE, width=2.2)

    ex, ey = T([(fx - 15, fy - 3)])[0]
    _ellipse(d, ex, ey, 3.8 * scale, 3.9 * scale, SCLERA, outline=KOI_EDGE, width=1.9)
    _ellipse(d, ex - 0.5 * scale, ey, 1.9 * scale, 1.9 * scale, (32, 22, 18, 255), outline=None, width=0)


def draw_fish_cat_base(frame_idx: int) -> Image.Image:
    """6-frame organic fishing arc: hunter crouch -> lunge splash scoop -> mid-air catch -> two-paw fish hug!"""
    w, h = 276, 240
    im, d = _new(w, h)
    ground_y = 230

    # Keyframe motion parameters:
    # 0: low stalk crouch gazing intently down at pond
    # 1: forward lunge & BOTH paws scoop UP through water crown with coral koi bursting upward!
    # 2: hop back upright hoisting curved wet koi high in front
    # 3: proud two-paw koi cradle right in front of chest (matching new EXE icon!)
    # 4: happy wriggle sway in two-paw hug
    # 5: warm smug cuddle settle
    crouch = [14.0, 15.0, -5.0, -1.0, -3.0, 0.0][frame_idx]
    fwd = [-4.0, 16.0, 6.0, 2.0, 1.0, 0.0][frame_idx]
    wag = [8.0, 16.0, -8.0, 10.0, -9.0, 2.0][frame_idx]

    # Excited wagging tail
    _poly(d, _catmull_rom([
        (68 + fwd * 0.4, 206), (40 + fwd * 0.3, 202),
        (20, 174 + wag), (34, 144 + wag),
        (48, 156 + wag), (50, 186), (76, 194),
    ], 6), FUR, width=4.8)

    # Planted feet
    _ellipse(d, 86 + max(0.0, fwd * 0.25), ground_y - 7, 17, 10, FUR, width=4.8)
    _ellipse(d, 134 + max(0.0, fwd * 0.4), ground_y - 7, 17, 10, FUR, width=4.8)

    # Rounded torso & knit sweater leaning strongly during stalk/lunge (f0..f1), sitting proud (f3..f5)
    scx = 110.0 + fwd * 0.6
    scy = 166.0 + crouch * 0.45
    _poly(d, _catmull_rom([
        (68, 214), (66 + fwd * 0.3, 170 + crouch * 0.3),
        (82 + fwd * 0.5, 138 + crouch * 0.55), (144 + fwd * 0.8, 138 + crouch * 0.55),
        (156 + fwd * 0.5, 172 + crouch * 0.35), (148, 214), (108, 218),
    ], 7), FUR, width=4.8)
    _draw_chibi_sweater(d, scx, scy, w_sw=96, h_sw=53, tilt=0.012 * crouch)

    # Head & hat
    eye_mode = ["excited", "excited", "excited", "happy", "happy", "open"][frame_idx]
    mouth_mode = ["smile", "o", "o", "o", "smile", "smile"][frame_idx]
    hat_tilt = [0.09, 0.12, -0.07, -0.05, 0.04, -0.02][frame_idx]
    _draw_chibi_head_hat(
        d, 114 + fwd * 0.85, 96 + crouch * 0.6,
        ear_droop=0.10 if frame_idx == 0 else 0.0,
        eye_mode=eye_mode,
        mouth_mode=mouth_mode,
        mouth_scale=0.76,
        hat_tilt=hat_tilt,
        front_facing=(frame_idx >= 3),
    )

    if frame_idx == 0:
        for px, py in ((138, 200), (160, 204)):
            _draw_cuffed_forearm(d, scx + 14, scy - 4, px, py, with_beans=True)
    elif frame_idx == 1:
        _draw_splash_fx(d, 204, 212, power=1.08, flip=False, crown=True)
        for px, py in ((170, 198), (192, 192)):
            _draw_cuffed_forearm(d, scx + 20, scy - 4, px, py, with_beans=False)
        _draw_held_koi(d, 210, 178, angle_rad=-0.68, bend=-0.38, scale=0.96)
    elif frame_idx == 2:
        _draw_splash_fx(d, 196, 214, power=0.60, flip=False, crown=False)
        _draw_cuffed_forearm(d, scx + 2, scy - 4, 144, 170, with_beans=False)
        _draw_cuffed_forearm(d, scx + 22, scy - 6, 174, 166, with_beans=False)
        _draw_held_koi(d, 168, 160, angle_rad=-0.28, bend=0.30, scale=1.02)
        for px, py in ((144, 170), (174, 166)):
            _ellipse(d, px, py, 11.5, 9.5, FUR, width=4.4)
    else:
        # Frames 3..5: Two-paw proud hug / cradle right across chest (matches icon!)
        fish_ang = [-0.14, 0.08, -0.10][frame_idx - 3]
        fish_bend = [0.22, -0.32, 0.06][frame_idx - 3]
        bob_f = [-2.0, 2.0, 0.0][frame_idx - 3]
        fcx_h, fcy_h = scx + 10.0, 166.0 + bob_f
        # Extended cradling mint sleeves
        _poly(d, _catmull_rom([(scx - 36, scy - 6), (fcx_h - 36, fcy_h + 6), (fcx_h - 24, fcy_h + 18), (scx - 24, scy + 16)], 5), SWEATER, width=4.2)
        _poly(d, _catmull_rom([(scx + 32, scy - 6), (fcx_h + 26, fcy_h + 6), (fcx_h + 16, fcy_h + 18), (scx + 22, scy + 16)], 5), SWEATER, width=4.2)
        _draw_held_koi(d, fcx_h, fcy_h, angle_rad=fish_ang, bend=fish_bend, scale=1.08)
        # Cute hugging dark mitten paws cradling belly from underneath (left & right!)
        for px, py in ((fcx_h - 28, fcy_h + 11), (fcx_h + 18, fcy_h + 13)):
            _ellipse(d, px, py, 12.2, 10.0, FUR, width=4.5)
    return _fin(im, w, h)
