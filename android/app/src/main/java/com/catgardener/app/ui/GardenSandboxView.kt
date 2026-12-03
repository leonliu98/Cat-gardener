package com.catgardener.app.ui

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import com.catgardener.app.assets.CatSpriteSet
import com.catgardener.app.assets.PlantAndDecorAssets
import com.catgardener.app.data.WeatherRepository
import com.catgardener.app.engine.CatSimulation
import com.catgardener.app.engine.GardenSimulation
import com.catgardener.app.model.AppConfig
import com.catgardener.app.model.CatActions
import com.catgardener.app.model.EnvironmentResolver
import com.catgardener.app.model.ScreenEdge
import com.catgardener.app.model.WeatherMode
import com.catgardener.app.render.GardenCanvasRenderer
import java.util.EnumMap
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.roundToInt

/**
 * Interactive in-app sandbox showing Garden OR Lotus Fish Pond + live 4-edge preview!
 */
class GardenSandboxView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : View(context, attrs) {

    private val density = resources.displayMetrics.density
    private val touchSlop = ViewConfiguration.get(context).scaledTouchSlop
    private val plantAssets = PlantAndDecorAssets(context)
    private val edgeGardens = EnumMap<ScreenEdge, GardenSimulation>(ScreenEdge::class.java).apply {
        for (e in ScreenEdge.entries) put(e, GardenSimulation())
    }
    private val primaryGarden = edgeGardens[ScreenEdge.BOTTOM]!!
    private val catSim = CatSimulation(primaryGarden)

    private var cfg = AppConfig()
    private var catScale = (cfg.catDp * density) / CatActions.HAT_SPEC
    private var plantScale = (cfg.plantDp * density) / CatActions.PLANT_SPEC
    private var activeSprites = CatSpriteSet(context, cfg.breed, cfg.christmasOutfit, catScale)
    private var swapSprites: CatSpriteSet? = null
    private var gardenH = plantAssets.rebuild(plantScale, catScale, density)

