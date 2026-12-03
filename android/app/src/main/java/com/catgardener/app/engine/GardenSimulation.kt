package com.catgardener.app.engine

import com.catgardener.app.model.CatActions
import com.catgardener.app.model.TimePhase
import com.catgardener.app.model.WeatherKind
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

data class PlantInst(
    var sp: Int = 0,
    var stage: Int = 0,
    var u: Float = 0.5f,
    var yJit: Float = 0f,
    var water: Float = 1f,
    var grow: Float = 0f,
    var pop: Float = 0f,
    var wet: Float = 0f,
    var fert: Float = 0f,
    var harvestedAtMs: Long = 0L
)

data class GardenParticle(
    var x: Float,
    var y: Float,
    var vx: Float,
    var vy: Float,
    var life: Float,
    val maxLife: Float,
    val targetY: Float,
    val kind: Int // 0=water drop, 1=water splash, 2=fertilizer granule, 3=nutrient sparkle
)

data class HarvestDrop(
    var x: Float,
    var y: Float,
    var vx: Float,
    var vy: Float,
    val radius: Float,
    val colorRgb: Int,
    var life: Float,
    val maxLife: Float,
    val floorY: Float,
    var bounces: Int = 0,
    val isGrain: Boolean = false
)

data class SnowFlake(
    var x: Float,
    var y: Float,
    val vy: Float,
    val vxAmp: Float,
    val phase: Float,
    val radius: Float,
    var settled: Float = 0f
)

data class RainDrop(
    var x: Float,
    var y: Float,
    val vx: Float,
    val vy: Float,
    val length: Float,
    var splashY: Float
)

data class Firefly(
    var x: Float,
    var y: Float,
    var vx: Float,
    var vy: Float,
    val phase: Float,
    val radius: Float
)

data class GrassTuft(
    val bx: Float,
    val byBase: Float,
    val bh: Float,
    val natLean: Float,
    val colorRgb: Int,
    val edgeAlpha: Float,
    val phase: Float
)

data class PondFish(
    var u: Float,
    var depth: Float,
    var dir: Int,
    var speed: Float,
    val kind: Int, // 0 coral goldfish, 1 azure killifish, 2 sunny lemon, 3 scarlet tancho koi
    val phase: Float,
    var scared: Float = 0f,
    var caught: Float = 0f,
    var face: Float = 1f,
    var vx: Float = 0f,
    var targetDepth: Float = 0.5f,
    var tailPhase: Float = 0f,
    var pauseT: Float = 0f
)

data class PondRipple(
    val x: Float,
    val y: Float,
    var r: Float,
    val maxR: Float,
    var life: Float,
    val maxLife: Float
)

/**
 * Pure simulation state for the windowsill garden OR lotus fish pond, watering,
 * pouch fertilizing, wheat/fruit harvests, pond splashes/catching, snow, and grass physics.
 */
class GardenSimulation(private val rng: Random = Random.Default) {

    val plants = ArrayList<PlantInst>()
    val fishes = ArrayList<PondFish>()
    val ripples = ArrayList<PondRipple>()
    val particles = ArrayList<GardenParticle>()
    val harvestDrops = ArrayList<HarvestDrop>()
    val flakes = ArrayList<SnowFlake>()
    val rainDrops = ArrayList<RainDrop>()
    val fireflies = ArrayList<Firefly>()
    val tufts = ArrayList<GrassTuft>()

    var swayTime = 0f
    var snowTime = 0f
    var weatherTime = 0f
    var treeTime = 0f
    var graceUntilMs = 0L
    var stripWidthPx = 0
    var stripHeightPx = 96
    var leftPadPx = 22f
    var bandWidthPx = 300f

    var splashPlantIdx = -1
    var fertBurstPlantIdx = -1
    var harvestBurstPlantIdx = -1
    var pondSplashX = -1f
    var pondWakeX = -1f
    var pondWakeStrength = 0f
    private var pondPrevCatLx: Float? = null
    private var pondStepAcc = 0f
    private var bitAcc = 0f
    private var fertAcc = 0f
    private var harvestAcc = 0f

    // 1D grass flatten & spring ripple field (1 bin per 3px)
    var rippleDisp = FloatArray(16)
    var rippleVel = FloatArray(16)
    var crushTrail = FloatArray(16)
    var crushDir = FloatArray(16)
    var moundTopY = FloatArray(16)
    private var prevCatLx: Float? = null

    private var cachedGrassKey = ""

