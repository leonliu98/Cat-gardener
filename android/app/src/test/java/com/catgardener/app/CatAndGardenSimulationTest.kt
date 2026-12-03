package com.catgardener.app

import com.catgardener.app.engine.CatSimulation
import com.catgardener.app.engine.GardenSimulation
import com.catgardener.app.model.CatActions
import com.catgardener.app.model.CatBreed
import com.catgardener.app.model.EnvironmentResolver
import com.catgardener.app.model.ScreenEdge
import com.catgardener.app.model.TimeMode
import com.catgardener.app.model.TimePhase
import com.catgardener.app.model.WeatherKind
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class CatAndGardenSimulationTest {

    @Test
    fun all31ActionsAnd4EdgesAnd7BreedsDefined() {
        assertEquals(31, CatActions.DEFS.size)
        assertTrue(CatActions.DEFS.containsKey("fertilize"))
        assertTrue(CatActions.DEFS.containsKey("harvest"))
        assertTrue(CatActions.DEFS.containsKey("hiss"))
        assertTrue(CatActions.DEFS.containsKey("splash"))
        assertTrue(CatActions.DEFS.containsKey("fish"))
        assertEquals(7, CatBreed.entries.size)
        assertEquals(4, ScreenEdge.entries.size)
        assertTrue("fish" in CatActions.FLIPPABLE)
        assertTrue("splash" in CatActions.FLIPPABLE)
    }

    @Test
    fun fertilizeGivesThreeXGrowthAndSparkleParticles() {
        val g = GardenSimulation(Random(42))
        g.layoutPlants(900, 1, false, 1000L)
        assertTrue(g.plants.size >= 4)

        g.plants[0].apply { sp = 0; stage = 0; grow = 0f; water = 1f; fert = 0f }
        g.plants[1].apply { sp = 0; stage = 0; grow = 0f; water = 1f; fert = 45f }

        g.advance(10f, 11000L)
        val ratio = g.plants[1].grow / g.plants[0].grow
        assertEquals(3.0f, ratio, 0.001f)

        g.fertBurstPlantIdx = 1
        g.updateEffects(
            dt = 0.05f,
            H = 96,
            density = 1f,
            job = 8,
            jobPlant = 1,
            catFrame = 2,
            catLx = 120f,
            spoutDx = 20f,
            spoutUp = 20f,
            plantHeights = { 30 },
            snowEnabled = true,
            W = 900
        )
        val kinds = g.particles.map { it.kind }.toSet()
        assertTrue(2 in kinds)
        assertTrue(3 in kinds)
    }

    @Test
    fun fertilizedFruitTreeDropsBonusFruitsAndHalvesCooldown() {
        val g = GardenSimulation(Random(7))
        g.layoutPlants(900, 1, false, 1000L)
        val tree = g.plants[0]
        tree.sp = 9
        tree.stage = 2
        tree.water = 1f
        tree.fert = 40f
        tree.harvestedAtMs = 1000L

        assertEquals(0, g.ripeFruitPlant(14000L))
        tree.fert = 0f
        assertEquals(-1, g.ripeFruitPlant(14000L))

        tree.fert = 40f
        g.harvestBurstPlantIdx = 0
        g.updateEffects(0.02f, 96, 1f, 6, 0, 2, 120f, 0f, 0f, { 50 }, false, 900)
        assertTrue(g.harvestDrops.size >= 8)
    }

    @Test
    fun pondModeSpawnsFishCatchesAndSplashesWater() {
        val g = GardenSimulation(Random(9))
        g.leftPadPx = 16f
        g.bandWidthPx = 800f
        g.ensurePondFish(900)
        assertTrue(g.fishes.size >= 4)

        val sim = CatSimulation(g, Random(9))
        sim.pondMode = true
        sim.resetScene(sillYPos = 300f, x0 = 20f, x1 = 880f, screenFloorY = 700f, totalW = 900f, nowMs = 1000L)
        sim.nextJobMs = 1000L

        var t = 1000L
        var sawFishOrSplash = false
        var sawParticlesOrReaction = false
        repeat(420) {
            t += 30L
            sim.step(0.03f, t, 1f, 20f, 18f)
            g.advancePond(0.03f, 900, 96, 1f, 0.85f, sim.job, sim.frame, sim.x, sim.state == "crawl")
            if (sim.state == "fish" || sim.state == "splash") sawFishOrSplash = true
            if (g.particles.isNotEmpty() || g.fishes.any { it.scared > 0f || it.caught > 0f }) sawParticlesOrReaction = true
        }
        assertTrue(sawFishOrSplash)
        assertTrue(g.ripples.isNotEmpty())
        assertTrue(sawParticlesOrReaction)
        assertTrue(g.fishes.any { it.tailPhase > 0f })
    }

    @Test
    fun pondFishSpeedStaysCalmAcrossNarrowMediumAndWideStrips() {
        for ((wDp, bandW) in listOf(220 to 160f, 520 to 440f, 960 to 880f, 1400 to 1260f)) {
            val g = GardenSimulation(Random(17))
            g.leftPadPx = 16f
            g.bandWidthPx = bandW
            g.ensurePondFish(wDp)
            val dt = 1f / 60f
            var prev = g.fishes.map { it.u }
            var maxDpPerSec = 0f
            repeat(240) {
                g.advancePond(dt, wDp, 96, 1f, 0.75f, 0, 0, null, false)
                for (i in g.fishes.indices) {
                    val spd = kotlin.math.abs(g.fishes[i].u - prev[i]) * bandW / dt
                    if (spd > maxDpPerSec) maxDpPerSec = spd
                }
                prev = g.fishes.map { it.u }
            }
            assertTrue("Fish exceeded calm dp/s cap at width=$wDp: $maxDpPerSec", maxDpPerSec <= 18.0f)
        }
    }

    @Test
    fun dragDropGravityClimbsBackToSillAndSwapDuelCompletes() {
        val g = GardenSimulation(Random(1))
        g.layoutPlants(900, 1, false, 1000L)
        val sim = CatSimulation(g, Random(1))
        sim.resetScene(sillYPos = 300f, x0 = 40f, x1 = 360f, screenFloorY = 700f, totalW = 400f, nowMs = 1000L)

        sim.onDragStart()
        assertTrue(sim.dragging)
        sim.onDragMove(-120f, 320f)
        sim.onDragEnd(1f, 1200L)
        assertTrue(sim.falling)

        var t = 1200L
        repeat(210) {
            t += 30L
            sim.step(0.03f, t, 1f, 20f, 18f)
        }
        assertFalse(sim.falling)
        assertFalse(sim.climbingBack)
        assertEquals(300f, sim.y, 1f)

        var committed = false
        sim.startSwapDuel(t) { committed = true }
        assertTrue(sim.swapActive)
        repeat(240) {
            t += 30L
            sim.step(0.03f, t, 1f, 20f, 18f)
        }
        assertTrue(committed)
        assertFalse(sim.swapActive)
    }

    @Test
    fun timeOfDayAndWeatherResolutionWithRainSimulation() {
        assertEquals(TimePhase.DAWN, EnvironmentResolver.resolveTimePhase(TimeMode.AUTO, 6))
        assertEquals(TimePhase.NOON, EnvironmentResolver.resolveTimePhase(TimeMode.AUTO, 13))
        assertEquals(TimePhase.DUSK, EnvironmentResolver.resolveTimePhase(TimeMode.AUTO, 18))
        assertEquals(TimePhase.NIGHT, EnvironmentResolver.resolveTimePhase(TimeMode.AUTO, 23))
        assertEquals(TimePhase.NIGHT, EnvironmentResolver.resolveTimePhase(TimeMode.NIGHT, 12))

        assertEquals(WeatherKind.SUNNY, EnvironmentResolver.parseWmoWeatherCode(0))
        assertEquals(WeatherKind.RAIN, EnvironmentResolver.parseWmoWeatherCode(63))
        assertEquals(WeatherKind.RAIN, EnvironmentResolver.parseWmoWeatherCode(95))
        assertEquals(WeatherKind.SNOW, EnvironmentResolver.parseWmoWeatherCode(75))
        assertEquals(WeatherKind.RAIN, EnvironmentResolver.parseWttrWeatherCode(296))
        assertEquals(WeatherKind.SNOW, EnvironmentResolver.parseWttrWeatherCode(335))

        val g = GardenSimulation(Random(7))
        g.layoutPlants(900, 1, false, 1000L)
        g.plants[0].water = 0.35f
        g.ensurePondFish(900)
        repeat(40) {
            g.updateEffects(
                dt = 0.04f, H = 96, density = 1f, job = 0, jobPlant = -1, catFrame = 0,
                catLx = 200f, spoutDx = 0f, spoutUp = 0f, plantHeights = { 48 },
                snowEnabled = false, W = 900, weather = WeatherKind.RAIN, timePhase = TimePhase.NIGHT,
                pondMode = false, lawn = 0.85f
            )
        }
        assertTrue(g.rainDrops.isNotEmpty())
        assertTrue(g.fireflies.isNotEmpty())
        assertTrue(g.plants[0].water > 0.35f)
    }
}
