"""Steam Store promotional assets & real-engine scene renderer for Cat-gardener."""
import math
import os
import random
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJ not in sys.path:
    sys.path.insert(0, PROJ)

from app.assets import (  # noqa: E402
    HAT_SPEC,
    PLANT_SPEC,
    Bitmap,
    CatSpriteSet,
    PlantAndDecorAssets,
)
from app.config import AppConfig  # noqa: E402
from app.environment import tint_cat_bgra_copy  # noqa: E402
from app.garden import Garden, GardenManager, PlantInst, WaterBit  # noqa: E402
from app.panel import SettingsPanel  # noqa: E402

ASSETS_DIR = os.path.join(PROJ, "assets")
OUTLINE = (74, 46, 30, 255)
CREAM = (255, 251, 241, 255)
CARD_BG = (255, 253, 247, 255)
MINT = (110, 187, 143, 255)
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

_FONT_CACHE: dict[tuple[int, str], ImageFont.FreeTypeFont] = {}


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
    f = ImageFont.truetype(p, max(8, int(size)))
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


def premul_bgra_to_pil(bgra: np.ndarray) -> Image.Image:
    """Convert premultiplied uint8 BGRA buffer cleanly to straight-alpha PIL Image."""
    h, w, _ = bgra.shape
    a = bgra[..., 3:4].astype(np.float32)
    mask = a[..., 0] > 0
    rgb = np.zeros((h, w, 3), dtype=np.uint8)
    if np.any(mask):
        denom = np.maximum(a, 1.0)
        b = bgra[..., 0:1].astype(np.float32) * (255.0 / denom)
        g = bgra[..., 1:2].astype(np.float32) * (255.0 / denom)
        r = bgra[..., 2:3].astype(np.float32) * (255.0 / denom)
        rgb[..., 0:1] = np.where(mask[..., None], np.clip(np.round(r), 0, 255), 0).astype(np.uint8)
        rgb[..., 1:2] = np.where(mask[..., None], np.clip(np.round(g), 0, 255), 0).astype(np.uint8)
        rgb[..., 2:3] = np.where(mask[..., None], np.clip(np.round(b), 0, 255), 0).astype(np.uint8)
    rgba = np.concatenate([rgb, bgra[..., 3:4]], axis=2)
    return Image.fromarray(rgba, mode="RGBA")


def _tint_bg_plate(base: Image.Image, mult_rgb: tuple[float, float, float], sky_tint: tuple[int, int, int, int]) -> Image.Image:
    arr = np.array(base.convert("RGBA"), dtype=np.float32)
    arr[..., 0] = np.clip(arr[..., 0] * mult_rgb[0], 0, 255)
    arr[..., 1] = np.clip(arr[..., 1] * mult_rgb[1], 0, 255)
    arr[..., 2] = np.clip(arr[..., 2] * mult_rgb[2], 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
    if sky_tint[3] > 0:
        ov = Image.new("RGBA", out.size, sky_tint)
        out.alpha_composite(ov)
    return out


def load_bg_plates() -> dict[str, Image.Image]:
    sun_p = os.path.join(PROJ, "promo", "_bg", "sunlit_desk_bg.jpg")
    if os.path.isfile(sun_p):
        sun = fit_cover(Image.open(sun_p), 1920, 1080)
    else:
        sun = Image.new("RGBA", (1920, 1080), (242, 232, 214, 255))

    dawn = _tint_bg_plate(sun, (1.02, 0.94, 0.98), (255, 206, 224, 34))
    dusk = _tint_bg_plate(sun, (0.76, 0.62, 0.56), (94, 52, 68, 86))

    # Dreamy winter evening sky with warm golden fairy bokeh & distant snow hills
    win = Image.new("RGBA", (1920, 1080), (24, 38, 62, 255))
    dr = ImageDraw.Draw(win)
    for y in range(1080):
        t = y / 1080.0
        r = int(20 + 26 * t + 12 * (t ** 2))
        g = int(34 + 42 * t)
        b = int(66 + 44 * t)
        dr.line([(0, y), (1920, y)], fill=(r, g, b, 255))

    rng = random.Random(77)
    bokeh = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    bdr = ImageDraw.Draw(bokeh)
    for _ in range(48):
        bx = rng.randint(40, 1880)
        by = rng.randint(40, 920)
        br = rng.randint(18, 64)
        col = rng.choice([(255, 224, 138, 56), (255, 198, 128, 48), (168, 220, 255, 42)])
        bdr.ellipse([bx - br, by - br, bx + br, by + br], fill=col)
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(radius=18))
    win.alpha_composite(bokeh)

    sdr = ImageDraw.Draw(win)
    for _ in range(75):
        sx = rng.randint(30, 1890)
        sy = rng.randint(25, 480)
        sr = rng.choice((1, 2, 2, 3))
        sdr.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(246, 250, 255, rng.randint(120, 220)))
    hill1 = [(0, 1080), (0, 860), (360, 810), (740, 870), (1180, 795), (1580, 855), (1920, 820), (1920, 1080)]
    sdr.polygon(hill1, fill=(38, 64, 92, 235))
    hill2 = [(0, 1080), (0, 920), (420, 880), (860, 945), (1320, 890), (1720, 935), (1920, 905), (1920, 1080)]
    sdr.polygon(hill2, fill=(224, 236, 248, 220))
    win = win.filter(ImageFilter.GaussianBlur(radius=1.0))

    return {"sun": sun, "dawn": dawn, "dusk": dusk, "winter": win, "night": win}