    companion object {
        private val FRUIT_COLORS = mapOf(
            8 to intArrayOf(0xFFEEC24A.toInt(), 0xFFDCA632.toInt()), // Wheat grain
            9 to intArrayOf(0xFFE03A38.toInt(), 0xFFF25C52.toInt()), // Apple
            10 to intArrayOf(0xFFF69024.toInt(), 0xFFFFB240.toInt()), // Orange
            11 to intArrayOf(0xFFD6244C.toInt(), 0xFFEA466C.toInt())  // Cherry
        )

        fun plantCount(widthDp: Int, densityMode: Int): Int {
            var n = (widthDp / 108).coerceIn(3, 8)
            when (densityMode) {
                0 -> n = max(2, n - 2)
                2 -> n = min(10, n + 2)
            }
            return n
        }
    }

    fun layoutPlants(widthDp: Int, densityMode: Int, christmasMode: Boolean, nowMs: Long) {
        val targetN = plantCount(widthDp, densityMode)
        val firstInit = plants.isEmpty()
        while (plants.size < targetN) plants.add(PlantInst())
        if (plants.size > targetN) {
            while (plants.size > targetN) plants.removeAt(plants.lastIndex)
        }
        val pool = if (christmasMode) {
            intArrayOf(8, 9, 10, 11, 3, 4, 8, 9, 0, 1, 2, 5, 6, 7, 10, 11)
        } else {
            intArrayOf(8, 9, 10, 11, 0, 1, 2, 8, 9, 5, 6, 7, 10, 11)
        }
        val startStages = intArrayOf(2, 1, 0, 2, 1, 0)
        for (i in plants.indices) {
            val p = plants[i]
            val base = (i + 1f) / (targetN + 1f)
            val jit = (rng.nextFloat() - 0.5f) * 0.04f
            p.u = (base + jit).coerceIn(0.05f, 0.95f)
            if (firstInit) {
                p.sp = pool[i % pool.size]
                p.stage = if (p.sp in CatActions.FRUIT_SPECIES && i % 2 == 0) 2 else startStages[i % startStages.size]
                p.water = 0.42f + rng.nextFloat() * 0.54f
                p.grow = rng.nextFloat() * 0.7f
                p.yJit = rng.nextInt(-1, 3).toFloat()
            }
        }
        if (firstInit) {
            graceUntilMs = nowMs + 8000L
        }
    }

    fun advance(dt: Float, nowMs: Long) {
        val waterLife = 150f
        val growTime = 95f
        val soak = nowMs < graceUntilMs
        for (p in plants) {
            if (!soak && p.water > 0f) {
                p.water = max(0f, p.water - dt / waterLife)
            }
            if (p.fert > 0f) {
                p.fert = max(0f, p.fert - dt)
            }
            if (p.water > 0.30f && p.stage < 2) {
                val rateMul = if (p.fert > 0f) 3.0f else 1.0f
                p.grow += (dt * rateMul) / growTime
                if (p.grow >= 1.0f) {
                    p.grow = 0f
                    p.stage += 1
                    p.pop = 1.0f
                }
            }
            if (p.pop > 0f) p.pop = max(0f, p.pop - dt / 0.4f)
            if (p.wet > 0f) p.wet = max(0f, p.wet - dt / 2.4f)
        }
    }

    fun thirstiestPlant(): Int {
        var best = -1
        var low = 0.65f
        for (i in plants.indices) {
            if (plants[i].water < low) {
                low = plants[i].water
                best = i
            }
        }
        return best
    }

    fun ripeFruitPlant(nowMs: Long): Int {
        val cands = ArrayList<Int>()
        for (i in plants.indices) {
            val p = plants[i]
            val cooldown = if (p.fert > 0f) 9000L else 18000L
            if (p.stage == 2 && p.sp in CatActions.FRUIT_SPECIES && p.water >= 0.15f && (nowMs - p.harvestedAtMs) > cooldown) {
                cands.add(i)
            }
        }
        return if (cands.isEmpty()) -1 else cands[rng.nextInt(cands.size)]
    }

    fun fertilizablePlant(): Int {
        val primary = plants.indices.filter {
            val p = plants[it]
            p.fert <= 1f && p.water >= 0.25f && (p.stage < 2 || p.sp in CatActions.FRUIT_SPECIES)
        }
        val pool = primary.ifEmpty {
            plants.indices.filter { plants[it].fert <= 1f && plants[it].water >= 0.25f }
        }
        return if (pool.isEmpty()) -1 else pool[rng.nextInt(pool.size)]
    }

    fun plantWorldX(idx: Int, fallback: Float): Float {
        if (idx !in plants.indices) return fallback
        return leftPadPx + plants[idx].u * bandWidthPx
    }

    fun fishWorldX(idx: Int, fallback: Float): Float {
        if (idx !in fishes.indices) return fallback
        return leftPadPx + fishes[idx].u * bandWidthPx
    }

    fun catchableFish(): Int {
        val cands = fishes.indices.filter { fishes[it].caught <= 0f && fishes[it].scared <= 0.2f }
            .ifEmpty { fishes.indices.filter { fishes[it].caught <= 0f } }
        return if (cands.isEmpty()) -1 else cands[rng.nextInt(cands.size)]
    }

