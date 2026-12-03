package com.catgardener.app.data

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.os.Handler
import android.os.Looper
import androidx.core.content.ContextCompat
import com.catgardener.app.model.EnvironmentResolver
import com.catgardener.app.model.TimeMode
import com.catgardener.app.model.WeatherKind
import com.catgardener.app.model.WeatherMode
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale
import java.util.concurrent.CopyOnWriteArraySet
import java.util.concurrent.Executors

data class WeatherSnapshot(
    val weather: WeatherKind = WeatherKind.SUNNY,
    val city: String = "",
    val tempC: String = "",
    val hasLive: Boolean = false,
    val fetching: Boolean = false,
    val error: String = ""
)

/**
 * Non-blocking weather fetcher using coarse location when granted, with IP geolocation + Open-Meteo
 * and wttr.in fallback so window rendering never waits on network I/O.
 */
object WeatherRepository {
    private const val REFRESH_INTERVAL_MS = 30L * 60L * 1000L
    private val executor = Executors.newSingleThreadExecutor { r ->
        Thread(r, "CatWeatherFetcher").apply { isDaemon = true }
    }
    private val mainHandler = Handler(Looper.getMainLooper())
    private val listeners = CopyOnWriteArraySet<() -> Unit>()

    @Volatile
    var snapshot: WeatherSnapshot = WeatherSnapshot()
        private set

    @Volatile
    private var lastFetchAtMs: Long = 0L

    fun addListener(listener: () -> Unit) {
        listeners.add(listener)
    }

    fun removeListener(listener: () -> Unit) {
        listeners.remove(listener)
    }

    private fun notifyListeners() {
        mainHandler.post {
            for (l in listeners) l()
        }
    }

    fun maybePoll(context: Context) {
        val now = System.currentTimeMillis()
        if (snapshot.fetching) return
        if (lastFetchAtMs > 0L && (now - lastFetchAtMs) < REFRESH_INTERVAL_MS) return
        refresh(context, force = false)
    }

    fun refresh(context: Context, force: Boolean = true) {
        val appCtx = context.applicationContext
        val now = System.currentTimeMillis()
        synchronized(this) {
            if (snapshot.fetching) return
            if (!force && lastFetchAtMs > 0L && (now - lastFetchAtMs) < 10_000L) return
            snapshot = snapshot.copy(fetching = true, error = "")
        }
        notifyListeners()
        executor.execute {
            val res = fetchBlocking(appCtx)
            synchronized(this) {
                lastFetchAtMs = System.currentTimeMillis()
                snapshot = res
            }
            notifyListeners()
        }
    }

    fun resolveWeather(mode: WeatherMode): WeatherKind = when (mode) {
        WeatherMode.SUNNY -> WeatherKind.SUNNY
        WeatherMode.RAIN -> WeatherKind.RAIN
        WeatherMode.SNOW -> WeatherKind.SNOW
        WeatherMode.AUTO -> if (snapshot.hasLive) snapshot.weather else WeatherKind.SUNNY
    }

    fun statusSummary(timeMode: TimeMode, weatherMode: WeatherMode): String {
        val phase = EnvironmentResolver.resolveTimePhase(timeMode)
        return when {
            weatherMode != WeatherMode.AUTO -> "当前：${phase.zhName} · ${weatherMode.zhName}"
            snapshot.fetching && !snapshot.hasLive -> "当前：${phase.zhName} · 正在请求实时天气..."
            snapshot.hasLive -> {
                val loc = if (snapshot.city.isNotBlank()) "${snapshot.city} " else ""
                val temp = if (snapshot.tempC.isNotBlank()) "${snapshot.tempC}°C " else ""
                "${phase.zhName} · 实时 $loc$temp${snapshot.weather.zhName}".trim()
            }
            snapshot.error.isNotBlank() -> "当前：${phase.zhName} · 天气离线(默认晴天)"
            else -> "当前：${phase.zhName} · 晴天"
        }
    }

