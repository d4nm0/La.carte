@file:Suppress("DEPRECATION") // ces modèles restent les seuls compris par les voitures plus anciennes

package org.tousco.lacarte.voiture

import android.Manifest
import android.os.Handler
import android.os.Looper
import android.text.SpannableString
import android.text.Spanned
import androidx.annotation.DrawableRes
import androidx.annotation.StringRes
import androidx.car.app.CarContext
import androidx.car.app.Screen
import androidx.car.app.constraints.ConstraintManager
import androidx.car.app.model.Action
import androidx.car.app.model.ActionStrip
import androidx.car.app.model.CarColor
import androidx.car.app.model.CarIcon
import androidx.car.app.model.DistanceSpan
import androidx.car.app.model.DurationSpan
import androidx.car.app.model.ItemList
import androidx.car.app.model.ListTemplate
import androidx.car.app.model.MessageTemplate
import androidx.car.app.model.ParkedOnlyOnClickListener
import androidx.car.app.model.Row
import androidx.car.app.model.SearchTemplate
import androidx.car.app.model.SectionedItemList
import androidx.car.app.model.Template
import androidx.car.app.navigation.model.MessageInfo
import androidx.car.app.navigation.model.NavigationTemplate
import androidx.car.app.navigation.model.PlaceListNavigationTemplate
import androidx.car.app.navigation.model.RoutePreviewNavigationTemplate
import androidx.car.app.navigation.model.RoutingInfo
import androidx.core.graphics.drawable.IconCompat
import org.tousco.lacarte.R
import org.tousco.lacarte.dit

/* les couleurs de l'application sur le téléphone */
private val BANDEAU = CarColor.createCustom(0xFF1C684E.toInt(), 0xFF1C684E.toInt())
private val VERT = CarColor.createCustom(0xFF1C684E.toInt(), 0xFF25835A.toInt())
private val ROUGE = CarColor.createCustom(0xFFB3261E.toInt(), 0xFFB3261E.toInt())

/** Écran redessiné quand la page envoie du nouveau. */
abstract class EcranCarte(c: CarContext, protected val s: VoitureSession) : Screen(c) {
    open fun change() = invalidate()

    protected fun mot(@StringRes i: Int) = carContext.dit(i)

    protected fun icone(@DrawableRes i: Int) = CarIcon.Builder(IconCompat.createWithResource(carContext, i)).setTint(CarColor.DEFAULT).build()
    protected fun bouton(titre: String?, @DrawableRes i: Int?, fond: CarColor? = null, f: () -> Unit): Action =
        Action.Builder().apply { titre?.let { setTitle(it) }; i?.let { setIcon(icone(it)) }; if (fond != null && runCatching { carContext.carAppApiLevel }.getOrDefault(1) >= 5) { setBackgroundColor(fond); setFlags(Action.FLAG_PRIMARY) } }.setOnClickListener { f() }.build()
    protected fun reglesCarte() = ActionStrip.Builder().addAction(Action.PAN)
        .addAction(bouton(null, R.drawable.v_centre) { s.page.ordre("recentre") })
        .addAction(bouton(null, R.drawable.v_plus) { s.page.ordre("zoom") { put("z", 1) } })
        .addAction(bouton(null, R.drawable.v_moins) { s.page.ordre("zoom") { put("z", -1) } }).build()
    protected fun limite() = runCatching { carContext.getCarService(ConstraintManager::class.java).getContentLimit(ConstraintManager.CONTENT_LIMIT_TYPE_LIST) }.getOrDefault(6)
    protected fun ligne(l: Lieu): Row {
        val t = SpannableString(if (l.detail.isEmpty()) " " else "  ·  ${l.detail}")
        t.setSpan(DistanceSpan.create(Etape.distance(l.metres)), 0, 1, Spanned.SPAN_INCLUSIVE_INCLUSIVE)
        return Row.Builder().setTitle(l.nom.ifBlank { mot(R.string.v_lieu) }).addText(t).setImage(s.images[l.image]?.let { CarIcon.Builder(IconCompat.createWithBitmap(it)).build() } ?: icone(l.icone)).setOnClickListener { s.va(l.lat, l.lon, l.nom.ifBlank { mot(R.string.v_lieu) }) }.build()
    }
}

/**
 * Le guidage. Écran à part : Android Auto refuse qu'un écran change de modèle quand on y revient.
 */
