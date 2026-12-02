"""Steam Store promotional assets & shared scene renderer for Cat-gardener."""
import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJ = r"d:\Antigravity\window-gardener"
ASSETS_DIR = os.path.join(PROJ, "assets")
OUTLINE = (74, 46, 30, 255)
CREAM = (255, 251, 241, 255)
CARD_BG = (255, 253, 247, 255)
MINT = (110, 187, 143, 255)
MINT_BRIGHT = (140, 216, 176, 255)
GOLD = (238, 186, 76, 255)
CORAL = (232, 106, 96, 255)

BREED_LABELS = [
    ("black", "小黑猫", "Black Cat"),
    ("siamese", "暹罗猫", "Siamese"),
    ("calico", "三花猫", "Calico"),
    ("orange", "橘猫", "Orange Tabby"),
    ("cow", "奶牛猫", "Tuxedo"),
    ("blue", "英短蓝猫", "British Blue"),
    ("ragdoll", "布偶猫", "Ragdoll"),
]

_FONT_CACHE = {}


def get_font(size: int, kind: str = "bold") -> ImageFont.FreeTypeFont:
    key = (size, kind)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    paths = {
        "bold": r"C:\Windows\Fonts\msyhbd.ttc",
        "reg": r"C:\Windows\Fonts\msyh.ttc",
        "cute": r"C:\Windows\Fonts\SIMYOU.TTF",
        "mono": r"C:\Windows\Fonts\consolab.ttf",
    }
    p = paths.get(kind, paths["bold"])
    if not os.path.isfile(p):
        p = paths["bold"]
    f = ImageFont.truetype(p, size)
    _FONT_CACHE[key] = f
    return f


def fit_cover(im: Image.Image, w: int, h: int) -> Image.Image:
    im = im.convert("RGBA")
    src_r = im.width / max(1, im.height)
    dst_r = w / max(1, h)
    if src_r > dst_r:
        nh = h
        nw = int(round(nh * src_r))
    else:
        nw = w
        nh = int(round(nw / src_r))
    scaled = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - w) // 2
    y0 = (nh - h) // 2
    return scaled.crop((x0, y0, x0 + w, y0 + h))


def load_bg_plates() -> dict[str, Image.Image]:
    sun_p = os.path.join(PROJ, "promo", "_bg", "sunlit_desk_bg.jpg")
    if os.path.isfile(sun_p):
        sun = fit_cover(Image.open(sun_p), 1920, 1080)
    else:
        sun = Image.new("RGBA", (1920, 1080), (252, 244, 228, 255))

    # Craft dreamy storybook winter evening sky with warm golden fairy bokeh & distant snow hills
    win = Image.new("RGBA", (1920, 1080), (26, 44, 68, 255))
    dr = ImageDraw.Draw(win)
    for y in range(1080):
        t = y / 1080.0
        r = int(24 + 28 * t + 14 * (t ** 2))
        g = int(42 + 44 * t)
        b = int(74 + 46 * t)
        dr.line([(0, y), (1920, y)], fill=(r, g, b, 255))

    rng = random.Random(77)
    bokeh = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    bdr = ImageDraw.Draw(bokeh)
    for _ in range(55):
        bx = rng.randint(40, 1880)
        by = rng.randint(40, 920)
        br = rng.randint(18, 68)
        col = rng.choice([(255, 224, 138, 70), (255, 198, 128, 62), (176, 228, 255, 52), (242, 136, 128, 48)])
        bdr.ellipse([bx - br, by - br, bx + br, by + br], fill=col)
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(radius=18))
    win.alpha_composite(bokeh)

    # Distant soft snowy pine silhouettes & twinkling stars
    sdr = ImageDraw.Draw(win)
    for _ in range(80):
        sx = rng.randint(30, 1890)
        sy = rng.randint(25, 480)
        sr = rng.choice((1, 2, 2, 3))
        sdr.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(246, 250, 255, rng.randint(130, 230)))
    hill1 = [(0, 1080), (0, 860), (360, 810), (740, 870), (1180, 795), (1580, 855), (1920, 820), (1920, 1080)]
    sdr.polygon(hill1, fill=(38, 64, 92, 235))
    hill2 = [(0, 1080), (0, 920), (420, 880), (860, 945), (1320, 890), (1720, 935), (1920, 905), (1920, 1080)]
    sdr.polygon(hill2, fill=(224, 236, 248, 220))
    win = win.filter(ImageFilter.GaussianBlur(radius=1.2))
    return {"sun": sun, "winter": win}


class PromoSpriteBank:
    """Loads scaled real sprites cleanly for promos and high-FPS trailer frames."""

    def __init__(self):
        self.cats: dict[tuple[str, bool, str, int, bool], Image.Image] = {}
        self.plants: dict[tuple[int, int, int], Image.Image] = {}
        self.trees: dict[tuple[int, int], Image.Image] = {}
        self.bubbles: dict[tuple[str, int], Image.Image] = {}

    def cat(self, breed: str, xmas: bool, act: str, fi: int, h_px: int, flip: bool = False) -> Image.Image:
        # Note we key by target height scaled against idle/f01 reference (150px base packed height)
        # so scaling across ALL actions keeps uniform chibi proportions matching in-game HAT_SPEC!
        key = (breed, xmas, act, fi, flip, h_px)
        if key in self.cats:
            return self.cats[key]
        out_dir = "xmas" if xmas else "normal"
        path = os.path.join(ASSETS_DIR, "cats", breed, out_dir, act, f"f{fi + 1:02d}.png")
        if not os.path.isfile(path):
            path = os.path.join(ASSETS_DIR, "cats", breed, out_dir, act, "f01.png")
        im = Image.open(path).convert("RGBA")
        # Scale by unified factor anchored on standard idle packed height (150px)
        mul = h_px / 150.0
        nw = max(4, int(round(im.width * mul)))
        nh = max(4, int(round(im.height * mul)))
        sim = im.resize((nw, nh), Image.Resampling.LANCZOS)
        if flip:
            sim = sim.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        self.cats[key] = sim
        return sim

    def plant(self, sp: int, st: int, unit_h: int) -> Image.Image:
        key = (sp, st, unit_h)
        if key in self.plants:
            return self.plants[key]
        p_idx = sp * 3 + st + 1
        path = os.path.join(ASSETS_DIR, "plants", f"p{p_idx}.png")
        im = Image.open(path).convert("RGBA")
        stage_boost = (1.45, 1.15, 1.00)
        wheat_boost = (1.50, 1.30, 1.35)
        tree_boost = (1.85, 2.20, 2.68)
        boost = wheat_boost[st] if sp == 8 else (tree_boost[st] if sp in (9, 10, 11) else stage_boost[st])
        s = (unit_h / 200.0) * boost
        nw = max(4, int(round(im.width * s)))
        nh = max(4, int(round(im.height * s)))
        sim = im.resize((nw, nh), Image.Resampling.LANCZOS)
        self.plants[key] = sim
        return sim

    def tree(self, fi: int, unit_h: int) -> Image.Image:
        key = (fi, unit_h)
        if key in self.trees:
            return self.trees[key]
        path = os.path.join(ASSETS_DIR, "christmas", f"tree_f{fi + 1:02d}.png")
        im = Image.open(path).convert("RGBA")
        s = (unit_h / 200.0) * 2.15
        sim = im.resize((max(8, int(round(im.width * s))), max(8, int(round(im.height * s)))), Image.Resampling.LANCZOS)
        self.trees[key] = sim
        return sim

    def bubble(self, kind: str, w_px: int) -> Image.Image:
        key = (kind, w_px)
        if key in self.bubbles:
            return self.bubbles[key]
        path = os.path.join(ASSETS_DIR, "christmas", f"bubble_{kind}.png")
        im = Image.open(path).convert("RGBA")
        h_px = max(8, int(round(im.height * w_px / max(1, im.width))))
        sim = im.resize((w_px, h_px), Image.Resampling.LANCZOS)
        self.bubbles[key] = sim
        return sim


