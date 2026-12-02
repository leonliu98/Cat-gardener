package com.catgardener.app.engine

import com.catgardener.app.model.CatActions
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.random.Random

data class HeartPop(
    var x: Float,
    var y: Float,
    var vx: Float,
    var vy: Float,
    var life: Float,
    val maxLife: Float
)

/**
 * Pure Kotlin state machine for cat movement, idle feline habits, gardener AI
 * (water / fertilize / harvest / tend), drag/gravity/wall climb-back, and swap hissing duel.
 */
class CatSimulation(
    val garden: GardenSimulation,
    private val rng: Random = Random.Default
) {
    var x = 160f
    var y = 0f // cat feet baseline Y in scene coords (or screen Y)
    var vx = 0f
    var vy = 0f
    var dir = 1 // 1 right, -1 left
    var state = "idle"
    var frame = 0
    private var frameAccMs = 0f

    var sillY = 500f
    var edgeX0 = 32f
    var edgeX1 = 360f
    var floorY = 600f
    var screenW = 400f

    // Drag & gravity / wall climb
    var dragging = false
    var falling = false
    var climbingBack = false
    private var climbLeftEdge = true
    private var dragHoldMs = 0f

    // Petting / sleep / habits
    var pettingUntilMs = 0L
    var petVariant = "pet1"
    var sleepyUntilMs = 0L
    var restUntilMs = 0L
    var kneadUntilMs = 0L
    var rushUntilMs = 0L
    var nextIdleActMs = 3000L
    val hearts = ArrayList<HeartPop>()

    // Gardener AI job:
    // 0=none, 1->2=water, 3->4=tend, 5->6=harvest, 7->8=fertilize
    var job = 0
    var jobPlant = -1
    var jobEndMs = 0L
    var nextJobMs = 2500L

    // Swap duel partner state
    var swapActive = false
    var swapState = "crawl"
    var swapFrame = 0
    private var swapFrameAccMs = 0f
    var swapX = 0f
    var swapDir = -1
    var swapBubble: String? = null
    var catBubble: String? = null
    private var swapStartMs = 0L
    private var swapStage = 0
    private var swapCallback: (() -> Unit)? = null

    fun resetScene(sillYPos: Float, x0: Float, x1: Float, screenFloorY: Float, totalW: Float, nowMs: Long) {
        sillY = sillYPos
        edgeX0 = x0
        edgeX1 = max(x0 + 40f, x1)
        floorY = screenFloorY
        screenW = totalW
        if (!dragging && !falling && !climbingBack) {
            x = x.coerceIn(edgeX0, edgeX1)
            y = sillY
        }
        nextIdleActMs = min(nextIdleActMs, nowMs + 5000L)
    }

    fun isFlipNeeded(): Boolean {
        if (state == "wall") return !climbLeftEdge
        return state in CatActions.FLIPPABLE && dir < 0
    }

    fun enterState(newState: String) {
        if (state == newState && frame == 0) return
        state = newState
        frame = 0
        frameAccMs = 0f
    }

    fun onPetTap(nowMs: Long, density: Float) {
        if (dragging || falling || climbingBack) return
        job = 0
        jobPlant = -1
        petVariant = if (rng.nextBoolean()) "pet1" else "pet2"
        pettingUntilMs = nowMs + 1400L
        rushUntilMs = nowMs + 10000L
        nextJobMs = min(nextJobMs, nowMs + 900L)
        enterState(petVariant)
        repeat(4) {
            val life = 0.85f + rng.nextFloat() * 0.4f
            hearts.add(
                HeartPop(
                    x = x + (rng.nextFloat() - 0.5f) * 28f * density,
                    y = y - 42f * density,
                    vx = (rng.nextFloat() - 0.5f) * 24f * density,
                    vy = -(32f + rng.nextFloat() * 24f) * density,
                    life = life,
                    maxLife = life
                )
            )
        }
    }

    fun onDragStart() {
        dragging = true
        falling = false
        climbingBack = false
        job = 0
        jobPlant = -1
        pettingUntilMs = 0L
        dragHoldMs = 0f
        vx = 0f
        vy = 0f
        enterState("dangle")
    }

    fun onDragMove(dx: Float, dy: Float) {
        if (!dragging) return
        x = (x + dx).coerceIn(16f, max(32f, screenW - 16f))
        y = (y + dy).coerceIn(48f, floorY)
        dragHoldMs += 16f
        if (dragHoldMs > 260f && state != "hold") {
            enterState("hold")
        }
    }

    fun onDragEnd(density: Float, nowMs: Long) {
        if (!dragging) return
        dragging = false
        if (abs(y - sillY) < 28f * density && x in edgeX0..edgeX1) {
            y = sillY
            enterState("land")
            nextJobMs = nowMs + 1200L
        } else {
            falling = true
            vy = 0f
            enterState("fall")
        }
    }

    fun startSwapDuel(nowMs: Long, onCommitBreed: () -> Unit) {
        job = 0
        jobPlant = -1
        dragging = false
        falling = false
        climbingBack = false
        y = sillY
        x = x.coerceIn(edgeX0, edgeX1)

        swapActive = true
        swapStage = 0
        swapStartMs = nowMs
        swapCallback = onCommitBreed
        val fromRight = x < (edgeX0 + edgeX1) * 0.5f
        swapX = if (fromRight) edgeX1 - 8f else edgeX0 + 8f
        swapDir = if (fromRight) -1 else 1
        dir = -swapDir
        swapState = "crawl"
        swapFrame = 0
        swapFrameAccMs = 0f
        swapBubble = null
        catBubble = null
        enterState("idle")
    }

    fun step(dt: Float, nowMs: Long, density: Float, waterStandDx: Float, fertStandDx: Float) {
        // Hearts float up
        val hIt = hearts.iterator()
        while (hIt.hasNext()) {
            val h = hIt.next()
            h.x += h.vx * dt
            h.y += h.vy * dt
            h.life -= dt
            if (h.life <= 0f) hIt.remove()
        }

        advanceAnimation(dt, nowMs)

        if (swapActive) {
            stepSwapDuel(dt, nowMs, density)
            return
        }

        if (dragging) {
            return
        }

        if (falling) {
            vy += 1200f * density * dt
            y += vy * dt
            if (y <= sillY + 6f * density && vy > 0f && y >= sillY - 12f * density && x in edgeX0..edgeX1) {
                y = sillY
                vy = 0f
                falling = false
                enterState("land")
                nextIdleActMs = nowMs + 1800L
                return
            }
            if (y >= floorY) {
                y = floorY
                vy = 0f
                falling = false
                climbingBack = true
                climbLeftEdge = x < screenW * 0.5f
                enterState("wall")
            }
            return
        }

        if (climbingBack) {
            val edgeTargetX = if (climbLeftEdge) max(20f * density, edgeX0) else min(screenW - 20f * density, edgeX1)
            val dx = edgeTargetX - x
            if (abs(dx) > 4f * density && y > sillY + 12f * density) {
                // Walk briskly toward side edge then climb straight up
                enterState("crawl")
                dir = if (dx > 0f) 1 else -1
                x += dir * 92f * density * dt
            } else {
                x = edgeTargetX
                enterState("wall")
                y -= 86f * density * dt
                if (y <= sillY) {
                    y = sillY
                    climbingBack = false
                    dir = if (climbLeftEdge) 1 else -1
                    enterState("ledge")
                    nextIdleActMs = nowMs + 1500L
                }
            }
            return
        }

        y = sillY

        // Petting priority
        if (pettingUntilMs > nowMs) {
            if (state != petVariant) enterState(petVariant)
            return
        } else if (state == "pet1" || state == "pet2") {
            enterState("idle")
        }

        // Gardener AI (watering, harvesting, pouch fertilizing, tending)
        if (garden.plants.isNotEmpty()) {
            if (job == 0 && nowMs >= nextJobMs && state in setOf("idle", "crawl")) {
                val th = garden.thirstiestPlant()
                if (th >= 0) {
                    job = 1
                    jobPlant = th
                } else {
                    val fr = garden.ripeFruitPlant(nowMs)
                    val fe = garden.fertilizablePlant()
                    when {
                        fr >= 0 && rng.nextInt(100) < 34 -> {
                            job = 5
                            jobPlant = fr
                        }
                        fe >= 0 && rng.nextInt(100) < 38 -> {
                            job = 7
                            jobPlant = fe
                        }
                        rng.nextInt(100) < 16 -> {
                            job = 3
                            jobPlant = rng.nextInt(garden.plants.size)
                        }
                    }
                }
            }

            if (job in intArrayOf(1, 3, 5, 7) && jobPlant in garden.plants.indices) {
                val px = garden.plantWorldX(jobPlant, x)
                val goal = when (job) {
                    1 -> px - waterStandDx
                    5 -> px - 24f * density
                    7 -> px - fertStandDx
                    else -> px + 14f * density
                }.coerceIn(edgeX0, edgeX1)
                val d = goal - x
                if (abs(d) > 6f * density) {
                    if (state != "crawl") enterState("crawl")
                    dir = if (d > 0f) 1 else -1
                    x = (x + dir * 56f * density * dt).coerceIn(edgeX0, edgeX1)
                } else {
                    when (job) {
                        1 -> {
                            dir = 1
                            enterState("water")
                            jobEndMs = nowMs + 1480L
                            job = 2
                        }
                        5 -> {
                            dir = if (px >= x) 1 else -1
                            enterState("harvest")
                            jobEndMs = nowMs + 880L
                            job = 6
                        }
                        7 -> {
                            dir = if (px >= x) 1 else -1
                            enterState("fertilize")
                            jobEndMs = nowMs + 1260L
                            job = 8
                        }
                        else -> {
                            enterState("tend")
                            jobEndMs = nowMs + 720L
                            job = 4
                        }
                    }
                }
                return
            } else if (job in intArrayOf(2, 4, 6, 8) && nowMs >= jobEndMs) {
                if (jobPlant in garden.plants.indices) {
                    val p = garden.plants[jobPlant]
                    when (job) {
                        2 -> {
                            p.water = 1f
                            p.pop = 1f
                            p.wet = 1f
                            garden.splashPlantIdx = jobPlant
                        }
                        6 -> {
                            p.harvestedAtMs = nowMs
                            p.pop = 1f
                            p.wet = 0.85f
                            p.stage = 1
                            p.grow = 0f
                            garden.harvestBurstPlantIdx = jobPlant
                        }
                        8 -> {
                            p.fert = 45f
                            p.pop = 1f
                            p.wet = max(p.wet, 0.7f)
                            garden.fertBurstPlantIdx = jobPlant
                        }
                    }
                }
                val wasHarvest = (job == 6)
                job = 0
                jobPlant = -1
                if (wasHarvest && rng.nextInt(10) < 4) {
                    enterState("knead")
                    kneadUntilMs = nowMs + rng.nextLong(2200, 3600)
                } else {
                    enterState("idle")
                }
                nextJobMs = nowMs + if (nowMs < rushUntilMs) rng.nextLong(700, 1500) else rng.nextLong(2400, 5200)
                nextIdleActMs = nowMs + rng.nextLong(2800, 6200)
                return
            } else if (job in intArrayOf(2, 4, 6, 8)) {
                return
            }
        }

        // Timed sleep / rest / knead loops
        if (state == "sleep" && nowMs < sleepyUntilMs) return
        if (state == "rest" && nowMs < restUntilMs) return
        if (state == "knead" && nowMs < kneadUntilMs) return
        if (state in setOf("sleep", "rest", "knead")) {
            enterState("idle")
            nextIdleActMs = nowMs + rng.nextLong(3500, 7000)
        }

        // Horizontal stroll during crawl
        if (state == "crawl") {
            x += dir * 48f * density * dt
            if (x <= edgeX0) {
                x = edgeX0
                dir = 1
                enterState("idle")
                nextIdleActMs = nowMs + rng.nextLong(2400, 5200)
            } else if (x >= edgeX1) {
                x = edgeX1
                dir = -1
                enterState("idle")
                nextIdleActMs = nowMs + rng.nextLong(2400, 5200)
            }
        }

        // Pick natural feline idle behavior when ready
        if (nowMs >= nextIdleActMs && state in setOf("idle", "crawl")) {
            if (state == "crawl") {
                enterState("idle")
                nextIdleActMs = nowMs + rng.nextLong(2500, 5500)
            } else {
                val roll = rng.nextInt(100)
                when {
                    roll < 26 -> {
                        dir = if (rng.nextBoolean()) 1 else -1
                        enterState("crawl")
                        nextIdleActMs = nowMs + rng.nextLong(2600, 5800)
                    }
                    roll < 38 -> {
                        enterState("loaf")
                        nextIdleActMs = nowMs + rng.nextLong(2600, 4200)
                    }
                    roll < 48 -> {
                        enterState("knead")
                        kneadUntilMs = nowMs + rng.nextLong(2200, 3600)
                    }
                    roll < 56 -> enterState("groom")
                    roll < 64 -> enterState("stretch")
                    roll < 71 -> enterState("play")
                    roll < 77 -> enterState("scratch")
                    roll < 83 -> enterState("birdwatch")
                    roll < 89 -> enterState("roll")
                    roll < 94 -> enterState("yawn")
                    roll < 97 -> {
                        enterState("rest")
                        restUntilMs = nowMs + rng.nextLong(3500, 6000)
                    }
                    else -> {
                        enterState("sleep")
                        sleepyUntilMs = nowMs + rng.nextLong(5000, 8500)
                    }
                }
            }
        }
    }

    private fun advanceAnimation(dt: Float, nowMs: Long) {
        val def = CatActions.DEFS[state] ?: return
        frameAccMs += dt * 1000f
        while (frameAccMs >= def.frameMs) {
            frameAccMs -= def.frameMs
            if (frame < def.frames - 1) {
                frame++
            } else if (def.loop) {
                frame = 0
            } else if (job == 0) {
                enterState("idle")
                nextIdleActMs = nowMs + rng.nextLong(2800, 6200)
                break
            }
        }
    }

    private fun stepSwapDuel(dt: Float, nowMs: Long, density: Float) {
        val sDef = CatActions.DEFS[swapState]
        if (sDef != null) {
            swapFrameAccMs += dt * 1000f
            while (swapFrameAccMs >= sDef.frameMs) {
                swapFrameAccMs -= sDef.frameMs
                swapFrame = if (swapFrame < sDef.frames - 1) swapFrame + 1 else if (sDef.loop) 0 else swapFrame
            }
        }
        val elapsed = nowMs - swapStartMs
        when (swapStage) {
            0 -> { // New challenger strolls close
                val standOff = 68f * density
                val diff = x - swapX
                if (abs(diff) > standOff) {
                    swapDir = if (diff > 0f) 1 else -1
                    swapX += swapDir * 86f * density * dt
                } else {
                    swapStage = 1
                    swapStartMs = nowMs
                    swapState = "hiss"
                    swapFrame = 0
                    swapBubble = "hiss1"
                    catBubble = "shock"
                    enterState("hiss")
                }
            }
            1 -> { // Mutual bristling & hiss bubbles!
                if (elapsed > 1800L) {
                    swapStage = 2
                    swapBubble = "hiss2"
                    catBubble = "hiss1"
                }
            }
            2 -> { // Lunge drive-off
                swapX += swapDir * 115f * density * dt
                x += swapDir * 135f * density * dt
                if (elapsed > 2700L || x <= edgeX0 - 12f || x >= edgeX1 + 12f) {
                    swapCallback?.invoke()
                    swapCallback = null
                    x = swapX.coerceIn(edgeX0, edgeX1)
                    dir = swapDir
                    swapActive = false
                    swapBubble = null
                    catBubble = null
                    enterState("idle")
                    nextJobMs = nowMs + 1400L
                    nextIdleActMs = nowMs + 3000L
                }
            }
        }
    }
}
