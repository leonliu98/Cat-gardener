"""Window sill garden: 8 plant species, snow-dusted moss, Christmas tree,
falling cartoon snowflakes, and watering droplet splashes.
"""
import math
import random
import numpy as np
from dataclasses import dataclass, field
from PIL import Image, ImageDraw

from .assets import NUM_SPECIES, PlantAndDecorAssets, rgba_to_premul_bgra
from .environment import tint_bgra_inplace
from .win32_api import get_process_exe_name


FRUIT_SPECIES = (8, 9, 10, 11)  # Wheat, Apple Tree, Orange Tree, Cherry Tree
FRUIT_DROP_COLORS = {
    8: ((246, 198, 70), (234, 176, 48)),   # Golden wheat grains
    9: ((226, 56, 56), (242, 82, 74)),     # Red apples
    10: ((246, 146, 42), (255, 174, 58)),  # Orange tangerines
    11: ((214, 38, 66), (236, 62, 86)),    # Ruby cherries
}


@dataclass
class HarvestDrop:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    color: tuple[int, int, int]
    life: float
    max_life: float
    floor_y: float
    bounces: int = 0
    is_grain: bool = False


@dataclass
class PlantInst:
    sp: int = 0
    stage: int = 0
    u: float = 0.5
    y_jit: float = 0.0
    water: float = 1.0
    grow: float = 0.0
    pop: float = 0.0
    wet: float = 0.0
    fert: float = 0.0
    harvested_at: int = 0


@dataclass
class PondFish:
    u: float
    depth: float
    dir: int
    speed: float
    kind: int  # 0 coral goldfish, 1 azure killifish, 2 sunny lemon, 3 scarlet tancho koi
    phase: float
    scared: float = 0.0
    caught: float = 0.0
    face: float = 1.0
    vx: float = 0.0
    target_depth: float = 0.5
    tail_phase: float = 0.0
    pause_t: float = 0.0


@dataclass
class PondRipple:
    x: float
    y: float
    r: float
    max_r: float
    life: float
    max_life: float


@dataclass
class Garden:
    hwnd: int
    species: int
    width_dip: int = 0
    plants: list[PlantInst] = field(default_factory=list)
    fishes: list[PondFish] = field(default_factory=list)
    ripples: list[PondRipple] = field(default_factory=list)
    last_seen: int = 0
    grace_until: int = 0
    fresh_start: bool = False


@dataclass
class WaterBit:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    ty: float
    kind: int  # 0 water droplet, 1 water splash, 2 fertilizer granule, 3 nutrient sparkle


@dataclass
class SnowFlake:
    x: float
    y: float
    vy: float
    vx_amp: float
    phase: float
    radius: int
    settled: float = 0.0


@dataclass
class RainDrop:
    x: float
    y: float
    vx: float
    vy: float
    length: float
    splash_y: float


@dataclass
class Firefly:
    x: float
    y: float
    vx: float
    vy: float
    phase: float
    radius: float


def species_for_window(hwnd: int, christmas_mode: bool) -> int:
    nm = get_process_exe_name(hwnd)
    sp = -1
    if "wechat" in nm or "weixin" in nm or "qq" in nm:
        sp = 0  # 薄荷
    elif "chrome" in nm or "msedge" in nm or "firefox" in nm or "brave" in nm or "opera" in nm or "360se" in nm:
        sp = 1  # 雏菊
    elif nm == "explorer.exe":
        sp = 2  # 多肉
    elif "code" in nm or "pycharm" in nm or "idea" in nm or "devenv" in nm or "sublime" in nm or "notepad" in nm:
        sp = 7  # 仙人掌
    elif "music" in nm or "spotify" in nm:
        sp = 5  # 向日葵
    elif "word" in nm or "wps" in nm or "excel" in nm or "powerpnt" in nm or "notion" in nm:
        sp = 6  # 郁金香
    elif nm:
        hs = 5381
        for ch in nm:
            hs = (hs * 33 + ord(ch)) & 0xFFFFFFFF
        pool = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] if christmas_mode else [0, 1, 2, 5, 6, 7, 8, 9, 10, 11]
        sp = pool[hs % len(pool)]
    if sp < 0:
        sp = 9 if christmas_mode else 8
    return sp


def plant_count(w_dip: int, density: int) -> int:
    if w_dip < 400:
        n = 2
    elif w_dip < 1000:
        n = 4
    elif w_dip < 1600:
        n = 6
    else:
        n = 8
    if density == 0:
        n = max(1, n - 2)
    elif density == 2:
        n = min(10, n + 2)
    return n


