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
import android.graphics.Canvas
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
import com.catgardener.app.engine.CatSimulation
import com.catgardener.app.engine.GardenSimulation
import com.catgardener.app.model.AppConfig
import com.catgardener.app.model.CatActions
import com.catgardener.app.model.CatBreed
import com.catgardener.app.model.ConfigStore
import com.catgardener.app.model.DockMode
import com.catgardener.app.render.GardenCanvasRenderer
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

    private lateinit var gardenSim: GardenSimulation
    private lateinit var catSim: CatSimulation
    private var cfg: AppConfig = AppConfig()

    private var density = 2f
    private var catScale = 1f
    private var plantScale = 1f
    private var screenW = 1080
    private var screenH = 2400
    private var gardenH = 220

    private var gardenView: GardenOverlayView? = null
    private var catView: CatOverlayView? = null
    private var swapView: SwapOverlayView? = null

    private lateinit var gardenLp: WindowManager.LayoutParams
    private lateinit var catLp: WindowManager.LayoutParams
    private lateinit var swapLp: WindowManager.LayoutParams

    private val handler = Handler(Looper.getMainLooper())
    private var lastTickNs = 0L
    private var runningLoop = false
    private var touchSlop = 16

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
        gardenSim = GardenSimulation()
        catSim = CatSimulation(gardenSim)

        measureScreen()
        rebuildScales(rebuildCat = true, rebuildPlants = true)

        activeSprites = CatSpriteSet(this, cfg.breed, cfg.christmasOutfit, catScale)

        val now = SystemClock.uptimeMillis()
        layoutScene(now)

        startAsForeground()
        attachWindows()
        ConfigStore.addListener(configListener)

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
        layoutScene(SystemClock.uptimeMillis())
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
            val challengerSprites = CatSpriteSet(this, newCfg.breed, newCfg.christmasOutfit, catScale)
            swapSprites = challengerSprites
            catSim.startSwapDuel(SystemClock.uptimeMillis()) {
                activeSprites = challengerSprites
                swapSprites = null
            }
        }
        layoutScene(SystemClock.uptimeMillis())
    }

    private fun sillBaselineY(): Float {
        return if (cfg.dockMode == DockMode.TOP) {
            (220f * density).coerceIn(140f * density, screenH * 0.45f)
        } else {
            (screenH - cfg.bottomOffsetDp * density).coerceIn(160f * density, screenH - 12f * density)
        }
    }

    private fun layoutScene(nowMs: Long) {
        val sillY = sillBaselineY()
        val pad = 16f * density
        val widthDp = (screenW / density).roundToInt()
        val treeReserved = if (cfg.christmasTree) (plantAssets.scaledTree.firstOrNull()?.width ?: 0) + 18f * density else 16f * density
        gardenSim.leftPadPx = pad
        gardenSim.bandWidthPx = max(60f, screenW - pad - treeReserved)
        gardenSim.layoutPlants(widthDp, cfg.density, cfg.christmasTree || cfg.snowEnabled || cfg.christmasOutfit, nowMs)
        catSim.resetScene(
            sillYPos = sillY,
            x0 = pad,
            x1 = max(pad + 60f, screenW - pad),
            screenFloorY = (screenH - 24f * density).coerceAtLeast(sillY),
            totalW = screenW.toFloat(),
            nowMs = nowMs
        )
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
        val sillY = sillBaselineY().roundToInt()
        gardenLp = makeOverlayLp(screenW, gardenH, touchable = false).apply {
            x = 0
            y = sillY - gardenH
        }
        catLp = makeOverlayLp(240, 240, touchable = true).apply {
            x = 120
            y = sillY - 180
        }
        swapLp = makeOverlayLp(240, 240, touchable = false).apply {
            x = 120
            y = sillY - 180
        }

        gardenView = GardenOverlayView(this)
        catView = CatOverlayView(this)
        swapView = SwapOverlayView(this)

        wm.addView(gardenView, gardenLp)
        wm.addView(catView, catLp)
        wm.addView(swapView, swapLp)
        swapView?.visibility = View.GONE
    }

    private fun detachWindows() {
        gardenView?.let { runCatching { wm.removeView(it) } }
        catView?.let { runCatching { wm.removeView(it) } }
        swapView?.let { runCatching { wm.removeView(it) } }
        gardenView = null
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
        val waterBmp = activeSprites.frame("water", 0, false)
        val fertBmp = activeSprites.frame("fertilize", 0, false)
        val waterStandDx = (0.89f - 0.5f) * waterBmp.width
        val fertStandDx = 0.32f * fertBmp.width

        gardenSim.advance(dt, nowMs)
        catSim.step(dt, nowMs, density, waterStandDx, fertStandDx)

        val catOnSill = !catSim.dragging && !catSim.falling && !catSim.climbingBack && cfg.showGarden
        val catMoving = catOnSill && (catSim.state == "crawl" || catSim.swapActive)
        gardenSim.updateGrassRipples(dt, screenW, density, if (catOnSill) catSim.x else null, catMoving)

        val spoutDx = if (catSim.job == 8) (if (catSim.dir >= 0) fertStandDx else -fertStandDx) else waterStandDx
        val spoutUp = if (catSim.job == 8) 0.25f * fertBmp.height else 0.28f * waterBmp.height
        gardenSim.updateEffects(
            dt = dt,
            H = gardenH,
            density = density,
            job = catSim.job,
            jobPlant = catSim.jobPlant,
            catFrame = catSim.frame,
            catLx = catSim.x,
            spoutDx = spoutDx,
            spoutUp = spoutUp,
            plantHeights = { idx ->
                val p = gardenSim.plants[idx]
                val sIdx = (p.sp * 3 + p.stage).coerceIn(0, plantAssets.scaledPlants.lastIndex)
                plantAssets.scaledPlants[sIdx].first.height
            },
            snowEnabled = cfg.snowEnabled && cfg.showGarden,
            W = screenW
        )
    }

    private fun syncWindows() {
        val gView = gardenView ?: return
        val cView = catView ?: return
        val sillY = sillBaselineY().roundToInt()

        if (cfg.showGarden) {
            if (gView.visibility != View.VISIBLE) gView.visibility = View.VISIBLE
            val gy = sillY - gardenH
            if (gardenLp.width != screenW || gardenLp.height != gardenH || gardenLp.y != gy) {
                gardenLp.width = screenW
                gardenLp.height = gardenH
                gardenLp.x = 0
                gardenLp.y = gy
                wm.updateViewLayout(gView, gardenLp)
            }
            gView.invalidate()
        } else if (gView.visibility != View.GONE) {
            gView.visibility = View.GONE
        }

        // Position cat window cleanly around current sprite + overhead bubble/hearts headroom
        val bmp = activeSprites.frame(catSim.state, catSim.frame, catSim.isFlipNeeded())
        val bubble = catSim.catBubble?.let { plantAssets.scaledBubbles[it] }
        val headRoom = max((bubble?.height ?: 0) + (10 * density).roundToInt(), (26 * density).roundToInt())
        val cw = max(bmp.width, bubble?.width ?: 0) + (8 * density).roundToInt()
        val ch = bmp.height + headRoom
        val targetX = (catSim.x - cw * 0.5f).roundToInt().coerceIn(0, max(0, screenW - cw))
        val targetY = (catSim.y - ch).roundToInt().coerceIn(0, max(0, screenH - ch))

        if (catLp.width != cw || catLp.height != ch || catLp.x != targetX || catLp.y != targetY) {
            catLp.width = cw
            catLp.height = ch
            catLp.x = targetX
            catLp.y = targetY
            wm.updateViewLayout(cView, catLp)
        }
        cView.updateFrame(bmp, bubble, cw, ch, targetX.toFloat(), targetY.toFloat())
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
            val sx = (catSim.swapX - sw * 0.5f).roundToInt().coerceIn(0, max(0, screenW - sw))
            val sy = (sillY - sh).coerceIn(0, max(0, screenH - sh))
            if (swapLp.width != sw || swapLp.height != sh || swapLp.x != sx || swapLp.y != sy) {
                swapLp.width = sw
                swapLp.height = sh
                swapLp.x = sx
                swapLp.y = sy
                wm.updateViewLayout(sView, swapLp)
            }
            sView.updateFrame(sb, sBub, sw, sh)
            sView.invalidate()
        } else if (sView != null && sView.visibility != View.GONE) {
            sView.visibility = View.GONE
        }
    }

    private inner class GardenOverlayView(context: Context) : View(context) {
        override fun onDraw(canvas: Canvas) {
            if (!cfg.showGarden) return
            val catOnSill = !catSim.dragging && !catSim.falling && !catSim.climbingBack
            GardenCanvasRenderer.drawGardenStrip(
                canvas = canvas,
                W = width,
                H = height,
                density = density,
                lawn = cfg.lawn,
                christmasTree = cfg.christmasTree,
                snowEnabled = cfg.snowEnabled,
                garden = gardenSim,
                assets = plantAssets,
                catLx = if (catOnSill) catSim.x else null,
                catMoving = catOnSill && (catSim.state == "crawl" || catSim.swapActive),
                activeJob = catSim.job,
                activeJobPlant = catSim.jobPlant
            )
        }
    }

    private inner class CatOverlayView(context: Context) : View(context) {
        private var bmp = activeSprites.frame("idle", 0, false)
        private var bubble: android.graphics.Bitmap? = null
        private var winW = 100
        private var winH = 100
        private var winX = 0f
        private var winY = 0f

        private var downRawX = 0f
        private var downRawY = 0f
        private var prevRawX = 0f
        private var prevRawY = 0f
        private var isDragGesture = false
        private var lastTapMs = 0L

        fun updateFrame(b: android.graphics.Bitmap, bub: android.graphics.Bitmap?, w: Int, h: Int, wx: Float, wy: Float) {
            bmp = b
            bubble = bub
            winW = w
            winH = h
            winX = wx
            winY = wy
        }

        override fun onDraw(canvas: Canvas) {
            val drawX = (winW - bmp.width) * 0.5f
            val drawY = (winH - bmp.height).toFloat()
            canvas.drawBitmap(bmp, drawX, drawY, null)
            GardenCanvasRenderer.drawBubbleAbove(canvas, bubble, winW * 0.5f, drawY, density)
            GardenCanvasRenderer.drawHearts(canvas, catSim, density, winX, winY)
        }

        @SuppressLint("ClickableViewAccessibility")
        override fun onTouchEvent(event: MotionEvent): Boolean {
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    downRawX = event.rawX
                    downRawY = event.rawY
                    prevRawX = downRawX
                    prevRawY = downRawY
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
                        catSim.onDragStart(SystemClock.uptimeMillis())
                    }
                    if (isDragGesture) {
                        catSim.onDragMove(dx, dy)
                    }
                    return true
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    val now = SystemClock.uptimeMillis()
                    if (isDragGesture) {
                        catSim.onDragEnd(density, now)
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
        private var bmp = activeSprites.frame("idle", 0, false)
        private var bubble: android.graphics.Bitmap? = null
        private var winW = 100
        private var winH = 100

        fun updateFrame(b: android.graphics.Bitmap, bub: android.graphics.Bitmap?, w: Int, h: Int) {
            bmp = b
            bubble = bub
            winW = w
            winH = h
        }

        override fun onDraw(canvas: Canvas) {
            val drawX = (winW - bmp.width) * 0.5f
            val drawY = (winH - bmp.height).toFloat()
            canvas.drawBitmap(bmp, drawX, drawY, null)
            GardenCanvasRenderer.drawBubbleAbove(canvas, bubble, winW * 0.5f, drawY, density)
        }
    }
}
