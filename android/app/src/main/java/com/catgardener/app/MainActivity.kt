package com.catgardener.app

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.catgardener.app.data.WeatherRepository
import com.catgardener.app.model.AppConfig
import com.catgardener.app.model.CatBreed
import com.catgardener.app.model.ConfigStore
import com.catgardener.app.model.ScreenEdge
import com.catgardener.app.model.TimeMode
import com.catgardener.app.model.WeatherMode
import com.catgardener.app.overlay.CatOverlayService
import com.catgardener.app.ui.GardenSandboxView
import kotlin.math.roundToInt

class MainActivity : AppCompatActivity() {

    private lateinit var cfg: AppConfig
    private lateinit var sandbox: GardenSandboxView
    private lateinit var overlayBtn: TextView
    private lateinit var statusSub: TextView
    private lateinit var gardenModeBtn: TextView
    private lateinit var pondModeBtn: TextView
    private lateinit var allEdgesBtn: TextView
    private lateinit var weatherStatusText: TextView
    private lateinit var refreshWeatherBtn: TextView
    private val breedButtons = HashMap<CatBreed, TextView>()
    private val fpsButtons = HashMap<Int, TextView>()
    private val edgeButtons = HashMap<ScreenEdge, TextView>()
    private val timeButtons = HashMap<TimeMode, TextView>()
    private val weatherButtons = HashMap<WeatherMode, TextView>()
    private var pendingAutoStartOverlay = false
    private var askedLocationPerm = false

    private val weatherListener: () -> Unit = {
        if (!isFinishing && !isDestroyed) {
            refreshAllControls()
        }
    }