    fun ensurePondFish(widthDp: Int) {
        val targetN = (widthDp / 120 + 3).coerceIn(4, 9)
        val effDip = max(320f, widthDp.toFloat())
        while (fishes.size < targetN) {
            val d = if (rng.nextBoolean()) 1 else -1
            val dep = 0.24f + rng.nextFloat() * 0.54f
            val spd = 0.020f + rng.nextFloat() * 0.024f
            val baseDpS = 8.5f + ((spd - 0.020f) / 0.024f).coerceIn(0f, 1f) * 5.0f
            fishes.add(
                PondFish(
                    u = 0.09f + rng.nextFloat() * 0.82f,
                    depth = dep,
                    dir = d,
                    speed = spd,
                    kind = rng.nextInt(4),
                    phase = rng.nextFloat() * (2f * PI.toFloat()),
                    face = d.toFloat(),
                    vx = (d * baseDpS) / effDip,
                    targetDepth = dep,
                    tailPhase = rng.nextFloat() * (2f * PI.toFloat())
                )
            )
        }
        while (fishes.size > targetN) fishes.removeAt(fishes.lastIndex)
    }

    fun advancePond(
        dt: Float,
        W: Int,
        H: Int,
        density: Float,
        lawn: Float,
        job: Int,
        catFrame: Int,
        catLx: Float?,
        catMoving: Boolean
    ) {
        val stepDt = dt.coerceIn(0.001f, 0.045f)
        val bottomInset = max(2f, 2f * density)
        val pondH = max(18f * density, (24f + 10f * lawn) * density)
        val waterTop = H - bottomInset - pondH
        val effBand = max(320f * density, bandWidthPx)

        pondWakeStrength *= exp(-stepDt * 2.2f)

        for (f in fishes) {
            if (f.caught > 0f) {
                f.caught = max(0f, f.caught - stepDt)
                if (f.caught <= 0f) {
                    f.u = if (rng.nextBoolean()) 0.07f else 0.93f
                    f.dir = if (f.u < 0.5f) 1 else -1
                    f.face = f.dir.toFloat()
                    f.vx = (f.dir * 10f * density) / effBand
                    f.depth = 0.26f + rng.nextFloat() * 0.52f
                    f.targetDepth = f.depth
                }
                continue
            }
            if (f.scared > 0f) {
                f.scared = max(0f, f.scared - stepDt)
                f.pauseT = 0f
            } else if (f.pauseT > 0f) {
                f.pauseT = max(0f, f.pauseT - stepDt)
            } else if (rng.nextFloat() < stepDt * 0.42f) {
                if (rng.nextFloat() < 0.35f) f.pauseT = 0.65f + rng.nextFloat() * 0.80f
                if (rng.nextFloat() < 0.45f) f.targetDepth = 0.22f + rng.nextFloat() * 0.58f
            }

            // Width-independent serene dp/s koi velocity + gentle kick-and-glide + strict speed cap
            val baseDpS = 8.5f + ((f.speed - 0.020f) / 0.024f).coerceIn(0f, 1f) * 5.0f
            val spdMul = if (f.scared > 0f) 1.32f else 1.0f
            val glide = if (f.scared > 0f) 1f else (0.62f + 0.38f * max(0f, sin(f.phase + swayTime * 2.0f)))
            val targetUVx = if (f.pauseT > 0f) 0f else ((f.dir * baseDpS * density * spdMul * glide) / effBand)
            val ease = min(1f, stepDt * if (f.scared > 0f) 5.0f else 3.4f)
            f.vx += (targetUVx - f.vx) * ease
            val maxUVx = (17.5f * density) / effBand
            f.vx = f.vx.coerceIn(-maxUVx, maxUVx)

            val turnRate = if (f.scared > 0f) 5.2f else 3.0f
            f.face = (f.face + (f.dir.toFloat() - f.face) * min(1f, stepDt * turnRate)).coerceIn(-1f, 1f)
            f.u += f.vx * stepDt
            f.depth = (f.depth + (f.targetDepth - f.depth) * min(1f, stepDt * 1.3f) + sin(f.phase + swayTime * 1.7f) * 0.020f * stepDt).coerceIn(0.20f, 0.84f)

            if (f.u <= 0.09f && f.dir < 0) {
                f.dir = 1
                f.targetDepth = 0.25f + rng.nextFloat() * 0.53f
            } else if (f.u >= 0.91f && f.dir > 0) {
                f.dir = -1
                f.targetDepth = 0.25f + rng.nextFloat() * 0.53f
            }
            if (f.u < 0.045f) {
                f.u = 0.045f
                f.vx = abs(f.vx) * 0.5f
                f.dir = 1
            } else if (f.u > 0.955f) {
                f.u = 0.955f
                f.vx = -abs(f.vx) * 0.5f
                f.dir = -1
            }
            val activeBand = if (bandWidthPx > 0f) max(40f * density, bandWidthPx) else effBand
            val pxVxDp = abs(f.vx) * activeBand / max(0.5f, density)
            f.tailPhase += stepDt * (3.6f + pxVxDp * 0.14f + if (f.scared > 0f) 1.8f else 0f)
        }

        if (catLx != null && catLx > 0f && catLx < W) {
            val prevX = pondPrevCatLx
            val stepD = if (prevX != null) abs(catLx - prevX) else 0f
            pondPrevCatLx = catLx

            if (job == 12 && (catFrame == 1 || catFrame == 3)) {
                pondWakeX = catLx
                pondWakeStrength = 1f
                if (rng.nextFloat() < stepDt * 14f) {
                    val rx = (catLx + (rng.nextFloat() - 0.5f) * 26f * density).coerceIn(6f, max(7f, W - 6f))
                    val ry = waterTop + (3f + rng.nextFloat() * 7f) * density
                    ripples.add(PondRipple(rx, ry, 2.5f * density, (16f + rng.nextFloat() * 10f) * density, 0.85f, 0.85f))
                    spawnSplash(rx, waterTop + 2f * density, density, 3)
                }
            } else if (job == 10 && catFrame == 1) {
                pondWakeX = catLx
                pondWakeStrength = 1f
                if (rng.nextFloat() < stepDt * 10f) {
                    val rx = (catLx + (rng.nextFloat() - 0.5f) * 24f * density).coerceIn(6f, max(7f, W - 6f))
                    val ry = waterTop + (3f + rng.nextFloat() * 6f) * density
                    ripples.add(PondRipple(rx, ry, 2f * density, (14f + rng.nextFloat() * 8f) * density, 0.78f, 0.78f))
                    spawnSplash(rx, waterTop + 2f * density, density, 2)
                }
            } else if (catMoving || stepD > 0.4f * density) {
                pondWakeX = catLx
                pondWakeStrength = max(pondWakeStrength, (0.35f + stepD / max(1f, 8f * density)).coerceIn(0f, 1f))
                pondStepAcc += max(stepD, if (catMoving) 18f * density * stepDt else 0f)
                if (pondStepAcc >= 13f * density) {
                    pondStepAcc = 0f
                    val rx = (catLx + (rng.nextFloat() - 0.5f) * 10f * density).coerceIn(6f, max(7f, W - 6f))
                    val ry = waterTop + (3.5f + rng.nextFloat() * 4.5f) * density
                    ripples.add(PondRipple(rx, ry, 2.2f * density, (17f + rng.nextFloat() * 7f) * density, 0.90f, 0.90f))
                    spawnSplash(rx, waterTop + 2f * density, density, 2)
                }
            }
        } else {
            pondPrevCatLx = null
        }

        if (pondSplashX >= 0f) {
            val sx = pondSplashX.coerceIn(4f, max(5f, W - 4f))
            pondWakeX = sx
            pondWakeStrength = 1f
            spawnSplash(sx, waterTop + 2f * density, density, 10)
            ripples.add(PondRipple(sx, waterTop + 5f * density, 3f * density, 26f * density, 0.92f, 0.92f))
            pondSplashX = -1f
        }

        if (fishes.isNotEmpty() && rng.nextFloat() < stepDt * 1.8f) {
            val rf = fishes[rng.nextInt(fishes.size)]
            if (rf.caught <= 0f) {
                val fx = leftPadPx + rf.u * bandWidthPx
                val fy = waterTop + rf.depth * max(4f, pondH - 4f * density)
                ripples.add(PondRipple(fx, fy, 1.5f * density, 11f * density, 0.72f, 0.72f))
            }
        }

        val rIter = ripples.iterator()
        while (rIter.hasNext()) {
            val rp = rIter.next()
            rp.life -= stepDt
            if (rp.life <= 0f) {
                rIter.remove()
            } else {
                val t = 1f - rp.life / max(0.01f, rp.maxLife)
                rp.r = rp.maxR * (0.2f + 0.8f * t)
            }
        }
        while (ripples.size > 32) ripples.removeAt(0)
    }