class GardenManager:
    def __init__(self, assets: PlantAndDecorAssets):
        self.assets = assets
        self.gardens: dict[int, Garden] = {}
        self.sway_t = 0.0
        self.snow_t = 0.0
        self.tree_t = 0.0
        self.bits: list[WaterBit] = []
        self.bit_acc = 0.0
        self.splash_plant = -1
        self.fert_acc = 0.0
        self.fert_burst_plant = -1
        self.pond_splash_x = -1.0
        self.harvest_drops: list[HarvestDrop] = []
        self.harvest_acc = 0.0
        self.harvest_burst_plant = -1
        self.flakes: list[SnowFlake] = []
        self.rain_drops: list[RainDrop] = []
        self.fireflies: list[Firefly] = []
        self.weather_t = 0.0
        self.last_w = 0

        # Current layout geometry (physical px)
        self.g_x0 = 0
        self.g_strip_w = 0
        self.left_pad = 0
        self.band_w = 0
        self.garden_h = 92
        self._mound_cache_key = None
        self._mound_base = None
        self._mound_heights = None
        self._tufts_cache_key = None
        self._tufts = []
        # Dynamic 1D flattened grass trail + spring ripple along sill (1 sample per 3px)
        self._ripple_disp = np.zeros(1, dtype=np.float32)
        self._ripple_vel = np.zeros(1, dtype=np.float32)
        self._crush_trail = np.zeros(1, dtype=np.float32)
        self._crush_dir = np.zeros(1, dtype=np.float32)
        self._prev_cat_lx = None
        self._pond_wake_x = -1.0
        self._pond_wake_strength = 0.0
        self._pond_step_acc = 0.0
        self._pond_prev_cat_lx = None

        # Reusable render buffers & sprite/geometry caches (reduce CPU + RAM churn)
        self._strip_buf: np.ndarray | None = None
        self._pond_geom_key = None
        self._pond_xs: np.ndarray | None = None
        self._pond_edge: np.ndarray | None = None
        self._pond_ys: np.ndarray | None = None
        self._lily_cache_key = None
        self._lily_stamps: list[tuple[float, np.ndarray]] = []
        self._snow_stamps: dict[int, np.ndarray] = {}
        self._bit_stamps: dict[int, np.ndarray] = {}
        self._ff_stamp: np.ndarray | None = None
        self._ff_stamp_dp = 0.0
        self._grass_vec = None
        self._grass_xs_all: np.ndarray | None = None
        self._grass_bins_x: np.ndarray | None = None

    def ensure_garden(self, hwnd: int, now: int, christmas_mode: bool, is_window_fn) -> Garden:
        stale = [k for k, g in self.gardens.items() if not is_window_fn(k) or now - g.last_seen > 3600000]
        for k in stale:
            del self.gardens[k]
        g = self.gardens.get(hwnd)
        if g:
            g.last_seen = now
            return g
        g = Garden(hwnd=hwnd, species=species_for_window(hwnd, christmas_mode), last_seen=now)
        self.gardens[hwnd] = g
        return g

    def layout_garden(self, g: Garden, w_dip: int, density: int, christmas_mode: bool):
        n = plant_count(w_dip, density)
        old_n = len(g.plants)
        first = g.width_dip == 0
        while len(g.plants) < n:
            g.plants.append(PlantInst())
        if len(g.plants) > n:
            g.plants = g.plants[:n]

        start_stages = (2, 1, 0, 1, 2, 0)
        for i, p in enumerate(g.plants):
            base = (i + 1.0) / (n + 1.0)
            jit = (random.random() - 0.5) * 0.05
            p.u = max(0.04, min(0.96, base + jit))
            p.y_jit = float(random.randint(0, 2))
            if first or i >= old_n:
                p.stage = 0 if g.fresh_start else start_stages[i % 6]
                p.water = (0.16 + 0.02 * i) if g.fresh_start else 1.0
                p.grow = random.uniform(0.0, 0.30 if g.fresh_start else 0.45)
                p.pop = 0.75
                if i == 0:
                    p.sp = g.species
                elif i == 1 and g.species not in FRUIT_SPECIES:
                    # Guarantee wheat or fruit tree presence on multi-crop sills!
                    p.sp = random.choice(FRUIT_SPECIES)
                    p.stage = random.choice((1, 2, 2))
                elif christmas_mode and random.random() < 0.28:
                    # Festive Poinsettia (3) & Holly (4) mixed in!
                    p.sp = random.choice((3, 4))
                elif random.random() < 0.36:
                    p.sp = random.choice(FRUIT_SPECIES)
                elif random.random() < 0.45:
                    p.sp = g.species
                else:
                    pool = list(range(NUM_SPECIES)) if christmas_mode else [0, 1, 2, 5, 6, 7, 8, 9, 10, 11]
                    p.sp = random.choice(pool)
        g.width_dip = w_dip
        g.fresh_start = False

    def reset_garden(self, hwnd: int, now: int, christmas_mode: bool, is_window_fn):
        if not hwnd or not is_window_fn(hwnd):
            return
        g = self.ensure_garden(hwnd, now, christmas_mode, is_window_fn)
        g.plants.clear()
        g.width_dip = 0
        g.fresh_start = True
        g.species = species_for_window(hwnd, christmas_mode)
        g.last_seen = now
        g.grace_until = now + 90000

    def advance(self, g: Garden, dt: float, now: int):
        water_life = 150.0
        grow_time = 95.0
        soak = now < g.grace_until
        for p in g.plants:
            if not soak and p.water > 0.0:
                p.water = max(0.0, p.water - dt / water_life)
            if p.fert > 0.0:
                p.fert = max(0.0, p.fert - dt)
            if p.water > 0.30 and p.stage < 2:
                rate_mul = 3.0 if p.fert > 0.0 else 1.0
                p.grow += (dt * rate_mul) / grow_time
                if p.grow >= 1.0:
                    p.grow = 0.0
                    p.stage += 1
                    p.pop = 1.0
            if p.pop > 0.0:
                p.pop = max(0.0, p.pop - dt / 0.4)
            if p.wet > 0.0:
                p.wet = max(0.0, p.wet - dt / 2.4)

    def thirstiest_plant(self, g: Garden) -> int:
        best = -1
        low = 0.30
        for i, p in enumerate(g.plants):
            if p.water < low:
                low = p.water
                best = i
        return best

    def ripe_fruit_plant(self, g: Garden, now: int) -> int:
        """Return index of a mature wheat or fruit tree ready for cat harvest (faster when fertilized)."""
        cands = []
        for i, p in enumerate(g.plants):
            cd = 9000 if p.fert > 0.0 else 18000
            if p.stage == 2 and p.sp in FRUIT_SPECIES and p.water >= 0.15 and (now - p.harvested_at) > cd:
                cands.append(i)
        return random.choice(cands) if cands else -1

    def fertilizable_plant(self, g: Garden) -> int:
        """Return index of an unfertilized hydrated plant (prefers growing sprouts or fruit trees)."""
        cands = [i for i, p in enumerate(g.plants) if p.fert <= 1.0 and p.water >= 0.25 and (p.stage < 2 or p.sp in FRUIT_SPECIES)]
        if not cands:
            cands = [i for i, p in enumerate(g.plants) if p.fert <= 1.0 and p.water >= 0.25]
        return random.choice(cands) if cands else -1

    def spawn_fert_sparkles(self, x: float, y: float, n: int):
        for _ in range(n):
            life = 0.55 + random.uniform(0.0, 0.35)
            self.bits.append(WaterBit(
                x=x + random.uniform(-10.0, 10.0),
                y=y - random.uniform(0.0, 14.0),
                vx=random.uniform(-14.0, 14.0),
                vy=-(18.0 + random.uniform(0.0, 26.0)),
                life=life, max_life=life, ty=y, kind=3,
            ))

    def spawn_harvest(self, g: Garden | None, idx: int, H: int, bottom_inset: int, dp: float, n: int = 4):
        if not g or idx < 0 or idx >= len(g.plants):
            return
        p = g.plants[idx]
        p_idx = p.sp * 3 + p.stage
        ph = self.assets.scaled_plants[p_idx][0].shape[0] if p_idx < len(self.assets.scaled_plants) else int(30 * dp)
        cx = self.left_pad + p.u * self.band_w
        top_y = float((H - bottom_inset) - ph * 0.72)
        floor_y = float(H - bottom_inset - max(2, int(2 * dp)))
        cols = FRUIT_DROP_COLORS.get(p.sp, ((244, 196, 68), (226, 62, 62)))
        is_grain = (p.sp == 8)
        for _ in range(n):
            life = 1.45 + random.uniform(0.0, 0.45)
            self.harvest_drops.append(HarvestDrop(
                x=cx + random.uniform(-10.0, 10.0) * dp,
                y=top_y + random.uniform(-6.0, 6.0) * dp,
                vx=random.uniform(-34.0, 34.0) * dp,
                vy=-random.uniform(35.0, 82.0) * dp,
                radius=max(2.2, (3.2 if not is_grain else 2.5) * dp),
                color=random.choice(cols),
                life=life,
                max_life=life,
                floor_y=floor_y,
                bounces=0,
                is_grain=is_grain,
            ))

    def plant_world_x(self, g: Garden | None, idx: int, fallback_x: float) -> float:
        if not g or idx < 0 or idx >= len(g.plants):
            return fallback_x
        return float(self.g_x0 + self.left_pad + g.plants[idx].u * self.band_w)

    def fish_world_x(self, g: Garden | None, idx: int, fallback_x: float) -> float:
        if not g or idx < 0 or idx >= len(g.fishes):
            return fallback_x
        return float(self.g_x0 + self.left_pad + g.fishes[idx].u * self.band_w)

    def catchable_fish(self, g: Garden) -> int:
        cands = [i for i, f in enumerate(g.fishes) if f.caught <= 0.0 and f.scared <= 0.2]
        if not cands:
            cands = [i for i, f in enumerate(g.fishes) if f.caught <= 0.0]
        return random.choice(cands) if cands else -1

    def ensure_pond_fish(self, g: Garden, w_dip: int):
        target_n = max(4, min(9, w_dip // 130 + 2))
        eff_dip = max(320.0, float(w_dip))
        while len(g.fishes) < target_n:
            d = 1 if random.random() < 0.5 else -1
            dep = random.uniform(0.24, 0.78)
            spd = random.uniform(0.020, 0.044)
            base_dp_s = 8.5 + max(0.0, min(1.0, (spd - 0.020) / 0.024)) * 5.0
            g.fishes.append(PondFish(
                u=random.uniform(0.09, 0.91),
                depth=dep,
                dir=d,
                speed=spd,
                kind=random.randint(0, 3),
                phase=random.uniform(0.0, 6.28),
                face=float(d),
                vx=(d * base_dp_s) / eff_dip,
                target_depth=dep,
                tail_phase=random.uniform(0.0, 6.28),
            ))
        if len(g.fishes) > target_n:
            g.fishes = g.fishes[:target_n]

    def advance_pond(self, g: Garden, dt: float, W: int, H: int, dpi: int, lawn: float,
                     job: int, job_plant: int, cat_frame: int, cat_lx: float | None, cat_moving: bool):
        dt = min(0.045, max(0.001, dt))
        dp = dpi / 96.0
        bottom_inset = max(1, int(1 * dp))
        pond_h = max(int(18 * dp), int((24.0 + 10.0 * lawn) * dp))
        water_top = H - bottom_inset - pond_h
        eff_band = max(320.0 * dp, float(self.band_w))

        # Decay cat surface wake wave smoothly when standing still
        self._pond_wake_strength *= math.exp(-dt * 2.2)

        # Synchronize catch vanish & splash burst right on scoop frame (frame >= 1) while fish lifts in f02..f06!
        if job == 10 and cat_frame >= 1 and 0 <= job_plant < len(g.fishes):
            tf = g.fishes[job_plant]
            if tf.caught <= 0.0:
                tf.caught = 1.85
                sx = self.left_pad + tf.u * self.band_w
                sx_clamped = max(6.0, min(float(W - 6), sx))
                self._pond_wake_x = sx_clamped
                self._pond_wake_strength = 1.0
                self.spawn_splash(sx_clamped, water_top + 2.0 * dp, 10)
                g.ripples.append(PondRipple(sx_clamped, water_top + 5.0 * dp, 3.0 * dp, 28.0 * dp, 0.90, 0.90))
                for other in g.fishes:
                    if other is not tf and other.caught <= 0.0:
                        ox = self.left_pad + other.u * self.band_w
                        if abs(ox - sx) < 90.0 * dp:
                            other.dir = -1 if ox < sx else 1
                            other.scared = max(other.scared, 0.65)
                            other.pause_t = 0.0

        for f in g.fishes:
            if f.caught > 0.0:
                f.caught = max(0.0, f.caught - dt)
                if f.caught <= 0.0:
                    f.u = 0.07 if random.random() < 0.5 else 0.93
                    f.dir = 1 if f.u < 0.5 else -1
                    f.face = float(f.dir)
                    f.vx = (f.dir * 10.0 * dp) / eff_band
                    f.depth = random.uniform(0.26, 0.78)
                    f.target_depth = f.depth
                continue
            if f.scared > 0.0:
                f.scared = max(0.0, f.scared - dt)
                f.pause_t = 0.0
            elif f.pause_t > 0.0:
                f.pause_t = max(0.0, f.pause_t - dt)
            elif random.random() < dt * 0.42:
                if random.random() < 0.35:
                    f.pause_t = random.uniform(0.65, 1.45)
                if random.random() < 0.45:
                    f.target_depth = random.uniform(0.22, 0.80)

            # Width-independent serene dp/s koi velocity + gentle kick-and-glide + strict speed cap
            base_dp_s = 8.5 + max(0.0, min(1.0, (f.speed - 0.020) / 0.024)) * 5.0
            spd_mul = 1.32 if f.scared > 0.0 else 1.0
            glide = 1.0 if f.scared > 0.0 else (0.62 + 0.38 * max(0.0, math.sin(f.phase + self.sway_t * 2.0)))
            target_u_vx = 0.0 if f.pause_t > 0.0 else ((f.dir * base_dp_s * dp * spd_mul * glide) / eff_band)
            ease = min(1.0, dt * (5.0 if f.scared > 0.0 else 3.4))
            f.vx += (target_u_vx - f.vx) * ease
            max_u_vx = (17.5 * dp) / eff_band
            f.vx = max(-max_u_vx, min(max_u_vx, f.vx))

            turn_rate = 5.2 if f.scared > 0.0 else 3.0
            f.face = max(-1.0, min(1.0, f.face + (float(f.dir) - f.face) * min(1.0, dt * turn_rate)))
            f.u += f.vx * dt
            f.depth = max(0.20, min(0.84, f.depth + (f.target_depth - f.depth) * min(1.0, dt * 1.3) + math.sin(f.phase + self.sway_t * 1.7) * 0.020 * dt))

            if f.u <= 0.09 and f.dir < 0:
                f.dir = 1
                f.target_depth = random.uniform(0.25, 0.78)
            elif f.u >= 0.91 and f.dir > 0:
                f.dir = -1
                f.target_depth = random.uniform(0.25, 0.78)
            if f.u < 0.045:
                f.u = 0.045
                f.vx = abs(f.vx) * 0.5
                f.dir = 1
            elif f.u > 0.955:
                f.u = 0.955
                f.vx = -abs(f.vx) * 0.5
                f.dir = -1

            active_band = max(40.0 * dp, float(self.band_w)) if self.band_w > 0 else eff_band
            px_vx_dp = abs(f.vx) * active_band / max(0.5, dp)
            f.tail_phase += dt * (3.6 + px_vx_dp * 0.14 + (1.8 if f.scared > 0.0 else 0.0))

        # Walking wake ripples + splash mist & dynamic surface waves when cat moves through pond
        if cat_lx is not None and 0.0 < cat_lx < W:
            prev_x = self._pond_prev_cat_lx
            step_d = abs(cat_lx - prev_x) if prev_x is not None else 0.0
            self._pond_prev_cat_lx = cat_lx

            if job == 12 and cat_frame in (1, 3):
                self._pond_wake_x = cat_lx
                self._pond_wake_strength = 1.0
                if random.random() < dt * 14.0:
                    rx = max(6.0, min(float(W - 6), cat_lx + random.uniform(-14.0, 14.0) * dp))
                    ry = water_top + random.uniform(3.0, 10.0) * dp
                    g.ripples.append(PondRipple(rx, ry, 2.5 * dp, random.uniform(16.0, 26.0) * dp, 0.85, 0.85))
                    self.spawn_splash(rx, water_top + 2.0 * dp, 3)
            elif job == 10 and cat_frame == 1:
                self._pond_wake_x = cat_lx
                self._pond_wake_strength = 1.0
                if random.random() < dt * 10.0:
                    rx = max(6.0, min(float(W - 6), cat_lx + random.uniform(-12.0, 12.0) * dp))
                    ry = water_top + random.uniform(3.0, 9.0) * dp
                    g.ripples.append(PondRipple(rx, ry, 2.0 * dp, random.uniform(14.0, 22.0) * dp, 0.78, 0.78))
            elif cat_moving or step_d > 0.4 * dp:
                self._pond_wake_x = cat_lx
                self._pond_wake_strength = max(self._pond_wake_strength, min(1.0, 0.35 + step_d / max(1.0, 8.0 * dp)))
                self._pond_step_acc += max(step_d, 18.0 * dp * dt if cat_moving else 0.0)
                if self._pond_step_acc >= 13.0 * dp:
                    self._pond_step_acc = 0.0
                    rx = max(6.0, min(float(W - 6), cat_lx + random.uniform(-5.0, 5.0) * dp))
                    ry = water_top + random.uniform(3.5, 8.0) * dp
                    g.ripples.append(PondRipple(rx, ry, 2.2 * dp, random.uniform(17.0, 24.0) * dp, 0.90, 0.90))
                    # Subtle tiny wading water droplets on brisk steps
                    for _ in range(2):
                        life = 0.24 + random.uniform(0.0, 0.10)
                        self.bits.append(WaterBit(
                            x=rx + random.uniform(-6.0, 6.0) * dp,
                            y=water_top + 2.0 * dp,
                            vx=random.uniform(-22.0, 22.0) * dp,
                            vy=-(16.0 + random.uniform(0.0, 22.0)) * dp,
                            life=life, max_life=life, ty=water_top + 4.0 * dp, kind=1,
                        ))
        else:
            self._pond_prev_cat_lx = None

        if self.pond_splash_x >= 0.0:
            sx = max(4.0, min(float(W - 4), self.pond_splash_x))
            self._pond_wake_x = sx
            self._pond_wake_strength = 1.0
            self.spawn_splash(sx, water_top + 2.0 * dp, 10)
            g.ripples.append(PondRipple(sx, water_top + 5.0 * dp, 3.0 * dp, 26.0 * dp, 0.92, 0.92))
            self.pond_splash_x = -1.0

        # Occasional relaxed surfacing bubble ripple
        if g.fishes and random.random() < dt * 1.8:
            rf = random.choice(g.fishes)
            if rf.caught <= 0.0:
                fx = self.left_pad + rf.u * self.band_w
                fy = water_top + rf.depth * (pond_h - 4.0 * dp)
                g.ripples.append(PondRipple(fx, fy, 1.5 * dp, 11.0 * dp, 0.72, 0.72))

        alive_r = []
        for rp in g.ripples:
            rp.life -= dt
            if rp.life > 0.0:
                t_r = 1.0 - rp.life / rp.max_life
                rp.r = rp.max_r * (0.2 + 0.8 * t_r)
                alive_r.append(rp)
        g.ripples = alive_r[-32:]

    def _get_lily_stamps(self, dpi: int, dp: float) -> list[tuple[float, np.ndarray]]:
        key = dpi
        if self._lily_cache_key == key and self._lily_stamps:
            return self._lily_stamps
        stamps = []
        for u_pad, has_bloom in ((0.16, False), (0.48, True), (0.81, False)):
            pw, ph = max(24, int(round(30 * dp))), max(16, int(round(20 * dp)))
            st = Image.new("RGBA", (pw * 2, ph * 2), (0, 0, 0, 0))
            sd = ImageDraw.Draw(st)
            pcx, pcy = pw, ph + 3 * dp
            rx, ry = 10.5 * dp * 2, 4.0 * dp * 2
            sd.pieslice([pcx - rx, pcy - ry, pcx + rx, pcy + ry], start=18, end=342, fill=(92, 178, 86, 250), outline=(56, 108, 52, 245), width=max(2, int(round(1.4 * dp * 2))))
            for ang_v in (0.7, 2.1, 3.8, 5.1):
                sd.line([pcx, pcy, pcx + math.cos(ang_v) * rx * 0.72, pcy + math.sin(ang_v) * ry * 0.72], fill=(128, 206, 108, 170), width=max(1, int(round(dp * 1.6))))
            if has_bloom:
                bx, by = pcx, pcy - 2.6 * dp * 2
                for dx_p, col_p in (
                    (-3.2 * dp * 2, (244, 146, 186, 252)),
                    (3.2 * dp * 2, (244, 146, 186, 252)),
                    (0.0, (254, 190, 214, 255)),
                ):
                    sd.ellipse([bx + dx_p - 3.6 * dp * 2, by - 4.0 * dp * 2, bx + dx_p + 3.6 * dp * 2, by + 2.5 * dp * 2], fill=col_p, outline=(146, 76, 108, 220), width=max(1, int(round(dp * 1.8))))
                sd.ellipse([bx - 1.5 * dp * 2, by - 2.2 * dp * 2, bx + 1.5 * dp * 2, by + 0.5 * dp * 2], fill=(252, 218, 92, 255))
            st_sm = st.resize((pw, ph), Image.Resampling.LANCZOS)
            stamps.append((u_pad, rgba_to_premul_bgra(np.asarray(st_sm))))
        self._lily_cache_key = key
        self._lily_stamps = stamps
        return stamps

    @staticmethod
    def _draw_aa_ripple_ring(buf: np.ndarray, W: int, H: int, cx: float, cy: float,
                             rx: float, ry: float, thickness: float, alpha_max: int):
        x0 = max(0, int(math.floor(cx - rx - 2.0)))
        x1 = min(W, int(math.ceil(cx + rx + 2.0)))
        y0 = max(0, int(math.floor(cy - ry - 2.0)))
        y1 = min(H, int(math.ceil(cy + ry + 2.0)))
        if x1 <= x0 or y1 <= y0 or rx < 1.0 or ry < 0.8:
            return
        xs = (np.arange(x0, x1, dtype=np.float32) - cx)[None, :] / rx
        ys = (np.arange(y0, y1, dtype=np.float32) - cy)[:, None] / ry
        r_norm = np.sqrt(xs * xs + ys * ys)
        ring_half = max(0.10, thickness / max(1.0, ry * 2.0))
        dist = np.abs(r_norm - 1.0)
        cov = np.clip(1.0 - dist / (ring_half * 1.45), 0.0, 1.0)
        a_u8 = np.rint(cov * alpha_max).astype(np.uint16)
        mask = a_u8 > 8
        if not np.any(mask):
            return
        roi = buf[y0:y1, x0:x1]
        inv = 255 - a_u8
        roi[..., 0] = np.minimum(255, (roi[..., 0].astype(np.uint16) * inv // 255) + (255 * a_u8 // 255)).astype(np.uint8)
        roi[..., 1] = np.minimum(255, (roi[..., 1].astype(np.uint16) * inv // 255) + (253 * a_u8 // 255)).astype(np.uint8)
        roi[..., 2] = np.minimum(255, (roi[..., 2].astype(np.uint16) * inv // 255) + (240 * a_u8 // 255)).astype(np.uint8)
        roi[..., 3] = np.minimum(255, np.maximum(roi[..., 3].astype(np.uint16), (roi[..., 3].astype(np.uint16) * inv // 255) + a_u8)).astype(np.uint8)

    def _draw_pond(self, buf: np.ndarray, g: Garden, W: int, H: int, dpi: int, lawn: float, snow: bool, time_phase: str = "noon"):
        buf.fill(0)
        dp = dpi / 96.0
        bottom_inset = max(1, int(1 * dp))
        pond_h = max(int(18 * dp), int((24.0 + 10.0 * lawn) * dp))
        y_bot = H - bottom_inset
        y_top = max(2, y_bot - pond_h)
        y0_slice = max(0, int(y_top - int(7 * dp)))

        geom_key = (W, H, dpi, y0_slice)
        if self._pond_geom_key != geom_key or self._pond_xs is None:
            xs = np.arange(W, dtype=np.float32)
            edge_w = max(8.0, 22.0 * dp)
            edge = np.clip(np.minimum(xs / edge_w, (W - 1 - xs) / edge_w), 0.0, 1.0)
            ys = np.arange(y0_slice, H, dtype=np.float32)[:, None]
            self._pond_geom_key = geom_key
            self._pond_xs = xs
            self._pond_edge = edge
            self._pond_ys = ys
        xs = self._pond_xs
        edge = self._pond_edge
        ys = self._pond_ys

        if len(ys) > 0:
            wave_y = y_top + np.sin(xs * 0.045 + self.sway_t * 2.2) * (1.1 * dp) + np.cos(xs * 0.09 - self.sway_t * 1.5) * (0.5 * dp)
            if self._pond_wake_strength > 0.02 and 0.0 <= self._pond_wake_x <= W:
                dx_w = xs - float(self._pond_wake_x)
                sigma_w = max(12.0, 34.0 * dp)
                wake_bump = (2.6 * dp * self._pond_wake_strength) * np.exp(-(dx_w * dx_w) / (2.0 * sigma_w * sigma_w)) * np.cos(dx_w / max(2.0, 5.5 * dp) - self.sway_t * 10.5)
                wave_y = wave_y + wake_bump

            w_row = wave_y[None, :]
            in_water = ys >= w_row
            depth_k = np.clip((ys - w_row) / max(1.0, float(pond_h)), 0.0, 1.0)

            if snow:
                wr = 116.0 - 38.0 * depth_k
                wg = 192.0 - 52.0 * depth_k
                wb = 232.0 - 32.0 * depth_k
            elif time_phase == "dusk":
                wr = 138.0 - 66.0 * depth_k
                wg = 178.0 - 52.0 * depth_k
                wb = 212.0 - 38.0 * depth_k
            elif time_phase == "dawn":
                wr = 112.0 - 44.0 * depth_k
                wg = 202.0 - 54.0 * depth_k
                wb = 226.0 - 36.0 * depth_k
            elif time_phase == "night":
                wr = 76.0 - 32.0 * depth_k
                wg = 152.0 - 46.0 * depth_k
                wb = 218.0 - 38.0 * depth_k
            else:
                wr = 98.0 - 44.0 * depth_k
                wg = 204.0 - 56.0 * depth_k
                wb = 218.0 - 42.0 * depth_k

            crest = in_water & (ys < w_row + 2.0 * dp)
            if time_phase == "dusk":
                cr, cg, cb = 248.0, 224.0, 186.0
            elif time_phase == "dawn":
                cr, cg, cb = 246.0, 232.0, 236.0
            elif time_phase == "night":
                cr, cg, cb = 216.0, 236.0, 255.0
            else:
                cr, cg, cb = 218.0, 249.0, 255.0
            wr = np.where(crest, cr, wr)
            wg = np.where(crest, cg, wg)
            wb = np.where(crest, cb, wb)

            alpha_w = np.where(in_water, np.where(crest, 236.0, 214.0) * edge[None, :], 0.0)
            a_f = alpha_w * (1.0 / 255.0)
            sub_b = buf[y0_slice:H]
            sub_b[..., 0] = (wb * a_f).astype(np.uint8)
            sub_b[..., 1] = (wg * a_f).astype(np.uint8)
            sub_b[..., 2] = (wr * a_f).astype(np.uint8)
            sub_b[..., 3] = alpha_w.astype(np.uint8)

        if H - y0_slice <= 4 or W <= 16:
            return

        # 1) Direct anti-aliased surface wake ripples (zero full-width overlay buffer)
        r_thick = max(1.0, 1.3 * dp)
        for rp in g.ripples:
            a = int(215 * min(1.0, rp.life / max(0.01, rp.max_life)))
            if a <= 12:
                continue
            rx = max(2.0, rp.r)
            ry = max(1.0, rp.r * 0.34)
            self._draw_aa_ripple_ring(buf, W, H, rp.x, rp.y, rx, ry, r_thick, a)
            if rx > 6.0 * dp:
                self._draw_aa_ripple_ring(buf, W, H, rp.x, rp.y, rx * 0.58, ry * 0.58, max(1.0, dp), int(a * 0.55))

        # 2) Procedural spine-wave fish stamps composited directly onto pond buffer
        fish_pal = (
            ((246, 114, 52), (252, 198, 78), (252, 176, 110)),   # Coral goldfish
            ((74, 174, 232), (176, 234, 255), (146, 216, 248)),  # Azure killifish
            ((248, 208, 68), (255, 244, 176), (255, 232, 134)),  # Lemon tetra
            ((248, 244, 238), (234, 66, 58), (252, 212, 206)),   # Scarlet Kohaku koi
        )
        spine_prof = (
            (0.60, 0.22),
            (0.42, 0.78),
            (0.16, 1.00),
            (-0.12, 0.88),
            (-0.40, 0.56),
            (-0.62, 0.26),
            (-0.76, 0.22),
        )
        sw, sh = max(28, int(round(32 * dp))), max(18, int(round(20 * dp)))
        ink = (36, 58, 88, 225)
        fin_ink = (48, 76, 108, 185)
        lw = max(2, int(round(1.0 * dp * 2)))
        scx, scy = float(sw), float(sh)

        for f in g.fishes:
            if f.caught > 0.0:
                continue
            cx = self.left_pad + f.u * self.band_w
            if cx < 10 * dp or cx > W - 10 * dp:
                continue
            cy = y_top + 4.0 * dp + f.depth * max(4.0, (pond_h - 8.0 * dp))
            c_body, c_fin, c_hi = fish_pal[f.kind % len(fish_pal)]
            proj = max(-1.0, min(1.0, f.face))
            abs_p = abs(proj)
            body_l = 12.5 * dp * proj
            body_h = 3.2 * dp
            amp = (2.3 if f.scared > 0.0 else 1.55) * dp

            st = Image.new("RGBA", (sw * 2, sh * 2), (0, 0, 0, 0))
            sd = ImageDraw.Draw(st)

            spine_pts = []
            for idx_s, (s_pos, r_w) in enumerate(spine_prof):
                k_s = idx_s / float(len(spine_prof) - 1)
                x_loc = scx + s_pos * body_l * 2.0
                y_wave = amp * 2.0 * (k_s ** 1.45) * math.sin(f.tail_phase - 3.3 * k_s)
                spine_pts.append((x_loc, scy + y_wave, r_w * body_h * 2.0))

            upper = [(x_s, y_s - r_s) for x_s, y_s, r_s in spine_pts]
            lower = [(x_s, y_s + r_s) for x_s, y_s, r_s in spine_pts]
            body_poly = upper + list(reversed(lower))

            tx0, ty0, tr0 = spine_pts[-1]
            tail_w1 = amp * 2.0 * 1.10 * math.sin(f.tail_phase - 4.0)
            tail_w2 = amp * 2.0 * 1.32 * math.sin(f.tail_phase - 4.5)
            tail_len = 5.4 * dp * proj * 2.0
            tail_h = (4.0 * dp * 2.0) * (0.65 + 0.35 * abs_p)
            tail_poly = [
                (tx0, ty0 - tr0 * 0.9),
                (tx0 - tail_len * 0.55, scy + tail_w1 - tail_h * 0.65),
                (tx0 - tail_len, scy + tail_w2 - tail_h),
                (tx0 - tail_len * 0.65, scy + tail_w1),
                (tx0 - tail_len, scy + tail_w2 + tail_h),
                (tx0 - tail_len * 0.55, scy + tail_w1 + tail_h * 0.65),
                (tx0, ty0 + tr0 * 0.9),
            ]

            px_g, py_g, pr_g = spine_pts[2]
            fin_flutter = math.sin(f.tail_phase * 0.9 + 1.2) * 1.3 * dp
            pec_poly = [
                (px_g, py_g + pr_g * 0.45),
                (px_g - 3.8 * dp * proj * 2.0, py_g + pr_g + 2.6 * dp + fin_flutter),
                (px_g - 1.5 * dp * proj * 2.0, py_g + pr_g * 0.75),
            ]

            sd.polygon(tail_poly, fill=c_fin + (242,), outline=fin_ink, width=max(1, lw - 1))
            sd.polygon(pec_poly, fill=c_fin + (225,), outline=fin_ink, width=max(1, lw - 1))
            sd.polygon(body_poly, fill=c_body + (248,), outline=ink, width=lw)

            mx, my, _ = spine_pts[2]
            if f.kind == 3:
                rx_m = max(1.6, 3.2 * dp * abs_p * 2.0)
                ry_m = max(1.6, 2.0 * dp * 2.0)
                sd.ellipse([mx - rx_m, my - ry_m, mx + rx_m, my + ry_m * 0.6], fill=c_fin + (242,))
            elif abs_p > 0.25:
                sx_h, sy_h, sr_h = spine_pts[1]
                sd.line([sx_h, sy_h - sr_h * 0.45, spine_pts[3][0], spine_pts[3][1] - spine_pts[3][2] * 0.45], fill=c_hi + (215,), width=max(1, int(round(dp * 1.4))))

            if abs_p >= 0.22:
                hx, hy, hr = spine_pts[1]
                ex = hx + 1.1 * dp * proj
                ey = hy - hr * 0.25
                er = max(1.3, 0.80 * dp * 2.0)
                sd.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(22, 24, 30, 255))

            st_sm = st.resize((sw, sh), Image.Resampling.LANCZOS)
            fish_bgra = rgba_to_premul_bgra(np.asarray(st_sm))
            self._blit_premul_bgra(buf, fish_bgra, int(round(cx - sw * 0.5)), int(round(cy - sh * 0.5)))

        # 3) Pre-cached lily pads & lotus blossoms
        pad_cy = y_top + pond_h * 0.28
        for u_pad, pad_bgra in self._get_lily_stamps(dpi, dp):
            ph, pw = pad_bgra.shape[:2]
            cx = self.left_pad + u_pad * self.band_w + math.sin(self.sway_t * 1.3 + u_pad * 5.0) * 2.0 * dp
            self._blit_premul_bgra(buf, pad_bgra, int(round(cx - pw * 0.5)), int(round(pad_cy - ph * 0.5 - 1.5 * dp)))

    def spawn_splash(self, x: float, y: float, n: int):
        for _ in range(n):
            life = 0.34 + random.uniform(0, 0.12)
            self.bits.append(WaterBit(
                x=x + random.uniform(-2.4, 2.4),
                y=y - random.uniform(0, 2.5),
                vx=random.uniform(-35.0, 35.0),
                vy=-(35.0 + random.uniform(0, 55.0)),
                life=life, max_life=life, ty=y, kind=1,
            ))

    def update_bits(self, dt: float, H: int, bottom_inset: int, job: int, job_plant: int,
                    cat_frame: int, cat_x: float, spout_dx: int, spout_up: int, g: Garden | None):
        if job == 2 and job_plant >= 0 and 2 <= cat_frame <= 4:
            self.bit_acc += dt
            soil_y = H - bottom_inset + 1
            px = (self.left_pad + g.plants[job_plant].u * self.band_w) if (g and job_plant < len(g.plants)) else -1.0
            sx = (cat_x - self.g_x0) + spout_dx
            if px < 0:
                px = sx
            while self.bit_acc >= 0.019:
                self.bit_acc -= 0.019
                by = max(2.0, float(H - spout_up)) + random.uniform(-1, 1)
                fall = soil_y - by
                if fall > 4.0:
                    tf = (-90.0 + math.sqrt(8100.0 + 1800.0 * fall)) / 900.0
                    vx = ((px - sx) / tf if tf > 0.01 else 0.0) + random.uniform(-4.8, 4.8)
                    self.bits.append(WaterBit(
                        x=sx + random.uniform(-1.8, 1.8), y=by,
                        vx=vx, vy=90.0, life=3.0, max_life=3.0, ty=soil_y, kind=0,
                    ))
        elif job == 8 and job_plant >= 0 and 1 <= cat_frame <= 4:
            self.fert_acc += dt
            soil_y = H - bottom_inset + 1
            px = (self.left_pad + g.plants[job_plant].u * self.band_w) if (g and job_plant < len(g.plants)) else -1.0
            sx = (cat_x - self.g_x0) + spout_dx
            if px < 0:
                px = sx
            while self.fert_acc >= 0.028:
                self.fert_acc -= 0.028
                by = max(2.0, float(H - spout_up)) + random.uniform(-2, 2)
                fall = soil_y - by
                if fall > 4.0:
                    tf = (-70.0 + math.sqrt(4900.0 + 1400.0 * fall)) / 700.0
                    vx = ((px - sx) / tf if tf > 0.01 else 0.0) + random.uniform(-10.0, 10.0)
                    self.bits.append(WaterBit(
                        x=sx + random.uniform(-2.5, 2.5), y=by,
                        vx=vx, vy=70.0, life=3.0, max_life=3.0, ty=soil_y, kind=2,
                    ))
        else:
            self.fert_acc = 0.0

        if self.splash_plant >= 0:
            if g and self.splash_plant < len(g.plants):
                p = g.plants[self.splash_plant]
                idx = p.sp * 3 + p.stage
                ph = self.assets.scaled_plants[idx][0].shape[0] if idx < len(self.assets.scaled_plants) else 6
                top_y = (H - bottom_inset) - ph
                self.spawn_splash(self.left_pad + p.u * self.band_w, top_y, 7)
            self.splash_plant = -1

        if self.fert_burst_plant >= 0:
            if g and self.fert_burst_plant < len(g.plants):
                p = g.plants[self.fert_burst_plant]
                idx = p.sp * 3 + p.stage
                ph = self.assets.scaled_plants[idx][0].shape[0] if idx < len(self.assets.scaled_plants) else 8
                mid_y = (H - bottom_inset) - ph * 0.45
                self.spawn_fert_sparkles(self.left_pad + p.u * self.band_w, mid_y, 9)
            self.fert_burst_plant = -1

        # Ambient floating sparkles above actively fertilized crops
        if g:
            for p in g.plants:
                if p.fert > 0.0 and random.random() < dt * 3.2:
                    idx = p.sp * 3 + p.stage
                    ph = self.assets.scaled_plants[idx][0].shape[0] if idx < len(self.assets.scaled_plants) else 8
                    self.spawn_fert_sparkles(self.left_pad + p.u * self.band_w, (H - bottom_inset) - ph * 0.55, 1)

        alive = []
        for b in self.bits:
            if b.kind == 0:
                b.vy += 900.0 * dt
                b.x += b.vx * dt
                b.y += b.vy * dt
                if b.y >= b.ty:
                    self.spawn_splash(b.x, b.ty, 4)
                    continue
            elif b.kind == 2:
                b.vy += 700.0 * dt
                b.x += b.vx * dt
                b.y += b.vy * dt
                if b.y >= b.ty:
                    self.spawn_fert_sparkles(b.x, b.ty - 2.0, 2)
                    continue
            elif b.kind == 3:
                b.vx *= max(0.0, 1.0 - 1.5 * dt)
                b.vy -= 14.0 * dt
                b.x += b.vx * dt
                b.y += b.vy * dt
                b.life -= dt
                if b.life <= 0:
                    continue
            else:
                b.vy += 420.0 * dt
                b.x += b.vx * dt
                b.y += b.vy * dt
                b.life -= dt
                if b.life <= 0:
                    continue
            alive.append(b)
        self.bits = alive[-240:]

    def update_harvest_drops(self, dt: float, H: int, bottom_inset: int, dp: float,
                             job: int, job_plant: int, cat_frame: int, g: Garden | None):
        if job == 6 and job_plant >= 0 and cat_frame in (1, 2, 3, 4):
            self.harvest_acc += dt
            while self.harvest_acc >= 0.16:
                self.harvest_acc -= 0.16
                self.spawn_harvest(g, job_plant, H, bottom_inset, dp, n=2)
        else:
            self.harvest_acc = 0.0

        if self.harvest_burst_plant >= 0:
            bonus_n = 8 if (g and self.harvest_burst_plant < len(g.plants) and g.plants[self.harvest_burst_plant].fert > 0.0) else 6
            self.spawn_harvest(g, self.harvest_burst_plant, H, bottom_inset, dp, n=bonus_n)
            self.harvest_burst_plant = -1

        alive = []
        for d_item in self.harvest_drops:
            d_item.vy += 320.0 * dp * dt
            d_item.x += d_item.vx * dt
            d_item.y += d_item.vy * dt
            if d_item.y >= d_item.floor_y:
                d_item.y = d_item.floor_y
                if d_item.bounces < 2 and abs(d_item.vy) > 25.0 * dp:
                    d_item.vy = -abs(d_item.vy) * 0.42
                    d_item.vx *= 0.65
                    d_item.bounces += 1
                else:
                    d_item.vy = 0.0
                    d_item.vx *= 0.85
            d_item.life -= dt
            if d_item.life > 0:
                alive.append(d_item)
        self.harvest_drops = alive[-64:]

    def _draw_harvest_drops(self, buf: np.ndarray, W: int, H: int):
        for d_item in self.harvest_drops:
            a = int(255 * min(1.0, d_item.life / 0.45))
            if a <= 8:
                continue
            cx, cy = int(round(d_item.x)), int(round(d_item.y))
            r = max(2, int(round(d_item.radius)))
            rx = r + 1 if d_item.is_grain else r
            ry = max(2, r - 1) if d_item.is_grain else r
            cr, cg, cb = d_item.color
            for oy in range(-ry - 1, ry + 2):
                ty = cy + oy
                if ty < 0 or ty >= H:
                    continue
                for ox in range(-rx - 1, rx + 2):
                    tx = cx + ox
                    if tx < 0 or tx >= W:
                        continue
                    dist_in = (ox * ox) / max(1.0, rx * rx) + (oy * oy) / max(1.0, ry * ry)
                    dist_out = (ox * ox) / max(1.0, (rx + 1.0) ** 2) + (oy * oy) / max(1.0, (ry + 1.0) ** 2)
                    if dist_in <= 0.35 and ox < 0 and oy < 0:
                        # Crisp cartoon specular highlight dot
                        buf[ty, tx, 0] = min(255, int(235 * a / 255))
                        buf[ty, tx, 1] = min(255, int(248 * a / 255))
                        buf[ty, tx, 2] = min(255, int(255 * a / 255))
                        buf[ty, tx, 3] = max(buf[ty, tx, 3], a)
                    elif dist_in <= 1.0:
                        buf[ty, tx, 0] = int(cb * a / 255)
                        buf[ty, tx, 1] = int(cg * a / 255)
                        buf[ty, tx, 2] = int(cr * a / 255)
                        buf[ty, tx, 3] = max(buf[ty, tx, 3], a)
                    elif dist_out <= 1.0:
                        # Matching #4A2E1E outline rim
                        buf[ty, tx, 0] = int(30 * a / 255)
                        buf[ty, tx, 1] = int(46 * a / 255)
                        buf[ty, tx, 2] = int(74 * a / 255)
                        buf[ty, tx, 3] = max(buf[ty, tx, 3], a)

    def update_snow(self, dt: float, W: int, H: int, dpi: int, enabled: bool):
        if not enabled:
            self.flakes.clear()
            return
        self.snow_t += dt
        dp = dpi / 96.0
        target_n = max(14, min(48, int(W / (26 * dp))))
        if abs(W - self.last_w) > 100:
            self.flakes.clear()
            self.last_w = W

        while len(self.flakes) < target_n:
            self.flakes.append(SnowFlake(
                x=random.uniform(8 * dp, max(16 * dp, W - 8 * dp)),
                y=random.uniform(0, max(10, H - 8)),
                vy=random.uniform(16.0, 32.0) * dp,
                vx_amp=random.uniform(6.0, 14.0) * dp,
                phase=random.uniform(0, 6.28),
                radius=random.choice((2, 2, 3, 3, 4)),
            ))
        if len(self.flakes) > target_n:
            self.flakes = self.flakes[:target_n]

        floor_y = H - int(5 * dp)
        for f in self.flakes:
            if f.settled > 0:
                f.settled -= dt
                if f.settled <= 0:
                    f.y = random.uniform(-4, 6)
                    f.x = random.uniform(8 * dp, max(16 * dp, W - 8 * dp))
                continue
            f.y += f.vy * dt
            f.x += math.sin(self.snow_t * 1.9 + f.phase) * f.vx_amp * dt
            if f.y >= floor_y:
                f.y = floor_y
                f.settled = random.uniform(0.35, 0.9)

    def _build_mounds_and_tufts(self, W: int, H: int, dpi: int, lawn: float, snow: bool):
        """Original delicate jagged mossy grass strip + dense fine blades that bend/flatten under the cat."""
        key = (W, H, dpi, round(lawn, 2), snow)
        if self._mound_cache_key == key and self._mound_base is not None:
            return

        dp = dpi / 96.0
        xs = np.arange(W, dtype=np.float32)
        fade = max(10, int(38 * dp))
        edge = np.ones(W, dtype=np.float32)
        if fade > 0:
            edge[:fade] = np.minimum(edge[:fade], xs[:fade] / fade)
            edge[-fade:] = np.minimum(edge[-fade:], (W - 1 - xs[-fade:]) / fade)

        # Tall natural mossy sill strip + jagged teeth + taller dense fine blades (NOT solid hills)
        wave = 1.6 * np.sin(xs * (0.048 / dp)) + 1.2 * np.sin(xs * (0.017 / dp) + 1.3)
        h_hash = ((xs.astype(np.uint32) * 2654435761) >> 16) % 5
        base_h = (5.5 + 9.0 * lawn) * dp + wave * dp + (h_hash / 5.0 - 0.3) * 2.2 * dp

        tsp = max(1.5 * dp, (2.4 - 1.1 * lawn) * dp)
        nt = int(W / tsp) + 2
        hgt = base_h.copy()
        for i in range(nt):
            s = ((i * 2246822519 + 0x7788) ^ ((i * 2246822519) >> 15)) & 0xFFFFFFFF
            if ((s >> 21) & 7) == 0:
                continue
            c = i * tsp + (((s & 0xFF) / 255.0) - 0.5) * tsp * 0.6
            th = (3.4 + 6.8 * lawn) * dp * (0.22 + 1.05 * (((s >> 8) & 0xFF) / 255.0))
            hw = (0.60 + 0.42 * (((s >> 16) & 0xFF) / 255.0)) * dp
            xa = max(0, int(math.floor(c - hw - 0.6)))
            xb = min(W - 1, int(math.ceil(c + hw + 0.6)))
            if xb >= xa:
                d = np.abs(xs[xa:xb + 1] - c) / hw
                m = d < 1.0
                hgt[xa:xb + 1][m] += th * (1.0 - d[m]) ** 2

        canvas = np.zeros((H, W, 4), dtype=np.uint8)
        top_ys = np.clip(H - np.round(hgt).astype(np.int32), 0, H - 1)
        ys = np.arange(H, dtype=np.int32)[:, None]
        mask = ys >= top_ys[None, :]
        span = np.maximum(1, (H - 1 - top_ys))[None, :]
        k = np.clip((ys - top_ys[None, :]) / span, 0.0, 1.0)

        if snow:
            r = np.where(k < 0.36, 245 - (245 - 110) * (k / 0.36) * 0.25, 96 - 48 * ((k - 0.36) / 0.64))
            g = np.where(k < 0.36, 248 - (248 - 152) * (k / 0.36) * 0.25, 144 - 66 * ((k - 0.36) / 0.64))
            b = np.where(k < 0.36, 252 - (252 - 110) * (k / 0.36) * 0.25, 92 - 46 * ((k - 0.36) / 0.64))
            snow_cap = k < 0.24
            r = np.where(snow_cap, 248.0, r)
            g = np.where(snow_cap, 250.0, g)
            b = np.where(snow_cap, 252.0, b)
        else:
            q1 = np.clip(k / 0.35, 0.0, 1.0)
            q2 = np.clip((k - 0.35) / 0.65, 0.0, 1.0)
            r = np.where(k < 0.35, 126 + (86 - 126) * q1, 86 + (44 - 86) * q2)
            g = np.where(k < 0.35, 178 + (138 - 178) * q1, 138 + (74 - 138) * q2)
            b = np.where(k < 0.35, 88 + (62 - 88) * q1, 62 + (40 - 62) * q2)

        r[-1, :] *= 0.55
        g[-1, :] *= 0.60
        b[-1, :] *= 0.55

        alpha = np.where(mask, (255.0 * edge[None, :]).astype(np.uint8), 0)
        a_f = alpha.astype(np.float32) / 255.0
        canvas[..., 0] = np.clip(b * a_f, 0, 255).astype(np.uint8)
        canvas[..., 1] = np.clip(g * a_f, 0, 255).astype(np.uint8)
        canvas[..., 2] = np.clip(r * a_f, 0, 255).astype(np.uint8)
        canvas[..., 3] = alpha

        # Taller dense fine grass blades that bend flat into a lasting trail when stepped on
        tufts = []
        sp = max(2.8, (4.3 - 1.4 * lawn) * dp)
        nb = int(W / sp) + 2
        for i in range(nb):
            s = ((i * 3266489917 + 0x5A5A) ^ ((i * 3266489917) >> 15)) & 0xFFFFFFFF
            if ((s >> 8) & 7) == 0:
                continue
            bx = i * sp + (((s & 0xFF) / 255.0) - 0.5) * sp * 0.60
            if bx < 2 or bx >= W - 2:
                continue
            ix = int(np.clip(bx, 0, W - 1))
            ed = float(edge[ix])
            if ed < 0.12:
                continue
            # Rich tall delicate grass heights: shorter lush under-blades + taller outer tips
            r_h = ((s >> 16) & 0xFF) / 255.0
            bh = (8.0 + 21.0 * lawn) * dp * (0.42 + 0.92 * r_h)
            lean = ((((s >> 24) & 0xFF) / 255.0) - 0.5) * (3.2 + 4.4 * lawn) * dp
            if snow and ((s >> 4) & 3) == 0:
                col = (242, 247, 252)
            elif ((s >> 12) & 3) == 0:
                col = (104, 162, 74)
            else:
                col = (132, 190, 92)
            tufts.append((bx, float(top_ys[ix]) + 1.5 * dp, bh, lean, 1, col, ed, float(i)))

        self._mound_cache_key = key
        self._mound_base = canvas
        self._mound_heights = top_ys
        self._tufts = tufts

        # Precompute vectorized grass arrays for <1ms frame rendering
        n_t = len(tufts)
        if n_t > 0:
            bx_a = np.array([t[0] for t in tufts], dtype=np.float32)
            by_a = np.array([t[1] for t in tufts], dtype=np.float32)
            bh_a = np.array([t[2] for t in tufts], dtype=np.float32)
            ln_a = np.array([t[3] for t in tufts], dtype=np.float32)
            col_a = np.array([t[5] for t in tufts], dtype=np.float32)  # (N, 3) BGR! Wait tuples in tufts were (cr, cg, cb) R,G,B or B,G,R?
            ed_a = np.array([t[6] for t in tufts], dtype=np.float32)
            ph_a = np.array([t[7] for t in tufts], dtype=np.float32)
            n_bins = max(16, (W + 2) // 3)
            bin_a = np.clip((bx_a // 3.0).astype(np.int32), 0, n_bins - 1)

            steps_k = max(18, min(30, int(round((10.0 + 20.0 * lawn) * dp * 1.15))))
            t_vec = np.linspace(0.0, 1.0, steps_k, dtype=np.float32)
            glow = (0.55 + 0.45 * t_vec)[None, :]  # (1, K)
            a255 = np.rint(255.0 * ed_a).astype(np.int32)
            a_col = np.broadcast_to(a255[:, None], (n_t, steps_k))
            # Match original channel formula cleanly: tuples in tufts are (cr, cg, cb) = RGB -> BGRA buf[0]=B, buf[1]=G, buf[2]=R
            b_u = (np.clip(col_a[:, 2:3] * glow + 12.0, 0, 255).astype(np.int32) * a255[:, None] // 255).astype(np.uint8)
            g_u = (np.clip(col_a[:, 1:2] * glow + 18.0, 0, 255).astype(np.int32) * a255[:, None] // 255).astype(np.uint8)
            r_u = (np.clip(col_a[:, 0:1] * glow + 16.0, 0, 255).astype(np.int32) * a255[:, None] // 255).astype(np.uint8)
            bgra_lut = np.stack([b_u, g_u, r_u, a_col.astype(np.uint8)], axis=-1)

            self._grass_vec = (
                bx_a, by_a, bh_a, ln_a, ph_a, bin_a,
                t_vec[None, :], (t_vec ** 1.65)[None, :], (t_vec ** 1.18)[None, :],
                bgra_lut,
            )
        else:
            self._grass_vec = None
        self._grass_xs_all = np.arange(W, dtype=np.float32)
        self._grass_bins_x = np.clip((self._grass_xs_all // 3).astype(np.int32), 0, max(15, (W + 2) // 3 - 1))

    def _update_grass_ripples(self, dt: float, W: int, dpi: int, cat_lx: float | None, cat_moving: bool):
        """Simulate persistent crushed-grass trail under cat's footsteps that slowly springs back up."""
        dp = dpi / 96.0
        n_bins = max(16, (W + 2) // 3)
        if len(self._ripple_disp) != n_bins:
            self._ripple_disp = np.zeros(n_bins, dtype=np.float32)
            self._ripple_vel = np.zeros(n_bins, dtype=np.float32)
            self._crush_trail = np.zeros(n_bins, dtype=np.float32)
            self._crush_dir = np.zeros(n_bins, dtype=np.float32)
            self._prev_cat_lx = cat_lx

        # Slowly recover crushed grass blades upward (~1.9s time constant)
        recover = math.exp(-dt / 1.9)
        self._crush_trail *= recover
        self._crush_dir *= math.exp(-dt / 2.2)

        # Stamp flattened trail & push direction where cat steps or walks
        if cat_lx is not None and -20 * dp <= cat_lx <= W + 20 * dp:
            b_idx = int(cat_lx // 3)
            step_dx = 0.0 if self._prev_cat_lx is None else (cat_lx - self._prev_cat_lx)
            step_delta = abs(step_dx)
            self._prev_cat_lx = cat_lx

            rad_bins = max(3, int(round(22.0 * dp / 3.0)))
            i0, i1 = max(0, b_idx - rad_bins), min(n_bins - 1, b_idx + rad_bins)
            move_sign = 1.0 if step_dx > 0.2 else (-1.0 if step_dx < -0.2 else 0.0)
            for i in range(i0, i1 + 1):
                bx_center = i * 3.0 + 1.5
                dist = bx_center - cat_lx
                u = max(0.0, 1.0 - abs(dist) / (22.0 * dp))
                if u <= 0.0:
                    continue
                stamp = min(1.0, (u ** 1.15) * (1.05 if cat_moving else 0.88))
                if stamp > self._crush_trail[i]:
                    self._crush_trail[i] = stamp
                # Blades directly stepped on part outward & lean slightly forward/backward with paw stride
                part_dir = (1.0 if dist >= 0 else -1.0) * 0.65 + move_sign * 0.55
                self._crush_dir[i] = self._crush_dir[i] * 0.6 + part_dir * u * 0.55
                if cat_moving or step_delta > 0.6:
                    self._ripple_vel[i] += u * 16.0 * dp * min(2.0, 0.7 + step_delta * 0.22)
        else:
            self._prev_cat_lx = None

        # Subtle spring-damper ripple oscillation as grass releases
        k_spring = 42.0
        c_damp = 8.0
        acc = -k_spring * self._ripple_disp - c_damp * self._ripple_vel
        if n_bins > 2:
            lap = np.zeros_like(self._ripple_disp)
            lap[1:-1] = self._ripple_disp[:-2] - 2.0 * self._ripple_disp[1:-1] + self._ripple_disp[2:]
            acc += 18.0 * lap
        self._ripple_vel += acc * dt
        self._ripple_disp = np.clip(self._ripple_disp + self._ripple_vel * dt, -8.0 * dp, 10.0 * dp)

    def _draw_dynamic_grass(self, buf: np.ndarray, W: int, H: int, dpi: int,
                            lawn: float, snow: bool, dt: float,
                            cat_lx: float | None, cat_moving: bool):
        self._build_mounds_and_tufts(W, H, dpi, lawn, snow)
        self._update_grass_ripples(dt, W, dpi, cat_lx, cat_moving)
        buf[:] = self._mound_base
        dp = dpi / 96.0

        # Apply foot depression cleanly in vectorized column shift groups
        n_bins = len(self._crush_trail)
        rad_px = max(1, int(round(20 * dp)))
        xs_all = self._grass_xs_all
        bins_x = self._grass_bins_x if len(self._grass_bins_x) == W else np.clip((xs_all // 3).astype(np.int32), 0, n_bins - 1)
        crush_map = self._crush_trail[bins_x]
        if cat_lx is not None and -24 * dp <= cat_lx <= W + 24 * dp:
            d_paw = np.abs(xs_all - cat_lx) / max(1.0, float(rad_px))
            paw_crush = np.maximum(0.0, 1.0 - d_paw * d_paw) ** 1.35
            crush_map = np.maximum(crush_map, paw_crush)
        press_arr = np.rint(crush_map * (2.6 + 3.4 * lawn) * dp).astype(np.int32)
        if np.any(press_arr > 0):
            nz = np.flatnonzero(press_arr > 0)
            for sh in np.unique(press_arr[nz]):
                if 0 < sh < H - 1:
                    cols = nz[press_arr[nz] == sh]
                    buf[sh:, cols] = buf[:-sh, cols]
                    buf[:sh, cols] = 0

        if not self._grass_vec:
            return
        bx_a, by_a, bh_a, ln_a, ph_a, bin_a, t_vec, t_pow_norm, t_pow_flat, bgra_lut = self._grass_vec
        bin_idx = np.minimum(n_bins - 1, bin_a)
        rip = self._ripple_disp[bin_idx]
        trail_c = self._crush_trail[bin_idx]
        trail_d = self._crush_dir[bin_idx]

        breeze = 0.85 * dp * np.sin(self.sway_t * 2.0 + ph_a) * (1.0 - 0.7 * trail_c)
        if cat_lx is not None:
            part_rad = 26.0 * dp
            dist = bx_a - float(cat_lx)
            ad = np.abs(dist)
            in_rad = ad < part_rad
            u = np.where(in_rad, 1.0 - ad / part_rad, 0.0)
            inst_c = u * u
            sign = np.where(dist >= 0.0, 1.0, -1.0)
            inst_push = sign * (10.0 + 9.0 * lawn) * dp * (u * (1.15 - 0.25 * u))
        else:
            inst_c = np.zeros_like(bx_a)
            inst_push = np.zeros_like(bx_a)

        flat = np.minimum(1.0, np.maximum(inst_c, trail_c))
        crush = np.maximum(0.30, 1.0 - 0.66 * flat)
        trail_push = trail_d * (14.0 + 13.0 * lawn) * dp * trail_c
        total_push = np.where(np.abs(inst_push) >= np.abs(trail_push), inst_push, trail_push)

        rip_bend = np.where(ln_a >= 0.0, rip * 0.45, -rip * 0.45)
        eff_h = np.maximum(1.8, bh_a * crush - np.maximum(0.0, rip) * 0.28)
        eff_lean = ln_a * (1.0 - 0.4 * flat) + breeze + total_push + rip_bend

        t_pow = np.where((flat > 0.35)[:, None], t_pow_flat, t_pow_norm)
        px = np.rint(bx_a[:, None] + eff_lean[:, None] * t_pow).astype(np.int32)
        py = np.rint(by_a[:, None] - eff_h[:, None] * t_vec).astype(np.int32)

        valid = (py >= 1) & (py < H) & (px >= 0) & (px < W)
        py_v = py[valid]
        px_v = px[valid]
        col_v = bgra_lut[valid]
        buf[py_v, px_v, :3] = col_v[:, :3]
        buf[py_v, px_v, 3] = np.maximum(buf[py_v, px_v, 3], col_v[:, 3])

    def render_strip(self, g: Garden, W: int, H: int, dpi: int, lawn: float,
                     christmas_tree: bool, snow_enabled: bool, dt: float,
                     job: int, job_plant: int, cat_frame: int, cat_x: float,
                     spout_dx: int, spout_up: int,
                     cat_on_sill: bool = False, cat_moving: bool = False,
                     pond_mode: bool = False,
                     time_phase: str = "noon", weather: str = "auto",
                     fade_k: float = 1.0, as_array: bool = False) -> bytes | np.ndarray:
        self.sway_t += dt
        self.tree_t += dt
        self.weather_t += dt
        dp = dpi / 96.0
        bottom_inset = max(1, int(1 * dp))
        eff_weather = weather if weather in ("sunny", "rain", "snow") else ("snow" if snow_enabled else "sunny")
        snow_active = (eff_weather == "snow")
        rain_active = (eff_weather == "rain")

        # Natural rainfall gently hydrates garden crops
        if rain_active and not pond_mode:
            for p in g.plants:
                p.water = min(1.0, p.water + 0.016 * dt)

        # Reuse pre-allocated premultiplied BGRA buffer across frames
        if self._strip_buf is None or self._strip_buf.shape != (H, W, 4):
            self._strip_buf = np.empty((H, W, 4), dtype=np.uint8)
        buf = self._strip_buf
        cat_lx = (cat_x - self.g_x0) if cat_on_sill else None
        if pond_mode:
            w_dip = int(W * 96 / max(1, dpi))
            self.ensure_pond_fish(g, w_dip)
            self.advance_pond(g, dt, W, H, dpi, lawn, job, job_plant, cat_frame, cat_lx, cat_moving)
            self._draw_pond(buf, g, W, H, dpi, lawn, snow_active, time_phase=time_phase)
        else:
            self._draw_dynamic_grass(buf, W, H, dpi, lawn, snow_active, dt, cat_lx, cat_moving)

        # 1) Christmas Tree sitting on the right side of the sill (before buttons)
        if christmas_tree and self.assets.scaled_tree:
            tf = int(self.tree_t * 2.2) % len(self.assets.scaled_tree)
            tree_bgra = self.assets.scaled_tree[tf]
            th, tw = tree_bgra.shape[:2]
            tx = max(self.left_pad, W - int(116 * dp) - tw // 2 - int(18 * dp))
            ty = H - bottom_inset - th + int(2 * dp)
            self._blit_premul_bgra(buf, tree_bgra, tx, ty, shine=0.0)

        # 2) Plants / wheat / fruit trees (hidden in pond mode so pond stays clear for fishing!)
        if not pond_mode:
            bottom = H - bottom_inset
            for pi, p in enumerate(g.plants):
                idx = p.sp * 3 + p.stage
                if idx < 0 or idx >= len(self.assets.scaled_plants):
                    idx = 0
                healthy, wilted = self.assets.scaled_plants[idx]
                bm = wilted if p.water < 0.15 else healthy
                if bm.shape[0] <= 0 or bm.shape[1] <= 0:
                    continue
                if p.pop > 0.02:
                    s = 1.0 + 0.13 * p.pop
                    nw = max(1, int(round(bm.shape[1] * s)))
                    nh = max(1, int(round(bm.shape[0] * s)))
                    bm = np.array(Image.fromarray(bm).resize((nw, nh), Image.Resampling.BILINEAR), dtype=np.uint8)
                    bm[..., :3] = np.minimum(bm[..., :3], bm[..., 3:4])

                cx = self.left_pad + int(p.u * self.band_w)
                dx = cx - bm.shape[1] // 2
                dy = bottom - bm.shape[0] + int(p.y_jit)
                phase = p.u * 5.4 + p.sp * 2.3
                shaking = 1.0 if (job == 6 and job_plant == pi) else 0.0
                wet_boost = max(p.wet * 0.55, 0.14 if rain_active else 0.0)
                shine = max(wet_boost, (0.14 + 0.08 * math.sin(self.sway_t * 4.0 + phase)) if p.fert > 0.0 else 0.0)
                self._blit_plant_sway(buf, bm, dx, dy, phase, shine, dp, shake=shaking)

        # 2.5) Fast LUT atmospheric time-of-day & overcast grading (before luminous/weather overlays)
        tint_bgra_inplace(buf, time_phase, eff_weather)

        # 2.8) Evening fireflies (twinkle gently over plants & pond at night)
        self.update_fireflies(dt, W, H, dp, enabled=(time_phase == "night"))
        if time_phase == "night" and self.fireflies:
            self._draw_fireflies(buf, W, H, dp)

        # 3) Falling snow or rain particles
        self.update_snow(dt, W, H, dpi, snow_active)
        if snow_active and self.flakes:
            self._draw_snow(buf, W, H, dp)

        self.update_rain(dt, g, W, H, dpi, lawn, pond_mode, enabled=rain_active)
        if rain_active and self.rain_drops:
            self._draw_rain(buf, W, H, dp)

        # 4) Water droplets / splashes & falling harvested fruits/wheat
        self.update_bits(dt, H, bottom_inset, job, job_plant, cat_frame, cat_x, spout_dx, spout_up, g)
        if self.bits:
            self._draw_bits(buf, W, H)
        if not pond_mode:
            self.update_harvest_drops(dt, H, bottom_inset, dp, job, job_plant, cat_frame, g)
            if self.harvest_drops:
                self._draw_harvest_drops(buf, W, H)

        if fade_k < 0.999:
            k_i = max(0, min(255, int(round(fade_k * 255.0))))
            buf[:] = ((buf.astype(np.uint16) * k_i) // 255).astype(np.uint8)

        return buf if as_array else buf.tobytes()

    @staticmethod
    def _blit_premul_bgra(dst_bgra: np.ndarray, src_bgra: np.ndarray, dx: int, dy: int, shine: float = 0.0):
        H, W = dst_bgra.shape[:2]
        sh, sw = src_bgra.shape[:2]
        x0, y0 = max(0, dx), max(0, dy)
        x1, y1 = min(W, dx + sw), min(H, dy + sh)
        if x1 <= x0 or y1 <= y0:
            return
        sub = src_bgra[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
        a = sub[..., 3:4]
        if not np.any(a > 2):
            return
        roi = dst_bgra[y0:y1, x0:x1]
        inv = (255 - a).astype(np.uint16)
        if shine > 0.01:
            sh_i = min(255, int(round(shine * 255.0)))
            src = sub.astype(np.uint16)
            a16 = src[..., 3:4]
            # Highlight towards opaque white scaled cleanly by premultiplied alpha
            src[..., :3] = np.minimum(a16, src[..., :3] + ((a16 - src[..., :3]) * sh_i) // 255)
            roi[:] = ((roi.astype(np.uint16) * inv) // 255 + src).astype(np.uint8)
        else:
            roi[:] = ((roi.astype(np.uint16) * inv) // 255 + sub).astype(np.uint8)

    def has_active_fx(self) -> bool:
        return bool(
            self.bits or self.harvest_drops or self._pond_wake_strength > 0.03
            or np.any(self._crush_trail > 0.03)
            or np.any(np.abs(self._ripple_disp) > 0.08)
        )

    def _blit_plant_sway(self, dst_bgra: np.ndarray, src_bgra: np.ndarray, dx: int, dy: int,
                         phase: float, shine: float, dp: float, shake: float = 0.0):
        H, W = dst_bgra.shape[:2]
        bh, bw = src_bgra.shape[:2]
        sy0 = max(0, -dy)
        sy1 = min(bh, H - dy)
        if sy1 <= sy0 or bw <= 0:
            return
        vis_h = sy1 - sy0
        y_idx = np.arange(sy0, sy1, dtype=np.float32)
        k = (bh - 1 - y_idx) / float(bh - 1) if bh > 1 else np.zeros(vis_h, dtype=np.float32)
        gust = 3.2 + 1.7 * math.sin(self.sway_t * 0.75 + phase * 1.9)
        sway = (
            gust * dp * k * k * np.sin(self.sway_t * 2.2 + phase + k * 0.9)
            + 0.55 * dp * k * np.sin(self.sway_t * 6.1 + phase * 2.2 + y_idx * 0.35)
        )
        if shake > 0.0:
            sway = sway + shake * 4.2 * dp * k * np.sin(self.sway_t * 36.0 + y_idx * 0.12)
        offs = np.rint(sway).astype(np.int32)

        tx0 = max(0, dx + int(offs.min()))
        tx1 = min(W, dx + bw + int(offs.max()))
        if tx1 <= tx0:
            return
        box_w = tx1 - tx0
        cols = np.arange(tx0, tx1, dtype=np.int32)[None, :] - (dx + offs[:, None])
        valid = (cols >= 0) & (cols < bw)
        cols_c = np.minimum(bw - 1, np.maximum(0, cols))
        row_idx = np.arange(sy0, sy1, dtype=np.int32)[:, None]
        shifted = src_bgra[row_idx, cols_c]
        if not np.all(valid):
            shifted[~valid] = 0
        self._blit_premul_bgra(dst_bgra, shifted, tx0, dy + sy0, shine=shine)

    def _get_snow_stamp(self, r: int) -> np.ndarray:
        hit = self._snow_stamps.get(r)
        if hit is not None:
            return hit
        sz = (r + 1) * 2 + 1
        c = r + 1
        oy, ox = np.ogrid[:sz, :sz]
        d2 = (ox - c) ** 2 + (oy - c) ** 2
        st = np.zeros((sz, sz, 4), dtype=np.uint8)
        core = d2 <= r * r
        rim = (~core) & (d2 <= (r + 1) * (r + 1))
        st[core] = (252, 250, 255, 255)
        st[rim] = (225 // 2, 205 // 2, 185 // 2, 128)
        self._snow_stamps[r] = st
        return st

    def _draw_snow(self, buf: np.ndarray, W: int, H: int, dp: float):
        for f in self.flakes:
            alpha = 230 if f.settled <= 0 else int(230 * min(1.0, f.settled / 0.4))
            if alpha <= 5:
                continue
            cx, cy = int(round(f.x)), int(round(f.y))
            r = max(1, int(round(f.radius * dp * 0.75)))
            st = self._get_snow_stamp(r)
            if alpha >= 225:
                self._blit_premul_bgra(buf, st, cx - (r + 1), cy - (r + 1))
            else:
                st_f = ((st.astype(np.uint16) * alpha) // 255).astype(np.uint8)
                self._blit_premul_bgra(buf, st_f, cx - (r + 1), cy - (r + 1))

    def _get_bit_stamp(self, kind: int) -> tuple[np.ndarray, int, int]:
        hit = self._bit_stamps.get(kind)
        if hit is not None:
            return hit
        if kind == 2:
            rh, rv = 1, 2
            c_hi, c_lo = (78, 184, 232), (46, 104, 156)
        elif kind == 3:
            rh, rv = 2, 2
            c_hi, c_lo = (178, 248, 255), (118, 236, 168)
        elif kind == 0:
            rh, rv = 2, 4
            c_hi, c_lo = (255, 250, 236), (236, 196, 122)
        else:
            rh, rv = 1, 1
            c_hi, c_lo = (255, 250, 236), (236, 196, 122)
        st = np.zeros((rv * 2 + 1, rh * 2 + 1, 4), dtype=np.uint8)
        for oy in range(-rv, rv + 1):
            for ox in range(-rh, rh + 1):
                if kind == 3 and abs(ox) + abs(oy) > 2:
                    continue
                is_hi = (
                    (kind in (0, 1) and (ox * ox + oy * oy * 2 <= 3 or (kind == 0 and ox * ox * 2 + oy * oy <= 2)))
                    or (kind in (2, 3) and abs(ox) + abs(oy) <= 1)
                )
                b, g, r = c_hi if is_hi else c_lo
                st[oy + rv, ox + rh] = (b, g, r, 255)
        res = (st, rh, rv)
        self._bit_stamps[kind] = res
        return res

    def _draw_bits(self, buf: np.ndarray, W: int, H: int):
        for b in self.bits:
            a = 255 if b.kind in (0, 2) else int(235.0 * b.life / (b.max_life if b.max_life > 0 else 1.0))
            if a <= 0:
                continue
            cx, cy = int(round(b.x)), int(round(b.y))
            st, rh, rv = self._get_bit_stamp(b.kind)
            if a >= 254:
                self._blit_premul_bgra(buf, st, cx - rh, cy - rv)
            else:
                st_f = ((st.astype(np.uint16) * a) // 255).astype(np.uint8)
                self._blit_premul_bgra(buf, st_f, cx - rh, cy - rv)

    def update_fireflies(self, dt: float, W: int, H: int, dp: float, enabled: bool):
        if not enabled:
            self.fireflies.clear()
            return
        target_n = max(4, min(14, int(W / (95 * dp))))
        while len(self.fireflies) < target_n:
            self.fireflies.append(Firefly(
                x=random.uniform(12 * dp, max(24 * dp, W - 12 * dp)),
                y=random.uniform(max(10 * dp, H * 0.25), H - 10 * dp),
                vx=random.uniform(-10.0, 10.0) * dp,
                vy=random.uniform(-6.0, 6.0) * dp,
                phase=random.uniform(0.0, 6.28),
                radius=random.uniform(1.5, 2.3) * dp,
            ))
        if len(self.fireflies) > target_n:
            self.fireflies = self.fireflies[:target_n]
        for ff in self.fireflies:
            ff.x += (ff.vx + math.sin(self.weather_t * 1.4 + ff.phase) * 5.0 * dp) * dt
            ff.y += (ff.vy + math.cos(self.weather_t * 1.9 + ff.phase * 1.3) * 4.0 * dp) * dt
            if ff.x < 10 * dp:
                ff.x = 10 * dp
                ff.vx = abs(ff.vx)
            elif ff.x > W - 10 * dp:
                ff.x = W - 10 * dp
                ff.vx = -abs(ff.vx)
            if ff.y < H * 0.20:
                ff.y = H * 0.20
                ff.vy = abs(ff.vy)
            elif ff.y > H - 8 * dp:
                ff.y = H - 8 * dp
                ff.vy = -abs(ff.vy)

    def _get_firefly_stamp(self, dp: float) -> np.ndarray:
        if self._ff_stamp is not None and abs(self._ff_stamp_dp - dp) < 0.05:
            return self._ff_stamp
        r = max(2, int(round(2.0 * dp)))
        sz = (r + 1) * 2 + 1
        c = r + 1
        oy, ox = np.ogrid[:sz, :sz]
        d2 = (ox - c) ** 2 + (oy - c) ** 2
        st = np.zeros((sz, sz, 4), dtype=np.uint8)
        core = d2 <= 1
        halo = (~core) & (d2 <= (r + 1) * (r + 1))
        st[core] = (168, 248, 255, 255)
        st[halo] = (135 * 38 // 100, 242 * 38 // 100, 225 * 38 // 100, 97)
        self._ff_stamp = st
        self._ff_stamp_dp = dp
        return st

    def _draw_fireflies(self, buf: np.ndarray, W: int, H: int, dp: float):
        st = self._get_firefly_stamp(dp)
        half = st.shape[0] // 2
        for ff in self.fireflies:
            glow = 0.45 + 0.55 * max(0.0, math.sin(self.weather_t * 3.1 + ff.phase))
            a_core = int(235 * glow)
            if a_core <= 20:
                continue
            st_f = ((st.astype(np.uint16) * a_core) // 255).astype(np.uint8)
            self._blit_premul_bgra(buf, st_f, int(round(ff.x)) - half, int(round(ff.y)) - half)

    def update_rain(self, dt: float, g: Garden, W: int, H: int, dpi: int, lawn: float, pond_mode: bool, enabled: bool):
        if not enabled:
            self.rain_drops.clear()
            return
        dp = dpi / 96.0
        target_n = max(18, min(68, int(W / (18 * dp))))
        pond_h = max(int(18 * dp), int((24.0 + 10.0 * lawn) * dp))
        floor_y = H - max(2, int(3 * dp))
        surface_y = max(6.0, float(H - pond_h + int(6 * dp))) if pond_mode else float(floor_y)

        while len(self.rain_drops) < target_n:
            self.rain_drops.append(RainDrop(
                x=random.uniform(6 * dp, max(16 * dp, W - 6 * dp)),
                y=random.uniform(-24 * dp, floor_y),
                vx=-36.0 * dp,
                vy=random.uniform(220.0, 310.0) * dp,
                length=random.uniform(7.0, 12.0) * dp,
                splash_y=random.uniform(surface_y, float(floor_y)) if pond_mode else float(floor_y),
            ))
        if len(self.rain_drops) > target_n:
            self.rain_drops = self.rain_drops[:target_n]

        for d in self.rain_drops:
            d.x += d.vx * dt
            d.y += d.vy * dt
            if d.y >= d.splash_y or d.x < 0 or d.x > W:
                if d.y >= d.splash_y and 10 * dp <= d.x <= W - 10 * dp:
                    if pond_mode and len(g.ripples) < 18 and random.random() < 0.28:
                        g.ripples.append(PondRipple(
                            x=d.x,
                            y=d.splash_y,
                            r=1.8 * dp,
                            max_r=random.uniform(6.0, 11.0) * dp,
                            life=0.45,
                            max_life=0.45,
                        ))
                    if len(self.bits) < 90 and random.random() < 0.22:
                        self.bits.append(WaterBit(
                            x=d.x,
                            y=d.splash_y - 1.5 * dp,
                            vx=random.uniform(-28.0, 28.0) * dp,
                            vy=random.uniform(-55.0, -28.0) * dp,
                            life=0.28,
                            max_life=0.28,
                            ty=d.splash_y + 2.0 * dp,
                            kind=1,
                        ))
                d.x = random.uniform(6 * dp, max(16 * dp, W + 18 * dp))
                d.y = random.uniform(-26 * dp, -4 * dp)
                d.splash_y = random.uniform(surface_y, float(floor_y)) if pond_mode else float(floor_y)

    def _draw_rain(self, buf: np.ndarray, W: int, H: int, dp: float):
        n = len(self.rain_drops)
        if not n:
            return
        dx_a = np.array([d.x for d in self.rain_drops], dtype=np.float32)[:, None]
        dy_a = np.array([d.y for d in self.rain_drops], dtype=np.float32)[:, None]
        sl_a = np.array([d.vx / max(1.0, d.vy) for d in self.rain_drops], dtype=np.float32)[:, None]
        steps = max(5, min(12, int(round(9.0 * dp))))
        ks = np.arange(steps, dtype=np.float32)[None, :]
        px = np.rint(dx_a - sl_a * ks).astype(np.int32)
        py = np.rint(dy_a - ks).astype(np.int32)
        fade = np.rint(185.0 * (1.0 - ks / float(steps))).astype(np.uint16)
        fade_full = np.broadcast_to(fade, px.shape)
        valid = (px >= 0) & (px < W) & (py >= 0) & (py < H) & (fade_full > 6)
        if not np.any(valid):
            return
        px_v = px[valid]
        py_v = py[valid]
        al = fade_full[valid][:, None]
        inv = 255 - al
        dst = buf[py_v, px_v].astype(np.uint16)
        buf[py_v, px_v, 0] = np.minimum(255, (dst[:, 0:1] * inv + 252 * al) // 255)[:, 0].astype(np.uint8)
        buf[py_v, px_v, 1] = np.minimum(255, (dst[:, 1:2] * inv + 230 * al) // 255)[:, 0].astype(np.uint8)
        buf[py_v, px_v, 2] = np.minimum(255, (dst[:, 2:3] * inv + 184 * al) // 255)[:, 0].astype(np.uint8)
        buf[py_v, px_v, 3] = np.minimum(255, np.maximum(dst[:, 3:4], (dst[:, 3:4] * inv) // 255 + al))[:, 0].astype(np.uint8)
        if dp >= 1.25:
            m2 = px_v + 1 < W
            if np.any(m2):
                px2 = px_v[m2] + 1
                py2 = py_v[m2]
                al2 = (al[m2] * 45) // 100
                inv2 = 255 - al2
                dst2 = buf[py2, px2].astype(np.uint16)
                buf[py2, px2, 0] = np.minimum(255, (dst2[:, 0:1] * inv2 + 240 * al2) // 255)[:, 0].astype(np.uint8)
                buf[py2, px2, 1] = np.minimum(255, (dst2[:, 1:2] * inv2 + 216 * al2) // 255)[:, 0].astype(np.uint8)
                buf[py2, px2, 2] = np.minimum(255, (dst2[:, 2:3] * inv2 + 170 * al2) // 255)[:, 0].astype(np.uint8)
                buf[py2, px2, 3] = np.minimum(255, np.maximum(dst2[:, 3:4], (dst2[:, 3:4] * inv2) // 255 + al2))[:, 0].astype(np.uint8)
