package org.tousco.lacarte

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.webkit.GeolocationPermissions
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.JavaScriptReplyProxy
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import org.json.JSONObject

/** Affiche la carte en ligne et lui prête la voix, la position et les fichiers du téléphone. */
class MainActivity : Activity() {
    private lateinit var cadre: FrameLayout
    private lateinit var page: WebView
    private lateinit var panne: View
    private var fil: JavaScriptReplyProxy? = null
    private var rate = false
    private var aGuider: JSONObject? = null
    private var positionDemandee: Pair<String, GeolocationPermissions.Callback>? = null
    private var choixFichier: ValueCallback<Array<Uri>>? = null
    private var aEcrire = ""
    private var cible = SITE
    private var enDemenagement = false
    @Volatile private var aEmporter = "{}"
    private val reglages by lazy { getSharedPreferences("carte", MODE_PRIVATE) }
    private val versMoi: (JSONObject) -> Unit = { o -> fil?.postMessage(o.toString()) }
    private val appli get() = application as Appli

    /** Installée par le Play Store : c'est lui qui met à jour, la page ne propose alors aucun fichier. */
    private fun duPlay() = runCatching {
        if (Build.VERSION.SDK_INT >= 30) packageManager.getInstallSourceInfo(packageName).installingPackageName
        else @Suppress("DEPRECATION") packageManager.getInstallerPackageName(packageName)
    }.getOrNull() == "com.android.vending"