def draw_shadow_rounded(
    canvas: Image.Image,
    box: tuple[int, int, int, int],
    radius: int,
    fill,
    outline=OUTLINE,
    stroke_w: int = 4,
    shadow_offset: tuple[int, int] = (0, 12),
    shadow_alpha: int = 56,
):
    x0, y0, x1, y1 = box
    if shadow_alpha > 0:
        sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        sdr = ImageDraw.Draw(sh)
        sx, sy = shadow_offset
        sdr.rounded_rectangle([x0 + sx, y0 + sy, x1 + sx, y1 + sy], radius=radius, fill=(45, 28, 18, shadow_alpha))
        sh = sh.filter(ImageFilter.GaussianBlur(radius=14))
        canvas.alpha_composite(sh)
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=stroke_w)


def draw_text_outlined(
    dr: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill=(255, 252, 244, 255),
    stroke_fill=(74, 46, 30, 255),
    stroke_w: int = 5,
    anchor: str = "la",
):
    dr.text(xy, text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill, anchor=anchor)


def draw_game_logo(canvas: Image.Image, cx: int, cy: int, scale: float = 1.0, bank: PromoSpriteBank | None = None):
    """Draw chunky storybook bilingual emblem: 小猫园丁 · CAT-GARDENER."""
    badge_w = int(round(580 * scale))
    badge_h = int(round(138 * scale))
    x0, y0 = cx - badge_w // 2, cy - badge_h // 2
    draw_shadow_rounded(
        canvas, (x0, y0, x0 + badge_w, y0 + badge_h),
        radius=int(28 * scale), fill=CARD_BG, outline=OUTLINE, stroke_w=max(3, int(round(5 * scale))),
        shadow_offset=(0, int(10 * scale)), shadow_alpha=72,
    )
    dr = ImageDraw.Draw(canvas)
    # Generous mint bottom accent ribbon so English subtitle never overflows border
    rib_w, rib_h = int(410 * scale), int(40 * scale)
    rx0, ry0 = cx - rib_w // 2 + int(42 * scale), y0 + badge_h - int(22 * scale)
    dr.rounded_rectangle([rx0, ry0, rx0 + rib_w, ry0 + rib_h], radius=int(20 * scale), fill=MINT, outline=OUTLINE, width=max(2, int(round(3.5 * scale))))

    f_title = get_font(max(24, int(round(60 * scale))), "bold")
    f_sub = get_font(max(11, int(round(18 * scale))), "bold")
    tx = cx + int(42 * scale)
    ty = cy - int(12 * scale)
    draw_text_outlined(dr, (tx, ty), "小猫园丁", f_title, fill=(255, 210, 92, 255), stroke_fill=OUTLINE, stroke_w=max(2, int(round(4.5 * scale))), anchor="mm")
    dr.text((cx + int(42 * scale), ry0 + rib_h // 2), "CAT-GARDENER · DESKTOP PET", font=f_sub, fill=(255, 253, 247, 255), anchor="mm")

    if bank is not None:
        cat_im = bank.cat("black", False, "pet1", 1, int(round(122 * scale)))
        canvas.alpha_composite(cat_im, (x0 + int(16 * scale), y0 + (badge_h - cat_im.height) // 2 - int(4 * scale)))


def draw_mock_app_window(
    canvas: Image.Image,
    box: tuple[int, int, int, int],
    title: str,
    theme: str = "vscode",
):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    is_dark = (theme == "vscode")
    body_col = (30, 34, 42, 248) if is_dark else (252, 250, 245, 248)
    bar_col = (44, 49, 60, 255) if is_dark else (238, 232, 220, 255)
    bar_h = max(36, min(48, int(h * 0.11)))

    draw_shadow_rounded(canvas, box, radius=18, fill=body_col, outline=OUTLINE, stroke_w=4, shadow_offset=(0, 14), shadow_alpha=72)
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle([x0 + 2, y0 + 2, x1 - 2, y0 + bar_h], radius=16, fill=bar_col)
    dr.rectangle([x0 + 2, y0 + bar_h // 2, x1 - 2, y0 + bar_h], fill=bar_col)
    dr.line([(x0, y0 + bar_h), (x1, y0 + bar_h)], fill=OUTLINE, width=3)

    # Traffic lights
    for i, c in enumerate(((238, 108, 100, 255), (242, 194, 92, 255), (124, 204, 152, 255))):
        cx = x0 + 24 + i * 22
        cy = y0 + bar_h // 2
        dr.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=c, outline=OUTLINE, width=2)

    dr.text((x0 + 96, y0 + bar_h // 2), title, font=get_font(18, "bold"), fill=(224, 230, 240, 255) if is_dark else OUTLINE, anchor="lm")

    # Crisp stylized inner UI content so window reads effortlessly at a glance
    cy0 = y0 + bar_h + 18
    if is_dark:
        # Left file tree sidebar + colorful syntax highlight blocks
        sb_w = int(w * 0.22)
        dr.rectangle([x0 + 4, y0 + bar_h + 2, x0 + sb_w, y1 - 4], fill=(24, 27, 34, 255))
        for k in range(8):
            ry = cy0 + k * 28
            if ry + 12 > y1 - 20:
                break
            dr.rounded_rectangle([x0 + 20, ry, x0 + sb_w - 22 - (k % 3) * 18, ry + 11], radius=5, fill=(76, 86, 106, 200))
        colors = [(198, 120, 221, 210), (97, 175, 239, 210), (152, 195, 121, 210), (229, 192, 123, 210)]
        for k in range(11):
            ry = cy0 + k * 30
            if ry + 14 > y1 - 24:
                break
            indent = 24 + ((k % 4 == 1 or k % 4 == 2) * 28)
            lx = x0 + sb_w + indent
            for seg in range(2 + (k % 3)):
                sw = 48 + ((k * 37 + seg * 53) % 110)
                if lx + sw > x1 - 30:
                    break
                dr.rounded_rectangle([lx, ry, lx + sw, ry + 12], radius=5, fill=colors[(k + seg) % len(colors)])
                lx += sw + 14
    else:
        # Cozy pastel browser / notes cards
        card_cols = [(232, 245, 236, 255), (255, 243, 224, 255), (235, 242, 252, 255)]
        pad = 24
        cw = (w - pad * 3) // 2
        for col_i in range(2):
            bx = x0 + pad + col_i * (cw + pad)
            for row_i in range(2):
                by = cy0 + row_i * 116
                if by + 96 > y1 - 18:
                    break
                dr.rounded_rectangle([bx, by, bx + cw, by + 96], radius=12, fill=card_cols[(col_i + row_i) % 3], outline=(210, 200, 184, 255), width=2)
                dr.rounded_rectangle([bx + 16, by + 20, bx + cw - 36, by + 34], radius=6, fill=(180, 170, 154, 170))
                dr.rounded_rectangle([bx + 16, by + 48, bx + cw - 72, by + 60], radius=6, fill=(195, 186, 170, 150))


def draw_sill_garden_strip(
    canvas: Image.Image,
    bank: PromoSpriteBank,
    x0: int,
    x1: int,
    sill_y: int,
    plants_spec: list[tuple[int, int, float, float, float]],  # (sp, stage, u, water, fert)
    plant_unit_h: int = 38,
    lawn: float = 0.90,
    snow: bool = False,
    xmas_tree: bool = False,
    tree_fi: int = 0,
    sway_t: float = 0.0,
    cat_crush_xs: list[float] | None = None,
    shake_idx: int = -1,
    water_arc: tuple[float, float] | None = None,  # (sx, tx)
    fert_arc: tuple[float, float] | None = None,
    harvest_drops: list[tuple[float, float, tuple[int, int, int], bool]] | None = None,
):
    """Draw tall dynamic crushed grass strip + plants/trees + water/fertilizer/fruit particles onto canvas."""
    w = x1 - x0
    dr = ImageDraw.Draw(canvas)
    dp = plant_unit_h / 20.0

    # 1) Organic mossy mound strip
    base_h = (5.0 + 5.5 * lawn) * dp
    top_ys = []
    for px in range(0, w + 1, 6):
        bump = (3.5 * math.sin(px * 0.031 + 0.5) + 2.5 * math.cos(px * 0.067) + 4.5) * dp
        top_ys.append((x0 + px, sill_y - base_h - bump))
    mound_poly = [(x0, sill_y)] + top_ys + [(x1, sill_y)]
    dr.polygon(mound_poly, fill=(72, 120, 70, 255) if snow else (78, 134, 64, 255))
    cap_poly = top_ys + [(px, py + 4.5 * dp) for px, py in reversed(top_ys)]
    dr.polygon(cap_poly, fill=(242, 246, 252, 255) if snow else (126, 182, 88, 255))

    # 2) Tall dense interactive grass blades with real flattened trail under cats!
    rng = random.Random(101)
    nb = int(w / (3.2 * dp))
    part_rad = 28.0 * dp
    for i in range(nb):
        bx = x0 + i * 3.2 * dp + rng.uniform(-1.0, 1.0) * dp
        if bx < x0 + 8 * dp or bx > x1 - 8 * dp:
            continue
        bump = (3.5 * math.sin((bx - x0) * 0.031 + 0.5) + 2.5 * math.cos((bx - x0) * 0.067) + 4.5) * dp
        by = sill_y - base_h - bump + 2.0 * dp
        bh = (9.0 + 19.0 * lawn) * dp * rng.uniform(0.45, 1.32)
        nat_lean = rng.uniform(-3.6, 3.6) * dp
        breeze = 1.0 * dp * math.sin(sway_t * 2.2 + i * 0.7)

        flat = 0.0
        push = 0.0
        if cat_crush_xs:
            for cx in cat_crush_xs:
                dist = bx - cx
                ad = abs(dist)
                if ad < part_rad:
                    u = 1.0 - ad / part_rad
                    if u * u > flat:
                        flat = u * u
                        sign = 1.0 if dist >= 0 else -1.0
                        push = sign * (12.0 + 9.0 * lawn) * dp * u

        eff_h = max(2.0, bh * max(0.30, 1.0 - 0.66 * flat))
        eff_lean = nat_lean * (1.0 - 0.4 * flat) + breeze + push
        col = (242, 247, 252, 230) if (snow and i % 4 == 0) else ((104, 162, 74, 235) if i % 3 == 0 else (132, 190, 92, 235))
        mid = (bx + eff_lean * 0.35, by - eff_h * 0.55)
        tip = (bx + eff_lean, by - eff_h)
        dr.line([(bx, by), mid, tip], fill=col, width=max(2, int(round(1.4 * dp))))

    # 3) Christmas tree at right
    left_pad = int(26 * dp)
    right_res = int(96 * dp) if xmas_tree else int(24 * dp)
    band_w = max(80, w - left_pad - right_res)
    if xmas_tree:
        tr = bank.tree(tree_fi, plant_unit_h)
        canvas.alpha_composite(tr, (x1 - tr.width - int(18 * dp), sill_y - tr.height))

    # 4) Plants / wheat / fruit trees
    for idx, (sp, st, u, water, fert) in enumerate(plants_spec):
        pim = bank.plant(sp, st, plant_unit_h)
        cx = int(round(x0 + left_pad + u * band_w))
        ph = pim.height
        # Subtle shake & sway rotation cleanly
        ang = math.sin(sway_t * 2.2 + idx * 1.4) * 2.4
        if idx == shake_idx:
            ang += math.sin(sway_t * 34.0) * 6.5
        if abs(ang) > 0.2:
            rpim = pim.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
        else:
            rpim = pim
        px = cx - rpim.width // 2
        py = sill_y - rpim.height + (rpim.height - ph) // 2
        canvas.alpha_composite(rpim, (px, py))

        # Nutrient sparkle stars above fertilized plants
        if fert > 0:
            for k in range(4):
                t_off = (sway_t * 1.2 + k * 0.25 + idx * 0.13) % 1.0
                sx = cx + math.sin(k * 2.1 + sway_t * 3.0) * 14 * dp
                sy = sill_y - ph * (0.35 + 0.65 * t_off) - 6 * dp
                sr = (2.8 + 1.4 * math.sin(t_off * math.pi)) * dp
                alpha = int(240 * math.sin(t_off * math.pi))
                dr.line([(sx - sr, sy), (sx + sr, sy)], fill=(255, 248, 175, alpha), width=max(2, int(dp)))
                dr.line([(sx, sy - sr), (sx, sy + sr)], fill=(255, 248, 175, alpha), width=max(2, int(dp)))
                dr.ellipse([sx - 2 * dp, sy - 2 * dp, sx + 2 * dp, sy + 2 * dp], fill=(168, 236, 118, alpha))

    # 5) Water arc droplets
    if water_arc is not None:
        sx, tx = water_arc
        sy0 = sill_y - 36 * dp
        for k in range(9):
            t_d = ((sway_t * 2.8 + k * 0.11) % 1.0)
            dx = sx + (tx - sx) * t_d
            dy = sy0 + (sill_y - sy0) * (t_d ** 1.55)
            dr.ellipse([dx - 3 * dp, dy - 4.5 * dp, dx + 3 * dp, dy + 4.5 * dp], fill=(122, 196, 236, 255), outline=(236, 250, 255, 255), width=max(1, int(dp)))

    # 6) Fertilizer granule arc
    if fert_arc is not None:
        sx, tx = fert_arc
        sy0 = sill_y - 34 * dp
        for k in range(10):
            t_d = ((sway_t * 2.5 + k * 0.10) % 1.0)
            dx = sx + (tx - sx) * t_d + math.sin(k * 2.7) * 8 * dp * t_d
            dy = sy0 + (sill_y - sy0) * (t_d ** 1.4)
            col = (232, 184, 78, 255) if k % 2 == 0 else (156, 104, 46, 255)
            dr.ellipse([dx - 2.6 * dp, dy - 2.6 * dp, dx + 2.6 * dp, dy + 2.6 * dp], fill=col)

    # 7) Harvested bouncing apples/oranges/cherries/wheat
    if harvest_drops:
        for hx, hy, hcol, is_grain in harvest_drops:
            rx = (3.4 if is_grain else 4.2) * dp
            ry = (2.4 if is_grain else 4.2) * dp
            dr.ellipse([hx - rx, hy - ry, hx + rx, hy + ry], fill=hcol + (255,), outline=OUTLINE, width=max(2, int(round(1.3 * dp))))
            dr.ellipse([hx - rx * 0.45, hy - ry * 0.55, hx - rx * 0.1, hy - ry * 0.2], fill=(255, 250, 240, 220))


def draw_pond_strip(
    canvas: Image.Image,
    bank: PromoSpriteBank,
    x0: int,
    x1: int,
    sill_y: int,
    unit_h: int = 40,
    sway_t: float = 0.0,
    snow: bool = False,
    splash_xs: list[float] | None = None,
    xmas_tree: bool = False,
    tree_fi: int = 0,
):
    """Draw lotus pond water strip with swimming colorful fish, lily pads, ripples & splash droplets."""
    w = x1 - x0
    dp = unit_h / 20.0
    dr = ImageDraw.Draw(canvas)
    pond_h = int(28 * dp)
    y_top = sill_y - pond_h

    # Clear sunlit pond water crest & dynamic surface wake wave (no green rim above water!)
    pts = []
    for px in range(0, w + 1, 6):
        wy = y_top + math.sin(px * 0.045 + sway_t * 2.2) * 1.2 * dp + math.cos(px * 0.09 - sway_t * 1.5) * 0.6 * dp
        if splash_xs:
            for sx in splash_xs:
                dx_w = (x0 + px) - sx
                if abs(dx_w) < 90 * dp:
                    env = math.exp(-(dx_w * dx_w) / (2.0 * (28.0 * dp) ** 2))
                    wy += 2.2 * dp * env * math.cos(dx_w / (5.5 * dp) - sway_t * 9.0)
        pts.append((x0 + px, wy))
    water_poly = [(x0, sill_y)] + pts + [(x1, sill_y)]
    dr.polygon(water_poly, fill=(104, 194, 226, 222) if snow else (88, 198, 214, 222))
    dr.line(pts, fill=(224, 250, 255, 245), width=max(2, int(round(2.0 * dp))))

    left_pad = int(26 * dp)
    band_w = max(80, w - left_pad - int(32 * dp))

    # Lily pads & layered pink lotus bloom
    for u_p, bloom in ((0.14, False), (0.48, True), (0.83, False)):
        lx = x0 + left_pad + u_p * band_w + math.sin(sway_t * 1.3 + u_p * 5.0) * 2.5 * dp
        ly = y_top + pond_h * 0.28
        rx, ry = 13 * dp, 5.0 * dp
        dr.pieslice([lx - rx, ly - ry, lx + rx, ly + ry], 18, 342, fill=(92, 178, 86, 248), outline=(56, 108, 52, 240), width=max(2, int(round(1.4 * dp))))
        if bloom:
            bx, by = lx, ly - 3.0 * dp
            for dx_p, col_p in ((-4.2 * dp, (244, 146, 186, 252)), (4.2 * dp, (244, 146, 186, 252)), (0.0, (254, 190, 214, 255))):
                dr.ellipse([bx + dx_p - 4.4 * dp, by - 5.2 * dp, bx + dx_p + 4.4 * dp, by + 2.8 * dp], fill=col_p, outline=(146, 76, 108, 225), width=max(1, int(round(1.2 * dp))))
            dr.ellipse([bx - 1.9 * dp, by - 2.6 * dp, bx + 1.9 * dp, by + 0.8 * dp], fill=(252, 218, 92, 255))

    # Undulating S-curve spine-wave colorful fish swimming gracefully!
    fish_specs = [
        (0.18, 0.56, 1, 0.055, (246, 114, 52), (252, 198, 78), 0),
        (0.37, 0.72, -1, 0.075, (74, 174, 232), (176, 234, 255), 1),
        (0.55, 0.50, 1, 0.062, (248, 208, 68), (255, 244, 176), 2),
        (0.74, 0.74, -1, 0.070, (248, 244, 238), (234, 66, 58), 3),
        (0.89, 0.48, 1, 0.050, (246, 114, 52), (252, 198, 78), 0),
    ]
    prof_s = (0.60, 0.42, 0.16, -0.12, -0.40, -0.62, -0.76)
    prof_w = (0.22, 0.78, 1.00, 0.88, 0.56, 0.26, 0.22)
    ink = (36, 58, 88, 232)
    fin_ink = (48, 76, 108, 195)
    # Smooth continuous heading across turn boundaries (never snaps at edges!)
    for i, (u0, dep, d0, spd, bcol, fcol, kind_f) in enumerate(fish_specs):
        ang_u = sway_t * spd * d0 + u0 * math.pi
        u = 0.5 + 0.44 * math.sin(ang_u)
        proj = math.cos(ang_u)  # continuous -1..+1 sinusoidal horizontal velocity -> zero teleport!
        abs_p = abs(proj)
        fx = x0 + left_pad + u * band_w
        fy = y_top + 4 * dp + dep * (pond_h - 8 * dp) + math.sin(sway_t * 1.8 + i * 1.7) * 1.4 * dp
        bl = 13.5 * dp * proj
        bh = 3.5 * dp
        amp = 2.0 * dp
        t_ph = sway_t * (5.2 + 3.2 * abs_p) + i * 1.4

        sp_pts = []
        for idx_s in range(7):
            k = idx_s / 6.0
            sx_k = fx + prof_s[idx_s] * bl
            sy_k = fy + amp * (k ** 1.45) * math.sin(t_ph - 3.3 * k)
            sp_pts.append((sx_k, sy_k, prof_w[idx_s] * bh))

        up_pts = [(p[0], p[1] - p[2]) for p in sp_pts]
        lo_pts = [(p[0], p[1] + p[2]) for p in reversed(sp_pts)]
        tx0, ty0, tr0 = sp_pts[-1]
        tw1 = amp * 1.10 * math.sin(t_ph - 4.0)
        tw2 = amp * 1.32 * math.sin(t_ph - 4.5)
        tlen = 5.8 * dp * proj
        th = 4.4 * dp * (0.65 + 0.35 * abs_p)
        tail_poly = [
            (tx0, ty0 - tr0 * 0.9),
            (tx0 - tlen * 0.55, fy + tw1 - th * 0.65),
            (tx0 - tlen, fy + tw2 - th),
            (tx0 - tlen * 0.65, fy + tw1),
            (tx0 - tlen, fy + tw2 + th),
            (tx0 - tlen * 0.55, fy + tw1 + th * 0.65),
            (tx0, ty0 + tr0 * 0.9),
        ]
        pec_poly = [
            (sp_pts[2][0], sp_pts[2][1] + sp_pts[2][2] * 0.45),
            (sp_pts[2][0] - 4.0 * dp * proj, sp_pts[2][1] + sp_pts[2][2] + 2.4 * dp),
            (sp_pts[2][0] - 1.6 * dp * proj, sp_pts[2][1] + sp_pts[2][2] * 0.75),
        ]
        dr.polygon(tail_poly, fill=fcol + (242,), outline=fin_ink, width=max(1, int(round(1.1 * dp))))
        dr.polygon(pec_poly, fill=fcol + (225,), outline=fin_ink, width=max(1, int(round(dp))))
        dr.polygon(up_pts + lo_pts, fill=bcol + (248,), outline=ink, width=max(2, int(round(1.2 * dp))))
        if kind_f == 3:
            mx, my, _ = sp_pts[2]
            rx_m = max(1.8 * dp, 3.6 * dp * abs_p)
            dr.ellipse([mx - rx_m, my - 2.2 * dp, mx + rx_m, my + 1.4 * dp], fill=fcol + (242,))
        if abs_p >= 0.22:
            ex = sp_pts[1][0] + 1.1 * dp * proj
            ey = sp_pts[1][1] - sp_pts[1][2] * 0.25
            dr.ellipse([ex - 1.1 * dp, ey - 1.1 * dp, ex + 1.1 * dp, ey + 1.1 * dp], fill=(22, 24, 30, 255))

    # Splashing concentric water ripples & droplet bursts
    if splash_xs:
        for idx_s, sx in enumerate(splash_xs):
            for ring in range(2):
                prog = (sway_t * 1.8 + ring * 0.5 + idx_s * 0.25) % 1.0
                rrx = (6 + 22 * prog) * dp
                rry = rrx * 0.34
                al = int(220 * (1.0 - prog))
                dr.ellipse([sx - rrx, y_top + 5 * dp - rry, sx + rrx, y_top + 5 * dp + rry], outline=(240, 252, 255, al), width=max(2, int(round(1.5 * dp))))
            for k in range(6):
                dp_t = (sway_t * 2.6 + k * 0.16 + idx_s * 0.1) % 1.0
                dx = sx + (k - 2.5) * 9 * dp * dp_t
                dy = y_top + 2 * dp - (28 * dp * math.sin(math.pi * dp_t))
                dr.ellipse([dx - 2.3 * dp, dy - 2.3 * dp, dx + 2.3 * dp, dy + 2.3 * dp], fill=(220, 248, 255, int(245 * (1.0 - dp_t))))

    if xmas_tree:
        tr = bank.tree(tree_fi, unit_h)
        canvas.alpha_composite(tr, (x1 - tr.width - int(14 * dp), sill_y - tr.height))


def draw_snow_overlay(canvas: Image.Image, w: int, h: int, t: float, seed: int = 12, count: int = 42):
    dr = ImageDraw.Draw(canvas)
    rng = random.Random(seed)
    for _ in range(count):
        x0 = rng.uniform(0, w)
        y0 = rng.uniform(0, h)
        vy = rng.uniform(45, 95)
        amp = rng.uniform(14, 34)
        ph = rng.uniform(0, 6.28)
        r = rng.choice((3, 4, 4, 5, 6))
        sx = (x0 + math.sin(t * 1.4 + ph) * amp) % w
        sy = (y0 + t * vy) % h
        dr.ellipse([sx - r - 1, sy - r - 1, sx + r + 1, sy + r + 1], fill=(220, 232, 248, 120))
        dr.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 255, 255, 235))


def draw_android_phone_mockup(canvas: Image.Image, bank: PromoSpriteBank, cx: int, cy: int, phone_h: int = 700, t: float = 0.0, four_edge: bool = False, pond_mode: bool = False):
    """Draw a sleek Android phone frame supporting standard bottom or ALL-4-EDGE garden/pond surround!"""
    pw = int(round(phone_h * 0.48))
    x0, y0 = cx - pw // 2, cy - phone_h // 2
    x1, y1 = x0 + pw, y0 + phone_h
    draw_shadow_rounded(canvas, (x0, y0, x1, y1), radius=36, fill=(42, 34, 30, 255), outline=OUTLINE, stroke_w=5, shadow_offset=(10, 16), shadow_alpha=90)

    # Inner phone screen
    pad = 12
    sx0, sy0, sx1, sy1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle([sx0, sy0, sx1, sy1], radius=26, fill=(246, 244, 238, 255))
    dr.rounded_rectangle([cx - 28, sy0 + 8, cx + 28, sy0 + 16], radius=4, fill=(42, 34, 30, 255))

    # Underlying mobile chat app UI cleanly inset if 4-edge strips surround screen
    inset_side = 28 if four_edge else 10
    inset_top = 66 if four_edge else 26
    dr.rounded_rectangle([sx0 + inset_side, sy0 + inset_top, sx1 - inset_side, sy0 + inset_top + 46], radius=12, fill=(255, 253, 247, 255), outline=(222, 212, 196, 255), width=2)
    hdr_txt = "<  小猫园丁 · 四边全开巡逻中" if four_edge else "<  小猫园丁 · 悬浮窗开启"
    dr.text((sx0 + inset_side + 12, sy0 + inset_top + 23), hdr_txt, font=get_font(15 if four_edge else 17, "bold"), fill=OUTLINE, anchor="lm")
    msgs = [
        (False, "手机四边都能种菜或者改小池塘!"),
        (True, "左边抓完鱼还会爬上顶边戏水~"),
        (False, "中间刷聊天/视频完全不受遮挡"),
    ]
    for k, (is_me, txt) in enumerate(msgs):
        by = sy0 + inset_top + 64 + k * 62
        bw = pw - inset_side * 2 - 44
        bx0 = (sx1 - inset_side - bw - 8) if is_me else (sx0 + inset_side + 8)
        bg = (212, 242, 222, 255) if is_me else (255, 255, 255, 255)
        dr.rounded_rectangle([bx0, by, bx0 + bw, by + 44], radius=14, fill=bg, outline=(215, 206, 190, 255), width=2)
        dr.text((bx0 + 12, by + 22), txt, font=get_font(12 if four_edge else 14, "bold"), fill=OUTLINE, anchor="lm")

    # Optional TOP, LEFT, RIGHT mini strips for 4-edge feature!
    if four_edge:
        # Top strip
        draw_sill_garden_strip(canvas, bank, sx0 + 14, sx1 - 14, sy0 + 56, [(0, 2, 0.25, 1.0, 0.0), (5, 2, 0.72, 1.0, 0.0)], plant_unit_h=15, lawn=0.85, sway_t=t)
        top_cat = bank.cat("orange", False, "loaf", int(t * 4) % 6, 48, flip=True)
        canvas.alpha_composite(top_cat, (cx - 72, sy0 + 56 - top_cat.height))

        # Left & right vertical strips rotated neatly onto inside phone edges!
        v_span = sy1 - sy0 - 150
        strip_img = Image.new("RGBA", (v_span, 56), (0, 0, 0, 0))
        if pond_mode:
            draw_pond_strip(strip_img, bank, 0, v_span, 54, unit_h=16, sway_t=t, splash_xs=[v_span * 0.45])
        else:
            draw_sill_garden_strip(strip_img, bank, 0, v_span, 54, [(6, 2, 0.28, 1.0, 1.0), (8, 2, 0.70, 1.0, 0.0)], plant_unit_h=15, sway_t=t)
        l_rot = strip_img.rotate(-90, expand=True)
        canvas.alpha_composite(l_rot, (sx0 + 2, sy0 + 86))

        r_img = Image.new("RGBA", (v_span, 56), (0, 0, 0, 0))
        draw_pond_strip(r_img, bank, 0, v_span, 54, unit_h=16, sway_t=t + 0.6, splash_xs=[v_span * 0.55])
        r_cat = bank.cat("black", False, "fish", int(t * 5) % 6, 48, flip=True)
        r_img.alpha_composite(r_cat, (v_span // 2 - r_cat.width // 2, 54 - r_cat.height))
        r_rot = r_img.rotate(90, expand=True)
        canvas.alpha_composite(r_rot, (sx1 - r_rot.width - 2, sy0 + 86))

    # Bottom navigation bar + hero bottom strip
    sill_y = sy1 - 44
    dr.rounded_rectangle([cx - 46, sy1 - 18, cx + 46, sy1 - 12], radius=3, fill=(140, 132, 122, 200))
    cat_px = sx0 + int(pw * 0.36) + math.sin(t * 1.4) * 16
    if pond_mode:
        draw_pond_strip(canvas, bank, sx0 + 6, sx1 - 6, sill_y, unit_h=24, sway_t=t, splash_xs=[cat_px + 20])
        cat_im = bank.cat("calico", False, "fish", int(t * 5) % 6, 86, flip=False)
    else:
        draw_sill_garden_strip(
            canvas, bank, sx0 + 6, sx1 - 6, sill_y,
            plants_spec=[(0, 2, 0.12, 1.0, 0.0), (9, 2, 0.72, 1.0, 1.0), (8, 2, 0.90, 1.0, 0.0)],
            plant_unit_h=24, lawn=0.9, snow=False, xmas_tree=False, sway_t=t,
            cat_crush_xs=[cat_px], fert_arc=(cat_px + 28, sx0 + pw * 0.68),
        )
        cat_im = bank.cat("calico", False, "fertilize", int(t * 5) % 6, 86, flip=False)
    canvas.alpha_composite(cat_im, (int(cat_px - cat_im.width // 2), sill_y - cat_im.height))


def draw_pill_tag(dr: ImageDraw.ImageDraw, cx: int, cy: int, text: str, fill=MINT, text_fill=(255, 253, 247, 255), size: int = 24):
    f = get_font(size, "bold")
    bbox = dr.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pw, ph = tw + 36, th + 18
    dr.rounded_rectangle([cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2], radius=ph // 2, fill=fill, outline=OUTLINE, width=3)
    dr.text((cx, cy), text, font=f, fill=text_fill, anchor="mm")


def generate_steam_store_pack(out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    bank = PromoSpriteBank()
    bgs = load_bg_plates()
    saved = []

    # 1) STEAM MAIN CAPSULE (1232 x 706)
    mc = fit_cover(bgs["sun"], 1232, 706)
    draw_mock_app_window(mc, (120, 280, 1112, 618), "Code · 小猫园丁桌面花园.py", theme="vscode")
    draw_sill_garden_strip(
        mc, bank, 120, 1112, 280,
        plants_spec=[(0, 2, 0.08, 1.0, 0.0), (5, 2, 0.22, 1.0, 0.0), (8, 2, 0.42, 1.0, 1.0), (9, 2, 0.72, 1.0, 1.0), (11, 2, 0.89, 1.0, 0.0)],
        plant_unit_h=34, lawn=0.95, sway_t=0.4, cat_crush_xs=[335, 595, 865],
        fert_arc=(645, 770),
    )
    c_blk = bank.cat("black", False, "water", 2, 116)
    c_ora = bank.cat("orange", False, "fertilize", 2, 116)
    c_cal = bank.cat("calico", False, "knead", 2, 114, flip=True)
    mc.alpha_composite(c_blk, (255, 280 - c_blk.height))
    mc.alpha_composite(c_ora, (515, 280 - c_ora.height))
    mc.alpha_composite(c_cal, (805, 280 - c_cal.height))
    draw_game_logo(mc, 616, 102, scale=1.00, bank=bank)
    dr = ImageDraw.Draw(mc)
    draw_pill_tag(dr, 250, 662, "7 种猫咪 × 29 组习性动作", fill=CARD_BG, text_fill=OUTLINE, size=20)
    draw_pill_tag(dr, 616, 662, "浇水 · 施肥 3x 加速 · 摇果树", fill=MINT, text_fill=CREAM, size=20)
    draw_pill_tag(dr, 982, 662, "Windows + Android 双端陪伴", fill=GOLD, text_fill=OUTLINE, size=20)
    p_mc = os.path.join(out_dir, "steam_main_capsule_1232x706.png")
    mc.save(p_mc); saved.append(p_mc)

    # 2) STEAM HEADER CAPSULE (920 x 430)
    hc = fit_cover(bgs["sun"], 920, 430)
    draw_mock_app_window(hc, (48, 224, 872, 412), "Cat-gardener · 桌面窗台花园", theme="light")
    draw_sill_garden_strip(
        hc, bank, 48, 872, 224,
        plants_spec=[(5, 2, 0.14, 1.0, 0.0), (8, 2, 0.36, 1.0, 1.0), (9, 2, 0.62, 1.0, 1.0), (10, 2, 0.85, 1.0, 0.0)],
        plant_unit_h=28, lawn=0.95, sway_t=0.5, cat_crush_xs=[230, 710],
    )
    hc_b = bank.cat("black", False, "pet1", 1, 96)
    hc_s = bank.cat("siamese", False, "loaf", 2, 96, flip=True)
    hc.alpha_composite(hc_b, (180, 224 - hc_b.height))
    hc.alpha_composite(hc_s, (660, 224 - hc_s.height))
    draw_game_logo(hc, 460, 82, scale=0.84, bank=bank)
    p_hc = os.path.join(out_dir, "steam_header_capsule_920x430.png")
    hc.save(p_hc); saved.append(p_hc)

    # 3) STEAM LIBRARY HERO (1920 x 620) & SMALL CAPSULE (462 x 174)
    lh = fit_cover(bgs["sun"], 1920, 620)
    draw_mock_app_window(lh, (160, 390, 1760, 600), "Cat-gardener · 治愈桌面猫咪", theme="vscode")
    draw_sill_garden_strip(
        lh, bank, 160, 1760, 390,
        plants_spec=[(0, 2, 0.08, 1.0, 0.0), (8, 2, 0.24, 1.0, 1.0), (9, 2, 0.44, 1.0, 1.0), (10, 2, 0.68, 1.0, 1.0), (11, 2, 0.88, 1.0, 0.0)],
        plant_unit_h=38, lawn=0.95, xmas_tree=True, sway_t=0.7, cat_crush_xs=[460, 950, 1340],
    )
    for bx, br, act, fi, fl in [(460, "black", "idle", 0, False), (950, "calico", "fertilize", 2, False), (1340, "orange", "play", 2, True)]:
        cim = bank.cat(br, False, act, fi, 132, flip=fl)
        lh.alpha_composite(cim, (bx - cim.width // 2, 390 - cim.height))
    draw_game_logo(lh, 960, 135, scale=1.22, bank=bank)
    p_lh = os.path.join(out_dir, "steam_library_hero_1920x620.png")
    lh.save(p_lh); saved.append(p_lh)

    sc = fit_cover(bgs["sun"], 462, 174)
    draw_game_logo(sc, 231, 87, scale=0.72, bank=bank)
    p_sc = os.path.join(out_dir, "steam_small_capsule_462x174.png")
    sc.save(p_sc); saved.append(p_sc)

    # 4) STORE SCREENSHOTS (6 x 1920 x 1080)
    # Shot 01: Desktop Window Companionship
    s1 = bgs["sun"].copy()
    draw_mock_app_window(s1, (140, 340, 1140, 980), "VS Code · window-gardener/main.py", theme="vscode")
    draw_mock_app_window(s1, (1010, 440, 1810, 1005), "Chrome · 今日摸鱼备忘录", theme="light")
    draw_sill_garden_strip(
        s1, bank, 140, 1140, 340,
        plants_spec=[(0, 2, 0.12, 1.0, 0.0), (5, 2, 0.30, 1.0, 0.0), (8, 2, 0.54, 1.0, 1.0), (9, 2, 0.78, 1.0, 1.0)],
        plant_unit_h=38, lawn=0.95, sway_t=0.4, cat_crush_xs=[430, 910],
    )
    draw_sill_garden_strip(
        s1, bank, 1010, 1810, 440,
        plants_spec=[(6, 2, 0.18, 1.0, 0.0), (10, 2, 0.50, 1.0, 0.0), (11, 2, 0.82, 1.0, 1.0)],
        plant_unit_h=36, lawn=0.92, sway_t=0.6, cat_crush_xs=[1280],
    )
    c1a = bank.cat("black", False, "loaf", 2, 128)
    c1b = bank.cat("orange", False, "birdwatch", 2, 128)
    c1c = bank.cat("ragdoll", False, "stretch", 2, 128, flip=True)
    s1.alpha_composite(c1a, (365, 340 - c1a.height))
    s1.alpha_composite(c1b, (855, 340 - c1b.height))
    s1.alpha_composite(c1c, (1210, 440 - c1c.height))
    draw_game_logo(s1, 960, 118, scale=1.08, bank=bank)
    dr1 = ImageDraw.Draw(s1)
    draw_pill_tag(dr1, 1420, 225, "窗口标题栏化身猫猫的阳光花园草坪", fill=CARD_BG, text_fill=OUTLINE, size=26)
    p1 = os.path.join(out_dir, "shot_01_desktop_companionship.png")
    s1.save(p1); saved.append(p1)

    # Shot 02: 7 Breeds & 31 Feline Habit Animations
    s2 = bgs["sun"].copy()
    dr2 = ImageDraw.Draw(s2)
    draw_text_outlined(dr2, (960, 92), "7 种毛色猫咪 × 31 组真实习性动作", get_font(54, "bold"), fill=(255, 208, 88, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr2, 960, 162, "含池塘戏水、扑抓小鱼 · 统一软萌大头 Q 版画风", fill=MINT, text_fill=CREAM, size=24)

    # Top row: all 7 breeds lineup on grass bar
    draw_shadow_rounded(s2, (90, 225, 1830, 520), radius=24, fill=(255, 253, 247, 238), stroke_w=4)
    draw_sill_garden_strip(s2, bank, 110, 1810, 468, [(0, 2, 0.05, 1.0, 0.0), (8, 2, 0.50, 1.0, 0.0), (11, 2, 0.94, 1.0, 0.0)], plant_unit_h=30, sway_t=0.2)
    acts_row = [("idle", 0), ("pet1", 1), ("loaf", 2), ("knead", 2), ("groom", 3), ("birdwatch", 2), ("roll", 3)]
    for i, ((br_id, zh, en), (act, fi)) in enumerate(zip(BREED_LABELS, acts_row)):
        cx = 235 + i * 240
        cim = bank.cat(br_id, False, act, fi, 126)
        s2.alpha_composite(cim, (cx - cim.width // 2, 468 - cim.height))
        draw_pill_tag(ImageDraw.Draw(s2), cx, 496, zh, fill=CREAM, text_fill=OUTLINE, size=19)

    # Bottom grid: 6 showcased habit action cards
    habits = [
        ("black", "stretch", 2, "伸大懒腰", "全身舒展咕噜"),
        ("calico", "knead", 2, "踩奶踏踏", "开心亮出小肉垫"),
        ("orange", "scratch", 2, "后脚挠痒", "甩头挠耳朵超拟真"),
        ("siamese", "yawn", 2, "张嘴打哈欠", "犯困眯眼想打盹"),
        ("cow", "play", 2, "扑抓玩耍", "亮爪扑咬窗前微风"),
        ("blue", "roll", 3, "晒太阳翻肚", "四脚朝天蹭草坪"),
    ]
    cw, ch = 266, 390
    for idx, (br, act, fi, tit, sub) in enumerate(habits):
        bx0 = 105 + idx * 290
        by0 = 560
        draw_shadow_rounded(s2, (bx0, by0, bx0 + cw, by0 + ch), radius=20, fill=CARD_BG, stroke_w=4, shadow_offset=(0, 8), shadow_alpha=45)
        cim = bank.cat(br, False, act, fi, 140)
        s2.alpha_composite(cim, (bx0 + (cw - cim.width) // 2, by0 + 240 - cim.height))
        dr2 = ImageDraw.Draw(s2)
        dr2.text((bx0 + cw // 2, by0 + 296), tit, font=get_font(27, "bold"), fill=OUTLINE, anchor="mm")
        dr2.text((bx0 + cw // 2, by0 + 342), sub, font=get_font(19, "reg"), fill=(108, 84, 68, 255), anchor="mm")
    p2 = os.path.join(out_dir, "shot_02_breeds_29_actions.png")
    s2.save(p2); saved.append(p2)

    # Shot 03: Watering, Pouch Fertilizing 3x, & Fruit Harvesting
    s3 = bgs["sun"].copy()
    dr3 = ImageDraw.Draw(s3)
    draw_text_outlined(dr3, (960, 88), "全自动园丁猫：浇水 · 抱袋施肥 · 摇树摘果", get_font(52, "bold"), fill=(255, 208, 88, 255), stroke_w=4, anchor="mm")
    cards3 = [
        ("01 主动发现缺水", "举水壶浇灌枯萎幼苗", "water", 2, "black", (228, 340), None, None, [(6, 1, 0.72, 0.3, 0.0)], -1),
        ("02 抱牛皮纸袋施肥", "营养星光 · 3倍生长加速", "fertilize", 2, "calico", None, (232, 345), None, [(9, 1, 0.74, 1.0, 20.0)], -1),
        ("03 摇晃果树与麦田", "掉落红苹果 / 橘子 / 樱桃 / 麦粒", "harvest", 3, "orange", None, None, [(320, 548, (228, 62, 58), False), (358, 554, (244, 190, 56), True), (392, 542, (242, 72, 62), False), (420, 552, (228, 62, 58), False)], [(9, 2, 0.74, 1.0, 20.0)], 0),
    ]
    for i, (t1, t2, act, fi, br, w_arc, f_arc, h_dr, p_spec, sh_idx) in enumerate(cards3):
        bx0 = 90 + i * 595
        draw_shadow_rounded(s3, (bx0, 165, bx0 + 555, 985), radius=26, fill=CARD_BG, stroke_w=5, shadow_offset=(0, 12), shadow_alpha=65)
        draw_mock_app_window(s3, (bx0 + 30, 560, bx0 + 525, 945), f"园丁日志 · {t1}", theme="light" if i != 0 else "vscode")
        gx0, gx1, gy = bx0 + 30, bx0 + 525, 560
        w_a = (gx0 + w_arc[0], gx0 + w_arc[1]) if w_arc else None
        f_a = (gx0 + f_arc[0], gx0 + f_arc[1]) if f_arc else None
        hdr = [(bx0 + hx, hy, col, g) for hx, hy, col, g in h_dr] if h_dr else None
        draw_sill_garden_strip(s3, bank, gx0, gx1, gy, p_spec, plant_unit_h=44, lawn=0.95, sway_t=0.55, cat_crush_xs=[gx0 + 185], shake_idx=sh_idx, water_arc=w_a, fert_arc=f_a, harvest_drops=hdr)
        cim = bank.cat(br, False, act, fi, 148)
        s3.alpha_composite(cim, (gx0 + 185 - cim.width // 2, gy - cim.height))
        dr3 = ImageDraw.Draw(s3)
        draw_pill_tag(dr3, bx0 + 278, 224, t1, fill=MINT if i != 1 else GOLD, text_fill=CREAM if i != 1 else OUTLINE, size=25)
        dr3.text((bx0 + 278, 274), t2, font=get_font(22, "bold"), fill=OUTLINE, anchor="mm")
    p3 = os.path.join(out_dir, "shot_03_fertilize_and_harvest.png")
    s3.save(p3); saved.append(p3)

    # Shot 04: KuroCat-inspired Swap Hissing Duel
    s4 = bgs["sun"].copy()
    dr4 = ImageDraw.Draw(s4)
    draw_text_outlined(dr4, (960, 92), "换猫名场面：弓背炸毛互哈交接", get_font(54, "bold"), fill=(238, 108, 96, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr4, 960, 164, "切换品种触发连续互动演出 · 对峙 → 互哈气泡 → 突进接管", fill=CARD_BG, text_fill=OUTLINE, size=24)
    draw_mock_app_window(s4, (190, 625, 1730, 1015), "桌面主窗台 · 猫咪换班对决现场", theme="vscode")
    draw_sill_garden_strip(s4, bank, 190, 1730, 625, [(0, 2, 0.10, 1.0, 0.0), (8, 2, 0.25, 1.0, 1.0), (9, 2, 0.80, 1.0, 1.0)], plant_unit_h=42, sway_t=0.4, cat_crush_xs=[690, 1120])
    cat_l = bank.cat("black", False, "hiss", 4, 176, flip=False)
    cat_r = bank.cat("siamese", False, "hiss", 5, 176, flip=True)
    lx, rx = 685 - cat_l.width // 2, 1145 - cat_r.width // 2
    s4.alpha_composite(cat_l, (lx, 625 - cat_l.height))
    s4.alpha_composite(cat_r, (rx, 625 - cat_r.height))
    bub1 = bank.bubble("hiss1", 150)
    bub2 = bank.bubble("hiss2", 150)
    bub_s = bank.bubble("shock", 128)
    s4.alpha_composite(bub1, (685 - bub1.width // 2, 625 - cat_l.height - bub1.height - 14))
    s4.alpha_composite(bub2, (1145 - bub2.width // 2, 625 - cat_r.height - bub2.height - 14))
    s4.alpha_composite(bub_s, (915 - bub_s.width // 2, 395))
    p4 = os.path.join(out_dir, "shot_04_swap_hiss_duel.png")
    s4.save(p4); saved.append(p4)

    # Shot 05: Winter & Christmas Edition
    s5 = bgs["winter"].copy()
    dr5 = ImageDraw.Draw(s5)
    draw_text_outlined(dr5, (960, 92), "冬日圣诞限定 · 飘雪、圣诞树与红帽金铃铛", get_font(52, "bold"), fill=(255, 224, 128, 255), stroke_w=4, anchor="mm")
    draw_mock_app_window(s5, (140, 560, 1780, 990), "Winter Edition · 雪夜窗台花园", theme="vscode")
    draw_sill_garden_strip(
        s5, bank, 140, 1780, 560,
        [(3, 2, 0.10, 1.0, 0.0), (4, 2, 0.28, 1.0, 0.0), (8, 2, 0.48, 1.0, 1.0), (9, 2, 0.64, 1.0, 1.0), (11, 2, 0.80, 1.0, 1.0)],
        plant_unit_h=44, lawn=0.95, snow=True, xmas_tree=True, tree_fi=1, sway_t=0.35, cat_crush_xs=[340, 620, 920, 1250],
    )
    for cx, br, act, fi, fl in [(340, "black", "idle", 0, False), (620, "siamese", "fertilize", 2, False), (920, "orange", "loaf", 2, False), (1250, "calico", "pet1", 2, True)]:
        cim = bank.cat(br, True, act, fi, 146, flip=fl)
        s5.alpha_composite(cim, (cx - cim.width // 2, 560 - cim.height))
    draw_snow_overlay(s5, 1920, 1080, t=1.2, seed=25, count=70)
    p5 = os.path.join(out_dir, "shot_05_winter_xmas_edition.png")
    s5.save(p5); saved.append(p5)

    # Shot 06: PC + Android 4-Edge Dual Platform
    s6 = bgs["sun"].copy()
    dr6 = ImageDraw.Draw(s6)
    draw_text_outlined(dr6, (960, 90), "Windows PC × Android 手机四边环绕养猫", get_font(52, "bold"), fill=(255, 208, 88, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr6, 560, 165, "Windows：花田 / 池塘一键切换 · 吸附窗口", fill=CARD_BG, text_fill=OUTLINE, size=22)
    draw_pill_tag(dr6, 1480, 165, "Android：手机四边皆可种菜抓鱼 · 不挡操作", fill=MINT, text_fill=CREAM, size=22)

    draw_mock_app_window(s6, (90, 480, 1120, 980), "Windows · 小猫园丁桌面挂件", theme="vscode")
    draw_sill_garden_strip(s6, bank, 90, 1120, 480, [(0, 2, 0.14, 1.0, 0.0), (8, 2, 0.45, 1.0, 1.0), (9, 2, 0.78, 1.0, 1.0)], plant_unit_h=38, xmas_tree=True, sway_t=0.4, cat_crush_xs=[340, 690])
    pc_c1 = bank.cat("black", False, "water", 2, 128)
    pc_c2 = bank.cat("orange", False, "loaf", 2, 124, flip=True)
    s6.alpha_composite(pc_c1, (280, 480 - pc_c1.height))
    s6.alpha_composite(pc_c2, (640, 480 - pc_c2.height))

    draw_android_phone_mockup(s6, bank, 1500, 610, phone_h=720, t=0.8, four_edge=True, pond_mode=True)
    p6 = os.path.join(out_dir, "shot_06_pc_android_dual_platform.png")
    s6.save(p6); saved.append(p6)

    # Shot 07: NEW! Lotus Fish Pond Mode (Splashing & Catching Colorful Fish)
    s7 = bgs["sun"].copy()
    dr7 = ImageDraw.Draw(s7)
    draw_text_outlined(dr7, (960, 90), "全新「鱼儿小池塘」：踩水戏水 · 抱鱼炫耀", get_font(52, "bold"), fill=(108, 224, 240, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr7, 960, 162, "金鱼 / 蓝青鳉 / 柠檬鱼 / 丹顶锦鲤自在游弋 · 猫咪扑捉四溅水花", fill=MINT, text_fill=CREAM, size=24)

    draw_mock_app_window(s7, (130, 560, 1790, 1005), "Pond Mode · 窗台荷叶小池塘", theme="vscode")
    draw_pond_strip(s7, bank, 130, 1790, 560, unit_h=46, sway_t=0.75, snow=False, splash_xs=[490, 1020, 1390], xmas_tree=False)
    p_c1 = bank.cat("black", False, "splash", 3, 148)
    p_c2 = bank.cat("orange", False, "fish", 3, 148)
    p_c3 = bank.cat("calico", False, "fish", 1, 148, flip=True)
    s7.alpha_composite(p_c1, (490 - p_c1.width // 2, 560 - p_c1.height))
    s7.alpha_composite(p_c2, (985 - p_c2.width // 2, 560 - p_c2.height))
    s7.alpha_composite(p_c3, (1410 - p_c3.width // 2, 560 - p_c3.height))
    dr7 = ImageDraw.Draw(s7)
    draw_pill_tag(dr7, 490, 325, "趴岸啪嗒戏水花", fill=CARD_BG, text_fill=OUTLINE, size=22)
    draw_pill_tag(dr7, 1000, 325, "双爪抱住大红鲤!", fill=GOLD, text_fill=OUTLINE, size=22)
    draw_pill_tag(dr7, 1410, 325, "俯身猛扑捞活鱼", fill=CARD_BG, text_fill=OUTLINE, size=22)
    p7 = os.path.join(out_dir, "shot_07_pond_fishing_splash.png")
    s7.save(p7); saved.append(p7)

    return saved


if __name__ == "__main__":
    outs = generate_steam_store_pack(os.path.join(PROJ, "promo", "steam"))
    for o in outs:
        print("CREATED:", o)
