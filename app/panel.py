"""Cream-paper layered Settings Panel rendered with crisp Pillow anti-aliasing."""
import ctypes
from PIL import Image, ImageDraw, ImageFont

from .config import (
    BREED_LIST, CAT_MIN, CAT_MAX, PLANT_MIN, PLANT_MAX, FPS_OPTIONS,
    TIME_MODES, WEATHER_MODES,
)
from .environment import TIME_LABELS, WEATHER_LABELS
from .win32_api import (
    user32, POINT, RECT, MONITORINFO,
    WS_POPUP, WS_EX_LAYERED, WS_EX_TOOLWINDOW, WS_EX_TOPMOST,
    SW_HIDE, SW_SHOWNOACTIVATE, HTTRANSPARENT, HTCLIENT, HTCAPTION,
    WM_LBUTTONDOWN, WM_MOUSEMOVE, WM_LBUTTONUP, WM_KEYDOWN,
    WM_ACTIVATE, WM_NCHITTEST, WM_NCLBUTTONDOWN, WM_TIMER,
    VK_ESCAPE, WA_INACTIVE, MONITOR_DEFAULTTONEAREST,
    WNDPROC, WNDCLASSEXW, LayeredSurface,
)

# Color palette matching reference panel & sprite art
C_PAPER = (0xFF, 0xF8, 0xEA, 255)
C_PAPER2 = (0xFF, 0xFD, 0xF8, 255)
C_BAND = (0xF7, 0xE9, 0xC6, 255)
C_BAND_LINE = (0xE3, 0xCD, 0xA2, 255)
C_INK = (0x3B, 0x2A, 0x1E, 255)
C_INK2 = (0x8C, 0x77, 0x60, 255)
C_LINE = (0x4A, 0x35, 0x27, 255)
C_MINT = (0xA8, 0xDC, 0xBF, 255)
C_MINT_HOVER = (0x96, 0xD2, 0xB2, 255)
C_MINT_DK = (0x6F, 0xAE, 0x8C, 255)
C_STRAW = (0xE8, 0xC8, 0x78, 255)
C_STRAW_DK = (0xC0, 0x9A, 0x4E, 255)
C_LEAF_DK = (0x86, 0xB2, 0x5E, 255)
C_XMAS = (0xF3, 0xB2, 0xAC, 255)
C_XMAS_HOVER = (0xEB, 0x9C, 0x95, 255)
C_DIV = (0xE0, 0xD0, 0xB6, 255)
C_PILL_OFF_LINE = (0xCB, 0xB6, 0x9A, 255)
C_PILL_HOVER = (0xF2, 0xE3, 0xC8, 255)


