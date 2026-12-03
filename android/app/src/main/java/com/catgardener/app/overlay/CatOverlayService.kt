package com.catgardener.app.overlay

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.Rect
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.WindowManager
import androidx.core.app.NotificationCompat
import com.catgardener.app.MainActivity
import com.catgardener.app.R
import com.catgardener.app.assets.CatSpriteSet
import com.catgardener.app.assets.PlantAndDecorAssets
import com.catgardener.app.data.WeatherRepository
import com.catgardener.app.engine.CatSimulation
import com.catgardener.app.engine.GardenSimulation
import com.catgardener.app.model.AppConfig
import com.catgardener.app.model.CatActions
import com.catgardener.app.model.ConfigStore
import com.catgardener.app.model.EnvironmentResolver
import com.catgardener.app.model.ScreenEdge
import com.catgardener.app.model.WeatherKind
import com.catgardener.app.model.WeatherMode
import com.catgardener.app.render.GardenCanvasRenderer
import java.util.EnumMap
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.roundToInt

class CatOverlayService : Service() {

    companion object {
        const val ACTION_START = "com.catgardener.app.action.START_OVERLAY"
        const val ACTION_STOP = "com.catgardener.app.action.STOP_OVERLAY"
        private const val CHANNEL_ID = "cat_gardener_overlay"
        private const val NOTIF_ID = 1001

        @Volatile
        var isRunning: Boolean = false
            private set

        fun start(context: Context) {
            val intent = Intent(context, CatOverlayService::class.java).apply { action = ACTION_START }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(intent)
            } else {
                context.startService(intent)
            }
        }

