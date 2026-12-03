package com.catgardener.app.render

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.ColorFilter
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffColorFilter
import android.graphics.RectF
import com.catgardener.app.assets.PlantAndDecorAssets
import com.catgardener.app.engine.CatSimulation
import com.catgardener.app.engine.GardenSimulation
import com.catgardener.app.model.EnvironmentResolver
import com.catgardener.app.model.ScreenEdge
import com.catgardener.app.model.TimePhase
import com.catgardener.app.model.WeatherKind
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin

/**
 * Shared Canvas renderer used cleanly by BOTH the global 4-edge overlay windows and the in-app sandbox,
 * supporting both Flower/Crop Garden mode and Lotus Fish Pond mode!
 */
object GardenCanvasRenderer {

    private val moundPaint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val grassPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        strokeCap = Paint.Cap.ROUND
    }
    private val particlePaint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val outlinePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFF4A2E1E.toInt()
        style = Paint.Style.STROKE
    }
    private val ripplePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFFECFCFF.toInt()
        style = Paint.Style.STROKE
    }
    private val crestPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFFD4F6FC.toInt()
        style = Paint.Style.STROKE
    }
    private val bmpPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val glowPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val matrix = Matrix()
    private val moundPath = Path()
    private val capPath = Path()
    private val tempRect = RectF()
    private val tailPath = Path()

    private var cachedSceneKey = ""
    private var cachedSceneFilter: ColorFilter? = null
    private var cachedCatKey = ""
    private var cachedCatFilter: ColorFilter? = null

    fun envColorFilter(phase: TimePhase, weather: WeatherKind): ColorFilter? {
        if (phase == TimePhase.NOON && weather == WeatherKind.SUNNY) return null
        val key = "${phase.id}|${weather.id}"
        if (key != cachedSceneKey) {
            cachedSceneKey = key
            val m = EnvironmentResolver.sceneMultipliers(phase, weather)
            val offR = when (phase) { TimePhase.DAWN -> 4f; TimePhase.DUSK -> 8f; else -> 0f }
            val offG = if (phase == TimePhase.DUSK) 2f else 0f
            val offB = when (phase) { TimePhase.DAWN -> 6f; TimePhase.NIGHT -> 7f; else -> 0f }
            val cm = ColorMatrix(floatArrayOf(
                m[0], 0f, 0f, 0f, offR,
                0f, m[1], 0f, 0f, offG,
                0f, 0f, m[2], 0f, offB,
                0f, 0f, 0f, 1f, 0f
            ))
            cachedSceneFilter = ColorMatrixColorFilter(cm)
        }
        return cachedSceneFilter
    }

    fun catColorFilter(phase: TimePhase, weather: WeatherKind): ColorFilter? {
        if (phase == TimePhase.NOON && weather != WeatherKind.RAIN) return null
        val key = "${phase.id}|${weather.id}"
        if (key != cachedCatKey) {
            cachedCatKey = key
            val m = EnvironmentResolver.catMultipliers(phase, weather)
            val offR = if (phase == TimePhase.DUSK) 4f else 0f
            val offB = if (phase == TimePhase.NIGHT) 5f else 0f
            val cm = ColorMatrix(floatArrayOf(
                m[0], 0f, 0f, 0f, offR,
                0f, m[1], 0f, 0f, 0f,
                0f, 0f, m[2], 0f, offB,
                0f, 0f, 0f, 1f, 0f
            ))
            cachedCatFilter = ColorMatrixColorFilter(cm)
        }
        return cachedCatFilter
    }

    fun applyEdgeTransform(canvas: Canvas, edge: ScreenEdge, viewW: Float, viewH: Float) {
        when (edge) {
            ScreenEdge.BOTTOM, ScreenEdge.TOP -> Unit
            ScreenEdge.LEFT -> {
                canvas.translate(viewW, 0f)
                canvas.rotate(90f)
            }
            ScreenEdge.RIGHT -> {
                canvas.translate(0f, viewH)
                canvas.rotate(-90f)
            }
        }
    }

    fun drawStripScene(
        canvas: Canvas,
        W: Int,
        H: Int,
        density: Float,
        lawn: Float,
        christmasTree: Boolean,
        snowEnabled: Boolean,
        pondMode: Boolean,
        garden: GardenSimulation,
        assets: PlantAndDecorAssets,
        catLx: Float?,
        activeJob: Int,
        activeJobPlant: Int,
        timePhase: TimePhase = TimePhase.NOON,
        weather: WeatherKind = if (snowEnabled) WeatherKind.SNOW else WeatherKind.SUNNY
    ) {
        if (pondMode) {
            drawPondStrip(canvas, W, H, density, lawn, christmasTree, snowEnabled, garden, assets, timePhase, weather)
        } else {
            drawGardenStrip(canvas, W, H, density, lawn, christmasTree, snowEnabled, garden, assets, catLx, activeJob, activeJobPlant, timePhase, weather)
        }
    }

    fun drawPondStrip(
        canvas: Canvas,
        W: Int,
        H: Int,
        density: Float,
        lawn: Float,
        christmasTree: Boolean,
        snowEnabled: Boolean,
        garden: GardenSimulation,
        assets: PlantAndDecorAssets,
        timePhase: TimePhase = TimePhase.NOON,
        weather: WeatherKind = if (snowEnabled) WeatherKind.SNOW else WeatherKind.SUNNY
    ) {
        if (W <= 0 || H <= 0) return
        val bottomInset = max(2f, 2f * density)
        val floorY = H - bottomInset
        val pondH = max(18f * density, (24f + 10f * lawn) * density)
        val yTop = max(4f, floorY - pondH)
        val snowActive = weather == WeatherKind.SNOW
        val cf = envColorFilter(timePhase, weather)

        // 1) Sky-phase Pond Water Wave + Cat Wading Wake Perturbation (NO green top stripe)
        capPath.reset()
        capPath.moveTo(0f, yTop)
        val hasWake = garden.pondWakeStrength > 0.02f && garden.pondWakeX in 0f..W.toFloat()
        val sigmaW = max(12f, 34f * density)
        var x = 0f
        while (x <= W) {
            var wy = yTop + sin(x * 0.045f + garden.swayTime * 2.2f) * 1.1f * density +
                cos(x * 0.09f - garden.swayTime * 1.5f) * 0.5f * density
            if (hasWake) {
                val dxW = x - garden.pondWakeX
                val env = kotlin.math.exp(-(dxW * dxW) / (2f * sigmaW * sigmaW))
                wy += 2.6f * density * garden.pondWakeStrength * env * cos(dxW / max(2f, 5.5f * density) - garden.swayTime * 10.5f)
            }
            capPath.lineTo(x, wy)
            x += 8f
        }
        capPath.lineTo(W.toFloat(), H.toFloat())
        capPath.lineTo(0f, H.toFloat())
        capPath.close()
        moundPaint.colorFilter = cf
        moundPaint.color = when {
            snowActive -> 0xCC70BCDE.toInt()
            timePhase == TimePhase.DUSK -> 0xCC8AB2D4.toInt()
            timePhase == TimePhase.DAWN -> 0xCC70CAE2.toInt()
            timePhase == TimePhase.NIGHT -> 0xCC4C98DA.toInt()
            else -> 0xCC62C8D6.toInt()
        }
        moundPaint.alpha = 218
        canvas.drawPath(capPath, moundPaint)
        moundPaint.colorFilter = null

        // Sparkling translucent meniscus crest right at water's top surface
        crestPaint.colorFilter = cf
        crestPaint.color = when (timePhase) {
            TimePhase.DUSK -> 0xFFF8E0BA.toInt()
            TimePhase.DAWN -> 0xFFF6E8EC.toInt()
            TimePhase.NIGHT -> 0xFFD8ECFF.toInt()
            TimePhase.NOON -> 0xFFE2FAFF.toInt()
        }
        crestPaint.strokeWidth = max(1.6f, 2.0f * density)
        val crestPath = Path()
        x = 6f * density
        var started = false
        while (x <= W - 6f * density) {
            var wy = yTop + sin(x * 0.045f + garden.swayTime * 2.2f) * 1.1f * density +
                cos(x * 0.09f - garden.swayTime * 1.5f) * 0.5f * density
            if (hasWake) {
                val dxW = x - garden.pondWakeX
                val env = kotlin.math.exp(-(dxW * dxW) / (2f * sigmaW * sigmaW))
                wy += 2.6f * density * garden.pondWakeStrength * env * cos(dxW / max(2f, 5.5f * density) - garden.swayTime * 10.5f)
            }
            if (!started) {
                crestPath.moveTo(x, wy)
                started = true
            } else {
                crestPath.lineTo(x, wy)
            }
            x += 8f
        }
        canvas.drawPath(crestPath, crestPaint)
        crestPaint.colorFilter = null

        // 2) Expanding double-ring surface wake ripples (under floating pads)
        ripplePaint.strokeWidth = max(1.2f, 1.4f * density)
        for (rp in garden.ripples) {
            val a = (215f * (rp.life / max(0.01f, rp.maxLife)).coerceIn(0f, 1f)).toInt()
            if (a <= 10) continue
            ripplePaint.alpha = a
            canvas.drawOval(rp.x - rp.r, rp.y - rp.r * 0.34f, rp.x + rp.r, rp.y + rp.r * 0.34f, ripplePaint)
            if (rp.r > 6f * density) {
                ripplePaint.alpha = (a * 0.55f).toInt()
                val ir = rp.r * 0.58f
                canvas.drawOval(rp.x - ir, rp.y - ir * 0.34f, rp.x + ir, rp.y + ir * 0.34f, ripplePaint)
            }
        }

        // 3) Procedural spine-wave swimming fish with continuous smooth U-turn projection (no jump!)
        particlePaint.colorFilter = cf
        outlinePaint.colorFilter = cf
        moundPaint.colorFilter = cf
        val bodyColors = intArrayOf(0xFFF67234.toInt(), 0xFF4AAEE8.toInt(), 0xFFF8D044.toInt(), 0xFFF8F4EE.toInt())
        val finColors = intArrayOf(0xFFFCC64E.toInt(), 0xFFB0EAFF.toInt(), 0xFFFFF4B0.toInt(), 0xFFEA423A.toInt())
        val profS = floatArrayOf(0.60f, 0.42f, 0.16f, -0.12f, -0.40f, -0.62f, -0.76f)
        val profW = floatArrayOf(0.22f, 0.78f, 1.00f, 0.88f, 0.56f, 0.26f, 0.22f)
        val sxPts = FloatArray(7)
        val syPts = FloatArray(7)
        val srPts = FloatArray(7)

        for (f in garden.fishes) {
            if (f.caught > 0f) continue
            val cx = garden.leftPadPx + f.u * garden.bandWidthPx
            val fy = yTop + 4f * density + f.depth * max(4f, pondH - 8f * density)
            val bCol = bodyColors[f.kind % bodyColors.size]
            val fCol = finColors[f.kind % finColors.size]
            val proj = f.face.coerceIn(-1f, 1f)
            val absP = abs(proj)
            val bodyL = 12.5f * density * proj
            val bodyH = 3.2f * density
            val amp = (if (f.scared > 0f) 2.3f else 1.55f) * density

            for (i in 0..6) {
                val k = i / 6f
                sxPts[i] = cx + profS[i] * bodyL
                syPts[i] = fy + amp * k.pow(1.45f) * sin(f.tailPhase - 3.3f * k)
                srPts[i] = profW[i] * bodyH
            }

            moundPath.reset()
            moundPath.moveTo(sxPts[0], syPts[0] - srPts[0])
            for (i in 1..6) moundPath.lineTo(sxPts[i], syPts[i] - srPts[i])
            for (i in 6 downTo 0) moundPath.lineTo(sxPts[i], syPts[i] + srPts[i])
            moundPath.close()

            val tx0 = sxPts[6]
            val ty0 = syPts[6]
            val tr0 = srPts[6]
            val tailW1 = amp * 1.10f * sin(f.tailPhase - 4.0f)
            val tailW2 = amp * 1.32f * sin(f.tailPhase - 4.5f)
            val tailLen = 5.4f * density * proj
            val tailH = (4.0f * density) * (0.65f + 0.35f * absP)
            tailPath.reset()
            tailPath.moveTo(tx0, ty0 - tr0 * 0.9f)
            tailPath.lineTo(tx0 - tailLen * 0.55f, fy + tailW1 - tailH * 0.65f)
            tailPath.lineTo(tx0 - tailLen, fy + tailW2 - tailH)
            tailPath.lineTo(tx0 - tailLen * 0.65f, fy + tailW1)
            tailPath.lineTo(tx0 - tailLen, fy + tailW2 + tailH)
            tailPath.lineTo(tx0 - tailLen * 0.55f, fy + tailW1 + tailH * 0.65f)
            tailPath.lineTo(tx0, ty0 + tr0 * 0.9f)
            tailPath.close()

            val finFlutter = sin(f.tailPhase * 0.9f + 1.2f) * 1.1f * density
            capPath.reset()
            capPath.moveTo(sxPts[2], syPts[2] + srPts[2] * 0.45f)
            capPath.lineTo(sxPts[2] - 3.8f * density * proj, syPts[2] + srPts[2] + 2.1f * density + finFlutter)
            capPath.lineTo(sxPts[2] - 1.5f * density * proj, syPts[2] + srPts[2] * 0.75f)
            capPath.close()

            outlinePaint.color = 0xFF304C6C.toInt()
            outlinePaint.strokeWidth = max(1f, 1.1f * density)
            outlinePaint.alpha = 185
            particlePaint.color = fCol
            particlePaint.alpha = 240
            canvas.drawPath(tailPath, particlePaint)
            canvas.drawPath(tailPath, outlinePaint)
            canvas.drawPath(capPath, particlePaint)
            canvas.drawPath(capPath, outlinePaint)

            particlePaint.color = bCol
            particlePaint.alpha = 248
            outlinePaint.color = 0xFF243A58.toInt()
            outlinePaint.alpha = 225
            canvas.drawPath(moundPath, particlePaint)
            canvas.drawPath(moundPath, outlinePaint)

            if (f.kind == 3) {
                particlePaint.color = fCol
                particlePaint.alpha = 242
                val rxM = max(1.6f, 3.2f * density * absP)
                canvas.drawOval(
                    sxPts[2] - rxM,
                    syPts[2] - 2.0f * density,
                    sxPts[2] + rxM,
                    syPts[2] + 1.2f * density,
                    particlePaint
                )
            }

            if (absP >= 0.22f) {
                particlePaint.color = 0xFF16181E.toInt()
                particlePaint.alpha = 255
                canvas.drawCircle(
                    sxPts[1] + 0.9f * density * proj,
                    syPts[1] - srPts[1] * 0.25f,
                    max(1f, 0.85f * density),
                    particlePaint
                )
            }
        }
        outlinePaint.color = 0xFF4A2E1E.toInt()

        // 4) Floating notched lily pads & multi-petal pink lotus blossom
        outlinePaint.strokeWidth = max(1.1f, 1.3f * density)
        for ((uPad, hasBloom) in listOf(0.16f to false, 0.48f to true, 0.80f to false)) {
            val lx = garden.leftPadPx + uPad * garden.bandWidthPx + sin(garden.swayTime * 1.3f + uPad * 5f) * 2f * density
            val ly = yTop + pondH * 0.28f
            val rx = 10.5f * density
            val ry = 4.0f * density
            tempRect.set(lx - rx, ly - ry, lx + rx, ly + ry)
            moundPaint.color = 0xFF5CB256.toInt()
            moundPaint.alpha = 248
            canvas.drawArc(tempRect, 18f, 324f, true, moundPaint)
            outlinePaint.color = 0xFF386C34.toInt()
            outlinePaint.alpha = 235
            canvas.drawArc(tempRect, 18f, 324f, true, outlinePaint)
            if (hasBloom) {
                val bx = lx
                val by = ly - 2.5f * density
                outlinePaint.color = 0xFF924C6C.toInt()
                outlinePaint.alpha = 215
                for ((dxP, colP) in listOf(-2.8f to 0xFFF492BA.toInt(), 2.8f to 0xFFF492BA.toInt(), 0f to 0xFFFEBED6.toInt())) {
                    moundPaint.color = colP
                    canvas.drawOval(bx + (dxP - 3.2f) * density, by - 4.0f * density, bx + (dxP + 3.2f) * density, by + 2.2f * density, moundPaint)
                    canvas.drawOval(bx + (dxP - 3.2f) * density, by - 4.0f * density, bx + (dxP + 3.2f) * density, by + 2.2f * density, outlinePaint)
                }
                moundPaint.color = 0xFFFCDA5C.toInt()
                canvas.drawCircle(bx, by - 0.8f * density, 1.5f * density, moundPaint)
            }
        }
        outlinePaint.color = 0xFF4A2E1E.toInt()
        particlePaint.colorFilter = null
        outlinePaint.colorFilter = null
        moundPaint.colorFilter = null

        // 5) Christmas tree, night fireflies, weather & splash droplets
        drawChristmasSnowAndParticles(canvas, W, H, floorY, density, christmasTree, snowEnabled, garden, assets, timePhase, weather)
    }

    fun drawGardenStrip(
        canvas: Canvas,
        W: Int,
        H: Int,
        density: Float,
        lawn: Float,
        christmasTree: Boolean,
        snowEnabled: Boolean,
        garden: GardenSimulation,
        assets: PlantAndDecorAssets,
        catLx: Float?,
        activeJob: Int,
        activeJobPlant: Int,
        timePhase: TimePhase = TimePhase.NOON,
        weather: WeatherKind = if (snowEnabled) WeatherKind.SNOW else WeatherKind.SUNNY
    ) {
        if (W <= 0 || H <= 0) return
        val bottomInset = max(2f, 2f * density)
        val floorY = H - bottomInset
        val snowActive = weather == WeatherKind.SNOW
        val cf = envColorFilter(timePhase, weather)

        // 1) Rich earthen moss mound strip along base
        garden.rebuildGrassGeometry(W, H, density, lawn, snowActive)
        if (garden.moundTopY.size == W) {
            moundPath.reset()
            moundPath.moveTo(0f, H.toFloat())
            var x = 0
            while (x < W) {
                moundPath.lineTo(x.toFloat(), garden.moundTopY[x])
                x += 4
            }
            moundPath.lineTo((W - 1).toFloat(), garden.moundTopY[W - 1])
            moundPath.lineTo(W.toFloat(), H.toFloat())
            moundPath.close()

            moundPaint.colorFilter = cf
            moundPaint.color = if (snowActive) 0xFF487846.toInt() else 0xFF4E8640.toInt()
            moundPaint.alpha = 255
            canvas.drawPath(moundPath, moundPaint)

            capPath.reset()
            capPath.moveTo(0f, garden.moundTopY[0])
            x = 0
            while (x < W) {
                capPath.lineTo(x.toFloat(), garden.moundTopY[x])
                x += 4
            }
            capPath.lineTo((W - 1).toFloat(), garden.moundTopY[W - 1])
            capPath.lineTo((W - 1).toFloat(), garden.moundTopY[W - 1] + 4f * density)
            x = W - 1
            while (x >= 0) {
                capPath.lineTo(x.toFloat(), garden.moundTopY[x] + 4f * density)
                x -= 4
            }
            capPath.close()
            moundPaint.color = if (snowActive) 0xFFF2F6FA.toInt() else 0xFF7CB458.toInt()
            canvas.drawPath(capPath, moundPaint)
            moundPaint.colorFilter = null
        }

        // 2) Tall crushable grass blades reacting to cat footsteps!
        val nBins = garden.crushTrail.size.coerceAtLeast(1)
        val partRad = 26f * density
        grassPaint.strokeWidth = max(1.1f, 1.35f * density)
        grassPaint.colorFilter = cf
        for (tuft in garden.tufts) {
            val bin = (tuft.bx / 3f).toInt().coerceIn(0, nBins - 1)
            val rip = garden.rippleDisp[bin]
            val trailC = garden.crushTrail[bin]
            val trailD = garden.crushDir[bin]
            val breeze = 0.85f * density * sin(garden.swayTime * 2.0f + tuft.phase) * (1f - 0.7f * trailC)

            var instC = 0f
            var instPush = 0f
            if (catLx != null) {
                val dist = tuft.bx - catLx
                val ad = abs(dist)
                if (ad < partRad) {
                    val u = 1f - ad / partRad
                    instC = u * u
                    val sign = if (dist >= 0f) 1f else -1f
                    instPush = sign * (10f + 9f * lawn) * density * (u * (1.15f - 0.25f * u))
                }
            }
            val flat = min(1f, max(instC, trailC))
            val crush = max(0.30f, 1f - 0.66f * flat)
            val trailPush = trailD * (14f + 13f * lawn) * density * trailC
            val push = if (abs(instPush) >= abs(trailPush)) instPush else trailPush

            val effH = max(2f, tuft.bh * crush - max(0f, rip) * 0.25f)
            val effLean = tuft.natLean * (1f - 0.4f * flat) + breeze + push + (if (tuft.natLean >= 0f) rip * 0.4f else -rip * 0.4f)

            grassPaint.color = tuft.colorRgb
            grassPaint.alpha = (230 * tuft.edgeAlpha).toInt().coerceIn(0, 255)
            val midX = tuft.bx + effLean * 0.35f
            val midY = tuft.byBase - effH * 0.55f
            val tipX = tuft.bx + effLean
            val tipY = tuft.byBase - effH
            canvas.drawLine(tuft.bx, tuft.byBase, midX, midY, grassPaint)
            canvas.drawLine(midX, midY, tipX, tipY, grassPaint)
        }
        grassPaint.colorFilter = null

        // 3) Plants / wheat / fruit trees
        bmpPaint.colorFilter = cf
        val plantsList = assets.scaledPlants
        for (i in garden.plants.indices) {
            val p = garden.plants[i]
            val idx = (p.sp * 3 + p.stage).coerceIn(0, plantsList.lastIndex)
            val pair = plantsList[idx]
            val bmp = if (p.water < 0.15f) pair.second else pair.first
            val scalePop = if (p.pop > 0.02f) 1f + 0.13f * p.pop else 1f
            val cx = garden.leftPadPx + p.u * garden.bandWidthPx
            val phase = p.u * 5.4f + p.sp * 2.3f
            val gust = (3.0f + 1.6f * sin(garden.swayTime * 0.8f + phase * 1.9f)) * sin(garden.swayTime * 2.2f + phase)
            val shakeSkew = if (activeJob == 6 && activeJobPlant == i) 0.14f * sin(garden.swayTime * 36f) else 0f

            matrix.reset()
            matrix.postTranslate(-bmp.width * 0.5f, -bmp.height.toFloat())
            matrix.postSkew(gust * 0.015f + shakeSkew, 0f)
            if (scalePop != 1f) matrix.postScale(scalePop, scalePop)
            matrix.postTranslate(cx, floorY + p.yJit)

            val shimmer = max(
                max(p.wet * 0.45f, if (weather == WeatherKind.RAIN) 0.14f else 0f),
                if (p.fert > 0f) 0.14f + 0.08f * sin(garden.swayTime * 4f + phase) else 0f
            )
            if (shimmer > 0.05f) {
                glowPaint.colorFilter = PorterDuffColorFilter(
                    ((min(95, (shimmer * 140).toInt()) shl 24) or if (p.fert > 0f) 0xFFE690 else 0xFFFFFF),
                    PorterDuff.Mode.SRC_ATOP
                )
                canvas.drawBitmap(bmp, matrix, glowPaint)
            } else {
                canvas.drawBitmap(bmp, matrix, bmpPaint)
            }
        }
        bmpPaint.colorFilter = null

        // 4) Christmas Tree, Fireflies, Rain/Snow Weather, Water/Fert Particles, & Harvest Fruits
        drawChristmasSnowAndParticles(canvas, W, H, floorY, density, christmasTree, snowEnabled, garden, assets, timePhase, weather)

        outlinePaint.strokeWidth = max(1f, 1.2f * density)
        for (d in garden.harvestDrops) {
            val a = (255f * (d.life / 0.45f).coerceIn(0f, 1f)).toInt()
            if (a <= 8) continue
            val rx = if (d.isGrain) d.radius + 1f * density else d.radius
            val ry = if (d.isGrain) max(1.5f * density, d.radius - 0.8f * density) else d.radius
            particlePaint.color = d.colorRgb
            particlePaint.alpha = a
            canvas.drawOval(d.x - rx, d.y - ry, d.x + rx, d.y + ry, particlePaint)
            outlinePaint.alpha = a
            canvas.drawOval(d.x - rx, d.y - ry, d.x + rx, d.y + ry, outlinePaint)
        }
    }

    private fun drawChristmasSnowAndParticles(
        canvas: Canvas,
        W: Int,
        H: Int,
        floorY: Float,
        density: Float,
        christmasTree: Boolean,
        snowEnabled: Boolean,
        garden: GardenSimulation,
        assets: PlantAndDecorAssets,
        timePhase: TimePhase = TimePhase.NOON,
        weather: WeatherKind = if (snowEnabled) WeatherKind.SNOW else WeatherKind.SUNNY
    ) {
        if (christmasTree && assets.scaledTree.isNotEmpty()) {
            bmpPaint.colorFilter = envColorFilter(timePhase, weather)
            val tf = ((garden.treeTime * 2.2f).toInt()) % assets.scaledTree.size
            val treeBmp = assets.scaledTree[tf]
            val tx = max(garden.leftPadPx, W - treeBmp.width - 14f * density)
            val ty = floorY - treeBmp.height + 2f * density
            canvas.drawBitmap(treeBmp, tx, ty, bmpPaint)
            bmpPaint.colorFilter = null
        }

        if (timePhase == TimePhase.NIGHT) {
            for (ff in garden.fireflies) {
                val glow = 0.45f + 0.55f * max(0f, sin(garden.weatherTime * 3.1f + ff.phase))
                val aCore = (235f * glow).toInt()
                if (aCore <= 18) continue
                particlePaint.color = 0xFFE1F287.toInt()
                particlePaint.alpha = (aCore * 0.36f).toInt()
                canvas.drawCircle(ff.x, ff.y, ff.radius * 1.9f, particlePaint)
                particlePaint.color = 0xFFFFF8A8.toInt()
                particlePaint.alpha = aCore
                canvas.drawCircle(ff.x, ff.y, ff.radius, particlePaint)
            }
        }

        if (weather == WeatherKind.SNOW) {
            for (f in garden.flakes) {
                val a = if (f.settled <= 0f) 230 else (230f * (f.settled / 0.5f).coerceIn(0f, 1f)).toInt()
                if (a <= 6) continue
                particlePaint.color = 0xFFDCC8B8.toInt()
                particlePaint.alpha = a / 2
                canvas.drawCircle(f.x, f.y, f.radius + 1f, particlePaint)
                particlePaint.color = 0xFFFFFFFF.toInt()
                particlePaint.alpha = a
                canvas.drawCircle(f.x, f.y, f.radius, particlePaint)
            }
        }

        if (weather == WeatherKind.RAIN) {
            crestPaint.strokeWidth = max(1.1f, 1.35f * density)
            crestPaint.color = 0xFFB8E6FC.toInt()
            crestPaint.alpha = 185
            for (d in garden.rainDrops) {
                val invLen = if (d.vy > 1f) d.length / d.vy else 0f
                val tx = d.x - d.vx * invLen
                val ty = d.y - d.length
                canvas.drawLine(d.x, d.y, tx, ty, crestPaint)
            }
            crestPaint.alpha = 255
        }

        for (b in garden.particles) {
            val a = if (b.kind in intArrayOf(0, 2)) 255 else (235f * (b.life / max(0.01f, b.maxLife))).toInt().coerceIn(0, 255)
            when (b.kind) {
                0 -> {
                    particlePaint.color = 0xFF7AC4EC.toInt()
                    particlePaint.alpha = a
                    canvas.drawOval(b.x - 2f * density, b.y - 3.5f * density, b.x + 2f * density, b.y + 3.5f * density, particlePaint)
                }
                1 -> {
                    particlePaint.color = 0xFFECFAFF.toInt()
                    particlePaint.alpha = a
                    canvas.drawCircle(b.x, b.y, 1.5f * density, particlePaint)
                }
                2 -> {
                    particlePaint.color = 0xFF9C682E.toInt()
                    particlePaint.alpha = 255
                    canvas.drawCircle(b.x, b.y, 2.2f * density, particlePaint)
                    particlePaint.color = 0xFFE8B84E.toInt()
                    canvas.drawCircle(b.x - 0.5f * density, b.y - 0.5f * density, 1.3f * density, particlePaint)
                }
                else -> {
                    val r = 2.6f * density
                    particlePaint.color = 0xFFFFF6A8.toInt()
                    particlePaint.alpha = a
                    canvas.drawLine(b.x - r, b.y, b.x + r, b.y, particlePaint)
                    canvas.drawLine(b.x, b.y - r, b.x, b.y + r, particlePaint)
                    particlePaint.color = 0xFFA8EC76.toInt()
                    particlePaint.alpha = a
                    canvas.drawCircle(b.x, b.y, 1.1f * density, particlePaint)
                }
            }
        }
    }

    fun drawHearts(canvas: Canvas, cat: CatSimulation, density: Float, offsetX: Float = 0f, offsetY: Float = 0f) {
        val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = 0xFFE85A70.toInt()
            textSize = 15f * density
        }
        for (h in cat.hearts) {
            textPaint.alpha = (255f * (h.life / max(0.01f, h.maxLife)).pow(0.8f)).toInt().coerceIn(0, 255)
            canvas.drawText("♥", h.x - offsetX, h.y - offsetY, textPaint)
        }
    }

    fun drawBubbleAbove(
        canvas: Canvas,
        bmp: Bitmap?,
        catCenterX: Float,
        catTopY: Float,
        density: Float
    ) {
        if (bmp == null) return
        val bx = catCenterX - bmp.width * 0.5f
        val by = catTopY - bmp.height - 4f * density
        canvas.drawBitmap(bmp, bx, by, bmpPaint)
    }
}
