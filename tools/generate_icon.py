"""Update assets/app.ico: keep exact original kitty illustration while cradling a cute koi fish in its paws."""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SS = 4
OUTLINE = (62, 38, 26, 255)


def _catmull_rom(ctrl_pts, samples=10):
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


def _poly(draw, pts, fill, outline=OUTLINE, width=3.2):
    spts = [(x * SS, y * SS) for x, y in pts]
    if outline and width > 0:
        w_px = max(1, int(round(width * SS)))
        r = w_px / 2.0
        draw.polygon(spts, fill=fill)
        n = len(spts)
        for i in range(n):
            p1, p2 = spts[i], spts[(i + 1) % n]
            draw.line([p1, p2], fill=outline, width=w_px)
            draw.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=outline)
        draw.polygon(spts, fill=fill)
    else:
        draw.polygon(spts, fill=fill)


def _ellipse(draw, cx, cy, rx, ry, fill, outline=OUTLINE, width=3.2, rot=0.0):
    pts = []
    ca, sa = math.cos(rot), math.sin(rot)
    for i in range(36):
        a = 2 * math.pi * i / 36
        px, py = rx * math.cos(a), ry * math.sin(a)
        if rot:
            px, py = px * ca - py * sa, px * sa + py * ca
        pts.append((cx + px, cy + py))
    _poly(draw, pts, fill, outline=outline, width=width)


