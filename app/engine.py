"""Core desktop pet engine: window tracking, physics, gardening, snow, and cat-swap duel."""
import ctypes
import math
import os
import random
import time
import numpy as np
from ctypes import wintypes
from PIL import Image

from .assets import (
    ACTION_DEFS, HAT_SPEC, PLANT_SPEC, Bitmap, CatSpriteSet, PlantAndDecorAssets, asset_path
)
from .config import (
    AppConfig, BREED_LIST, CAT_MIN, CAT_MAX, PLANT_MIN, PLANT_MAX, FPS_OPTIONS,
    TIME_MODES, WEATHER_MODES, set_autostart,
)
from .environment import (
    LiveWeatherClient, TIME_LABELS, WEATHER_LABELS,
    resolve_time_phase, tint_cat_bgra_copy,
)
from .garden import GardenManager
from .panel import SettingsPanel
from .win32_api import (
    user32, gdi32, kernel32, shell32,
    POINT, RECT, MSG, MONITORINFO, NOTIFYICONDATAW, WNDCLASSEXW, WNDPROC, ENUMWINDOWSPROC,
    WS_POPUP, WS_CAPTION, WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_TOPMOST, WS_EX_NOACTIVATE,
    SW_HIDE, SW_SHOWNOACTIVATE, GWL_STYLE, GWL_EXSTYLE, HWND_TOP, HWND_TOPMOST, HWND_NOTOPMOST, GW_HWNDPREV,
    SWP_NOMOVE, SWP_NOSIZE, SWP_NOACTIVATE, SWP_NOOWNERZORDER,
    MONITOR_DEFAULTTONEAREST, GA_ROOT,
    HTTRANSPARENT, HTCLIENT, MA_NOACTIVATE,
    WM_DESTROY, WM_TIMER, WM_HOTKEY, WM_TRAYICON, WM_NCHITTEST, WM_MOUSEACTIVATE,
    WM_RBUTTONUP, WM_LBUTTONDOWN, WM_RBUTTONDOWN,
    VK_LBUTTON, VK_RBUTTON, MOD_ALT, MOD_CONTROL,
    NIM_ADD, NIM_DELETE, NIF_MESSAGE, NIF_ICON, NIF_TIP,
    MF_STRING, MF_POPUP, MF_SEPARATOR, MF_CHECKED, TPM_RETURNCMD, TPM_RIGHTBUTTON,
    IMAGE_ICON, LR_LOADFROMFILE, LR_DEFAULTSIZE, ERROR_ALREADY_EXISTS,
    LayeredSurface, enable_per_monitor_dpi, get_monitor_dpi, get_work_area,
    get_visual_rect, is_cloaked, get_window_pid,
)


def _compose_bubble_above(cat_bmp: Bitmap, bubble: Bitmap | None, bob_px: int = 0) -> tuple[Bitmap, int, int]:
    """Composite a comic speech bubble cleanly above a premultiplied BGRA cat bitmap.
    Returns (combined_bmp, off_x, off_y) relative to cat's top-left.
    """
    if bubble is None:
        return cat_bmp, 0, 0
    gap = 4
    W = max(cat_bmp.w, bubble.w)
    H = cat_bmp.h + bubble.h + gap
    bgra = np.zeros((H, W, 4), dtype=np.uint8)
    cx = (W - cat_bmp.w) // 2
    by = max(0, bob_px)
    bx = (W - bubble.w) // 2
    cy = bubble.h + gap

    bgra[cy:cy + cat_bmp.h, cx:cx + cat_bmp.w] = cat_bmp.bgra
    # Premultiplied Porter-Duff over
    roi = bgra[by:by + bubble.h, bx:bx + bubble.w]
    inv = (255 - bubble.bgra[..., 3:4]).astype(np.uint16)
    bgra[by:by + bubble.h, bx:bx + bubble.w] = np.minimum(
        255, (roi.astype(np.uint16) * inv) // 255 + bubble.bgra
    ).astype(np.uint8)
    return Bitmap(bgra=bgra), -cx, -cy


