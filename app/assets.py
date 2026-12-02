"""Asset loading, scaling, premultiplied BGRA conversion, and caching."""
import os
import sys
import numpy as np
from PIL import Image


def resource_root() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def asset_path(*parts: str) -> str:
    return os.path.join(resource_root(), "assets", *parts)


ACTION_DEFS = {
    "idle":   {"frames": 4,  "frame_ms": 200, "anchor": 0, "loop": True},
    "crawl":  {"frames": 4,  "frame_ms": 150, "anchor": 0, "loop": True},
    "climb":  {"frames": 4,  "frame_ms": 110, "anchor": 0, "loop": False},
    "tend":   {"frames": 4,  "frame_ms": 190, "anchor": 0, "loop": False},
    "water":  {"frames": 6,  "frame_ms": 250, "anchor": 0, "loop": False},
    "drop":   {"frames": 4,  "frame_ms": 110, "anchor": 0, "loop": False},
    "dangle": {"frames": 4,  "frame_ms": 120, "anchor": 1, "loop": True},
    "hold":   {"frames": 4,  "frame_ms": 120, "anchor": 1, "loop": True},
    "fall":   {"frames": 2,  "frame_ms": 95,  "anchor": 0, "loop": True},
    "rest":   {"frames": 2,  "frame_ms": 340, "anchor": 0, "loop": True},
    "land":   {"frames": 3,  "frame_ms": 95,  "anchor": 0, "loop": False},
    "wall":   {"frames": 12, "frame_ms": 80,  "anchor": 0, "loop": True},
    "sleep":  {"frames": 4,  "frame_ms": 420, "anchor": 0, "loop": True},
    "pet1":   {"frames": 3,  "frame_ms": 170, "anchor": 0, "loop": True},
    "pet2":   {"frames": 3,  "frame_ms": 170, "anchor": 0, "loop": True},
    "ledge":  {"frames": 6,  "frame_ms": 160, "anchor": 0, "loop": False},
    "leap":   {"frames": 3,  "frame_ms": 200, "anchor": 0, "loop": False},
    "hiss":   {"frames": 8,  "frame_ms": 95,  "anchor": 0, "loop": True},
    "stretch":{"frames": 6,  "frame_ms": 145, "anchor": 0, "loop": False},
    "groom":  {"frames": 6,  "frame_ms": 165, "anchor": 0, "loop": False},
    "play":   {"frames": 6,  "frame_ms": 120, "anchor": 0, "loop": False},
    "yawn":   {"frames": 5,  "frame_ms": 170, "anchor": 0, "loop": False},
    "loaf":   {"frames": 6,  "frame_ms": 240, "anchor": 0, "loop": True},
    "knead":  {"frames": 6,  "frame_ms": 145, "anchor": 0, "loop": True},
    "scratch":{"frames": 6,  "frame_ms": 105, "anchor": 0, "loop": False},
    "birdwatch":{"frames": 6,"frame_ms": 155, "anchor": 0, "loop": False},
    "roll":   {"frames": 6,  "frame_ms": 175, "anchor": 0, "loop": False},
    "harvest":{"frames": 6,  "frame_ms": 145, "anchor": 0, "loop": False},
    "fertilize":{"frames": 6, "frame_ms": 210, "anchor": 0, "loop": False},
    "splash": {"frames": 6,  "frame_ms": 125, "anchor": 0, "loop": False},
    "fish":   {"frames": 6,  "frame_ms": 185, "anchor": 0, "loop": False},
}

HAT_SPEC = 130.0  # matches compact 0.65x packed sprites in assets/cats
PLANT_SPEC = 200.0
NUM_SPECIES = 12