    fun rebuildGrassGeometry(W: Int, H: Int, density: Float, lawn: Float, snow: Boolean) {
        val key = "$W|$H|${(lawn * 20).toInt()}|$snow"
        if (key == cachedGrassKey && moundTopY.size == W && W > 0) return
        cachedGrassKey = key
        stripWidthPx = W
        stripHeightPx = H

        if (W <= 0 || H <= 0) return
        val baseH = ((5f + 5.5f * lawn) * density).coerceAtLeast(3f)
        moundTopY = FloatArray(W)
        val topHgt = FloatArray(W) { baseH }
        var seed = 0x9E3779B9L
        val nm = max(8, W / max(10, (22 * density).toInt()))
        repeat(nm) {
            seed = (seed * 1664525L + 1013904223L) and 0xFFFFFFFFL
            val c = (seed % W).toFloat()
            seed = (seed * 1664525L + 1013904223L) and 0xFFFFFFFFL
            val hw = (12f + (seed % 26)) * density
            seed = (seed * 1664525L + 1013904223L) and 0xFFFFFFFFL
            val th = (3.5f + (seed % 70) / 10f * (0.4f + 0.8f * lawn)) * density
            val x0 = max(0, (c - hw).toInt())
            val x1 = min(W - 1, (c + hw).toInt())
            for (x in x0..x1) {
                val d = abs(x - c) / max(1f, hw)
                if (d < 1f) {
                    val v = 1f - d
                    topHgt[x] += th * v * v
                }
            }
        }
        for (x in 0 until W) {
            moundTopY[x] = (H - topHgt[x]).coerceIn(1f, (H - 1).toFloat())
        }

        tufts.clear()
        val spacing = max(2.8f, (4.3f - 1.4f * lawn) * density)
        val nb = (W / spacing).toInt() + 1
        for (i in 0 until nb) {
            val s = (((i.toLong() * 3266489917L + 0x5A5AL) xor ((i.toLong() * 3266489917L) shr 15)) and 0xFFFFFFFFL)
            if (((s shr 8) and 7L) == 0L) continue
            val bx = i * spacing + (((s and 0xFFL) / 255f) - 0.5f) * spacing * 0.6f
            if (bx < 3f || bx >= W - 3f) continue
            val ix = bx.toInt().coerceIn(0, W - 1)
            val edgeFade = min(bx / (22f * density), (W - bx) / (22f * density)).coerceIn(0f, 1f)
            if (edgeFade < 0.12f) continue
            val rh = ((s shr 16) and 0xFFL) / 255f
            val bh = (8f + 20f * lawn) * density * (0.45f + 0.90f * rh)
            val lean = ((((s shr 24) and 0xFFL) / 255f) - 0.5f) * (3.2f + 4.4f * lawn) * density
            val col = when {
                snow && ((s shr 4) and 3L) == 0L -> 0xFFF2F7FC.toInt()
                ((s shr 12) and 3L) == 0L -> 0xFF68A24A.toInt()
                else -> 0xFF84BE5C.toInt()
            }
            tufts.add(GrassTuft(bx, moundTopY[ix] + 1.5f * density, bh, lean, col, edgeFade, i.toFloat()))
        }
    }

