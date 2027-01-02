@file:Suppress("DEPRECATION")

package org.tousco.lacarte

import android.Manifest
import android.app.Application
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.util.Base64
import androidx.car.app.CarContext
import androidx.car.app.Screen
import androidx.car.app.model.ListTemplate
import androidx.car.app.model.MessageTemplate
import androidx.car.app.model.SearchTemplate
import androidx.car.app.navigation.model.MessageInfo
import androidx.car.app.navigation.model.NavigationTemplate
import androidx.car.app.navigation.model.PlaceListNavigationTemplate
import androidx.car.app.navigation.model.RoutePreviewNavigationTemplate
import androidx.car.app.navigation.model.RoutingInfo
import androidx.car.app.testing.ScreenController
import androidx.car.app.testing.SessionController
import androidx.car.app.testing.TestCarContext
import androidx.car.app.testing.TestScreenManager
import androidx.car.app.testing.navigation.TestNavigationManager
import androidx.car.app.navigation.NavigationManager
import androidx.car.app.ScreenManager
import androidx.lifecycle.Lifecycle
import org.robolectric.RuntimeEnvironment
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows
import org.robolectric.annotation.Config
import org.tousco.lacarte.voiture.*
import java.io.ByteArrayOutputStream

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class EcransTest {
    private lateinit var ctx: TestCarContext
    private lateinit var s: VoitureSession
    private lateinit var ctl: SessionController

    @Before fun prepare() {
        val app = RuntimeEnvironment.getApplication()
        Shadows.shadowOf(app).grantPermissions(Manifest.permission.ACCESS_FINE_LOCATION)
        ctx = TestCarContext.createCarContext(app); ctx.updateHandshakeInfo(androidx.car.app.HandshakeInfo("essai", 7)); s = VoitureSession()
        ctl = SessionController(s, ctx, Intent(Intent.ACTION_MAIN)).moveToState(Lifecycle.State.RESUMED)
    }
    private fun msg(t: String) = s.recu(JSONObject(t))
    private fun modele(e: Screen) = ScreenController(e).moveToState(Lifecycle.State.RESUMED).let { e.onGetTemplate() }
    private val fleche by lazy { ByteArrayOutputStream().also { Bitmap.createBitmap(96, 96, Bitmap.Config.ARGB_8888).compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray().let { Base64.encodeToString(it, Base64.NO_WRAP) } }
    private fun etape(ty: Int, ex: Int = 0, m: Int = 340, fin: Boolean = false, t: String = "Tournez à droite") =
        msg("""{"a":"vetape","m":$m,"t":"$t","rue":"Rue Dorée","ty":$ty,"ex":$ex,"rs":1336,"rd":12646,"n":"Maison","av":"","i":"$fleche","fin":$fin}""")
    private val lieux = """{"a":"vlieux","L":[{"n":"Maison","s":"1 rue X","ll":[2.8,48.05],"c":"maison","d":7673},{"n":"","s":"","ll":[2.8,48.05],"c":"recent","d":12},""" + (1..15).joinToString(",") { """{"n":"Café $it","s":"note","ll":[2.7,48],"c":"fav","d":${it * 900}}""" } + "]}"

    @Test fun accueil() {
        val t = modele(AccueilScreen(ctx, s)) as PlaceListNavigationTemplate
        assertNotNull(t.actionStrip!!.actions[0].backgroundColor)
        assertTrue(t.itemList!!.items.isEmpty()); assertEquals(4, t.actionStrip!!.actions.size); assertEquals(4, t.mapActionStrip!!.actions.size)
        msg("""{"a":"vpanne"}"""); assertNotNull(modele(AccueilScreen(ctx, s)))
        msg(lieux); assertTrue((modele(AccueilScreen(ctx, s)) as PlaceListNavigationTemplate).itemList!!.items.isNotEmpty())
    }

    @Test fun toutesLesManoeuvres() {
        val nav = ctx.getCarService(NavigationManager::class.java) as TestNavigationManager
        for (ty in 0..40) for (ex in intArrayOf(0, 1, 4)) for (m in intArrayOf(0, 7, 340, 1250, 45_000)) {
            etape(ty, ex, m)
            val i = (modele(GuidageScreen(ctx, s)) as NavigationTemplate).navigationInfo as RoutingInfo
            assertNotNull("type $ty", i.currentStep!!.maneuver)
        }
        assertEquals(1, nav.navigationStartedCount); assertTrue(nav.tripsSent.isNotEmpty())
        etape(4, fin = true); assertTrue((modele(GuidageScreen(ctx, s)) as NavigationTemplate).navigationInfo is MessageInfo)
        msg("""{"a":"arrive"}"""); assertEquals(1, nav.navigationEndedCount)
        msg("""{"a":"vfin"}"""); assertNull(s.etape); assertEquals(1, nav.navigationEndedCount)
    }

    @Test fun texteVide() { etape(8, t = ""); assertNotNull(modele(GuidageScreen(ctx, s))) }

    @Test fun lieux() {
        assertTrue((modele(LieuxScreen(ctx, s)) as ListTemplate).singleList!!.items.isEmpty())
        msg(lieux); val t = modele(LieuxScreen(ctx, s)) as ListTemplate
        assertTrue(t.sectionedLists.isNotEmpty()); assertTrue(t.sectionedLists.sumOf { it.itemList.items.size } <= 100)
    }

    @Test fun recherche() {
        msg(lieux); assertTrue((modele(RechercheScreen(ctx, s)) as SearchTemplate).itemList!!.items.isNotEmpty())
        val r = ResultatsScreen(ctx, s, "Carburant", "station essence"); assertTrue((modele(r) as ListTemplate).isLoading)
        msg("""{"a":"vres","id":1,"L":[{"n":"Super U","s":"1,899 €, Station-service","ll":[2.7,48],"c":"fuel","d":1302}]}"""); assertEquals(1, (r.onGetTemplate() as ListTemplate).singleList!!.items.size)
        val v = ResultatsScreen(ctx, s, "Bornes", "borne"); msg("""{"a":"vres","id":2,"L":[],"m":""}"""); assertTrue((modele(v) as ListTemplate).singleList!!.items.isEmpty())
    }

    @Test fun trajet() {
        s.va(48.05, 2.8, "Maison"); val e = (ctx.getCarService(ScreenManager::class.java) as TestScreenManager).screensPushed.last() as TrajetScreen
        assertTrue((modele(e) as RoutePreviewNavigationTemplate).isLoading)
        msg("""{"a":"vtraj","etat":"ok","n":"Maison","i":1,"R":[{"s":1130,"m":9005,"t":"Le plus rapide, sans péage","ko":false},{"s":1336,"m":12646,"t":"","ko":false},{"s":99999,"m":812646,"t":"3 recharges","ko":true}]}""")
        val t = e.onGetTemplate() as RoutePreviewNavigationTemplate; assertEquals(3, t.itemList!!.items.size); assertEquals(1, t.itemList!!.selectedIndex)
        msg("""{"a":"vtraj","etat":"erreur","m":"Aucun itinéraire trouvé"}"""); assertTrue(e.onGetTemplate() is MessageTemplate)
    }

    /** L'enchaînement complet : chaque écran garde son modèle, et la fin ramène à l'accueil. */
    @Test fun enchainement() {
        val m = ctx.getCarService(ScreenManager::class.java)
        s.va(48.05, 2.8, "Maison"); msg("""{"a":"vtraj","etat":"ok","n":"Maison","i":0,"R":[{"s":1130,"m":9005,"t":"x","ko":false}]}""")
        val t = m.top as TrajetScreen; val nav = (t.onGetTemplate() as RoutePreviewNavigationTemplate).navigateAction!!
        nav.onClickDelegate!!.sendClick(object : androidx.car.app.OnDoneCallback {})
        etape(10); assertTrue(m.top is GuidageScreen); assertTrue(m.top.onGetTemplate() is NavigationTemplate)
        msg("""{"a":"vfin"}"""); assertTrue(m.top is AccueilScreen); assertTrue(m.top.onGetTemplate() is PlaceListNavigationTemplate)
    }

    @Test fun demandeAssistant() {
        val m = ctx.getCarService(ScreenManager::class.java) as TestScreenManager
        ctl.session.onNewIntent(Intent(CarContext.ACTION_NAVIGATE, Uri.parse("geo:48.05,2.8?q=48.05,2.8(Maison)"))); assertTrue(m.screensPushed.last() is TrajetScreen); assertEquals("Maison", s.trajet.nom)
        ctl.session.onNewIntent(Intent(CarContext.ACTION_NAVIGATE, Uri.parse("geo:0,0?q=10+rue+Doree+Montargis"))); assertTrue(m.screensPushed.last() is ResultatsScreen)
    }

    @Test fun permission() = assertNotNull(modele(PermissionScreen(ctx, s)))

    /** La langue de la page l'emporte sur celle du téléphone, sur tous les écrans. */
    @Test fun langues() {
        fun titres() = listOf((modele(AccueilScreen(ctx, s)) as PlaceListNavigationTemplate).actionStrip!!.actions[0].title.toString(), (modele(LieuxScreen(ctx, s)) as ListTemplate).title.toString(),
            (modele(RechercheScreen(ctx, s)) as SearchTemplate).searchHint.toString(), (modele(PermissionScreen(ctx, s)) as MessageTemplate).actions[0].title.toString(), (modele(GuidageScreen(ctx, s)) as NavigationTemplate).actionStrip!!.actions[1].title.toString())
        val fr = listOf("Rechercher", "Où aller ?", "Adresse, commerce, station…", "Autoriser", "Arrêter"); val en = listOf("Search", "Where to?", "Address, shop, station…", "Allow", "Stop")
        assertEquals("téléphone en anglais", en, titres())
        assertTrue(Langue.note(ctx, "fr")); assertEquals(fr, titres()); assertFalse(Langue.note(ctx, "fr")); assertFalse("langue inconnue", Langue.note(ctx, "de"))
        assertTrue(Langue.note(ctx, "en")); assertEquals(en, titres())
        etape(8, t = ""); assertEquals("Continue", s.etape!!.texte)
    }

    @Test @Config(qualifiers = "de-rDE") fun langueAllemande() = assertEquals("Search", (modele(AccueilScreen(ctx, s)) as PlaceListNavigationTemplate).actionStrip!!.actions[0].title.toString())
    @Test @Config(qualifiers = "fr-rFR") fun langueFrancaise() = assertEquals("Rechercher", (modele(AccueilScreen(ctx, s)) as PlaceListNavigationTemplate).actionStrip!!.actions[0].title.toString())
}
