package org.tousco.lacarte.voiture

import android.content.Intent
import android.content.res.Configuration
import android.graphics.Rect
import android.util.Log
import androidx.car.app.AppManager
import androidx.car.app.CarAppService
import androidx.car.app.CarContext
import androidx.car.app.CarToast
import androidx.car.app.Screen
import androidx.car.app.ScreenManager
import androidx.car.app.Session
import androidx.car.app.SessionInfo
import androidx.car.app.SurfaceCallback
import androidx.car.app.SurfaceContainer
import androidx.car.app.model.Alert
import androidx.car.app.model.CarText
import androidx.car.app.navigation.NavigationManager
import androidx.car.app.navigation.NavigationManagerCallback
import androidx.car.app.validation.HostValidator
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import org.json.JSONObject
import org.tousco.lacarte.Appli
import org.tousco.lacarte.BuildConfig
import org.tousco.lacarte.MainActivity
import org.tousco.lacarte.R
import org.tousco.lacarte.dit

/** Point d'entrée d'Android Auto. */
class VoitureService : CarAppService() {
    override fun createHostValidator(): HostValidator =
        if (BuildConfig.ESSAI) HostValidator.ALLOW_ALL_HOSTS_VALIDATOR
        else HostValidator.Builder(applicationContext).addAllowedHosts(androidx.car.app.R.array.hosts_allowlist_sample).build()

    override fun onCreateSession(sessionInfo: SessionInfo): Session = VoitureSession()
}

/** Une connexion à la voiture : la carte, le guidage en cours, et ce que les écrans affichent. */
class VoitureSession : Session(), DefaultLifecycleObserver, SurfaceCallback {
    lateinit var page: PageVoiture; private set
    private val appli get() = carContext.applicationContext as Appli
    private val navigation get() = carContext.getCarService(NavigationManager::class.java)
    private var alerte = 0

    /** Dernier état reçu de la page. */
    var lieux: List<Lieu> = emptyList(); private set
    var trajet = Trajet(); private set
    var etape: Etape? = null; private set
    var panne = false; private set
    var voix = true; private set
    private var essai = false
    private var flecheEnCours: android.graphics.Bitmap? = null
    /** Pastilles dessinées par la page, les mêmes que sur la carte. */
    val images = HashMap<String, android.graphics.Bitmap>()
    private var recherche: ((List<Lieu>, String) -> Unit)? = null
    private var numero = 0

    init { lifecycle.addObserver(this) }

    override fun onCreate(owner: LifecycleOwner) {
        page = PageVoiture(carContext) { m -> recu(m) }
        appli.voiture = true
        page.nuit(carContext.isDarkMode)
        runCatching { carContext.getCarService(AppManager::class.java).setSurfaceCallback(this) }.onFailure { Log.w("Carte", "surface refusée", it) }
        navigation.setNavigationManagerCallback(object : NavigationManagerCallback {
            override fun onStopNavigation() { arrete() }
            override fun onAutoDriveEnabled() { essai = true; if (etape != null) page.ordre("essai") }
        })
    }

    override fun onDestroy(owner: LifecycleOwner) {
        finNavigation()
        runCatching { navigation.clearNavigationManagerCallback() }
        page.ferme()
        appli.voiture = false
    }

    override fun onCreateScreen(i: Intent): Screen {
        val accueil = AccueilScreen(carContext, this)
        demande(i)
        if (!PageVoiture.permis(carContext)) {
            carContext.getCarService(ScreenManager::class.java).push(accueil)
            return PermissionScreen(carContext, this)
        }
        return accueil
    }

    override fun onNewIntent(i: Intent) = demande(i)

    /** « Va à… » dit à l'assistant, ou adresse envoyée par une autre application. */
    private fun demande(i: Intent) {
        if (i.action != CarContext.ACTION_NAVIGATE) return
        val u = android.net.Uri.parse(MainActivity.lienGeo(i.data?.schemeSpecificPart ?: return) ?: return)
        val point = u.getQueryParameter("point")?.split(',')?.mapNotNull { it.toDoubleOrNull() }
        if (point?.size == 2) { va(point[0], point[1], u.getQueryParameter("nom") ?: carContext.dit(R.string.v_destination)); return }
        val t = u.getQueryParameter("cherche") ?: return
        carContext.getCarService(ScreenManager::class.java).push(ResultatsScreen(carContext, this, t, t))
    }

