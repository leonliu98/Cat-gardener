"""Render a 1080p @ 60fps Steam Store Launch Trailer MP4 (40s) using real in-app rendering & UI."""
import math
import os
import subprocess
import sys
import imageio_ffmpeg
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import promo_renderer as pr
import steam_audio

W, H = 1920, 1080
FPS = 60
DURATION = 40.0
TOTAL_FRAMES = int(round(DURATION * FPS))


def _ease_out(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 1.0 - (1.0 - u) ** 3


def _spring_pop(u: float) -> float:
    if u <= 0.0:
        return 0.0
    if u >= 1.0:
        return 1.0
    return 1.0 - math.exp(-7.5 * u) * math.cos(10.0 * u)


def _safe_composite(dst: Image.Image, src: Image.Image, x: int, y: int):
    sx = max(0, -x)
    sy = max(0, -y)
    dx = max(0, x)
    dy = max(0, y)
    if sx >= src.width or sy >= src.height or dx >= dst.width or dy >= dst.height:
        return
    dst.alpha_composite(src, (dx, dy), source=(sx, sy))


def _banner_top(canvas: Image.Image, title: str, subtitle: str, fill=(255, 208, 88, 255), pill_fill=pr.MINT):
    dr = ImageDraw.Draw(canvas)
    pr.draw_text_outlined(dr, (960, 74), title, pr.get_font(46, "bold"), fill=fill, stroke_fill=pr.OUTLINE, stroke_w=4, anchor="mm")
    if subtitle:
        pr.draw_pill_tag(dr, 960, 136, subtitle, fill=pill_fill, text_fill=pr.CREAM if pill_fill != pr.CARD_BG else pr.OUTLINE, size=21)


class TrailerDirector:
    """Maintains prebuilt backgrounds & continuous stateful real-engine GardenManagers across 2400 frames."""

    def __init__(self):
        self.bgs = pr.load_bg_plates()
        self.r168 = pr.RealPromoRenderer(dpi=168)
        self.r144 = pr.RealPromoRenderer(dpi=144)
        self.r192 = pr.RealPromoRenderer(dpi=192)
        self.dt = 1.0 / float(FPS)

        self.settings_panel = pr.render_real_settings_panel(
            {"breed": "black", "pond_mode": False, "time_mode": "auto", "weather_mode": "auto"},
            weather_status="中午 · 晴 22°C", dpi=104,
        )
        self.plates = self._build_plates()

        # Stateful Scene 1 manager
        self.gm1, self.g1 = self.r168.create_manager(1080, xmas_tree=False)
        self.r168.populate_garden(self.gm1, self.g1, [(0, 2, 0.12, 1.0, 0.0), (5, 2, 0.34, 1.0, 0.0), (8, 2, 0.58, 1.0, 1.0), (9, 2, 0.82, 1.0, 1.0)])

        # Stateful Scene 2 gallery shelf
        self.gm2, self.g2 = self.r144.create_manager(1700, xmas_tree=False)
        self.r144.populate_garden(self.gm2, self.g2, [(0, 2, 0.06, 1.0, 0.0), (8, 2, 0.50, 1.0, 0.0), (11, 2, 0.92, 1.0, 0.0)])

        # Stateful Scene 3 manager (water -> fertilize -> harvest)
        self.gm3, self.g3 = self.r168.create_manager(1480, xmas_tree=False)
        self.r168.populate_garden(self.gm3, self.g3, [(5, 2, 0.14, 1.0, 0.0), (6, 1, 0.54, 0.25, 0.0), (9, 1, 0.72, 1.0, 0.0), (8, 2, 0.89, 1.0, 0.0)])
        self.s3_fert_done = False
        self.s3_harv_done = False

        # Stateful Scene 4 Pond manager
        self.gm4, self.g4 = self.r168.create_manager(1620, xmas_tree=False)
        self.r168.populate_garden(self.gm4, self.g4, [(0, 2, 0.2, 1.0, 0.0)])
        for _ in range(18):
            self.gm4.advance_pond(self.g4, self.dt, 1620, self.gm4.garden_h, 168, 0.78, 0, -1, 0, None, False)
        self.s4_caught_once = False

        # Stateful Scene 5 Swap duel manager
        self.gm5, self.g5 = self.r192.create_manager(1560, xmas_tree=False)
        self.r192.populate_garden(self.gm5, self.g5, [(0, 2, 0.12, 1.0, 0.0), (8, 2, 0.28, 1.0, 1.0), (9, 2, 0.80, 1.0, 1.0)])

        # Stateful Scene 6 Weather/Time + Winter manager
        self.gm6_rain, self.g6_rain = self.r168.create_manager(1640, xmas_tree=False)
        self.r168.populate_garden(self.gm6_rain, self.g6_rain, [(0, 2, 0.12, 1.0, 0.0), (5, 2, 0.36, 1.0, 0.0), (8, 2, 0.62, 1.0, 1.0), (9, 2, 0.84, 1.0, 1.0)])
        for _ in range(36):
            self.gm6_rain.update_rain(0.03, self.g6_rain, 1640, self.gm6_rain.garden_h, 168, 0.78, False, True)

        self.gm6_win, self.g6_win = self.r168.create_manager(1640, xmas_tree=True)
        self.r168.populate_garden(self.gm6_win, self.g6_win, [(3, 2, 0.14, 1.0, 0.0), (4, 2, 0.32, 1.0, 0.0), (8, 2, 0.56, 1.0, 1.0), (11, 2, 0.78, 1.0, 1.0)])
        for _ in range(45):
            self.gm6_win.update_snow(0.04, 1640, self.gm6_win.garden_h, 168, True)
            self.gm6_win.update_fireflies(0.04, 1640, self.gm6_win.garden_h, self.r168.dp, True)

        # Stateful Scene 7 PC + Android manager
        self.gm7, self.g7 = self.r168.create_manager(1020, xmas_tree=False)
        self.r168.populate_garden(self.gm7, self.g7, [(0, 2, 0.14, 1.0, 0.0), (8, 2, 0.45, 1.0, 1.0), (9, 2, 0.78, 1.0, 1.0)])

        # Pre-render static logos & Android phone mockup so per-frame compositing is sub-millisecond
        self.logo_088 = Image.new("RGBA", (620, 210), (0, 0, 0, 0))
        pr.draw_game_logo(self.logo_088, self.r168, 310, 95, scale=0.88)
        self.logo_118 = Image.new("RGBA", (820, 260), (0, 0, 0, 0))
        pr.draw_game_logo(self.logo_118, self.r168, 410, 120, scale=1.18)

        self.android_phone = Image.new("RGBA", (440, 820), (0, 0, 0, 0))
        pr.draw_real_android_phone(self.android_phone, self.r144, 220, 410, phone_h=740, t=0.4, pond_mode=True, four_edge=True)

        # Stateful Scene 8 End card
        self.gm8, self.g8 = self.r144.create_manager(1660, xmas_tree=True)
        self.r144.populate_garden(self.gm8, self.g8, [(0, 2, 0.07, 1.0, 0.0), (8, 2, 0.25, 1.0, 1.0), (9, 2, 0.47, 1.0, 1.0), (10, 2, 0.68, 1.0, 1.0), (11, 2, 0.86, 1.0, 1.0)])

    def _build_plates(self) -> dict[str, Image.Image]:
        plates = {}

        p1 = self.bgs["sun"].copy()
        pr.draw_windows_app_frame(p1, (100, 368, 1180, 965), "Visual Studio Code · window-gardener/main.py", theme="vscode")
        pr.draw_windows_app_frame(p1, (540, 470, 1450, 1005), "Google Chrome · 摸鱼资讯与待办", theme="light", content="notes")
        pr.draw_windows_taskbar(p1, "13:45", dark=False)
        plates["scene1"] = p1

        p2 = self.bgs["sun"].copy()
        _banner_top(p2, "7 种毛色猫咪 × 31 组真实习性动作图鉴", "同一手绘 Q 版大头圆帽画风 · 含抓鱼、戏水、施肥、摇果树")
        pr.draw_shadow_rounded(p2, (90, 215, 1830, 515), radius=24, fill=(255, 253, 247, 242), stroke_w=4)
        dr2 = ImageDraw.Draw(p2)
        for i, (_, zh, _) in enumerate(pr.BREED_LABELS):
            pr.draw_pill_tag(dr2, 235 + i * 240, 492, zh, fill=pr.CREAM, text_fill=pr.OUTLINE, size=18)
        cw, ch = 266, 390
        for idx in range(6):
            bx0 = 105 + idx * 290
            by0 = 555
            pr.draw_shadow_rounded(p2, (bx0, by0, bx0 + cw, by0 + ch), radius=20, fill=pr.CARD_BG, stroke_w=4, shadow_offset=(0, 8), shadow_alpha=45)
        plates["scene2"] = p2

        p3 = self.bgs["sun"].copy()
        pr.draw_windows_app_frame(p3, (220, 565, 1700, 985), "Visual Studio Code · 全自动园丁工作窗台", theme="vscode")
        pr.draw_windows_taskbar(p3, "14:12", dark=False)
        plates["scene3"] = p3

        p4 = self.bgs["sun"].copy()
        pr.draw_windows_app_frame(p4, (150, 560, 1770, 985), "Chrome · 荷叶小池塘实景（踩水涟漪 · 抓鱼炫耀）", theme="light", content="notes")
        pr.draw_windows_taskbar(p4, "16:08", dark=False)
        _banner_top(p4, "全新「鱼儿小池塘」：踩水涟漪 · 双爪抱鱼炫耀", "澄澈水面无多余绿边 · 锦鲤以柔和 S 形摆尾游弋，猫猫踏浪捉鱼！", fill=(96, 224, 244, 255), pill_fill=pr.MINT)
        plates["pond"] = p4

        p5 = self.bgs["sun"].copy()
        pr.draw_windows_app_frame(p5, (180, 600, 1740, 985), "桌面活动窗口 · 换猫交接实景", theme="vscode")
        pr.draw_windows_taskbar(p5, "15:10", dark=False)
        _banner_top(p5, "换猫名场面：弓背炸毛互哈对决", "切换品种触发真实「登场 → 拍击 → 炸毛互哈气泡 → 突进驱离」演出", fill=pr.CORAL, pill_fill=pr.CARD_BG)
        plates["scene5"] = p5

        p6r = self.bgs["dusk"].copy()
        pr.draw_windows_app_frame(p6r, (140, 560, 1780, 985), "Visual Studio Code · 黄昏实时天气：雨丝与水花", theme="vscode")
        pr.draw_windows_taskbar(p6r, "18:15", dark=True)
        _banner_top(p6r, "全新昼夜光影 × 本地实时天气联动", "自动读取电脑时间与天气：清晨 / 中午 / 黄昏下雨 / 夜晚萤火虫", fill=(255, 214, 112, 255), pill_fill=pr.MINT)
        plates["dusk_rain"] = p6r

        p6w = self.bgs["winter"].copy()
        pr.draw_windows_app_frame(p6w, (140, 560, 1780, 985), "Visual Studio Code · 雪夜圣诞模式（萤火虫 · 飘雪 · 圣诞树）", theme="vscode")
        pr.draw_windows_taskbar(p6w, "21:30", dark=True)
        _banner_top(p6w, "冬日圣诞模式 · 真实雪夜萤火虫、飘雪与圣诞树", "支持雪夜池塘与红帽金铃铛全员圣诞换装", fill=(255, 224, 128, 255), pill_fill=pr.MINT)
        plates["winter"] = p6w

        p7 = self.bgs["sun"].copy()
        pr.draw_windows_app_frame(p7, (90, 460, 1110, 975), "Windows 桌面窗口 · 切换窗口自动跟随 & 落回任务栏", theme="vscode")
        pr.draw_windows_taskbar(p7, "11:20", dark=False)
        _banner_top(p7, "Windows PC × Android 手机四边全能种田抓鱼", "Windows 切换窗口自动跟随；Android 四边任意组合且不遮挡触控", pill_fill=pr.GOLD)
        plates["scene7"] = p7

        p8 = self.bgs["sun"].copy()
        pr.draw_windows_app_frame(p8, (130, 620, 1790, 980), "小猫园丁 · Cat-gardener | Windows & Android", theme="vscode")
        pr.draw_windows_taskbar(p8, "12:00", dark=False)
        dr8 = ImageDraw.Draw(p8)
        pr.draw_pill_tag(dr8, 960, 322, "Windows .exe & Android .apk · 实时昼夜天气桌面桌宠", fill=pr.MINT, text_fill=pr.CREAM, size=25)
        pr.draw_pill_tag(dr8, 960, 795, "GitHub: https://github.com/leonliu98/Cat-gardener", fill=pr.CARD_BG, text_fill=pr.OUTLINE, size=24)
        plates["scene8"] = p8

        return plates

    def render_frame(self, fi: int) -> Image.Image:
        t = fi / float(FPS)

        # 1) 0.0 - 5.2s: Real Desktop Window + SettingsPanel Reveal (single real cat)
        if t < 5.2:
            frame = self.plates["scene1"].copy()
            u = t / 5.2
            bx = float(280 + 280 * _ease_out(min(1.0, u / 0.65)))
            moving = u < 0.65
            c_act = "crawl" if moving else "knead"
            c_fi = int(t * (7 if moving else 5)) % (4 if moving else 6)
            self.r168.compose_strip_with_cat(
                frame, self.gm1, self.g1, 100, 368,
                [{"breed": "black", "act": c_act, "fi": c_fi, "x": bx, "moving": moving}],
                dt=self.dt,
            )
            pop = _spring_pop(min(1.0, t / 0.80))
            _safe_composite(frame, self.logo_088, 640 - 310, int(-70 + 162 * pop) - 95)
            if t > 1.1:
                pr.draw_pill_tag(ImageDraw.Draw(frame), 640, 188, "窗口标题栏化身猫猫的阳光花田与小池塘", fill=pr.MINT, text_fill=pr.CREAM, size=22)
            if t > 2.0:
                pu = _ease_out((t - 2.0) / 0.55)
                px = int(1950 - (1950 - 1430) * pu)
                _safe_composite(frame, self.settings_panel, px, 235)
                if pu > 0.7:
                    pr.draw_pill_tag(ImageDraw.Draw(frame), 1620, 175, "右键呼出真实奶油纸质设置面板", fill=pr.CARD_BG, text_fill=pr.OUTLINE, size=21)

        # 2) 5.2 - 11.2s: 7 Breeds x 31 Habit Animations Catalog
        elif t < 11.2:
            lt = t - 5.2
            frame = self.plates["scene2"].copy()
            acts_row = [("idle", 0), ("pet1", 1), ("loaf", 2), ("knead", 2), ("groom", 3), ("birdwatch", 2), ("roll", 3)]
            cats_row = [{"breed": b[0], "act": act, "fi": (fi_0 + int(lt * 4)) % 3, "x": float(235 + i * 240)} for i, (b, (act, fi_0)) in enumerate(zip(pr.BREED_LABELS, acts_row))]
            self.r144.compose_strip_with_cat(frame, self.gm2, self.g2, 110, 464, cats_row, dt=self.dt)

            if lt < 3.0:
                showcase = [
                    ("black", "stretch", 6, "伸大懒腰", "全身舒展咕噜"),
                    ("calico", "knead", 6, "踩奶踏踏", "开心亮出小肉垫"),
                    ("orange", "scratch", 6, "后脚挠痒", "甩头挠耳朵超拟真"),
                    ("siamese", "yawn", 5, "张嘴打哈欠", "犯困眯眼想打盹"),
                    ("cow", "play", 6, "扑抓玩耍", "亮爪扑咬窗前微风"),
                    ("blue", "roll", 6, "晒太阳翻肚", "四脚朝天蹭草坪"),
                ]
            else:
                showcase = [
                    ("black", "loaf", 6, "揣手慢眨眼", "眯眼犯困超治愈"),
                    ("siamese", "groom", 6, "舔爪洗脸", "仔细打理小胡须"),
                    ("calico", "birdwatch", 6, "盯飞虫咯咯叫", "窗台发现目标"),
                    ("orange", "fertilize", 6, "抱袋撒有机肥", "作物 3 倍加速生长"),
                    ("cow", "splash", 6, "池塘踩水戏水", "激起欢快小水花"),
                    ("blue", "fish", 6, "双爪抱鱼炫耀", "一把捞起大金鱼"),
                ]
            cw, ch = 266, 390
            for idx, (br, act, f_cnt, tit, sub) in enumerate(showcase):
                bx0 = 105 + idx * 290
                by0 = 555
                cim = self.r168.cat_pil(br, False, act, int(lt * 5.0) % f_cnt, dpi=180)
                frame.alpha_composite(cim, (bx0 + (cw - cim.width) // 2, by0 + 240 - cim.height))
                dr = ImageDraw.Draw(frame)
                dr.text((bx0 + cw // 2, by0 + 296), tit, font=pr.get_font(25, "bold"), fill=pr.OUTLINE, anchor="mm")
                dr.text((bx0 + cw // 2, by0 + 342), sub, font=pr.get_font(18, "reg"), fill=(108, 84, 68, 255), anchor="mm")

        # 3) 11.2 - 19.6s: Real Water -> Fertilize 3x -> Fruit Harvest
        elif t < 19.6:
            frame = self.plates["scene3"].copy()
            if t < 14.2:
                lt = t - 11.2
                _banner_top(frame, "全自动园丁 ① ：主动发现缺水浇灌", "水滴精准落入花心，枯萎花苗瞬间恢复翠绿 Q 弹", pill_fill=pr.MINT)
                self.g3.plants[1].water = 1.0 if lt > 2.0 else 0.20
                if abs(lt - 2.0) < 0.04:
                    self.g3.plants[1].stage = 2
                    self.g3.plants[1].pop = 1.0
                self.gm3.advance(self.g3, self.dt, int(t * 1000))
                self.r168.compose_strip_with_cat(
                    frame, self.gm3, self.g3, 220, 565,
                    [{"breed": "black", "act": "water", "fi": int(lt * 4.5) % 6, "x": 850.0, "job": 2, "job_plant": 1}],
                    dt=self.dt, pour_front=True,
                )
            elif t < 16.8:
                lt = t - 14.2
                _banner_top(frame, "全自动园丁 ② ：抱牛皮纸袋施肥加速", "倾倒有机肥颗粒 → 金绿营养星光萦绕 → 3 倍高速成长！", fill=(255, 214, 96, 255), pill_fill=pr.GOLD)
                if not self.s3_fert_done and lt > 0.35:
                    self.s3_fert_done = True
                    self.gm3.fert_burst_plant = 2
                    self.g3.plants[2].fert = 45.0
                if lt > 1.7 and self.g3.plants[2].stage < 2:
                    self.g3.plants[2].stage = 2
                    self.g3.plants[2].pop = 1.0
                self.gm3.advance(self.g3, self.dt, int(t * 1000))
                self.r168.compose_strip_with_cat(
                    frame, self.gm3, self.g3, 220, 565,
                    [{"breed": "calico", "act": "fertilize", "fi": int(lt * 5.0) % 6, "x": 1060.0, "job": 8, "job_plant": 2}],
                    dt=self.dt, pour_front=False,
                )
            else:
                lt = t - 16.8
                _banner_top(frame, "全自动园丁 ③ ：麦子与果树摇枝收获", "摇晃果树掉落弹跳红苹果 / 橘子 / 樱桃 / 麦粒，收完继续成长！", pill_fill=pr.CORAL)
                if not self.s3_harv_done and lt > 0.25:
                    self.s3_harv_done = True
                    self.gm3.harvest_burst_plant = 2
                self.gm3.advance(self.g3, self.dt, int(t * 1000))
                self.r168.compose_strip_with_cat(
                    frame, self.gm3, self.g3, 220, 565,
                    [{"breed": "orange", "act": "harvest", "fi": int(lt * 7.5) % 6, "x": 1100.0, "job": 6, "job_plant": 2}],
                    dt=self.dt, pour_front=False,
                )

        # 4) 19.6 - 25.0s: Real Pond Mode (1 active cat splashing then catching koi!)
        elif t < 25.0:
            lt = t - 19.6
            frame = self.plates["pond"].copy()
            if lt < 2.6:
                bx = 440.0 + 360.0 * _ease_out(lt / 2.6)
                c_fi = 1 if (int(lt * 8.0) % 2 == 0) else 3
                self.r168.compose_strip_with_cat(
                    frame, self.gm4, self.g4, 150, 560,
                    [{"breed": "black", "act": "splash", "fi": c_fi, "x": bx, "job": 12, "moving": True}],
                    dt=self.dt, pond_mode=True, pour_front=True,
                )
                pr.draw_pill_tag(ImageDraw.Draw(frame), int(bx), 340, "浅水踏浪扑腾 · 激起动态波纹与水花", fill=pr.CARD_BG, text_fill=pr.OUTLINE, size=21)
            else:
                flt = lt - 2.6
                f_idx = min(5, int(flt * 2.4))
                if not self.s4_caught_once and f_idx >= 2:
                    self.s4_caught_once = True
                    if self.g4.fishes:
                        self.gm4.pond_splash_x = 1040.0 - 150.0
                self.r168.compose_strip_with_cat(
                    frame, self.gm4, self.g4, 150, 560,
                    [{"breed": "orange", "act": "fish", "fi": f_idx, "x": 1040.0, "job": 10, "job_plant": 0}],
                    dt=self.dt, pond_mode=True, pour_front=(f_idx < 2),
                )
                if f_idx >= 2:
                    pr.draw_pill_tag(ImageDraw.Draw(frame), 1040, 340, "双爪捞起大金鱼高高炫耀！", fill=pr.GOLD, text_fill=pr.OUTLINE, size=22)
                else:
                    pr.draw_pill_tag(ImageDraw.Draw(frame), 1040, 340, "蹲伏盯紧游弋的彩锦鲤...", fill=pr.CARD_BG, text_fill=pr.OUTLINE, size=21)

        # 5) 25.0 - 29.8s: Real Swap Hiss Duel
        elif t < 29.8:
            lt = t - 25.0
            frame = self.plates["scene5"].copy()
            if lt < 0.7:
                u = lt / 0.7
                lx, rx = 740.0, 1460.0 - 340.0 * _ease_out(u)
                act_l, fi_l, fl_l = "idle", int(lt * 5) % 4, False
                act_r, fi_r = "crawl", int(lt * 8) % 4
                bub_l, bub_r, bub_m = None, None, None
            elif lt < 3.1:
                lx, rx = 720.0, 1120.0
                act_l, fi_l, fl_l = "hiss", min(7, int((lt - 0.7) * 9.0) % 8), False
                act_r, fi_r = "hiss", min(7, int((lt - 0.7) * 9.0 + 2) % 8)
                bub_l = "hiss1" if (int((lt - 0.7) * 2) % 2 == 0) else "shock"
                bub_r = "hiss2"
                bub_m = "shock" if lt < 2.0 else None
            else:
                u = (lt - 3.1) / 1.7
                lx = 720.0 - 470.0 * _ease_out(u)
                rx = 1120.0 - 170.0 * _ease_out(u)
                act_l, fi_l, fl_l = "crawl", int(lt * 9) % 4, True
                act_r = "leap" if u < 0.45 else "pet1"
                fi_r = int(lt * 6) % 3
                bub_l, bub_r, bub_m = None, ("hiss2" if u < 0.4 else None), None

            cats5 = []
            if lx > 210:
                cats5.append({"breed": "black", "act": act_l, "fi": fi_l, "x": lx, "flip": fl_l, "bubble": bub_l, "bob_px": math.sin(t * 15) * 4})
            cats5.append({"breed": "siamese", "act": act_r, "fi": fi_r, "x": rx, "flip": True, "bubble": bub_r, "bob_px": math.cos(t * 15) * 4})
            self.r192.compose_strip_with_cat(frame, self.gm5, self.g5, 180, 600, cats5, dt=self.dt)
            if bub_m:
                bim = self.r192.bubble_pil(bub_m, 192)
                if bim is not None:
                    frame.alpha_composite(bim, (925 - bim.width // 2, 410))

        # 6) 29.8 - 33.8s: Time-of-Day + Live Weather -> Winter Christmas Edition
        elif t < 33.8:
            lt = t - 29.8
            if lt < 1.7:
                frame = self.plates["dusk_rain"].copy()
                self.r168.compose_strip_with_cat(
                    frame, self.gm6_rain, self.g6_rain, 140, 560,
                    [{"breed": "calico", "act": "loaf", "fi": int(t * 4) % 6, "x": 810.0}],
                    dt=self.dt, time_phase="dusk", weather="rain",
                )
            else:
                frame = self.plates["winter"].copy()
                self.r168.compose_strip_with_cat(
                    frame, self.gm6_win, self.g6_win, 140, 560,
                    [{"breed": "black", "xmas": True, "act": "loaf", "fi": int(t * 4) % 6, "x": 810.0}],
                    dt=self.dt, xmas_tree=True, snow_enabled=True, time_phase="night", weather="snow",
                )

        # 7) 33.8 - 37.2s: Windows PC + Real Android 4-Edge Showcase
        elif t < 37.2:
            lt = t - 33.8
            frame = self.plates["scene7"].copy()
            bx = float(340 + 260 * math.sin(lt * 1.1))
            fl = math.cos(lt * 1.1) < 0
            self.r168.compose_strip_with_cat(
                frame, self.gm7, self.g7, 90, 460,
                [{"breed": "orange", "act": "crawl", "fi": int(t * 7) % 4, "x": bx, "flip": fl, "moving": True}],
                dt=self.dt,
            )
            py_shift = int(240 * (1.0 - _ease_out(min(1.0, lt / 0.55))))
            _safe_composite(frame, self.android_phone, 1500 - 220, 610 + py_shift - 410)

        # 8) 37.2 - 40.0s: Final Store / GitHub CTA End Card
        else:
            lt = t - 37.2
            frame = self.plates["scene8"].copy()
            pop = _spring_pop(min(1.0, lt / 0.6))
            _safe_composite(frame, self.logo_118, 960 - 410, int(175 - 24 * (1.0 - pop)) - 120)
            end_cast = [
                (260, "black", "stretch", 6),
                (460, "siamese", "pet1", 3),
                (670, "calico", "fertilize", 6),
                (890, "orange", "fish", 6),
                (1100, "cow", "play", 6),
                (1300, "blue", "loaf", 6),
                (1480, "ragdoll", "roll", 6),
            ]
            cats8 = [{"breed": br, "act": act, "fi": int(t * 6) % nf, "x": float(cx), "flip": (cx > 960)} for cx, br, act, nf in end_cast]
            self.r144.compose_strip_with_cat(frame, self.gm8, self.g8, 130, 620, cats8, dt=self.dt, xmas_tree=True)

        return frame.convert("RGB")


def main():
    out_dir = os.path.join(pr.PROJ, "promo", "steam")
    os.makedirs(out_dir, exist_ok=True)
    director = TrailerDirector()

    if "--preview-samples" in sys.argv:
        sample_dir = r"d:\users\a056521\.gemini\antigravity\brain\2e8e4371-1bd3-4f3b-9218-2a185e0a59b2\scratch"
        os.makedirs(sample_dir, exist_ok=True)
        for sec in (3.0, 12.6, 21.0, 23.8, 30.8, 32.8, 35.5, 38.5):
            # Fast-step a couple warmup frames right around the target timestamp for particles
            f_idx = int(round(sec * FPS))
            for k in range(max(0, f_idx - 12), f_idx + 1):
                img = director.render_frame(k)
            p = os.path.join(sample_dir, f"trailer_t{sec:.1f}.png")
            img.save(p)
            print("SAMPLE:", p)
        return

    wav_path = os.path.join(pr.PROJ, "promo", "_bg", "trailer_audio.wav")
    steam_audio.generate_trailer_wav(wav_path, total_secs=DURATION)
    mp4_path = os.path.join(out_dir, "小猫园丁_Steam宣传片_1080p60.mp4")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    cmd = [
        ffmpeg_exe, "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", wav_path,
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        mp4_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    for fi in range(TOTAL_FRAMES):
        rgb = director.render_frame(fi)
        proc.stdin.write(rgb.tobytes())
        if (fi + 1) % 360 == 0:
            print(f"Encoded {fi + 1}/{TOTAL_FRAMES} frames ({(fi + 1) / FPS:.1f}s)...", flush=True)

    proc.stdin.close()
    stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed ({rc}): {stderr_out[-600:]}")
    size_mb = os.path.getsize(mp4_path) / (1024 * 1024)
    print(f"DONE! Saved Steam Trailer: {mp4_path} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
