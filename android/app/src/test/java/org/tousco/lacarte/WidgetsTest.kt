package org.tousco.lacarte

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import android.widget.FrameLayout
import android.widget.RemoteViews
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File
import java.time.Instant

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "fr-rFR-w400dp-h800dp-xhdpi", application = Appli::class)
class WidgetsTest {
    private val c: Context get() = RuntimeEnvironment.getApplication()
    private val ici = Instant.now().toString(); private val vieux = "2026-01-02T00:00:00+00:00"
    private fun st(id: Int, a: String, v: String, la: Double, lo: Double, p: Double, maj: String = ici) =
        JSONObject().put("id", id).put("adresse", a).put("ville", v).put("geom", JSONObject().put("lat", la).put("lon", lo)).put("gazole_prix", p).put("gazole_maj", maj)
    private val L = JSONArray(listOf(st(1, "1 RUE PERIMEE", "GIEN", 48.0, 2.7, 1.2, vieux), st(45200008, "511 Rue de la Mère Dieu", "AMILLY", 47.978, 2.76, 1.835), st(45200007, "RN 7 LA COMMODITE", "SOLTERRE", 47.918, 2.739, 1.835),
        st(45200004, "1094, avenue d'Antibes", "Amilly", 47.978, 2.733, 1.846), st(45200001, "Avenue d'Antibes", "Saint-Maurice-sur-Fessard", 47.97383, 2.73434, 1.849), st(5, "x", "Paris", 48.0, 2.74, 1.9)))
    private val noms = JSONArray(listOf(JSONArray(listOf(47.978, 2.76, "Intermarché", "45200008")), JSONArray(listOf(47.9781, 2.7331, "Total Access", ""))))
    private fun maison(o: JSONObject = JSONObject().put("lat", 47.9977).put("lon", 2.7327).put("n", "Montargis")) = JSONObject().put("maison", o).put("fuel", "gazole").put("fuelN", "Gazole").put("noms", noms)

    private fun pret() {
        Widgets.recoit(c, maison())
        c.getSharedPreferences("widgets", 0).edit().putString("prix", JSONObject().put("cle", Widgets.cle(c)).put("f", "gazole").put("t", System.currentTimeMillis()).put("L", L).toString()).commit()
    }

    @Test fun classement() {
        val s = Widgets.stations(JSONObject().put("f", "gazole").put("L", L), maison().getJSONObject("maison"), noms)
        assertEquals(listOf("Intermarché", "Rn 7 la commodite", "Total Access", "Avenue d'antibes", "X"), s.map { it.nom })
        assertEquals("Saint-Maurice-sur-Fessard", s[3].ville)
        assertEquals("L'Haÿ-les-Roses", Widgets.commune("L'HAŸ-LES-ROSES")); assertEquals("Le Mans", Widgets.commune("LE MANS"))
        assertTrue(s[0].m in 2500.0..3500.0)
    }

    private fun image(r: RemoteViews, l: Int, h: Int, n: String): View {
        val d = c.resources.displayMetrics.density; val f = FrameLayout(c); val v = r.apply(c, f); f.addView(v)
        f.measure(View.MeasureSpec.makeMeasureSpec((l * d).toInt(), View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec((h * d).toInt(), View.MeasureSpec.EXACTLY)); f.layout(0, 0, f.measuredWidth, f.measuredHeight)
        val b = Bitmap.createBitmap(f.width, f.height, Bitmap.Config.ARGB_8888); f.draw(Canvas(b))
        File("build/widgets").mkdirs(); File("build/widgets/$n.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
        return f
    }

    private fun tout(x: String) {
        image(WidgetCarburant.vue(c, 3, false, false), 340, 190, "$x-vide"); pret()
        image(WidgetRecherche.vue(c, 2), 340, 150, "$x-recherche"); image(WidgetRecherche.vue(c, 1), 250, 124, "$x-recherche-serre"); image(WidgetRecherche.vue(c, 0), 340, 60, "$x-petit")
        val v = image(WidgetCarburant.vue(c, 3, false, false), 340, 194, "$x-carburant"); image(WidgetCarburant.vue(c, 1, false, true), 250, 110, "$x-carburant-serre")
        assertEquals("Gazole près de Maison", v.findViewById<TextView>(R.id.w_titre).text.toString())
        assertEquals("1,835 €", v.findViewById<TextView>(R.id.w_prix).text.toString())
    }

    @Test fun jour() = tout("jour")
    @Test @Config(qualifiers = "+night") fun nuit() = tout("nuit")

    /** Téléphone en français, La Carte réglée en anglais : les widgets suivent La Carte. */
    @Test fun anglais() {
        Langue.note(c, "en"); Widgets.recoit(c, maison().put("fuelN", "Diesel"))
        assertEquals("No recent price within 15 km of Home.", run { c.getSharedPreferences("widgets", 0).edit().putString("prix", JSONObject().put("cle", Widgets.cle(c)).put("f", "gazole").put("t", System.currentTimeMillis()).put("L", JSONArray()).toString()).commit()
            image(WidgetCarburant.vue(c, 3, false, false), 340, 190, "en-vide").findViewById<TextView>(R.id.w_message).text.toString() })
        pret(); Widgets.recoit(c, maison().put("fuelN", "Diesel"))
        val r = image(WidgetRecherche.vue(c, 2), 340, 150, "en-recherche"); image(WidgetRecherche.vue(c, 0), 340, 60, "en-petit")
        assertEquals("Where to?", r.findViewById<TextView>(R.id.w_ou).text.toString()); assertEquals("Bakery", r.findViewById<TextView>(R.id.w_pain_n).text.toString()); assertEquals("Charger", r.findViewById<View>(R.id.w_borne).contentDescription)
        val v = image(WidgetCarburant.vue(c, 3, false, false), 340, 194, "en-carburant")
        assertEquals("Diesel near Home", v.findViewById<TextView>(R.id.w_titre).text.toString()); assertEquals("€1.835", v.findViewById<TextView>(R.id.w_prix).text.toString())
        assertTrue(v.findViewById<TextView>(R.id.w_heure).text.toString(), v.findViewById<TextView>(R.id.w_heure).text.matches(Regex("Checked (on \\d{1,2} \\w+ )?at \\d{1,2}:\\d{2}( [AP]M)?")))
        assertTrue(v.findViewById<TextView>(R.id.w_detail).text.toString(), v.findViewById<TextView>(R.id.w_detail).text.matches(Regex("Amilly, \\d\\.\\d km away")))
    }
}
