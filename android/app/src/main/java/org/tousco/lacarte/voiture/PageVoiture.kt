package org.tousco.lacarte.voiture

import android.annotation.SuppressLint
import android.app.Presentation
import android.content.Context
import android.content.Intent
import android.content.MutableContextWrapper
import android.graphics.Color
import android.graphics.Rect
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.Surface
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.GeolocationPermissions
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.webkit.JavaScriptReplyProxy
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import org.json.JSONObject
import org.tousco.lacarte.Appli
import org.tousco.lacarte.BuildConfig
import org.tousco.lacarte.GuidageService
import org.tousco.lacarte.Langue
import org.tousco.lacarte.MainActivity
import org.tousco.lacarte.Widgets

/**
 * La Carte dessinée sur l'écran de la voiture : une page web sans bouton, posée sur la surface fournie par la voiture.
 * Ne dépend pas d'Android Auto, pour pouvoir être essayée seule.
 */
class PageVoiture(private val ctx: Context, private val ecoute: (JSONObject) -> Unit) {
    private val appli = ctx.applicationContext as Appli
    private val fil = Handler(Looper.getMainLooper())
    private val habit = MutableContextWrapper(ctx)
    private var page: WebView? = null
    private var pont: JavaScriptReplyProxy? = null
    private var ecran: VirtualDisplay? = null
    private var vue: Presentation? = null
    private var densite = 1f
    private var marges = Rect()
    private var taille = 0 to 0
    private var nuit = false
    private var nuitPage = false
    private var essaisReseau = 0
    private val attente = ArrayDeque<JSONObject>()

    var prete = false; private set
    var guide = false; private set
    val image: WebView? get() = page

    private val versMoi: (JSONObject) -> Unit = { o ->
        envoie(o)
    }

    /* ---------- Surface ---------- */

    /** Essai seulement : 1 = ancienne méthode, un écran neuf à chaque surface. */
    var methode = 0

    /**
     * La voiture redonne une surface à chaque changement de disposition (carte seule, carte et musique…).
     * On garde le même écran virtuel et on le redimensionne : déplacée sur un écran neuf, la page peut garder une mauvaise densité.
     */
    fun surface(s: Surface, l: Int, h: Int, dpi: Int) {
        val garde = ecran
        if (methode == 0 && garde != null) {
            densite = dpi / 160f; taille = l to h
            garde.resize(l, h, dpi); garde.surface = s
            if (vue?.isShowing != true) montre(garde)
            if (prete) envoieZone(); controle()
            return
        }
        libere()
        densite = dpi / 160f; taille = l to h
        val e = ctx.getSystemService(DisplayManager::class.java).createVirtualDisplay("La Carte", l, h, dpi, s, 0) ?: return
        ecran = e
        montre(e); controle()
    }

    private fun montre(e: VirtualDisplay) {
        page?.let { (it.parent as? ViewGroup)?.removeView(it) }
        vue?.dismiss(); vue = null
        val p = Presentation(ctx, e.display)
        habit.baseContext = p.context
        val w = page ?: ouvre()
        p.setContentView(w, ViewGroup.LayoutParams(-1, -1))
        p.window?.setFlags(WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED, WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED)
        try { p.show(); vue = p } catch (x: WindowManager.InvalidDisplayException) { Log.w("Carte", "écran de voiture perdu", x) }
    }

    /** La voiture reprend sa surface : l'écran virtuel reste, sans rien afficher. */
    fun lache() { if (methode == 0) ecran?.surface = null else libere() }

    private fun libere() {
        page?.let { (it.parent as? ViewGroup)?.removeView(it) }
        vue?.dismiss(); vue = null
        ecran?.release(); ecran = null
    }

    /** Largeur que la page croit avoir, comparée à celle de la surface. */
    fun mesure(suite: (Float, String) -> Unit) {
        val w = page ?: return
        w.evaluateJavascript("innerWidth+'x'+innerHeight+'@'+devicePixelRatio") { r ->
            val t = r.trim('"'); val x = t.substringBefore('x').toFloatOrNull() ?: return@evaluateJavascript
            if (x > 0) suite(taille.first / densite / x, "$t vue ${w.width}x${w.height} surface ${taille.first}x${taille.second}@$densite")
        }
    }

    private fun controle() {
        fil.postDelayed({ mesure { k, t -> if (k < .9f || k > 1.1f) Log.w("Carte", "voiture, taille : rapport $k, $t") } }, 2000)
    }

    /** Zone toujours visible, donnée par la voiture : la carte se centre dedans. */
    fun zone(r: Rect) {
        if (r.isEmpty) return
        marges = Rect(r); if (prete) envoieZone()
    }

    private fun envoieZone() {
        val r = marges; if (r.isEmpty) return
        val d = densite
        ordre("marges") {
            put("l", (r.left / d).toInt()); put("t", (r.top / d).toInt())
            put("r", ((taille.first - r.right) / d).toInt().coerceAtLeast(0)); put("b", ((taille.second - r.bottom) / d).toInt().coerceAtLeast(0))
        }
    }

    fun nuit(oui: Boolean) {
        nuit = oui
        if (page == null || oui == nuitPage) { ordre("nuit") { put("v", oui) }; return }
        // pendant le guidage on assombrit sans recharger ; sinon on reprend la carte prévue pour la nuit
        if (guide) ordre("nuit") { put("v", oui) } else charge()
    }

    /* ---------- Page ---------- */

