"""Window sill garden: 8 plant species, snow-dusted moss, Christmas tree,
falling cartoon snowflakes, and watering droplet splashes.
"""
import math
import random
import numpy as np
from dataclasses import dataclass, field
from PIL import Image

from .assets import NUM_SPECIES, PlantAndDecorAssets
from .win32_api import get_process_exe_name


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


@dataclass
class Garden:
    hwnd: int
    species: int
    width_dip: int = 0
    plants: list[PlantInst] = field(default_factory=list)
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
    kind: int  # 0 droplet, 1 splash


@dataclass
class SnowFlake:
    x: float
    y: float
    vy: float
    vx_amp: float
    phase: float
    radius: int
    settled: float = 0.0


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
        pool = [0, 1, 2, 3, 4, 5, 6, 7] if christmas_mode else [0, 1, 2, 5, 6, 7]
        sp = pool[hs % len(pool)]
    if sp < 0:
        sp = 3 if christmas_mode else 2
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
        self.flakes: list[SnowFlake] = []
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
        # Dynamic 1D spring ripple field along sill (1 sample per 4px)
        self._ripple_disp = np.zeros(1, dtype=np.float32)
        self._ripple_vel = np.zeros(1, dtype=np.float32)
        self._prev_cat_lx = None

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
                elif christmas_mode and random.random() < 0.38:
                    # Festive Poinsettia (3) & Holly (4) mixed in!
                    p.sp = random.choice((3, 4))
                elif random.random() < 0.55:
                    p.sp = g.species
                else:
                    pool = list(range(NUM_SPECIES)) if christmas_mode else [0, 1, 2, 5, 6, 7]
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
            if p.water > 0.30 and p.stage < 2:
                p.grow += dt / grow_time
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

    def plant_world_x(self, g: Garden | None, idx: int, fallback_x: float) -> float:
        if not g or idx < 0 or idx >= len(g.plants):
            return fallback_x
        return float(self.g_x0 + self.left_pad + g.plants[idx].u * self.band_w)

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

        if self.splash_plant >= 0:
            if g and self.splash_plant < len(g.plants):
                p = g.plants[self.splash_plant]
                idx = p.sp * 3 + p.stage
                ph = self.assets.scaled_plants[idx][0].shape[0] if idx < len(self.assets.scaled_plants) else 6
                top_y = (H - bottom_inset) - ph
                self.spawn_splash(self.left_pad + p.u * self.band_w, top_y, 7)
            self.splash_plant = -1

        alive = []
        for b in self.bits:
            if b.kind == 0:
                b.vy += 900.0 * dt
                b.x += b.vx * dt
                b.y += b.vy * dt
                if b.y >= b.ty:
                    self.spawn_splash(b.x, b.ty, 4)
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

        # Original natural height variation: subtle rolling moss + fine jagged blade teeth (NOT solid hills)
        wave = 1.2 * np.sin(xs * (0.052 / dp)) + 0.9 * np.sin(xs * (0.017 / dp) + 1.3)
        h_hash = ((xs.astype(np.uint32) * 2654435761) >> 16) % 5
        base_h = (4.0 + 6.5 * lawn) * dp + wave * dp + (h_hash / 5.0 - 0.3) * 1.9 * dp

        tsp = max(1.6 * dp, (2.6 - 1.2 * lawn) * dp)
        nt = int(W / tsp) + 2
        hgt = base_h.copy()
        for i in range(nt):
            s = ((i * 2246822519 + 0x7788) ^ ((i * 2246822519) >> 15)) & 0xFFFFFFFF
            if ((s >> 21) & 7) == 0:
                continue
            c = i * tsp + (((s & 0xFF) / 255.0) - 0.5) * tsp * 0.6
            th = (2.4 + 4.8 * lawn) * dp * (0.18 + 1.05 * (((s >> 8) & 0xFF) / 255.0))
            hw = (0.55 + 0.38 * (((s >> 16) & 0xFF) / 255.0)) * dp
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

        # Dense fine grass blades poking up (matching original DrawMoss step 3, now responsive to cat!)
        tufts = []
        sp = max(3.8, (5.6 - 1.8 * lawn) * dp)
        nb = int(W / sp) + 2
        for i in range(nb):
            s = ((i * 3266489917 + 0x5A5A) ^ ((i * 3266489917) >> 15)) & 0xFFFFFFFF
            if ((s >> 8) & 4) == 0:
                continue
            bx = i * sp + (((s & 0xFF) / 255.0) - 0.5) * sp * 0.55
            if bx < 2 or bx >= W - 2:
                continue
            ix = int(np.clip(bx, 0, W - 1))
            ed = float(edge[ix])
            if ed < 0.12:
                continue
            bh = (3.0 + 8.5 * lawn) * dp * (0.45 + 1.0 * (((s >> 16) & 0xFF) / 255.0))
            lean = ((((s >> 24) & 0xFF) / 255.0) - 0.5) * (2.6 + 3.6 * lawn) * dp
            if snow and ((s >> 4) & 3) == 0:
                col = (242, 247, 252)
            else:
                col = (128, 184, 88)
            tufts.append((bx, float(top_ys[ix]) + 1.0, bh, lean, 1, col, ed, float(i)))

        self._mound_cache_key = key
        self._mound_base = canvas
        self._mound_heights = top_ys
        self._tufts = tufts

    def _update_grass_ripples(self, dt: float, W: int, dpi: int, cat_lx: float | None, cat_moving: bool):
        """Simulate 1D elastic grass compression & trailing ripple when cat walks over it."""
        dp = dpi / 96.0
        n_bins = max(16, (W + 3) // 4)
        if len(self._ripple_disp) != n_bins:
            self._ripple_disp = np.zeros(n_bins, dtype=np.float32)
            self._ripple_vel = np.zeros(n_bins, dtype=np.float32)
            self._prev_cat_lx = cat_lx

        # Inject footstep impulse when cat walks or shifts on the sill
        if cat_lx is not None and 0 <= cat_lx <= W:
            b_idx = int(cat_lx // 4)
            step_delta = 0.0 if self._prev_cat_lx is None else abs(cat_lx - self._prev_cat_lx)
            self._prev_cat_lx = cat_lx
            if cat_moving or step_delta > 0.8:
                # Trailing paw push + gentle downward bounce
                rad = max(2, int(round(16 * dp / 4.0)))
                i0, i1 = max(0, b_idx - rad), min(n_bins - 1, b_idx + rad)
                for i in range(i0, i1 + 1):
                    d = abs(i - b_idx) / max(1.0, rad)
                    self._ripple_vel[i] += (1.0 - d * d) * 18.0 * dp * min(2.0, 0.7 + step_delta * 0.25)
        else:
            self._prev_cat_lx = None

        # Spring-damper + slight neighbor diffusion for smooth travelling ripple
        k_spring = 46.0
        c_damp = 8.5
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

        # Apply gentle foot depression to the thin moss strip directly under paws
        if cat_lx is not None and -20 * dp <= cat_lx <= W + 20 * dp:
            rad_px = int(round(18 * dp))
            x0 = max(0, int(cat_lx - rad_px))
            x1 = min(W, int(cat_lx + rad_px))
            if x1 > x0:
                xs = np.arange(x0, x1, dtype=np.float32)
                d = (xs - cat_lx) / max(1.0, rad_px)
                press = np.round(np.maximum(0.0, 1.0 - d * d) ** 1.5 * (1.8 + 1.6 * lawn) * dp).astype(np.int32)
                for idx, dx in enumerate(range(x0, x1)):
                    sh = int(press[idx])
                    if sh > 0 and sh < H - 1:
                        buf[sh:, dx] = buf[:-sh, dx]
                        buf[:sh, dx] = 0

        # Draw fine grass blades that bend flat / part under the cat's paws and spring back!
        part_rad = 24.0 * dp
        n_bins = len(self._ripple_disp)
        for bx, by_base, bh, nat_lean, thick, (cr, cg, cb), ed, ph in self._tufts:
            bin_i = min(n_bins - 1, max(0, int(bx // 4)))
            rip = float(self._ripple_disp[bin_i])

            breeze = 0.65 * dp * math.sin(self.sway_t * 2.1 + ph)
            cat_push = 0.0
            crush = 1.0
            if cat_lx is not None:
                dist = bx - cat_lx
                ad = abs(dist)
                if ad < part_rad:
                    u = 1.0 - ad / part_rad
                    # Flatten height & bend strongly outward so blades look genuinely pressed down!
                    crush = max(0.32, 1.0 - 0.68 * (u * u))
                    sign = 1.0 if dist >= 0 else -1.0
                    cat_push = sign * (7.5 + 5.5 * lawn) * dp * (u * (1.15 - 0.3 * u))

            # Trailing ripple also causes blades behind cat to stay bent briefly as they spring up
            rip_bend = rip * 0.65
            eff_h = max(1.5, bh * crush - max(0.0, rip) * 0.45)
            eff_lean = nat_lean + breeze + cat_push + (rip_bend if nat_lean >= 0 else -rip_bend)
            steps = max(4, int(round(eff_h * 1.35)))
            a255 = int(255 * ed)

            prev_px = None
            for j in range(steps):
                t = j / max(1, steps - 1)
                py = int(round(by_base - j * (eff_h / steps)))
                if py < 1 or py >= H:
                    continue
                px = int(round(bx + eff_lean * (t ** 1.7)))
                if px < 0 or px >= W:
                    continue
                glow = 0.55 + 0.45 * t
                B = int(min(255, cb * glow + 12)) * a255 // 255
                G = int(min(255, cg * glow + 18)) * a255 // 255
                R = int(min(255, cr * glow + 16)) * a255 // 255
                x_lo, x_hi = px, px
                if prev_px is not None and abs(px - prev_px) > 1:
                    x_lo = min(px, prev_px)
                    x_hi = max(px, prev_px)
                prev_px = px
                for tx in range(max(0, x_lo), min(W, x_hi + 1)):
                    buf[py, tx, 0] = B
                    buf[py, tx, 1] = G
                    buf[py, tx, 2] = R
                    buf[py, tx, 3] = max(buf[py, tx, 3], a255)

    def render_strip(self, g: Garden, W: int, H: int, dpi: int, lawn: float,
                     christmas_tree: bool, snow_enabled: bool, dt: float,
                     job: int, job_plant: int, cat_frame: int, cat_x: float,
                     spout_dx: int, spout_up: int,
                     cat_on_sill: bool = False, cat_moving: bool = False) -> bytes:
        self.sway_t += dt
        self.tree_t += dt
        dp = dpi / 96.0
        bottom_inset = max(1, int(1 * dp))

        # Canvas is premultiplied BGRA
        buf = np.empty((H, W, 4), dtype=np.uint8)
        cat_lx = (cat_x - self.g_x0) if cat_on_sill else None
        self._draw_dynamic_grass(buf, W, H, dpi, lawn, snow_enabled, dt, cat_lx, cat_moving)

        # 1) Christmas Tree sitting on the right side of the sill (before buttons)
        if christmas_tree and self.assets.scaled_tree:
            tf = int(self.tree_t * 2.2) % len(self.assets.scaled_tree)
            tree_rgba = self.assets.scaled_tree[tf]
            th, tw = tree_rgba.shape[:2]
            tx = max(self.left_pad, W - int(116 * dp) - tw // 2 - int(18 * dp))
            ty = H - bottom_inset - th + int(2 * dp)
            self._blit_rgba_over_bgra(buf, tree_rgba, tx, ty, shine=0.0)

        # 2) Plants with gentle wind sway
        bottom = H - bottom_inset
        for p in g.plants:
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

            cx = self.left_pad + int(p.u * self.band_w)
            dx = cx - bm.shape[1] // 2
            dy = bottom - bm.shape[0] + int(p.y_jit)
            phase = p.u * 5.4 + p.sp * 2.3
            self._blit_plant_sway(buf, bm, dx, dy, phase, p.wet * 0.55, dp)

        # 3) Falling snow particles
        self.update_snow(dt, W, H, dpi, snow_enabled)
        if snow_enabled and self.flakes:
            self._draw_snow(buf, W, H, dp)

        # 4) Water droplets / splashes
        self.update_bits(dt, H, bottom_inset, job, job_plant, cat_frame, cat_x, spout_dx, spout_up, g)
        if self.bits:
            self._draw_bits(buf, W, H)

        return buf.tobytes()

    @staticmethod
    def _blit_rgba_over_bgra(dst_bgra: np.ndarray, src_rgba: np.ndarray, dx: int, dy: int, shine: float = 0.0):
        H, W = dst_bgra.shape[:2]
        sh, sw = src_rgba.shape[:2]
        x0, y0 = max(0, dx), max(0, dy)
        x1, y1 = min(W, dx + sw), min(H, dy + sh)
        if x1 <= x0 or y1 <= y0:
            return
        sub = src_rgba[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
        a = sub[..., 3:4].astype(np.float32) / 255.0
        m = a[..., 0] > 0.02
        if not np.any(m):
            return
        roi = dst_bgra[y0:y1, x0:x1].astype(np.float32)
        sr = sub[..., 0:1].astype(np.float32)
        sg = sub[..., 1:2].astype(np.float32)
        sb = sub[..., 2:3].astype(np.float32)
        if shine > 0.01:
            sr = sr + (255.0 - sr) * shine
            sg = sg + (255.0 - sg) * shine
            sb = sb + (255.0 - sb) * shine
        # Premultiplied over
        inv = 1.0 - a
        roi[..., 0:1] = sb * a + roi[..., 0:1] * inv
        roi[..., 1:2] = sg * a + roi[..., 1:2] * inv
        roi[..., 2:3] = sr * a + roi[..., 2:3] * inv
        roi[..., 3:4] = a * 255.0 + roi[..., 3:4] * inv
        dst_bgra[y0:y1, x0:x1] = np.clip(roi, 0, 255).astype(np.uint8)

    def _blit_plant_sway(self, dst_bgra: np.ndarray, src_rgba: np.ndarray, dx: int, dy: int,
                         phase: float, shine: float, dp: float):
        H, W = dst_bgra.shape[:2]
        bh, bw = src_rgba.shape[:2]
        gust = 3.2 + 1.7 * math.sin(self.sway_t * 0.75 + phase * 1.9)
        for y in range(bh):
            ty = dy + y
            if ty < 0 or ty >= H:
                continue
            k = (bh - 1 - y) / (bh - 1) if bh > 1 else 0.0
            off = int(round(
                gust * dp * k * k * math.sin(self.sway_t * 2.2 + phase + k * 0.9)
                + 0.55 * dp * k * math.sin(self.sway_t * 6.1 + phase * 2.2 + y * 0.35)
            ))
            sx0 = max(0, -(dx + off))
            sx1 = min(bw, W - (dx + off))
            if sx1 <= sx0:
                continue
            row_src = src_rgba[y, sx0:sx1]
            a = row_src[:, 3:4].astype(np.float32) / 255.0
            tx0, tx1 = dx + off + sx0, dx + off + sx1
            roi = dst_bgra[ty, tx0:tx1].astype(np.float32)
            sr = row_src[:, 0:1].astype(np.float32)
            sg = row_src[:, 1:2].astype(np.float32)
            sb = row_src[:, 2:3].astype(np.float32)
            if shine > 0.01:
                sr = sr + (255.0 - sr) * shine
                sg = sg + (255.0 - sg) * shine
                sb = sb + (255.0 - sb) * shine
            inv = 1.0 - a
            roi[:, 0:1] = sb * a + roi[:, 0:1] * inv
            roi[:, 1:2] = sg * a + roi[:, 1:2] * inv
            roi[:, 2:3] = sr * a + roi[:, 2:3] * inv
            roi[:, 3:4] = a * 255.0 + roi[:, 3:4] * inv
            dst_bgra[ty, tx0:tx1] = np.clip(roi, 0, 255).astype(np.uint8)

    def _draw_snow(self, buf: np.ndarray, W: int, H: int, dp: float):
        for f in self.flakes:
            cx, cy = int(round(f.x)), int(round(f.y))
            r = max(1, int(round(f.radius * dp * 0.75)))
            alpha = 230 if f.settled <= 0 else int(230 * min(1.0, f.settled / 0.4))
            if alpha <= 5:
                continue
            for oy in range(-r - 1, r + 2):
                ty = cy + oy
                if ty < 0 or ty >= H:
                    continue
                for ox in range(-r - 1, r + 2):
                    tx = cx + ox
                    if tx < 0 or tx >= W:
                        continue
                    d2 = ox * ox + oy * oy
                    if d2 <= r * r:
                        # Cozy warm white core
                        a = alpha
                        buf[ty, tx, 0] = min(255, int(252 * a / 255))
                        buf[ty, tx, 1] = min(255, int(250 * a / 255))
                        buf[ty, tx, 2] = min(255, int(255 * a / 255))
                        buf[ty, tx, 3] = max(buf[ty, tx, 3], a)
                    elif d2 <= (r + 1) * (r + 1):
                        # Soft pale-ice outline for contrast on light windows!
                        a = alpha // 2
                        buf[ty, tx, 0] = max(buf[ty, tx, 0], int(225 * a / 255))
                        buf[ty, tx, 1] = max(buf[ty, tx, 1], int(205 * a / 255))
                        buf[ty, tx, 2] = max(buf[ty, tx, 2], int(185 * a / 255))
                        buf[ty, tx, 3] = max(buf[ty, tx, 3], a)

    def _draw_bits(self, buf: np.ndarray, W: int, H: int):
        for b in self.bits:
            a = 255 if b.kind == 0 else int(235.0 * b.life / (b.max_life if b.max_life > 0 else 1.0))
            if a <= 0:
                continue
            cx, cy = int(round(b.x)), int(round(b.y))
            rh, rv = (2, 4) if b.kind == 0 else (1, 1)
            for oy in range(-rv, rv + 1):
                ty = cy + oy
                if ty < 0 or ty >= H:
                    continue
                for ox in range(-rh, rh + 1):
                    tx = cx + ox
                    if tx < 0 or tx >= W:
                        continue
                    r, g, bl = 122, 196, 236
                    if ox * ox + oy * oy * 2 <= 3 or (b.kind == 0 and ox * ox * 2 + oy * oy <= 2):
                        r, g, bl = 236, 250, 255
                    buf[ty, tx, 0] = int(bl * a / 255)
                    buf[ty, tx, 1] = int(g * a / 255)
                    buf[ty, tx, 2] = int(r * a / 255)
                    buf[ty, tx, 3] = max(buf[ty, tx, 3], a)