    fun updateGrassRipples(dt: Float, W: Int, density: Float, catLx: Float?, catMoving: Boolean) {
        val nBins = max(16, (W + 2) / 3)
        if (rippleDisp.size != nBins) {
            rippleDisp = FloatArray(nBins)
            rippleVel = FloatArray(nBins)
            crushTrail = FloatArray(nBins)
            crushDir = FloatArray(nBins)
            prevCatLx = catLx
        }
        val trailRec = exp(-dt / 1.9f)
        val dirRec = exp(-dt / 2.2f)
        for (i in 0 until nBins) {
            crushTrail[i] *= trailRec
            crushDir[i] *= dirRec
        }
        if (catLx != null && W > 0) {
            val prev = prevCatLx
            val vx = if (prev != null && dt > 1e-4f) (catLx - prev) / dt else 0f
            val speed = abs(vx)
            val rad = (if (catMoving) 26f else 19f) * density
            val str = if (catMoving) 1.0f else 0.72f
            val b0 = max(0, ((catLx - rad) / 3f).toInt())
            val b1 = min(nBins - 1, ((catLx + rad) / 3f).toInt())
            for (b in b0..b1) {
                val dist = abs(b * 3f - catLx)
                val u = 1f - dist / rad
                if (u > 0f) {
                    val push = str * u * u
                    if (push > crushTrail[b]) crushTrail[b] = push
                    val sign = if (abs(vx) > 2f) (if (vx > 0f) 1f else -1f) else (if (b * 3f >= catLx) 1f else -1f)
                    crushDir[b] = (crushDir[b] * 0.45f + sign * u * 0.55f).coerceIn(-1f, 1f)
                    if (speed > 20f) {
                        rippleVel[b] += min(80f, speed * 0.2f) * u * density * dt
                    }
                }
            }
            prevCatLx = catLx
        } else {
            prevCatLx = null
        }

        val kSpring = 82f
        val kSpread = 160f
        val damp = exp(-6.8f * dt)
        val prevD = rippleDisp.copyOf()
        for (i in 0 until nBins) {
            val left = if (i > 0) prevD[i - 1] else prevD[i]
            val right = if (i < nBins - 1) prevD[i + 1] else prevD[i]
            val lap = left + right - 2f * prevD[i]
            rippleVel[i] = (rippleVel[i] + (-kSpring * prevD[i] + kSpread * lap) * dt) * damp
            rippleDisp[i] = (prevD[i] + rippleVel[i] * dt).coerceIn(-22f * density, 22f * density)
        }
    }