def _load_font(px: int, bold: bool = False):
    candidates = (
        [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc"]
        if bold else [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]
    )
    for p in candidates:
        try:
            return ImageFont.truetype(p, max(10, int(px)))
        except Exception:
            pass
    return ImageFont.load_default()


class SettingsPanel:
    """Custom cream-paper layered settings window with breed picker, toggles, and sliders."""

    def __init__(self, hinst, screen_dc, engine):
        self.hinst = hinst
        self.engine = engine
        self.surface = LayeredSurface(screen_dc)
        self.hwnd = None
        self.open_flag = False
        self.w = 340
        self.h = 640
        self.dpi = 96
        self.hover_id = None
        self.drag_slider = -1
        self.reset_flash_until = 0
        self.target_hwnd = None
        self._rgba_cache = None

        # Hitboxes: dict[str, tuple[int,int,int,int]]
        self.hits: dict[str, tuple[int, int, int, int]] = {}
        self.slider_tracks: list[tuple[int, int, int, int]] = []

        self._wndproc = WNDPROC(self._proc)
        self._register_and_create()

    def _dip(self, v: float) -> int:
        return int(round(v * self.dpi / 96.0))

    def _register_and_create(self):
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = self.hinst
        wc.lpszClassName = "YuanDingPanel"
        user32.RegisterClassExW(ctypes.byref(wc))
        self.hwnd = user32.CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TOPMOST,
            "YuanDingPanel", "", WS_POPUP, 0, 0, 16, 16, None, None, self.hinst, None
        )

    def _build_layout(self):
        D = self._dip
        W, H = self.w, self.h
        self.hits.clear()
        self.slider_tracks.clear()

        # 7 breed capsules arranged in 2 neat rows (4 + 3)
        pad_x = D(18)
        gap = D(6)
        usable = W - pad_x * 2
        row1_n = 4
        bw1 = (usable - gap * (row1_n - 1)) // row1_n
        y1 = D(74)
        bh = D(26)
        for i in range(4):
            x0 = pad_x + i * (bw1 + gap)
            self.hits[f"breed:{BREED_LIST[i][0]}"] = (x0, y1, x0 + bw1, y1 + bh)

        row2_n = 3
        bw2 = (usable - gap * (row2_n - 1)) // row2_n
        y2 = y1 + bh + D(5)
        for i in range(3):
            x0 = pad_x + i * (bw2 + gap)
            self.hits[f"breed:{BREED_LIST[4 + i][0]}"] = (x0, y2, x0 + bw2, y2 + bh)

        # 4 Feature toggles (2x2 grid)
        ty1 = D(158)
        tw = (usable - gap) // 2
        th = D(25)
        toggles = [
            ("toggle:outfit", 0, 0),
            ("toggle:tree", 1, 0),
            ("weather:refresh", 0, 1),
            ("toggle:autostart", 1, 1),
        ]
        for key, col, row in toggles:
            x0 = pad_x + col * (tw + gap)
            y0 = ty1 + row * (th + D(5))
            self.hits[key] = (x0, y0, x0 + tw, y0 + th)

        # Scene mode selector row (Garden vs Pond)
        sy_mode = D(218)
        for col, mkey in ((0, "scene:garden"), (1, "scene:pond")):
            x0 = pad_x + col * (tw + gap)
            self.hits[mkey] = (x0, sy_mode, x0 + tw, sy_mode + th)

        # Time-of-day selector row (auto / dawn / noon / dusk / night)
        ty_time = D(270)
        th_s = D(24)
        tw5 = (usable - gap * (len(TIME_MODES) - 1)) // len(TIME_MODES)
        for i, tm in enumerate(TIME_MODES):
            x0 = pad_x + i * (tw5 + gap)
            self.hits[f"time:{tm}"] = (x0, ty_time, x0 + tw5, ty_time + th_s)

        # Weather selector row (auto / sunny / rain / snow)
        wy = D(321)
        ww4 = (usable - gap * (len(WEATHER_MODES) - 1)) // len(WEATHER_MODES)
        for i, wm in enumerate(WEATHER_MODES):
            x0 = pad_x + i * (ww4 + gap)
            self.hits[f"weather:{wm}"] = (x0, wy, x0 + ww4, wy + th_s)

        # FPS selector row (30 / 45 / 60 / 120)
        fy = D(372)
        fw = (usable - gap * (len(FPS_OPTIONS) - 1)) // len(FPS_OPTIONS)
        fh = D(24)
        for i, fps_val in enumerate(FPS_OPTIONS):
            x0 = pad_x + i * (fw + gap)
            self.hits[f"fps:{fps_val}"] = (x0, fy, x0 + fw, fy + fh)

        # 3 Sliders
        sx0, sx1 = D(22), W - D(22)
        for idx, sy_dip in enumerate((422, 470, 518)):
            sy = D(sy_dip)
            self.slider_tracks.append((sx0, sy, sx1, sy + D(8)))
            self.hits[f"slider:{idx}"] = (D(14), sy - D(12), W - D(14), sy + D(20))

        # Reset button & Close button
        self.hits["reset"] = (D(20), D(552), W - D(20), D(584))
        self.hits["close"] = (W - D(92), H - D(42), W - D(18), H - D(14))

    def _draw_bgra(self) -> bytes:
        D = self._dip
        W, H = self.w, self.h
        cfg = self.engine.cfg
        now = self.engine.now()

        # Draw at 2x for ultra-clean rounded corners & text, or 1x? 2x looks super crisp!
        S = 2
        im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)

        def sr(r):
            return (r[0] * S, r[1] * S, r[2] * S, r[3] * S)

        # Card background + outer border
        d.rounded_rectangle([0, 0, W * S - 1, H * S - 1], radius=D(16) * S, fill=C_PAPER, outline=C_LINE, width=max(2, S))
        # Header straw band
        d.rounded_rectangle(
            [D(6) * S, D(6) * S, (W - D(6)) * S, D(46) * S],
            radius=D(12) * S, fill=C_BAND, outline=C_BAND_LINE, width=S
        )

        f_title = _load_font(D(16) * S, bold=True)
        f_sec = _load_font(D(12) * S, bold=True)
        f_pill = _load_font(D(12) * S, bold=False)
        f_pill_b = _load_font(D(12) * S, bold=True)
        f_small = _load_font(D(11) * S, bold=False)

        d.text((D(18) * S, D(14) * S), "小猫园丁 · 温暖设置", fill=C_INK, font=f_title)

        # Tiny sprout icon on header right
        scx, scy = (W - D(28)) * S, D(23) * S
        s_sz = D(6) * S
        d.line([(scx, scy + s_sz // 2), (scx, scy + s_sz * 2)], fill=C_MINT_DK, width=2 * S)
        d.polygon([(scx, scy), (scx - s_sz, scy - s_sz // 2), (scx - s_sz, scy + s_sz // 3), (scx, scy + s_sz)], fill=C_MINT, outline=C_LINE)
        d.polygon([(scx, scy), (scx + s_sz, scy - s_sz // 2), (scx + s_sz, scy + s_sz // 3), (scx, scy + s_sz)], fill=C_MINT, outline=C_LINE)

        # Section 1: Cat breed selector
        d.text((D(18) * S, D(54) * S), "选择小猫（切换时会弓背互哈登场）", fill=C_INK2, font=f_sec)
        for bid, bname, bcol in BREED_LIST:
            key = f"breed:{bid}"
            rect = self.hits[key]
            on = (cfg.breed == bid)
            hot = (self.hover_id == key)
            fill = (C_MINT_HOVER if hot else C_MINT) if on else (C_PILL_HOVER if hot else C_PAPER2)
            line = C_LINE if on else C_PILL_OFF_LINE
            d.rounded_rectangle(sr(rect), radius=(rect[3] - rect[1]) * S // 2, fill=fill, outline=line, width=S)
            # Small fur color dot
            dr = D(4) * S
            dcx = (rect[0] + D(11)) * S
            dcy = ((rect[1] + rect[3]) // 2) * S
            d.ellipse([dcx - dr, dcy - dr, dcx + dr, dcy + dr], fill=bcol + (255,), outline=C_LINE, width=max(1, S // 2))
            font = f_pill_b if on else f_pill
            tb = d.textbbox((0, 0), bname, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            tx = (rect[0] + D(17) + (rect[2] - rect[0] - D(19)) // 2) * S - tw // 2
            ty = dcy - th // 2 - S * 2
            d.text((tx, ty), bname, fill=C_INK, font=font)

        # Section 2: Christmas & System toggles
        d.text((D(18) * S, D(138) * S), "节日彩蛋与实时设置", fill=C_INK2, font=f_sec)
        wsnap = self.engine.weather_client.snapshot()
        w_fetching = bool(wsnap.get("fetching"))
        toggle_defs = [
            ("toggle:outfit", "圣诞装扮", cfg.christmas_outfit, True),
            ("toggle:tree", "圣诞树彩蛋", cfg.christmas_tree, True),
            ("weather:refresh", "获取天气中..." if w_fetching else "刷新实时天气", bool(wsnap.get("has_live")), False),
            ("toggle:autostart", "开机自启动", cfg.autostart, False),
        ]
        for key, label, on, festive in toggle_defs:
            rect = self.hits[key]
            hot = (self.hover_id == key)
            if key == "weather:refresh":
                fill = C_PILL_HOVER if hot else (C_MINT if on else C_PAPER2)
                line = C_LINE if on else C_PILL_OFF_LINE
            elif on:
                fill = (C_XMAS_HOVER if hot else C_XMAS) if festive else (C_MINT_HOVER if hot else C_MINT)
                line = C_LINE
            else:
                fill = C_PILL_HOVER if hot else C_PAPER2
                line = C_PILL_OFF_LINE
            d.rounded_rectangle(sr(rect), radius=(rect[3] - rect[1]) * S // 2, fill=fill, outline=line, width=S)
            font = f_pill_b if (on and key != "weather:refresh") else f_pill
            tb = d.textbbox((0, 0), label, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            cx = ((rect[0] + rect[2]) // 2) * S
            cy = ((rect[1] + rect[3]) // 2) * S
            if on and key != "weather:refresh":
                # Draw crisp vector checkmark to the left of label (never missing-glyph box)
                tx = cx - tw // 2 + D(7) * S
                ck_x = tx - D(14) * S
                d.line([(ck_x, cy), (ck_x + D(3) * S, cy + D(3) * S), (ck_x + D(9) * S, cy - D(4) * S)],
                       fill=C_INK, width=max(2, int(2 * S)))
            else:
                tx = cx - tw // 2
            d.text((tx, cy - th // 2 - S * 2), label, fill=C_INK, font=font)

        # Section 2.2: Scene Mode (Garden vs Pond)
        for key, label, on in (
            ("scene:garden", "窗台花田种菜", not cfg.pond_mode),
            ("scene:pond", "鱼儿小池塘", cfg.pond_mode),
        ):
            rect = self.hits[key]
            hot = (self.hover_id == key)
            fill = ((C_MINT_HOVER if hot else C_MINT) if on else (C_PILL_HOVER if hot else C_PAPER2))
            line = C_LINE if on else C_PILL_OFF_LINE
            d.rounded_rectangle(sr(rect), radius=(rect[3] - rect[1]) * S // 2, fill=fill, outline=line, width=S)
            font = f_pill_b if on else f_pill
            tb = d.textbbox((0, 0), label, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            cx = ((rect[0] + rect[2]) // 2) * S
            cy = ((rect[1] + rect[3]) // 2) * S
            if on:
                tx = cx - tw // 2 + D(7) * S
                ck_x = tx - D(14) * S
                d.line([(ck_x, cy), (ck_x + D(3) * S, cy + D(3) * S), (ck_x + D(9) * S, cy - D(4) * S)],
                       fill=C_INK, width=max(2, int(2 * S)))
            else:
                tx = cx - tw // 2
            d.text((tx, cy - th // 2 - S * 2), label, fill=C_INK, font=font)

        # Section 2.3: Time-of-day lighting (auto / dawn / noon / dusk / night)
        d.text((D(18) * S, D(251) * S), "时段光影（随电脑时间 / 自选）", fill=C_INK2, font=f_sec)
        for tm in TIME_MODES:
            key = f"time:{tm}"
            rect = self.hits[key]
            on = (cfg.time_mode == tm)
            hot = (self.hover_id == key)
            fill = (C_STRAW if on else (C_PILL_HOVER if hot else C_PAPER2))
            if on and hot:
                fill = C_STRAW_DK
            line = C_LINE if on else C_PILL_OFF_LINE
            d.rounded_rectangle(sr(rect), radius=(rect[3] - rect[1]) * S // 2, fill=fill, outline=line, width=S)
            lbl = TIME_LABELS.get(tm, tm)
            font = f_pill_b if on else f_pill
            tb = d.textbbox((0, 0), lbl, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            cx = ((rect[0] + rect[2]) // 2) * S
            cy = ((rect[1] + rect[3]) // 2) * S
            d.text((cx - tw // 2, cy - th // 2 - S * 2), lbl, fill=C_INK, font=font)

        # Section 2.4: Weather selector (auto / sunny / rain / snow) + live status summary
        d.text((D(18) * S, D(302) * S), "天气效果", fill=C_INK2, font=f_sec)
        status_txt = self.engine.weather_client.status_text(cfg.time_mode, cfg.weather_mode)
        stb = d.textbbox((0, 0), status_txt, font=f_small)
        d.text(((W - D(18)) * S - (stb[2] - stb[0]), D(303) * S), status_txt, fill=C_MINT_DK, font=f_small)
        for wm in WEATHER_MODES:
            key = f"weather:{wm}"
            rect = self.hits[key]
            on = (cfg.weather_mode == wm)
            hot = (self.hover_id == key)
            fill = (C_MINT_HOVER if hot else C_MINT) if on else (C_PILL_HOVER if hot else C_PAPER2)
            line = C_LINE if on else C_PILL_OFF_LINE
            d.rounded_rectangle(sr(rect), radius=(rect[3] - rect[1]) * S // 2, fill=fill, outline=line, width=S)
            lbl = WEATHER_LABELS.get(wm, wm)
            font = f_pill_b if on else f_pill
            tb = d.textbbox((0, 0), lbl, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            cx = ((rect[0] + rect[2]) // 2) * S
            cy = ((rect[1] + rect[3]) // 2) * S
            d.text((cx - tw // 2, cy - th // 2 - S * 2), lbl, fill=C_INK, font=font)

        # Section 2.5: FPS selector (30 / 45 / 60 / 120)
        d.text((D(18) * S, D(353) * S), "刷新帧率", fill=C_INK2, font=f_sec)
        for fps_val in FPS_OPTIONS:
            key = f"fps:{fps_val}"
            rect = self.hits[key]
            on = (cfg.fps == fps_val)
            hot = (self.hover_id == key)
            fill = (C_MINT_HOVER if hot else C_MINT) if on else (C_PILL_HOVER if hot else C_PAPER2)
            line = C_LINE if on else C_PILL_OFF_LINE
            d.rounded_rectangle(sr(rect), radius=(rect[3] - rect[1]) * S // 2, fill=fill, outline=line, width=S)
            lbl = f"{fps_val}帧"
            font = f_pill_b if on else f_pill
            tb = d.textbbox((0, 0), lbl, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            cx = ((rect[0] + rect[2]) // 2) * S
            cy = ((rect[1] + rect[3]) // 2) * S
            d.text((cx - tw // 2, cy - th // 2 - S * 2), lbl, fill=C_INK, font=font)

        # Section 3: 3 Sliders
        sliders = [
            (0, "小猫大小", f"{cfg.cat_mul:.2f}×", (cfg.cat_mul - CAT_MIN) / (CAT_MAX - CAT_MIN), C_MINT_DK),
            (1, "草坪（浓密 / 高度）", f"{int(round(cfg.lawn * 100))}%", cfg.lawn, C_STRAW_DK),
            (2, "花朵与圣诞树大小", f"{cfg.plant_mul:.2f}×", (cfg.plant_mul - PLANT_MIN) / (PLANT_MAX - PLANT_MIN), C_LEAF_DK),
        ]
        for idx, label, val_txt, v, col in sliders:
            tr = self.slider_tracks[idx]
            v = max(0.0, min(1.0, v))
            d.text((D(20) * S, (tr[1] - D(22)) * S), label, fill=C_INK2, font=f_sec)
            tb = d.textbbox((0, 0), val_txt, font=f_sec)
            d.text(((W - D(22)) * S - (tb[2] - tb[0]), (tr[1] - D(22)) * S), val_txt, fill=C_INK, font=f_sec)

            rad = (tr[3] - tr[1]) * S // 2
            d.rounded_rectangle(sr(tr), radius=rad, fill=(0xEE, 0xE3, 0xCF, 255), outline=(0xD3, 0xC1, 0xA4, 255), width=S)
            kx = tr[0] + int(round((tr[2] - tr[0]) * v))
            if kx > tr[0] + D(4):
                d.rounded_rectangle([tr[0] * S, tr[1] * S, kx * S, tr[3] * S], radius=rad, fill=col)
            hot = (self.drag_slider == idx or self.hover_id == f"slider:{idx}")
            kr = D(7) * S
            kcy = ((tr[1] + tr[3]) // 2) * S
            kcol = (0xBE, 0xE7, 0xD2, 255) if hot else C_MINT
            d.ellipse([kx * S - kr, kcy - kr, kx * S + kr, kcy + kr], fill=kcol, outline=C_LINE, width=S)
            dr = D(2) * S
            d.ellipse([kx * S - dr, kcy - dr, kx * S + dr, kcy + dr], fill=C_STRAW)

        # Divider + Reset pill
        d.line([(D(20) * S, D(542) * S), ((W - D(20)) * S, D(542) * S)], fill=C_DIV, width=S)
        r_rect = self.hits["reset"]
        flash = (self.reset_flash_until != 0 and now < self.reset_flash_until)
        r_hot = (self.hover_id == "reset")
        d.rounded_rectangle(
            sr(r_rect), radius=(r_rect[3] - r_rect[1]) * S // 2,
            fill=C_MINT_HOVER if r_hot else C_MINT, outline=C_LINE, width=S
        )
        r_txt = "已重置完成" if flash else ("重置池塘小鱼" if cfg.pond_mode else "重置当前窗口的花朵")
        tb = d.textbbox((0, 0), r_txt, font=f_pill_b)
        d.text(
            (((r_rect[0] + r_rect[2]) // 2) * S - (tb[2] - tb[0]) // 2,
             ((r_rect[1] + r_rect[3]) // 2) * S - (tb[3] - tb[1]) // 2 - S * 2),
            r_txt, fill=C_INK, font=f_pill_b
        )

        # Footer hint + Close pill
        d.text((D(20) * S, (H - D(36)) * S), "拖动滑块 · Esc 关闭", fill=C_INK2, font=f_small)
        c_rect = self.hits["close"]
        c_hot = (self.hover_id == "close")
        d.rounded_rectangle(
            sr(c_rect), radius=(c_rect[3] - c_rect[1]) * S // 2,
            fill=C_PILL_HOVER if c_hot else C_PAPER2, outline=C_PILL_OFF_LINE, width=S
        )
        tb = d.textbbox((0, 0), "关闭", font=f_pill)
        d.text(
            (((c_rect[0] + c_rect[2]) // 2) * S - (tb[2] - tb[0]) // 2,
             ((c_rect[1] + c_rect[3]) // 2) * S - (tb[3] - tb[1]) // 2 - S * 2),
            "关闭", fill=C_INK, font=f_pill
        )

        out = im.resize((W, H), Image.Resampling.LANCZOS)
        import numpy as np
        rgba = np.array(out, dtype=np.uint8)
        self._rgba_cache = rgba
        a = rgba[..., 3:4].astype(np.uint16)
        bgra = np.empty_like(rgba)
        bgra[..., 0] = (rgba[..., 2:3].astype(np.uint16) * a // 255).astype(np.uint8)[..., 0]
        bgra[..., 1] = (rgba[..., 1:2].astype(np.uint16) * a // 255).astype(np.uint8)[..., 0]
        bgra[..., 2] = (rgba[..., 0:1].astype(np.uint16) * a // 255).astype(np.uint8)[..., 0]
        bgra[..., 3] = rgba[..., 3]
        return bgra.tobytes()

    def _push(self, x: int | None = None, y: int | None = None):
        if x is None or y is None:
            r = RECT()
            user32.GetWindowRect(self.hwnd, ctypes.byref(r))
            x, y = r.left, r.top
        data = self._draw_bgra()
        self.surface.push_bytes(self.hwnd, x, y, self.w, self.h, data)

    def open_near(self, sx: int, sy: int, sw: int, sh: int, dpi: int, target_hwnd):
        self.dpi = dpi
        self.w = self._dip(340)
        self.h = self._dip(640)
        self.target_hwnd = target_hwnd
        self.hover_id = None
        self.drag_slider = -1
        self._build_layout()

        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        mon = user32.MonitorFromPoint(POINT(sx + sw // 2, sy), MONITOR_DEFAULTTONEAREST)
        user32.GetMonitorInfoW(mon, ctypes.byref(mi))
        wa = mi.rcWork
        px = sx + sw // 2 - self.w // 2
        py = sy - self.h - self._dip(10)
        if py < wa.top + self._dip(6):
            py = sy + sh + self._dip(10)
        px = max(wa.left + self._dip(6), min(wa.right - self.w - self._dip(6), px))
        py = max(wa.top + self._dip(6), min(wa.bottom - self.h - self._dip(6), py))

        self._push(px, py)
        user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
        user32.SetForegroundWindow(self.hwnd)
        self.open_flag = True

    def close(self):
        if not self.open_flag:
            return
        user32.ShowWindow(self.hwnd, SW_HIDE)
        self.open_flag = False
        self.hover_id = None
        self.drag_slider = -1
        self._rgba_cache = None

    def _set_slider(self, idx: int, x: int):
        tr = self.slider_tracks[idx]
        v = max(0.0, min(1.0, (x - tr[0]) / max(1, tr[2] - tr[0])))
        self.engine.on_slider_change(idx, v)

    def _hit_test(self, x: int, y: int) -> str | None:
        for k, (x0, y0, x1, y1) in self.hits.items():
            if x0 <= x <= x1 and y0 <= y <= y1:
                return k
        return None

    def _proc(self, hwnd, msg, wp, lp):
        if msg == WM_LBUTTONDOWN:
            x = ctypes.c_short(lp & 0xFFFF).value
            y = ctypes.c_short((lp >> 16) & 0xFFFF).value
            if y < self._dip(46):
                user32.ReleaseCapture()
                user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)
                return 0
            hit = self._hit_test(x, y)
            if hit and hit.startswith("slider:"):
                idx = int(hit.split(":")[1])
                self.drag_slider = idx
                user32.SetCapture(hwnd)
                self._set_slider(idx, x)
                self._push()
                return 0
            return 0

        if msg == WM_MOUSEMOVE:
            if not self.open_flag:
                return 0
            x = ctypes.c_short(lp & 0xFFFF).value
            y = ctypes.c_short((lp >> 16) & 0xFFFF).value
            if self.drag_slider >= 0:
                self._set_slider(self.drag_slider, x)
                self._push()
                return 0
            hv = self._hit_test(x, y)
            if hv != self.hover_id:
                self.hover_id = hv
                self._push()
            return 0

        if msg == WM_LBUTTONUP:
            x = ctypes.c_short(lp & 0xFFFF).value
            y = ctypes.c_short((lp >> 16) & 0xFFFF).value
            if self.drag_slider >= 0:
                self.drag_slider = -1
                if user32.GetCapture() == hwnd:
                    user32.ReleaseCapture()
                self.engine.cfg.save()
                self._push()
                return 0
            hit = self._hit_test(x, y)
            if hit == "close":
                self.close()
                return 0
            if hit == "reset":
                self.engine.reset_current_garden(self.target_hwnd)
                self.reset_flash_until = self.engine.now() + 1500
                user32.SetTimer(hwnd, 1, 1500, None)
                self._push()
                return 0
            if hit and hit.startswith("breed:"):
                new_breed = hit.split(":", 1)[1]
                self.engine.request_breed_swap(new_breed)
                self._push()
                return 0
            if hit and hit.startswith("toggle:"):
                tkey = hit.split(":", 1)[1]
                self.engine.toggle_option(tkey)
                self._push()
                return 0
            if hit and hit.startswith("scene:"):
                self.engine.toggle_option(hit)
                self._push()
                return 0
            if hit and (hit.startswith("time:") or hit.startswith("weather:")):
                self.engine.toggle_option(hit)
                self._push()
                return 0
            if hit and hit.startswith("fps:"):
                fps_val = int(hit.split(":", 1)[1])
                self.engine.set_fps(fps_val)
                self._push()
                return 0
            return 0

        if msg == WM_TIMER and wp == 1:
            user32.KillTimer(hwnd, 1)
            self.reset_flash_until = 0
            if self.open_flag:
                self._push()
            return 0

        if msg == WM_KEYDOWN and wp == VK_ESCAPE:
            self.close()
            return 0

        if msg == WM_ACTIVATE and (wp & 0xFFFF) == WA_INACTIVE:
            self.close()
            return 0

        if msg == WM_NCHITTEST:
            p = POINT()
            user32.GetCursorPos(ctypes.byref(p))
            r = RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            px, py = p.x - r.left, p.y - r.top
            if 0 <= px < self.w and 0 <= py < self.h and self._rgba_cache is not None:
                if self._rgba_cache[py, px, 3] > 60:
                    return HTCAPTION if py < self._dip(46) else HTCLIENT
            return HTTRANSPARENT

        return user32.DefWindowProcW(hwnd, msg, wp, lp)
