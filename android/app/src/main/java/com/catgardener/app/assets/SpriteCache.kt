package com.catgardener.app.assets

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.Matrix
import android.graphics.Paint
import com.catgardener.app.model.CatActions
import com.catgardener.app.model.CatBreed
import kotlin.math.max
import kotlin.math.roundToInt

class CatSpriteSet(
    context: Context,
    val breed: CatBreed,
    val christmasOutfit: Boolean,
    catScale: Float
) {
    private val actions = HashMap<String, List<Bitmap>>()
    private val flipped = HashMap<String, List<Bitmap>>()
    var wallWidth: Int = 36
        private set

    init {
        val am = context.assets
        val outfitDir = if (christmasOutfit) "xmas" else "normal"
        val rawMap = HashMap<String, List<Bitmap>>()

        for (act in CatActions.DEFS.keys) {
            if (act == "land") continue
            val folder = "cats/${breed.id}/$outfitDir/$act"
            val files = try {
                am.list(folder)?.filter { it.endsWith(".png", ignoreCase = true) }?.sorted().orEmpty()
            } catch (_: Exception) {
                emptyList()
            }
            val list = ArrayList<Bitmap>(files.size.coerceAtLeast(1))
            for (fn in files) {
                am.open("$folder/$fn").use { ins ->
                    BitmapFactory.decodeStream(ins)?.let { list.add(it) }
                }
            }
            if (list.isEmpty()) {
                list.add(Bitmap.createBitmap(16, 16, Bitmap.Config.ARGB_8888))
            }
            rawMap[act] = list
        }

        val dropRaw = rawMap["drop"].orEmpty()
        val climbRaw = rawMap["climb"].orEmpty()
        val idleRaw = rawMap["idle"].orEmpty()
        rawMap["land"] = listOf(
            dropRaw.getOrElse(1) { dropRaw.first() },
            climbRaw.first(),
            idleRaw.first()
        )

        val flipMatrix = Matrix().apply { preScale(-1f, 1f) }
        for ((act, def) in CatActions.DEFS) {
            val srcList = rawMap[act].orEmpty()
            val scaledList = ArrayList<Bitmap>(def.frames)
            val needFlip = act in CatActions.FLIPPABLE
            val flippedList = if (needFlip) ArrayList<Bitmap>(def.frames) else null

            for (i in 0 until def.frames) {
                val src = srcList[i.coerceAtMost(srcList.lastIndex)]
                val sw = max(4, (src.width * catScale).roundToInt())
                val sh = max(4, (src.height * catScale).roundToInt())
                val sb = if (src.width == sw && src.height == sh) {
                    src
                } else {
                    Bitmap.createScaledBitmap(src, sw, sh, true)
                }
                scaledList.add(sb)
                if (flippedList != null) {
                    flippedList.add(Bitmap.createBitmap(sb, 0, 0, sb.width, sb.height, flipMatrix, false))
                }
            }
            actions[act] = scaledList
            if (flippedList != null) {
                flipped[act] = flippedList
            }
        }
        wallWidth = actions["wall"]?.maxOfOrNull { it.width } ?: max(24, (40 * catScale).roundToInt())
    }

    fun frame(act: String, idx: Int, flip: Boolean): Bitmap {
        val list = if (flip) flipped[act] ?: actions[act] else actions[act]
        val safe = list ?: actions["idle"]!!
        return safe[idx.coerceIn(0, safe.lastIndex)]
    }

    fun maxVisualHeight(): Int =
        max(actions["idle"]?.firstOrNull()?.height ?: 48, actions["hiss"]?.firstOrNull()?.height ?: 60)
}

class PlantAndDecorAssets(context: Context) {
    private val rawPlants = ArrayList<Bitmap>(CatActions.NUM_SPECIES * 3)
    private val rawTree = ArrayList<Bitmap>(4)
    private val rawBubbles = HashMap<String, Bitmap>()

    var scaledPlants: List<Pair<Bitmap, Bitmap>> = emptyList()
        private set
    var scaledTree: List<Bitmap> = emptyList()
        private set
    var scaledBubbles: Map<String, Bitmap> = emptyMap()
        private set

    init {
        val am = context.assets
        for (i in 1..(CatActions.NUM_SPECIES * 3)) {
            val bmp = try {
                am.open("plants/p$i.png").use { BitmapFactory.decodeStream(it) }
            } catch (_: Exception) {
                null
            } ?: Bitmap.createBitmap(8, 8, Bitmap.Config.ARGB_8888)
            rawPlants.add(bmp)
        }
        for (i in 1..4) {
            try {
                am.open("christmas/tree_f0$i.png").use { BitmapFactory.decodeStream(it)?.let(rawTree::add) }
            } catch (_: Exception) {
            }
        }
        for (k in listOf("hiss1", "hiss2", "shock")) {
            try {
                am.open("christmas/bubble_$k.png").use { ins ->
                    BitmapFactory.decodeStream(ins)?.let { rawBubbles[k] = it }
                }
            } catch (_: Exception) {
            }
        }
    }

    fun rebuild(plantScale: Float, catScale: Float, density: Float): Int {
        val stageBoost = floatArrayOf(1.45f, 1.15f, 1.00f)
        val wheatBoost = floatArrayOf(1.50f, 1.30f, 1.35f)
        val treeBoost = floatArrayOf(1.85f, 2.20f, 2.68f)

        val wiltPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG).apply {
            val cm = ColorMatrix().apply { setScale(0.98f, 0.82f, 0.56f, 1.0f) }
            colorFilter = ColorMatrixColorFilter(cm)
        }

        val outPlants = ArrayList<Pair<Bitmap, Bitmap>>(rawPlants.size)
        var tallest = 0
        for (i in rawPlants.indices) {
            val src = rawPlants[i]
            val sp = i / 3
            val st = i % 3
            val boost = when {
                sp == 8 -> wheatBoost[st]
                sp in 9..11 -> treeBoost[st]
                else -> stageBoost[st]
            }
            val s = plantScale * boost
            val nw = max(2, (src.width * s).roundToInt())
            val nh = max(2, (src.height * s).roundToInt())
            val healthy = Bitmap.createScaledBitmap(src, nw, nh, true)
            val wilted = Bitmap.createBitmap(nw, nh, Bitmap.Config.ARGB_8888)
            Canvas(wilted).drawBitmap(healthy, 0f, 0f, wiltPaint)
            outPlants.add(healthy to wilted)
            tallest = max(tallest, nh)
        }
        scaledPlants = outPlants

        val tScale = plantScale * 2.15f
        scaledTree = rawTree.map { src ->
            val tw = max(4, (src.width * tScale).roundToInt())
            val th = max(4, (src.height * tScale).roundToInt())
            tallest = max(tallest, th)
            Bitmap.createScaledBitmap(src, tw, th, true)
        }

        val bScale = catScale * 0.92f
        val bOut = HashMap<String, Bitmap>()
        for ((k, src) in rawBubbles) {
            val bw = max(8, (src.width * bScale).roundToInt())
            val bh = max(8, (src.height * bScale).roundToInt())
            bOut[k] = Bitmap.createScaledBitmap(src, bw, bh, true)
        }
        scaledBubbles = bOut

        return max((96 * density).roundToInt(), tallest + (22 * density).roundToInt())
    }
}