    fun updateEffects(
        dt: Float,
        H: Int,
        density: Float,
        job: Int,
        jobPlant: Int,
        catFrame: Int,
        catLx: Float,
        spoutDx: Float,
        spoutUp: Float,
        plantHeights: (Int) -> Int,
        snowEnabled: Boolean,
        W: Int,
        weather: WeatherKind = if (snowEnabled) WeatherKind.SNOW else WeatherKind.SUNNY,
        timePhase: TimePhase = TimePhase.NOON,
        pondMode: Boolean = false,
        lawn: Float = 0.85f
    ) {
        swayTime += dt
        treeTime += dt
        weatherTime += dt
        val bottomInset = max(2f, 2f * density)
        val floorY = H - bottomInset
        val effectiveRain = weather == WeatherKind.RAIN
        if (effectiveRain && !pondMode) {
            for (p in plants) p.water = min(1f, p.water + 0.016f * dt)
        }

        // 1) Pouring droplets (job 2) or fertilizer granules (job 8)
        if (job == 2 && jobPlant in plants.indices && catFrame in 2..4) {
            bitAcc += dt
            val px = leftPadPx + plants[jobPlant].u * bandWidthPx
            val sx = catLx + spoutDx
            while (bitAcc >= 0.022f) {
                bitAcc -= 0.022f
                val by = max(4f, H - spoutUp)
                val fall = floorY - by
                if (fall > 4f) {
                    val tf = (-90f + sqrt(8100f + 1800f * fall * density)) / (900f * density)
                    val vx = ((px - sx) / max(0.05f, tf)) + (rng.nextFloat() - 0.5f) * 14f * density
                    particles.add(GardenParticle(sx, by, vx, 90f * density, 3f, 3f, floorY, 0))
                }
            }
        } else {
            bitAcc = 0f
        }

        if (job == 8 && jobPlant in plants.indices && catFrame in 1..4) {
            fertAcc += dt
            val px = leftPadPx + plants[jobPlant].u * bandWidthPx
            val sx = catLx + spoutDx
            while (fertAcc >= 0.030f) {
                fertAcc -= 0.030f
                val by = max(4f, H - spoutUp)
                val fall = floorY - by
                if (fall > 4f) {
                    val tf = (-70f + sqrt(4900f + 1400f * fall * density)) / (700f * density)
                    val vx = ((px - sx) / max(0.05f, tf)) + (rng.nextFloat() - 0.5f) * 20f * density
                    particles.add(GardenParticle(sx, by, vx, 70f * density, 3f, 3f, floorY, 2))
                }
            }
        } else {
            fertAcc = 0f
        }

        if (splashPlantIdx in plants.indices) {
            val p = plants[splashPlantIdx]
            val topY = floorY - plantHeights(splashPlantIdx)
            spawnSplash(leftPadPx + p.u * bandWidthPx, topY, density, 6)
            splashPlantIdx = -1
        }
        if (fertBurstPlantIdx in plants.indices) {
            val p = plants[fertBurstPlantIdx]
            val midY = floorY - plantHeights(fertBurstPlantIdx) * 0.45f
            spawnFertSparkles(leftPadPx + p.u * bandWidthPx, midY, density, 9)
            fertBurstPlantIdx = -1
        }
        for (i in plants.indices) {
            val p = plants[i]
            if (p.fert > 0f && rng.nextFloat() < dt * 3.0f) {
                spawnFertSparkles(leftPadPx + p.u * bandWidthPx, floorY - plantHeights(i) * 0.55f, density, 1)
            }
        }

        val pIter = particles.iterator()
        while (pIter.hasNext()) {
            val b = pIter.next()
            when (b.kind) {
                0 -> {
                    b.vy += 900f * density * dt
                    b.x += b.vx * dt
                    b.y += b.vy * dt
                    if (b.y >= b.targetY) {
                        pIter.remove()
                        continue
                    }
                }
                2 -> {
                    b.vy += 700f * density * dt
                    b.x += b.vx * dt
                    b.y += b.vy * dt
                    if (b.y >= b.targetY) {
                        pIter.remove()
                        continue
                    }
                }
                3 -> {
                    b.vx *= max(0f, 1f - 1.5f * dt)
                    b.vy -= 14f * density * dt
                    b.x += b.vx * dt
                    b.y += b.vy * dt
                    b.life -= dt
                    if (b.life <= 0f) pIter.remove()
                }
                else -> {
                    b.vy += 420f * density * dt
                    b.x += b.vx * dt
                    b.y += b.vy * dt
                    b.life -= dt
                    if (b.life <= 0f) pIter.remove()
                }
            }
        }
        while (particles.size > 180) particles.removeAt(0)

        // 2) Harvested fruit & wheat grain drops
        if (job == 6 && jobPlant in plants.indices && catFrame in 1..4) {
            harvestAcc += dt
            while (harvestAcc >= 0.16f) {
                harvestAcc -= 0.16f
                spawnHarvestDrops(jobPlant, floorY, plantHeights(jobPlant).toFloat(), density, 2)
            }
        } else {
            harvestAcc = 0f
        }
        if (harvestBurstPlantIdx in plants.indices) {
            val bonusN = if (plants[harvestBurstPlantIdx].fert > 0f) 8 else 6
            spawnHarvestDrops(harvestBurstPlantIdx, floorY, plantHeights(harvestBurstPlantIdx).toFloat(), density, bonusN)
            harvestBurstPlantIdx = -1
        }
        val dIter = harvestDrops.iterator()
        while (dIter.hasNext()) {
            val d = dIter.next()
            d.vy += 320f * density * dt
            d.x += d.vx * dt
            d.y += d.vy * dt
            if (d.y >= d.floorY) {
                d.y = d.floorY
                if (d.bounces < 2 && abs(d.vy) > 25f * density) {
                    d.vy = -abs(d.vy) * 0.42f
                    d.vx *= 0.65f
                    d.bounces++
                } else {
                    d.vy = 0f
                    d.vx *= 0.85f
                }
            }
            d.life -= dt
            if (d.life <= 0f) dIter.remove()
        }

        // 3) Snowflakes, Raindrops & Night Fireflies
        val showSnow = (weather == WeatherKind.SNOW)
        if (!showSnow || W <= 0) {
            flakes.clear()
        } else {
            snowTime += dt
            val targetN = (W / (26f * density)).toInt().coerceIn(12, 40)
            while (flakes.size < targetN) {
                flakes.add(
                    SnowFlake(
                        x = 6f * density + rng.nextFloat() * max(12f * density, W - 12f * density),
                        y = rng.nextFloat() * max(8f, H - 8f),
                        vy = (16f + rng.nextFloat() * 16f) * density,
                        vxAmp = (6f + rng.nextFloat() * 8f) * density,
                        phase = rng.nextFloat() * (2f * PI.toFloat()),
                        radius = (if (rng.nextBoolean()) 2f else 3f) * density
                    )
                )
            }
            if (flakes.size > targetN) {
                while (flakes.size > targetN) flakes.removeAt(flakes.lastIndex)
            }
            for (f in flakes) {
                if (f.settled > 0f) {
                    f.settled -= dt
                    if (f.settled <= 0f) {
                        f.y = -3f * density
                        f.x = 6f * density + rng.nextFloat() * max(12f * density, W - 12f * density)
                    }
                } else {
                    f.y += f.vy * dt
                    f.x += sin(snowTime * 1.4f + f.phase) * f.vxAmp * dt
                    if (f.x < 2f) f.x += W - 4f
                    if (f.x >= W - 2f) f.x -= W - 4f
                    if (f.y >= floorY - 3f * density) {
                        f.y = floorY - 3f * density
                        f.settled = 0.5f + rng.nextFloat() * 0.8f
                    }
                }
            }
        }

        // 4) Slanted Raindrops + Pond Ripples / Splashes
        if (!effectiveRain || W <= 0) {
            rainDrops.clear()
        } else {
            val targetR = (W / (18f * density)).toInt().coerceIn(16, 60)
            val pondH = max(18f * density, (24f + 10f * lawn) * density)
            val waterTop = max(6f, floorY - pondH + 6f * density)
            while (rainDrops.size < targetR) {
                val sy = if (pondMode) waterTop + rng.nextFloat() * max(4f, floorY - waterTop) else floorY
                rainDrops.add(
                    RainDrop(
                        x = 4f * density + rng.nextFloat() * max(12f * density, W - 8f * density),
                        y = -24f * density + rng.nextFloat() * max(12f, floorY + 20f * density),
                        vx = -36f * density,
                        vy = (220f + rng.nextFloat() * 90f) * density,
                        length = (7f + rng.nextFloat() * 5f) * density,
                        splashY = sy
                    )
                )
            }
            if (rainDrops.size > targetR) {
                while (rainDrops.size > targetR) rainDrops.removeAt(rainDrops.lastIndex)
            }
            for (d in rainDrops) {
                d.x += d.vx * dt
                d.y += d.vy * dt
                if (d.y >= d.splashY || d.x < 0f || d.x > W) {
                    if (d.y >= d.splashY && d.x in 8f * density..(W - 8f * density)) {
                        if (pondMode && ripples.size < 20 && rng.nextFloat() < 0.28f) {
                            val maxR = (6f + rng.nextFloat() * 5f) * density
                            ripples.add(PondRipple(d.x, d.splashY, 1.8f * density, maxR, 0.45f, 0.45f))
                        }
                        if (particles.size < 90 && rng.nextFloat() < 0.20f) {
                            spawnSplash(d.x, d.splashY - 1.5f * density, density, 1)
                        }
                    }
                    d.x = 6f * density + rng.nextFloat() * max(12f * density, W + 12f * density)
                    d.y = -(4f + rng.nextFloat() * 22f) * density
                    d.splashY = if (pondMode) waterTop + rng.nextFloat() * max(4f, floorY - waterTop) else floorY
                }
            }
        }

        // 5) Night Fireflies
        if (timePhase != TimePhase.NIGHT || W <= 0) {
            fireflies.clear()
        } else {
            val targetF = (W / (90f * density)).toInt().coerceIn(4, 14)
            while (fireflies.size < targetF) {
                fireflies.add(
                    Firefly(
                        x = 12f * density + rng.nextFloat() * max(16f * density, W - 24f * density),
                        y = H * 0.25f + rng.nextFloat() * max(8f, H * 0.65f),
                        vx = (rng.nextFloat() - 0.5f) * 20f * density,
                        vy = (rng.nextFloat() - 0.5f) * 12f * density,
                        phase = rng.nextFloat() * (2f * PI.toFloat()),
                        radius = (1.6f + rng.nextFloat() * 0.8f) * density
                    )
                )
            }
            if (fireflies.size > targetF) {
                while (fireflies.size > targetF) fireflies.removeAt(fireflies.lastIndex)
            }
            for (ff in fireflies) {
                ff.x += (ff.vx + sin(weatherTime * 1.4f + ff.phase) * 5f * density) * dt
                ff.y += (ff.vy + cos(weatherTime * 1.9f + ff.phase * 1.3f) * 4f * density) * dt
                if (ff.x < 10f * density) { ff.x = 10f * density; ff.vx = abs(ff.vx) }
                if (ff.x > W - 10f * density) { ff.x = W - 10f * density; ff.vx = -abs(ff.vx) }
                if (ff.y < H * 0.20f) { ff.y = H * 0.20f; ff.vy = abs(ff.vy) }
                if (ff.y > H - 8f * density) { ff.y = H - 8f * density; ff.vy = -abs(ff.vy) }
            }
        }
    }

