# 窗口园丁 · 桌面宠物扩展版 (Window Gardener)

一只在 Windows 桌面与活动窗口标题栏上漫步、晒太阳、照料花草、还能在冬日伴着雪花与圣诞树陪你的 2D 桌面猫咪小组件。

## 功能特性

- **7 种可选猫咪（统一手绘粗描边卡通画风）**
  - 小黑猫、暹罗猫、三花猫、橘猫、奶牛猫、英短蓝猫、布偶猫
- **猫咪切换互哈演出（参考 KuroCat 换班互动节奏）**
  - 切换猫咪时，新猫从侧边登场与原猫上演「对峙 → 亮爪拍击 → 弓背炸毛互哈（含漫画气泡）→ 突进驱离 → 收背接管窗台」的连续互动动画
- **圣诞节日彩蛋与换装**
  - 可选圣诞帽 + 圣诞毛衣金铃铛装扮
  - 窗台右侧闪灯圣诞树彩蛋（带礼物盒装饰）与漫天飘落的白雪特效
- **8 种窗台花草与原版动态草地**
  - 薄荷、雏菊、多肉、圣诞红、冬青、向日葵、郁金香、仙人掌（各含 3 个生长阶段与枯萎/浇水状态）
  - 还原细腻锯齿苔藓与细密草叶质感，猫咪走过时爪下草叶会向两侧压倒并产生回弹波纹
- **实用桌面体验**
  - 支持 `30 / 45 / 60 / 120` FPS 刷新帧率自由切换（≥ 60 FPS 自动启用高精度定时器）
  - 支持开机自启动开关（写入 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`）
  - 奶油纸质分层设置面板 + 系统托盘菜单，适配多显示器与高 DPI 缩放

## 本地运行与打包

环境要求：Windows 10/11 + Python 3.10+

```powershell
pip install pillow numpy psutil pyinstaller
python main.py
```

打包为单文件绿色版 `.exe`：

```powershell
pyinstaller --noconfirm --onefile --windowed --name "窗口园丁" --icon "assets\app.ico" --add-data "assets\cats;assets\cats" --add-data "assets\plants;assets\plants" --add-data "assets\christmas;assets\christmas" --add-data "assets\app.ico;assets" main.py
```

## 开源许可 (License)

本项目基于 **[PolyForm Noncommercial License 1.0.0](./LICENSE)** 发布（仅限非商业用途）。

- 官方条款：<https://polyformproject.org/licenses/noncommercial/1.0.0>
- 完整许可全文见仓库根目录 [`LICENSE`](./LICENSE)。

### 上游致谢与第三方许可说明

本项目在桌面窗台机制、部分基础素材与换猫互哈互动设计上参考了以下采用 **MIT License** 开源的项目：

- [buyicxp/window-gardener](https://github.com/buyicxp/window-gardener)（MIT License）
- [qianyiai/KuroCat](https://github.com/qianyiai/KuroCat)（MIT License）