def _crossfade_bitmaps(prev_b: Bitmap, cur_b: Bitmap, t: float) -> tuple[Bitmap, int, int]:
    W = max(cur_b.w, prev_b.w)
    H = max(cur_b.h, prev_b.h)
    p0x, p0y = (W - prev_b.w) // 2, H - prev_b.h
    p1x, p1y = (W - cur_b.w) // 2, H - cur_b.h
    w1 = max(0, min(255, int(round(t * 255.0))))
    w0 = 255 - w1
    acc = np.zeros((H, W, 4), dtype=np.uint16)
    acc[p0y:p0y + prev_b.h, p0x:p0x + prev_b.w] += (prev_b.bgra.astype(np.uint16) * w0) // 255
    acc[p1y:p1y + cur_b.h, p1x:p1x + cur_b.w] += (cur_b.bgra.astype(np.uint16) * w1) // 255
    return Bitmap(bgra=np.minimum(255, acc).astype(np.uint8)), -((W - cur_b.w) // 2), -(H - cur_b.h)


class WindowGardenerEngine:
    def __init__(self):
        self.hinst = kernel32.GetModuleHandleW(None)
        self.cfg = AppConfig()
        self.cfg.load()

        self.dpi = get_monitor_dpi(None)
        self.cat_scale = 0.5
        self.plant_scale = 0.07

        self.decor_assets = PlantAndDecorAssets()
        self.garden_mgr = GardenManager(self.decor_assets)
        self.weather_client = LiveWeatherClient()
        self._last_env_sig = None
        self._cat_tint_cache: dict[tuple[int, str, str], np.ndarray] = {}
        self._cat_tint_sig: tuple[str, str] | None = None
        self._last_cat_push: tuple[int, int, int, int, int] | None = None
        self._sprite_visible = False
        if self.cfg.weather_mode == "auto":
            self.weather_client.maybe_poll()
        self.sprites: CatSpriteSet | None = None

        self.screen_dc = user32.GetDC(None)
        self.cat_surf = LayeredSurface(self.screen_dc)
        self.swap_surf = LayeredSurface(self.screen_dc)
        self.garden_surf = LayeredSurface(self.screen_dc)

        self.hwnd_msg = None
        self.hwnd_sprite = None
        self.hwnd_swap = None
        self.hwnd_garden = None
        self.panel: SettingsPanel | None = None
        self.tray_added = False
        self.hicon = None

        # Target window & position
        self.target = None
        self.target_rect = RECT()
        self.edge_y = 0
        self.edge_x0 = 0
        self.edge_x1 = 0
        self.x = 0.0
        self.dir = 1
        self.walk_speed = 62.0

        # Animation state
        self.state = "idle"
        self.frame = 0
        self.frame_acc = 0.0
        self.xf_prev: Bitmap | None = None
        self.xf_t = 1.0
        self.xf_dur = 0.18

        # Drag / Drop / Climb / Ledge state
        self.dragging = False
        self.drop_falling = False
        self.force_y_active = False
        self.forced_foot_y = 0
        self.drop_t = 0.0
        self.drop_dur = 0.4
        self.drop_cx0 = 0.0
        self.drop_y0 = 0.0
        self.drop_cx1 = 0.0
        self.drop_y1 = 0.0

        self.target_hold_until = 0
        self.stay_win = None
        self.stay_pid = 0
        self.stay_rect = None
        self.stay_until = 0
        self.last_raise = 0

        self.go_home_at = 0
        self.home_win = None
        self.garden_win = None
        self.garden_host = None
        self.garden_mode = -1  # 0 attached to window top edge, 1 taskbar top edge
        self.garden_fade_k = 1.0
        self.garden_top_y = 0
        self.walk_home = False
        self.side_x = 0.0
        self.climb_up = False
        self.climb_y0 = 0.0
        self.climb_y1 = 0.0
        self.climb_t = 0.0
        self.climb_dur = 0.5
        self.climb_grab_y = 0.0
        self.climb_leap = 0.0
        self.climb_mirror = False
        self.climb_want_left = False
        self.climb_replan_at = 0
        self.climb_land_x = 0.0
        self.climb_ledge_y = 0.0

        self.ledge_up = False
        self.ledge_t = 0.0
        self.ledge_dur = 0.92
        self.ledge_x0 = 0.0

        # Petting & sleep & rest
        self.hovering = False
        self.hover_start = 0
        self.pet_kind = 0
        self.pet_until = 0
        self.alt_pet = 0
        self.busy = 0.0
        self.sleep_until = 0
        self.rest_until = 0
        self.loaf_until = 0
        self.knead_until = 0
        self._sleep_after_yawn = False

        # Garden jobs
        self.job = 0
        self.job_plant = -1
        self.job_win = None
        self.job_end = 0
        self.next_job_time = 0
        self.rush_until = 0
        self.force_layout = False
        self.pour_front = False
        self.garden_visible = False
        self._last_garden_hwnd = None

        # Loop timing & input edge triggers
        self.paused = False
        self.last_tick_perf = 0.0
        self.last_garden_perf = 0.0
        self._hi_res_timer = False
        self.next_idle_action = 0
        self.last_target_check = 0
        self.prev_lbtn = False
        self.prev_rbtn = False

        # Z-order cache
        self._zlist: list[int] = []
        self._zlist_ts = 0
        self._zlist_target = None

        # Cat-Swap Mutual Hissing Duel state!
        self.swap_active = False
        self.swap_t = 0.0
        self.swap_new_breed = ""
        self.swap_sprites: CatSpriteSet | None = None
        self.swap_x = 0.0
        self.swap_walk_x0 = 0.0
        self.swap_old_x0 = 0.0
        self.swap_new_x0 = 0.0
        self.swap_old_dir = 1
        self.swap_new_dir = -1
        self.swap_old_y_off = 0.0
        self.swap_new_y_off = 0.0
        self.swap_old_flee_dir = -1

        # Keep ctypes callback references alive!
        self._msg_proc_cb = WNDPROC(self._msg_proc)
        self._sprite_proc_cb = WNDPROC(self._sprite_proc)
        self._swap_proc_cb = WNDPROC(self._swap_proc)
        self._garden_proc_cb = WNDPROC(self._garden_proc)

    @staticmethod
    def now() -> int:
        return int(kernel32.GetTickCount64())

    def apply_scales(self, rebuild_cats: bool = True, rebuild_plants: bool = True):
        dp = self.dpi / 96.0
        self.cat_scale = (41.0 * dp) / HAT_SPEC * self.cfg.cat_mul
        self.plant_scale = (30.0 * dp) / PLANT_SPEC * self.cfg.plant_mul
        if rebuild_cats or self.sprites is None:
            self._cat_tint_cache.clear()
            self._last_cat_push = None
            self.sprites = CatSpriteSet(self.cfg.breed, self.cfg.christmas_outfit, self.cat_scale)
            if self.swap_active and self.swap_new_breed:
                self.swap_sprites = CatSpriteSet(self.swap_new_breed, self.cfg.christmas_outfit, self.cat_scale)
        if rebuild_plants:
            self.garden_mgr.garden_h = self.decor_assets.rebuild(self.plant_scale, self.cat_scale, self.dpi)

    def on_slider_change(self, idx: int, norm_val: float):
        if idx == 0:
            m = round(CAT_MIN + (CAT_MAX - CAT_MIN) * norm_val, 2)
            m = max(CAT_MIN, min(CAT_MAX, m))
            if abs(m - self.cfg.cat_mul) >= 0.004:
                self.cfg.cat_mul = m
                self.apply_scales(rebuild_cats=True, rebuild_plants=False)
        elif idx == 1:
            l = round(norm_val * 20.0) / 20.0
            if abs(l - self.cfg.lawn) >= 0.02:
                self.cfg.lawn = l
        elif idx == 2:
            m = round(PLANT_MIN + (PLANT_MAX - PLANT_MIN) * norm_val, 2)
            m = max(PLANT_MIN, min(PLANT_MAX, m))
            if abs(m - self.cfg.plant_mul) >= 0.004:
                self.cfg.plant_mul = m
                self.apply_scales(rebuild_cats=False, rebuild_plants=True)

    def _current_env(self) -> tuple[str, str]:
        phase = resolve_time_phase(self.cfg.time_mode)
        weather = self.weather_client.resolve_weather(self.cfg.weather_mode, self.cfg.snow_enabled)
        return phase, weather

    def _tinted_cat_bgra(self, bmp: Bitmap, ephemeral: bool = False) -> np.ndarray:
        phase, weather = self._current_env()
        if phase == "noon" and weather != "rain":
            return bmp.bgra
        if ephemeral:
            return tint_cat_bgra_copy(bmp.bgra, phase, weather)
        sig = (phase, weather)
        if self._cat_tint_sig != sig:
            self._cat_tint_cache.clear()
            self._cat_tint_sig = sig
        key = (id(bmp), phase, weather)
        cached = self._cat_tint_cache.get(key)
        if cached is not None:
            return cached
        if len(self._cat_tint_cache) > 96:
            self._cat_tint_cache.clear()
        tinted = tint_cat_bgra_copy(bmp.bgra, phase, weather)
        self._cat_tint_cache[key] = tinted
        return tinted

    def toggle_option(self, key: str):
        if key == "outfit":
            self.cfg.christmas_outfit = not self.cfg.christmas_outfit
            self.apply_scales(rebuild_cats=True, rebuild_plants=False)
        elif key == "tree":
            self.cfg.christmas_tree = not self.cfg.christmas_tree
        elif key == "snow":
            self.cfg.snow_enabled = not self.cfg.snow_enabled
            self.cfg.weather_mode = "snow" if self.cfg.snow_enabled else "sunny"
        elif key == "autostart":
            target = not self.cfg.autostart
            if set_autostart(target):
                self.cfg.autostart = target
        elif key == "weather:refresh":
            self.cfg.weather_mode = "auto"
            self.weather_client.request_refresh(force=True)
        elif key.startswith("time:"):
            tm = key.split(":", 1)[1]
            if tm in TIME_MODES:
                self.cfg.time_mode = tm
        elif key.startswith("weather:"):
            wm = key.split(":", 1)[1]
            if wm in WEATHER_MODES:
                self.cfg.weather_mode = wm
                self.cfg.snow_enabled = (wm == "snow")
                if wm == "auto":
                    self.weather_client.maybe_poll()
        elif key in ("pond", "scene:pond", "scene:garden"):
            new_pond = (not self.cfg.pond_mode) if key == "pond" else (key == "scene:pond")
            if new_pond != self.cfg.pond_mode:
                self.cfg.pond_mode = new_pond
                self.job = 0
                self.job_plant = -1
                self._set_pour_front(False)
                self.next_job_time = self.now() + 300
                self.rush_until = self.now() + 20000
        self.cfg.save()

    def _apply_timer_fps(self):
        fps = self.cfg.fps if self.cfg.fps in FPS_OPTIONS else 60
        want_hi = fps >= 60
        try:
            winmm = ctypes.windll.winmm
            if want_hi and not self._hi_res_timer:
                winmm.timeBeginPeriod(1)
                self._hi_res_timer = True
            elif not want_hi and self._hi_res_timer:
                winmm.timeEndPeriod(1)
                self._hi_res_timer = False
        except Exception:
            pass
        if self.hwnd_msg:
            interval_ms = max(4, int(round(1000.0 / fps)))
            user32.KillTimer(self.hwnd_msg, 1)
            user32.SetTimer(self.hwnd_msg, 1, interval_ms, None)

    def set_fps(self, fps: int):
        if fps not in FPS_OPTIONS:
            return
        self.cfg.fps = fps
        self._apply_timer_fps()
        self.cfg.save()

    def reset_current_garden(self, target_hwnd):
        hw = target_hwnd or self.job_win or self.target or self.garden_win
        if not hw or not user32.IsWindow(hw):
            return
        xmas = self.cfg.christmas_tree or self.cfg.snow_enabled or self.cfg.christmas_outfit
        self.garden_mgr.reset_garden(hw, self.now(), xmas, lambda h: bool(user32.IsWindow(h)))
        self.force_layout = True
        self.job = 0
        self.job_plant = -1
        self.job_win = hw
        self._set_pour_front(False)
        self.next_job_time = self.now()
        self.rush_until = self.now() + 120000

    # ---- Cat-Swap Mutual Hissing Duel ----
    def request_breed_swap(self, new_breed: str):
        if new_breed == self.cfg.breed:
            return
        if self.swap_active:
            # Finish previous swap immediately first
            self.cfg.breed = self.swap_new_breed
            self.sprites = self.swap_sprites
            self.swap_active = False
            user32.ShowWindow(self.hwnd_swap, SW_HIDE)

        # Cancel drag/jobs/sleep so both cats duel neatly on the ledge
        self.dragging = False
        self.drop_falling = False
        self.walk_home = False
        self.climb_up = False
        self.ledge_up = False
        self.force_y_active = False
        self.hovering = False
        self.pet_kind = 0
        self.job = 0
        self.job_plant = -1
        self._set_pour_front(False)
        self.enter_state("idle")

        dp = self.dpi / 96.0
        sep = 82.0 * dp
        if self.x + sep * 1.4 <= self.edge_x1 - 10 * dp:
            self.swap_new_x0 = self.x + sep
            self.swap_old_dir = 1     # old cat faces right
            self.swap_new_dir = -1    # new cat faces left
            self.swap_old_flee_dir = -1
        else:
            self.swap_new_x0 = max(float(self.edge_x0 + 10 * dp), self.x - sep)
            self.swap_old_dir = -1    # old cat faces left
            self.swap_new_dir = 1     # new cat faces right
            self.swap_old_flee_dir = 1

        self.swap_new_breed = new_breed
        self.swap_sprites = CatSpriteSet(new_breed, self.cfg.christmas_outfit, self.cat_scale)
        self.swap_old_x0 = self.x
        # New cat starts further out on the sill and walks briskly up to challenge!
        walk_start = self.swap_new_x0 - self.swap_new_dir * (64.0 * dp)
        self.swap_x = max(float(self.edge_x0), min(float(self.edge_x1), walk_start))
        self.swap_walk_x0 = self.swap_x
        self.swap_t = 0.0
        self.swap_old_y_off = 0.0
        self.swap_new_y_off = 0.0
        self.swap_active = True
        self.target_hold_until = self.now() + 4500
        self._raise_stack()

    def _update_swap_duel(self, dt: float):
        self.swap_t += dt
        t = self.swap_t
        dp = self.dpi / 96.0

        if t < 0.42:
            # Beat 1a: New cat trots briskly along the sill toward old cat
            u = t / 0.42
            ease = u * u * (3.0 - 2.0 * u)
            self.swap_x = self.swap_walk_x0 + (self.swap_new_x0 - self.swap_walk_x0) * ease
            self.swap_new_y_off = 0.0
            self.swap_old_y_off = 0.0
            self.dir = self.swap_old_dir
            self.enter_state("idle")
        elif t < 0.68:
            # Beat 1b: New cat hops slightly & swats; old cat flinches shocked into low coil!
            u = (t - 0.42) / 0.26
            swat_push = 13.0 * dp * math.sin(u * math.pi)
            self.swap_x = self.swap_new_x0 + self.swap_new_dir * swat_push
            self.swap_new_y_off = -7.0 * dp * math.sin(u * math.pi)
            self.swap_old_y_off = -12.0 * dp * math.sin(min(1.0, max(0.0, (u - 0.15) / 0.85)) * math.pi)
            self.dir = self.swap_old_dir
            self.state = "hiss"
            self.frame = 0 if u > 0.35 else 0
            if u <= 0.35:
                self.enter_state("idle")
        elif t < 1.20:
            # Beat 2: Explosive puff-up spring hop! Both cats swell ~1.3x taller with hackles flaring
            u = (t - 0.68) / 0.52
            ease_out = 1.0 - (1.0 - u) ** 3
            recoil = 20.0 * dp * ease_out
            self.x = max(float(self.edge_x0), min(float(self.edge_x1), self.swap_old_x0 - self.swap_old_dir * recoil))
            self.swap_x = self.swap_new_x0 - self.swap_new_dir * (8.0 * dp * ease_out)
            self.swap_old_y_off = -9.0 * dp * math.sin(u * math.pi)
            self.swap_new_y_off = -8.0 * dp * math.sin(max(0.0, (u - 0.1) / 0.9) * math.pi)
            self.dir = self.swap_old_dir
            self.state = "hiss"
            self.frame = min(3, int(u * 4.0))
        elif t < 2.45:
            # Beat 3: Expressive standoff feints (forward paw swipe -> counter step -> tense coil)
            u = (t - 1.20) / 1.25
            old_base = self.swap_old_x0 - self.swap_old_dir * (20.0 * dp)
            new_base = self.swap_new_x0 - self.swap_new_dir * (8.0 * dp)
            if u < 0.38:
                su = u / 0.38
                s_curve = math.sin(su * math.pi)
                new_step = self.swap_new_dir * (12.0 * dp * s_curve)
                old_step = -self.swap_old_dir * (7.0 * dp * s_curve)
                self.swap_new_y_off = -5.5 * dp * s_curve
                self.swap_old_y_off = 0.0
            elif u < 0.74:
                su = (u - 0.38) / 0.36
                s_curve = math.sin(su * math.pi)
                old_step = self.swap_old_dir * (10.0 * dp * s_curve)
                new_step = -self.swap_new_dir * (4.0 * dp * s_curve)
                self.swap_old_y_off = -4.5 * dp * s_curve
                self.swap_new_y_off = 1.5 * dp * s_curve
            else:
                cu = (u - 0.74) / 0.26
                old_step = 0.0
                new_step = -self.swap_new_dir * (6.0 * dp * cu)
                self.swap_new_y_off = 2.5 * dp * math.sin(cu * math.pi)
                self.swap_old_y_off = 0.0
            self.x = max(float(self.edge_x0), min(float(self.edge_x1), old_base + old_step))
            self.swap_x = new_base + new_step
            self.dir = self.swap_old_dir
            self.state = "hiss"
            self.frame = 4 + (int((t - 1.20) * 11.0) % 4)
        elif t < 3.25:
            # Beat 4: New cat decisive pounce lunge; old cat arched backstep hop -> turns tail & flees!
            u = (t - 2.45) / 0.80
            lunge_u = min(1.0, u * 1.48)
            ease = 1.0 - (1.0 - lunge_u) ** 2
            start_nx = self.swap_new_x0 - self.swap_new_dir * (14.0 * dp)
            self.swap_x = start_nx + (self.swap_old_x0 - start_nx) * ease
            self.swap_new_y_off = -16.0 * dp * math.sin(lunge_u * math.pi)

            if u < 0.28:
                bu = u / 0.28
                self.state = "hiss"
                self.frame = max(1, 3 - int(bu * 2.5))
                self.dir = self.swap_old_dir
                self.x += self.swap_old_flee_dir * 86.0 * dp * dt
                self.swap_old_y_off = -10.0 * dp * math.sin(bu * math.pi)
            else:
                if self.state != "crawl":
                    self.enter_state("crawl")
                self.dir = self.swap_old_flee_dir
                flee_u = (u - 0.28) / 0.72
                self.x += self.swap_old_flee_dir * 270.0 * dp * dt
                if flee_u > 0.50:
                    drop_u = (flee_u - 0.50) / 0.50
                    self.swap_old_y_off = 110.0 * dp * (drop_u * drop_u)
                else:
                    self.swap_old_y_off = 0.0
        elif t < 3.70:
            # Beat 5: Victorious new cat smoothly deflates its puffed spine & hackles back to normal!
            self.swap_x = self.swap_old_x0
            self.swap_new_y_off = 0.0
            self.swap_old_y_off = 130.0 * dp
        else:
            # Swap complete!
            self.cfg.breed = self.swap_new_breed
            self.sprites = self.swap_sprites
            self.swap_sprites = None
            self.swap_active = False
            self.x = max(float(self.edge_x0), min(float(self.edge_x1), self.swap_x))
            self.dir = self.swap_new_dir
            self.swap_old_y_off = 0.0
            self.swap_new_y_off = 0.0
            user32.ShowWindow(self.hwnd_swap, SW_HIDE)
            self.enter_state("idle")
            self.next_idle_action = self.now() + 2600
            self.cfg.save()
            if self.panel and self.panel.open_flag:
                self.panel._push()

    def _render_swap_duel(self):
        t = self.swap_t
        dp = self.dpi / 96.0
        # Draw old cat on hwnd_sprite (hide once fallen below screen)
        if t < 3.25:
            sx, sy, sw, sh = self._compute_position()
            sy += int(round(self.swap_old_y_off))
            old_bmp = self._current_bitmap()
            old_bubble = None
            if 0.50 <= t < 1.20:
                old_bubble = self.decor_assets.scaled_bubbles.get("shock")
            elif 1.20 <= t < 2.45:
                old_bubble = self.decor_assets.scaled_bubbles.get("hiss2" if int((t - 1.20) * 2.5) % 2 == 0 else "hiss1")
            elif 2.45 <= t < 2.85:
                old_bubble = self.decor_assets.scaled_bubbles.get("shock")
            if old_bubble:
                bob = int(round(math.sin(t * 15.0) * 3.0 * dp))
                old_bmp, ox, oy = _compose_bubble_above(old_bmp, old_bubble, bob)
                sx += ox
                sy += oy
            user32.ShowWindow(self.hwnd_sprite, SW_SHOWNOACTIVATE)
            self._sprite_visible = True
            self._last_cat_push = None
            self.cat_surf.push_bytes(self.hwnd_sprite, sx, sy, old_bmp.w, old_bmp.h, self._tinted_cat_bgra(old_bmp, ephemeral=bool(old_bubble)))
        else:
            if self._sprite_visible:
                user32.ShowWindow(self.hwnd_sprite, SW_HIDE)
                self._sprite_visible = False
                self._last_cat_push = None

        # Draw new cat on hwnd_swap
        if self.swap_sprites:
            if t < 0.42:
                n_act = "crawl"
                n_idx = int(t * 14.0) % 4
            elif t < 0.68:
                n_act = "tend"
                n_idx = min(3, int((t - 0.42) / 0.26 * 3) + 1)
            elif t < 1.20:
                n_act = "hiss"
                u = max(0.0, (t - 0.72) / 0.48)
                n_idx = min(3, int(u * 4.0))
            elif t < 2.45:
                n_act = "hiss"
                n_idx = 4 + (int((t - 1.20) * 11.0) % 4)
            elif t < 3.25:
                n_act = "hiss"
                n_idx = 4 + (int((t - 2.45) * 12.0) % 4)
            else:
                # Beat 5: Smoothly deflate puffed spine (f04 -> f03 -> f02 -> f01 -> idle)
                ru = (t - 3.25) / 0.45
                if ru < 0.80:
                    n_act = "hiss"
                    n_idx = max(0, 3 - int((ru / 0.80) * 4.0))
                else:
                    n_act = "idle"
                    n_idx = 0

            flip_new = (self.swap_new_dir < 0) and n_act in ("hiss", "crawl", "tend")
            nbmp = self.swap_sprites.frame(n_act, n_idx, flip=flip_new)
            nx = int(round(self.swap_x - nbmp.w / 2.0))
            ny = int(round(self.edge_y - nbmp.h + self.swap_new_y_off))
            new_bubble = None
            if 1.00 <= t < 2.95:
                new_bubble = self.decor_assets.scaled_bubbles.get("hiss1" if int((t - 1.00) * 2.6) % 2 == 0 else "hiss2")
            if new_bubble:
                bob = int(round(math.cos(t * 15.0) * 3.0 * dp))
                nbmp, ox, oy = _compose_bubble_above(nbmp, new_bubble, bob)
                nx += ox
                ny += oy
            user32.ShowWindow(self.hwnd_swap, SW_SHOWNOACTIVATE)
            self.swap_surf.push_bytes(self.hwnd_swap, nx, ny, nbmp.w, nbmp.h, self._tinted_cat_bgra(nbmp, ephemeral=bool(new_bubble)))

    # ---- Window Discovery & Geometry ----
    def _is_our_window(self, hwnd) -> bool:
        return hwnd in (self.hwnd_msg, self.hwnd_sprite, self.hwnd_swap, self.hwnd_garden, self.panel.hwnd if self.panel else None)

    def _is_valid_target(self, hwnd) -> bool:
        if not hwnd or not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
            return False
        if self._is_our_window(hwnd):
            return False
        if user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
            return False
        if (user32.GetWindowLongW(hwnd, GWL_STYLE) & WS_CAPTION) != WS_CAPTION:
            return False
        if is_cloaked(hwnd) or user32.IsIconic(hwnd):
            return False
        r = get_visual_rect(hwnd)
        if not r or (r.right - r.left) < 240 or (r.bottom - r.top) < 60:
            return False
        return True

    def _pick_target(self):
        fg = user32.GetForegroundWindow()
        if self._is_valid_target(fg):
            return fg
        if self._is_valid_target(self.target):
            return self.target
        found = [None]

        @ENUMWINDOWSPROC
        def _cb(h, _lp):
            if self._is_valid_target(h):
                found[0] = h
                return False
            return True

        user32.EnumWindows(_cb, 0)
        return found[0]

    def _set_stay_win(self, hwnd):
        self.stay_win = hwnd
        self.stay_pid = get_window_pid(hwnd) if hwnd else 0
        self.stay_until = (self.now() + 3000) if hwnd else 0
        self.stay_rect = get_visual_rect(hwnd) if hwnd else None

    def _stay_same_window(self) -> bool:
        h = self.stay_win
        if not h or not user32.IsWindow(h) or not user32.IsWindowVisible(h) or user32.IsIconic(h) or is_cloaked(h):
            return False
        if get_window_pid(h) != self.stay_pid:
            return False
        r = get_visual_rect(h)
        if not r or not self.stay_rect:
            return False
        tol = int(24 * self.dpi / 96.0)
        if abs(r.left - self.stay_rect.left) > tol or abs(r.top - self.stay_rect.top) > tol:
            return False
        if abs((r.right - r.left) - (self.stay_rect.right - self.stay_rect.left)) > tol:
            return False
        return True

    def _desk_floor_lift(self) -> int:
        return max(4, int(round(7.0 * self.dpi / 96.0)))

    def _desk_floor_y(self, work_bottom: int) -> int:
        lift = self._desk_floor_lift()
        if self.garden_mode == 1 and self.garden_visible:
            if self.cfg.pond_mode:
                pond_walk = int(round(12.0 * self.dpi / 96.0))
                if pond_walk > lift:
                    lift = pond_walk
            else:
                lawn_h = int(round((8.0 + 6.0 * self.cfg.lawn) * self.dpi / 96.0))
                if lawn_h > lift:
                    lift = lawn_h
        return work_bottom - lift

    def _home_x(self) -> int:
        wa = get_work_area()
        dp = self.dpi / 96.0
        lo = wa.left + int(40 * dp)
        x = wa.right - int(90 * dp)
        tray = user32.FindWindowW("Shell_TrayWnd", None)
        if tray:
            tn = user32.FindWindowExW(tray, None, "TrayNotifyWnd", None)
            if tn:
                tr = RECT()
                if user32.GetWindowRect(tn, ctypes.byref(tr)) and tr.right > tr.left:
                    if tr.top > wa.top + (wa.bottom - wa.top) // 2 and tr.left > (wa.left + wa.right) // 2:
                        x = tr.left - int(68 * dp)
        x = max(lo, min(wa.right - int(30 * dp), x))
        return x

    def _update_edge(self):
        had = self.target is not None
        r = get_visual_rect(self.target) if (self.target and user32.IsWindow(self.target) and user32.IsWindowVisible(self.target) and not user32.IsIconic(self.target)) else None
        has_target = bool(r and (r.right - r.left) >= 120 and (r.bottom - r.top) >= 40)
        dp = self.dpi / 96.0
        no_room = False
        if has_target:
            mon_c = user32.MonitorFromWindow(self.target, MONITOR_DEFAULTTONEAREST)
            mi_c = MONITORINFO()
            mi_c.cbSize = ctypes.sizeof(MONITORINFO)
            if mon_c and user32.GetMonitorInfoW(mon_c, ctypes.byref(mi_c)):
                need = self.garden_mgr.garden_h if self.garden_mgr.garden_h > 0 else int(round(34.0 * dp))
                if r.top - mi_c.rcMonitor.top < need + 2:
                    no_room = True

        if not has_target or no_room:
            wa = get_work_area()
            new_floor = self._desk_floor_y(wa.bottom)
            from_y = float(self.edge_y)
            self.edge_y = new_floor
            self.edge_x0 = wa.left + 40
            self.edge_x1 = wa.right - 40
            self.target_rect = wa
            if not has_target:
                self.target = None
            if had and not no_room:
                self.x = float(self._home_x())
                self.dir = -1
            if no_room and not self.dragging and not self.drop_falling and self.state not in ("drop", "fall") and (new_floor - from_y) > 120.0 * dp:
                self.x = max(float(self.edge_x0), min(float(self.edge_x1), self.x))
                self.drop_cx0 = self.x
                self.drop_cx1 = self.x
                self.drop_y0 = from_y
                self.drop_y1 = float(new_floor)
                self.drop_t = 0.0
                dist = abs(self.drop_y1 - self.drop_y0)
                self.drop_dur = max(0.18, min(0.62, math.sqrt(2.0 * dist / 9000.0)))
                self.enter_state("fall")
                self.drop_falling = True
            return

        self.target_rect = r
        self.edge_y = r.top
        margin = int(16 * dp)
        btn_zone = int(132 * dp)
        self.edge_x0 = r.left + margin
        self.edge_x1 = r.right - margin - btn_zone
        if self.edge_x1 < self.edge_x0 + 20:
            self.edge_x1 = r.right - margin

        mon = user32.MonitorFromWindow(self.target, MONITOR_DEFAULTTONEAREST)
        if mon:
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
                lo = mi.rcMonitor.left + int(8 * dp)
                hi = mi.rcMonitor.right - int(8 * dp)
                self.edge_x0 = max(lo, self.edge_x0)
                self.edge_x1 = max(self.edge_x0, min(hi, self.edge_x1))

        self.x = max(float(self.edge_x0), min(float(self.edge_x1), self.x))

    def _is_covered(self, rect_tuple: tuple[int, int, int, int], win) -> bool:
        now = self.now()
        if not self._zlist or win not in self._zlist or win != self._zlist_target or now - self._zlist_ts > 350:
            z = []

            @ENUMWINDOWSPROC
            def _cb(h, _lp):
                if not user32.IsWindowVisible(h) or is_cloaked(h) or self._is_our_window(h):
                    return True
                if user32.GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
                    return True
                r = get_visual_rect(h)
                if r and r.right > r.left and r.bottom > r.top:
                    z.append(h)
                return True

            user32.EnumWindows(_cb, 0)
            self._zlist = z
            self._zlist_ts = now
            self._zlist_target = win

        idx = self._zlist.index(win) if win in self._zlist else 0
        l, t, r_, b = rect_tuple
        area = max(1, (r_ - l) * (b - t))
        for i in range(idx):
            wr = get_visual_rect(self._zlist[i])
            if not wr:
                continue
            ix0, iy0 = max(l, wr.left), max(t, wr.top)
            ix1, iy1 = min(r_, wr.right), min(b, wr.bottom)
            if ix1 > ix0 and iy1 > iy0:
                if (ix1 - ix0) * (iy1 - iy0) * 100 // area >= 30:
                    return True
        return False

    def _find_edge_below(self, cx: int, cy: int):
        best = [None, 0]

        @ENUMWINDOWSPROC
        def _cb(h, _lp):
            if not user32.IsWindowVisible(h) or user32.IsIconic(h) or is_cloaked(h) or self._is_our_window(h):
                return True
            if user32.GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
                return True
            r = get_visual_rect(h)
            if not r or r.right <= r.left or r.bottom <= r.top:
                return True
            if cx < r.left + 8 or cx > r.right - 8:
                return True
            if r.top < cy - 6:
                return True
            if best[0] is None or r.top < best[1]:
                best[0], best[1] = h, r.top
            return True

        user32.EnumWindows(_cb, 0)
        return best[0], best[1]

    def _find_window_at_column(self, cx: int, max_top: int):
        dp = self.dpi / 96.0
        for band in (110, 220, 340, 70):
            py = max_top - int(band * dp)
            if py < 40:
                continue
            h = user32.WindowFromPoint(POINT(cx, py))
            if not h:
                continue
            h = user32.GetAncestor(h, GA_ROOT)
            if not self._is_valid_target(h):
                continue
            r = get_visual_rect(h)
            if r and (r.left - 2 <= cx <= r.right + 2) and r.top < max_top:
                return h
        return None

    def _find_nearest_window(self, cx: int, max_top: int):
        best = [None, 10 ** 9]

        @ENUMWINDOWSPROC
        def _cb(h, _lp):
            if not self._is_valid_target(h):
                return True
            r = get_visual_rect(h)
            if not r or r.top >= max_top:
                return True
            d = min(abs(r.left - cx), abs(r.right - cx))
            if best[0] is None or d < best[1]:
                best[0], best[1] = h, d
            return True

        user32.EnumWindows(_cb, 0)
        return best[0]

    def _plan_climb_side(self, hw, want_left: bool):
        if not hw or not user32.IsWindow(hw):
            return None
        hr = get_visual_rect(hw)
        if not hr:
            return None
        dp = self.dpi / 96.0
        ww = max(self.sprites.wall_w if self.sprites else 0, int(64 * dp))
        wa = get_work_area()
        room_l = (hr.left - ww - 3 >= wa.left)
        room_r = (hr.right + ww + 3 <= wa.right)
        left = want_left
        if left and not room_l and room_r:
            left = False
        elif not left and not room_r and room_l:
            left = True
        elif not room_l and not room_r:
            diff = (hr.left - wa.left) - (wa.right - hr.right)
            if abs(diff) > 8 * dp:
                left = diff > 0
            else:
                left = abs(self.x - hr.left) <= abs(self.x - hr.right)

        grip_in = max(2, min(ww - 2, int(round(ww * 0.085))))
        off = (ww - grip_in) if left else grip_in
        paw_x = (hr.left - 1.0 * dp) if left else (hr.right + 1.0 * dp)
        sx = paw_x - off + ww / 2.0
        sx = max(wa.left + 3 * dp, min(wa.right - 3 * dp, sx))
        return sx, left

    def _raise_stack(self):
        base = HWND_TOPMOST if (self.dragging or not self.target or self.garden_mode == 1 or self.swap_active) else self.target
        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
        if self.hwnd_garden and self.garden_visible:
            if self.pour_front:
                user32.SetWindowPos(self.hwnd_sprite, base, 0, 0, 0, 0, flags)
                user32.SetWindowPos(self.hwnd_garden, self.hwnd_sprite, 0, 0, 0, 0, flags)
            else:
                user32.SetWindowPos(self.hwnd_garden, base, 0, 0, 0, 0, flags)
                user32.SetWindowPos(self.hwnd_sprite, self.hwnd_garden, 0, 0, 0, 0, flags)
        else:
            user32.SetWindowPos(self.hwnd_sprite, base, 0, 0, 0, 0, flags)
        if self.swap_active and self.hwnd_swap:
            user32.SetWindowPos(self.hwnd_swap, HWND_TOPMOST, 0, 0, 0, 0, flags)
        self.last_raise = self.now()

    def _set_pour_front(self, on: bool):
        if self.pour_front == on:
            return
        self.pour_front = on
        self._raise_stack()

    def enter_state(self, s: str):
        if self.state == s and self.frame == 0:
            return
        if s in ("wall", "ledge", "land", "leap") and self.state != s:
            if self.state in ("wall", "ledge", "leap"):
                self.xf_prev = self._current_bitmap()
                self.xf_t = 0.0
            else:
                self.xf_prev = None
                self.xf_t = 1.0
        self.state = s
        self.frame = 0
        self.frame_acc = 0.0

    def _current_bitmap(self) -> Bitmap:
        flip = False
        if self.state in ("crawl", "stretch", "groom", "play", "yawn", "hiss", "loaf", "knead", "scratch", "birdwatch", "roll", "harvest", "fertilize", "splash", "fish") and self.dir < 0:
            flip = True
        elif self.state in ("wall", "leap", "ledge") and self.climb_mirror:
            flip = True
        return self.sprites.frame(self.state, self.frame, flip=flip)

    def _compute_position(self):
        b = self._current_bitmap()
        x = int(round(self.x - b.w / 2.0))
        if self.force_y_active:
            y = self.forced_foot_y - b.h
        elif ACTION_DEFS[self.state]["anchor"] == 1:
            y = self.edge_y
        else:
            y = self.edge_y - b.h

        mon = user32.MonitorFromPoint(POINT(x + b.w // 2, y + b.h // 2), MONITOR_DEFAULTTONEAREST)
        if mon:
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
                x = max(mi.rcMonitor.left, min(mi.rcMonitor.right - b.w, x))
                y = max(mi.rcMonitor.top, min(mi.rcMonitor.bottom - b.h, y))
        return x, y, b.w, b.h

    def _cursor_on_cat(self, cx: int, cy: int) -> bool:
        sx, sy, sw, sh = self._compute_position()
        px, py = cx - sx, cy - sy
        if px < 0 or py < 0 or px >= sw or py >= sh:
            return False
        b = self._current_bitmap()
        if b.w != sw or b.h != sh:
            return False
        return int(b.alpha[py, px]) > 24

    def _cursor_in_cat_box(self, cx: int, cy: int, pad: int) -> bool:
        sx, sy, sw, sh = self._compute_position()
        return (sx - pad <= cx <= sx + sw + pad) and (sy - pad <= cy <= sy + sh + pad)

    def _choose_idle_action(self):
        if self.job or self.hovering or self.pet_kind or self.swap_active or self.walk_home:
            return
        now = self.now()
        if not self.target and self.go_home_at:
            self.next_idle_action = now + 800
            return
        if self.state in ("rest", "loaf", "knead"):
            self.next_idle_action = now + random.randint(3500, 7500)
            return
        if self.state == "sleep":
            self.next_idle_action = now + random.randint(3000, 6000)
            return
        if self.busy > 38.0 and now >= self.rush_until:
            self.busy = 0.0
            self._sleep_after_yawn = True
            self.sleep_until = now + random.randint(9000, 20000)
            self.enter_state("yawn")
            self.next_idle_action = self.sleep_until + 2000
            return
        if now < self.rush_until:
            jw = self.job_win if (self.job_win and user32.IsWindow(self.job_win)) else self.target
            ga = self.garden_mgr.gardens.get(jw)
            if ga and any(p.water < 0.30 for p in ga.plants):
                self.next_idle_action = now + 1200
                return

        lush_grass = self.cfg.lawn >= 0.45
        snow_on = self.cfg.snow_enabled
        choices = [
            ("crawl", 26),
            ("loaf", 14),
            ("knead", 15 if lush_grass else 9),
            ("groom", 10),
            ("scratch", 8),
            ("birdwatch", 15 if snow_on else 10),
            ("roll", 11 if lush_grass else 7),
            ("play", 12 if snow_on else 8),
            ("stretch", 6),
            ("yawn", 5),
            ("tend", 8),
            ("water", 6),
            ("rest", 6),
            ("idle", 4),
        ]
        act = random.choices([c[0] for c in choices], weights=[c[1] for c in choices], k=1)[0]
        if act == "loaf":
            self.enter_state("loaf")
            self.loaf_until = now + random.randint(5500, 10500)
            self.next_idle_action = self.loaf_until + 2000
        elif act == "knead":
            self.enter_state("knead")
            self.knead_until = now + random.randint(2400, 4600)
            self.next_idle_action = self.knead_until + 2000
        elif act == "rest":
            self.enter_state("rest")
            self.rest_until = now + random.randint(5000, 12000)
            self.next_idle_action = self.rest_until + 3000
        else:
            if act in ("birdwatch", "play", "roll"):
                self.dir = random.choice((-1, 1))
            if act == "yawn":
                self._sleep_after_yawn = False
            self.enter_state(act)
            self.next_idle_action = now + random.randint(4000, 9000)

    def _water_stand_dx(self) -> int:
        bmps = self.sprites.actions.get("water", [])
        if not bmps:
            return 0
        return int(round((0.89 - 0.5) * bmps[0].w))

    def _water_spout(self) -> tuple[int, int]:
        bmps = self.sprites.actions.get("water", [])
        if not bmps:
            return 0, 0
        b = bmps[0]
        return int(round((0.89 - 0.5) * b.w)), int(round(0.28 * b.h))

    def _fert_stand_dx(self) -> int:
        bmps = self.sprites.actions.get("fertilize", [])
        if not bmps:
            return int(round(20 * self.dpi / 96.0))
        return int(round(0.32 * bmps[0].w))

    def _fert_spout(self) -> tuple[int, int]:
        bmps = self.sprites.actions.get("fertilize", [])
        if not bmps:
            return 0, 0
        b = bmps[0]
        return (1 if self.dir >= 0 else -1) * int(round(0.32 * b.w)), int(round(0.25 * b.h))

    def _update_garden(self, dt: float):
        if not self.hwnd_garden:
            return
        if self.paused:
            self._hide_garden()
            return

        def can_host(h):
            return bool(h and user32.IsWindow(h) and user32.IsWindowVisible(h) and not user32.IsIconic(h) and not is_cloaked(h))

        if self.job and self.job_win and (not self.target or self.job_win == self.target) and can_host(self.job_win):
            gw = self.job_win
        else:
            if self.job_win and self.target and self.job_win != self.target:
                self.job = 0
                self.job_plant = -1
                self.job_win = None
                self._set_pour_front(False)
            if self.garden_win and not can_host(self.garden_win):
                self.garden_win = None
            if can_host(self.target):
                self.garden_win = self.target
            gw = self.target if can_host(self.target) else self.garden_win

        if not gw or not can_host(gw):
            gw = None

        dp = self.dpi / 96.0
        # Following reference repo: maximized/top-snapped windows have no room above title bar -> drop garden to taskbar top!
        if gw:
            rr = get_visual_rect(gw)
            m2 = user32.MonitorFromWindow(gw, MONITOR_DEFAULTTONEAREST)
            mi2 = MONITORINFO()
            mi2.cbSize = ctypes.sizeof(MONITORINFO)
            need = self.garden_mgr.garden_h if self.garden_mgr.garden_h > 0 else int(round(34.0 * dp))
            if rr and m2 and user32.GetMonitorInfoW(m2, ctypes.byref(mi2)) and (rr.top - mi2.rcMonitor.top) < (need + 2):
                gw = None
                self._update_edge()

        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        on_taskbar = False
        if gw:
            r = get_visual_rect(gw)
            if not r or (r.right - r.left) < 140:
                self._hide_garden()
                return
            mon = user32.MonitorFromWindow(gw, MONITOR_DEFAULTTONEAREST)
            if not mon or not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
                self._hide_garden()
                return
            x0 = max(r.left, mi.rcMonitor.left)
            x1 = min(r.right, mi.rcMonitor.right)
            top_y = r.top
        else:
            mon = user32.MonitorFromPoint(POINT(int(self.x), int(self.edge_y)), MONITOR_DEFAULTTONEAREST)
            if not mon:
                mon = user32.MonitorFromPoint(POINT(0, 0), MONITOR_DEFAULTTONEAREST)
            if not mon or not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
                self._hide_garden()
                return
            on_taskbar = True
            x0 = mi.rcWork.left
            x1 = mi.rcWork.right
            top_y = mi.rcWork.bottom
            gw = user32.GetShellWindow() or user32.GetDesktopWindow()

        if x1 - x0 < 100 or not gw:
            self._hide_garden()
            return
        self.garden_host = gw

        eff_phase, eff_weather = self._current_env()
        xmas_mode = self.cfg.christmas_tree or (eff_weather == "snow") or self.cfg.christmas_outfit
        g = self.garden_mgr.ensure_garden(gw, self.now(), xmas_mode, lambda h: bool(user32.IsWindow(h)))
        w_dip = int((x1 - x0) * 96 / self.dpi)
        if g.width_dip == 0 or self.force_layout or abs(g.width_dip - w_dip) > 80:
            self.garden_mgr.layout_garden(g, w_dip, self.cfg.density, xmas_mode)
            self.force_layout = False
        self.garden_mgr.advance(g, dt, self.now())

        W = x1 - x0
        H = self.garden_mgr.garden_h
        if not on_taskbar and top_y - H < mi.rcMonitor.top + 2:
            self._hide_garden()
            return

        self.garden_mgr.g_x0 = x0
        self.garden_mgr.g_strip_w = W
        self.garden_mgr.left_pad = int(22 * dp)
        btn_w = int((168 if self.cfg.christmas_tree else 118) * dp)
        self.garden_mgr.band_w = W - self.garden_mgr.left_pad - btn_w
        if self.garden_mgr.band_w < 40:
            self.garden_mgr.left_pad = int(10 * dp)
            self.garden_mgr.band_w = max(10, W - self.garden_mgr.left_pad - 10)

        self.garden_top_y = top_y
        if not on_taskbar and not self.dragging and self._is_covered((x0, top_y - H, x1, top_y), gw):
            self._hide_garden()
            return

        prev_mode = self.garden_mode
        want_mode = 1 if on_taskbar else 0
        if want_mode != self.garden_mode:
            self.garden_mode = want_mode
            self.garden_fade_k = 0.0
        if self.garden_fade_k < 1.0:
            self.garden_fade_k = min(1.0, self.garden_fade_k + dt / 0.42)

        sdx, sup = self._fert_spout() if self.job == 8 else self._water_spout()
        cat_on_sill = ((self.target == gw) or on_taskbar) and not self.dragging and not self.drop_falling and not self.climb_up and not self.ledge_up
        cat_moving = cat_on_sill and (self.state in ("crawl", "land", "leap") or self.swap_active)
        bgra_arr = self.garden_mgr.render_strip(
            g, W, H, self.dpi, self.cfg.lawn,
            self.cfg.christmas_tree, self.cfg.snow_enabled, dt,
            self.job, self.job_plant, self.frame, self.x, sdx, sup,
            cat_on_sill=cat_on_sill, cat_moving=cat_moving,
            pond_mode=self.cfg.pond_mode,
            time_phase=eff_phase, weather=eff_weather,
            fade_k=self.garden_fade_k, as_array=True,
        )
        self.garden_surf.push_bytes(self.hwnd_garden, x0, top_y - H, W, H, bgra_arr)
        need_raise = (not self.garden_visible) or (gw != self._last_garden_hwnd) or (want_mode != prev_mode)
        self._last_garden_hwnd = gw
        if not self.garden_visible:
            user32.ShowWindow(self.hwnd_garden, SW_SHOWNOACTIVATE)
            self.garden_visible = True
            self._raise_stack()
        elif need_raise:
            self._raise_stack()

    def _hide_garden(self):
        if self.garden_visible:
            user32.ShowWindow(self.hwnd_garden, SW_HIDE)
            self.garden_visible = False

    def _switch_to_target(self, new_target, pnow: float, garden_interval: float, enter_climb: bool = True):
        """Attach cat & garden strip cleanly to new_target in a single atomic transition."""
        self._set_stay_win(None)
        self.target = new_target
        self.garden_win = new_target
        self.job = 0
        self.job_plant = -1
        self.job_win = None
        self._set_pour_front(False)
        self._zlist = []
        self._zlist_ts = 0
        self._zlist_target = None
        self._update_edge()
        if enter_climb and not self.dragging and not self.drop_falling and self.state != "drop":
            self.enter_state("climb")
            self.x = float((self.edge_x0 + self.edge_x1) // 2)
        dpi = get_monitor_dpi(self.target)
        if dpi != self.dpi:
            self.dpi = dpi
            self.apply_scales()
        self.last_garden_perf = pnow
        self._update_garden(garden_interval)
        self._raise_stack()

    def _tick(self):
        now = self.now()
        pnow = time.perf_counter()
        if not self.last_tick_perf:
            self.last_tick_perf = pnow
        dt = min(0.2, max(0.001, pnow - self.last_tick_perf))
        self.last_tick_perf = pnow
        garden_interval = 1.0 / max(30, self.cfg.fps)
        if self.xf_t < 1.0:
            self.xf_t = min(1.0, self.xf_t + dt / self.xf_dur)

        if self.paused:
            if self._sprite_visible:
                user32.ShowWindow(self.hwnd_sprite, SW_HIDE)
                self._sprite_visible = False
                self._last_cat_push = None
            user32.ShowWindow(self.hwnd_swap, SW_HIDE)
            self._hide_garden()
            return

        if self.cfg.weather_mode == "auto":
            self.weather_client.maybe_poll()
        if self.panel and self.panel.open_flag:
            snap = self.weather_client.snapshot()
            env_sig = (snap["fetching"], snap["has_live"], snap["weather"], resolve_time_phase(self.cfg.time_mode), self.cfg.time_mode, self.cfg.weather_mode)
            if env_sig != self._last_env_sig:
                self._last_env_sig = env_sig
                self.panel._push()

        # Target window polling (matching reference window-gardener StaySameWindow + PickTarget logic)
        if not self.swap_active and now - self.last_target_check > 250 and now >= self.target_hold_until and not self.walk_home and not self.climb_up:
            self.last_target_check = now
            t = self._pick_target()
            if not t:
                self._update_edge()
            elif not self.target:
                if self.stay_win and (not self._stay_same_window() or now > self.stay_until):
                    self._set_stay_win(None)
                if t != self.stay_win:
                    self._switch_to_target(t, pnow, garden_interval, enter_climb=True)
                else:
                    self._update_edge()
            elif t != self.target:
                self._switch_to_target(t, pnow, garden_interval, enter_climb=True)
            else:
                self._update_edge()
                dpi = get_monitor_dpi(self.target)
                if dpi != self.dpi:
                    self.dpi = dpi
                    self.apply_scales()

        # Cat-Swap Duel takes priority while active
        if self.swap_active:
            self._update_swap_duel(dt)
            if pnow - self.last_garden_perf >= garden_interval * 0.9:
                gdt = min(0.2, pnow - self.last_garden_perf) if self.last_garden_perf else garden_interval
                self.last_garden_perf = pnow
                self._update_garden(gdt)
            if self.swap_active:
                self._render_swap_duel()
                return

        # Mouse drag & right-click panel trigger
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        cx, cy = pt.x, pt.y
        lbtn = (user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0
        if not self.dragging and lbtn and not self.prev_lbtn:
            if self._cursor_on_cat(cx, cy):
                self.dragging = True
                self.drop_falling = False
                self.job = 0
                self.job_plant = -1
                self.job_win = None
                self._set_pour_front(False)
                self.enter_state("hold")
                self._raise_stack()
        self.prev_lbtn = lbtn

        rbtn = (user32.GetAsyncKeyState(VK_RBUTTON) & 0x8000) != 0
        if not self.dragging and rbtn and not self.prev_rbtn:
            if self._cursor_on_cat(cx, cy):
                if self.panel.open_flag:
                    self.panel.close()
                else:
                    sx, sy, sw, sh = self._compute_position()
                    tgt = self.job_win if (self.job_win and user32.IsWindow(self.job_win)) else (self.target or self.garden_win)
                    self.panel.open_near(sx, sy, sw, sh, self.dpi, tgt)
        self.prev_rbtn = rbtn

        dp = self.dpi / 96.0
        if self.dragging:
            self.state = "hold"
            self.edge_y = cy + int(10 * dp)
            self.x = float(cx)
            if not lbtn:
                self.dragging = False
                self.force_y_active = False
                hx, hy, hw, hh = self._compute_position()
                self.drop_cx0 = hx + hw / 2.0
                self.drop_y0 = float(hy + hh)
                land, land_top = self._find_edge_below(cx, cy)
                if land:
                    self.target = land
                    self._set_stay_win(None)
                    self.edge_y = land_top
                    self._update_edge()
                else:
                    wa = get_work_area()
                    self.target = None
                    stay_h = self.garden_win if (self.garden_win and user32.IsWindow(self.garden_win) and not user32.IsIconic(self.garden_win)) else self._pick_target()
                    self._set_stay_win(stay_h)
                    self.edge_y = self._desk_floor_y(wa.bottom)
                    self.edge_x0 = wa.left + 40
                    self.edge_x1 = wa.right - 40
                self.x = max(float(self.edge_x0), min(float(self.edge_x1), self.x))
                self.drop_cx1 = self.x
                self.drop_y1 = float(self.edge_y)
                self.drop_t = 0.0
                dist = abs(self.drop_y1 - self.drop_y0)
                self.drop_dur = max(0.18, min(0.62, math.sqrt(2.0 * dist / 9000.0)))
                self.enter_state("fall")
                self.drop_falling = True
                self.target_hold_until = now + 2500
                self.go_home_at = 0
                self.walk_home = False
                self.climb_up = False

        # Advance sprite frames
        adef = ACTION_DEFS[self.state]
        self.frame_acc += dt * 1000.0
        fr = adef["frame_ms"]
        while self.frame_acc >= fr:
            self.frame_acc -= fr
            if self.frame < adef["frames"] - 1:
                self.frame += 1
            elif adef["loop"]:
                self.frame = 0
            elif self.state == "yawn" and self._sleep_after_yawn:
                self._sleep_after_yawn = False
                self.enter_state("sleep")
                break
            else:
                self.enter_state("idle")
                break

        # Hover / Petting
        ptr_on = False
        if not self.dragging and not self.drop_falling and not self.climb_up:
            ptr_on = self._cursor_in_cat_box(cx, cy, int(22 * dp)) if self.hovering else self._cursor_on_cat(cx, cy)

        if ptr_on:
            if not self.hovering:
                self.hovering = True
                self.hover_start = now
                if self.state not in ("pet1", "pet2"):
                    self.enter_state("idle")
                self.pet_kind = 0
                self.next_idle_action = now + 8000
                if self.job:
                    self.job = 0
                    self.job_plant = -1
            else:
                self.next_idle_action = now + 8000
                if self.pet_kind == 0 and now - self.hover_start > 280:
                    self.alt_pet += 1
                    self.pet_kind = 2 if (self.alt_pet % 3 == 2) else 1
                    self.enter_state("pet1" if self.pet_kind == 1 else "pet2")
                    self.pet_until = now + random.randint(1000, 2500)
                elif self.pet_kind and now >= self.pet_until:
                    self.pet_kind = 2 if self.pet_kind == 1 else 1
                    self.enter_state("pet1" if self.pet_kind == 1 else "pet2")
                    self.pet_until = now + random.randint(1000, 2500)
        elif self.hovering and not self.dragging and not self.drop_falling and not self.climb_up:
            self.hovering = False
            self.pet_kind = 0
            # Real cat habit: contented kneading or belly-roll after nice petting!
            if now - self.hover_start > 900 and random.randint(0, 9) < 5:
                if random.randint(0, 1) == 0:
                    self.enter_state("knead")
                    self.knead_until = now + random.randint(2400, 4200)
                    self.next_idle_action = self.knead_until + 2000
                else:
                    self.enter_state("roll")
                    self.next_idle_action = now + random.randint(3500, 7000)
            else:
                self.enter_state("idle")
                self.next_idle_action = now + random.randint(2000, 4500)
        elif self.hovering and not self.dragging:
            self.hovering = False
            self.pet_kind = 0

        # Idle/walk behavior
        if not self.dragging:
            if self.state == "sleep" and now >= self.sleep_until:
                self.enter_state("stretch" if random.randint(0, 9) < 7 else "idle")
                self.next_idle_action = now + random.randint(3500, 7000)
            elif self.state == "rest" and now >= self.rest_until:
                self.enter_state("stretch" if random.randint(0, 9) < 6 else "idle")
                self.next_idle_action = now + random.randint(3500, 7500)
            elif self.state == "knead" and now >= self.knead_until:
                # Real cat habit: knead a comfy spot, then tuck into a cat loaf or rest!
                follow = random.randint(0, 9)
                if follow < 5:
                    self.enter_state("loaf")
                    self.loaf_until = now + random.randint(5500, 9500)
                    self.next_idle_action = self.loaf_until + 2000
                elif follow < 8:
                    self.enter_state("rest")
                    self.rest_until = now + random.randint(5000, 10000)
                    self.next_idle_action = self.rest_until + 2500
                else:
                    self.enter_state("idle")
                    self.next_idle_action = now + random.randint(3000, 6000)
            elif self.state == "loaf" and now >= self.loaf_until:
                self.enter_state("stretch" if random.randint(0, 9) < 5 else "idle")
                self.next_idle_action = now + random.randint(3500, 7000)
            if self.state == "crawl" and not self.hovering and not self.climb_up and not self.walk_home:
                spd_mul = 1.95 if self.job in (9, 11) else 1.0
                self.x += self.dir * self.walk_speed * spd_mul * dp * dt
                if self.x >= self.edge_x1:
                    self.x = float(self.edge_x1)
                    self.dir = -1
                if self.x <= self.edge_x0:
                    self.x = float(self.edge_x0)
                    self.dir = 1
            elif self.state == "idle" and now > self.next_idle_action and not self.walk_home:
                self._choose_idle_action()

        # Return-to-window climb chain
        if not self.dragging and not self.drop_falling and not self.climb_up and not self.target:
            if self.go_home_at and now >= self.go_home_at:
                hw = self._find_window_at_column(int(self.x), self.edge_y - int(6 * dp))
                if not hw:
                    hw = self._find_nearest_window(int(self.x), self.edge_y - int(6 * dp))
                self.home_win = hw
                if hw:
                    hr = get_visual_rect(hw)
                    if hr:
                        want_left = abs(self.x - hr.left) <= abs(self.x - hr.right)
                        plan = self._plan_climb_side(hw, want_left)
                    else:
                        plan = None
                    if plan:
                        self.side_x, self.climb_want_left = plan
                        self.climb_replan_at = now + 220
                        self.walk_home = True
                        self.go_home_at = 0
                    else:
                        self.go_home_at = now + 1500
                else:
                    self.go_home_at = now + 1800

            if self.walk_home:
                if not self.home_win or not self._is_valid_target(self.home_win):
                    # Target disappeared while walking back -> re-pick immediately
                    self.walk_home = False
                    self.home_win = None
                    self.go_home_at = now
                else:
                    if now >= self.climb_replan_at:
                        self.climb_replan_at = now + 220
                        plan = self._plan_climb_side(self.home_win, self.climb_want_left)
                        if plan:
                            # Keep side stable unless room completely vanished; update x smoothly
                            self.side_x, self.climb_want_left = plan
                    d = self.side_x - self.x
                    snap_thresh = max(9.0 * dp, self.walk_speed * 1.65 * dp * dt * 1.5)
                    if abs(d) > snap_thresh:
                        if not self.hovering:
                            if self.state != "crawl":
                                self.enter_state("crawl")
                            self.dir = 1 if d > 0 else -1
                            prev_x = self.x
                            wa = get_work_area()
                            step = self.dir * self.walk_speed * 1.65 * dp * dt
                            self.x = max(float(wa.left + 2 * dp), min(float(wa.right - 2 * dp), self.x + step))
                            if (prev_x - self.side_x) * (self.x - self.side_x) <= 0:
                                self.x = self.side_x
                    if abs(self.side_x - self.x) <= snap_thresh:
                        hr = get_visual_rect(self.home_win)
                        if not hr:
                            self.walk_home = False
                            self.home_win = None
                            self.go_home_at = now + 400
                        else:
                            self.walk_home = False
                            self.climb_up = True
                            self.climb_t = 0.0
                            self.climb_y0 = float(self.edge_y)
                            self.climb_y1 = float(hr.top + self.sprites.wall_top_paw_drop)
                            self.climb_grab_y = min(float(hr.bottom), self.climb_y0)
                            self.climb_leap = 0.45 if (self.climb_y0 - self.climb_grab_y) > 18 * dp else 0.0
                            dy = abs(self.climb_y1 - self.climb_grab_y)
                            self.climb_dur = 0.42 + dy / (215.0 * dp)
                            self.climb_mirror = not self.climb_want_left
                            inset = int(26 * dp)
                            self.climb_land_x = float(hr.left + inset) if self.climb_want_left else float(hr.right - inset)
                            self.climb_ledge_y = float(hr.top)
                            self.x = self.side_x
                            self.climb_replan_at = now + 220
                            self.enter_state("leap" if self.climb_leap > 0 else "wall")

        if self.climb_up:
            if now >= self.climb_replan_at and self.home_win:
                self.climb_replan_at = now + 200
                plan = self._plan_climb_side(self.home_win, self.climb_want_left)
                if plan:
                    fresh, fresh_left = plan
                    if fresh_left != self.climb_want_left:
                        self.climb_want_left = fresh_left
                        self.climb_mirror = not fresh_left
                    hr2 = get_visual_rect(self.home_win)
                    if hr2:
                        self.climb_y1 = float(hr2.top + self.sprites.wall_top_paw_drop)
                        self.climb_grab_y = min(float(hr2.bottom), self.climb_y0)
                        self.climb_ledge_y = float(hr2.top)
                        inset = int(26 * dp)
                        self.climb_land_x = float(hr2.left + inset) if fresh_left else float(hr2.right - inset)
                    if abs(fresh - self.side_x) > 0.6:
                        self.side_x += (fresh - self.side_x) * 0.4

            self.climb_t += dt
            if self.climb_t < self.climb_leap:
                t0 = 0.12
                u = 0.0 if self.climb_t < t0 else min(1.0, (self.climb_t - t0) / max(0.05, self.climb_leap - t0))
                e = 1.0 - (1.0 - u) ** 3
                self.force_y_active = True
                self.forced_foot_y = int(round(self.climb_y0 + (self.climb_grab_y - self.climb_y0) * e))
                lep_corr = float(self.sprites.leap_near_pad - self.sprites.wall_near_pad)
                self.x = self.side_x + (-lep_corr if self.climb_mirror else lep_corr)
            else:
                if self.state != "wall":
                    self.enter_state("wall")
                ct = self.climb_t - self.climb_leap
                p = min(1.0, ct / self.climb_dur if self.climb_dur > 0 else 1.0)
                foot = self.climb_grab_y + (self.climb_y1 - self.climb_grab_y) * p
                self.force_y_active = True
                nf = max(1, len(self.sprites.actions["wall"]))
                ms = ACTION_DEFS["wall"]["frame_ms"]
                fph = (self.frame + self.frame_acc / ms) / nf
                bob = 3.4 * dp * math.sin(6.2831853 * fph * 2.0)
                sway = 0.5 * dp * math.sin(6.2831853 * fph * 2.0 - 1.2)
                self.forced_foot_y = int(round(foot + bob))
                self.x = self.side_x + sway
                if p >= 1.0:
                    self.climb_up = False
                    self.ledge_up = True
                    self.ledge_t = 0.0
                    self.ledge_dur = 0.92
                    ldx = (self.sprites.ledge_w - self.sprites.wall_w) / 2.0 - (self.sprites.ledge_near_pad - self.sprites.wall_near_pad)
                    self.ledge_x0 = (self.x + ldx) if self.climb_mirror else (self.x - ldx)
                    self.xf_prev = self._current_bitmap()
                    self.xf_t = 0.0
                    self.enter_state("ledge")

        if self.ledge_up:
            self.ledge_t += dt
            t = min(1.0, self.ledge_t / self.ledge_dur if self.ledge_dur > 0 else 1.0)
            k_drop = (0.72, 0.55, 0.40, 0.21, 0.08, 0.01)
            nf = len(self.sprites.actions["ledge"])
            lh = self.sprites.actions["ledge"][0].h if nf else 0
            fi = t * (nf - 1)
            i0 = max(0, min(nf - 2, int(fi)))
            du = fi - i0
            self.force_y_active = True
            self.forced_foot_y = int(round(self.climb_ledge_y + lh * (k_drop[i0] + (k_drop[i0 + 1] - k_drop[i0]) * du)))
            xt = max(0.0, min(1.0, (t - 0.30) / 0.70))
            xt = xt * xt * (3.0 - 2.0 * xt)
            self.x = self.ledge_x0 + (self.climb_land_x - self.ledge_x0) * xt
            if t >= 1.0:
                self.ledge_up = False
                self.force_y_active = False
                hw = self.home_win
                self.home_win = None
                self._switch_to_target(hw, pnow, garden_interval, enter_climb=False)
                self.x = max(float(self.edge_x0), min(float(self.edge_x1), self.climb_land_x))
                self.xf_prev = self._current_bitmap()
                self.xf_t = 0.0
                self.enter_state("idle")
                self.target_hold_until = now + 1200

        if self.pour_front and self.job not in (1, 2, 5, 6, 7, 8, 9, 10, 11, 12):
            self._set_pour_front(False)

        if self.state in ("tend", "water", "crawl", "harvest", "fertilize", "splash", "fish"):
            self.busy += dt
        elif self.busy > 0:
            self.busy = max(0.0, self.busy - dt * 0.08)

        # Gardener / Pond Cat AI
        if not self.dragging and not self.drop_falling and not self.walk_home and not self.climb_up and not self.ledge_up:
            if self.job and self.job_win and (not user32.IsWindow(self.job_win) or not user32.IsWindowVisible(self.job_win) or user32.IsIconic(self.job_win)):
                self.job = 0
                self.job_plant = -1
                self.job_win = None
                self._set_pour_front(False)

            jw = self.job_win if (self.job_win and user32.IsWindow(self.job_win)) else self.target
            ga = self.garden_mgr.gardens.get(jw)
            if ga and self.cfg.pond_mode:
                if self.garden_mgr.g_strip_w > 0 and self.garden_host == jw:
                    pond_w_dip = int(self.garden_mgr.g_strip_w * 96 / max(1, self.dpi))
                elif ga.width_dip > 0:
                    pond_w_dip = ga.width_dip
                else:
                    pond_w_dip = max(300, int((self.edge_x1 - self.edge_x0) * 96 / max(1, self.dpi)))
                self.garden_mgr.ensure_pond_fish(ga, pond_w_dip)
                if self.job == 0 and now >= self.next_job_time and not self.hovering and self.state in ("idle", "crawl"):
                    fi = self.garden_mgr.catchable_fish(ga)
                    if fi >= 0 and random.randint(0, 99) < 62:
                        self.job = 9
                        self.job_plant = fi
                        self.job_win = jw
                        self._set_pour_front(True)
                    elif ga.fishes:
                        self.job = 11
                        self.job_plant = random.randint(0, len(ga.fishes) - 1)
                        self.job_win = jw
                        self._set_pour_front(True)
                if self.job in (9, 11) and 0 <= self.job_plant < len(ga.fishes):
                    fx = self.garden_mgr.fish_world_x(ga, self.job_plant, self.x)
                    goal = fx - (22.0 * dp if self.job == 9 else 0.0)
                    goal = max(float(self.edge_x0), min(float(self.edge_x1), goal))
                    d = goal - self.x
                    if abs(d) > int(7 * dp):
                        if self.state != "crawl":
                            self.enter_state("crawl")
                        self.dir = 1 if d > 0 else -1
                    else:
                        if self.job == 9:
                            self.dir = 1 if fx >= self.x else -1
                            self.enter_state("fish")
                            self.job_end = now + 1110
                            self.job = 10
                        else:
                            self.enter_state("splash")
                            self.job_end = now + 750
                            self.job = 12
                elif self.job in (10, 12) and now >= self.job_end:
                    if 0 <= self.job_plant < len(ga.fishes):
                        f_obj = ga.fishes[self.job_plant]
                        if self.job == 10:
                            f_obj.caught = max(f_obj.caught, 1.2)
                        else:
                            self.garden_mgr.pond_splash_x = self.garden_mgr.fish_world_x(ga, self.job_plant, self.x) - self.garden_mgr.g_x0
                            f_obj.scared = max(f_obj.scared, 0.65)
                    self.job = 0
                    self.job_plant = -1
                    self.job_win = None
                    self._set_pour_front(False)
                    self.enter_state("idle")
                    self.next_job_time = now + (random.randint(900, 1800) if now < self.rush_until else random.randint(2400, 5200))
            elif ga and ga.plants:
                if self.job == 0 and now >= self.next_job_time and not self.hovering and self.state in ("idle", "crawl"):
                    th = self.garden_mgr.thirstiest_plant(ga)
                    if th >= 0:
                        self.job = 1
                        self.job_plant = th
                        self.job_win = jw
                        self._set_pour_front(True)
                    else:
                        fr = self.garden_mgr.ripe_fruit_plant(ga, now)
                        fe = self.garden_mgr.fertilizable_plant(ga)
                        if fr >= 0 and random.randint(0, 99) < 34:
                            self.job = 5
                            self.job_plant = fr
                            self.job_win = jw
                            self._set_pour_front(True)
                        elif fe >= 0 and random.randint(0, 99) < 36:
                            self.job = 7
                            self.job_plant = fe
                            self.job_win = jw
                            self._set_pour_front(True)
                        elif random.randint(0, 99) < 16:
                            self.job = 3
                            self.job_plant = random.randint(0, len(ga.plants) - 1)
                            self.job_win = jw
                if self.job in (1, 3, 5, 7) and 0 <= self.job_plant < len(ga.plants):
                    px = self.garden_mgr.plant_world_x(ga, self.job_plant, self.x)
                    if self.job == 1:
                        goal = px - self._water_stand_dx()
                    elif self.job == 5:
                        goal = px - 25.0 * dp
                    elif self.job == 7:
                        goal = px - self._fert_stand_dx()
                    else:
                        goal = px + 13.0 * dp
                    goal = max(float(self.edge_x0), min(float(self.edge_x1), goal))
                    d = goal - self.x
                    if abs(d) > int(6 * dp):
                        if self.state != "crawl":
                            self.enter_state("crawl")
                        self.dir = 1 if d > 0 else -1
                    else:
                        if self.job == 1:
                            self.enter_state("water")
                            self.job_end = now + 1480
                            self.job = 2
                        elif self.job == 5:
                            self.dir = 1 if px >= self.x else -1
                            self.enter_state("harvest")
                            self.job_end = now + 880
                            self.job = 6
                        elif self.job == 7:
                            self.dir = 1 if px >= self.x else -1
                            self.enter_state("fertilize")
                            self.job_end = now + 1260
                            self.job = 8
                        else:
                            self.enter_state("tend")
                            self.job_end = now + 720
                            self.job = 4
                elif self.job in (2, 4, 6, 8) and now >= self.job_end:
                    if self.job == 2 and 0 <= self.job_plant < len(ga.plants):
                        ga.plants[self.job_plant].water = 1.0
                        ga.plants[self.job_plant].pop = 1.0
                        ga.plants[self.job_plant].wet = 1.0
                        self.garden_mgr.splash_plant = self.job_plant
                    elif self.job == 6 and 0 <= self.job_plant < len(ga.plants):
                        hp = ga.plants[self.job_plant]
                        hp.harvested_at = now
                        hp.pop = 1.0
                        hp.wet = 0.85
                        hp.stage = 1
                        hp.grow = 0.0
                        self.garden_mgr.harvest_burst_plant = self.job_plant
                    elif self.job == 8 and 0 <= self.job_plant < len(ga.plants):
                        fp = ga.plants[self.job_plant]
                        fp.fert = 45.0
                        fp.pop = 1.0
                        fp.wet = max(fp.wet, 0.70)
                        self.garden_mgr.fert_burst_plant = self.job_plant
                    was_harvest = (self.job == 6)
                    self.job = 0
                    self.job_plant = -1
                    self.job_win = None
                    self._set_pour_front(False)
                    self.enter_state("knead" if (was_harvest and random.randint(0, 9) < 4) else "idle")
                    if self.state == "knead":
                        self.knead_until = now + random.randint(2200, 3800)
                    self.next_job_time = now + (random.randint(700, 1600) if now < self.rush_until else random.randint(2500, 6000))
            elif self.job:
                self.job = 0
                self.job_plant = -1
                self.job_win = None
                self._set_pour_front(False)

        # Garden render tick (synced to selected FPS when active; relaxes to 24 FPS on calm stationary garden)
        _, eff_weather = self._current_env()
        garden_calm = (
            not self.cfg.pond_mode
            and eff_weather == "sunny"
            and self.job == 0
            and not self.dragging
            and self.state in ("idle", "loaf", "sleep", "rest", "pet1", "pet2")
            and not self.garden_mgr.has_active_fx()
        )
        eff_garden_interval = max(garden_interval, 1.0 / 24.0) if garden_calm else garden_interval
        if pnow - self.last_garden_perf >= eff_garden_interval * 0.9:
            gdt = min(0.2, pnow - self.last_garden_perf) if self.last_garden_perf else eff_garden_interval
            self.last_garden_perf = pnow
            self._update_garden(gdt)

        # Drop tween
        if self.drop_falling:
            self.drop_t += dt
            p = min(1.0, self.drop_t / self.drop_dur if self.drop_dur > 0 else 1.0)
            self.x = self.drop_cx0 + (self.drop_cx1 - self.drop_cx0) * p
            self.force_y_active = True
            self.forced_foot_y = int(round(self.drop_y0 + (self.drop_y1 - self.drop_y0) * (p * p)))
            if p >= 1.0:
                self.drop_falling = False
                self.force_y_active = False
                self.enter_state("land")
                if not self.target:
                    self.go_home_at = now + random.randint(1200, 2200)

        sx, sy, sw, sh = self._compute_position()
        in_transit = self.dragging or self.drop_falling or self.walk_home or self.climb_up or self.state in ("fall", "land")
        if not in_transit and self.target and self._is_covered((sx, sy, sx + sw, sy + sh), self.target):
            if self._sprite_visible:
                user32.ShowWindow(self.hwnd_sprite, SW_HIDE)
                self._sprite_visible = False
                self._last_cat_push = None
            return

        if self.dragging:
            if now - self.last_raise > 120:
                self._raise_stack()
        elif now - self.last_raise > (200 if self.pour_front else 1500):
            self._raise_stack()

        if not self._sprite_visible:
            user32.ShowWindow(self.hwnd_sprite, SW_SHOWNOACTIVATE)
            self._sprite_visible = True
            self._last_cat_push = None
        bmp = self._current_bitmap()
        off_x, off_y = 0, 0
        is_ephemeral = False
        if self.xf_t < 1.0 and self.xf_prev is not None:
            bmp, off_x, off_y = _crossfade_bitmaps(self.xf_prev, bmp, self.xf_t)
            is_ephemeral = True
        cat_arr = self._tinted_cat_bgra(bmp, ephemeral=is_ephemeral)
        push_sig = (sx + off_x, sy + off_y, bmp.w, bmp.h, id(cat_arr))
        if is_ephemeral or push_sig != self._last_cat_push:
            self._last_cat_push = push_sig
            self.cat_surf.push_bytes(self.hwnd_sprite, sx + off_x, sy + off_y, bmp.w, bmp.h, cat_arr)

    # ---- Tray & Window Procedures ----
    def _add_tray_icon(self):
        ico_path = asset_path("app.ico")
        if os.path.isfile(ico_path):
            self.hicon = user32.LoadImageW(None, ico_path, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd_msg
        nid.uID = 1
        nid.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self.hicon
        nid.szTip = "小猫园丁 · 圣诞冬日版（Ctrl+Alt+P 暂停 / Ctrl+Alt+Q 退出）"
        if shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
            self.tray_added = True

    def _remove_tray_icon(self):
        if not self.tray_added:
            return
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd_msg
        nid.uID = 1
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        self.tray_added = False

    def _show_tray_menu(self):
        menu = user32.CreatePopupMenu()
        breeds_sub = user32.CreatePopupMenu()
        for idx, (bid, bname, _) in enumerate(BREED_LIST):
            flags = MF_STRING | (MF_CHECKED if self.cfg.breed == bid else 0)
            user32.AppendMenuW(breeds_sub, flags, 100 + idx, bname)

        dens_sub = user32.CreatePopupMenu()
        for i, lbl in enumerate(("稀疏", "标准", "茂密")):
            user32.AppendMenuW(dens_sub, MF_STRING | (MF_CHECKED if self.cfg.density == i else 0), 20 + i, lbl)

        fps_sub = user32.CreatePopupMenu()
        for idx, fps_val in enumerate(FPS_OPTIONS):
            user32.AppendMenuW(fps_sub, MF_STRING | (MF_CHECKED if self.cfg.fps == fps_val else 0), 30 + idx, f"{fps_val} FPS")

        time_sub = user32.CreatePopupMenu()
        for idx, tm in enumerate(TIME_MODES):
            t_lbl = "自动(跟随电脑时间)" if tm == "auto" else TIME_LABELS[tm]
            user32.AppendMenuW(time_sub, MF_STRING | (MF_CHECKED if self.cfg.time_mode == tm else 0), 40 + idx, t_lbl)

        weather_sub = user32.CreatePopupMenu()
        for idx, wm in enumerate(WEATHER_MODES):
            w_lbl = "自动(请求实时天气)" if wm == "auto" else WEATHER_LABELS[wm]
            user32.AppendMenuW(weather_sub, MF_STRING | (MF_CHECKED if self.cfg.weather_mode == wm else 0), 50 + idx, w_lbl)
        user32.AppendMenuW(weather_sub, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(weather_sub, MF_STRING, 59, "立即刷新本地天气")

        user32.AppendMenuW(menu, MF_STRING, 1, "恢复" if self.paused else "暂停")
        user32.AppendMenuW(menu, MF_STRING, 2, "打开设置面板...")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_POPUP, breeds_sub, "切换小猫（互哈换猫）")
        user32.AppendMenuW(menu, MF_POPUP, dens_sub, "植物密度")
        user32.AppendMenuW(menu, MF_POPUP, fps_sub, "刷新帧率")
        user32.AppendMenuW(menu, MF_POPUP, time_sub, "时段光影（清晨/中午/黄昏/晚上）")
        user32.AppendMenuW(menu, MF_POPUP, weather_sub, "天气效果（晴天/雨天/下雪）")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if self.cfg.christmas_outfit else 0), 10, "小猫圣诞装扮")
        user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if self.cfg.christmas_tree else 0), 11, "圣诞树彩蛋")
        user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if self.cfg.pond_mode else 0), 14, "鱼儿小池塘（抓鱼戏水）")
        user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if self.cfg.autostart else 0), 13, "开机自启动")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, 99, "退出")

        p = POINT()
        user32.GetCursorPos(ctypes.byref(p))
        user32.SetForegroundWindow(self.hwnd_msg)
        cmd = user32.TrackPopupMenu(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON, p.x, p.y, 0, self.hwnd_msg, None)
        user32.DestroyMenu(menu)

        if cmd == 1:
            self.paused = not self.paused
        elif cmd == 2:
            sx, sy, sw, sh = self._compute_position()
            tgt = self.job_win if (self.job_win and user32.IsWindow(self.job_win)) else (self.target or self.garden_win)
            self.panel.open_near(sx, sy, sw, sh, self.dpi, tgt)
        elif cmd == 10:
            self.toggle_option("outfit")
        elif cmd == 11:
            self.toggle_option("tree")
        elif cmd == 13:
            self.toggle_option("autostart")
        elif cmd == 14:
            self.toggle_option("pond")
            if self.panel and self.panel.open_flag:
                self.panel._push()
        elif 20 <= cmd <= 22:
            self.cfg.density = cmd - 20
            self.force_layout = True
            self.cfg.save()
        elif 30 <= cmd < 30 + len(FPS_OPTIONS):
            self.set_fps(FPS_OPTIONS[cmd - 30])
            if self.panel and self.panel.open_flag:
                self.panel._push()
        elif 40 <= cmd < 40 + len(TIME_MODES):
            self.toggle_option(f"time:{TIME_MODES[cmd - 40]}")
            if self.panel and self.panel.open_flag:
                self.panel._push()
        elif 50 <= cmd < 50 + len(WEATHER_MODES):
            self.toggle_option(f"weather:{WEATHER_MODES[cmd - 50]}")
            if self.panel and self.panel.open_flag:
                self.panel._push()
        elif cmd == 59:
            self.toggle_option("weather:refresh")
            if self.panel and self.panel.open_flag:
                self.panel._push()
        elif 100 <= cmd < 100 + len(BREED_LIST):
            self.request_breed_swap(BREED_LIST[cmd - 100][0])
        elif cmd == 99:
            user32.DestroyWindow(self.hwnd_msg)

    def _msg_proc(self, hwnd, msg, wp, lp):
        if msg == WM_HOTKEY:
            if wp == 1:
                self.paused = not self.paused
            elif wp == 2:
                user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_TRAYICON:
            if (lp & 0xFFFF) == WM_RBUTTONUP:
                self._show_tray_menu()
            return 0
        if msg == WM_TIMER and wp == 1:
            self._tick()
            return 0
        if msg == WM_DESTROY:
            self._remove_tray_icon()
            user32.KillTimer(hwnd, 1)
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def _sprite_proc(self, hwnd, msg, wp, lp):
        if msg == WM_NCHITTEST:
            p = POINT()
            user32.GetCursorPos(ctypes.byref(p))
            return HTCLIENT if self._cursor_on_cat(p.x, p.y) else HTTRANSPARENT
        if msg == WM_MOUSEACTIVATE:
            return MA_NOACTIVATE
        if msg in (WM_RBUTTONDOWN, WM_LBUTTONDOWN):
            return 0
        if msg == WM_RBUTTONUP:
            p = POINT()
            user32.GetCursorPos(ctypes.byref(p))
            if self._cursor_on_cat(p.x, p.y):
                sx, sy, sw, sh = self._compute_position()
                tgt = self.job_win if (self.job_win and user32.IsWindow(self.job_win)) else (self.target or self.garden_win)
                self.panel.open_near(sx, sy, sw, sh, self.dpi, tgt)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def _swap_proc(self, hwnd, msg, wp, lp):
        if msg == WM_NCHITTEST:
            return HTTRANSPARENT
        if msg == WM_MOUSEACTIVATE:
            return MA_NOACTIVATE
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def _garden_proc(self, hwnd, msg, wp, lp):
        if msg == WM_NCHITTEST:
            return HTTRANSPARENT
        if msg == WM_MOUSEACTIVATE:
            return MA_NOACTIVATE
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def run(self) -> int:
        mutex = kernel32.CreateMutexW(None, False, "YuanDingPet_WinterEd_SingleInstance")
        if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            return 0

        enable_per_monitor_dpi()
        self.dpi = get_monitor_dpi(None)
        self.apply_scales(rebuild_cats=True, rebuild_plants=True)

        # Register window classes
        for cls_name, proc in (
            ("YuanDingMsg", self._msg_proc_cb),
            ("YuanDingSprite", self._sprite_proc_cb),
            ("YuanDingSwap", self._swap_proc_cb),
            ("YuanDingGarden", self._garden_proc_cb),
        ):
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.lpfnWndProc = proc
            wc.hInstance = self.hinst
            wc.lpszClassName = cls_name
            user32.RegisterClassExW(ctypes.byref(wc))

        self.hwnd_msg = user32.CreateWindowExW(0, "YuanDingMsg", "", 0, 0, 0, 0, 0, None, None, self.hinst, None)
        self.hwnd_sprite = user32.CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            "YuanDingSprite", "", WS_POPUP, 0, 0, 16, 16, None, None, self.hinst, None
        )
        self.hwnd_swap = user32.CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            "YuanDingSwap", "", WS_POPUP, 0, 0, 16, 16, None, None, self.hinst, None
        )
        self.hwnd_garden = user32.CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            "YuanDingGarden", "", WS_POPUP, 0, 0, 16, 16, None, None, self.hinst, None
        )
        self.panel = SettingsPanel(self.hinst, self.screen_dc, self)

        user32.ShowWindow(self.hwnd_sprite, SW_SHOWNOACTIVATE)

        self.target = self._pick_target()
        self._update_edge()
        self.x = float((self.edge_x0 + self.edge_x1) // 2) if self.target else float(self._home_x())
        self.enter_state("idle")
        self.next_idle_action = self.now() + 4000

        self._add_tray_icon()
        user32.RegisterHotKey(self.hwnd_msg, 1, MOD_CONTROL | MOD_ALT, ord("P"))
        user32.RegisterHotKey(self.hwnd_msg, 2, MOD_CONTROL | MOD_ALT, ord("Q"))
        self._apply_timer_fps()

        msg = MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._hi_res_timer:
            try:
                ctypes.windll.winmm.timeEndPeriod(1)
            except Exception:
                pass
        self.cat_surf.destroy()
        self.swap_surf.destroy()
        self.garden_surf.destroy()
        self.panel.surface.destroy()
        user32.ReleaseDC(None, self.screen_dc)
        if mutex:
            kernel32.CloseHandle(mutex)
        return 0