    private fun spawnSplash(x: Float, y: Float, density: Float, n: Int) {
        repeat(n) {
            val life = 0.34f + rng.nextFloat() * 0.14f
            particles.add(
                GardenParticle(
                    x = x + (rng.nextFloat() - 0.5f) * 6f * density,
                    y = y - rng.nextFloat() * 4f * density,
                    vx = (rng.nextFloat() - 0.5f) * 70f * density,
                    vy = -(35f + rng.nextFloat() * 55f) * density,
                    life = life,
                    maxLife = life,
                    targetY = y,
                    kind = 1
                )
            )
        }
    }

    private fun spawnFertSparkles(x: Float, y: Float, density: Float, n: Int) {
        repeat(n) {
            val life = 0.55f + rng.nextFloat() * 0.35f
            particles.add(
                GardenParticle(
                    x = x + (rng.nextFloat() - 0.5f) * 20f * density,
                    y = y - rng.nextFloat() * 14f * density,
                    vx = (rng.nextFloat() - 0.5f) * 28f * density,
                    vy = -(18f + rng.nextFloat() * 26f) * density,
                    life = life,
                    maxLife = life,
                    targetY = y,
                    kind = 3
                )
            )
        }
    }

    private fun spawnHarvestDrops(idx: Int, floorY: Float, ph: Float, density: Float, n: Int) {
        if (idx !in plants.indices) return
        val p = plants[idx]
        val cx = leftPadPx + p.u * bandWidthPx
        val topY = floorY - ph * 0.72f
        val cols = FRUIT_COLORS[p.sp] ?: intArrayOf(0xFFE03A38.toInt())
        val isGrain = p.sp == 8
        repeat(n) {
            val life = 1.45f + rng.nextFloat() * 0.45f
            harvestDrops.add(
                HarvestDrop(
                    x = cx + (rng.nextFloat() - 0.5f) * 20f * density,
                    y = topY + (rng.nextFloat() - 0.5f) * 12f * density,
                    vx = (rng.nextFloat() - 0.5f) * 68f * density,
                    vy = -(35f + rng.nextFloat() * 48f) * density,
                    radius = (if (isGrain) 2.5f else 3.2f) * density,
                    colorRgb = cols[rng.nextInt(cols.size)],
                    life = life,
                    maxLife = life,
                    floorY = floorY,
                    bounces = 0,
                    isGrain = isGrain
                )
            )
        }
    }
}
