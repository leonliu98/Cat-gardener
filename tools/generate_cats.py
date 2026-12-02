"""Generate unified-style cat breed sprites and Christmas outfit variants.

Preserves original dark-brown outlines, eye sclera/pupils, closed-eye/nose/mouth
linework, paw toe beans, knitted sweater details, and watering can while
recoloring fur into distinct cat breeds and optionally transforming the straw
hat + sweater into festive Christmas attire.
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


BREEDS = {
    "black": {"name": "小黑猫", "desc": "经典园丁黑猫"},
    "siamese": {"name": "暹罗猫", "desc": "奶咖重点色蓝眼暹罗"},
    "calico": {"name": "三花猫", "desc": "奶白橘黑三花猫"},
    "orange": {"name": "橘猫", "desc": "暖蜂蜜橘虎斑猫"},
    "cow": {"name": "奶牛猫", "desc": "黑白八字刘海奶牛猫"},
    "blue": {"name": "英短蓝猫", "desc": "雾霾蓝灰金眼蓝猫"},
    "ragdoll": {"name": "布偶猫", "desc": "奶油海豹双色布偶猫"},
}


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask
    im = Image.fromarray((mask.astype(np.uint8) * 255), mode="L")
    im = im.filter(ImageFilter.MaxFilter(size=2 * radius + 1))
    return np.array(im) > 127


def _erode(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask
    im = Image.fromarray((mask.astype(np.uint8) * 255), mode="L")
    im = im.filter(ImageFilter.MinFilter(size=2 * radius + 1))
    return np.array(im) > 127


def _connected_components(mask: np.ndarray):
    h, w = mask.shape
    labels = np.zeros((h, w), dtype=np.int32)
    comps = []
    cid = 0
    for y in range(h):
        for x in range(w):
            if mask[y, x] and labels[y, x] == 0:
                cid += 1
                stack = [(y, x)]
                labels[y, x] = cid
                pts = []
                while stack:
                    cy, cx = stack.pop()
                    pts.append((cy, cx))
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and labels[ny, nx] == 0:
                            labels[ny, nx] = cid
                            stack.append((ny, nx))
                comps.append((cid, pts))
    return labels, comps


def _find_eye_pupils(bright: np.ndarray, dark_raw: np.ndarray) -> np.ndarray:
    """Only detect pupils inside large sclera rings (eyes, never tiny toe beans)."""
    h, w = bright.shape
    labels, comps = _connected_components(bright)
    # Only keep bright components large enough to be an eye sclera (area >= 140)
    eye_sclera = np.zeros((h, w), dtype=bool)
    for cid, pts in comps:
        if len(pts) >= 140:
            # Exclude watering can (which doesn't have an enclosed dark hole anyway, or check bbox)
            for py, px in pts:
                eye_sclera[py, px] = True

    outside = np.zeros((h, w), dtype=bool)
    stack = []
    for x in range(w):
        if not eye_sclera[0, x]:
            outside[0, x] = True
            stack.append((0, x))
        if not eye_sclera[h - 1, x]:
            outside[h - 1, x] = True
            stack.append((h - 1, x))
    for y in range(h):
        if not eye_sclera[y, 0]:
            outside[y, 0] = True
            stack.append((y, 0))
        if not eye_sclera[y, w - 1]:
            outside[y, w - 1] = True
            stack.append((y, w - 1))
    while stack:
        cy, cx = stack.pop()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not outside[ny, nx] and not eye_sclera[ny, nx]:
                outside[ny, nx] = True
                stack.append((ny, nx))

    holes = (~outside) & (~eye_sclera)
    _, hole_comps = _connected_components(holes)
    pupil = np.zeros((h, w), dtype=bool)
    for _, pts in hole_comps:
        if 20 <= len(pts) <= 3500:
            for py, px in pts:
                pupil[py, px] = True
    return _dilate(pupil, 2) & dark_raw


def segment_sprite(arr: np.ndarray):
    h, w, _ = arr.shape
    r = arr[..., 0].astype(np.int16)
    g = arr[..., 1].astype(np.int16)
    b = arr[..., 2].astype(np.int16)
    a = arr[..., 3]
    opaque = a > 25

    mint = opaque & (g > r + 14) & (g > b + 4) & (g > 110)
    straw = opaque & (r > 135) & (g > 95) & (r - b > 35) & (r >= g) & (~mint)
    mouth = opaque & (r > 140) & (r - g > 48) & (r - b > 42) & (~straw) & (~mint)
    bright = opaque & (r > 175) & (g > 170) & (b > 155) & ((np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)) < 55) & (~straw) & (~mint)

    dark_raw = opaque & (np.maximum(np.maximum(r, g), b) < 88) & (~mint) & (~straw) & (~mouth)
    pupil = _find_eye_pupils(bright, dark_raw)

    # Separate mint into inner_ear (small components touching/near straw hat) vs sweater
    _, mint_comps = _connected_components(mint)
    inner_ear = np.zeros((h, w), dtype=bool)
    sweater = np.zeros((h, w), dtype=bool)
    hat_zone = _dilate(straw, 14)
    if mint_comps:
        max_len = max(len(c[1]) for c in mint_comps)
        for _, pts in mint_comps:
            near_hat = any(hat_zone[py, px] for py, px in pts)
            if len(pts) < max(380, max_len * 0.40) and near_hat:
                for py, px in pts:
                    inner_ear[py, px] = True
            else:
                for py, px in pts:
                    sweater[py, px] = True

    outside = a < 190
    outer_edge = _dilate(outside, 3) & opaque
    prop_edge = _dilate(straw | sweater | inner_ear | bright | mouth, 2) & dark_raw

    lum = (r + g + b) / 3.0
    rb = r - b
    line_tone = dark_raw & ((lum < 18.0) | (rb >= 8))
    linework = (outer_edge | prop_edge | line_tone) & dark_raw & (~pupil)

    # Remove tiny isolated 1-2px speckles in line_tone that sit deep inside fur
    fur = dark_raw & (~pupil) & (~linework)
    # If a linework pixel is NOT near outer/prop edge and is surrounded mostly by fur, keep fur smooth
    interior_line = linework & (~outer_edge) & (~prop_edge)
    # Keep only interior line strokes (closed eyes, nose, mouth, toe separators) that have decent local support
    interior_clean = _erode(_dilate(interior_line, 1), 1) & interior_line
    linework = outer_edge | prop_edge | interior_clean
    linework = linework & dark_raw & (~pupil)
    fur = dark_raw & (~pupil) & (~linework)

    return {
        "opaque": opaque,
        "fur": fur,
        "linework": linework,
        "pupil": pupil,
        "sclera": bright,
        "mouth": mouth,
        "straw": straw,
        "sweater": sweater,
        "inner_ear": inner_ear,
        "lum": lum,
    }


def _head_center(seg, h, w):
    """Estimate head center from hat, inner ears, and pupils."""
    hy, hx = np.where(seg["straw"])
    sy, sx = np.where(seg["sweater"])
    py, px = np.where(seg["pupil"])
    ey, ex = np.where(seg["inner_ear"])

    if len(py) > 0:
        face_x = float(np.mean(px))
        face_y = float(np.mean(py)) + h * 0.03
    elif len(hy) > 0:
        face_x = float(np.mean(hx))
        # Head sits just below hat center toward sweater
        hat_cy = float(np.mean(hy))
        if len(sy) > 0:
            sw_cx, sw_cy = float(np.mean(sx)), float(np.mean(sy))
            face_x = face_x * 0.7 + sw_cx * 0.3
            face_y = hat_cy * 0.45 + sw_cy * 0.55 - h * 0.05
        else:
            face_y = hat_cy + h * 0.14
    else:
        ys, xs = np.where(seg["fur"])
        face_x = float(np.mean(xs)) if len(xs) else w * 0.5
        face_y = float(np.percentile(ys, 30)) if len(ys) else h * 0.4

    # Estimate head radius from hat width or image size
    if len(hx) > 0:
        hw = float(hx.max() - hx.min())
        radius = max(32.0, hw * 0.36)
    else:
        radius = max(36.0, min(w, h) * 0.24)
    return face_x, face_y, radius


def _blend_rgb(arr, mask, target_rgb, shade_factor=None):
    if not np.any(mask):
        return
    tr, tg, tb = target_rgb
    if shade_factor is None:
        arr[mask, 0] = np.clip(tr, 0, 255)
        arr[mask, 1] = np.clip(tg, 0, 255)
        arr[mask, 2] = np.clip(tb, 0, 255)
    else:
        sf = shade_factor[mask]
        arr[mask, 0] = np.clip(tr * sf, 0, 255)
        arr[mask, 1] = np.clip(tg * sf, 0, 255)
        arr[mask, 2] = np.clip(tb * sf, 0, 255)


def apply_breed_and_outfit(im: Image.Image, breed: str, christmas: bool, action_name: str) -> Image.Image:
    arr = np.array(im.convert("RGBA"), dtype=np.float32)
    h, w, _ = arr.shape
    seg = segment_sprite(arr)

    fur = seg["fur"]
    linework = seg["linework"]
    pupil = seg["pupil"]
    straw = seg["straw"]
    sweater = seg["sweater"]
    inner_ear = seg["inner_ear"]

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    fcx, fcy, frad = _head_center(seg, h, w)
    dx = (xx - fcx) / max(1.0, frad)
    dy = (yy - fcy) / max(1.0, frad)
    dist_face = np.sqrt(dx * dx + dy * dy * 1.12)

    # Preserve knit & straw weave shading from original green/red channels
    sw_shade = np.clip(arr[..., 1] / 196.0, 0.72, 1.12)
    hat_shade = np.clip(arr[..., 0] / 225.0, 0.72, 1.12)
    fur_shade = np.clip(0.94 + (seg["lum"] - 25.0) * 0.004, 0.90, 1.04)

    if breed != "black":
        arr[linework, 0] = 62
        arr[linework, 1] = 38
        arr[linework, 2] = 27

    oys, oxs = np.where(seg["opaque"])
    if len(oys) > 0:
        min_y, max_y = oys.min(), oys.max()
        min_x, max_x = oxs.min(), oxs.max()
    else:
        min_y, max_y, min_x, max_x = 0, h - 1, 0, w - 1
    bh = max(1.0, float(max_y - min_y))
    bw = max(1.0, float(max_x - min_x))
    ny = (yy - min_y) / bh
    nx = (xx - min_x) / bw

    # Head region = near head center (works even when cat is lying sideways in sleep!)
    head_zone = dist_face < 1.35
    ear_zone = _dilate(inner_ear, 14) & fur

    # ---- Breed Fur Coloring ----
    if breed == "black":
        pass

    elif breed == "siamese":
        # Light ivory-cream coat (#F7EEDB), warm chocolate-seal points (#634436)
        mask_face = fur & (dist_face < 0.56)
        mask_ears = ear_zone | (fur & head_zone & (dy < -0.45) & (straw.any()))
        # Small fur components touching sweater = paws sticking out of sleeves (never the large back!)
        sw_dil = _dilate(sweater, 10)
        body_fur = fur & (~head_zone)
        _, bfur_comps = _connected_components(body_fur)
        mask_hands = np.zeros((h, w), dtype=bool)
        for _, pts in bfur_comps:
            if len(pts) < 1100 and any(sw_dil[py, px] for py, px in pts):
                for py, px in pts:
                    mask_hands[py, px] = True
        mask_feet = fur & (ny > 0.85) & (~head_zone)
        sw_cx = float(np.mean(np.where(sweater)[1])) if np.any(sweater) else fcx
        sw_cy = float(np.mean(np.where(sweater)[0])) if np.any(sweater) else fcy + frad
        dist_sw = np.sqrt(((xx - sw_cx) / max(1.0, bw * 0.25)) ** 2 + ((yy - sw_cy) / max(1.0, bh * 0.25)) ** 2)
        mask_tail = fur & (dist_sw > 1.85) & (~head_zone) & (ny > 0.45) & (~_dilate(sweater, 32))

        points = mask_face | mask_ears | mask_hands | mask_feet | mask_tail
        pt_blur = np.array(Image.fromarray((points.astype(np.uint8) * 255)).filter(ImageFilter.GaussianBlur(radius=4.0))) / 255.0
        pt_blur = np.clip(pt_blur * 1.15, 0.0, 1.0)
        for c, (cr_b, cr_p) in enumerate([(247, 96), (238, 66), (219, 52)]):
            val = (cr_b * (1.0 - pt_blur) + cr_p * pt_blur) * fur_shade
            arr[fur, c] = np.clip(val[fur], 0, 255)

        if np.any(pupil):
            core = _erode(pupil, 3)
            iris_ring = pupil & (~core)
            arr[iris_ring, 0] = 88
            arr[iris_ring, 1] = 172
            arr[iris_ring, 2] = 232
            arr[core, 0] = 22
            arr[core, 1] = 30
            arr[core, 2] = 52
        _blend_rgb(arr, inner_ear, (235, 168, 172))
        if not christmas:
            _blend_rgb(arr, sweater, (204, 158, 118), sw_shade)

    elif breed == "calico":
        _blend_rgb(arr, fur, (255, 248, 238), fur_shade)
        p_orange = fur & (
            (ear_zone & (dx < 0)) |
            ((dx < -0.25) & (dy < -0.15) & head_zone) |
            (np.sin(nx * 6.8 + 0.8) + np.cos(ny * 6.2 - 0.4) > 1.08)
        )
        p_dark = fur & (
            (ear_zone & (dx > 0)) |
            ((dx > 0.25) & (dy < -0.15) & head_zone) |
            (np.cos(nx * 6.2 - 1.1) + np.sin(ny * 7.4 + 0.6) > 1.20)
        ) & (~p_orange)
        _blend_rgb(arr, p_orange, (236, 144, 74), fur_shade)
        _blend_rgb(arr, p_dark, (68, 54, 50), fur_shade)
        _blend_rgb(arr, inner_ear, (245, 178, 182))
        if not christmas:
            _blend_rgb(arr, sweater, (242, 206, 128), sw_shade)

    elif breed == "orange":
        _blend_rgb(arr, fur, (240, 162, 82), fur_shade)
        muzzle = fur & (dist_face < 0.42) & (dy > 0.05)
        belly = fur & (ny > 0.72) & (nx > 0.30) & (nx < 0.70) & (~head_zone)
        _blend_rgb(arr, muzzle | belly, (255, 240, 214), fur_shade)
        stripes = fur & (~muzzle) & (~belly) & (
            (np.sin(ny * 26.0 + np.sin(nx * 9.0) * 1.3) > 0.68) &
            ((~head_zone) | (np.abs(dx) > 0.48) | (dy < -0.35))
        )
        _blend_rgb(arr, stripes, (202, 110, 44), fur_shade)
        _blend_rgb(arr, inner_ear, (246, 180, 176))
        if not christmas:
            _blend_rgb(arr, sweater, (132, 196, 152), sw_shade)

    elif breed == "cow":
        _blend_rgb(arr, fur, (252, 249, 242), fur_shade)
        cap_l = fur & head_zone & (dy < 0.02) & (dx < -0.12)
        cap_r = fur & head_zone & (dy < 0.02) & (dx > 0.12)
        back_spot = fur & (~head_zone) & (ny < 0.83) & ((nx < 0.38) | (nx > 0.62))
        _blend_rgb(arr, ear_zone | cap_l | cap_r | back_spot, (46, 44, 48), fur_shade)
        _blend_rgb(arr, inner_ear, (244, 176, 184))
        if not christmas:
            _blend_rgb(arr, sweater, (232, 134, 134), sw_shade)

    elif breed == "blue":
        _blend_rgb(arr, fur, (135, 150, 171), fur_shade)
        cheeks = fur & (dist_face < 0.44) & (dy > 0.08)
        _blend_rgb(arr, cheeks, (188, 200, 216), fur_shade)
        if np.any(pupil):
            core = _erode(pupil, 3)
            iris_ring = pupil & (~core)
            arr[iris_ring, 0] = 232
            arr[iris_ring, 1] = 166
            arr[iris_ring, 2] = 56
            arr[core, 0] = 24
            arr[core, 1] = 22
            arr[core, 2] = 22
        _blend_rgb(arr, inner_ear, (226, 170, 178))
        if not christmas:
            _blend_rgb(arr, sweater, (238, 224, 192), sw_shade)

    elif breed == "ragdoll":
        _blend_rgb(arr, fur, (250, 244, 235), fur_shade)
        v_mask = fur & head_zone & (dy < 0.15) & (np.abs(dx) > 0.22 - dy * 0.25)
        tail = fur & (~head_zone) & ((nx < 0.23) | (nx > 0.80)) & (ny > 0.54)
        _blend_rgb(arr, ear_zone | v_mask | tail, (124, 102, 92), fur_shade)
        if np.any(pupil):
            core = _erode(pupil, 3)
            iris_ring = pupil & (~core)
            arr[iris_ring, 0] = 92
            arr[iris_ring, 1] = 168
            arr[iris_ring, 2] = 235
            arr[core, 0] = 22
            arr[core, 1] = 30
            arr[core, 2] = 54
        _blend_rgb(arr, inner_ear, (242, 178, 184))
        if not christmas:
            _blend_rgb(arr, sweater, (176, 168, 218), sw_shade)

    # ---- Christmas Outfit Transformation (pose-invariant!) ----
    if christmas:
        if np.any(sweater):
            # Clean red Santa sweater with crisp 5px white turtleneck collar
            collar = _dilate(head_zone & (fur | linework), 6) & sweater
            red_body = sweater & (~collar)
            _blend_rgb(arr, red_body, (214, 56, 56), sw_shade)
            _blend_rgb(arr, collar, (252, 246, 236), sw_shade)

        if np.any(straw):
            # Clean festive Santa crimson hat (with original weave texture) + cute white pom-pom & holly
            _blend_rgb(arr, straw, (214, 54, 54), hat_shade)

    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")

    # Add cute Christmas details: white pom-pom + holly on hat, gold jingle bell on collar
    if christmas:
        draw = ImageDraw.Draw(out)
        if np.any(straw) and action_name not in ("wall", "ledge", "leap"):
            hy, hx = np.where(straw)
            if len(hy) > 0:
                px_top = int(np.mean(hx[hy <= hy.min() + 8]))
                py_top = int(hy.min()) + 2
                rp = max(6, int(min(w, h) * 0.042))
                draw.ellipse([px_top - rp - 2, py_top - rp - 2, px_top + rp + 2, py_top + rp + 2],
                             fill=(62, 38, 27, 255))
                draw.ellipse([px_top - rp, py_top - rp, px_top + rp, py_top + rp],
                             fill=(252, 247, 238, 255))
                # Tiny holly leaves & berry at hat side
                hx_r = int(np.percentile(hx, 78))
                hy_m = int(np.percentile(hy, 58))
                lr = max(4, int(min(w, h) * 0.025))
                draw.ellipse([hx_r - lr * 2, hy_m - lr, hx_r, hy_m + lr], fill=(64, 138, 68, 255), outline=(62, 38, 27, 255), width=2)
                draw.ellipse([hx_r - lr, hy_m - lr - 3, hx_r + lr + 2, hy_m + 3], fill=(82, 162, 82, 255), outline=(62, 38, 27, 255), width=2)
                draw.ellipse([hx_r - 3, hy_m - 3, hx_r + 4, hy_m + 4], fill=(235, 64, 64, 255), outline=(62, 38, 27, 255), width=1)
        if np.any(sweater) and action_name in ("idle", "rest", "pet1", "pet2", "water", "hold", "fall", "drop"):
            sy, sx = np.where(sweater)
            if len(sy) > 0:
                dists = (sx - fcx) ** 2 + (sy - fcy) ** 2
                idx_min = int(np.argmin(dists))
                bx = int(sx[idx_min] * 0.4 + np.mean(sx) * 0.6)
                by = int(sy[idx_min] + max(4, (sy.max() - sy.min()) * 0.08))
                r_bell = max(5, int(min(w, h) * 0.032))
                draw.ellipse([bx - r_bell - 2, by - r_bell - 2, bx + r_bell + 2, by + r_bell + 2],
                             fill=(62, 38, 27, 255))
                draw.ellipse([bx - r_bell, by - r_bell, bx + r_bell, by + r_bell],
                             fill=(244, 198, 68, 255))
                draw.ellipse([bx - r_bell // 2, by - r_bell // 2, bx, by],
                             fill=(255, 238, 155, 255))

    return out


def generate_all(base_dir: str, out_dir: str):
    actions = [d for d in sorted(os.listdir(base_dir)) if os.path.isdir(os.path.join(base_dir, d))]
    total = 0
    for breed in BREEDS:
        for outfit_key, xmas in (("normal", False), ("xmas", True)):
            for act in actions:
                src_act = os.path.join(base_dir, act)
                dst_act = os.path.join(out_dir, breed, outfit_key, act)
                os.makedirs(dst_act, exist_ok=True)
                for fn in sorted(os.listdir(src_act)):
                    if not fn.lower().endswith(".png"):
                        continue
                    im = Image.open(os.path.join(src_act, fn))
                    if breed == "black" and not xmas:
                        out_im = im.convert("RGBA")
                    else:
                        out_im = apply_breed_and_outfit(im, breed, xmas, act)
                    out_im.save(os.path.join(dst_act, fn))
                    total += 1
    print(f"Generated {total} cat sprite frames across {len(BREEDS)} breeds x 2 outfits!")


if __name__ == "__main__":
    proj = r"d:\Antigravity\window-gardener"
    generate_all(os.path.join(proj, "assets", "base_cat"), os.path.join(proj, "assets", "cats"))
