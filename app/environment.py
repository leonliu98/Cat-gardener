"""Time-of-day atmospheric phase & non-blocking live weather client."""

from __future__ import annotations

from datetime import datetime
import json
import ssl
import threading
import time
import urllib.request

import numpy as np

TIME_MODES = ("auto", "dawn", "noon", "dusk", "night")
TIME_PHASES = ("dawn", "noon", "dusk", "night")
TIME_LABELS = {
    "auto": "自动",
    "dawn": "清晨",
    "noon": "中午",
    "dusk": "黄昏",
    "night": "晚上",
}

WEATHER_MODES = ("auto", "sunny", "rain", "snow")
WEATHER_VALUES = ("sunny", "rain", "snow")
WEATHER_LABELS = {
    "auto": "自动",
    "sunny": "晴天",
    "rain": "雨天",
    "snow": "下雪",
}

# Per-phase RGB multipliers tuned so cats, foliage, and pond remain vivid and readable.
TIME_RGB_FACTORS: dict[str, tuple[float, float, float]] = {
    "dawn": (1.05, 0.97, 1.04),
    "noon": (1.00, 1.00, 1.00),
    "dusk": (1.12, 0.88, 0.72),
    "night": (0.62, 0.71, 0.96),
}

_SNOW_WMO_CODES = frozenset({71, 73, 75, 77, 85, 86})
_RAIN_WMO_CODES = frozenset({
    51, 53, 55, 56, 57,
    61, 63, 65, 66, 67,
    80, 81, 82,
    95, 96, 99,
})

_SNOW_WWO_CODES = frozenset({
    179, 182, 185, 227, 230, 317, 320, 323, 326, 329, 332, 335, 338,
    350, 362, 365, 368, 371, 374, 377, 392, 395,
})
_RAIN_WWO_CODES = frozenset({
    176, 200, 263, 266, 281, 284, 293, 296, 299, 302, 305, 308, 311, 314,
    353, 356, 359, 386, 389,
})


def resolve_time_phase(time_mode: str, hour: int | None = None) -> str:
    """Resolve effective time phase from user mode and current clock hour."""
    mode = (time_mode or "auto").strip().lower()
    if mode in TIME_PHASES:
        return mode
    h = datetime.now().hour if hour is None else (int(hour) % 24)
    if 5 <= h <= 9:
        return "dawn"
    if 10 <= h <= 16:
        return "noon"
    if 17 <= h <= 19:
        return "dusk"
    return "night"


def parse_wmo_weather_code(code: int) -> str:
    """Map an Open-Meteo WMO weather code to sunny / rain / snow."""
    try:
        c = int(code)
    except (TypeError, ValueError):
        return "sunny"
    if c in _SNOW_WMO_CODES:
        return "snow"
    if c in _RAIN_WMO_CODES:
        return "rain"
    return "sunny"


def parse_wttr_weather_code(code: int) -> str:
    """Map a wttr.in / WWO weather code to sunny / rain / snow."""
    try:
        c = int(code)
    except (TypeError, ValueError):
        return "sunny"
    if c in _SNOW_WWO_CODES:
        return "snow"
    if c in _RAIN_WWO_CODES:
        return "rain"
    return "sunny"


def tint_bgra_inplace(buf: np.ndarray, time_phase: str, weather: str = "sunny") -> None:
    """Apply subtle atmospheric grading in-place on premultiplied BGRA uint8 buffer."""
    rf, gf, bf = TIME_RGB_FACTORS.get(time_phase, (1.0, 1.0, 1.0))
    if weather == "rain":
        # Overcast cool moisture sheen on rainy days
        rf *= 0.90
        gf *= 0.94
        bf *= 1.02
    elif weather == "snow" and time_phase == "noon":
        rf *= 0.98
        gf *= 1.00
        bf *= 1.04

    if abs(rf - 1.0) < 1e-3 and abs(gf - 1.0) < 1e-3 and abs(bf - 1.0) < 1e-3:
        return

    a_u8 = buf[..., 3]
    alpha = a_u8 > 0
    if not np.any(alpha):
        return

    a_f = a_u8.astype(np.float32) / 255.0
    max_c = a_u8.astype(np.float32)
    b = buf[..., 0].astype(np.float32) * bf
    g = buf[..., 1].astype(np.float32) * gf
    r = buf[..., 2].astype(np.float32) * rf

    if time_phase == "dusk":
        # Warm sunset lift on mid/high tones scaled by premultiplied alpha
        r += 8.0 * a_f
        g += 2.0 * a_f
    elif time_phase == "dawn":
        r += 4.0 * a_f
        b += 6.0 * a_f
    elif time_phase == "night":
        b += 7.0 * a_f

    buf[..., 0] = np.where(alpha, np.clip(b, 0.0, max_c), 0).astype(np.uint8)
    buf[..., 1] = np.where(alpha, np.clip(g, 0.0, max_c), 0).astype(np.uint8)
    buf[..., 2] = np.where(alpha, np.clip(r, 0.0, max_c), 0).astype(np.uint8)


