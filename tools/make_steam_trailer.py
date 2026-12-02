"""Render a 1080p @ 60fps Steam Store Launch Trailer MP4 (40s) with Pond Fishing & 4-Edge Android showcase."""
import math
import os
import random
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


def _paste_center(canvas: Image.Image, im: Image.Image, cx: int, bottom_y: int):
    canvas.alpha_composite(im, (cx - im.width // 2, bottom_y - im.height))


def _banner_top(canvas: Image.Image, title: str, subtitle: str, fill=(255, 208, 88, 255), pill_fill=pr.MINT):
    dr = ImageDraw.Draw(canvas)
    pr.draw_text_outlined(dr, (960, 78), title, pr.get_font(48, "bold"), fill=fill, stroke_fill=pr.OUTLINE, stroke_w=4, anchor="mm")
    if subtitle:
        pr.draw_pill_tag(dr, 960, 142, subtitle, fill=pill_fill, text_fill=pr.CREAM if pill_fill != pr.CARD_BG else pr.OUTLINE, size=22)


def build_scene_plates(bgs: dict[str, Image.Image]) -> dict[str, Image.Image]:
    plates = {}

    p1 = bgs["sun"].copy()
    pr.draw_mock_app_window(p1, (140, 420, 1130, 1010), "VS Code · window-gardener/main.py", theme="vscode")
    pr.draw_mock_app_window(p1, (1020, 500, 1810, 1020), "Chrome · 桌面花园日报", theme="light")
    plates["scene1"] = p1

    p2 = bgs["sun"].copy()
    pr.draw_shadow_rounded(p2, (110, 430, 1810, 995), radius=26, fill=(255, 253, 247, 242), stroke_w=5, shadow_offset=(0, 10), shadow_alpha=60)
    pr.draw_mock_app_window(p2, (140, 620, 1780, 970), "猫咪习性图鉴 · 31 组动作循环", theme="vscode")
    plates["scene2"] = p2

    p3 = bgs["sun"].copy()
    pr.draw_mock_app_window(p3, (220, 560, 1700, 1010), "Cat-gardener · 园丁猫全自动养护", theme="vscode")
    plates["scene3"] = p3

    p_pond = bgs["sun"].copy()
    pr.draw_mock_app_window(p_pond, (150, 565, 1770, 1010), "Pond Mode · 窗台荷叶小池塘", theme="vscode")
    plates["pond"] = p_pond

    p4 = bgs["sun"].copy()
    pr.draw_mock_app_window(p4, (190, 600, 1730, 1015), "桌面主窗台 · 换猫互哈对决现场", theme="vscode")
    plates["scene4"] = p4

    p5 = bgs["winter"].copy()
    pr.draw_mock_app_window(p5, (140, 560, 1780, 995), "Winter Edition · 雪夜圣诞窗台", theme="vscode")
    plates["scene5"] = p5

    p6 = bgs["sun"].copy()
    pr.draw_mock_app_window(p6, (90, 490, 1120, 990), "Windows PC · 花田 / 池塘一键切换", theme="vscode")
    plates["scene6"] = p6

    p7 = bgs["sun"].copy()
    pr.draw_mock_app_window(p7, (130, 610, 1790, 1015), "小猫园丁 · Cat-gardener | Windows & Android", theme="vscode")
    plates["scene7"] = p7

    return plates


def render_frame(fi: int, plates: dict[str, Image.Image], bank: pr.PromoSpriteBank) -> Image.Image:
    t = fi / float(FPS)

    # 1) 0.0 - 5.2s: Hook & Logo Reveal
    if t < 5.2:
        frame = plates["scene1"].copy()
        walk_u = t / 5.2
        bx = int(260 + 520 * _ease_out(min(1.0, walk_u * 1.15)))
        pr.draw_sill_garden_strip(
            frame, bank, 140, 1130, 420,
            [(0, 2, 0.12, 1.0, 0.0), (5, 2, 0.34, 1.0, 0.0), (8, 2, 0.68, 1.0, 1.0), (9, 2, 0.88, 1.0, 1.0)],
            plant_unit_h=38, lawn=0.95, sway_t=t, cat_crush_xs=[bx],
        )
        pr.draw_sill_garden_strip(
            frame, bank, 1020, 1810, 500,
            [(6, 2, 0.22, 1.0, 0.0), (10, 2, 0.54, 1.0, 0.0), (11, 2, 0.84, 1.0, 1.0)],
            plant_unit_h=34, lawn=0.92, sway_t=t + 0.5, cat_crush_xs=[1280],
        )
        c_act = "crawl" if t < 3.6 else "knead"
        c_fi = int(t * 7) % (4 if c_act == "crawl" else 6)
        _paste_center(frame, bank.cat("black", False, c_act, c_fi, 132), bx, 420)
        _paste_center(frame, bank.cat("orange", False, "loaf", int(t * 3) % 6, 130, flip=True), 1280, 500)

        pop = _spring_pop(min(1.0, t / 0.85))
        pr.draw_game_logo(frame, 960, int(-80 + 195 * pop), scale=1.06, bank=bank)
        if t > 1.2:
            pr.draw_pill_tag(ImageDraw.Draw(frame), 960, 222, "你的桌面窗口，变身治愈花田与小池塘", fill=pr.MINT, text_fill=pr.CREAM, size=24)

    # 2) 5.2 - 11.2s: 7 Breeds x 31 Feline Habit Animations
    elif t < 11.2:
        lt = t - 5.2
        frame = plates["scene2"].copy()
        _banner_top(frame, "7 种猫咪毛色 × 31 组真实习性动作", "揣手 · 踩奶 · 挠痒 · 翻肚 · 盯飞虫 · 池塘抓鱼戏水")
        pr.draw_sill_garden_strip(
            frame, bank, 140, 1780, 620,
            [(0, 2, 0.08, 1.0, 0.0), (8, 2, 0.50, 1.0, 0.0), (10, 2, 0.92, 1.0, 1.0)],
            plant_unit_h=34, lawn=0.95, sway_t=t,
            cat_crush_xs=[310, 635, 960, 1285, 1610],
        )
        if lt < 3.0:
            showcase = [
                ("black", "loaf", "揣手慢眨眼"),
                ("calico", "knead", "开心踩奶"),
                ("orange", "scratch", "后脚挠耳朵"),
                ("siamese", "yawn", "张嘴打哈欠"),
                ("ragdoll", "groom", "舔爪洗脸"),
            ]
        else:
            showcase = [
                ("cow", "stretch", "伸大懒腰"),
                ("blue", "roll", "翻肚晒太阳"),
                ("black", "birdwatch", "盯飞虫咯咯叫"),
                ("orange", "play", "扑抓玩耍"),
                ("calico", "pet1", "摸摸头贴贴"),
            ]
        xs = [310, 635, 960, 1285, 1610]
        dr = ImageDraw.Draw(frame)
        for cx, (br, act, lbl) in zip(xs, showcase):
            f_cnt = 5 if act == "yawn" else (3 if act == "pet1" else 6)
            cim = bank.cat(br, False, act, int(lt * 6.0) % f_cnt, 142, flip=(cx > 960))
            _paste_center(frame, cim, cx, 620)
            pr.draw_pill_tag(dr, cx, 672, lbl, fill=pr.CARD_BG, text_fill=pr.OUTLINE, size=20)

    # 3) 11.2 - 19.6s: Water -> Fertilize 3x -> Fruit Harvest
    elif t < 19.6:
        frame = plates["scene3"].copy()
        if t < 14.2:
            lt = t - 11.2
            _banner_top(frame, "全自动园丁 ① ：主动发现缺水浇灌", "水滴精准落入花心，枯萎花苗瞬间恢复翠绿 Q 弹", pill_fill=pr.MINT)
            plants_spec = [(5, 2, 0.14, 1.0, 0.0), (6, 2 if lt > 2.0 else 1, 0.48, 0.9, 0.0), (8, 2, 0.72, 1.0, 0.0), (9, 2, 0.90, 1.0, 0.0)]
            w_arc = (755.0, 865.0) if 0.5 < lt < 2.6 else None
            pr.draw_sill_garden_strip(frame, bank, 220, 1700, 560, plants_spec, plant_unit_h=44, sway_t=t, cat_crush_xs=[650], water_arc=w_arc)
            _paste_center(frame, bank.cat("black", False, "water", int(lt * 4.5) % 6, 152), 645, 560)
        elif t < 16.8:
            lt = t - 14.2
            _banner_top(frame, "全自动园丁 ② ：抱牛皮纸袋施肥加速", "倾倒有机肥颗粒 → 金绿营养星光萦绕 → 3 倍高速成长！", fill=(255, 214, 96, 255), pill_fill=pr.GOLD)
            st_grow = 2 if lt > 1.7 else 1
            plants_spec = [(5, 2, 0.14, 1.0, 0.0), (6, 2, 0.42, 1.0, 0.0), (9, st_grow, 0.62, 1.0, 25.0), (8, 2, 0.88, 1.0, 20.0)]
            f_arc = (905.0, 1025.0) if 0.3 < lt < 2.2 else None
            pr.draw_sill_garden_strip(frame, bank, 220, 1700, 560, plants_spec, plant_unit_h=44, sway_t=t, cat_crush_xs=[835], fert_arc=f_arc)
            _paste_center(frame, bank.cat("calico", False, "fertilize", int(lt * 5.0) % 6, 152), 835, 560)
        else:
            lt = t - 16.8
            _banner_top(frame, "全自动园丁 ③ ：麦子与果树摇枝收获", "摇晃果树掉落弹跳苹果 / 橘子 / 樱桃 / 金麦粒，收完继续开花结果！", pill_fill=pr.CORAL)
            plants_spec = [(5, 2, 0.14, 1.0, 0.0), (8, 2, 0.46, 1.0, 20.0), (9, 2, 0.64, 1.0, 25.0), (11, 2, 0.86, 1.0, 0.0)]
            drops = []
            rng_d = random.Random(303)
            for k in range(10):
                dt_k = max(0.0, lt - k * 0.13)
                if dt_k <= 0.0:
                    continue
                x0 = 1045 + rng_d.uniform(-45, 55)
                vx = rng_d.uniform(-70, 75)
                y0 = 420 + rng_d.uniform(-15, 20)
                vy0 = rng_d.uniform(-90, -25)
                y_cur = y0 + vy0 * dt_k + 420.0 * (dt_k ** 2)
                floor_y = 550.0
                if y_cur > floor_y:
                    y_cur = floor_y - abs(math.sin(dt_k * 8.5)) * min(38.0, 42.0 * math.exp(-dt_k * 1.1))
                x_cur = x0 + vx * min(dt_k, 1.2)
                col = [(228, 62, 58), (244, 190, 56), (242, 72, 62), (246, 148, 42)][k % 4]
                drops.append((x_cur, y_cur, col, k % 4 == 1))
            pr.draw_sill_garden_strip(frame, bank, 220, 1700, 560, plants_spec, plant_unit_h=44, sway_t=t, cat_crush_xs=[930], shake_idx=2, harvest_drops=drops)
            _paste_center(frame, bank.cat("orange", False, "harvest", int(lt * 7.5) % 6, 152), 930, 560)

    # 4) 19.6 - 25.0s: NEW! Lotus Fish Pond Mode (Splash & Catch Fish!)
    elif t < 25.0:
        lt = t - 19.6
        frame = plates["pond"].copy()
        _banner_top(frame, "全新「鱼儿小池塘」：戏水扑溅 · 抓鱼炫耀", "一键将花田改造成荷叶池塘，彩色锦鲤游弋其中，猫猫踩水又捕鱼！", fill=(108, 224, 240, 255), pill_fill=pr.MINT)
        pr.draw_pond_strip(frame, bank, 150, 1770, 565, unit_h=46, sway_t=t, snow=False, splash_xs=[500, 975, 1390])
        # Black cat splashing continuously, Orange catching & lifting fish cleanly at lt ~ 2.4s, Calico stalking!
        _paste_center(frame, bank.cat("black", False, "splash", int(lt * 7.0) % 6, 148), 500, 565)
        f_idx = min(5, int(lt * 2.2)) if lt < 3.4 else (3 + int(lt * 4) % 3)
        _paste_center(frame, bank.cat("orange", False, "fish", f_idx, 148), 975, 565)
        _paste_center(frame, bank.cat("calico", False, "fish", int(lt * 2.0) % 2, 148, flip=True), 1390, 565)
        dr = ImageDraw.Draw(frame)
        pr.draw_pill_tag(dr, 500, 325, "开心踏水四溅水花", fill=pr.CARD_BG, text_fill=pr.OUTLINE, size=21)
        if f_idx >= 2:
            pr.draw_pill_tag(dr, 975, 325, "一爪捞起大金鱼!", fill=pr.GOLD, text_fill=pr.OUTLINE, size=22)

    # 5) 25.0 - 29.8s: Swap Hiss Duel
    elif t < 29.8:
        lt = t - 25.0
        frame = plates["scene4"].copy()
        _banner_top(frame, "换猫名场面：弓背炸毛互哈对决", "切换品种触发「登场 → 炸毛互哈 → 漫画气泡 → 突进接管」", fill=pr.CORAL, pill_fill=pr.CARD_BG)
        if lt < 0.7:
            u = lt / 0.7
            lx = 760
            rx = int(1460 - 340 * _ease_out(u))
            act_l, fi_l = "idle", int(lt * 5) % 4
            act_r, fi_r = "crawl", int(lt * 8) % 4
            bub_l, bub_r, bub_m = None, None, None
        elif lt < 3.1:
            lx, rx = 740, 1130
            act_l, fi_l = "hiss", min(7, int((lt - 0.7) * 9.0) % 8)
            act_r, fi_r = "hiss", min(7, int((lt - 0.7) * 9.0 + 2) % 8)
            bub_l = "hiss1" if (int((lt - 0.7) * 2) % 2 == 0) else "shock"
            bub_r = "hiss2"
            bub_m = "shock" if lt < 2.0 else None
        else:
            u = (lt - 3.1) / 1.7
            lx = int(740 - 460 * _ease_out(u))
            rx = int(1130 - 170 * _ease_out(u))
            act_l, fi_l = "crawl", int(lt * 9) % 4
            act_r = "leap" if u < 0.45 else "pet1"
            fi_r = int(lt * 6) % 3
            bub_l, bub_r, bub_m = None, ("hiss2" if u < 0.4 else None), None

        pr.draw_sill_garden_strip(frame, bank, 190, 1730, 600, [(0, 2, 0.10, 1.0, 0.0), (8, 2, 0.25, 1.0, 1.0), (9, 2, 0.82, 1.0, 1.0)], plant_unit_h=42, sway_t=t, cat_crush_xs=[lx, rx])
        if lx > 210:
            cim_l = bank.cat("black", False, act_l, fi_l, 152, flip=(lt >= 3.1))
            _paste_center(frame, cim_l, lx, 600)
            if bub_l:
                bim = bank.bubble(bub_l, 146)
                frame.alpha_composite(bim, (lx - bim.width // 2, 600 - cim_l.height - bim.height - 12))
        cim_r = bank.cat("siamese", False, act_r, fi_r, 152, flip=True)
        _paste_center(frame, cim_r, rx, 600)
        if bub_r:
            bim2 = bank.bubble(bub_r, 146)
            frame.alpha_composite(bim2, (rx - bim2.width // 2, 600 - cim_r.height - bim2.height - 12))
        if bub_m:
            bimm = bank.bubble(bub_m, 124)
            frame.alpha_composite(bimm, (935 - bimm.width // 2, 355))

    # 6) 29.8 - 33.8s: Winter & Christmas Edition
    elif t < 33.8:
        frame = plates["scene5"].copy()
        _banner_top(frame, "冬日圣诞模式 · 飘雪、圣诞树与红帽金铃铛", "花田与池塘皆支持雪夜特效与全员圣诞装扮", fill=(255, 224, 128, 255), pill_fill=pr.MINT)
        pr.draw_sill_garden_strip(
            frame, bank, 140, 1780, 560,
            [(3, 2, 0.10, 1.0, 0.0), (4, 2, 0.28, 1.0, 0.0), (8, 2, 0.48, 1.0, 1.0), (9, 2, 0.64, 1.0, 1.0), (11, 2, 0.80, 1.0, 1.0)],
            plant_unit_h=44, lawn=0.95, snow=True, xmas_tree=True, tree_fi=int(t * 2.4) % 4, sway_t=t,
            cat_crush_xs=[340, 630, 950, 1280],
        )
        for cx, br, act, nf, fl in [
            (340, "black", "idle", 4, False),
            (630, "siamese", "fertilize", 6, False),
            (950, "orange", "fish", 6, False),
            (1280, "calico", "pet1", 3, True),
        ]:
            cim = bank.cat(br, True, act, int(t * 5) % nf, 148, flip=fl)
            _paste_center(frame, cim, cx, 560)
        pr.draw_snow_overlay(frame, W, H, t=t, seed=88, count=72)

    # 7) 33.8 - 37.2s: Windows PC + Android 4-Edge Multi-Side Farm & Pond!
    elif t < 37.2:
        lt = t - 33.8
        frame = plates["scene6"].copy()
        _banner_top(frame, "Windows PC × Android 手机四边全能种田抓鱼", "手机顶 / 底 / 左 / 右四边任意组合，小猫巡逻四边不挡触控", pill_fill=pr.GOLD)
        bx = int(310 + 180 * math.sin(lt * 1.1))
        pr.draw_sill_garden_strip(frame, bank, 90, 1120, 490, [(0, 2, 0.14, 1.0, 0.0), (8, 2, 0.46, 1.0, 1.0), (9, 2, 0.78, 1.0, 1.0)], plant_unit_h=38, xmas_tree=True, tree_fi=int(t * 2.2) % 4, sway_t=t, cat_crush_xs=[bx, 720])
        _paste_center(frame, bank.cat("black", False, "crawl", int(t * 7) % 4, 128, flip=(math.cos(lt * 1.1) < 0)), bx, 490)
        _paste_center(frame, bank.cat("orange", False, "loaf", int(t * 3) % 6, 126), 720, 490)
        py_shift = int(260 * (1.0 - _ease_out(min(1.0, lt / 0.6))))
        pr.draw_android_phone_mockup(frame, bank, 1500, 620 + py_shift, phone_h=710, t=t, four_edge=True, pond_mode=True)

    # 8) 37.2 - 40.0s: Final Steam Store CTA End Card
    else:
        lt = t - 37.2
        frame = plates["scene7"].copy()
        pop = _spring_pop(min(1.0, lt / 0.6))
        pr.draw_game_logo(frame, 960, int(195 - 25 * (1.0 - pop)), scale=1.28, bank=bank)
        pr.draw_sill_garden_strip(
            frame, bank, 130, 1790, 610,
            [(0, 2, 0.07, 1.0, 0.0), (8, 2, 0.25, 1.0, 1.0), (9, 2, 0.46, 1.0, 1.0), (10, 2, 0.68, 1.0, 1.0), (11, 2, 0.87, 1.0, 1.0)],
            plant_unit_h=44, lawn=0.95, xmas_tree=True, tree_fi=int(t * 2.5) % 4, sway_t=t,
            cat_crush_xs=[260, 480, 700, 940, 1180, 1410, 1610],
        )
        end_cast = [
            (260, "black", "splash", 6),
            (480, "siamese", "pet1", 3),
            (700, "calico", "fertilize", 6),
            (940, "orange", "fish", 6),
            (1180, "cow", "play", 6),
            (1410, "blue", "loaf", 6),
            (1610, "ragdoll", "roll", 6),
        ]
        for cx, br, act, nf in end_cast:
            _paste_center(frame, bank.cat(br, False, act, int(t * 6) % nf, 136, flip=(cx > 960)), cx, 610)
        dr = ImageDraw.Draw(frame)
        pr.draw_pill_tag(dr, 960, 355, "开源免费 · Windows .exe & Android .apk 现已发布", fill=pr.MINT, text_fill=pr.CREAM, size=27)
        pr.draw_pill_tag(dr, 960, 785, "GitHub: https://github.com/leonliu98/Cat-gardener", fill=pr.CARD_BG, text_fill=pr.OUTLINE, size=25)

    return frame.convert("RGB")


def main():
    out_dir = os.path.join(pr.PROJ, "promo", "steam")
    os.makedirs(out_dir, exist_ok=True)
    wav_path = os.path.join(pr.PROJ, "promo", "_bg", "trailer_audio.wav")
    steam_audio.generate_trailer_wav(wav_path, total_secs=DURATION)

    mp4_path = os.path.join(out_dir, "小猫园丁_Steam宣传片_1080p60.mp4")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    bgs = pr.load_bg_plates()
    bank = pr.PromoSpriteBank()
    plates = build_scene_plates(bgs)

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
        rgb = render_frame(fi, plates, bank)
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