class GuidageScreen(c: CarContext, s: VoitureSession) : EcranCarte(c, s) {
    private var dernier = s.etape
    override fun change() { if (s.etape == null) screenManager.popToRoot() else invalidate() }
    init { carContext.onBackPressedDispatcher.addCallback(this, object : androidx.activity.OnBackPressedCallback(true) { override fun handleOnBackPressed() = s.arrete() }) }
    override fun onGetTemplate(): Template {
        val e = s.etape ?: dernier; dernier = e
        val b = NavigationTemplate.Builder().setBackgroundColor(BANDEAU).setMapActionStrip(reglesCarte())
            .setActionStrip(ActionStrip.Builder()
                .addAction(bouton(null, if (s.voix) R.drawable.v_voix else R.drawable.v_muet) { s.changeVoix() })
                .addAction(bouton(mot(R.string.arreter), null, ROUGE) { s.arrete() }).build())
        if (e == null) return b.build()
        if (e.fin) return b.setNavigationInfo(MessageInfo.Builder(mot(R.string.v_arrive)).setText(e.nom.ifEmpty { mot(R.string.v_destination) }).build()).build()
        return b.setNavigationInfo(RoutingInfo.Builder().setCurrentStep(e.pas(), e.distance()).build()).setDestinationTravelEstimate(e.estimation()).build()
    }
}

/** L'accueil : la carte et les adresses de tous les jours. */
class AccueilScreen(c: CarContext, s: VoitureSession) : EcranCarte(c, s) {
    override fun onGetTemplate(): Template {
        val l = s.lieux.take(limite())
        return PlaceListNavigationTemplate.Builder().setTitle("La Carte").setHeaderAction(Action.APP_ICON).setMapActionStrip(reglesCarte())
            .setActionStrip(ActionStrip.Builder()
                .addAction(bouton(mot(R.string.v_rechercher), R.drawable.v_cherche, VERT) { screenManager.push(RechercheScreen(carContext, s)) })
                .addAction(bouton(null, R.drawable.v_etoile) { s.demandeLieux(); screenManager.push(LieuxScreen(carContext, s)) })
                .addAction(bouton(null, R.drawable.v_essence) { screenManager.push(ResultatsScreen(carContext, s, mot(R.string.carburant), "station essence")) })
                .addAction(bouton(null, R.drawable.v_borne) { screenManager.push(ResultatsScreen(carContext, s, mot(R.string.v_bornes), "borne de recharge")) })
                .build())
            .setItemList(ItemList.Builder().apply {
                if (l.isEmpty()) setNoItemsMessage(if (s.panne) mot(R.string.v_panne) else mot(R.string.v_vide))
                else l.forEach { addItem(ligne(it)) }
            }.build()).build()
    }
}

/** Maison, travail, recherches récentes et favoris. */
class LieuxScreen(c: CarContext, s: VoitureSession) : EcranCarte(c, s) {
    override fun onGetTemplate(): Template {
        val b = ListTemplate.Builder().setTitle(mot(R.string.v_ou)).setHeaderAction(Action.BACK)
        val n = limite(); val l = s.lieux.take(n)
        if (l.isEmpty()) return b.setSingleList(ItemList.Builder().setNoItemsMessage(mot(R.string.v_ajoutez)).build()).build()
        fun liste(x: List<Lieu>) = ItemList.Builder().apply { x.forEach { addItem(ligne(it)) } }.build()
        val fixes = l.filter { it.genre == "maison" || it.genre == "travail" }; val rec = l.filter { it.genre == "recent" }; val fav = l.filter { it.genre == "fav" }
        val g = listOf(mot(R.string.v_adresses) to fixes, mot(R.string.v_recents) to rec, mot(R.string.v_favoris) to fav).filter { it.second.isNotEmpty() }
        if (g.size == 1) b.setSingleList(liste(g[0].second)) else g.forEach { (t, x) -> b.addSectionedList(SectionedItemList.create(liste(x), t)) }
        return b.build()
    }
}

/** Recherche au clavier ou à la voix. */
class RechercheScreen(c: CarContext, s: VoitureSession) : EcranCarte(c, s) {
    private val fil = Handler(Looper.getMainLooper())
    private var texte = ""; private var l: List<Lieu> = emptyList(); private var attend = false; private var m = ""
    private fun lance(t: String, delai: Long) {
        fil.removeCallbacksAndMessages(null); texte = t.trim()
        if (texte.length < 3) { l = emptyList(); m = ""; attend = false; invalidate(); return }
        fil.postDelayed({ attend = true; invalidate(); val q = texte; s.cherche(q) { r, x -> if (q == texte) { l = r; m = x.ifEmpty { mot(R.string.v_aucun) }; attend = false; invalidate() } } }, delai)
    }
    override fun change() {}
    override fun onGetTemplate(): Template {
        val b = SearchTemplate.Builder(object : SearchTemplate.SearchCallback {
            override fun onSearchTextChanged(t: String) = lance(t, 700)
            override fun onSearchSubmitted(t: String) = lance(t, 0)
        }).setHeaderAction(Action.BACK).setSearchHint(mot(R.string.v_indice)).setShowKeyboardByDefault(true)
        if (attend) return b.setLoading(true).build()
        val vus = if (texte.length < 3) s.lieux.take(limite()) else l.take(limite())
        return b.setItemList(ItemList.Builder().apply { if (vus.isEmpty()) setNoItemsMessage(m.ifEmpty { mot(R.string.v_dictez) }) else vus.forEach { addItem(ligne(it)) } }.build()).build()
    }
}

