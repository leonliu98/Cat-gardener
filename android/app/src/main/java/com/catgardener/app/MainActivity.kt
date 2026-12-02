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
import com.catgardener.app.model.AppConfig
import com.catgardener.app.model.CatBreed
import com.catgardener.app.model.ConfigStore
import com.catgardener.app.model.DockMode
import com.catgardener.app.overlay.CatOverlayService
import com.catgardener.app.ui.GardenSandboxView
import kotlin.math.roundToInt

class MainActivity : AppCompatActivity() {

    private lateinit var cfg: AppConfig
    private lateinit var sandbox: GardenSandboxView
    private lateinit var overlayBtn: TextView
    private lateinit var statusSub: TextView
    private val breedButtons = HashMap<CatBreed, TextView>()
    private val fpsButtons = HashMap<Int, TextView>()
    private val dockButtons = HashMap<DockMode, TextView>()
    private var pendingAutoStartOverlay = false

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

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        cfg = ConfigStore.load(this)
        setContentView(buildContentView())
        sandbox.updateConfig(cfg, triggerBreedSwapIfChanged = false)
        refreshAllControls()

        if (cfg.overlayEnabled && Settings.canDrawOverlays(this) && !CatOverlayService.isRunning) {
            CatOverlayService.start(this)
        }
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
            text = "小猫园丁 · Android 桌面小猫"
            textSize = 19f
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
            setPadding(dp(14), dp(12), dp(14), dp(12))
            setOnClickListener { onOverlayButtonClicked() }
        }
        heroCard.addView(overlayBtn)

        // Quick demo buttons for instant delight inside Sandbox
        val demoRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(10), 0, 0)
        }
        for ((lbl, act) in listOf("🌰 立刻施肥" to "fertilize", "🍎 立刻摇果" to "harvest")) {
            val btn = TextView(this).apply {
                text = lbl
                textSize = 12.5f
                setTypeface(null, Typeface.BOLD)
                setTextColor(0xFF4A2E1E.toInt())
                gravity = Gravity.CENTER
                background = pillBg(false)
                setPadding(dp(10), dp(7), dp(10), dp(7))
                setOnClickListener { sandbox.forceDemoAction(act) }
            }
            val lp = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                setMargins(dp(4), 0, dp(4), 0)
            }
            demoRow.addView(btn, lp)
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
                setOnClickListener {
                    updateAndSave(cfg.copy(breed = br))
                }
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

        // Toggles Card (Xmas + Garden)
        val togglesCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = paperCardBg()
            setPadding(dp(14), dp(10), dp(14), dp(10))
        }
        togglesCard.addView(sectionTitle("节日装扮与窗台显示"))
        togglesCard.addView(makeSwitch("圣诞红帽毛衣 + 金铃铛", cfg.christmasOutfit) {
            updateAndSave(cfg.copy(christmasOutfit = it))
        })
        togglesCard.addView(makeSwitch("闪灯圣诞树（含礼物盒）", cfg.christmasTree) {
            updateAndSave(cfg.copy(christmasTree = it))
        })
        togglesCard.addView(makeSwitch("冬日飘雪与草顶积雪", cfg.snowEnabled) {
            updateAndSave(cfg.copy(snowEnabled = it))
        })
        togglesCard.addView(makeSwitch("显示动态可压草坪与作物", cfg.showGarden) {
            updateAndSave(cfg.copy(showGarden = it))
        })
        col.addView(togglesCard, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = dp(12)
        })

        // Scale, Dock & FPS Card
        val tuneCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = paperCardBg()
            setPadding(dp(14), dp(12), dp(14), dp(14))
        }
        tuneCard.addView(sectionTitle("悬浮窗位置与大小微调"))

        val dockRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(8), 0, dp(10))
        }
        for (dm in DockMode.entries) {
            val b = TextView(this).apply {
                text = dm.zhName
                textSize = 12f
                gravity = Gravity.CENTER
                setTypeface(null, Typeface.BOLD)
                setPadding(dp(8), dp(8), dp(8), dp(8))
                setOnClickListener { updateAndSave(cfg.copy(dockMode = dm)) }
            }
            dockButtons[dm] = b
            dockRow.addView(b, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                marginEnd = dp(6)
            })
        }
        tuneCard.addView(dockRow)

        tuneCard.addView(makeSlider("猫咪体型", cfg.catDp - 36, 56) { p ->
            updateAndSave(cfg.copy(catDp = 36 + p))
        })
        tuneCard.addView(makeSlider("作物/果树大小", cfg.plantDp - 14, 20) { p ->
            updateAndSave(cfg.copy(plantDp = 14 + p))
        })
        tuneCard.addView(makeSlider("草坪茂密程度", (cfg.lawn * 100).roundToInt(), 100) { p ->
            updateAndSave(cfg.copy(lawn = p / 100f))
        })
        tuneCard.addView(makeSlider("屏幕底部避让高度 (dp)", cfg.bottomOffsetDp, 160) { p ->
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
        for ((dm, view) in dockButtons) {
            val sel = dm == cfg.dockMode
            view.background = pillBg(sel)
            view.setTextColor(if (sel) Color.WHITE else 0xFF4A2E1E.toInt())
        }
        for ((f, view) in fpsButtons) {
            val sel = f == cfg.targetFps
            view.background = pillBg(sel)
            view.setTextColor(if (sel) Color.WHITE else 0xFF4A2E1E.toInt())
        }
        updateOverlayUi()
    }

    private fun updateOverlayUi() {
        val hasPerm = Settings.canDrawOverlays(this)
        val running = CatOverlayService.isRunning || cfg.overlayEnabled && hasPerm
        when {
            !hasPerm -> {
                statusSub.text = "当前仅在下方试玩；点击按钮授予「悬浮窗权限」即可在任何 App 上方养猫！"
                overlayBtn.text = getString(R.string.overlay_need_perm)
                overlayBtn.background = pillBg(false)
                overlayBtn.setTextColor(0xFF4A2E1E.toInt())
            }
            running -> {
                statusSub.text = "悬浮小猫正在屏幕运行中（点击猫猫摸摸 / 双击猫猫返回设置）"
                overlayBtn.text = getString(R.string.overlay_stop)
                overlayBtn.background = GradientDrawable().apply {
                    setColor(0xFFE86A60.toInt())
                    setStroke(dp(2), 0xFF4A2E1E.toInt())
                    cornerRadius = dp(20).toFloat()
                }
                overlayBtn.setTextColor(Color.WHITE)
            }
            else -> {
                statusSub.text = "已授权悬浮窗权限！开启后可在手机桌面与任意应用上方陪伴你"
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