def tint_cat_rgba_copy(rgba: np.ndarray, time_phase: str, weather: str = "sunny") -> np.ndarray:
    """Return a tinted copy of a cat RGBA uint8 sprite preserving eyes/white fur legibility."""
    rf, gf, bf = TIME_RGB_FACTORS.get(time_phase, (1.0, 1.0, 1.0))
    # Keep character lighting milder than scenery so cat markings stay recognizable at night.
    rf = 1.0 + (rf - 1.0) * 0.62
    gf = 1.0 + (gf - 1.0) * 0.62
    bf = 1.0 + (bf - 1.0) * 0.62
    if weather == "rain":
        rf *= 0.94
        gf *= 0.96
        bf *= 1.02

    if abs(rf - 1.0) < 1e-3 and abs(gf - 1.0) < 1e-3 and abs(bf - 1.0) < 1e-3:
        return rgba

    out = rgba.copy()
    alpha = out[..., 3] > 0
    if not np.any(alpha):
        return out
    r = out[..., 0].astype(np.float32) * rf
    g = out[..., 1].astype(np.float32) * gf
    b = out[..., 2].astype(np.float32) * bf
    if time_phase == "night":
        b += 5.0
    elif time_phase == "dusk":
        r += 4.0
    out[..., 0] = np.where(alpha, np.clip(r, 0.0, 255.0), 0).astype(np.uint8)
    out[..., 1] = np.where(alpha, np.clip(g, 0.0, 255.0), 0).astype(np.uint8)
    out[..., 2] = np.where(alpha, np.clip(b, 0.0, 255.0), 0).astype(np.uint8)
    return out


def _http_get_json(url: str, timeout: float = 4.5) -> dict | list:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "WindowGardener/3.0",
            "Accept": "application/json",
        },
    )
    ctx = ssl.create_default_context() if url.startswith("https://") else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    return json.loads(raw)


