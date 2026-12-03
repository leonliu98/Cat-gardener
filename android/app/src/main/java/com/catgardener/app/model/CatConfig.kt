package com.catgardener.app.model

import android.content.Context

enum class CatBreed(val id: String, val zhName: String, val enName: String) {
    BLACK("black", "小黑猫", "Black Cat"),
    SIAMESE("siamese", "暹罗猫", "Siamese"),
    CALICO("calico", "三花猫", "Calico"),
    ORANGE("orange", "橘猫", "Orange Tabby"),
    COW("cow", "奶牛猫", "Tuxedo"),
    BLUE("blue", "英短蓝猫", "British Blue"),
    RAGDOLL("ragdoll", "布偶猫", "Ragdoll");

    companion object {
        fun fromId(id: String?): CatBreed = entries.firstOrNull { it.id == id } ?: BLACK
    }
}

enum class ScreenEdge(val id: String, val zhName: String) {
    BOTTOM("bottom", "底部边"),
    RIGHT("right", "右侧边"),
    TOP("top", "顶部边"),
    LEFT("left", "左侧边");

    companion object {
        fun parseSet(raw: String?): Set<ScreenEdge> {
            if (raw.isNullOrBlank()) return setOf(BOTTOM)
            val out = raw.split(",").mapNotNull { tok -> entries.firstOrNull { it.id == tok.trim() } }.toSet()
            return out.ifEmpty { setOf(BOTTOM) }
        }

        fun serializeSet(edges: Set<ScreenEdge>): String =
            edges.ifEmpty { setOf(BOTTOM) }.joinToString(",") { it.id }
    }
}

data class ActionDef(
    val frames: Int,
    val frameMs: Long,
    val anchorTop: Boolean = false,
    val loop: Boolean = false
)

object CatActions {
    val DEFS: Map<String, ActionDef> = mapOf(
        "idle" to ActionDef(4, 200, loop = true),
        "crawl" to ActionDef(4, 150, loop = true),
        "climb" to ActionDef(4, 110, loop = false),
        "tend" to ActionDef(4, 190, loop = false),
        "water" to ActionDef(6, 250, loop = false),
        "drop" to ActionDef(4, 110, loop = false),
        "dangle" to ActionDef(4, 120, anchorTop = true, loop = true),
        "hold" to ActionDef(4, 120, anchorTop = true, loop = true),
        "fall" to ActionDef(2, 95, loop = true),
        "rest" to ActionDef(2, 340, loop = true),
        "land" to ActionDef(3, 95, loop = false),
        "wall" to ActionDef(12, 80, loop = true),
        "sleep" to ActionDef(4, 420, loop = true),
        "pet1" to ActionDef(3, 170, loop = true),
        "pet2" to ActionDef(3, 170, loop = true),
        "ledge" to ActionDef(6, 160, loop = false),
        "leap" to ActionDef(3, 200, loop = false),
        "hiss" to ActionDef(8, 95, loop = true),
        "stretch" to ActionDef(6, 145, loop = false),
        "groom" to ActionDef(6, 165, loop = false),
        "play" to ActionDef(6, 130, loop = false),
        "yawn" to ActionDef(5, 190, loop = false),
        "loaf" to ActionDef(6, 220, loop = false),
        "knead" to ActionDef(6, 155, loop = true),
        "scratch" to ActionDef(6, 115, loop = false),
        "birdwatch" to ActionDef(6, 155, loop = false),
        "roll" to ActionDef(6, 175, loop = false),
        "harvest" to ActionDef(6, 145, loop = false),
        "fertilize" to ActionDef(6, 210, loop = false),
        "splash" to ActionDef(6, 125, loop = false),
        "fish" to ActionDef(6, 185, loop = false)
    )

    val FLIPPABLE: Set<String> = setOf(
        "crawl", "wall", "leap", "ledge", "hiss", "stretch",
        "groom", "play", "yawn", "loaf", "knead", "scratch",
        "birdwatch", "roll", "harvest", "fertilize", "splash", "fish"
    )

    const val HAT_SPEC = 130f
    const val PLANT_SPEC = 200f
    const val NUM_SPECIES = 12
    val FRUIT_SPECIES = setOf(8, 9, 10, 11)
}