/** Résultats d'une recherche toute faite : carburant, bornes, ou demande à l'assistant. */
class ResultatsScreen(c: CarContext, s: VoitureSession, private val titre: String, texte: String) : EcranCarte(c, s) {
    private var l: List<Lieu>? = null; private var m = ""
    init { s.cherche(texte) { r, x -> l = r; m = x; invalidate() } }
    override fun change() {}
    override fun onGetTemplate(): Template {
        val b = ListTemplate.Builder().setTitle(titre).setHeaderAction(Action.BACK); val x = l ?: return b.setLoading(true).build()
        return b.setSingleList(ItemList.Builder().apply { if (x.isEmpty()) setNoItemsMessage(m.ifEmpty { mot(R.string.v_rien) }) else x.take(limite()).forEach { addItem(ligne(it)) } }.build()).build()
    }
}

/** Choix entre les itinéraires proposés. */
class TrajetScreen(c: CarContext, s: VoitureSession) : EcranCarte(c, s) {
    private var parti = false
    init {
        lifecycle.addObserver(object : androidx.lifecycle.DefaultLifecycleObserver {
            override fun onDestroy(owner: androidx.lifecycle.LifecycleOwner) { if (!parti) s.abandonne() }
        })
    }
    override fun change() { if (parti && s.etape != null) { screenManager.push(GuidageScreen(carContext, s)); screenManager.remove(this) } else invalidate() }
    override fun onGetTemplate(): Template {
        val t = s.trajet
        if (t.erreur.isNotEmpty()) return MessageTemplate.Builder(t.erreur).setTitle(t.nom.ifEmpty { mot(R.string.v_itineraire) }).setHeaderAction(Action.BACK).build()
        val b = RoutePreviewNavigationTemplate.Builder().setTitle(t.nom.ifEmpty { mot(R.string.v_itineraire) }).setHeaderAction(Action.BACK).setMapActionStrip(reglesCarte())
        if (t.calcul || t.variantes.isEmpty() || parti) return b.setLoading(true).build()
        val liste = ItemList.Builder()
        for (v in t.variantes) {
            val x = SpannableString("    ")
            x.setSpan(DurationSpan.create(v.secondes), 0, 1, Spanned.SPAN_INCLUSIVE_INCLUSIVE); x.setSpan(DistanceSpan.create(Etape.distance(v.metres)), 3, 4, Spanned.SPAN_INCLUSIVE_INCLUSIVE)
            liste.addItem(Row.Builder().setTitle(x).addText(if (v.impossible) mot(R.string.v_batterie) else v.texte.ifEmpty { " " }).build())
        }
        liste.setSelectedIndex(t.choix.coerceIn(0, t.variantes.size - 1)).setOnSelectedListener { s.choisit(it) }.setOnItemsVisibilityChangedListener { _, _ -> }
        return b.setItemList(liste.build()).setNavigateAction(Action.Builder().setTitle(mot(R.string.v_aller)).setBackgroundColor(VERT).setOnClickListener { parti = true; s.demarre(); invalidate() }.build()).build()
    }
}

/** Sans la position, la voiture ne sert à rien : on la demande sur le téléphone, à l'arrêt. */
class PermissionScreen(c: CarContext, s: VoitureSession) : EcranCarte(c, s) {
    override fun onGetTemplate(): Template = MessageTemplate.Builder(mot(R.string.v_position))
        .setTitle("La Carte").setHeaderAction(Action.APP_ICON)
        .addAction(Action.Builder().setTitle(mot(R.string.v_autoriser)).setBackgroundColor(CarColor.PRIMARY).setOnClickListener(ParkedOnlyOnClickListener.create {
            carContext.requestPermissions(listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) { ok, _ -> if (ok.isNotEmpty()) { s.page.ordre("recentre"); finish() } }
        }).build()).build()
}
