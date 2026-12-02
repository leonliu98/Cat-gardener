package com.catgardener.app

import com.catgardener.app.engine.CatSimulation
import com.catgardener.app.engine.GardenSimulation
import com.catgardener.app.model.CatActions
import com.catgardener.app.model.CatBreed
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class CatAndGardenSimulationTest {

    @Test
    fun all29ActionsAnd7BreedsDefined() {
        assertEquals(29, CatActions.DEFS.size)
        assertTrue(CatActions.DEFS.containsKey("fertilize"))
        assertTrue(CatActions.DEFS.containsKey("harvest"))
        assertTrue(CatActions.DEFS.containsKey("hiss"))
        assertEquals(7, CatBreed.entries.size)
        assertTrue("fertilize" in CatActions.FLIPPABLE)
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

        // Pour fertilizer (job 8, frame 2) + burst sparkles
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
        assertTrue(2 in kinds) // fertilizer granules
        assertTrue(3 in kinds) // nutrient sparkles
    }

    @Test
    fun fertilizedFruitTreeDropsBonusFruitsAndHalvesCooldown() {
        val g = GardenSimulation(Random(7))
        g.layoutPlants(900, 1, false, 1000L)
        val tree = g.plants[0]
        tree.sp = 9 // Apple tree
        tree.stage = 2
        tree.water = 1f
        tree.fert = 40f
        tree.harvestedAtMs = 1000L

        // At 13s after harvest (14000ms), fertilized tree (>9s) is ripe!
        assertEquals(0, g.ripeFruitPlant(14000L))
        // If not fertilized, 13s < 18s cooldown
        tree.fert = 0f
        assertEquals(-1, g.ripeFruitPlant(14000L))

        // Fertilized burst spawns 8 harvest drops
        tree.fert = 40f
        g.harvestBurstPlantIdx = 0
        g.updateEffects(0.02f, 96, 1f, 6, 0, 2, 120f, 0f, 0f, { 50 }, false, 900)
        assertTrue(g.harvestDrops.size >= 8)
    }

    @Test
    fun dragDropGravityClimbsBackToSillAndSwapDuelCompletes() {
        val g = GardenSimulation(Random(1))
        g.layoutPlants(900, 1, false, 1000L)
        val sim = CatSimulation(g, Random(1))
        sim.resetScene(sillYPos = 300f, x0 = 40f, x1 = 360f, screenFloorY = 700f, totalW = 400f, nowMs = 1000L)

        // Drag onto floor and release -> fall then wall climb back onto sill
        sim.onDragStart(1100L)
        assertTrue(sim.dragging)
        sim.onDragMove(-120f, 320f)
        sim.onDragEnd(1f, 1200L)
        assertTrue(sim.falling)

        var t = 1200L
        repeat(160) {
            t += 30L
            sim.step(0.03f, t, 1f, 20f, 18f)
        }
        assertFalse(sim.falling)
        assertFalse(sim.climbingBack)
        assertEquals(300f, sim.y, 1f)

        // Swap duel triggers hiss bubbles and cleanly resolves
        var committed = false
        sim.startSwapDuel(t) { committed = true }
        assertTrue(sim.swapActive)
        repeat(150) {
            t += 30L
            sim.step(0.03f, t, 1f, 20f, 18f)
        }
        assertTrue(committed)
        assertFalse(sim.swapActive)
    }
}