def _rot_pts(pts, cx, cy, rad):
    ca, sa = math.cos(rad), math.sin(rad)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def build_fish_holding_icon(orig_png_path: str | None = None) -> Image.Image:
    ico_path = os.path.join(ROOT, "assets", "app.ico")
    if orig_png_path and os.path.isfile(orig_png_path):
        base = Image.open(orig_png_path).convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)
    else:
        base = Image.open(ico_path).convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)

    # Fish geometry: cradled diagonally across left paw (60,168) -> right paw (116,174)
    # Head on left/upper-left (x~60, y~154), plump coral body resting cleanly in paws,
    # forked tail waving cheerfully upward-right (x~136..158, y~144..176).
    ov = Image.new("RGBA", (256 * SS, 256 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    fcx, fcy = 96.0, 156.0
    ang = -0.14  # gentle lively tilt upward-right

    def P(pts):
        return _rot_pts(pts, fcx, fcy, ang)

    # 1. Soft shadow beneath fish resting against sweater
    shadow_pts = P([
        (fcx - 32, fcy + 5), (fcx - 14, fcy + 18), (fcx + 14, fcy + 17),
        (fcx + 34, fcy + 9), (fcx + 54, fcy + 14), (fcx + 46, fcy + 1),
        (fcx + 14, fcy - 5), (fcx - 16, fcy - 4),
    ])
    sh_im = Image.new("RGBA", (256 * SS, 256 * SS), (0, 0, 0, 0))
    ImageDraw.Draw(sh_im).polygon([(x * SS, y * SS) for x, y in shadow_pts], fill=(24, 52, 42, 76))
    sh_im = sh_im.filter(ImageFilter.GaussianBlur(radius=3.2 * SS))

    # 2. Dorsal fin crest along upper back (clear of chin)
    dorsal = _catmull_rom(P([
        (fcx - 6, fcy - 13), (fcx + 4, fcy - 25), (fcx + 20, fcy - 20), (fcx + 23, fcy - 8),
    ]), 8)
    _poly(d, dorsal, (252, 198, 86, 255), outline=OUTLINE, width=2.8)

    # 3. Flowing S-curved forked goldfish/koi tail flaring cheerfully on right
    tail = _catmull_rom(P([
        (fcx + 25, fcy - 4), (fcx + 41, fcy - 17), (fcx + 56, fcy - 19),
        (fcx + 46, fcy - 2), (fcx + 57, fcy + 13), (fcx + 40, fcy + 13),
        (fcx + 24, fcy + 4),
    ]), 7)
    _poly(d, tail, (252, 206, 94, 255), outline=OUTLINE, width=3.0)
    for ry_o in (-6.0, 0.0, 5.2):
        p0, p1 = P([(fcx + 29, fcy + ry_o * 0.2), (fcx + 47, fcy + ry_o)])
        d.line([p0[0] * SS, p0[1] * SS, p1[0] * SS, p1[1] * SS], fill=(235, 134, 62, 255), width=int(1.8 * SS))

    # 4. Plump curved fish body with dark outline + sunny coral coat + creamy belly highlight
    body_ctrl = [
        (fcx - 34, fcy + 1),
        (fcx - 26, fcy - 13),
        (fcx - 4, fcy - 17),
        (fcx + 17, fcy - 11),
        (fcx + 28, fcy - 4),
        (fcx + 27, fcy + 5),
        (fcx + 13, fcy + 13),
        (fcx - 10, fcy + 15),
        (fcx - 28, fcy + 11),
    ]
    body_pts = _catmull_rom(P(body_ctrl), 8)
    _poly(d, body_pts, (246, 114, 52, 255), outline=OUTLINE, width=3.2)

    # Soft peach-cream belly highlight
    belly_pts = _catmull_rom(P([
        (fcx - 22, fcy + 4), (fcx - 8, fcy + 12), (fcx + 13, fcy + 10),
        (fcx + 21, fcy + 4), (fcx + 5, fcy + 4), (fcx - 13, fcy + 2),
    ]), 6)
    _poly(d, belly_pts, (252, 188, 122, 255), outline=None, width=0)

    # Smooth Kohaku cream spot along upper back
    spot_pts = _catmull_rom(P([
        (fcx - 1, fcy - 14), (fcx + 12, fcy - 11), (fcx + 15, fcy - 3), (fcx + 1, fcy - 5),
    ]), 6)
    _poly(d, spot_pts, (254, 240, 218, 255), outline=None, width=0)

    # Little fin tucked naturally along lower shoulder clear of gill curve
    pec_pts = _catmull_rom(P([
        (fcx - 4, fcy + 2), (fcx + 4, fcy + 13), (fcx + 12, fcy + 9), (fcx + 4, fcy + 1),
    ]), 6)
    _poly(d, pec_pts, (252, 210, 108, 255), outline=OUTLINE, width=2.2)

    # Glossy unobstructed eye + delicate curved gill mark + cute happy fish mouth
    ex, ey = P([(fcx - 22, fcy - 4)])[0]
    _ellipse(d, ex, ey, 4.5, 4.7, (252, 248, 238, 255), outline=OUTLINE, width=2.0)
    _ellipse(d, ex - 0.7, ey + 0.1, 2.4, 2.6, (22, 20, 20, 255), outline=None, width=0)
    _ellipse(d, ex - 1.6, ey - 1.4, 0.95, 0.95, (255, 255, 255, 255), outline=None, width=0)
    gx0, gy0 = P([(fcx - 12, fcy - 6)])[0]
    gx1, gy1 = P([(fcx - 11, fcy + 4)])[0]
    d.arc([min(gx0, gx1) * SS, gy0 * SS, (max(gx0, gx1) + 4.5) * SS, gy1 * SS], start=280, end=80, fill=OUTLINE, width=int(2.0 * SS))

    # 5. Clean scalloped black mitten paws cradling the fish belly softly!
    # First softly cover the original open-palm white toe beans underneath so no old speckles peek through
    for mx, my, mrx, mry in ((59.0, 167.0, 12.0, 10.5), (115.0, 173.0, 12.5, 10.0)):
        _ellipse(d, mx, my, mrx, mry, (28, 26, 25, 255), outline=None, width=0)
    for px, py, rot_p, rx_p, ry_p in (
        (60.0, 169.5, 0.25, 13.8, 10.8),
        (114.5, 172.0, -0.22, 15.0, 12.0),
    ):
        _ellipse(d, px, py, rx_p, ry_p, (27, 26, 25, 255), outline=OUTLINE, width=2.9, rot=rot_p)
        _ellipse(d, px - 1.5, py - 2.0, rx_p * 0.48, ry_p * 0.34, (40, 36, 33, 255), outline=None, width=0, rot=rot_p)
        for fo in (-4.4, 4.4):
            p_a = _rot_pts([(px + fo, py - ry_p + 1.2)], px, py, rot_p)[0]
            p_b = _rot_pts([(px + fo * 0.85, py - ry_p + 5.8)], px, py, rot_p)[0]
            d.line([p_a[0] * SS, p_a[1] * SS, p_b[0] * SS, p_b[1] * SS], fill=(78, 56, 40, 255), width=int(1.7 * SS))

    # Subtle paper micro-grain matching original artwork warmth
    rng = np.random.default_rng(42)
    ov_small = ov.resize((256, 256), Image.Resampling.LANCZOS)
    arr_ov = np.array(ov_small, dtype=np.float32)
    grain = rng.normal(0.0, 3.2, (256, 256, 1)).astype(np.float32)
    mask_alpha = arr_ov[..., 3] > 20
    arr_ov[mask_alpha, :3] = np.clip(arr_ov[mask_alpha, :3] + grain[mask_alpha], 0, 255)
    ov_clean = Image.fromarray(arr_ov.astype(np.uint8), mode="RGBA")

    # Mask shadow onto cat/sweater silhouette (never spilling on transparent exterior!)
    sh_small = sh_im.resize((256, 256), Image.Resampling.LANCZOS)
    sh_arr = np.array(sh_small, dtype=np.uint8)
    base_arr = np.array(base, dtype=np.uint8)
    sh_arr[..., 3] = np.minimum(sh_arr[..., 3], base_arr[..., 3])
    sh_masked = Image.fromarray(sh_arr, mode="RGBA")

    out = base.copy()
    out.alpha_composite(sh_masked)
    out.alpha_composite(ov_clean)
    return out


if __name__ == "__main__":
    prev_dir = os.path.join(ROOT, "tools", "_preview")
    os.makedirs(prev_dir, exist_ok=True)
    orig_bak = os.path.join(prev_dir, "current_ico.png")
    ico_out = os.path.join(ROOT, "assets", "app.ico")
    if not os.path.isfile(orig_bak) and os.path.isfile(ico_out):
        Image.open(ico_out).convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(orig_bak)
    res = build_fish_holding_icon(orig_bak)
    res.save(os.path.join(prev_dir, "new_ico_256.png"))
    res.save(
        ico_out,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    comp = Image.new("RGBA", (360, 260), (240, 244, 248, 255))
    comp.alpha_composite(res, (0, 2))
    comp.alpha_composite(res.resize((64, 64), Image.Resampling.LANCZOS), (274, 20))
    comp.alpha_composite(res.resize((48, 48), Image.Resampling.LANCZOS), (282, 102))
    comp.alpha_composite(res.resize((32, 32), Image.Resampling.LANCZOS), (290, 170))
    comp.save(os.path.join(prev_dir, "new_ico_preview.png"))
    print("Updated assets/app.ico & saved new_ico_preview.png")
