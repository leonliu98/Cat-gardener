package com.catgardener.app.model

import java.util.Calendar

enum class TimeMode(val id: String, val zhName: String) {
    AUTO("auto", "自动"),
    DAWN("dawn", "清晨"),
    NOON("noon", "中午"),
    DUSK("dusk", "黄昏"),
    NIGHT("night", "晚上");

    companion object {
        fun fromId(id: String?): TimeMode = entries.firstOrNull { it.id == id?.trim()?.lowercase() } ?: AUTO
    }
}

enum class TimePhase(val id: String, val zhName: String) {
    DAWN("dawn", "清晨"),
    NOON("noon", "中午"),
    DUSK("dusk", "黄昏"),
    NIGHT("night", "晚上")
}

enum class WeatherMode(val id: String, val zhName: String) {
    AUTO("auto", "自动"),
    SUNNY("sunny", "晴天"),
    RAIN("rain", "雨天"),
    SNOW("snow", "下雪");

    companion object {
        fun fromId(id: String?): WeatherMode = entries.firstOrNull { it.id == id?.trim()?.lowercase() } ?: AUTO
    }
}

enum class WeatherKind(val id: String, val zhName: String) {
    SUNNY("sunny", "晴天"),
    RAIN("rain", "雨天"),
    SNOW("snow", "下雪")
}

object EnvironmentResolver {
    private val SNOW_WMO = setOf(71, 73, 75, 77, 85, 86)
    private val RAIN_WMO = setOf(
        51, 53, 55, 56, 57,
        61, 63, 65, 66, 67,
        80, 81, 82,
        95, 96, 99
    )

    private val SNOW_WWO = setOf(
        179, 182, 185, 227, 230, 317, 320, 323, 326, 329, 332, 335, 338,
        350, 362, 365, 368, 371, 374, 377, 392, 395
    )
    private val RAIN_WWO = setOf(
        176, 200, 263, 266, 281, 284, 293, 296, 299, 302, 305, 308, 311, 314,
        353, 356, 359, 386, 389
    )

    fun resolveTimePhase(mode: TimeMode, hourOverride: Int? = null): TimePhase {
        return when (mode) {
            TimeMode.DAWN -> TimePhase.DAWN
            TimeMode.NOON -> TimePhase.NOON
            TimeMode.DUSK -> TimePhase.DUSK
            TimeMode.NIGHT -> TimePhase.NIGHT
            TimeMode.AUTO -> {
                val h = ((hourOverride ?: Calendar.getInstance().get(Calendar.HOUR_OF_DAY)) % 24 + 24) % 24
                when (h) {
                    in 5..9 -> TimePhase.DAWN
                    in 10..16 -> TimePhase.NOON
                    in 17..19 -> TimePhase.DUSK
                    else -> TimePhase.NIGHT
                }
            }
        }
    }

    fun parseWmoWeatherCode(code: Int): WeatherKind = when (code) {
        in SNOW_WMO -> WeatherKind.SNOW
        in RAIN_WMO -> WeatherKind.RAIN
        else -> WeatherKind.SUNNY
    }

    fun parseWttrWeatherCode(code: Int): WeatherKind = when (code) {
        in SNOW_WWO -> WeatherKind.SNOW
        in RAIN_WWO -> WeatherKind.RAIN
        else -> WeatherKind.SUNNY
    }

    fun sceneMultipliers(phase: TimePhase, weather: WeatherKind): FloatArray {
        var r = 1f
        var g = 1f
        var b = 1f
        when (phase) {
            TimePhase.DAWN -> { r = 1.05f; g = 0.97f; b = 1.04f }
            TimePhase.NOON -> Unit
            TimePhase.DUSK -> { r = 1.12f; g = 0.88f; b = 0.72f }
            TimePhase.NIGHT -> { r = 0.62f; g = 0.71f; b = 0.96f }
        }
        when (weather) {
            WeatherKind.RAIN -> { r *= 0.90f; g *= 0.94f; b *= 1.02f }
            WeatherKind.SNOW -> if (phase == TimePhase.NOON) { r *= 0.98f; b *= 1.04f }
            WeatherKind.SUNNY -> Unit
        }
        return floatArrayOf(r, g, b)
    }

    fun catMultipliers(phase: TimePhase, weather: WeatherKind): FloatArray {
        val base = sceneMultipliers(phase, WeatherKind.SUNNY)
        var r = 1f + (base[0] - 1f) * 0.62f
        var g = 1f + (base[1] - 1f) * 0.62f
        var b = 1f + (base[2] - 1f) * 0.62f
        if (weather == WeatherKind.RAIN) {
            r *= 0.94f
            g *= 0.96f
            b *= 1.02f
        }
        return floatArrayOf(r, g, b)
    }

    fun tintArgb(argb: Int, phase: TimePhase, weather: WeatherKind): Int {
        val mul = sceneMultipliers(phase, weather)
        val a = (argb ushr 24) and 0xFF
        var r = (((argb ushr 16) and 0xFF) * mul[0]).toInt()
        var g = (((argb ushr 8) and 0xFF) * mul[1]).toInt()
        var b = ((argb and 0xFF) * mul[2]).toInt()
        when (phase) {
            TimePhase.DAWN -> { r += 4; b += 6 }
            TimePhase.DUSK -> { r += 8; g += 2 }
            TimePhase.NIGHT -> { b += 7 }
            TimePhase.NOON -> Unit
        }
        r = r.coerceIn(0, 255)
        g = g.coerceIn(0, 255)
        b = b.coerceIn(0, 255)
        return (a shl 24) or (r shl 16) or (g shl 8) or b
    }
}