class Bitmap:
    """Premultiplied BGRA bitmap ready for UpdateLayeredWindow + RGBA numpy view."""

    __slots__ = ("w", "h", "rgba", "bgra_bytes", "alpha")

    def __init__(self, rgba: np.ndarray):
        self.h, self.w = rgba.shape[:2]
        self.rgba = np.ascontiguousarray(rgba, dtype=np.uint8)
        self.alpha = self.rgba[..., 3]
        # Premultiplied BGRA for GDI DIBSection
        a = self.alpha.astype(np.uint16)[..., None]
        bgra = np.empty_like(self.rgba)
        bgra[..., 0] = (self.rgba[..., 2].astype(np.uint16) * a[..., 0] // 255).astype(np.uint8)
        bgra[..., 1] = (self.rgba[..., 1].astype(np.uint16) * a[..., 0] // 255).astype(np.uint8)
        bgra[..., 2] = (self.rgba[..., 0].astype(np.uint16) * a[..., 0] // 255).astype(np.uint8)
        bgra[..., 3] = self.alpha
        self.bgra_bytes = bgra.tobytes()

    def flip_h(self) -> "Bitmap":
        return Bitmap(self.rgba[:, ::-1, :].copy())


def _resize_pil(im: Image.Image, scale: float) -> Image.Image:
    """Premultiplied-alpha resampling to avoid bright/dark outline halos."""
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    resamp = Image.Resampling.LANCZOS if scale < 0.8 else Image.Resampling.BILINEAR
    rgba = np.array(im.convert("RGBA"), dtype=np.float32)
    a = rgba[..., 3:4] / 255.0
    premult = np.empty_like(rgba, dtype=np.uint8)
    premult[..., :3] = np.clip(rgba[..., :3] * a, 0, 255).astype(np.uint8)
    premult[..., 3] = np.clip(rgba[..., 3], 0, 255).astype(np.uint8)
    resized = Image.fromarray(premult, "RGBA").resize((nw, nh), resamp)
    r_arr = np.array(resized, dtype=np.float32)
    ra = r_arr[..., 3:4]
    valid = ra[..., 0] > 2
    out = np.zeros_like(r_arr, dtype=np.uint8)
    rgb = np.zeros_like(r_arr[..., :3])
    rgb[valid] = np.clip(r_arr[..., :3][valid] * 255.0 / ra[valid], 0, 255)
    out[..., :3] = rgb.astype(np.uint8)
    out[..., 3] = np.where(valid, r_arr[..., 3], 0).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def _make_wilted_rgba(rgba: np.ndarray) -> np.ndarray:
    out = rgba.copy().astype(np.float32)
    mask = out[..., 3] > 0
    out[mask, 0] *= 0.98
    out[mask, 1] *= 0.82
    out[mask, 2] *= 0.56
    return np.clip(out, 0, 255).astype(np.uint8)


class CatSpriteSet:
    """Scaled sprite frames for a single (breed, outfit) at current scale."""

    def __init__(self, breed: str, christmas_outfit: bool, scale: float):
        self.breed = breed
        self.christmas_outfit = christmas_outfit
        self.scale = scale
        self.actions: dict[str, list[Bitmap]] = {}
        self.flipped: dict[str, list[Bitmap]] = {}
        self.wall_w = 0
        self.wall_paw_r = 0
        self.wall_top_paw_drop = 0
        self.wall_near_pad = 0
        self.leap_near_pad = 0
        self.ledge_near_pad = 0
        self.ledge_w = 0
        self._load()

    def _load_raw_action(self, act: str) -> tuple[list[Image.Image], float]:
        outfit = "xmas" if self.christmas_outfit else "normal"
        d = asset_path("cats", self.breed, outfit, act)
        extra_mul = 1.0
        if not os.path.isdir(d):
            d = asset_path("base_cat", act)
            extra_mul = 0.65
        imgs = []
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.lower().endswith(".png"):
                    imgs.append(Image.open(os.path.join(d, fn)).convert("RGBA"))
        if not imgs:
            imgs.append(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
        return imgs, extra_mul

    def _load(self):
        raw_map: dict[str, tuple[list[Image.Image], float]] = {}
        for act in ACTION_DEFS:
            if act == "land":
                continue
            raw_map[act] = self._load_raw_action(act)

        # land reuses drop[1], climb[0], idle[0]
        drop_r, drop_m = raw_map["drop"]
        climb_r, _ = raw_map["climb"]
        idle_r, _ = raw_map["idle"]
        raw_map["land"] = ([
            drop_r[min(1, len(drop_r) - 1)],
            climb_r[0],
            idle_r[0],
        ], drop_m)

        for act, (imgs, extra_mul) in raw_map.items():
            need = ACTION_DEFS[act]["frames"]
            bmps = []
            s = self.scale * extra_mul
            for i in range(need):
                im = imgs[min(i, len(imgs) - 1)]
                sim = _resize_pil(im, s)
                bmps.append(Bitmap(np.array(sim)))
            self.actions[act] = bmps

        for act in ("crawl", "wall", "leap", "ledge", "hiss", "stretch", "groom", "play", "yawn", "loaf", "knead", "scratch", "birdwatch", "roll", "harvest", "fertilize", "splash", "fish"):
            self.flipped[act] = [b.flip_h() for b in self.actions[act]]

        self.ledge_w = max((b.w for b in self.actions["ledge"]), default=0)
        self._measure_wall_metrics()

    def _measure_wall_metrics(self):
        wall_bmps = self.actions.get("wall", [])
        self.wall_w = max((b.w for b in wall_bmps), default=0)
        drops = []
        for b in wall_bmps:
            if b.w <= 0:
                continue
            ys, xs = np.where(b.alpha > 8)
            if len(xs):
                self.wall_paw_r = max(self.wall_paw_r, int(xs.max()) + 1)
            x0 = b.w - max(6, b.w // 8)
            top_y = b.h
            for x in range(x0, b.w):
                col = b.rgba[:, x, :]
                dark = (col[:, 3] > 8) & (col[:, 0] <= 96) & (col[:, 1] <= 96) & (col[:, 2] <= 96)
                run = 0
                for y in range(b.h):
                    run = run + 1 if dark[y] else 0
                    if run >= 8:
                        top_y = min(top_y, y - 7)
                        break
            drops.append(b.h - top_y)
        if drops:
            drops.sort()
            self.wall_top_paw_drop = drops[len(drops) // 2]

        def near_pad(v: list[Bitmap], idx: int) -> int:
            if not v:
                return 0
            b = v[idx]
            _, xs = np.where(b.alpha > 8)
            if len(xs) == 0:
                return 0
            return b.w - 1 - int(xs.max())

        self.wall_near_pad = near_pad(wall_bmps, 0)
        self.leap_near_pad = near_pad(self.actions.get("leap", []), -1)
        self.ledge_near_pad = near_pad(self.actions.get("ledge", []), 0)

    def frame(self, act: str, idx: int, flip: bool = False) -> Bitmap:
        lst = self.flipped.get(act) if flip else self.actions.get(act)
        if not lst:
            lst = self.actions[act]
        return lst[max(0, min(idx, len(lst) - 1))]


class PlantAndDecorAssets:
    """Scaled plant sprites (8 species x 3 stages), Christmas tree, and comic bubbles."""

    def __init__(self):
        self.raw_plants: list[Image.Image] = []
        self.scaled_plants: list[tuple[np.ndarray, np.ndarray]] = []  # (healthy_rgba, wilted_rgba)
        self.raw_tree: list[Image.Image] = []
        self.scaled_tree: list[np.ndarray] = []
        self.raw_bubbles: dict[str, Image.Image] = {}
        self.scaled_bubbles: dict[str, Bitmap] = {}
        self._load_raw()

    def _load_raw(self):
        for i in range(1, NUM_SPECIES * 3 + 1):
            p = asset_path("plants", f"p{i}.png")
            if os.path.isfile(p):
                self.raw_plants.append(Image.open(p).convert("RGBA"))
            else:
                self.raw_plants.append(Image.new("RGBA", (8, 8), (0, 0, 0, 0)))

        for i in range(1, 5):
            p = asset_path("christmas", f"tree_f{i:02d}.png")
            if os.path.isfile(p):
                self.raw_tree.append(Image.open(p).convert("RGBA"))

        for kind in ("hiss1", "hiss2", "shock"):
            p = asset_path("christmas", f"bubble_{kind}.png")
            if os.path.isfile(p):
                self.raw_bubbles[kind] = Image.open(p).convert("RGBA")

    def rebuild(self, plant_scale: float, cat_scale: float, dpi: int) -> int:
        stage_boost = (1.45, 1.15, 1.00)
        wheat_boost = (1.50, 1.30, 1.35)
        tree_boost = (1.85, 2.20, 2.68)
        self.scaled_plants.clear()
        tallest = 0
        for i, im in enumerate(self.raw_plants):
            sp = i // 3
            st = i % 3
            if sp == 8:
                boost = wheat_boost[st]
            elif sp in (9, 10, 11):
                boost = tree_boost[st]
            else:
                boost = stage_boost[st]
            s = plant_scale * boost
            sim = _resize_pil(im, s)
            arr = np.array(sim, dtype=np.uint8)
            wilted = _make_wilted_rgba(arr)
            self.scaled_plants.append((arr, wilted))
            tallest = max(tallest, arr.shape[0])

        self.scaled_tree.clear()
        tree_scale = plant_scale * 2.15
        for im in self.raw_tree:
            sim = _resize_pil(im, tree_scale)
            arr = np.array(sim, dtype=np.uint8)
            self.scaled_tree.append(arr)
            tallest = max(tallest, arr.shape[0])

        self.scaled_bubbles.clear()
        b_scale = cat_scale * 0.92
        for kind, im in self.raw_bubbles.items():
            sim = _resize_pil(im, b_scale)
            self.scaled_bubbles[kind] = Bitmap(np.array(sim, dtype=np.uint8))

        dp = dpi / 96.0
        # Leave generous sky space above sill for snow & Christmas tree
        return max(int(92 * dp), tallest + int(22 * dp))