        fun stop(context: Context) {
            context.stopService(Intent(context, CatOverlayService::class.java))
        }
    }

    private lateinit var wm: WindowManager
    private lateinit var plantAssets: PlantAndDecorAssets
    private lateinit var activeSprites: CatSpriteSet
    private var swapSprites: CatSpriteSet? = null

    private val edgeGardens = EnumMap<ScreenEdge, GardenSimulation>(ScreenEdge::class.java)
    private lateinit var catSim: CatSimulation
    private var cfg: AppConfig = AppConfig()

    private var density = 2f
    private var catScale = 1f
    private var plantScale = 1f
    private var screenW = 1080
    private var screenH = 2400
    private var gardenH = 220

    private val edgeViews = EnumMap<ScreenEdge, EdgeDecorOverlayView>(ScreenEdge::class.java)
    private val edgeLps = EnumMap<ScreenEdge, WindowManager.LayoutParams>(ScreenEdge::class.java)
    private var catView: CatOverlayView? = null
    private var swapView: SwapOverlayView? = null
    private lateinit var catLp: WindowManager.LayoutParams
    private lateinit var swapLp: WindowManager.LayoutParams

    private val handler = Handler(Looper.getMainLooper())
    private var lastTickNs = 0L
    private var runningLoop = false
    private var touchSlop = 16

    // Tracks screen drag origin when dragging off a rotated edge
    private var screenDragX = 0f
    private var screenDragY = 0f

    private val configListener: (AppConfig) -> Unit = { updated ->
        handler.post { applyConfig(updated) }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        isRunning = true
        wm = getSystemService(WINDOW_SERVICE) as WindowManager
        density = resources.displayMetrics.density
        touchSlop = ViewConfiguration.get(this).scaledTouchSlop

        cfg = ConfigStore.load(this)
        plantAssets = PlantAndDecorAssets(this)
        for (e in ScreenEdge.entries) {
            edgeGardens[e] = GardenSimulation()
        }
        val firstEdge = cfg.enabledEdges.firstOrNull() ?: ScreenEdge.BOTTOM
        catSim = CatSimulation(edgeGardens[firstEdge]!!).apply {
            activeEdge = firstEdge
            pondMode = cfg.pondMode
        }

        measureScreen()
        rebuildScales(rebuildCat = true, rebuildPlants = true)

        val now = SystemClock.uptimeMillis()
        layoutAllEdges(now)

        startAsForeground()
        attachWindows()
        ConfigStore.addListener(configListener)
        if (cfg.weatherMode == WeatherMode.AUTO) {
            WeatherRepository.maybePoll(this)
        }

        lastTickNs = System.nanoTime()
        runningLoop = true
        handler.post(tickRunnable)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP || !Settings.canDrawOverlays(this)) {
            ConfigStore.save(this, ConfigStore.load(this).copy(overlayEnabled = false))
            stopSelf()
            return START_NOT_STICKY
        }
        return START_STICKY
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        measureScreen()
        layoutAllEdges(SystemClock.uptimeMillis())
    }

    override fun onDestroy() {
        runningLoop = false
        handler.removeCallbacks(tickRunnable)
        ConfigStore.removeListener(configListener)
        detachWindows()
        isRunning = false
        super.onDestroy()
    }

    private fun startAsForeground() {
        val nm = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel(CHANNEL_ID, getString(R.string.notif_channel_name), NotificationManager.IMPORTANCE_LOW)
            nm.createNotificationChannel(ch)
        }
        val openPi = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val stopPi = PendingIntent.getService(
            this, 1, Intent(this, CatOverlayService::class.java).apply { action = ACTION_STOP },
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val notif: Notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(getString(R.string.notif_title))
            .setContentText(getString(R.string.notif_text))
            .setContentIntent(openPi)
            .addAction(0, "关闭", stopPi)
            .setOngoing(true)
            .build()

        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(NOTIF_ID, notif)
        }
    }

    private fun measureScreen() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            val b: Rect = wm.currentWindowMetrics.bounds
            screenW = b.width().coerceAtLeast(320)
            screenH = b.height().coerceAtLeast(480)
        } else {
            val dm = resources.displayMetrics
            screenW = dm.widthPixels.coerceAtLeast(320)
            screenH = dm.heightPixels.coerceAtLeast(480)
        }
    }

    private fun rebuildScales(rebuildCat: Boolean, rebuildPlants: Boolean) {
        catScale = (cfg.catDp * density) / CatActions.HAT_SPEC
        plantScale = (cfg.plantDp * density) / CatActions.PLANT_SPEC
        if (rebuildPlants) {
            gardenH = plantAssets.rebuild(plantScale, catScale, density)
        }
        if (rebuildCat) {
            activeSprites = CatSpriteSet(this, cfg.breed, cfg.christmasOutfit, catScale)
        }
    }

    private fun applyConfig(newCfg: AppConfig) {
        if (!newCfg.overlayEnabled) {
            stopSelf()
            return
        }
        val old = cfg
        cfg = newCfg
        val needScale = old.catDp != cfg.catDp || old.plantDp != cfg.plantDp
        val needOutfit = old.christmasOutfit != cfg.christmasOutfit
        val needBreedSwap = old.breed != cfg.breed

        if (needScale || needOutfit) {
            rebuildScales(rebuildCat = needScale || needOutfit, rebuildPlants = needScale)
            if (swapSprites != null) {
                swapSprites = CatSpriteSet(this, newCfg.breed, newCfg.christmasOutfit, catScale)
            }
        }
        if (needBreedSwap) {
            val ch = CatSpriteSet(this, newCfg.breed, newCfg.christmasOutfit, catScale)
            swapSprites = ch
            catSim.startSwapDuel(SystemClock.uptimeMillis()) {
                activeSprites = ch
                swapSprites = null
            }
        }
        if (old.pondMode != cfg.pondMode) {
            catSim.pondMode = cfg.pondMode
            catSim.job = 0
            catSim.jobPlant = -1
            catSim.nextJobMs = SystemClock.uptimeMillis() + 300L
            catSim.rushUntilMs = SystemClock.uptimeMillis() + 12000L
        }
        if (cfg.weatherMode == WeatherMode.AUTO) {
            WeatherRepository.maybePoll(this)
        }
        if (catSim.activeEdge !in cfg.enabledEdges) {
            val next = cfg.enabledEdges.firstOrNull() ?: ScreenEdge.BOTTOM
            switchCatToEdge(next, SystemClock.uptimeMillis())
        }
        layoutAllEdges(SystemClock.uptimeMillis())
    }

    private fun edgeGeometry(edge: ScreenEdge): IntArray {
        val topBarY = (90f * density).roundToInt()
        val bottomSillY = (screenH - cfg.bottomOffsetDp * density).roundToInt().coerceIn(gardenH + 80, screenH - 8)
        val vertTop = max(topBarY + gardenH, (120f * density).roundToInt())
        val vertSpan = max(240, bottomSillY - gardenH - vertTop)
        return when (edge) {
            ScreenEdge.BOTTOM -> intArrayOf(0, bottomSillY - gardenH, screenW, gardenH, screenW)
            ScreenEdge.TOP -> intArrayOf(0, topBarY, screenW, gardenH, screenW)
            ScreenEdge.LEFT -> intArrayOf(0, vertTop, gardenH, vertSpan, vertSpan)
            ScreenEdge.RIGHT -> intArrayOf(screenW - gardenH, vertTop, gardenH, vertSpan, vertSpan)
        }
    }

    private fun layoutAllEdges(nowMs: Long) {
        val xmasMode = cfg.christmasTree || cfg.snowEnabled || cfg.christmasOutfit
        val pad = 16f * density
        val treeReserved = if (cfg.christmasTree) (plantAssets.scaledTree.firstOrNull()?.width ?: 0) + 18f * density else 16f * density

        for (e in ScreenEdge.entries) {
            val gSim = edgeGardens[e]!!
            val geom = edgeGeometry(e)
            val span = geom[4]
            val widthDp = (span / density).roundToInt()
            gSim.leftPadPx = pad
            gSim.bandWidthPx = max(60f, span - pad - treeReserved)
            gSim.layoutPlants(widthDp, cfg.density, xmasMode, nowMs)
            gSim.ensurePondFish(widthDp)
        }

        val curEdge = catSim.activeEdge
        val geom = edgeGeometry(curEdge)
        val span = geom[4].toFloat()
        val sillLocal = (geom[1] + geom[3]).toFloat()
        catSim.activeGarden = edgeGardens[curEdge]!!
        catSim.resetScene(
            sillYPos = sillLocal,
            x0 = pad,
            x1 = max(pad + 60f, span - pad),
            screenFloorY = (screenH - 24f * density).coerceAtLeast(sillLocal),
            totalW = span,
            nowMs = nowMs
        )
    }

    private fun switchCatToEdge(nextEdge: ScreenEdge, nowMs: Long) {
        catSim.activeEdge = nextEdge
        catSim.activeGarden = edgeGardens[nextEdge]!!
        catSim.edgeHopBudget = 2
        val geom = edgeGeometry(nextEdge)
        val span = geom[4].toFloat()
        val pad = 18f * density
        catSim.x = span * 0.5f
        catSim.dir = if (catSim.dir >= 0) 1 else -1
        catSim.job = 0
        catSim.jobPlant = -1
        catSim.enterState("ledge")
        catSim.nextJobMs = nowMs + 1100L
        layoutAllEdges(nowMs)
    }

    private fun makeOverlayLp(w: Int, h: Int, touchable: Boolean): WindowManager.LayoutParams {
        var flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS
        if (!touchable) flags = flags or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
        return WindowManager.LayoutParams(
            w, h,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            flags,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
        }
    }

    private fun attachWindows() {
        for (e in ScreenEdge.entries) {
            val geom = edgeGeometry(e)
            val lp = makeOverlayLp(geom[2], geom[3], touchable = false).apply {
                x = geom[0]
                y = geom[1]
            }
            val view = EdgeDecorOverlayView(this, e)
            edgeLps[e] = lp
            edgeViews[e] = view
            wm.addView(view, lp)
            if (e !in cfg.enabledEdges || !cfg.showGarden) view.visibility = View.GONE
        }

        catLp = makeOverlayLp(220, 220, touchable = true).apply { x = 120; y = 300 }
        swapLp = makeOverlayLp(220, 220, touchable = false).apply { x = 120; y = 300 }
        catView = CatOverlayView(this)
        swapView = SwapOverlayView(this)
        wm.addView(catView, catLp)
        wm.addView(swapView, swapLp)
        swapView?.visibility = View.GONE
    }

    private fun detachWindows() {
        for (v in edgeViews.values) runCatching { wm.removeView(v) }
        edgeViews.clear()
        edgeLps.clear()
        catView?.let { runCatching { wm.removeView(it) } }
        swapView?.let { runCatching { wm.removeView(it) } }
        catView = null
        swapView = null
    }

    private val tickRunnable = object : Runnable {
        override fun run() {
            if (!runningLoop) return
            val nowNs = System.nanoTime()
            val dt = ((nowNs - lastTickNs) / 1_000_000_000f).coerceIn(0.005f, 0.06f)
            lastTickNs = nowNs
            val nowMs = SystemClock.uptimeMillis()

            stepSimulation(dt, nowMs)
            syncWindows()

            val frameIntervalMs = (1000L / cfg.targetFps).coerceAtLeast(14L)
            handler.postDelayed(this, frameIntervalMs)
        }
    }

    private fun stepSimulation(dt: Float, nowMs: Long) {
        if (cfg.weatherMode == WeatherMode.AUTO) {
            WeatherRepository.maybePoll(this)
        }
        val phase = EnvironmentResolver.resolveTimePhase(cfg.timeMode)
        val effWeather = WeatherRepository.resolveWeather(cfg.weatherMode)
        val waterBmp = activeSprites.frame("water", 0, false)
        val fertBmp = activeSprites.frame("fertilize", 0, false)
        val waterStandDx = (0.89f - 0.5f) * waterBmp.width
        val fertStandDx = 0.32f * fertBmp.width

        for (e in cfg.enabledEdges) {
            edgeGardens[e]?.advance(dt, nowMs)
        }
        catSim.step(dt, nowMs, density, waterStandDx, fertStandDx)

        // When multi-edge patrolling is active, cycle clockwise across enabled screen sides
        if (cfg.enabledEdges.size > 1 && catSim.edgeHopBudget <= 0 &&
            catSim.job == 0 && !catSim.swapActive && !catSim.dragging && !catSim.falling && !catSim.climbingBack &&
            catSim.state == "idle"
        ) {
            val order = ScreenEdge.entries.filter { it in cfg.enabledEdges }
            if (order.size > 1) {
                val nextIdx = (order.indexOf(catSim.activeEdge) + 1) % order.size
                switchCatToEdge(order[nextIdx], nowMs)
            }
        }

        val activeEdge = catSim.activeEdge
        for (e in cfg.enabledEdges) {
            val gSim = edgeGardens[e] ?: continue
            val geom = edgeGeometry(e)
            val span = geom[4]
            val isCatHere = (e == activeEdge) && !catSim.dragging && !catSim.falling && !catSim.climbingBack && cfg.showGarden
            val catMoving = isCatHere && (catSim.state in setOf("crawl", "land", "leap") || catSim.swapActive)
            val catLx = if (isCatHere) catSim.x else 0f

            if (cfg.pondMode) {
                gSim.swayTime += dt
                gSim.treeTime += dt
                gSim.ensurePondFish((span / density).roundToInt())
                gSim.advancePond(
                    dt = dt, W = span, H = gardenH, density = density, lawn = cfg.lawn,
                    job = if (isCatHere) catSim.job else 0,
                    catFrame = if (isCatHere) catSim.frame else 0,
                    catLx = if (isCatHere) catSim.x else null,
                    catMoving = catMoving
                )
            } else {
                gSim.updateGrassRipples(dt, span, density, if (isCatHere) catSim.x else null, catMoving)
            }

            val spoutDx = if (catSim.job == 8) (if (catSim.dir >= 0) fertStandDx else -fertStandDx) else waterStandDx
            val spoutUp = if (catSim.job == 8) 0.25f * fertBmp.height else 0.28f * waterBmp.height
            gSim.updateEffects(
                dt = dt,
                H = gardenH,
                density = density,
                job = if (isCatHere) catSim.job else 0,
                jobPlant = if (isCatHere) catSim.jobPlant else -1,
                catFrame = if (isCatHere) catSim.frame else 0,
                catLx = catLx,
                spoutDx = spoutDx,
                spoutUp = spoutUp,
                plantHeights = { idx ->
                    val p = gSim.plants[idx]
                    val sIdx = (p.sp * 3 + p.stage).coerceIn(0, plantAssets.scaledPlants.lastIndex)
                    plantAssets.scaledPlants[sIdx].first.height
                },
                snowEnabled = (effWeather == WeatherKind.SNOW) && cfg.showGarden,
                W = span,
                weather = effWeather,
                timePhase = phase,
                pondMode = cfg.pondMode,
                lawn = cfg.lawn
            )
        }
    }

    private fun computeEdgeBoxPos(edge: ScreenEdge, localU: Float, localW: Int, localH: Int): IntArray {
        val geom = edgeGeometry(edge)
        return when (edge) {
            ScreenEdge.BOTTOM, ScreenEdge.TOP -> {
                val sx = (geom[0] + localU - localW * 0.5f).roundToInt().coerceIn(0, max(0, screenW - localW))
                val sy = (geom[1] + geom[3] - localH).coerceIn(0, max(0, screenH - localH))
                intArrayOf(sx, sy, localW, localH)
            }
            ScreenEdge.LEFT -> {
                val sx = 0
                val sy = (geom[1] + localU - localW * 0.5f).roundToInt().coerceIn(0, max(0, screenH - localW))
                intArrayOf(sx, sy, localH, localW)
            }
            ScreenEdge.RIGHT -> {
                val sx = max(0, screenW - localH)
                val sy = (geom[1] + geom[4] - localU - localW * 0.5f).roundToInt().coerceIn(0, max(0, screenH - localW))
                intArrayOf(sx, sy, localH, localW)
            }
        }
    }

    private fun syncWindows() {
        for (e in ScreenEdge.entries) {
            val v = edgeViews[e] ?: continue
            val lp = edgeLps[e] ?: continue
            val visible = cfg.showGarden && (e in cfg.enabledEdges)
            if (!visible) {
                if (v.visibility != View.GONE) v.visibility = View.GONE
                continue
            }
            if (v.visibility != View.VISIBLE) v.visibility = View.VISIBLE
            val geom = edgeGeometry(e)
            if (lp.x != geom[0] || lp.y != geom[1] || lp.width != geom[2] || lp.height != geom[3]) {
                lp.x = geom[0]
                lp.y = geom[1]
                lp.width = geom[2]
                lp.height = geom[3]
                wm.updateViewLayout(v, lp)
            }
            v.invalidate()
        }

        val cView = catView ?: return
        val bmp = activeSprites.frame(catSim.state, catSim.frame, catSim.isFlipNeeded())
        val bubble = catSim.catBubble?.let { plantAssets.scaledBubbles[it] }
        val headRoom = max((bubble?.height ?: 0) + (10 * density).roundToInt(), (26 * density).roundToInt())
        val cw = max(bmp.width, bubble?.width ?: 0) + (8 * density).roundToInt()
        val ch = bmp.height + headRoom

        val renderEdge: ScreenEdge
        val box: IntArray
        if (catSim.dragging) {
            renderEdge = ScreenEdge.BOTTOM
            val sx = (screenDragX - cw * 0.5f).roundToInt().coerceIn(0, max(0, screenW - cw))
            val sy = (screenDragY - ch).roundToInt().coerceIn(0, max(0, screenH - ch))
            box = intArrayOf(sx, sy, cw, ch)
        } else if ((catSim.falling || catSim.climbingBack) && catSim.activeEdge in listOf(ScreenEdge.BOTTOM, ScreenEdge.TOP)) {
            renderEdge = ScreenEdge.BOTTOM
            val sx = (catSim.x - cw * 0.5f).roundToInt().coerceIn(0, max(0, screenW - cw))
            val sy = (catSim.y - ch).roundToInt().coerceIn(0, max(0, screenH - ch))
            box = intArrayOf(sx, sy, cw, ch)
        } else {
            renderEdge = catSim.activeEdge
            box = computeEdgeBoxPos(renderEdge, catSim.x, cw, ch)
        }

        if (catLp.x != box[0] || catLp.y != box[1] || catLp.width != box[2] || catLp.height != box[3]) {
            catLp.x = box[0]
            catLp.y = box[1]
            catLp.width = box[2]
            catLp.height = box[3]
            wm.updateViewLayout(cView, catLp)
        }
        cView.updateFrame(bmp, bubble, renderEdge, cw, ch, box[0].toFloat(), box[1].toFloat())
        cView.invalidate()

        val sView = swapView
        val sSprites = swapSprites
        if (sView != null && catSim.swapActive && sSprites != null) {
            if (sView.visibility != View.VISIBLE) sView.visibility = View.VISIBLE
            val sb = sSprites.frame(catSim.swapState, catSim.swapFrame, catSim.swapDir < 0)
            val sBub = catSim.swapBubble?.let { plantAssets.scaledBubbles[it] }
            val sHead = (sBub?.height ?: 0) + (8 * density).roundToInt()
            val sw = max(sb.width, sBub?.width ?: 0) + (8 * density).roundToInt()
            val sh = sb.height + sHead
            val sBox = computeEdgeBoxPos(catSim.activeEdge, catSim.swapX, sw, sh)
            if (swapLp.x != sBox[0] || swapLp.y != sBox[1] || swapLp.width != sBox[2] || swapLp.height != sBox[3]) {
                swapLp.x = sBox[0]
                swapLp.y = sBox[1]
                swapLp.width = sBox[2]
                swapLp.height = sBox[3]
                wm.updateViewLayout(sView, swapLp)
            }
            sView.updateFrame(sb, sBub, catSim.activeEdge, sw, sh)
            sView.invalidate()
        } else if (sView != null && sView.visibility != View.GONE) {
            sView.visibility = View.GONE
        }
    }

    private inner class EdgeDecorOverlayView(context: Context, private val edge: ScreenEdge) : View(context) {
        override fun onDraw(canvas: Canvas) {
            if (!cfg.showGarden || edge !in cfg.enabledEdges) return
            val gSim = edgeGardens[edge] ?: return
            val geom = edgeGeometry(edge)
            val span = geom[4]
            val isCatHere = (catSim.activeEdge == edge) && !catSim.dragging && !catSim.falling && !catSim.climbingBack
            val phase = EnvironmentResolver.resolveTimePhase(cfg.timeMode)
            val effWeather = WeatherRepository.resolveWeather(cfg.weatherMode)

            canvas.save()
            GardenCanvasRenderer.applyEdgeTransform(canvas, edge, width.toFloat(), height.toFloat())
            GardenCanvasRenderer.drawStripScene(
                canvas = canvas,
                W = span,
                H = gardenH,
                density = density,
                lawn = cfg.lawn,
                christmasTree = cfg.christmasTree,
                snowEnabled = effWeather == WeatherKind.SNOW,
                pondMode = cfg.pondMode,
                garden = gSim,
                assets = plantAssets,
                catLx = if (isCatHere) catSim.x else null,
                activeJob = if (isCatHere) catSim.job else 0,
                activeJobPlant = if (isCatHere) catSim.jobPlant else -1,
                timePhase = phase,
                weather = effWeather
            )
            canvas.restore()
        }
    }

    private inner class CatOverlayView(context: Context) : View(context) {
        private val catPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
        private var bmp: Bitmap = activeSprites.frame("idle", 0, false)
        private var bubble: Bitmap? = null
        private var drawEdge: ScreenEdge = ScreenEdge.BOTTOM
        private var localW = 100
        private var localH = 100
        private var winX = 0f
        private var winY = 0f

        private var downRawX = 0f
        private var downRawY = 0f
        private var prevRawX = 0f
        private var prevRawY = 0f
        private var isDragGesture = false
        private var lastTapMs = 0L

        fun updateFrame(b: Bitmap, bub: Bitmap?, edge: ScreenEdge, lw: Int, lh: Int, wx: Float, wy: Float) {
            bmp = b
            bubble = bub
            drawEdge = edge
            localW = lw
            localH = lh
            winX = wx
            winY = wy
        }

        override fun onDraw(canvas: Canvas) {
            canvas.save()
            GardenCanvasRenderer.applyEdgeTransform(canvas, drawEdge, width.toFloat(), height.toFloat())
            val phase = EnvironmentResolver.resolveTimePhase(cfg.timeMode)
            val effWeather = WeatherRepository.resolveWeather(cfg.weatherMode)
            catPaint.colorFilter = GardenCanvasRenderer.catColorFilter(phase, effWeather)
            val drawX = (localW - bmp.width) * 0.5f
            val drawY = (localH - bmp.height).toFloat()
            canvas.drawBitmap(bmp, drawX, drawY, catPaint)
            GardenCanvasRenderer.drawBubbleAbove(canvas, bubble, localW * 0.5f, drawY, density)
            if (drawEdge == ScreenEdge.BOTTOM) {
                GardenCanvasRenderer.drawHearts(canvas, catSim, density, winX, winY)
            }
            canvas.restore()
        }

        @SuppressLint("ClickableViewAccessibility")
        override fun onTouchEvent(event: MotionEvent): Boolean {
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    downRawX = event.rawX
                    downRawY = event.rawY
                    prevRawX = downRawX
                    prevRawY = downRawY
                    screenDragX = winX + width * 0.5f
                    screenDragY = winY + height
                    isDragGesture = false
                    return true
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = event.rawX - prevRawX
                    val dy = event.rawY - prevRawY
                    prevRawX = event.rawX
                    prevRawY = event.rawY
                    if (!isDragGesture && (abs(event.rawX - downRawX) > touchSlop || abs(event.rawY - downRawY) > touchSlop)) {
                        isDragGesture = true
                        catSim.onDragStart()
                    }
                    if (isDragGesture) {
                        screenDragX = (screenDragX + dx).coerceIn(24f, screenW - 24f)
                        screenDragY = (screenDragY + dy).coerceIn(80f, screenH - 20f)
                        catSim.x = screenDragX
                        catSim.y = screenDragY
                    }
                    return true
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    val now = SystemClock.uptimeMillis()
                    if (isDragGesture) {
                        val dropEdge = if (ScreenEdge.BOTTOM in cfg.enabledEdges) ScreenEdge.BOTTOM else catSim.activeEdge
                        catSim.activeEdge = dropEdge
                        catSim.activeGarden = edgeGardens[dropEdge]!!
                        val g = edgeGeometry(dropEdge)
                        catSim.resetScene(
                            sillYPos = (g[1] + g[3]).toFloat(),
                            x0 = 16f * density,
                            x1 = max(80f, g[4] - 16f * density),
                            screenFloorY = (screenH - 24f * density),
                            totalW = g[4].toFloat(),
                            nowMs = now
                        )
                        if (dropEdge == ScreenEdge.BOTTOM) {
                            catSim.onDragEnd(density, now)
                        } else {
                            catSim.dragging = false
                            catSim.falling = false
                            catSim.x = (g[4] * 0.5f)
                            catSim.y = catSim.sillY
                            catSim.enterState("land")
                        }
                    } else {
                        if (now - lastTapMs < 320L) {
                            startActivity(Intent(context, MainActivity::class.java).apply {
                                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                            })
                        } else {
                            catSim.onPetTap(now, density)
                        }
                        lastTapMs = now
                    }
                    return true
                }
            }
            return super.onTouchEvent(event)
        }
    }

    private inner class SwapOverlayView(context: Context) : View(context) {
        private val catPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
        private var bmp: Bitmap = activeSprites.frame("idle", 0, false)
        private var bubble: Bitmap? = null
        private var drawEdge: ScreenEdge = ScreenEdge.BOTTOM
        private var localW = 100
        private var localH = 100

        fun updateFrame(b: Bitmap, bub: Bitmap?, edge: ScreenEdge, lw: Int, lh: Int) {
            bmp = b
            bubble = bub
            drawEdge = edge
            localW = lw
            localH = lh
        }

        override fun onDraw(canvas: Canvas) {
            canvas.save()
            GardenCanvasRenderer.applyEdgeTransform(canvas, drawEdge, width.toFloat(), height.toFloat())
            val phase = EnvironmentResolver.resolveTimePhase(cfg.timeMode)
            val effWeather = WeatherRepository.resolveWeather(cfg.weatherMode)
            catPaint.colorFilter = GardenCanvasRenderer.catColorFilter(phase, effWeather)
            val drawX = (localW - bmp.width) * 0.5f
            val drawY = (localH - bmp.height).toFloat()
            canvas.drawBitmap(bmp, drawX, drawY, catPaint)
            GardenCanvasRenderer.drawBubbleAbove(canvas, bubble, localW * 0.5f, drawY, density)
            canvas.restore()
        }
    }
}
