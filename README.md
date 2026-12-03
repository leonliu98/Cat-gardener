# 小猫园丁 · Cat-gardener

一只在 Windows 桌面与活动窗口标题栏上漫步、晒太阳、照料花草、抓鱼、还能在冬日伴着雪花与圣诞树陪你的 2D 桌面猫咪小组件，也会跟着电脑时间和本地天气慢慢切换，甚至还有手机版！

> **Cat-gardener (小猫园丁)** is a lightweight 2D Windows desktop pet, windowsill garden & lotus fish pond widget. Watch your cat stroll across active window title bars, nap in the sun, tend crops or catch koi, adapt to local time-of-day & live weather, and celebrate winter with falling snow and a twinkling Christmas tree — also available on Android!

---

## 中文介绍

### 功能特性

- **7 种可选猫咪与丰富真实猫咪习性动作（统一手绘粗描边卡通画风）**
  - 小黑猫、暹罗猫、三花猫、橘猫、奶牛猫、英短蓝猫、布偶猫
  - 共 **31 组动画动作**：除漫步、爬窗、照料、**浇水与抱袋施肥**、小憩大睡与抚摸互动外，还包含符合真实猫咪习性的**揣手面包（含慢眨眼）、踩奶踏踏、后脚挠耳朵、窗边盯飞虫咯咯叫、晒太阳翻肚皮、伸懒腰、舔爪洗脸、扑抓玩耍、张嘴打哈欠**、**摇树收获果实**，以及小池塘专属的**踩水戏水、扑爪抓鱼炫耀**动作；所有动作统一软萌大头圆帽透耳 Q 版画风与身形比例
- **窗台花田 / 鱼儿小池塘 一键切换**
  - 可将窗口花田切换为清澈的**荷叶小池塘**：塘中游弋金鱼、蓝青鳉、柠檬鱼与丹顶锦鲤，水波随微风摇曳、触碰激起涟漪，猫咪会踩进浅水扑腾戏水，或蹲伏盯鱼后一把捞出珊瑚色金鱼炫耀！
- **猫咪切换互哈演出（参考 KuroCat 换班互动节奏）**
  - 切换猫咪时，新猫从侧边登场与原猫上演「对峙 → 亮爪拍击 → 弓背炸毛互哈（含漫画气泡）→ 突进驱离 → 收背接管窗台」的连续互动动画
- **圣诞节日彩蛋与换装**
  - 可选圣诞帽 + 圣诞毛衣金铃铛装扮
  - 窗台右侧闪灯圣诞树彩蛋（带礼物盒装饰）与漫天飘落的白雪特效
- **12 种窗台作物与浇水施肥互动**
  - 薄荷、雏菊、多肉、圣诞红、冬青、向日葵、郁金香、仙人掌，以及**麦子、苹果树、橘子树、樱桃树**（各含 3 个生长阶段与枯萎/浇水/施肥星光状态）
  - **猫咪施肥**：猫咪会怀抱牛皮纸小绿叶肥料袋撒下琥珀色有机肥颗粒，被施肥的作物会持续闪耀营养星光并获得 **3 倍成长加速**、更快二次结果与更丰盛的收获果实掉落
  - 成熟的小麦与果树触发猫咪主动收获动作：摇晃枝干并掉落弹跳的苹果/橘子/樱桃/麦粒粒子，收获后恢复开花生长状态继续结果
  - 加高细腻锯齿苔藓与细密草叶质感，猫咪走过时爪下高草会明显倒伏贴地并留下逐渐缓慢站起的压痕轨迹
- **智能窗口吸附与自动切换（参考 `buyicxp/window-gardener`）**
  - 切换前台活动窗口时，小猫与花田/池塘**同步自动迁移**；窗口最大化或靠顶空间不足时平滑落至任务栏上方，离开桌面后自动爬回最近窗口。
- **昼夜时段光影 × 本地实时天气联动**
  - 自动读取电脑时间切换**清晨 / 中午 / 黄昏 / 晚上（含夜晚萤火虫闪烁）**四个时段 2D LUT 氛围色调，并请求本地天气自动呈现**晴天 / 雨天（雨丝与溅水花）/ 下雪**；同时支持在奶油设置面板与托盘菜单手动自由指定。