    override fun onCreate(etat: Bundle?) {
        super.onCreate(etat)
        WindowCompat.setDecorFitsSystemWindows(window, false)
        if (Build.VERSION.SDK_INT < 35) @Suppress("DEPRECATION") { window.statusBarColor = Color.TRANSPARENT; window.navigationBarColor = Color.TRANSPARENT }
        cadre = FrameLayout(this)
        setContentView(cadre)
        ViewCompat.setOnApplyWindowInsetsListener(cadre) { v, x ->
            val b = x.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout() or WindowInsetsCompat.Type.ime())
            v.setPadding(b.left, b.top, b.right, b.bottom)
            WindowInsetsCompat.CONSUMED
        }
        couleurs()
        cible = adresse(intent) ?: SITE
        enDemenagement = !reglages.getBoolean("demenage", false) && WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)
        ouvrePage(if (enDemenagement) LECTURE else cible)
        if (enDemenagement) page.postDelayed({ if (enDemenagement) { Log.w("Carte", "données de l'ancienne adresse non lues"); entre() } }, 6000)
        verifieMoteur()
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(0) { retour() }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun ouvrePage(url: String) {
        cadre.removeAllViews()
        fil = null; rate = false
        page = WebView(this)
        WebView.setWebContentsDebuggingEnabled(BuildConfig.ESSAI)
        page.setBackgroundColor(getColor(R.color.fond))
        page.settings.apply {
            javaScriptEnabled = true
            // la page sait ainsi proposer une version plus récente
            userAgentString = "${userAgentString} LaCarte/${packageManager.getPackageInfo(packageName, 0).let { androidx.core.content.pm.PackageInfoCompat.getLongVersionCode(it) }}${if (duPlay()) " Play" else ""} $PARLE"
            domStorageEnabled = true
            setGeolocationEnabled(true)
            allowFileAccess = false
            allowContentAccess = false
        }
        // garde le calcul du trajet actif quand la page n'est plus à l'écran
        page.setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, false)
        page.webViewClient = Client()
        page.webChromeClient = Chrome()
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
            WebViewCompat.addWebMessageListener(page, "CarteAppli", if (enDemenagement) setOf(ORIGINE, ANCIENNE) else setOf(ORIGINE)) { _, m, source, principale, reponse ->
                if (enDemenagement) { if (principale) runCatching { emporte(source.toString().trimEnd('/'), JSONObject(m.data ?: "{}")) }.onFailure { Log.w("Carte", "déménagement", it); entre() } }
                else if (principale) { fil = reponse; runCatching { recu(JSONObject(m.data ?: "{}")) }.onFailure { Log.w("Carte", "message", it) } }
            }
        }
        panne = ecranPanne()
        cadre.addView(page, FrameLayout.LayoutParams(-1, -1))
        cadre.addView(panne, FrameLayout.LayoutParams(-1, -1))
        page.loadUrl(url)
    }

    /* ---------- Changement d'adresse du site : favoris et réglages sont liés à l'adresse, on les recopie une fois ---------- */

    private fun emporte(source: String, m: JSONObject) {
        when (m.optString("a")) {
            "demenage" -> if (source == ANCIENNE) {
                val d = m.getJSONObject("d")
                Log.i("Carte", "ancienne adresse : ${d.length()} réglages")
                if (d.length() == 0) { reglages.edit().putBoolean("demenage", true).apply(); entre() }
                else { aEmporter = d.toString().replace("<", "\\u003c"); page.loadUrl(ECRITURE) }
            }
            "demenageFini" -> if (source == ORIGINE) { reglages.edit().putBoolean("demenage", true).apply(); aEmporter = "{}"; entre() }
        }
    }

    private fun entre() { enDemenagement = false; fil = null; page.loadUrl(cible) }

    /** La page a besoin d'un moteur web récent, mis à jour par le Play Store et non par Android. */
    private fun verifieMoteur() {
        val p = WebViewCompat.getCurrentWebViewPackage(this) ?: return
        val v = p.versionName?.substringBefore('.')?.toIntOrNull() ?: return
        if (v >= MOTEUR && WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) return
        AlertDialog.Builder(this).setTitle(dit(R.string.m_titre))
            .setMessage(dit(R.string.m_texte, v, MOTEUR))
            .setPositiveButton(dit(R.string.m_oui)) { _, _ -> lance(Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=${p.packageName}"))) }
            .setNegativeButton(dit(R.string.m_non), null).show()
    }

    /* ---------- Messages de la page ---------- */

    private fun recu(m: JSONObject) {
        when (m.optString("a")) {
            "parle" -> appli.voix.dit(m.getString("t"), m.optString("l"))
            "langue" -> if (Langue.note(this, m.optString("l"))) Widgets.change(applicationContext)
            "tais" -> appli.voix.tais()
            "guide" -> guide(m)
            "etape" -> if (GuidageService.ouvert) startService(GuidageService.intention(this, GuidageService.ETAPE)
                .putExtra("d", m.optString("d")).putExtra("t", m.optString("t")).putExtra("r", m.optString("r")))
            "arrive" -> { veille(false); if (GuidageService.ouvert) startService(GuidageService.intention(this, GuidageService.ARRIVE)) }
            "fin" -> finGuidage()
            "widget" -> Widgets.recoit(applicationContext, m)
            "poseWidget" -> if (!Widgets.pose(this, m.optString("w"))) Toast.makeText(this, dit(R.string.poser), Toast.LENGTH_LONG).show()
            "clavier" -> clavier(6)
            "partage" -> startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain")
                .putExtra(Intent.EXTRA_SUBJECT, m.optString("n")).putExtra(Intent.EXTRA_TEXT, m.getString("u")), null))
            "fichier" -> {
                aEcrire = m.getString("t")
                lance(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE, m.optString("n", "ma-carte.geojson")), R_ECRIRE)
            }
        }
    }

    /** Ouvre le clavier ; au retour dans l'application, la fenêtre n'est pas toujours prête du premier coup. */
    private fun clavier(essais: Int) {
        page.requestFocus()
        page.postDelayed({
            if (isDestroyed || ViewCompat.getRootWindowInsets(cadre)?.isVisible(WindowInsetsCompat.Type.ime()) == true) return@postDelayed
            if (hasWindowFocus()) getSystemService(InputMethodManager::class.java).showSoftInput(page, 0)
            if (essais > 1) clavier(essais - 1)
        }, 250)
    }

    private fun guide(m: JSONObject) {
        val manque = buildList {
            if (!permis(Manifest.permission.ACCESS_FINE_LOCATION)) { add(Manifest.permission.ACCESS_FINE_LOCATION); add(Manifest.permission.ACCESS_COARSE_LOCATION) }
            if (Build.VERSION.SDK_INT >= 33 && !permis(Manifest.permission.POST_NOTIFICATIONS) && aGuider == null) add(Manifest.permission.POST_NOTIFICATIONS)
        }
        if (manque.isNotEmpty() && aGuider == null) { aGuider = m; requestPermissions(manque.toTypedArray(), R_GUIDE); return }
        aGuider = null
        if (!permis(Manifest.permission.ACCESS_FINE_LOCATION)) {
            versMoi(JSONObject().put("k", "gps").put("e", dit(R.string.g_exacte)))
            return
        }
        veille(true)
        appli.prendGuide(versMoi)
        startForegroundService(GuidageService.intention(this, GuidageService.DEBUT).putExtra("n", m.optString("n")))
    }

    private fun finGuidage() {
        aGuider = null
        veille(false)
        // la voiture guide peut-être à sa place : ne couper que son propre guidage
        if (!appli.rendGuide(versMoi)) return
        appli.voix.tais()
        stopService(Intent(this, GuidageService::class.java))
    }

    private fun veille(oui: Boolean) =
        if (oui) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

    private fun permis(p: String) = checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

    override fun onRequestPermissionsResult(code: Int, p: Array<out String>, r: IntArray) {
        when (code) {
            R_GUIDE -> aGuider?.let { guide(it) }
            R_POSITION -> positionDemandee?.let { (o, c) -> positionDemandee = null; c.invoke(o, permis(Manifest.permission.ACCESS_COARSE_LOCATION), false) }
        }
    }

    /* ---------- Page web ---------- */

    private inner class Client : WebViewClient() {
        override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean {
            if (!r.isForMainFrame || r.url.toString().startsWith(SITE)) return false
            if (r.url.scheme in setOf("https", "http", "tel", "mailto", "geo", "sms"))
                lance(Intent(if (r.url.scheme == "tel") Intent.ACTION_DIAL else Intent.ACTION_VIEW, r.url).apply { if (scheme == "geo") `package` = null })
            return true
        }

        /** Deux pages locales, jamais demandées au réseau : l'une lit à l'ancienne adresse, l'autre écrit à la nouvelle. */
        override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse? {
            val js = when (r.url.toString()) {
                LECTURE -> "const o={};for(const k of Object.keys(localStorage))if(/^(carte\\.|champi-)/.test(k))o[k]=localStorage.getItem(k);CarteAppli.postMessage(JSON.stringify({a:'demenage',d:o}))"
                ECRITURE -> "const o=$aEmporter;for(const k in o)if(localStorage.getItem(k)===null)localStorage.setItem(k,o[k]);CarteAppli.postMessage(JSON.stringify({a:'demenageFini'}))"
                else -> return null
            }
            return WebResourceResponse("text/html", "utf-8", "<!doctype html><meta charset=utf-8><script>$js</script>".byteInputStream())
        }

        override fun onReceivedError(v: WebView, r: WebResourceRequest, e: WebResourceError) {
            if (r.isForMainFrame) { rate = true; panne.visibility = View.VISIBLE; Log.w("Carte", "page : ${e.errorCode} ${e.description}") }
        }

        override fun onPageFinished(v: WebView, u: String) { if (!rate) panne.visibility = View.GONE }

        override fun onRenderProcessGone(v: WebView, d: RenderProcessGoneDetail): Boolean {
            Log.w("Carte", "page arrêtée par le système, relance")
            finGuidage(); cadre.removeAllViews(); v.destroy(); ouvrePage(SITE)
            return true
        }
    }

    private inner class Chrome : WebChromeClient() {
        override fun onGeolocationPermissionsShowPrompt(origine: String, c: GeolocationPermissions.Callback) {
            if (origine.trimEnd('/') != ORIGINE) return c.invoke(origine, false, false)
            if (permis(Manifest.permission.ACCESS_COARSE_LOCATION)) return c.invoke(origine, true, false)
            positionDemandee = origine to c
            requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION), R_POSITION)
        }

        override fun onShowFileChooser(v: WebView, c: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
            choixFichier?.onReceiveValue(null)
            choixFichier = c
            if (!lance(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), R_LIRE)) { choixFichier = null; return false }
            return true
        }
    }

    private fun lance(i: Intent, code: Int = -1): Boolean = try {
        if (code < 0) startActivity(i) else startActivityForResult(i, code); true
    } catch (e: Exception) {
        Toast.makeText(this, dit(R.string.aucune_appli), Toast.LENGTH_SHORT).show(); false
    }

    @Deprecated("Suffisant ici, sans dépendance de plus")
    override fun onActivityResult(code: Int, res: Int, d: Intent?) {
        val u = d?.data?.takeIf { res == RESULT_OK }
        when (code) {
            R_LIRE -> { choixFichier?.onReceiveValue(u?.let { arrayOf(it) }); choixFichier = null }
            R_ECRIRE -> {
                if (u != null) Toast.makeText(this, try {
                    contentResolver.openOutputStream(u, "wt")!!.use { it.write(aEcrire.toByteArray()) }; dit(R.string.enregistre)
                } catch (e: Exception) { Log.w("Carte", "écriture", e); dit(R.string.pas_enregistre) }, Toast.LENGTH_SHORT).show()
                aEcrire = ""
            }
        }
    }

    /* ---------- Liens reçus d'autres applications ---------- */

    override fun onNewIntent(i: Intent) {
        super.onNewIntent(i)
        val u = adresse(i) ?: return
        if (enDemenagement) cible = u else if (fil != null) versMoi(JSONObject().put("k", "lien").put("u", u)) else page.loadUrl(u)
    }

    private fun adresse(i: Intent?): String? {
        val d = i?.data?.takeIf { i.action == Intent.ACTION_VIEW } ?: return null
        if (d.toString().startsWith(SITE)) return d.toString()
        if (d.toString().startsWith(ANCIEN_SITE)) return SITE + d.toString().removePrefix(ANCIEN_SITE)
        if (d.scheme != "geo") return null
        return lienGeo(d.schemeSpecificPart.orEmpty())
    }

    /* ---------- Écran ---------- */

    @SuppressLint("GestureBackNavigation")
    @Deprecated("Utilisée avant Android 13")
    override fun onBackPressed() = retour()

    private fun retour() {
        page.evaluateJavascript("window.__retour?window.__retour():false") { if (it != "true") moveTaskToBack(true) }
    }

    override fun onConfigurationChanged(c: Configuration) { super.onConfigurationChanged(c); couleurs() }

    private fun couleurs() {
        cadre.setBackgroundColor(getColor(R.color.fond))
        val clair = resources.getBoolean(R.bool.clair)
        WindowCompat.getInsetsController(window, cadre).apply { isAppearanceLightStatusBars = clair; isAppearanceLightNavigationBars = clair }
    }

    private fun ecranPanne(): View = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; visibility = View.GONE
        setBackgroundColor(getColor(R.color.fond)); isClickable = true
        val m = (24 * resources.displayMetrics.density).toInt(); setPadding(m, m, m, m)
        addView(TextView(context).apply { text = context.dit(R.string.panne); textSize = 18f; gravity = Gravity.CENTER; setPadding(0, 0, 0, m) })
        addView(Button(context).apply { text = context.dit(R.string.reessayer); setOnClickListener { rate = false; page.loadUrl(SITE) } }, LinearLayout.LayoutParams(-2, -2))
    }

    override fun onDestroy() {
        finGuidage()
        cadre.removeAllViews(); page.destroy()
        super.onDestroy()
    }

    companion object {
        const val ORIGINE = "https://carte.tousco.org"
        const val SITE = "$ORIGINE/"
        const val ANCIENNE = "https://www.danmonceau.fr"
        const val ANCIEN_SITE = "$ANCIENNE/La.carte/"
        private const val LECTURE = "$ANCIENNE/demenage-appli"
        private const val ECRITURE = "${SITE}demenage-appli"
        private const val MOTEUR = 100
        /** Dit à la page que la voix suit la langue du texte ; sans ce mot, elle se tait en anglais. */
        const val PARLE = "VoixLangue"
        private const val R_GUIDE = 1; private const val R_POSITION = 2; private const val R_LIRE = 3; private const val R_ECRIRE = 4

        /** geo:47.99,2.73?z=16, geo:0,0?q=47.99,2.73(Nom) ou geo:0,0?q=adresse */
        fun lienGeo(s: String): String? {
            val base = s.substringBefore('?')
            val q = s.substringAfter('?', "").split('&').firstOrNull { it.startsWith("q=") }?.drop(2)?.replace('+', ' ')?.trim()
            val pt = Regex("""^(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)(?:\((.*)\))?""")
            val p = q?.let { pt.find(it) } ?: if (q.isNullOrEmpty()) pt.find(base) else null
            val u = Uri.parse(SITE).buildUpon()
            if (p != null) { u.appendQueryParameter("point", "${p.groupValues[1]},${p.groupValues[2]}"); if (p.groupValues[3].isNotEmpty()) u.appendQueryParameter("nom", p.groupValues[3]) }
            else if (!q.isNullOrEmpty()) u.appendQueryParameter("cherche", q)
            else return null
            return u.build().toString()
        }
    }
}