    private val windowBgPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFFFFF.toInt() }
    private val windowBarPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFE8E2D5.toInt() }
    private val windowStrokePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF4A2E1E.toInt()
        style = Paint.Style.STROKE
        strokeWidth = 2f * density
    }
    private val dotPaint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF5A4030.toInt()
        textSize = 11f * density
    }
    private val catPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val winRect = RectF()

    private var sillY = 0f
    private var lastNs = System.nanoTime()
    private var downX = 0f
    private var downY = 0f
    private var prevX = 0f
    private var prevY = 0f
    private var draggingCat = false

    private val loopHandler = Handler(Looper.getMainLooper())
    private val loop = object : Runnable {
        override fun run() {
            val nowNs = System.nanoTime()
            val dt = ((nowNs - lastNs) / 1_000_000_000f).coerceIn(0.005f, 0.05f)
            lastNs = nowNs
            tick(dt, SystemClock.uptimeMillis())
            invalidate()
            loopHandler.postDelayed(this, (1000L / cfg.targetFps).coerceAtLeast(16L))
        }
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        lastNs = System.nanoTime()
        loopHandler.post(loop)
    }

    override fun onDetachedFromWindow() {
        loopHandler.removeCallbacks(loop)
        super.onDetachedFromWindow()
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        sillY = h * 0.56f
        relayout(SystemClock.uptimeMillis())
    }

    fun updateConfig(newCfg: AppConfig, triggerBreedSwapIfChanged: Boolean = true) {
        val old = cfg
        cfg = newCfg
        val needScale = old.catDp != cfg.catDp || old.plantDp != cfg.plantDp
        val needOutfit = old.christmasOutfit != cfg.christmasOutfit
        val needBreed = old.breed != cfg.breed

        if (needScale || needOutfit) {
            catScale = (cfg.catDp * density) / CatActions.HAT_SPEC
            plantScale = (cfg.plantDp * density) / CatActions.PLANT_SPEC
            gardenH = plantAssets.rebuild(plantScale, catScale, density)
            activeSprites = CatSpriteSet(context, cfg.breed, cfg.christmasOutfit, catScale)
            if (swapSprites != null) {
                swapSprites = CatSpriteSet(context, cfg.breed, cfg.christmasOutfit, catScale)
            }
        }
        if (needBreed) {
            if (triggerBreedSwapIfChanged) {
                val ch = CatSpriteSet(context, cfg.breed, cfg.christmasOutfit, catScale)
                swapSprites = ch
                catSim.startSwapDuel(SystemClock.uptimeMillis()) {
                    activeSprites = ch
                    swapSprites = null
                }
            } else {
                activeSprites = CatSpriteSet(context, cfg.breed, cfg.christmasOutfit, catScale)
            }
        }
        if (old.pondMode != cfg.pondMode) {
            catSim.pondMode = cfg.pondMode
            catSim.job = 0
            catSim.jobPlant = -1
            catSim.nextJobMs = SystemClock.uptimeMillis() + 300L
        }
        relayout(SystemClock.uptimeMillis())
    }

    fun forceDemoAction(kind: String) {
        val now = SystemClock.uptimeMillis()
        when (kind) {
            "fertilize" -> if (primaryGarden.plants.isNotEmpty()) {
                catSim.pondMode = false
                catSim.job = 7
                catSim.jobPlant = primaryGarden.fertilizablePlant().takeIf { it >= 0 } ?: 0
            }
            "harvest" -> if (primaryGarden.plants.isNotEmpty()) {
                catSim.pondMode = false
                val idx = primaryGarden.plants.indexOfFirst { it.sp in CatActions.FRUIT_SPECIES }.takeIf { it >= 0 } ?: 0
                primaryGarden.plants[idx].sp = 9
                primaryGarden.plants[idx].stage = 2
                primaryGarden.plants[idx].harvestedAtMs = 0L
                catSim.job = 5
                catSim.jobPlant = idx
            }
            "fish" -> {
                catSim.pondMode = true
                primaryGarden.ensurePondFish(max(300, ((width - 24f * density) / density).roundToInt()))
                catSim.job = 9
                catSim.jobPlant = primaryGarden.catchableFish().takeIf { it >= 0 } ?: 0
            }
            "splash" -> {
                catSim.pondMode = true
                primaryGarden.ensurePondFish(max(300, ((width - 24f * density) / density).roundToInt()))
                catSim.job = 11
                catSim.jobPlant = 0
            }
        }
        catSim.rushUntilMs = now + 8000L
    }

    private fun relayout(nowMs: Long) {
        if (width <= 0) return
        val margin = 12f * density
        val winLeft = margin
        val winRight = width - margin
        val pad = 16f * density
        val treeReserved = if (cfg.christmasTree) (plantAssets.scaledTree.firstOrNull()?.width ?: 0) + 18f * density else 16f * density
        val widthDp = ((winRight - winLeft) / density).roundToInt()
        for (e in ScreenEdge.entries) {
            val g = edgeGardens[e]!!
            val span = if (e in setOf(ScreenEdge.BOTTOM, ScreenEdge.TOP)) (winRight - winLeft) else max(100f, height - 24f * density)
            g.leftPadPx = pad
            g.bandWidthPx = max(50f, span - pad - treeReserved)
            g.layoutPlants((span / density).roundToInt(), cfg.density, cfg.christmasTree || cfg.snowEnabled || cfg.christmasOutfit, nowMs)
            g.ensurePondFish((span / density).roundToInt())
        }
        catSim.activeGarden = primaryGarden
        catSim.resetScene(
            sillYPos = sillY,
            x0 = winLeft + pad,
            x1 = winRight - pad,
            screenFloorY = height - 8f * density,
            totalW = width.toFloat(),
            nowMs = nowMs
        )
    }

    private fun tick(dt: Float, nowMs: Long) {
        if (width <= 0) return
        val waterBmp = activeSprites.frame("water", 0, false)
        val fertBmp = activeSprites.frame("fertilize", 0, false)
        val wDx = (0.89f - 0.5f) * waterBmp.width
        val fDx = 0.32f * fertBmp.width

        for (e in cfg.enabledEdges) edgeGardens[e]?.advance(dt, nowMs)
        catSim.step(dt, nowMs, density, wDx, fDx)

        val winLeft = 12f * density
        val stripW = max(60, (width - 24f * density).roundToInt())
        val catOnSill = !catSim.dragging && !catSim.falling && !catSim.climbingBack && cfg.showGarden
        val catMoving = catOnSill && (catSim.state in setOf("crawl", "land", "leap") || catSim.swapActive)
        val catLx = if (catOnSill) catSim.x - winLeft else null
        if (cfg.pondMode) {
            primaryGarden.swayTime += dt
            primaryGarden.treeTime += dt
            primaryGarden.advancePond(dt, stripW, gardenH, density, cfg.lawn, catSim.job, catSim.frame, catLx, catMoving)
        } else {
            primaryGarden.updateGrassRipples(dt, stripW, density, catLx, catMoving)
        }

        val phase = EnvironmentResolver.resolveTimePhase(cfg.timeMode)
        val effWeather = WeatherRepository.resolveWeather(cfg.weatherMode)
        if (cfg.weatherMode == WeatherMode.AUTO) {
            WeatherRepository.maybePoll(context)
        }
        val spoutDx = if (catSim.job == 8) (if (catSim.dir >= 0) fDx else -fDx) else wDx
        val spoutUp = if (catSim.job == 8) 0.25f * fertBmp.height else 0.28f * waterBmp.height
        primaryGarden.updateEffects(
            dt = dt, H = gardenH, density = density,
            job = catSim.job, jobPlant = catSim.jobPlant, catFrame = catSim.frame,
            catLx = catSim.x - winLeft, spoutDx = spoutDx, spoutUp = spoutUp,
            plantHeights = { idx ->
                val p = primaryGarden.plants[idx]
                val sIdx = (p.sp * 3 + p.stage).coerceIn(0, plantAssets.scaledPlants.lastIndex)
                plantAssets.scaledPlants[sIdx].first.height
            },
            snowEnabled = effWeather == com.catgardener.app.model.WeatherKind.SNOW && cfg.showGarden,
            W = stripW,
            weather = effWeather,
            timePhase = phase,
            pondMode = cfg.pondMode,
            lawn = cfg.lawn
        )

        // Animate enabled peripheral mini edge strips in sandbox preview
        for (e in cfg.enabledEdges) {
            if (e == ScreenEdge.BOTTOM) continue
            val g = edgeGardens[e] ?: continue
            g.swayTime += dt
            g.treeTime += dt
            val span = max(80, (height - 24f * density).roundToInt())
            if (cfg.pondMode) g.advancePond(dt, span, (gardenH * 0.52f).roundToInt(), density * 0.55f, cfg.lawn, 0, 0, null, false)
        }
    }

    override fun onDraw(canvas: Canvas) {
        if (width <= 0 || height <= 0) return
        val margin = 12f * density
        val winLeft = margin
        val winRight = width - margin
        val winBottom = height - 8f * density

        winRect.set(winLeft, sillY, winRight, winBottom)
        canvas.drawRoundRect(winRect, 14f * density, 14f * density, windowBgPaint)
        canvas.save()
        canvas.clipRect(winLeft, sillY, winRight, sillY + 30f * density)
        canvas.drawRoundRect(winRect, 14f * density, 14f * density, windowBarPaint)
        canvas.restore()
        canvas.drawRoundRect(winRect, 14f * density, 14f * density, windowStrokePaint)

        val dotColors = intArrayOf(0xFFEA7A72.toInt(), 0xFFF2BE5C.toInt(), 0xFF7ECB9B.toInt())
        for (i in 0..2) {
            dotPaint.color = dotColors[i]
            canvas.drawCircle(winLeft + (16f + i * 14f) * density, sillY + 15f * density, 4.5f * density, dotPaint)
        }
        val modeTxt = if (cfg.pondMode) "小池塘预览 · 点击摸猫 / 拖拽会从边缘爬回" else "窗台预览 · 点击摸猫 / 拖拽会从边缘爬回"
        canvas.drawText(modeTxt, winLeft + 62f * density, sillY + 19f * density, textPaint)

        val phase = EnvironmentResolver.resolveTimePhase(cfg.timeMode)
        val effWeather = WeatherRepository.resolveWeather(cfg.weatherMode)

        // Draw miniature peripheral enabled edges inside sandbox to preview 4-edge layout cleanly!
        if (cfg.showGarden) {
            val sideThick = (gardenH * 0.45f).roundToInt()
            if (ScreenEdge.LEFT in cfg.enabledEdges) {
                canvas.save()
                GardenCanvasRenderer.applyEdgeTransform(canvas, ScreenEdge.LEFT, sideThick.toFloat(), height.toFloat())
                GardenCanvasRenderer.drawStripScene(canvas, height, sideThick, density * 0.55f, cfg.lawn, false, effWeather == com.catgardener.app.model.WeatherKind.SNOW, cfg.pondMode, edgeGardens[ScreenEdge.LEFT]!!, plantAssets, null, 0, -1, phase, effWeather)
                canvas.restore()
            }
            if (ScreenEdge.RIGHT in cfg.enabledEdges) {
                canvas.save()
                canvas.translate((width - sideThick).toFloat(), 0f)
                GardenCanvasRenderer.applyEdgeTransform(canvas, ScreenEdge.RIGHT, sideThick.toFloat(), height.toFloat())
                GardenCanvasRenderer.drawStripScene(canvas, height, sideThick, density * 0.55f, cfg.lawn, false, effWeather == com.catgardener.app.model.WeatherKind.SNOW, cfg.pondMode, edgeGardens[ScreenEdge.RIGHT]!!, plantAssets, null, 0, -1, phase, effWeather)
                canvas.restore()
            }
            if (ScreenEdge.TOP in cfg.enabledEdges) {
                canvas.save()
                GardenCanvasRenderer.drawStripScene(canvas, width, sideThick, density * 0.55f, cfg.lawn, false, effWeather == com.catgardener.app.model.WeatherKind.SNOW, cfg.pondMode, edgeGardens[ScreenEdge.TOP]!!, plantAssets, null, 0, -1, phase, effWeather)
                canvas.restore()
            }
        }

        val stripW = (winRight - winLeft).roundToInt()
        if (cfg.showGarden) {
            canvas.save()
            canvas.translate(winLeft, sillY - gardenH)
            val catOnSill = !catSim.dragging && !catSim.falling && !catSim.climbingBack
            GardenCanvasRenderer.drawStripScene(
                canvas = canvas,
                W = stripW,
                H = gardenH,
                density = density,
                lawn = cfg.lawn,
                christmasTree = cfg.christmasTree,
                snowEnabled = effWeather == com.catgardener.app.model.WeatherKind.SNOW,
                pondMode = cfg.pondMode,
                garden = primaryGarden,
                assets = plantAssets,
                catLx = if (catOnSill) catSim.x - winLeft else null,
                activeJob = catSim.job,
                activeJobPlant = catSim.jobPlant,
                timePhase = phase,
                weather = effWeather
            )
            canvas.restore()
        }

        catPaint.colorFilter = GardenCanvasRenderer.catColorFilter(phase, effWeather)
        val sSprites = swapSprites
        if (catSim.swapActive && sSprites != null) {
            val sb = sSprites.frame(catSim.swapState, catSim.swapFrame, catSim.swapDir < 0)
            val sx = catSim.swapX - sb.width * 0.5f
            val sy = sillY - sb.height
            canvas.drawBitmap(sb, sx, sy, catPaint)
            GardenCanvasRenderer.drawBubbleAbove(canvas, catSim.swapBubble?.let { plantAssets.scaledBubbles[it] }, catSim.swapX, sy, density)
        }

        val bmp = activeSprites.frame(catSim.state, catSim.frame, catSim.isFlipNeeded())
        val cx = catSim.x - bmp.width * 0.5f
        val cy = catSim.y - bmp.height
        canvas.drawBitmap(bmp, cx, cy, catPaint)
        GardenCanvasRenderer.drawBubbleAbove(canvas, catSim.catBubble?.let { plantAssets.scaledBubbles[it] }, catSim.x, cy, density)
        GardenCanvasRenderer.drawHearts(canvas, catSim, density)
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        val now = SystemClock.uptimeMillis()
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                val bmp = activeSprites.frame(catSim.state, catSim.frame, catSim.isFlipNeeded())
                val hitPad = 24f * density
                val onCat = abs(event.x - catSim.x) <= bmp.width * 0.5f + hitPad &&
                    event.y >= catSim.y - bmp.height - hitPad && event.y <= catSim.y + hitPad
                if (!onCat) return false
                downX = event.x
                downY = event.y
                prevX = event.x
                prevY = event.y
                draggingCat = false
                parent?.requestDisallowInterceptTouchEvent(true)
                return true
            }
            MotionEvent.ACTION_MOVE -> {
                val dx = event.x - prevX
                val dy = event.y - prevY
                prevX = event.x
                prevY = event.y
                if (!draggingCat && (abs(event.x - downX) > touchSlop || abs(event.y - downY) > touchSlop)) {
                    draggingCat = true
                    catSim.onDragStart()
                }
                if (draggingCat) {
                    catSim.onDragMove(dx, dy)
                }
                return true
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                parent?.requestDisallowInterceptTouchEvent(false)
                if (draggingCat) {
                    catSim.onDragEnd(density, now)
                } else {
                    catSim.onPetTap(now, density)
                }
                return true
            }
        }
        return super.onTouchEvent(event)
    }
}
