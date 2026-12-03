"""Asset loading, scaling, premultiplied BGRA conversion, and memory-efficient caching."""
import gc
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
    "fertilize":{"frames": 6,  "frame_ms": 210, "anchor": 0, "loop": False},
    "splash": {"frames": 6,  "frame_ms": 125, "anchor": 0, "loop": False},
    "fish":   {"frames": 6,  "frame_ms": 185, "anchor": 0, "loop": False},
}

HAT_SPEC = 130.0  # matches compact 0.65x packed sprites in assets/cats
PLANT_SPEC = 200.0
NUM_SPECIES = 12
_FLIPPABLE_ACTS = frozenset({
    "crawl", "wall", "leap", "ledge", "hiss", "stretch", "groom", "play",
    "yawn", "loaf", "knead", "scratch", "birdwatch", "roll", "harvest",
    "fertilize", "splash", "fish",
})


def rgba_to_premul_bgra(rgba: np.ndarray) -> np.ndarray:
    """Convert straight RGBA uint8 image into contiguous premultiplied BGRA uint8."""
    arr = np.asarray(rgba, dtype=np.uint8)
    a = arr[..., 3].astype(np.uint16)
    bgra = np.empty_like(arr)
    bgra[..., 0] = (arr[..., 2].astype(np.uint16) * a // 255).astype(np.uint8)
    bgra[..., 1] = (arr[..., 1].astype(np.uint16) * a // 255).astype(np.uint8)
    bgra[..., 2] = (arr[..., 0].astype(np.uint16) * a // 255).astype(np.uint8)
    bgra[..., 3] = arr[..., 3]
    return np.ascontiguousarray(bgra, dtype=np.uint8)


class Bitmap:
    """Compact single-buffer premultiplied BGRA bitmap with zero-copy alpha view."""

    __slots__ = ("w", "h", "bgra", "alpha")

    def __init__(self, rgba: np.ndarray | None = None, *, bgra: np.ndarray | None = None):
        if bgra is not None:
            self.bgra = np.ascontiguousarray(bgra, dtype=np.uint8)
        elif rgba is not None:
            self.bgra = rgba_to_premul_bgra(rgba)
        else:
            self.bgra = np.zeros((1, 1, 4), dtype=np.uint8)
        self.h, self.w = self.bgra.shape[:2]
        self.alpha = self.bgra[..., 3]

    def flip_h(self) -> "Bitmap":
        return Bitmap(bgra=self.bgra[:, ::-1, :].copy())


def _resize_pil_to_premul_bgra(im: Image.Image, scale: float) -> np.ndarray:
    """Premultiplied-alpha resampling returning compact premultiplied BGRA directly."""
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    resamp = Image.Resampling.LANCZOS if scale < 0.8 else Image.Resampling.BILINEAR
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    rgba = np.asarray(im, dtype=np.uint8)
    a16 = rgba[..., 3].astype(np.uint16)
    premult = np.empty_like(rgba)
    premult[..., 0] = (rgba[..., 0].astype(np.uint16) * a16 // 255).astype(np.uint8)
    premult[..., 1] = (rgba[..., 1].astype(np.uint16) * a16 // 255).astype(np.uint8)
    premult[..., 2] = (rgba[..., 2].astype(np.uint16) * a16 // 255).astype(np.uint8)
    premult[..., 3] = rgba[..., 3]
    resized = Image.fromarray(premult, "RGBA").resize((nw, nh), resamp)
    r_arr = np.asarray(resized, dtype=np.uint8)
    ra = r_arr[..., 3]
    # Enforce premultiplied invariant cleanly and swizzle RGBA -> BGRA in one copy
    bgra = np.empty_like(r_arr)
    bgra[..., 0] = np.minimum(r_arr[..., 2], ra)
    bgra[..., 1] = np.minimum(r_arr[..., 1], ra)
    bgra[..., 2] = np.minimum(r_arr[..., 0], ra)
    bgra[..., 3] = ra
    bgra[ra <= 2] = 0
    return bgra


def _make_wilted_bgra(bgra: np.ndarray) -> np.ndarray:
    out = bgra.copy()
    # Channel order is BGRA: warm yellowish-brown wilt while preserving premul bounds
    out[..., 0] = (out[..., 0].astype(np.uint16) * 143 // 255).astype(np.uint8)
    out[..., 1] = (out[..., 1].astype(np.uint16) * 209 // 255).astype(np.uint8)
    out[..., 2] = (out[..., 2].astype(np.uint16) * 250 // 255).astype(np.uint8)
    return out


class CatSpriteSet:
    """Scaled sprite frames for a single (breed, outfit) at current scale."""

    def __init__(self, breed: str, christmas_outfit: bool, scale: float):
        self.breed = breed
        self.christmas_outfit = christmas_outfit
        self.scale = scale
        self.actions: dict[str, list[Bitmap]] = {}
        self.flipped: dict[str, list[Bitmap | None]] = {}
        self.wall_w = 0
        self.wall_paw_r = 0
        self.wall_top_paw_drop = 0
        self.wall_near_pad = 0
        self.leap_near_pad = 0
        self.ledge_near_pad = 0
        self.ledge_w = 0
        self._load()

    def _action_paths(self, act: str) -> tuple[list[str], float]:
        outfit = "xmas" if self.christmas_outfit else "normal"
        d = asset_path("cats", self.breed, outfit, act)
        extra_mul = 1.0
        if not os.path.isdir(d):
            d = asset_path("base_cat", act)
            extra_mul = 0.65
        paths = []
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.lower().endswith(".png"):
                    paths.append(os.path.join(d, fn))
        return paths, extra_mul

    @staticmethod
    def _scale_path(path: str | None, scale: float) -> Bitmap:
        if not path or not os.path.isfile(path):
            return Bitmap(bgra=np.zeros((max(1, int(round(16 * scale))), max(1, int(round(16 * scale))), 4), dtype=np.uint8))
        with Image.open(path) as im:
            bgra = _resize_pil_to_premul_bgra(im, scale)
        return Bitmap(bgra=bgra)

    def _load(self):
        drop_paths: list[str] = []
        drop_mul = 1.0
        climb_path0: str | None = None
        idle_path0: str | None = None

        for act, adef in ACTION_DEFS.items():
            if act == "land":
                continue
            paths, extra_mul = self._action_paths(act)
            if act == "drop":
                drop_paths, drop_mul = paths, extra_mul
            elif act == "climb" and paths:
                climb_path0 = paths[0]
            elif act == "idle" and paths:
                idle_path0 = paths[0]

            need = adef["frames"]
            s = self.scale * extra_mul
            bmps: list[Bitmap] = []
            # Cache distinct scaled frames within an action if frames repeat paths
            cache_idx: dict[int, Bitmap] = {}
            for i in range(need):
                pi = min(i, len(paths) - 1) if paths else -1
                if pi in cache_idx:
                    bmps.append(cache_idx[pi])
                else:
                    b = self._scale_path(paths[pi] if pi >= 0 else None, s)
                    cache_idx[pi] = b
                    bmps.append(b)
            self.actions[act] = bmps

        # land reuses drop[1], climb[0], idle[0] already loaded & scaled!
        drop_bmps = self.actions.get("drop") or [Bitmap()]
        climb_bmps = self.actions.get("climb") or [Bitmap()]
        idle_bmps = self.actions.get("idle") or [Bitmap()]
        if abs(drop_mul - 1.0) < 1e-3:
            self.actions["land"] = [
                drop_bmps[min(1, len(drop_bmps) - 1)],
                climb_bmps[0],
                idle_bmps[0],
            ]
        else:
            s_land = self.scale * drop_mul
            self.actions["land"] = [
                drop_bmps[min(1, len(drop_bmps) - 1)],
                self._scale_path(climb_path0, s_land),
                self._scale_path(idle_path0, s_land),
            ]

        self.ledge_w = max((b.w for b in self.actions["ledge"]), default=0)
        self._measure_wall_metrics()
        gc.collect()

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
                col = b.bgra[:, x, :]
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
        lst = self.actions[act]
        fi = max(0, min(idx, len(lst) - 1))
        if not flip or act not in _FLIPPABLE_ACTS:
            return lst[fi]
        fl_lst = self.flipped.get(act)
        if fl_lst is None:
            fl_lst = [None] * len(lst)
            self.flipped[act] = fl_lst
        bmp = fl_lst[fi]
        if bmp is None:
            bmp = lst[fi].flip_h()
            fl_lst[fi] = bmp
        return bmp


class PlantAndDecorAssets:
    """Scaled plant sprites (12 species x 3 stages), Christmas tree, and comic bubbles in premultiplied BGRA."""

    def __init__(self):
        self.plant_paths: list[str | None] = []
        self.scaled_plants: list[tuple[np.ndarray, np.ndarray]] = []  # (healthy_premul_bgra, wilted_premul_bgra)
        self.tree_paths: list[str] = []
        self.scaled_tree: list[np.ndarray] = []  # premultiplied BGRA
        self.bubble_paths: dict[str, str] = {}
        self.scaled_bubbles: dict[str, Bitmap] = {}
        self._index_paths()

    def _index_paths(self):
        self.plant_paths = [
            (asset_path("plants", f"p{i}.png") if os.path.isfile(asset_path("plants", f"p{i}.png")) else None)
            for i in range(1, NUM_SPECIES * 3 + 1)
        ]
        self.tree_paths = [
            asset_path("christmas", f"tree_f{i:02d}.png")
            for i in range(1, 5)
            if os.path.isfile(asset_path("christmas", f"tree_f{i:02d}.png"))
        ]
        self.bubble_paths = {
            kind: asset_path("christmas", f"bubble_{kind}.png")
            for kind in ("hiss1", "hiss2", "shock")
            if os.path.isfile(asset_path("christmas", f"bubble_{kind}.png"))
        }

    def rebuild(self, plant_scale: float, cat_scale: float, dpi: int) -> int:
        stage_boost = (1.45, 1.15, 1.00)
        wheat_boost = (1.50, 1.30, 1.35)
        tree_boost = (1.85, 2.20, 2.68)
        self.scaled_plants.clear()
        tallest = 0
        for i, ppath in enumerate(self.plant_paths):
            sp = i // 3
            st = i % 3
            if sp == 8:
                boost = wheat_boost[st]
            elif sp in (9, 10, 11):
                boost = tree_boost[st]
            else:
                boost = stage_boost[st]
            s = plant_scale * boost
            if ppath:
                with Image.open(ppath) as im:
                    arr = _resize_pil_to_premul_bgra(im, s)
            else:
                arr = np.zeros((8, 8, 4), dtype=np.uint8)
            wilted = _make_wilted_bgra(arr)
            self.scaled_plants.append((arr, wilted))
            tallest = max(tallest, arr.shape[0])

        self.scaled_tree.clear()
        tree_scale = plant_scale * 2.15
        for tpath in self.tree_paths:
            with Image.open(tpath) as im:
                arr = _resize_pil_to_premul_bgra(im, tree_scale)
            self.scaled_tree.append(arr)
            tallest = max(tallest, arr.shape[0])

        self.scaled_bubbles.clear()
        b_scale = cat_scale * 0.92
        for kind, bpath in self.bubble_paths.items():
            with Image.open(bpath) as im:
                arr = _resize_pil_to_premul_bgra(im, b_scale)
            self.scaled_bubbles[kind] = Bitmap(bgra=arr)

        dp = dpi / 96.0
        gc.collect()
        return max(int(92 * dp), tallest + int(22 * dp))