    private fun fetchBlocking(context: Context): WeatherSnapshot {
        var lat: Double? = null
        var lon: Double? = null
        var city = ""
        var err = ""

        val devLoc = tryGetCoarseLocation(context)
        if (devLoc != null) {
            lat = devLoc.latitude
            lon = devLoc.longitude
        } else {
            try {
                val geo = httpGetJson("https://ipwho.is/", 4500)
                if (geo.optBoolean("success", true) && geo.has("latitude") && geo.has("longitude")) {
                    lat = geo.optDouble("latitude")
                    lon = geo.optDouble("longitude")
                    city = geo.optString("city", "")
                }
            } catch (_: Exception) {
                try {
                    val geo2 = httpGetJson("https://ipapi.co/json/", 4500)
                    if (geo2.has("latitude") && geo2.has("longitude")) {
                        lat = geo2.optDouble("latitude")
                        lon = geo2.optDouble("longitude")
                        city = geo2.optString("city", "")
                    }
                } catch (e: Exception) {
                    err = e.message ?: "geo failed"
                }
            }
        }

        if (lat != null && lon != null) {
            try {
                val meteoUrl = String.format(
                    Locale.US,
                    "https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f&current=weather_code,temperature_2m&timezone=auto",
                    lat, lon
                )
                val meteo = httpGetJson(meteoUrl, 5000)
                val cur = meteo.optJSONObject("current") ?: meteo.optJSONObject("current_weather")
                if (cur != null) {
                    val wcode = if (cur.has("weather_code")) cur.optInt("weather_code") else cur.optInt("weathercode")
                    val kind = EnvironmentResolver.parseWmoWeatherCode(wcode)
                    val tempStr = if (cur.has("temperature_2m")) {
                        kotlin.math.round(cur.optDouble("temperature_2m")).toInt().toString()
                    } else if (cur.has("temperature")) {
                        kotlin.math.round(cur.optDouble("temperature")).toInt().toString()
                    } else ""
                    if (city.isBlank()) city = if (devLoc != null) "当前位置" else ""
                    return WeatherSnapshot(
                        weather = kind,
                        city = city,
                        tempC = tempStr,
                        hasLive = true,
                        fetching = false,
                        error = ""
                    )
                }
            } catch (e: Exception) {
                err = e.message ?: "meteo failed"
            }
        }

        // Fallback: wttr.in JSON
        try {
            val wttr = httpGetJson("https://wttr.in/?format=j1", 5500)
            val cc = wttr.optJSONArray("current_condition")?.optJSONObject(0)
            if (cc != null) {
                val wcode = cc.optString("weatherCode", "113").toIntOrNull() ?: 113
                val kind = EnvironmentResolver.parseWttrWeatherCode(wcode)
                val tempStr = cc.optString("temp_C", "")
                val area = wttr.optJSONArray("nearest_area")?.optJSONObject(0)
                    ?.optJSONArray("areaName")?.optJSONObject(0)?.optString("value", "") ?: city
                return WeatherSnapshot(
                    weather = kind,
                    city = area.ifBlank { city },
                    tempC = tempStr,
                    hasLive = true,
                    fetching = false,
                    error = ""
                )
            }
        } catch (e: Exception) {
            err = e.message ?: err
        }

        return snapshot.copy(
            fetching = false,
            error = err.ifBlank { "offline" }
        )
    }

    @SuppressLint("MissingPermission")
    private fun tryGetCoarseLocation(context: Context): Location? {
        val hasCoarse = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
        val hasFine = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (!hasCoarse && !hasFine) return null
        val lm = context.getSystemService(Context.LOCATION_SERVICE) as? LocationManager ?: return null
        val providers = listOf(LocationManager.NETWORK_PROVIDER, LocationManager.PASSIVE_PROVIDER, LocationManager.GPS_PROVIDER)
        for (p in providers) {
            try {
                val loc = lm.getLastKnownLocation(p)
                if (loc != null) return loc
            } catch (_: Exception) {
            }
        }
        return null
    }

    private fun httpGetJson(urlStr: String, timeoutMs: Int): JSONObject {
        val conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
            connectTimeout = timeoutMs
            readTimeout = timeoutMs
            setRequestProperty("User-Agent", "CatGardener-Android/3.0")
            setRequestProperty("Accept", "application/json")
        }
        try {
            val code = conn.responseCode
            if (code !in 200..299) {
                throw IllegalStateException("HTTP $code")
            }
            val text = conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            return JSONObject(text)
        } finally {
            conn.disconnect()
        }
    }
}