class RealPromoRenderer:
    """Renders 100% genuine in-app GardenManager strips, tinted CatSpriteSet cats, and SettingsPanel."""

    def __init__(self, dpi: int = 168, cat_mul: float = 1.56, plant_mul: float = 1.49):
        self.dpi = dpi
        self.dp = dpi / 96.0
        self.cat_mul = cat_mul
        self.plant_mul = plant_mul
        self.cat_scale = (41.0 * self.dp) / HAT_SPEC * cat_mul
        self.plant_scale = (30.0 * self.dp) / PLANT_SPEC * plant_mul
        self.assets = PlantAndDecorAssets()
        self.garden_h = self.assets.rebuild(self.plant_scale, self.cat_scale, dpi)
        self._cats: dict[tuple[str, bool, int], CatSpriteSet] = {}
        self._cat_pil_cache: dict[tuple, Image.Image] = {}
        self._bubbles: dict[tuple[str, int], Image.Image] = {}

    def cat_set(self, breed: str, xmas: bool = False, dpi: int | None = None) -> CatSpriteSet:
        d = self.dpi if dpi is None else dpi
        key = (breed, xmas, d)
        hit = self._cats.get(key)
        if hit is None:
            sc = (41.0 * (d / 96.0)) / HAT_SPEC * self.cat_mul
            hit = CatSpriteSet(breed, xmas, sc)
            self._cats[key] = hit
        return hit

    def cat_pil(
        self,
        breed: str,
        xmas: bool,
        act: str,
        fi: int,
        flip: bool = False,
        time_phase: str = "noon",
        weather: str = "sunny",
        dpi: int | None = None,
    ) -> Image.Image:
        d = self.dpi if dpi is None else dpi
        key = (breed, xmas, act, fi, flip, time_phase, weather, d)
        hit = self._cat_pil_cache.get(key)
        if hit is not None:
            return hit
        bmp: Bitmap = self.cat_set(breed, xmas, d).frame(act, fi, flip=flip)
        bgra = bmp.bgra if (time_phase == "noon" and weather != "rain") else tint_cat_bgra_copy(bmp.bgra, time_phase, weather)
        im = premul_bgra_to_pil(bgra)
        self._cat_pil_cache[key] = im
        return im

    def bubble_pil(self, kind: str, dpi: int | None = None) -> Image.Image | None:
        d = self.dpi if dpi is None else dpi
        key = (kind, d)
        if key in self._bubbles:
            return self._bubbles[key]
        path = os.path.join(ASSETS_DIR, "christmas", f"bubble_{kind}.png")
        if not os.path.isfile(path):
            return None
        dp = d / 96.0
        target_w = max(24, int(round(56.0 * dp)))
        im = Image.open(path).convert("RGBA")
        target_h = max(12, int(round(im.height * target_w / max(1, im.width))))
        sim = im.resize((target_w, target_h), Image.Resampling.LANCZOS)
        self._bubbles[key] = sim
        return sim

    def create_manager(self, W: int, xmas_tree: bool = False, dpi: int | None = None) -> tuple[GardenManager, Garden]:
        d = self.dpi if dpi is None else dpi
        dp = d / 96.0
        if d == self.dpi:
            ass = self.assets
            gh = self.garden_h
        else:
            ass = PlantAndDecorAssets()
            cs = (41.0 * dp) / HAT_SPEC * self.cat_mul
            ps = (30.0 * dp) / PLANT_SPEC * self.plant_mul
            gh = ass.rebuild(ps, cs, d)
        gm = GardenManager(ass)
        gm.garden_h = gh
        gm.g_x0 = 0
        gm.g_strip_w = W
        gm.left_pad = int(22 * dp)
        btn_w = int((168 if xmas_tree else 118) * dp)
        gm.band_w = W - gm.left_pad - btn_w
        if gm.band_w < 40:
            gm.left_pad = int(10 * dp)
            gm.band_w = max(10, W - gm.left_pad - 10)
        g = Garden(hwnd=1, species=9)
        return gm, g

    def populate_garden(
        self,
        gm: GardenManager,
        g: Garden,
        plants_spec: list[tuple[int, int, float, float, float]],  # (sp, stage, u, water, fert)
        seed: int = 42,
    ):
        g.plants.clear()
        for sp, st, u, water, fert in plants_spec:
            g.plants.append(PlantInst(sp=sp, stage=st, u=u, y_jit=0.0, water=water, grow=0.5, pop=0.0, wet=0.0, fert=fert))
        gm.ensure_pond_fish(g, max(300, int(gm.g_strip_w * 96 / max(1, self.dpi))))

    def compose_strip_with_cat(
        self,
        canvas: Image.Image,
        gm: GardenManager,
        g: Garden,
        x0: int,
        sill_y: int,
        cat_specs: list[dict],
        lawn: float = 0.78,
        xmas_tree: bool = False,
        snow_enabled: bool = False,
        dt: float = 1.0 / 60.0,
        pond_mode: bool = False,
        time_phase: str = "noon",
        weather: str = "sunny",
        dpi: int | None = None,
        pour_front: bool = False,
    ):
        d = self.dpi if dpi is None else dpi
        dp = d / 96.0
        W = gm.g_strip_w
        H = gm.garden_h
        gm.g_x0 = x0

        # Use primary cat (first spec) to drive authentic GardenManager interactions
        pcat = cat_specs[0] if cat_specs else None
        job = pcat.get("job", 0) if pcat else 0
        job_plant = pcat.get("job_plant", -1) if pcat else -1
        cat_frame = pcat.get("fi", 0) if pcat else 0
        cat_x = pcat.get("x", float(x0 + W // 2)) if pcat else float(x0)
        cat_on_sill = bool(pcat and pcat.get("on_sill", True))
        cat_moving = bool(pcat and pcat.get("moving", False))

        spout_dx, spout_up = 0, 0
        if pcat:
            act = pcat.get("act", "idle")
            if act in ("water", "fertilize"):
                cb = self.cat_set(pcat["breed"], pcat.get("xmas", False), d).frame(act, 0)
                if act == "water":
                    spout_dx = int(round((0.89 - 0.5) * cb.w))
                    spout_up = int(round(0.28 * cb.h))
                else:
                    fl_s = -1 if pcat.get("flip", False) else 1
                    spout_dx = fl_s * int(round(0.32 * cb.w))
                    spout_up = int(round(0.25 * cb.h))

        bgra = gm.render_strip(
            g, W, H, d, lawn, xmas_tree, snow_enabled, dt,
            job, job_plant, cat_frame, cat_x, spout_dx, spout_up,
            cat_on_sill=cat_on_sill, cat_moving=cat_moving,
            pond_mode=pond_mode, time_phase=time_phase, weather=weather,
            fade_k=1.0, as_array=True,
        )
        strip_im = premul_bgra_to_pil(bgra)

        def _draw_cats():
            for c in cat_specs:
                cim = self.cat_pil(
                    c["breed"], c.get("xmas", False), c.get("act", "idle"),
                    c.get("fi", 0), flip=c.get("flip", False),
                    time_phase=time_phase, weather=weather, dpi=d,
                )
                cx = int(round(c["x"] - cim.width / 2.0))
                cy = int(round(sill_y + c.get("y_off", 0.0) - cim.height))
                canvas.alpha_composite(cim, (cx, cy))
                bub_name = c.get("bubble")
                if bub_name:
                    bim = self.bubble_pil(bub_name, d)
                    if bim is not None:
                        bob = int(round(c.get("bob_px", 0.0)))
                        bx = int(round(c["x"] - bim.width / 2.0))
                        by = cy - bim.height - max(2, int(round(3 * dp))) + bob
                        canvas.alpha_composite(bim, (bx, by))

        if pour_front:
            _draw_cats()
            canvas.alpha_composite(strip_im, (x0, sill_y - H))
        else:
            canvas.alpha_composite(strip_im, (x0, sill_y - H))
            _draw_cats()


def render_real_settings_panel(
    cfg_overrides: dict | None = None,
    weather_status: str = "中午 · 晴 18°C",
    dpi: int = 104,
    has_live_weather: bool = True,
) -> Image.Image:
    """Render the actual cream-paper SettingsPanel UI using app.panel.SettingsPanel._draw_bgra."""
    cfg = AppConfig()
    cfg.breed = "black"
    cfg.pond_mode = False
    cfg.time_mode = "auto"
    cfg.weather_mode = "auto"
    cfg.fps = 60
    cfg.cat_mul = 1.56
    cfg.plant_mul = 1.49
    cfg.lawn = 0.75
    if cfg_overrides:
        for k, v in cfg_overrides.items():
            setattr(cfg, k, v)

    class _MockWeatherClient:
        def snapshot(self):
            return {"fetching": False, "has_live": has_live_weather, "weather": "sunny"}

        def status_text(self, time_mode: str, weather_mode: str) -> str:
            return weather_status

    class _MockEngine:
        def __init__(self):
            self.cfg = cfg
            self.weather_client = _MockWeatherClient()

        @staticmethod
        def now() -> int:
            return 10000

    p = object.__new__(SettingsPanel)
    p.engine = _MockEngine()
    p.dpi = dpi
    p.w = p._dip(340)
    p.h = p._dip(640)
    p.hover_id = None
    p.drag_slider = -1
    p.reset_flash_until = 0
    p.target_hwnd = None
    p._rgba_cache = None
    p.hits = {}
    p.slider_tracks = []
    p._build_layout()
    p._draw_bgra()
    panel_im = Image.fromarray(p._rgba_cache, mode="RGBA")
    # Wrap cleanly in soft window drop shadow
    pad = 22
    framed = Image.new("RGBA", (panel_im.width + pad * 2, panel_im.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", framed.size, (0, 0, 0, 0))
    sdr = ImageDraw.Draw(sh)
    sdr.rounded_rectangle([pad + 4, pad + 8, pad + panel_im.width + 4, pad + panel_im.height + 10], radius=18, fill=(32, 22, 16, 78))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=10))
    framed.alpha_composite(sh)
    framed.alpha_composite(panel_im, (pad, pad))
    return framed


def draw_shadow_rounded(
    canvas: Image.Image,
    box: tuple[int, int, int, int],
    radius: int,
    fill,
    outline=OUTLINE,
    stroke_w: int = 3,
    shadow_offset: tuple[int, int] = (0, 10),
    shadow_alpha: int = 58,
):
    x0, y0, x1, y1 = box
    if shadow_alpha > 0:
        sx, sy = shadow_offset
        pad = 36
        lx0 = max(0, x0 + min(0, sx) - pad)
        ly0 = max(0, y0 + min(0, sy) - pad)
        lx1 = min(canvas.width, x1 + max(0, sx) + pad)
        ly1 = min(canvas.height, y1 + max(0, sy) + pad)
        if lx1 > lx0 and ly1 > ly0:
            sh = Image.new("RGBA", (lx1 - lx0, ly1 - ly0), (0, 0, 0, 0))
            sdr = ImageDraw.Draw(sh)
            sdr.rounded_rectangle(
                [x0 + sx - lx0, y0 + sy - ly0, x1 + sx - lx0, y1 + sy - ly0],
                radius=radius, fill=(28, 22, 18, shadow_alpha),
            )
            sh = sh.filter(ImageFilter.GaussianBlur(radius=14))
            canvas.alpha_composite(sh, (lx0, ly0))
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=stroke_w)


def draw_windows_app_frame(
    canvas: Image.Image,
    box: tuple[int, int, int, int],
    title: str,
    theme: str = "vscode",
    content: str = "code",
):
    """Draw a clean Windows 11 style application window with right-aligned ─ □ × caption buttons."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    is_dark = (theme == "vscode")
    body_col = (30, 32, 38, 250) if is_dark else (250, 249, 246, 250)
    bar_col = (44, 46, 54, 255) if is_dark else (238, 236, 232, 255)
    border_col = (68, 72, 82, 255) if is_dark else (184, 178, 170, 255)
    fg_col = (228, 232, 240, 255) if is_dark else (48, 44, 40, 255)
    bar_h = max(34, min(42, int(h * 0.11)))

    draw_shadow_rounded(canvas, box, radius=10, fill=body_col, outline=border_col, stroke_w=2, shadow_offset=(0, 12), shadow_alpha=72)
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle([x0 + 1, y0 + 1, x1 - 1, y0 + bar_h], radius=9, fill=bar_col)
    dr.rectangle([x0 + 1, y0 + bar_h // 2, x1 - 1, y0 + bar_h], fill=bar_col)
    dr.line([(x0 + 1, y0 + bar_h), (x1 - 1, y0 + bar_h)], fill=border_col, width=1)

    # Left small app badge + title
    badge_c = (0, 122, 204, 255) if is_dark else (86, 168, 122, 255)
    dr.rounded_rectangle([x0 + 14, y0 + bar_h // 2 - 8, x0 + 30, y0 + bar_h // 2 + 8], radius=4, fill=badge_c)
    dr.text((x0 + 40, y0 + bar_h // 2), title, font=get_font(15, "bold"), fill=fg_col, anchor="lm")

    # Right Windows caption buttons (─, □, ×) matching Windows btn_zone (~126px)
    bw = 40
    bx_close = x1 - bw
    bx_max = x1 - bw * 2
    bx_min = x1 - bw * 3
    cy = y0 + bar_h // 2
    # Minimize ─
    dr.line([(bx_min + 14, cy + 2), (bx_min + 26, cy + 2)], fill=fg_col, width=2)
    # Maximize □
    dr.rectangle([bx_max + 14, cy - 5, bx_max + 25, cy + 5], outline=fg_col, width=2)
    # Close ×
    dr.line([(bx_close + 14, cy - 5), (bx_close + 25, cy + 5)], fill=fg_col, width=2)
    dr.line([(bx_close + 25, cy - 5), (bx_close + 14, cy + 5)], fill=fg_col, width=2)

    cy0 = y0 + bar_h + 14
    if content == "code" and is_dark:
        sb_w = int(w * 0.21)
        dr.rectangle([x0 + 2, y0 + bar_h + 1, x0 + sb_w, y1 - 2], fill=(24, 25, 30, 255))
        for k in range(10):
            ry = cy0 + k * 26
            if ry + 12 > y1 - 16:
                break
            dr.rounded_rectangle([x0 + 18, ry, x0 + sb_w - 20 - (k % 3) * 16, ry + 10], radius=4, fill=(78, 86, 102, 180))
        colors = [(198, 120, 221, 195), (97, 175, 239, 195), (152, 195, 121, 195), (229, 192, 123, 195)]
        for k in range(13):
            ry = cy0 + k * 27
            if ry + 12 > y1 - 18:
                break
            indent = 22 + ((k % 4 in (1, 2)) * 24)
            lx = x0 + sb_w + indent
            for seg in range(2 + (k % 3)):
                sw = 42 + ((k * 37 + seg * 53) % 98)
                if lx + sw > x1 - 24:
                    break
                dr.rounded_rectangle([lx, ry, lx + sw, ry + 11], radius=4, fill=colors[(k + seg) % len(colors)])
                lx += sw + 12
    else:
        card_cols = [(236, 245, 239, 255), (253, 244, 228, 255), (236, 242, 252, 255)] if not is_dark else [(42, 46, 56, 255), (46, 44, 54, 255), (40, 48, 56, 255)]
        pad = 22
        cw = (w - pad * 3) // 2
        for col_i in range(2):
            bx = x0 + pad + col_i * (cw + pad)
            for row_i in range(3):
                by = cy0 + row_i * 102
                if by + 84 > y1 - 14:
                    break
                dr.rounded_rectangle([bx, by, bx + cw, by + 84], radius=10, fill=card_cols[(col_i + row_i) % 3])
                bar_f = (196, 188, 176, 175) if not is_dark else (112, 120, 138, 175)
                dr.rounded_rectangle([bx + 16, by + 18, bx + cw - 36, by + 30], radius=5, fill=bar_f)
                dr.rounded_rectangle([bx + 16, by + 44, bx + cw - 72, by + 54], radius=5, fill=bar_f)


def draw_windows_taskbar(canvas: Image.Image, time_str: str = "14:20", dark: bool = False):
    w, h = canvas.size
    tb_h = 46
    y0 = h - tb_h
    bg = (28, 30, 36, 238) if dark else (240, 243, 248, 238)
    line_c = (64, 68, 78, 255) if dark else (206, 210, 218, 255)
    fg = (232, 236, 244, 255) if dark else (38, 42, 48, 255)
    ov = Image.new("RGBA", (w, tb_h), bg)
    canvas.alpha_composite(ov, (0, y0))
    dr = ImageDraw.Draw(canvas)
    dr.line([(0, y0), (w, y0)], fill=line_c, width=1)

    # Centered Windows 11 app icons
    cx = w // 2
    # Start icon
    sx = cx - 96
    for dx in (0, 11):
        for dy in (0, 11):
            dr.rectangle([sx + dx, y0 + 13 + dy, sx + dx + 9, y0 + 13 + dy + 9], fill=(0, 120, 212, 255))
    icon_cols = [(72, 168, 238, 255), (242, 194, 78, 255), (110, 187, 143, 255), (96, 125, 198, 255)]
    for i, c in enumerate(icon_cols):
        ix = cx - 44 + i * 38
        dr.rounded_rectangle([ix, y0 + 11, ix + 24, y0 + 35], radius=6, fill=c)

    # Right tray clock & cat tray status dot
    dr.ellipse([w - 118, y0 + 18, w - 106, y0 + 30], fill=MINT, outline=OUTLINE, width=2)
    dr.text((w - 58, y0 + 23), time_str, font=get_font(14, "bold"), fill=fg, anchor="mm")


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


def draw_pill_tag(dr: ImageDraw.ImageDraw, cx: int, cy: int, text: str, fill=MINT, text_fill=CREAM, size: int = 22):
    f = get_font(size, "bold")
    bbox = dr.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pw, ph = tw + 34, th + 16
    dr.rounded_rectangle([cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2], radius=ph // 2, fill=fill, outline=OUTLINE, width=3)
    dr.text((cx, cy), text, font=f, fill=text_fill, anchor="mm")


def draw_game_logo(canvas: Image.Image, renderer: RealPromoRenderer, cx: int, cy: int, scale: float = 1.0):
    badge_w = int(round(580 * scale))
    badge_h = int(round(134 * scale))
    x0, y0 = cx - badge_w // 2, cy - badge_h // 2
    draw_shadow_rounded(
        canvas, (x0, y0, x0 + badge_w, y0 + badge_h),
        radius=int(26 * scale), fill=CARD_BG, outline=OUTLINE, stroke_w=max(3, int(round(4.5 * scale))),
        shadow_offset=(0, int(10 * scale)), shadow_alpha=72,
    )
    dr = ImageDraw.Draw(canvas)
    rib_w, rib_h = int(410 * scale), int(38 * scale)
    rx0, ry0 = cx - rib_w // 2 + int(40 * scale), y0 + badge_h - int(20 * scale)
    dr.rounded_rectangle([rx0, ry0, rx0 + rib_w, ry0 + rib_h], radius=int(19 * scale), fill=MINT, outline=OUTLINE, width=max(2, int(round(3.2 * scale))))

    f_title = get_font(max(24, int(round(58 * scale))), "bold")
    f_sub = get_font(max(11, int(round(17 * scale))), "bold")
    draw_text_outlined(dr, (cx + int(42 * scale), cy - int(12 * scale)), "小猫园丁", f_title, fill=(255, 210, 92, 255), stroke_fill=OUTLINE, stroke_w=max(2, int(round(4.2 * scale))), anchor="mm")
    dr.text((cx + int(42 * scale), ry0 + rib_h // 2), "CAT-GARDENER · WINDOWS & ANDROID", font=f_sub, fill=CREAM, anchor="mm")

    cat_im = renderer.cat_pil("black", False, "pet1", 1, dpi=max(96, int(round(136 * scale))))
    canvas.alpha_composite(cat_im, (x0 + int(18 * scale), y0 + (badge_h - cat_im.height) // 2 - int(3 * scale)))


def draw_real_android_phone(
    canvas: Image.Image,
    renderer: RealPromoRenderer,
    cx: int,
    cy: int,
    phone_h: int = 720,
    t: float = 0.4,
    pond_mode: bool = True,
    four_edge: bool = True,
):
    """Draw Android phone running actual MainActivity cream-paper UI + GardenSandboxView + 4-edge overlay."""
    pw = int(round(phone_h * 0.47))
    x0, y0 = cx - pw // 2, cy - phone_h // 2
    x1, y1 = x0 + pw, y0 + phone_h
    draw_shadow_rounded(canvas, (x0, y0, x1, y1), radius=34, fill=(38, 32, 28, 255), outline=OUTLINE, stroke_w=5, shadow_offset=(10, 16), shadow_alpha=90)

    pad = 12
    sx0, sy0, sx1, sy1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
    sw = sx1 - sx0
    dr = ImageDraw.Draw(canvas)
    # Actual MainActivity background #FFF9EE
    dr.rounded_rectangle([sx0, sy0, sx1, sy1], radius=24, fill=(255, 249, 238, 255))
    dr.rounded_rectangle([cx - 28, sy0 + 8, cx + 28, sy0 + 15], radius=4, fill=(38, 32, 28, 255))

    # Inner MainActivity cream cards (#FFFDF7, 2px #4A2E1E) inset cleanly inside 4-edge strips
    in_l = sx0 + (44 if four_edge else 12)
    in_r = sx1 - (44 if four_edge else 12)
    in_t = sy0 + (46 if four_edge else 24)
    in_w = in_r - in_l

    # Card 1: Hero & Mode switch
    dr.rounded_rectangle([in_l, in_t, in_r, in_t + 114], radius=14, fill=CARD_BG, outline=OUTLINE, width=2)
    dr.text((in_l + 12, in_t + 18), "小猫园丁 · 花田与池塘", font=get_font(12, "bold"), fill=OUTLINE, anchor="lm")
    dr.rounded_rectangle([in_l + 10, in_t + 36, in_r - 10, in_t + 62], radius=12, fill=(232, 106, 96, 255), outline=OUTLINE, width=2)
    dr.text(((in_l + in_r) // 2, in_t + 49), "悬浮运行中（点击停止）", font=get_font(11, "bold"), fill=CREAM, anchor="mm")
    bw2 = (in_w - 28) // 2
    dr.rounded_rectangle([in_l + 10, in_t + 72, in_l + 10 + bw2, in_t + 100], radius=13, fill=MINT if not pond_mode else (244, 239, 228, 255), outline=OUTLINE, width=2)
    dr.rounded_rectangle([in_r - 10 - bw2, in_t + 72, in_r - 10, in_t + 100], radius=13, fill=MINT if pond_mode else (244, 239, 228, 255), outline=OUTLINE, width=2)
    dr.text((in_l + 10 + bw2 // 2, in_t + 86), "窗台花田种菜", font=get_font(10, "bold"), fill=CREAM if not pond_mode else OUTLINE, anchor="mm")
    dr.text((in_r - 10 - bw2 // 2, in_t + 86), "鱼儿小池塘", font=get_font(10, "bold"), fill=CREAM if pond_mode else OUTLINE, anchor="mm")

    # Card 2: 4-Edge Screen Toggle + Time/Weather chips
    c2_y = in_t + 124
    dr.rounded_rectangle([in_l, c2_y, in_r, c2_y + 118], radius=14, fill=CARD_BG, outline=OUTLINE, width=2)
    dr.text((in_l + 12, c2_y + 16), "屏幕四边分布（小猫巡逻四边）", font=get_font(10, "bold"), fill=OUTLINE, anchor="lm")
    ew = (in_w - 32) // 4
    for ei, elbl in enumerate(("底部", "顶部", "左侧", "右侧")):
        ex = in_l + 10 + ei * (ew + 4)
        dr.rounded_rectangle([ex, c2_y + 32, ex + ew, c2_y + 56], radius=11, fill=MINT, outline=OUTLINE, width=2)
        dr.text((ex + ew // 2, c2_y + 44), elbl, font=get_font(10, "bold"), fill=CREAM, anchor="mm")
    dr.text((in_l + 12, c2_y + 72), "时段与天气：清晨/中午/黄昏/晚 · 晴雨雪", font=get_font(9, "bold"), fill=(107, 83, 68, 255), anchor="lm")
    tw4 = (in_w - 32) // 4
    for wi, (wlbl, wsel) in enumerate((("自动", True), ("晴天", False), ("雨天", False), ("下雪", False))):
        wx = in_l + 10 + wi * (tw4 + 4)
        dr.rounded_rectangle([wx, c2_y + 84, wx + tw4, c2_y + 106], radius=10, fill=MINT if wsel else (244, 239, 228, 255), outline=OUTLINE, width=2)
        dr.text((wx + tw4 // 2, c2_y + 95), wlbl, font=get_font(10, "bold"), fill=CREAM if wsel else OUTLINE, anchor="mm")

    # Card 3: GardenSandboxView preview window (#F3EFE4)
    sb_y0 = c2_y + 128
    sb_y1 = sy1 - 58
    dr.rounded_rectangle([in_l, sb_y0, in_r, sb_y1], radius=14, fill=(243, 239, 228, 255), outline=OUTLINE, width=2)
    sb_sill = sb_y1 - 125
    dr.rounded_rectangle([in_l + 10, sb_sill, in_r - 10, sb_y1 - 10], radius=10, fill=(255, 253, 247, 255), outline=OUTLINE, width=2)
    dr.rectangle([in_l + 12, sb_sill + 2, in_r - 12, sb_sill + 24], fill=(238, 229, 212, 255))
    dr.text((in_l + 18, sb_sill + 13), "小池塘试玩台 · 摸猫/拖拽爬回", font=get_font(9, "bold"), fill=OUTLINE, anchor="lm")

    # Real GardenManager strips along Android sandbox + 4 screen edges (single active patrolling cat!)
    sb_w = (in_r - 10) - (in_l + 10)
    gm_sb, g_sb = renderer.create_manager(sb_w, xmas_tree=False, dpi=70)
    renderer.populate_garden(gm_sb, g_sb, [(0, 2, 0.16, 1.0, 0.0), (9, 2, 0.78, 1.0, 1.0)])
    renderer.compose_strip_with_cat(
        canvas, gm_sb, g_sb, in_l + 10, sb_sill,
        [{"breed": "calico", "act": "fish", "fi": 3, "x": float(in_l + 10 + sb_w * 0.44), "job": 10}],
        pond_mode=pond_mode, dpi=70,
    )

    if four_edge:
        # Bottom real strip
        gm_b, g_b = renderer.create_manager(sw - 12, xmas_tree=False, dpi=70)
        renderer.populate_garden(gm_b, g_b, [(0, 2, 0.14, 1.0, 0.0), (5, 2, 0.50, 1.0, 0.0), (9, 2, 0.85, 1.0, 1.0)])
        renderer.compose_strip_with_cat(canvas, gm_b, g_b, sx0 + 6, sy1 - 24, [], pond_mode=True, dpi=70)
        # Top real strip
        gm_t, g_t = renderer.create_manager(sw - 24, xmas_tree=False, dpi=58)
        renderer.populate_garden(gm_t, g_t, [(0, 2, 0.25, 1.0, 0.0), (8, 2, 0.75, 1.0, 0.0)])
        gm_t.g_strip_w = sw - 24
        t_arr = gm_t.render_strip(g_t, sw - 24, gm_t.garden_h, 58, 0.75, False, False, 0.02, 0, -1, 0, 0.0, 0, 0, pond_mode=False, as_array=True)
        canvas.alpha_composite(premul_bgra_to_pil(t_arr), (sx0 + 12, sy0 + 42 - gm_t.garden_h))

        # Left & Right rotated strips matching GardenCanvasRenderer.applyEdgeTransform!
        v_span = (sy1 - 44) - (sy0 + 70)
        gm_lr, g_lr = renderer.create_manager(v_span, xmas_tree=False, dpi=56)
        renderer.populate_garden(gm_lr, g_lr, [(0, 2, 0.20, 1.0, 0.0), (6, 2, 0.52, 1.0, 0.0), (9, 2, 0.82, 1.0, 1.0)])
        lr_arr = gm_lr.render_strip(g_lr, v_span, gm_lr.garden_h, 56, 0.75, False, False, 0.02, 0, -1, 0, 0.0, 0, 0, pond_mode=True, as_array=True)
        lr_im = premul_bgra_to_pil(lr_arr)
        l_rot = lr_im.rotate(-90, expand=True)
        canvas.alpha_composite(l_rot, (sx0 + 2, sy0 + 70))

        # Right side gets the active patrolling overlay cat (so only 1 overlay cat runs on phone edges!)
        r_canv = Image.new("RGBA", (v_span, gm_lr.garden_h + 52), (0, 0, 0, 0))
        gm_rr, g_rr = renderer.create_manager(v_span, xmas_tree=False, dpi=54)
        renderer.populate_garden(gm_rr, g_rr, [(0, 2, 0.24, 1.0, 0.0), (8, 2, 0.78, 1.0, 0.0)])
        renderer.compose_strip_with_cat(
            r_canv, gm_rr, g_rr, 0, r_canv.height - 4,
            [{"breed": "black", "act": "crawl", "fi": int(t * 6) % 4, "x": v_span * 0.42, "flip": True}],
            pond_mode=False, dpi=54,
        )
        r_rot = r_canv.rotate(90, expand=True)
        canvas.alpha_composite(r_rot, (sx1 - r_rot.width - 2, sy0 + 70))

    dr.rounded_rectangle([cx - 46, sy1 - 14, cx + 46, sy1 - 9], radius=3, fill=(140, 132, 122, 200))


def generate_steam_store_pack(out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    bgs = load_bg_plates()
    r144 = RealPromoRenderer(dpi=144)
    r168 = RealPromoRenderer(dpi=168)
    saved = []

    # 1) STEAM MAIN CAPSULE (1232 x 706) — 1 real cat + real strip + Windows window
    mc = fit_cover(bgs["sun"], 1232, 706)
    draw_windows_app_frame(mc, (120, 325, 1112, 635), "Visual Studio Code · window-gardener/main.py", theme="vscode")
    gm_mc, g_mc = r144.create_manager(992, xmas_tree=False)
    r144.populate_garden(gm_mc, g_mc, [(0, 2, 0.12, 1.0, 0.0), (5, 2, 0.30, 1.0, 0.0), (8, 2, 0.56, 1.0, 1.0), (9, 2, 0.86, 1.0, 1.0)])
    for _ in range(18):
        gm_mc.update_bits(0.03, gm_mc.garden_h, 2, 2, 2, 2, 505.0, 35, 18, g_mc)
    r144.compose_strip_with_cat(
        mc, gm_mc, g_mc, 120, 325,
        [{"breed": "black", "act": "water", "fi": 2, "x": 505.0, "job": 2, "job_plant": 2, "moving": False}],
        pour_front=True,
    )
    draw_game_logo(mc, r144, 616, 86, scale=0.90)
    dr = ImageDraw.Draw(mc)
    draw_pill_tag(dr, 240, 674, "7 种猫咪 × 31 组动作", fill=CARD_BG, text_fill=OUTLINE, size=19)
    draw_pill_tag(dr, 616, 674, "花田种菜 · 荷叶池塘 · 昼夜天气", fill=MINT, text_fill=CREAM, size=19)
    draw_pill_tag(dr, 992, 674, "Windows + Android 双端", fill=GOLD, text_fill=OUTLINE, size=19)
    p_mc = os.path.join(out_dir, "steam_main_capsule_1232x706.png")
    mc.save(p_mc); saved.append(p_mc)

    # 2) STEAM HEADER CAPSULE (920 x 430)
    hc = fit_cover(bgs["sun"], 920, 430)
    draw_windows_app_frame(hc, (48, 258, 872, 414), "Chrome · 桌面窗台笔记", theme="light", content="notes")
    gm_hc, g_hc = r144.create_manager(824, xmas_tree=False)
    r144.populate_garden(gm_hc, g_hc, [(5, 2, 0.14, 1.0, 0.0), (8, 2, 0.44, 1.0, 1.0), (1, 2, 0.80, 1.0, 0.0)])
    r144.compose_strip_with_cat(hc, gm_hc, g_hc, 48, 258, [{"breed": "siamese", "act": "loaf", "fi": 2, "x": 330.0, "flip": True}])
    draw_game_logo(hc, r144, 460, 72, scale=0.68)
    p_hc = os.path.join(out_dir, "steam_header_capsule_920x430.png")
    hc.save(p_hc); saved.append(p_hc)

    # 3) STEAM LIBRARY HERO (1920 x 620) & SMALL CAPSULE (462 x 174)
    lh = fit_cover(bgs["sun"], 1920, 620)
    draw_windows_app_frame(lh, (160, 420, 1760, 602), "Visual Studio Code · 小猫园丁桌面陪伴", theme="vscode")
    gm_lh, g_lh = r168.create_manager(1600, xmas_tree=True)
    r168.populate_garden(gm_lh, g_lh, [(0, 2, 0.10, 1.0, 0.0), (8, 2, 0.30, 1.0, 1.0), (9, 2, 0.66, 1.0, 1.0), (11, 2, 0.85, 1.0, 0.0)])
    r168.compose_strip_with_cat(lh, gm_lh, g_lh, 160, 420, [{"breed": "calico", "act": "fertilize", "fi": 2, "x": 760.0, "job": 8, "job_plant": 2}], xmas_tree=True, pour_front=True)
    draw_game_logo(lh, r168, 960, 96, scale=0.98)
    p_lh = os.path.join(out_dir, "steam_library_hero_1920x620.png")
    lh.save(p_lh); saved.append(p_lh)

    sc = fit_cover(bgs["sun"], 462, 174)
    draw_game_logo(sc, r144, 231, 87, scale=0.72)
    p_sc = os.path.join(out_dir, "steam_small_capsule_462x174.png")
    sc.save(p_sc); saved.append(p_sc)

    # 4) STORE SCREENSHOTS (8 x 1920 x 1080) — ALL grounded in real desktop/Android UI & rendering!
    # Shot 01: Real Desktop Window + Real Cream-Paper Settings Panel + Windows Taskbar
    s1 = bgs["sun"].copy()
    draw_windows_app_frame(s1, (100, 368, 1180, 965), "Visual Studio Code · window-gardener/main.py", theme="vscode")
    draw_windows_app_frame(s1, (540, 470, 1460, 1005), "Google Chrome · 摸鱼资讯与待办", theme="light", content="notes")
    gm_s1, g_s1 = r168.create_manager(1080, xmas_tree=False)
    r168.populate_garden(gm_s1, g_s1, [(0, 2, 0.12, 1.0, 0.0), (5, 2, 0.32, 1.0, 0.0), (8, 2, 0.56, 1.0, 1.0), (9, 2, 0.80, 1.0, 1.0)])
    for _ in range(10):
        gm_s1._update_grass_ripples(0.03, 1080, 168, 430.0, True)
    r168.compose_strip_with_cat(
        s1, gm_s1, g_s1, 100, 368,
        [{"breed": "black", "act": "knead", "fi": 2, "x": 540.0, "moving": False}],
    )
    panel_im = render_real_settings_panel(
        {"breed": "black", "pond_mode": False, "time_mode": "auto", "weather_mode": "auto"},
        weather_status="中午 · 晴 22°C", dpi=104,
    )
    s1.alpha_composite(panel_im, (1430, 235))
    draw_windows_taskbar(s1, "13:45", dark=False)
    draw_game_logo(s1, r168, 640, 92, scale=0.90)
    dr1 = ImageDraw.Draw(s1)
    draw_pill_tag(dr1, 1620, 175, "右键小猫呼出真实奶油纸质设置面板", fill=CARD_BG, text_fill=OUTLINE, size=22)
    p1 = os.path.join(out_dir, "shot_01_desktop_companionship.png")
    s1.save(p1); saved.append(p1)

    # Shot 02: 7 Breeds x 31 Habit Animations Catalog
    s2 = bgs["sun"].copy()
    dr2 = ImageDraw.Draw(s2)
    draw_text_outlined(dr2, (960, 86), "7 种毛色猫咪 × 31 组真实习性动作图鉴", get_font(50, "bold"), fill=(255, 208, 88, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr2, 960, 152, "同一手绘 Q 版大头圆帽画风 · 含池塘抓鱼、戏水、施肥、摇果树", fill=MINT, text_fill=CREAM, size=23)
    draw_shadow_rounded(s2, (90, 215, 1830, 515), radius=24, fill=(255, 253, 247, 242), stroke_w=4)
    gm_s2, g_s2 = r144.create_manager(1700, xmas_tree=False)
    r144.populate_garden(gm_s2, g_s2, [(0, 2, 0.06, 1.0, 0.0), (8, 2, 0.50, 1.0, 0.0), (11, 2, 0.92, 1.0, 0.0)])
    acts_row = [("idle", 0), ("pet1", 1), ("loaf", 2), ("knead", 2), ("groom", 3), ("birdwatch", 2), ("roll", 3)]
    cats_s2 = []
    for i, ((br_id, zh, _), (act, fi)) in enumerate(zip(BREED_LABELS, acts_row)):
        cats_s2.append({"breed": br_id, "act": act, "fi": fi, "x": float(235 + i * 240)})
    r144.compose_strip_with_cat(s2, gm_s2, g_s2, 110, 464, cats_s2)
    dr2 = ImageDraw.Draw(s2)
    for i, (_, zh, _) in enumerate(BREED_LABELS):
        draw_pill_tag(dr2, 235 + i * 240, 492, zh, fill=CREAM, text_fill=OUTLINE, size=18)

    habits = [
        ("black", "stretch", 2, "伸大懒腰", "全身舒展咕噜"),
        ("calico", "knead", 2, "踩奶踏踏", "开心亮出小肉垫"),
        ("orange", "scratch", 2, "后脚挠痒", "甩头挠耳朵超拟真"),
        ("siamese", "yawn", 2, "张嘴打哈欠", "犯困眯眼想打盹"),
        ("cow", "play", 2, "扑抓玩耍", "亮爪扑咬窗前微风"),
        ("blue", "fish", 3, "抱鱼炫耀", "荷叶池塘一把捞鱼"),
    ]
    cw, ch = 266, 390
    for idx, (br, act, fi, tit, sub) in enumerate(habits):
        bx0 = 105 + idx * 290
        by0 = 555
        draw_shadow_rounded(s2, (bx0, by0, bx0 + cw, by0 + ch), radius=20, fill=CARD_BG, stroke_w=4, shadow_offset=(0, 8), shadow_alpha=45)
        cim = r168.cat_pil(br, False, act, fi, dpi=180)
        s2.alpha_composite(cim, (bx0 + (cw - cim.width) // 2, by0 + 240 - cim.height))
        dr2 = ImageDraw.Draw(s2)
        dr2.text((bx0 + cw // 2, by0 + 296), tit, font=get_font(26, "bold"), fill=OUTLINE, anchor="mm")
        dr2.text((bx0 + cw // 2, by0 + 342), sub, font=get_font(18, "reg"), fill=(108, 84, 68, 255), anchor="mm")
    p2 = os.path.join(out_dir, "shot_02_breeds_29_actions.png")
    s2.save(p2); saved.append(p2)

    # Shot 03: Real Watering -> Fertilizing -> Tree Shaking Harvest (1 real cat per window card)
    s3 = bgs["sun"].copy()
    dr3 = ImageDraw.Draw(s3)
    draw_text_outlined(dr3, (960, 84), "全自动园丁实景：浇水 · 抱袋施肥 · 摇树摘果", get_font(50, "bold"), fill=(255, 208, 88, 255), stroke_w=4, anchor="mm")
    cards3 = [
        ("01 发现缺水主动浇灌", "水滴抛物线落入花盆中心", "water", 2, "black", 2, [(6, 1, 0.78, 0.25, 0.0)], True),
        ("02 抱牛皮纸袋施肥 3x 加速", "琥珀颗粒与金绿营养星光萦绕", "fertilize", 2, "calico", 8, [(9, 1, 0.78, 1.0, 25.0)], False),
        ("03 摇晃麦穗与果树掉落果实", "苹果 / 橘子 / 樱桃 / 麦粒弹跳滚落", "harvest", 3, "orange", 6, [(9, 2, 0.72, 1.0, 25.0)], False),
    ]
    for i, (t1, t2, act, fi, br, job_id, p_spec, pf) in enumerate(cards3):
        bx0 = 90 + i * 595
        draw_shadow_rounded(s3, (bx0, 155, bx0 + 555, 995), radius=24, fill=CARD_BG, stroke_w=4, shadow_offset=(0, 12), shadow_alpha=65)
        draw_windows_app_frame(s3, (bx0 + 28, 560, bx0 + 527, 960), f"园丁工作窗 · {t1}", theme="vscode" if i == 0 else "light", content="code" if i == 0 else "notes")
        gx0, gy = bx0 + 28, 560
        gw = 499
        gm3, g3 = r168.create_manager(gw, xmas_tree=False)
        r168.populate_garden(gm3, g3, p_spec)
        cat_px = float(gx0 + (155 if i == 1 else 180))
        gm3.g_x0 = gx0
        if job_id == 2:
            for _ in range(20):
                gm3.update_bits(0.03, gm3.garden_h, 2, 2, 0, fi, cat_px, 30, 24, g3)
        elif job_id == 8:
            gm3.fert_burst_plant = 0
            for _ in range(22):
                gm3.update_bits(0.03, gm3.garden_h, 2, 8, 0, fi, cat_px, 34, 22, g3)
        elif job_id == 6:
            gm3.harvest_burst_plant = 0
            for _ in range(8):
                gm3.update_harvest_drops(0.030, gm3.garden_h, 2, r168.dp, 6, 0, fi, g3)
        r168.compose_strip_with_cat(
            s3, gm3, g3, gx0, gy,
            [{"breed": br, "act": act, "fi": fi, "x": cat_px, "job": job_id, "job_plant": 0}],
            pour_front=pf,
        )
        dr3 = ImageDraw.Draw(s3)
        draw_pill_tag(dr3, bx0 + 278, 214, t1, fill=MINT if i != 1 else GOLD, text_fill=CREAM if i != 1 else OUTLINE, size=22)
        dr3.text((bx0 + 278, 262), t2, font=get_font(20, "bold"), fill=OUTLINE, anchor="mm")
    p3 = os.path.join(out_dir, "shot_03_fertilize_and_harvest.png")
    s3.save(p3); saved.append(p3)

    # Shot 04: Swap Hiss Duel (Real 2-cat confrontation with real bubbles & crushed grass)
    s4 = bgs["sun"].copy()
    dr4 = ImageDraw.Draw(s4)
    draw_text_outlined(dr4, (960, 88), "换猫名场面：弓背炸毛互哈交接", get_font(52, "bold"), fill=CORAL, stroke_w=4, anchor="mm")
    draw_pill_tag(dr4, 960, 158, "切换品种触发真实「登场 → 拍击 → 炸毛互哈气泡 → 突进驱离」演出", fill=CARD_BG, text_fill=OUTLINE, size=23)
    draw_windows_app_frame(s4, (180, 600, 1740, 1005), "桌面活动窗口 · 换猫交接实景", theme="vscode")
    r192 = RealPromoRenderer(dpi=192)
    gm_4, g_4 = r192.create_manager(1560, xmas_tree=False)
    r192.populate_garden(gm_4, g_4, [(0, 2, 0.12, 1.0, 0.0), (8, 2, 0.28, 1.0, 1.0), (9, 2, 0.80, 1.0, 1.0)])
    r192.compose_strip_with_cat(
        s4, gm_4, g_4, 180, 600,
        [
            {"breed": "black", "act": "hiss", "fi": 4, "x": 740.0, "bubble": "hiss1", "bob_px": -4},
            {"breed": "siamese", "act": "hiss", "fi": 5, "x": 1110.0, "flip": True, "bubble": "hiss2", "bob_px": 4},
        ],
    )
    shock = r192.bubble_pil("shock", 192)
    if shock is not None:
        s4.alpha_composite(shock, (925 - shock.width // 2, 415))
    draw_windows_taskbar(s4, "15:10", dark=False)
    p4 = os.path.join(out_dir, "shot_04_swap_hiss_duel.png")
    s4.save(p4); saved.append(p4)

    # Shot 05: Real Winter & Christmas Edition (1 cat in Christmas outfit + real snow/fireflies/tree!)
    s5 = bgs["winter"].copy()
    dr5 = ImageDraw.Draw(s5)
    draw_text_outlined(dr5, (960, 86), "冬日圣诞限定 · 真实雪夜窗台、圣诞树与飘雪", get_font(50, "bold"), fill=(255, 224, 128, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr5, 960, 152, "红帽金铃铛装扮 · 闪灯圣诞树与礼物盒 · 雪夜草坪与萤火虫", fill=MINT, text_fill=CREAM, size=23)
    draw_windows_app_frame(s5, (140, 560, 1780, 980), "Visual Studio Code · 冬日圣诞窗台", theme="vscode")
    gm5, g5 = r168.create_manager(1640, xmas_tree=True)
    r168.populate_garden(gm5, g5, [(3, 2, 0.14, 1.0, 0.0), (4, 2, 0.32, 1.0, 0.0), (8, 2, 0.56, 1.0, 1.0), (11, 2, 0.78, 1.0, 1.0)])
    for _ in range(45):
        gm5.update_snow(0.04, 1640, gm5.garden_h, 168, True)
        gm5.update_fireflies(0.04, 1640, gm5.garden_h, r168.dp, True)
    r168.compose_strip_with_cat(
        s5, gm5, g5, 140, 560,
        [{"breed": "black", "xmas": True, "act": "loaf", "fi": 2, "x": 810.0}],
        xmas_tree=True, snow_enabled=True, time_phase="night", weather="snow",
    )
    draw_windows_taskbar(s5, "21:30", dark=True)
    p5 = os.path.join(out_dir, "shot_05_winter_xmas_edition.png")
    s5.save(p5); saved.append(p5)

    # Shot 06: Windows PC (with Taskbar auto-fallback) + Authentic Android 4-Edge App UI!
    s6 = bgs["sun"].copy()
    dr6 = ImageDraw.Draw(s6)
    draw_text_outlined(dr6, (960, 86), "Windows PC × Android 手机四边全能养猫", get_font(50, "bold"), fill=(255, 208, 88, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr6, 560, 156, "Windows：窗口切换自动跟随 · 最大化落回任务栏", fill=CARD_BG, text_fill=OUTLINE, size=21)
    draw_pill_tag(dr6, 1480, 156, "Android：实机奶油界面 × 顶/底/左/右四边种菜抓鱼", fill=MINT, text_fill=CREAM, size=21)

    draw_windows_app_frame(s6, (90, 460, 1110, 975), "Windows 桌面窗口 · 小猫园丁（切换窗口自动吸附）", theme="vscode")
    gm6, g6 = r168.create_manager(1020, xmas_tree=False)
    r168.populate_garden(gm6, g6, [(0, 2, 0.14, 1.0, 0.0), (8, 2, 0.45, 1.0, 1.0), (9, 2, 0.78, 1.0, 1.0)])
    r168.compose_strip_with_cat(s6, gm6, g6, 90, 460, [{"breed": "orange", "act": "crawl", "fi": 1, "x": 520.0, "moving": True}])
    draw_windows_taskbar(s6, "11:20", dark=False)
    draw_real_android_phone(s6, r144, 1500, 610, phone_h=740, t=0.6, pond_mode=True, four_edge=True)
    p6 = os.path.join(out_dir, "shot_06_pc_android_dual_platform.png")
    s6.save(p6); saved.append(p6)

    # Shot 07: REAL Pond Mode Showcase (2 clean separate windows showing Splash + Fish Catch!)
    s7 = bgs["sun"].copy()
    dr7 = ImageDraw.Draw(s7)
    draw_text_outlined(dr7, (960, 78), "「鱼儿小池塘」真实实景：踩水涟漪 · 抱鱼炫耀", get_font(50, "bold"), fill=(96, 224, 244, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr7, 960, 144, "无绿边澄澈水面 · S形摆尾游鱼（金鱼/蓝青鳉/柠檬鱼/丹顶锦鲤）· 水花波纹联动", fill=MINT, text_fill=CREAM, size=22)

    # Panel A (left/top): Orange cat scooping fish in sunlit pond
    draw_windows_app_frame(s7, (90, 435, 930, 975), "Chrome · 日间池塘抓鱼（每窗一只猫猫自在捕鱼）", theme="light", content="notes")
    gm7a, g7a = r168.create_manager(840, xmas_tree=False)
    r168.populate_garden(gm7a, g7a, [(0, 2, 0.2, 1.0, 0.0)])
    gm7a.g_x0 = 90
    gm7a.pond_splash_x = 420.0
    for _ in range(12):
        gm7a.advance_pond(g7a, 0.03, 840, gm7a.garden_h, 168, 0.78, 10, 0, 3, 490.0, False)
    r168.compose_strip_with_cat(
        s7, gm7a, g7a, 90, 435,
        [{"breed": "orange", "act": "fish", "fi": 3, "x": 490.0, "job": 10, "job_plant": 0}],
        pond_mode=True, pour_front=False,
    )

    # Panel B (right/bottom): Black cat wading & splashing in VS Code pond
    draw_windows_app_frame(s7, (990, 435, 1830, 975), "VS Code · 踩水戏水波纹（扑溅水花惊散游鱼）", theme="vscode")
    gm7b, g7b = r168.create_manager(840, xmas_tree=False)
    r168.populate_garden(gm7b, g7b, [(0, 2, 0.2, 1.0, 0.0)])
    gm7b.g_x0 = 990
    gm7b.pond_splash_x = 410.0
    for _ in range(14):
        gm7b.advance_pond(g7b, 0.03, 840, gm7b.garden_h, 168, 0.78, 12, 0, 1, 410.0, True)
    r168.compose_strip_with_cat(
        s7, gm7b, g7b, 990, 435,
        [{"breed": "black", "act": "splash", "fi": 2, "x": 1400.0, "job": 12, "moving": True}],
        pond_mode=True, pour_front=True,
    )
    draw_windows_taskbar(s7, "16:08", dark=False)
    dr7 = ImageDraw.Draw(s7)
    draw_pill_tag(dr7, 510, 224, "双爪抱起活蹦乱跳的金鱼！", fill=GOLD, text_fill=OUTLINE, size=21)
    draw_pill_tag(dr7, 1410, 224, "浅水踏浪激起动态波纹与水滴", fill=CARD_BG, text_fill=OUTLINE, size=21)
    p7 = os.path.join(out_dir, "shot_07_pond_fishing_splash.png")
    s7.save(p7); saved.append(p7)

    # Shot 08: Real Time-of-Day (Dawn/Noon/Dusk/Night) & Weather (Sunny/Rain/Snow)
    s8 = bgs["dusk"].copy()
    dr8 = ImageDraw.Draw(s8)
    draw_text_outlined(dr8, (960, 72), "全新昼夜光影 × 本地实时天气联动", get_font(50, "bold"), fill=(255, 214, 112, 255), stroke_w=4, anchor="mm")
    draw_pill_tag(dr8, 960, 134, "读取电脑时间切换 清晨 / 中午 / 黄昏 / 晚上 · 实时天气 晴 / 雨 / 雪 · 设置面板自由指定", fill=MINT, text_fill=CREAM, size=21)

    grid_specs = [
        (60, 355, 815, 560, "dawn", "sunny", False, "清晨 · 晨曦花田", "black", "stretch", 2, "light"),
        (855, 355, 1610, 560, "noon", "sunny", False, "中午 · 阳光麦田果树", "orange", "idle", 1, "light"),
        (60, 775, 815, 1005, "dusk", "rain", False, "黄昏 · 雨丝湿润浇灌", "calico", "loaf", 2, "vscode"),
        (855, 775, 1610, 1005, "night", "sunny", True, "夜晚 · 萤火虫小池塘", "siamese", "fish", 3, "vscode"),
    ]
    for wx0, wy0, wx1, wy1, ph, wt, pm, lbl, br, act, fi, th in grid_specs:
        draw_windows_app_frame(s8, (wx0, wy0, wx1, wy1), lbl, theme=th, content="notes" if th == "light" else "code")
        ww = wx1 - wx0
        gm_q, g_q = r144.create_manager(ww, xmas_tree=False)
        r144.populate_garden(gm_q, g_q, [(0, 2, 0.14, 1.0, 0.0), (5, 2, 0.36, 1.0, 0.0), (9, 2, 0.78, 1.0, 1.0)])
        for p_inst in g_q.plants:
            p_inst.wet = 0.75 if wt == "rain" else 0.0
        for _ in range(36):
            if wt == "rain":
                gm_q.update_rain(0.03, g_q, ww, gm_q.garden_h, 144, 0.78, pm, True)
            if ph == "night":
                gm_q.update_fireflies(0.04, ww, gm_q.garden_h, r144.dp, True)
            if pm:
                gm_q.advance_pond(g_q, 0.03, ww, gm_q.garden_h, 144, 0.78, 0, -1, 0, None, False)
        r144.compose_strip_with_cat(
            s8, gm_q, g_q, wx0, wy0,
            [{"breed": br, "act": act, "fi": fi, "x": float(wx0 + ww * 0.46), "job": 10 if pm else 0}],
            pond_mode=pm, time_phase=ph, weather=wt, pour_front=False,
        )

    # Compact real time/weather SettingsPanel on the right column
    small_panel = render_real_settings_panel(
        {"time_mode": "dusk", "weather_mode": "rain", "pond_mode": False},
        weather_status="黄昏 · 雨 15°C", dpi=70,
    )
    s8.alpha_composite(small_panel, (1615, 255))
    draw_windows_taskbar(s8, "18:15", dark=True)
    p8 = os.path.join(out_dir, "shot_08_time_of_day_and_weather.png")
    s8.save(p8); saved.append(p8)

    return saved


if __name__ == "__main__":
    outs = generate_steam_store_pack(os.path.join(PROJ, "promo", "steam"))
    for o in outs:
        print("CREATED:", o)
