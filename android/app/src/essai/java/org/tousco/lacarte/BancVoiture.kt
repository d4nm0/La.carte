package org.tousco.lacarte

import android.app.Activity
import android.content.Intent
import android.graphics.Rect
import android.os.Bundle
import android.util.Log
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.widget.FrameLayout
import org.json.JSONObject
import org.tousco.lacarte.voiture.PageVoiture

/** Joue le rôle de l'écran d'une voiture (800 x 480) : reçoit les ordres par adb, écrit les réponses au journal. */
class BancVoiture : Activity(), SurfaceHolder.Callback {
    private lateinit var page: PageVoiture

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        page = PageVoiture(applicationContext) { m -> if (m.optString("a") == "vetape") m.put("i", m.optString("i").length); m.optJSONObject("I")?.let { m.put("I", it.length()) }; Log.i("Carte", "voiture : ${m.toString().take(3500)}") }
        page.nuit(false)
        val v = SurfaceView(this); v.holder.setFixedSize(800, 480); v.holder.addCallback(this)
        setContentView(FrameLayout(this).apply { addView(v, FrameLayout.LayoutParams(-1, -1)) })
    }
    override fun onNewIntent(i: Intent) {
        super.onNewIntent(i)
        val o = JSONObject(i.getStringExtra("ordre") ?: return)
        if (o.optString("f") == "vnuit") page.nuit(o.getBoolean("v")) else page.ordre(o.getString("f")) { o.keys().forEach { if (it != "f") put(it, o.get(it)) } }
    }
    override fun surfaceCreated(h: SurfaceHolder) {}
    override fun surfaceChanged(h: SurfaceHolder, f: Int, l: Int, ht: Int) { page.surface(h.surface, l, ht, 160); page.zone(Rect(0, 60, 730, 480)) }
    override fun surfaceDestroyed(h: SurfaceHolder) = page.lache()
    override fun onDestroy() { page.ferme(); super.onDestroy() }
}