class LiveWeatherClient:
    """Asynchronous stdlib weather fetcher using IP geolocation + Open-Meteo with wttr.in fallback."""

    def __init__(self, refresh_interval_sec: float = 1800.0):
        self._refresh_interval = max(120.0, float(refresh_interval_sec))
        self._lock = threading.Lock()
        self._weather: str = "sunny"
        self._city: str = ""
        self._temp_c: str = ""
        self._has_live: bool = False
        self._fetching: bool = False
        self._last_error: str = ""
        self._last_fetch_at: float = 0.0

    def maybe_poll(self) -> None:
        now = time.monotonic()
        with self._lock:
            if self._fetching:
                return
            if self._last_fetch_at > 0.0 and (now - self._last_fetch_at) < self._refresh_interval:
                return
        self.request_refresh(force=False)

    def request_refresh(self, force: bool = True) -> None:
        now = time.monotonic()
        with self._lock:
            if self._fetching:
                return
            if not force and self._last_fetch_at > 0.0 and (now - self._last_fetch_at) < 10.0:
                return
            self._fetching = True
            self._last_error = ""
        t = threading.Thread(target=self._fetch_worker, name="WeatherFetcher", daemon=True)
        t.start()

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return {
                "weather": self._weather,
                "city": self._city,
                "temp_c": self._temp_c,
                "has_live": self._has_live,
                "fetching": self._fetching,
                "last_error": self._last_error,
            }

    def resolve_weather(self, weather_mode: str, legacy_snow: bool = True) -> str:
        mode = (weather_mode or "auto").strip().lower()
        if mode in WEATHER_VALUES:
            return mode
        snap = self.snapshot()
        if snap["has_live"]:
            return str(snap["weather"])
        # Smooth offline default before live fetch completes (respect sunny by default).
        return "sunny"

    def status_text(self, time_mode: str, weather_mode: str) -> str:
        phase = resolve_time_phase(time_mode)
        phase_zh = TIME_LABELS.get(phase, "中午")
        snap = self.snapshot()
        mode = (weather_mode or "auto").strip().lower()
        if mode in WEATHER_VALUES:
            w_zh = WEATHER_LABELS.get(mode, "晴天")
            return f"当前: {phase_zh} · {w_zh}"
        if snap["fetching"] and not snap["has_live"]:
            return f"当前: {phase_zh} · 正在请求天气..."
        if snap["has_live"]:
            w_zh = WEATHER_LABELS.get(str(snap["weather"]), "晴天")
            loc = f"{snap['city']} " if snap["city"] else ""
            temp = f"{snap['temp_c']}°C " if snap["temp_c"] else ""
            return f"{phase_zh} · 实时 {loc}{temp}{w_zh}".strip()
        if snap["last_error"]:
            return f"当前: {phase_zh} · 天气离线(默认晴)"
        return f"当前: {phase_zh} · 晴天"

    def _fetch_worker(self) -> None:
        weather = "sunny"
        city = ""
        temp_c = ""
        err = ""
        ok = False

        # Primary: IP geolocation + Open-Meteo (fast, reliable, no API key)
        try:
            lat: float | None = None
            lon: float | None = None
            try:
                geo = _http_get_json("http://ip-api.com/json/?fields=status,city,lat,lon", timeout=4.0)
                if isinstance(geo, dict) and geo.get("status") == "success":
                    lat = float(geo["lat"])
                    lon = float(geo["lon"])
                    city = str(geo.get("city") or "").strip()
            except Exception:
                geo2 = _http_get_json("https://ipwho.is/", timeout=4.5)
                if isinstance(geo2, dict) and geo2.get("success", True):
                    if "latitude" in geo2 and "longitude" in geo2:
                        lat = float(geo2["latitude"])
                        lon = float(geo2["longitude"])
                        city = str(geo2.get("city") or "").strip()

            if lat is not None and lon is not None:
                meteo_url = (
                    "https://api.open-meteo.com/v1/forecast"
                    f"?latitude={lat:.4f}&longitude={lon:.4f}"
                    "&current=weather_code,temperature_2m&timezone=auto"
                )
                meteo = _http_get_json(meteo_url, timeout=5.0)
                if isinstance(meteo, dict):
                    cur = meteo.get("current") or meteo.get("current_weather") or {}
                    wcode = cur.get("weather_code", cur.get("weathercode", 0))
                    weather = parse_wmo_weather_code(wcode)
                    tval = cur.get("temperature_2m", cur.get("temperature"))
                    if tval is not None:
                        temp_c = str(round(float(tval)))
                    ok = True
        except Exception as exc:
            err = str(exc)

        # Fallback: wttr.in JSON
        if not ok:
            try:
                wttr = _http_get_json("https://wttr.in/?format=j1", timeout=5.5)
                if isinstance(wttr, dict):
                    cc = (wttr.get("current_condition") or [{}])[0]
                    wcode = cc.get("weatherCode", 113)
                    weather = parse_wttr_weather_code(wcode)
                    tval = cc.get("temp_C")
                    if tval is not None:
                        temp_c = str(round(float(tval)))
                    areas = wttr.get("nearest_area") or []
                    if areas and isinstance(areas[0], dict):
                        names = areas[0].get("areaName") or []
                        if names and isinstance(names[0], dict):
                            city = str(names[0].get("value") or city).strip()
                    ok = True
                    err = ""
            except Exception as exc2:
                err = str(exc2)

        with self._lock:
            self._fetching = False
            self._last_fetch_at = time.monotonic()
            if ok:
                self._weather = weather
                self._city = city
                self._temp_c = temp_c
                self._has_live = True
                self._last_error = ""
            else:
                self._last_error = err or "offline"