    override fun onCarConfigurationChanged(c: Configuration) = page.nuit(carContext.isDarkMode)

    /* ---------- Surface ---------- */

    override fun onSurfaceAvailable(s: SurfaceContainer) { s.surface?.let { page.surface(it, s.width, s.height, s.dpi) } }
    override fun onSurfaceDestroyed(s: SurfaceContainer) = page.lache()
    override fun onStableAreaChanged(r: Rect) = page.zone(r)
    override fun onScroll(dx: Float, dy: Float) = page.glisse(dx, dy)
    override fun onScale(x: Float, y: Float, f: Float) = page.echelle(x, y, f)

    /* ---------- Ordres des écrans ---------- */

    fun demandeLieux() = page.ordre("lieux")
    fun cherche(t: String, suite: (List<Lieu>, String) -> Unit) { recherche = suite; val n = ++numero; page.ordre("cherche") { put("t", t); put("id", n) } }
    fun va(lat: Double, lon: Double, n: String) {
        finNavigation(); trajet = Trajet(nom = n, calcul = true)
        page.ordre("va") { put("lat", lat); put("lon", lon); put("n", n) }
        val m = carContext.getCarService(ScreenManager::class.java)
        m.popToRoot(); m.push(TrajetScreen(carContext, this))
    }
    fun choisit(i: Int) { if (i != trajet.choix) page.ordre("choix") { put("i", i) } }
    fun demarre() = page.ordre("demarre") { if (essai) put("essai", 1) }
    fun abandonne() = page.ordre("arrete")
    fun arrete() { page.ordre("arrete"); finNavigation(); rafraichit() }
    fun changeVoix() { voix = !voix; page.ordre("voix") { put("v", voix) }; rafraichit() }

    /* ---------- Messages de la page ---------- */

    internal fun recu(m: JSONObject) {
        m.optJSONObject("I")?.let { o -> for (k in o.keys()) image(o.optString(k))?.let { images[k] = it } }
        when (m.optString("a")) {
            "vpret" -> { panne = false; demandeLieux(); if (!voix) page.ordre("voix") { put("v", false) } }
            "vpanne" -> panne = true
            "vlieux" -> lieux = Lieu.liste(m)
            "vres" -> { if (m.optInt("id") == numero) { recherche?.invoke(Lieu.liste(m), m.optString("m")); recherche = null }; return }
            "vtraj" -> trajet = trajet.suite(m, carContext.dit(R.string.v_pas_trajet))
            "vetape" -> { etapeRecue(m); }
            "arrive" -> { runCatching { navigation.navigationEnded() }; enCours = false }
            "vfin" -> finNavigation()
            "parle" -> { val t = m.optString("t"); if (m.optInt("al") == 1) previent(t); return }
            "langue" -> {}
            else -> return
        }
        rafraichit()
    }

    private fun image(b: String) = runCatching { android.util.Base64.decode(b, 0).let { android.graphics.BitmapFactory.decodeByteArray(it, 0, it.size) } }.getOrNull()

    private var enCours = false

    private fun etapeRecue(m: JSONObject) {
        m.optString("i").takeIf { it.isNotEmpty() && it != "null" }?.let { b ->
            flecheEnCours = image(b)
        }
        val e = Etape.de(m, flecheEnCours, carContext.dit(R.string.v_continuez)); etape = e
        if (e.fin) return
        if (!enCours) runCatching { navigation.navigationStarted(); enCours = true }.onFailure { Log.w("Carte", "navigation", it) }
        if (enCours) runCatching { navigation.updateTrip(e.resume()) }.onFailure { Log.w("Carte", "manœuvre", it) }
    }

    private fun finNavigation() {
        etape = null; flecheEnCours = null
        if (enCours) runCatching { navigation.navigationEnded() }
        enCours = false
    }

    /** Danger annoncé par la voix, montré aussi quelques secondes à l'écran. */
    private fun previent(t: String) {
        if (etape == null) return
        runCatching {
            if (carContext.carAppApiLevel >= 5) carContext.getCarService(AppManager::class.java).showAlert(Alert.Builder(++alerte, CarText.create(t), 8000).build())
            else CarToast.makeText(carContext, t, CarToast.LENGTH_LONG).show()
        }.onFailure { Log.w("Carte", "alerte", it) }
    }

    private fun rafraichit() { runCatching { (carContext.getCarService(ScreenManager::class.java).top as? EcranCarte)?.change() }.onFailure { Log.w("Carte", "écran", it) } }
}