- **实用桌面体验与低功耗优化**
  - 核心渲染全链路预乘 uint8 BGRA 单缓冲、2D LUT 查表上色与矢量草叶批处理，大幅降低桌面常驻 CPU 与内存占用。
  - 支持 `30 / 45 / 60 / 120` FPS 刷新帧率自由切换（≥ 60 FPS 自动启用高精度定时器）
  - 支持开机自启动开关（写入 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`）
  - 奶油纸质分层设置面板 + 系统托盘菜单，适配多显示器与高 DPI 缩放

### 本地运行与打包

环境要求：Windows 10/11 + Python 3.10+

```powershell
pip install pillow numpy psutil pyinstaller
python main.py
```

打包为单文件绿色版 `.exe`：

```powershell
pyinstaller --noconfirm --clean "小猫园丁.spec"
```

### Android 手机端（四边环绕悬浮桌宠 + 花田/池塘）

- 原生 Kotlin 工程位于 [`android/`](./android)，直接复用仓库共享的 7×31 组猫咪与 12 种作物素材（排除 `base_cat` 模板以精简体积）。
- 支持两种玩法：
  1. **手机四边全能悬浮（需悬浮窗权限 `SYSTEM_ALERT_WINDOW`）**：支持独立勾选或一键全开**底部边 / 顶部边 / 左侧边 / 右侧边**，每一边均可自由切换「**窗台花田种菜**」或「**鱼儿小池塘抓鱼戏水**」，小猫会在已开启的四条边之间巡逻；同样内置**昼夜光影与实时天气系统**；非猫咪区域点击完全穿透，不影响正常刷其他 App。
  2. **App 内免权限试玩台**：打开应用即可直接在奶油纸质模拟窗台上摸猫、喂肥、摇果树、抓鱼戏水、切换天气与时段光影，并实时预览四边布局与换猫互哈对决。
- 已配置 GitHub Actions 自动构建（[`.github/workflows/android-build.yml`](./.github/workflows/android-build.yml)），每次推送会自动运行单元测试并打包可直装的 `CatGardener-Android.apk` 发布至 [Releases](https://github.com/leonliu98/Cat-gardener/releases/tag/android-latest)。

### Steam 风格宣发物料与宣传视频（100% 软件实景画面）

- 商店胶囊图、8 张 `1920×1080` 软件实景宣传截图（均由桌面/安卓真实渲染引擎与奶油纸质面板直接出图）以及 `1080p @ 60fps` 配乐配音完整宣传片保存在 [`promo/steam/`](./promo/steam)（包含 [`小猫园丁_Steam宣传片_1080p60.mp4`](./promo/steam/%E5%B0%8F%E7%8C%AB%E5%9B%AD%E4%B8%81_Steam%E5%AE%A3%E4%BC%A0%E7%89%87_1080p60.mp4)）。

---

## English Description

### Features

- **7 Cat Breeds & 31 Habit-Driven Animations in Unified 2D Line Art**
  - Black Cat, Siamese, Calico, Orange Tabby, Tuxedo (Cow), British Shorthair Blue, and Ragdoll
  - Features **31 cat animations** inspired by authentic feline habits with unified chibi proportions & art style: strolling, window climbing, watering, **pouch fertilizing**, napping, **cat-loafing with slow blinks, paw kneading ("making biscuits"), hind-leg ear scratching, window birdwatching chatter ("ekekek"), sunbathing belly rolls, stretching, paw-licking grooming, playful pouncing, big yawns**, **branch-shaking fruit harvesting**, plus **pond water splashing & koi catching**
- **Switchable Flower Garden / Lotus Fish Pond Mode**
  - Toggle between lush crop windowsills and a rippling **Lotus Fish Pond** with swimming goldfish, azure killifish, lemon tetra, and scarlet koi — watch your cat splash water droplets or pounce to scoop up a wriggling fish!
- **KuroCat-Inspired Swap Hissing Animation**
  - Switching breeds triggers a multi-beat handover duel: approaching stroll, paw swat, arched-back bristling & mutual hissing with comic speech bubbles, forward lunge retreat, and smooth takeover
- **Christmas Outfits & Seasonal Easter Eggs**
  - Optional Santa hat & red-and-white Christmas sweater with golden bell for every cat breed
  - Twinkling Christmas tree with gift boxes on the windowsill, snow-dusted grass crest, and gently falling snowflakes
- **12 Sill Crops, Fertilizing Boost & Tall Crushable Grass**
  - Mint, Daisy, Succulent, Poinsettia, Holly, Sunflower, Tulip, Cactus, plus **Wheat, Apple Tree, Orange Tree, and Cherry Tree** (3 growth stages each with watering, fertilizing, and wilting states)
  - **Cat Fertilizing**: Cats hold a kraft leaf-badge fertilizer pouch and pour amber nutrient granules onto crops, granting floating nutrient sparkles, **3x faster growth**, quicker fruiting cycles, and extra harvest drops
  - Cats proactively harvest ripe wheat & fruit trees: trees/stalks shake while shiny apples, tangerines, cherries, or golden grains bounce onto the grass before regrowing from blossoms
  - Tall delicate jagged moss & dense fine grass blades that flatten visibly into a crushed trail beneath the cat's paws and gradually spring back upright
- **Smart Window Attachment & Automatic Switching (`buyicxp/window-gardener` logic)**
  - Switching active foreground windows moves both your cat and its garden/pond strip simultaneously; maximized or top-snapped windows seamlessly drop the garden onto the Windows taskbar.
- **Time-of-Day Lighting & Live Local Weather**
  - Automatically adapts 2D LUT lighting across **Dawn, Noon, Dusk, and Night (with twinkling fireflies)** based on system clock, and polls live weather for **Sunny, Rain (falling streaks, splashes & wet crop sheen), and Snow**, with manual overrides in the Settings Panel and tray menu.
- **Smooth & Lightweight Desktop Integration**
  - Optimized single-buffer premultiplied uint8 BGRA pipeline, 2D LUT color grading, and vectorized grass/pond rendering for low background CPU & RAM footprint.
  - Selectable refresh rates (`30 / 45 / 60 / 120` FPS with high-precision timer support at ≥ 60 FPS)
  - One-click Windows startup toggle (`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`)
  - Cream-paper layered Settings Panel, system tray controls, multi-monitor & high-DPI support

### Quick Start & Build (Windows 10/11)

```powershell
pip install pillow numpy psutil pyinstaller
python main.py
```

Build a standalone `.exe`:

```powershell
pyinstaller --noconfirm --clean "小猫园丁.spec"
```

### Android Edition (4-Edge Overlay Pet + Sandbox)

- Native Kotlin project in [`android/`](./android), sharing all `cats/` (7×31 animations), `plants/`, and `christmas/` sprite sheets from the repository.
- Features multi-select **4-edge screen support** (Bottom, Top, Left, Right — toggle any combination or enable all 4 sides!) where every edge can host either the interactive crop garden or the **Lotus Fish Pond**, complete with **Time-of-Day & Live Weather effects**, zero touch interference with underlying apps, and an instant in-app interactive sandbox.
- Automated GitHub Actions workflow ([`.github/workflows/android-build.yml`](./.github/workflows/android-build.yml)) runs unit tests (`testDebugUnitTest`), builds `CatGardener-Android.apk` (`assembleDebug`), and publishes it to [Releases](https://github.com/leonliu98/Cat-gardener/releases/tag/android-latest).

### Steam Store Promo Kit & Launch Trailer

- Steam store capsules, 8× `1920×1080` real-engine screenshots (rendered directly via the app's `GardenManager`, `CatSpriteSet`, and `SettingsPanel` UI), and the scored `1080p @ 60fps` Launch Trailer (`小猫园丁_Steam宣传片_1080p60.mp4`) are included in [`promo/steam/`](./promo/steam).

---

## 开源许可 / License

本项目基于 **[PolyForm Noncommercial License 1.0.0](./LICENSE)** 发布（仅限非商业用途）。  
This project is licensed under the **[PolyForm Noncommercial License 1.0.0](./LICENSE)** (noncommercial use only).

- 官方条款 / Official text: <https://polyformproject.org/licenses/noncommercial/1.0.0>
- 完整许可全文见仓库根目录 [`LICENSE`](./LICENSE)。

### 上游致谢与第三方许可 / Acknowledgements

本项目在桌面窗台机制、部分基础素材与换猫互哈互动设计上参考了以下采用 **MIT License** 开源的项目：  
Inspired by the mechanics, base sprites, and swap-handover design of these **MIT-licensed** open-source projects:

- [buyicxp/window-gardener](https://github.com/buyicxp/window-gardener)（MIT License）
- [qianyiai/KuroCat](https://github.com/qianyiai/KuroCat)（MIT License）
