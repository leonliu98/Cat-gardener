"""Configuration persistence and Windows startup registry management."""
import configparser
import os
import sys
import winreg
from dataclasses import dataclass

APP_NAME = "WindowGardener"
APP_DIR_NAME = "小猫园丁"
RUN_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

BREED_LIST = [
    ("black", "小黑猫", (34, 34, 34)),
    ("siamese", "暹罗猫", (142, 102, 82)),
    ("calico", "三花猫", (234, 144, 76)),
    ("orange", "橘猫", (240, 162, 82)),
    ("cow", "奶牛猫", (72, 70, 74)),
    ("blue", "英短蓝猫", (135, 150, 171)),
    ("ragdoll", "布偶猫", (184, 162, 148)),
]

PLANT_NAMES = [
    "薄荷",
    "雏菊",
    "多肉",
    "圣诞红",
    "冬青",
    "向日葵",
    "郁金香",
    "仙人掌",
    "麦子",
    "苹果树",
    "橘子树",
    "樱桃树",
]

CAT_MIN, CAT_MAX = 0.85, 2.10
PLANT_MIN, PLANT_MAX = 0.70, 1.70
FPS_OPTIONS = (30, 45, 60, 120)
TIME_MODES = ("auto", "dawn", "noon", "dusk", "night")
WEATHER_MODES = ("auto", "sunny", "rain", "snow")


def get_app_data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def get_config_path() -> str:
    return os.path.join(get_app_data_dir(), "config.ini")


def get_autostart_command() -> str:
    """Build command string for Windows Run registry value."""
    if getattr(sys, "frozen", False):
        return f'"{os.path.abspath(sys.executable)}"'
    # Running from Python script: prefer pythonw.exe so no console flashes
    py_exe = sys.executable
    pyw = os.path.join(os.path.dirname(py_exe), "pythonw.exe")
    runner = pyw if os.path.isfile(pyw) else py_exe
    main_py = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))
    return f'"{runner}" "{main_py}"'


def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_KEY, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, APP_NAME)
            return bool(val)
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_autostart(enabled: bool) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, get_autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


@dataclass
class AppConfig:
    cat_mul: float = 1.25
    lawn: float = 0.55
    plant_mul: float = 1.00
    density: int = 1
    breed: str = "black"
    christmas_outfit: bool = True
    christmas_tree: bool = True
    snow_enabled: bool = True
    pond_mode: bool = False
    time_mode: str = "auto"
    weather_mode: str = "auto"
    autostart: bool = False
    fps: int = 60

    def load(self):
        path = get_config_path()
        cp = configparser.ConfigParser()
        if os.path.isfile(path):
            try:
                cp.read(path, encoding="utf-8")
            except Exception:
                pass
        if cp.has_section("size"):
            cat = cp.getint("size", "cat", fallback=1250)
            if 0 <= cat <= 2:
                cat = 1250
            self.cat_mul = max(CAT_MIN, min(CAT_MAX, cat / 1000.0))
            lawn = cp.getint("size", "lawn", fallback=550)
            self.lawn = max(0.0, min(1.0, lawn / 1000.0))
            plant = cp.getint("size", "plant", fallback=1000)
            if 0 <= plant <= 2:
                plant = 1000
            self.plant_mul = max(PLANT_MIN, min(PLANT_MAX, plant / 1000.0))
            self.density = max(0, min(2, cp.getint("size", "density", fallback=1)))

        if cp.has_section("pet"):
            breed = cp.get("pet", "breed", fallback="black").strip().lower()
            valid = {b[0] for b in BREED_LIST}
            self.breed = breed if breed in valid else "black"
            self.christmas_outfit = cp.getint("pet", "christmas_outfit", fallback=1) != 0
            self.christmas_tree = cp.getint("pet", "christmas_tree", fallback=1) != 0
            self.snow_enabled = cp.getint("pet", "snow_enabled", fallback=1) != 0
            self.pond_mode = cp.getint("pet", "pond_mode", fallback=0) != 0
            tm = cp.get("pet", "time_mode", fallback="auto").strip().lower()
            self.time_mode = tm if tm in TIME_MODES else "auto"
            if cp.has_option("pet", "weather_mode"):
                wm = cp.get("pet", "weather_mode", fallback="auto").strip().lower()
                self.weather_mode = wm if wm in WEATHER_MODES else "auto"
            else:
                self.weather_mode = "auto" if self.snow_enabled else "sunny"

        if cp.has_section("display"):
            fps_val = cp.getint("display", "fps", fallback=60)
            self.fps = fps_val if fps_val in FPS_OPTIONS else 60

        self.autostart = is_autostart_enabled()

    def save(self):
        path = get_config_path()
        cp = configparser.ConfigParser()
        cp["size"] = {
            "cat": str(int(round(self.cat_mul * 1000))),
            "lawn": str(int(round(self.lawn * 1000))),
            "plant": str(int(round(self.plant_mul * 1000))),
            "density": str(self.density),
        }
        cp["pet"] = {
            "breed": self.breed,
            "christmas_outfit": "1" if self.christmas_outfit else "0",
            "christmas_tree": "1" if self.christmas_tree else "0",
            "snow_enabled": "1" if self.snow_enabled else "0",
            "pond_mode": "1" if self.pond_mode else "0",
            "time_mode": self.time_mode,
            "weather_mode": self.weather_mode,
        }
        cp["display"] = {
            "fps": str(self.fps),
        }
        with open(path, "w", encoding="utf-8") as f:
            cp.write(f)