    @SuppressLint("SetJavaScriptEnabled")
    private fun ouvre(): WebView {
        WebView.setWebContentsDebuggingEnabled(BuildConfig.ESSAI)
        val w = WebView(habit)
        page = w
        w.setBackgroundColor(if (nuit) Color.rgb(20, 25, 37) else Color.rgb(233, 237, 242))
        w.isVerticalScrollBarEnabled = false; w.isHorizontalScrollBarEnabled = false
        w.settings.apply {
            javaScriptEnabled = true; domStorageEnabled = true; setGeolocationEnabled(true)
            allowFileAccess = false; allowContentAccess = false
            userAgentString = "$userAgentString ${MainActivity.PARLE}"
        }
        w.setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, false)
        w.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest) = r.isForMainFrame && !r.url.toString().startsWith(MainActivity.SITE)
            override fun onReceivedError(v: WebView, r: WebResourceRequest, e: WebResourceError) {
                if (!r.isForMainFrame) return
                Log.w("Carte", "voiture, page : ${e.errorCode} ${e.description}")
                ecoute(JSONObject().put("a", "vpanne"))
                fil.postDelayed({ if (!prete && page === v) charge() }, (3000L * ++essaisReseau).coerceAtMost(30_000))
            }
            override fun onRenderProcessGone(v: WebView, d: RenderProcessGoneDetail): Boolean {
                Log.w("Carte", "voiture : page arrêtée par le système, relance")
                finGuide(); prete = false; pont = null
                (v.parent as? ViewGroup)?.removeView(v); v.destroy(); page = null
                ecoute(JSONObject().put("a", "vfin"))
                vue?.setContentView(ouvre(), ViewGroup.LayoutParams(-1, -1))
                return true
            }
        }
        w.webChromeClient = object : WebChromeClient() {
            override fun onGeolocationPermissionsShowPrompt(o: String, c: GeolocationPermissions.Callback) =
                c.invoke(o, o.trimEnd('/') == MainActivity.ORIGINE && permis(ctx), false)
        }
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER))
            WebViewCompat.addWebMessageListener(w, "CarteAppli", setOf(MainActivity.ORIGINE)) { _, m, _, principale, reponse ->
                if (principale) { pont = reponse; runCatching { recu(JSONObject(m.data ?: "{}")) }.onFailure { Log.w("Carte", "voiture, message", it) } }
            }
        charge()
        return w
    }

    private fun charge() {
        prete = false; pont = null; nuitPage = nuit
        page?.loadUrl("${MainActivity.SITE}?voiture=${if (nuit) "nuit" else "jour"}")
    }

    fun envoie(o: JSONObject) {
        val p = pont
        if (p != null) p.postMessage(o.toString()) else if (o.optString("k") == "v") { attente.addLast(o); if (attente.size > 20) attente.removeFirst() }
    }

    fun ordre(f: String, x: JSONObject.() -> Unit = {}) {
        val o = JSONObject().put("k", "v").put("f", f).apply(x)
        if (prete) envoie(o) else if (f !in ETATS) attente.addLast(o)
    }

    private fun recu(m: JSONObject) {
        when (m.optString("a")) {
            "vpret" -> {
                prete = true; essaisReseau = 0
                envoieZone(); if (nuit != nuitPage) ordre("nuit") { put("v", nuit) }
                while (attente.isNotEmpty()) envoie(attente.removeFirst())
                ecoute(m)
            }
            "parle" -> { appli.voix.dit(m.getString("t"), m.optString("l")); ecoute(m) }
            "langue" -> { if (Langue.note(ctx, m.optString("l"))) Widgets.change(ctx.applicationContext); ecoute(m) }
            "tais" -> appli.voix.tais()
            "guide" -> {
                guide = true; appli.prendGuide(versMoi)
                try { ctx.startForegroundService(GuidageService.intention(ctx, GuidageService.DEBUT).putExtra("n", m.optString("n"))) }
                catch (e: Exception) { Log.w("Carte", "voiture : service de position refusé", e) }
                ecoute(m)
            }
            "etape" -> if (GuidageService.ouvert) runCatching { ctx.startService(GuidageService.intention(ctx, GuidageService.ETAPE)
                .putExtra("d", m.optString("d")).putExtra("t", m.optString("t")).putExtra("r", m.optString("r"))) }
            "arrive" -> { if (GuidageService.ouvert) runCatching { ctx.startService(GuidageService.intention(ctx, GuidageService.ARRIVE)) }; ecoute(m) }
            "fin" -> finGuide()
            else -> ecoute(m)
        }
    }

    private fun finGuide() {
        guide = false
        if (appli.rendGuide(versMoi)) { appli.voix.tais(); ctx.stopService(Intent(ctx, GuidageService::class.java)) }
    }

    fun ferme() {
        finGuide()
        libere()
        page?.destroy(); page = null; pont = null; prete = false
        fil.removeCallbacksAndMessages(null)
    }

    /* ---------- Gestes ---------- */

    fun glisse(dx: Float, dy: Float) = ordre("pan") { put("x", (dx / densite).toDouble()); put("y", (dy / densite).toDouble()) }
    fun echelle(x: Float, y: Float, s: Float) {
        if (s <= 0f) return
        ordre("echelle") { put("x", ((if (x < 0) taille.first / 2f else x) / densite).toDouble()); put("y", ((if (y < 0) taille.second / 2f else y) / densite).toDouble()); put("s", s.toDouble()) }
    }

    companion object {
        /** Ordres sans intérêt une fois la page rechargée. */
        private val ETATS = setOf("marges", "nuit", "zoom", "pan", "echelle", "recentre")
        fun permis(c: Context) = c.checkSelfPermission(android.Manifest.permission.ACCESS_FINE_LOCATION) == android.content.pm.PackageManager.PERMISSION_GRANTED
    }
}