    private val overlayPermLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) {
        if (Settings.canDrawOverlays(this)) {
            startGlobalOverlay()
        } else {
            Toast.makeText(this, "需要开启「显示在其他应用上层」权限才能悬浮桌面哦", Toast.LENGTH_LONG).show()
            updateOverlayUi()
        }
    }

    private val notifPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {
        if (pendingAutoStartOverlay && Settings.canDrawOverlays(this)) {
            pendingAutoStartOverlay = false
            startGlobalOverlay()
        }
    }

    private val locationPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {
        WeatherRepository.refresh(this, force = true)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        cfg = ConfigStore.load(this)
        setContentView(buildContentView())
        sandbox.updateConfig(cfg, triggerBreedSwapIfChanged = false)
        WeatherRepository.addListener(weatherListener)
        if (cfg.weatherMode == WeatherMode.AUTO) {
            WeatherRepository.maybePoll(this)
        }
        refreshAllControls()

        if (cfg.overlayEnabled && Settings.canDrawOverlays(this) && !CatOverlayService.isRunning) {
            CatOverlayService.start(this)
        }
    }

    override fun onDestroy() {
        WeatherRepository.removeListener(weatherListener)
        super.onDestroy()
    }

    override fun onResume() {
        super.onResume()
        cfg = ConfigStore.load(this)
        updateOverlayUi()
    }

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density).roundToInt()

    private fun paperCardBg(fillHex: Int = 0xFFFFFDF7.toInt(), strokeHex: Int = 0xFF4A2E1E.toInt(), radiusDp: Int = 16): GradientDrawable =
        GradientDrawable().apply {
            setColor(fillHex)
            setStroke(dp(2), strokeHex)
            cornerRadius = dp(radiusDp).toFloat()
        }

    private fun pillBg(selected: Boolean): GradientDrawable =
        GradientDrawable().apply {
            setColor(if (selected) 0xFF6EBB8F.toInt() else 0xFFF4EFE4.toInt())
            setStroke(dp(2), 0xFF4A2E1E.toInt())
            cornerRadius = dp(20).toFloat()
        }

    private fun buildContentView(): View {
        val root = ScrollView(this).apply {
            setBackgroundColor(0xFFFFF9EE.toInt())
            isFillViewport = true
        }
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14), dp(14), dp(14), dp(28))
        }

        // Header + Overlay Control Card
        val heroCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = paperCardBg()
            setPadding(dp(14), dp(12), dp(14), dp(14))
        }
        heroCard.addView(TextView(this).apply {
            text = "小猫园丁 · 桌面花田与池塘抓鱼"
            textSize = 18.5f
            setTypeface(null, Typeface.BOLD)
            setTextColor(0xFF4A2E1E.toInt())
        })
        statusSub = TextView(this).apply {
            textSize = 12.5f
            setTextColor(0xFF6B5344.toInt())
            setPadding(0, dp(3), 0, dp(10))
        }
        heroCard.addView(statusSub)

        overlayBtn = TextView(this).apply {
            textSize = 15f
            setTypeface(null, Typeface.BOLD)
            gravity = Gravity.CENTER
            setPadding(dp(14), dp(11), dp(14), dp(11))
            setOnClickListener { onOverlayButtonClicked() }
        }
        heroCard.addView(overlayBtn)

        // Scene mode switch row (Garden vs Pond)
        val sceneRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(10), 0, 0)
        }
        gardenModeBtn = TextView(this).apply {
            text = "🌱 窗台花田种菜"
            textSize = 13f
            setTypeface(null, Typeface.BOLD)
            gravity = Gravity.CENTER
            setPadding(dp(10), dp(8), dp(10), dp(8))
            setOnClickListener { updateAndSave(cfg.copy(pondMode = false)) }
        }
        pondModeBtn = TextView(this).apply {
            text = "🐟 鱼儿小池塘"
            textSize = 13f
            setTypeface(null, Typeface.BOLD)
            gravity = Gravity.CENTER
            setPadding(dp(10), dp(8), dp(10), dp(8))
            setOnClickListener { updateAndSave(cfg.copy(pondMode = true)) }
        }
        sceneRow.addView(gardenModeBtn, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = dp(8) })
        sceneRow.addView(pondModeBtn, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        heroCard.addView(sceneRow)

        // Quick demo triggers
        val demoRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(8), 0, 0)
        }
        for ((lbl, act) in listOf("🌰 施肥" to "fertilize", "🍎 摇果" to "harvest", "🎣 抓鱼" to "fish", "💦 戏水" to "splash")) {
            val btn = TextView(this).apply {
                text = lbl
                textSize = 12f
                setTypeface(null, Typeface.BOLD)
                setTextColor(0xFF4A2E1E.toInt())
                gravity = Gravity.CENTER
                background = pillBg(false)
                setPadding(dp(6), dp(7), dp(6), dp(7))
                setOnClickListener {
                    if (act in listOf("fish", "splash") && !cfg.pondMode) {
                        updateAndSave(cfg.copy(pondMode = true))
                    } else if (act in listOf("fertilize", "harvest") && cfg.pondMode) {
                        updateAndSave(cfg.copy(pondMode = false))
                    }
                    sandbox.forceDemoAction(act)
                }
            }
            demoRow.addView(btn, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                setMargins(dp(3), 0, dp(3), 0)
            })
        }
        heroCard.addView(demoRow)
        col.addView(heroCard)

        // Live Interactive Sandbox
        sandbox = GardenSandboxView(this).apply {
            background = paperCardBg(0xFFF3EFE4.toInt(), 0xFF4A2E1E.toInt(), 16)
        }
        col.addView(sandbox, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(245)).apply {
            topMargin = dp(12)
        })

        // Breed Picker Card
        val breedCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = paperCardBg()
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        breedCard.addView(sectionTitle("选择猫咪品种（切换会触发弓背互哈！）"))
        val hs = HorizontalScrollView(this).apply { isHorizontalScrollBarEnabled = false }
        val chipRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(8), 0, dp(2))
        }
        for (br in CatBreed.entries) {
            val chip = TextView(this).apply {
                text = br.zhName
                textSize = 13f
                setTypeface(null, Typeface.BOLD)
                setPadding(dp(12), dp(8), dp(12), dp(8))
                setOnClickListener { updateAndSave(cfg.copy(breed = br)) }
            }
            breedButtons[br] = chip
            chipRow.addView(chip, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                marginEnd = dp(8)
            })
        }
        hs.addView(chipRow)
        breedCard.addView(hs)
        col.addView(breedCard, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = dp(12)
        })

        // 4-Edge Screen Farm/Pond Activation Card!
        val edgeCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = paperCardBg()
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        val edgeHeader = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        edgeHeader.addView(sectionTitle("屏幕四边分布（可多选，小猫会巡逻四边！）"), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        allEdgesBtn = TextView(this).apply {
            text = "✨ 四边全开"
            textSize = 12f
            setTypeface(null, Typeface.BOLD)
            setPadding(dp(10), dp(5), dp(10), dp(5))
            setOnClickListener {
                val allOn = cfg.enabledEdges.size == ScreenEdge.entries.size
                val next = if (allOn) setOf(ScreenEdge.BOTTOM) else ScreenEdge.entries.toSet()
                updateAndSave(cfg.copy(enabledEdges = next))
            }
        }
        edgeHeader.addView(allEdgesBtn)
        edgeCard.addView(edgeHeader)

        val edgeRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(10), 0, dp(2))
        }
        for (edge in listOf(ScreenEdge.BOTTOM, ScreenEdge.TOP, ScreenEdge.LEFT, ScreenEdge.RIGHT)) {
            val eb = TextView(this).apply {
                text = edge.zhName
                textSize = 12.5f
                gravity = Gravity.CENTER
                setTypeface(null, Typeface.BOLD)
                setPadding(dp(6), dp(8), dp(6), dp(8))
                setOnClickListener {
                    val cur = cfg.enabledEdges.toMutableSet()
                    if (edge in cur) {
                        if (cur.size > 1) cur.remove(edge)
                        else Toast.makeText(this@MainActivity, "至少保留一条活跃边缘哦", Toast.LENGTH_SHORT).show()
                    } else {
                        cur.add(edge)
                    }
                    updateAndSave(cfg.copy(enabledEdges = cur))
                }
            }
            edgeButtons[edge] = eb
            edgeRow.addView(eb, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                setMargins(dp(3), 0, dp(3), 0)
            })
        }
        edgeCard.addView(edgeRow)
        col.addView(edgeCard, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = dp(12)
        })

        // Time-of-Day & Live Weather Card
        val envCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = paperCardBg()
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        val envHeader = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        envHeader.addView(sectionTitle("时段光影与天气系统"), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        refreshWeatherBtn = TextView(this).apply {
            text = "🔄 请求天气"
            textSize = 11.5f
            setTypeface(null, Typeface.BOLD)
            setPadding(dp(10), dp(5), dp(10), dp(5))
            setOnClickListener { triggerLiveWeatherRequest() }
        }
        envHeader.addView(refreshWeatherBtn)
        envCard.addView(envHeader)

        weatherStatusText = TextView(this).apply {
            textSize = 11.5f
            setTextColor(0xFF4B7D63.toInt())
            setPadding(0, dp(3), 0, dp(8))
        }
        envCard.addView(weatherStatusText)

        envCard.addView(sectionTitle("时段光影（读取时间 / 自选）").apply {
            textSize = 12f
            setPadding(0, 0, 0, dp(6))
        })
        val timeRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        for (tm in TimeMode.entries) {
            val tb = TextView(this).apply {
                text = tm.zhName
                textSize = 12f
                setTypeface(null, Typeface.BOLD)
                gravity = Gravity.CENTER
                setPadding(dp(4), dp(7), dp(4), dp(7))
                setOnClickListener { updateAndSave(cfg.copy(timeMode = tm)) }
            }
            timeButtons[tm] = tb
            timeRow.addView(tb, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                setMargins(dp(2), 0, dp(2), 0)
            })
        }
        envCard.addView(timeRow)

        envCard.addView(sectionTitle("天气效果（请求本地天气 / 自选）").apply {
            textSize = 12f
            setPadding(0, dp(10), 0, dp(6))
        })
        val weatherRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        for (wm in WeatherMode.entries) {
            val wb = TextView(this).apply {
                text = wm.zhName
                textSize = 12f
                setTypeface(null, Typeface.BOLD)
                gravity = Gravity.CENTER
                setPadding(dp(4), dp(7), dp(4), dp(7))
                setOnClickListener {
                    updateAndSave(cfg.copy(weatherMode = wm, snowEnabled = (wm == WeatherMode.SNOW)))
                    if (wm == WeatherMode.AUTO) {
                        WeatherRepository.maybePoll(this@MainActivity)
                    }
                }
            }
            weatherButtons[wm] = wb
            weatherRow.addView(wb, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                setMargins(dp(2), 0, dp(2), 0)
            })
        }
        envCard.addView(weatherRow)
        col.addView(envCard, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = dp(12)
        })

        // Toggles Card
        val togglesCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = paperCardBg()
            setPadding(dp(14), dp(10), dp(14), dp(10))
        }
        togglesCard.addView(sectionTitle("节日装扮与场景显示"))
        togglesCard.addView(makeSwitch("圣诞红帽毛衣 + 金铃铛", cfg.christmasOutfit) {
            updateAndSave(cfg.copy(christmasOutfit = it))
        })
        togglesCard.addView(makeSwitch("闪灯圣诞树（含礼物盒）", cfg.christmasTree) {
            updateAndSave(cfg.copy(christmasTree = it))
        })
        togglesCard.addView(makeSwitch("显示边缘草坪 / 小池塘", cfg.showGarden) {
            updateAndSave(cfg.copy(showGarden = it))
        })
        col.addView(togglesCard, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = dp(12)
        })

        // Scale & FPS Card
        val tuneCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = paperCardBg()
            setPadding(dp(14), dp(12), dp(14), dp(14))
        }
        tuneCard.addView(sectionTitle("大小、底部避让与刷新帧率"))
        tuneCard.addView(makeSlider("猫咪体型", cfg.catDp - 36, 56) { p ->
            updateAndSave(cfg.copy(catDp = 36 + p))
        })
        tuneCard.addView(makeSlider("作物/果树大小", cfg.plantDp - 14, 20) { p ->
            updateAndSave(cfg.copy(plantDp = 14 + p))
        })
        tuneCard.addView(makeSlider("草坪茂密 / 水深程度", (cfg.lawn * 100).roundToInt(), 100) { p ->
            updateAndSave(cfg.copy(lawn = p / 100f))
        })
        tuneCard.addView(makeSlider("底部手势栏避让高度 (dp)", cfg.bottomOffsetDp, 160) { p ->
            updateAndSave(cfg.copy(bottomOffsetDp = p))
        })

        tuneCard.addView(sectionTitle("刷新帧率（FPS）").apply { setPadding(0, dp(8), 0, dp(6)) })
        val fpsRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        for (fps in listOf(30, 45, 60)) {
            val fb = TextView(this).apply {
                text = "$fps FPS"
                textSize = 12.5f
                gravity = Gravity.CENTER
                setTypeface(null, Typeface.BOLD)
                setPadding(dp(8), dp(7), dp(8), dp(7))
                setOnClickListener { updateAndSave(cfg.copy(targetFps = fps)) }
            }
            fpsButtons[fps] = fb
            fpsRow.addView(fb, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                marginEnd = dp(6)
            })
        }
        tuneCard.addView(fpsRow)
        col.addView(tuneCard, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = dp(12)
        })

        root.addView(col)
        return root
    }

    private fun sectionTitle(txt: String): TextView = TextView(this).apply {
        text = txt
        textSize = 14f
        setTypeface(null, Typeface.BOLD)
        setTextColor(0xFF4A2E1E.toInt())
    }

    private fun makeSwitch(label: String, initial: Boolean, onChanged: (Boolean) -> Unit): View {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(5), 0, dp(5))
        }
        row.addView(TextView(this).apply {
            text = label
            textSize = 13.5f
            setTextColor(0xFF4A2E1E.toInt())
        }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        row.addView(Switch(this).apply {
            isChecked = initial
            setOnCheckedChangeListener { _, isChecked -> onChanged(isChecked) }
        })
        return row
    }

    private fun makeSlider(label: String, initial: Int, maxVal: Int, onSeek: (Int) -> Unit): View {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, dp(3), 0, dp(3))
        }
        box.addView(TextView(this).apply {
            text = label
            textSize = 12.5f
            setTextColor(0xFF5A4030.toInt())
        })
        box.addView(SeekBar(this).apply {
            max = maxVal
            progress = initial.coerceIn(0, maxVal)
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(seekBar: SeekBar?, progress: Int, fromUser: Boolean) {
                    if (fromUser) onSeek(progress)
                }
                override fun onStartTrackingTouch(seekBar: SeekBar?) {}
                override fun onStopTrackingTouch(seekBar: SeekBar?) {}
            })
        })
        return box
    }

    private fun updateAndSave(next: AppConfig) {
        val prev = cfg
        cfg = next
        ConfigStore.save(this, next)
        sandbox.updateConfig(next, triggerBreedSwapIfChanged = (prev.breed != next.breed))
        refreshAllControls()
    }

    private fun refreshAllControls() {
        for ((br, view) in breedButtons) {
            val sel = br == cfg.breed
            view.background = pillBg(sel)
            view.setTextColor(if (sel) Color.WHITE else 0xFF4A2E1E.toInt())
        }
        gardenModeBtn.background = pillBg(!cfg.pondMode)
        gardenModeBtn.setTextColor(if (!cfg.pondMode) Color.WHITE else 0xFF4A2E1E.toInt())
        pondModeBtn.background = pillBg(cfg.pondMode)
        pondModeBtn.setTextColor(if (cfg.pondMode) Color.WHITE else 0xFF4A2E1E.toInt())

        val allOn = cfg.enabledEdges.size == ScreenEdge.entries.size
        allEdgesBtn.background = pillBg(allOn)
        allEdgesBtn.setTextColor(if (allOn) Color.WHITE else 0xFF4A2E1E.toInt())

        for ((edge, view) in edgeButtons) {
            val sel = edge in cfg.enabledEdges
            view.background = pillBg(sel)
            view.setTextColor(if (sel) Color.WHITE else 0xFF4A2E1E.toInt())
        }
        for ((f, view) in fpsButtons) {
            val sel = f == cfg.targetFps
            view.background = pillBg(sel)
            view.setTextColor(if (sel) Color.WHITE else 0xFF4A2E1E.toInt())
        }
        for ((tm, view) in timeButtons) {
            val sel = tm == cfg.timeMode
            view.background = pillBg(sel)
            view.setTextColor(if (sel) Color.WHITE else 0xFF4A2E1E.toInt())
        }
        for ((wm, view) in weatherButtons) {
            val sel = wm == cfg.weatherMode
            view.background = pillBg(sel)
            view.setTextColor(if (sel) Color.WHITE else 0xFF4A2E1E.toInt())
        }
        val wSnap = WeatherRepository.snapshot
        refreshWeatherBtn.text = if (wSnap.fetching) "⏳ 获取中..." else "🔄 请求天气"
        refreshWeatherBtn.background = pillBg(wSnap.hasLive)
        refreshWeatherBtn.setTextColor(if (wSnap.hasLive) Color.WHITE else 0xFF4A2E1E.toInt())
        weatherStatusText.text = WeatherRepository.statusSummary(cfg.timeMode, cfg.weatherMode)
        updateOverlayUi()
    }

    private fun triggerLiveWeatherRequest() {
        updateAndSave(cfg.copy(weatherMode = WeatherMode.AUTO, snowEnabled = false))
        val hasCoarse = ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (!hasCoarse && !askedLocationPerm) {
            askedLocationPerm = true
            locationPermLauncher.launch(Manifest.permission.ACCESS_COARSE_LOCATION)
        } else {
            WeatherRepository.refresh(this, force = true)
        }
    }

    private fun updateOverlayUi() {
        val hasPerm = Settings.canDrawOverlays(this)
        val running = CatOverlayService.isRunning || (cfg.overlayEnabled && hasPerm)
        when {
            !hasPerm -> {
                statusSub.text = "支持花田种菜 / 鱼儿池塘切换与屏幕四边环绕；授予悬浮窗权限即可全局陪你！"
                overlayBtn.text = getString(R.string.overlay_need_perm)
                overlayBtn.background = pillBg(false)
                overlayBtn.setTextColor(0xFF4A2E1E.toInt())
            }
            running -> {
                statusSub.text = "悬浮小猫正在屏幕运行中（点击猫猫摸摸 / 双击返回控制台）"
                overlayBtn.text = getString(R.string.overlay_stop)
                overlayBtn.background = GradientDrawable().apply {
                    setColor(0xFFE86A60.toInt())
                    setStroke(dp(2), 0xFF4A2E1E.toInt())
                    cornerRadius = dp(20).toFloat()
                }
                overlayBtn.setTextColor(Color.WHITE)
            }
            else -> {
                statusSub.text = "已授权悬浮窗权限！开启后可贴在手机底部、顶部或左右两侧边"
                overlayBtn.text = getString(R.string.overlay_start)
                overlayBtn.background = pillBg(true)
                overlayBtn.setTextColor(Color.WHITE)
            }
        }
    }

    private fun onOverlayButtonClicked() {
        if (!Settings.canDrawOverlays(this)) {
            val intent = Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName"))
            overlayPermLauncher.launch(intent)
            return
        }
        if (CatOverlayService.isRunning) {
            cfg = cfg.copy(overlayEnabled = false)
            ConfigStore.save(this, cfg)
            CatOverlayService.stop(this)
            updateOverlayUi()
        } else {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
                ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
            ) {
                pendingAutoStartOverlay = true
                notifPermLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            } else {
                startGlobalOverlay()
            }
        }
    }

    private fun startGlobalOverlay() {
        cfg = cfg.copy(overlayEnabled = true)
        ConfigStore.save(this, cfg)
        CatOverlayService.start(this)
        updateOverlayUi()
    }
}
