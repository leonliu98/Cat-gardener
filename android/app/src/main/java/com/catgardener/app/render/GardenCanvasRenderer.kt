package com.catgardener.app.render

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffColorFilter
import com.catgardener.app.assets.PlantAndDecorAssets
import com.catgardener.app.engine.CatSimulation
import com.catgardener.app.engine.GardenSimulation
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin

/**
 * Shared Canvas renderer used cleanly by BOTH the global overlay windows and the in-app sandbox.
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
    private val bmpPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val glowPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val matrix = Matrix()
    private val moundPath = Path()
    private val capPath = Path()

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
        catMoving: Boolean,
        activeJob: Int,
        activeJobPlant: Int
    ) {
        if (W <= 0 || H <= 0) return
        val bottomInset = max(2f, 2f * density)
        val floorY = H - bottomInset

        // 1) Rich earthen moss mound strip along base
        garden.rebuildGrassGeometry(W, H, density, lawn, snowEnabled)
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

            moundPaint.color = if (snowEnabled) 0xFF487846.toInt() else 0xFF4E8640.toInt()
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
            moundPaint.color = if (snowEnabled) 0xFFF2F6FA.toInt() else 0xFF7CB458.toInt()
            canvas.drawPath(capPath, moundPaint)
        }

        // 2) Tall crushable grass blades reacting to cat footsteps!
        val nBins = garden.crushTrail.size.coerceAtLeast(1)
        val partRad = 26f * density
        grassPaint.strokeWidth = max(1.1f, 1.35f * density)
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

        // 3) Christmas Tree on right side of strip
        if (christmasTree && assets.scaledTree.isNotEmpty()) {
            val tf = ((garden.treeTime * 2.2f).toInt()) % assets.scaledTree.size
            val treeBmp = assets.scaledTree[tf]
            val tx = max(garden.leftPadPx, W - treeBmp.width - 14f * density)
            val ty = floorY - treeBmp.height + 2f * density
            canvas.drawBitmap(treeBmp, tx, ty, bmpPaint)
        }

        // 4) Plants / wheat / fruit trees with wind sway, shaking harvest & fertilized shimmer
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
                p.wet * 0.45f,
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

        // 5) Snowflakes
        if (snowEnabled) {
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

        // 6) Water droplets, fertilizer granules & nutrient sparkles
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

        // 7) Bouncing harvested fruits & golden wheat grains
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