data class AppConfig(
    val breed: CatBreed = CatBreed.BLACK,
    val pondMode: Boolean = false,
    val christmasOutfit: Boolean = false,
    val christmasTree: Boolean = true,
    val snowEnabled: Boolean = true,
    val showGarden: Boolean = true,
    val overlayEnabled: Boolean = false,
    val enabledEdges: Set<ScreenEdge> = setOf(ScreenEdge.BOTTOM),
    val timeMode: TimeMode = TimeMode.AUTO,
    val weatherMode: WeatherMode = WeatherMode.AUTO,
    val catDp: Int = 56,
    val plantDp: Int = 22,
    val lawn: Float = 0.85f,
    val density: Int = 1,
    val targetFps: Int = 60,
    val bottomOffsetDp: Int = 56
)

object ConfigStore {
    private const val PREF_NAME = "cat_gardener_prefs"
    private val listeners = mutableSetOf<(AppConfig) -> Unit>()

    fun addListener(fn: (AppConfig) -> Unit) {
        synchronized(listeners) { listeners.add(fn) }
    }

    fun removeListener(fn: (AppConfig) -> Unit) {
        synchronized(listeners) { listeners.remove(fn) }
    }

    fun load(context: Context): AppConfig {
        val sp = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE)
        val snowLegacy = sp.getBoolean("snow_enabled", true)
        val weatherMode = if (sp.contains("weather_mode")) {
            WeatherMode.fromId(sp.getString("weather_mode", WeatherMode.AUTO.id))
        } else {
            if (snowLegacy) WeatherMode.AUTO else WeatherMode.SUNNY
        }
        return AppConfig(
            breed = CatBreed.fromId(sp.getString("breed", CatBreed.BLACK.id)),
            pondMode = sp.getBoolean("pond_mode", false),
            christmasOutfit = sp.getBoolean("christmas_outfit", false),
            christmasTree = sp.getBoolean("christmas_tree", true),
            snowEnabled = snowLegacy,
            showGarden = sp.getBoolean("show_garden", true),
            overlayEnabled = sp.getBoolean("overlay_enabled", false),
            enabledEdges = ScreenEdge.parseSet(sp.getString("enabled_edges", ScreenEdge.BOTTOM.id)),
            timeMode = TimeMode.fromId(sp.getString("time_mode", TimeMode.AUTO.id)),
            weatherMode = weatherMode,
            catDp = sp.getInt("cat_dp", 56).coerceIn(36, 92),
            plantDp = sp.getInt("plant_dp", 22).coerceIn(14, 34),
            lawn = sp.getFloat("lawn", 0.85f).coerceIn(0f, 1f),
            density = sp.getInt("density", 1).coerceIn(0, 2),
            targetFps = sp.getInt("target_fps", 60).let { if (it in listOf(30, 45, 60)) it else 60 },
            bottomOffsetDp = sp.getInt("bottom_offset_dp", 56).coerceIn(0, 180)
        )
    }

    fun save(context: Context, cfg: AppConfig) {
        context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE).edit()
            .putString("breed", cfg.breed.id)
            .putBoolean("pond_mode", cfg.pondMode)
            .putBoolean("christmas_outfit", cfg.christmasOutfit)
            .putBoolean("christmas_tree", cfg.christmasTree)
            .putBoolean("snow_enabled", cfg.snowEnabled)
            .putBoolean("show_garden", cfg.showGarden)
            .putBoolean("overlay_enabled", cfg.overlayEnabled)
            .putString("enabled_edges", ScreenEdge.serializeSet(cfg.enabledEdges))
            .putString("time_mode", cfg.timeMode.id)
            .putString("weather_mode", cfg.weatherMode.id)
            .putInt("cat_dp", cfg.catDp)
            .putInt("plant_dp", cfg.plantDp)
            .putFloat("lawn", cfg.lawn)
            .putInt("density", cfg.density)
            .putInt("target_fps", cfg.targetFps)
            .putInt("bottom_offset_dp", cfg.bottomOffsetDp)
            .apply()
        val snap = synchronized(listeners) { listeners.toList() }
        snap.forEach { it(cfg) }
    }
}
