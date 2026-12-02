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
}

HAT_SPEC = 200.0
PLANT_SPEC = 200.0
NUM_SPECIES = 8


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
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    resamp = Image.Resampling.LANCZOS if scale < 0.8 else Image.Resampling.BILINEAR
    return im.resize((nw, nh), resamp)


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

    def _load_raw_action(self, act: str) -> list[Image.Image]:
        outfit = "xmas" if self.christmas_outfit else "normal"
        d = asset_path("cats", self.breed, outfit, act)
        if not os.path.isdir(d):
            d = asset_path("base_cat", act)
        imgs = []
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.lower().endswith(".png"):
                    imgs.append(Image.open(os.path.join(d, fn)).convert("RGBA"))
        if not imgs:
            imgs.append(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
        return imgs

    def _load(self):
        raw_map: dict[str, list[Image.Image]] = {}
        for act in ACTION_DEFS:
            if act == "land":
                continue
            raw_map[act] = self._load_raw_action(act)

        # land reuses drop[1], climb[0], idle[0]
        drop_r = raw_map["drop"]
        climb_r = raw_map["climb"]
        idle_r = raw_map["idle"]
        raw_map["land"] = [
            drop_r[min(1, len(drop_r) - 1)],
            climb_r[0],
            idle_r[0],
        ]

        for act, imgs in raw_map.items():
            need = ACTION_DEFS[act]["frames"]
            bmps = []
            for i in range(need):
                im = imgs[min(i, len(imgs) - 1)]
                sim = _resize_pil(im, self.scale)
                bmps.append(Bitmap(np.array(sim)))
            self.actions[act] = bmps

        for act in ("crawl", "wall", "leap", "ledge", "hiss"):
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
        self.scaled_plants.clear()
        tallest = 0
        for i, im in enumerate(self.raw_plants):
            s = plant_scale * stage_boost[i % 3]
            sim = _resize_pil(im, s)
            arr = np.array(sim, dtype=np.uint8)
            wilted = _make_wilted_rgba(arr)
            self.scaled_plants.append((arr, wilted))
            tallest = max(tallest, arr.shape[0])

        self.scaled_tree.clear()
        tree_scale = plant_scale * 1.48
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
