package org.tousco.lacarte.voiture

import android.graphics.Bitmap
import androidx.car.app.model.CarColor
import androidx.car.app.model.CarIcon
import androidx.car.app.model.CarText
import androidx.car.app.model.DateTimeWithZone
import androidx.car.app.model.Distance
import androidx.car.app.navigation.model.Destination
import androidx.car.app.navigation.model.Maneuver
import androidx.car.app.navigation.model.Step
import androidx.car.app.navigation.model.TravelEstimate
import androidx.car.app.navigation.model.Trip
import androidx.core.graphics.drawable.IconCompat
import org.json.JSONObject
import org.tousco.lacarte.R
import java.util.TimeZone
import kotlin.math.roundToInt

/** Un endroit où aller. L'indice est celui de la dernière liste envoyée par la page. */
data class Lieu(val nom: String, val detail: String, val lat: Double, val lon: Double, val genre: String, val metres: Int, val image: String = "") {
    val icone get() = when (genre) {
        "maison" -> R.drawable.v_maison; "travail" -> R.drawable.v_travail; "recent" -> R.drawable.v_recent; "fav" -> R.drawable.v_etoile
        "fuel" -> R.drawable.v_essence; "charge" -> R.drawable.v_borne; else -> R.drawable.v_lieu
    }
    companion object {
        fun liste(m: JSONObject): List<Lieu> = m.optJSONArray("L")?.let { a -> (0 until a.length()).mapNotNull { i ->
            val o = a.optJSONObject(i) ?: return@mapNotNull null; val p = o.optJSONArray("ll") ?: return@mapNotNull null
            Lieu(o.optString("n"), o.optString("s"), p.optDouble(1), p.optDouble(0), o.optString("c"), o.optInt("d"), o.optString("g"))
        } } ?: emptyList()
    }
}

data class Variante(val secondes: Long, val metres: Int, val texte: String, val impossible: Boolean)

data class Trajet(val nom: String = "", val calcul: Boolean = false, val erreur: String = "", val choix: Int = 0, val variantes: List<Variante> = emptyList()) {
    fun suite(m: JSONObject, sansReponse: String): Trajet = when (m.optString("etat")) {
        "ok" -> { val a = m.getJSONArray("R")
            Trajet(m.optString("n", nom), choix = m.optInt("i"), variantes = (0 until a.length()).map { i -> a.getJSONObject(i).let { Variante(it.optLong("s"), it.optInt("m"), it.optString("t"), it.optBoolean("ko")) } }) }
        "erreur" -> copy(calcul = false, erreur = m.optString("m").ifEmpty { sansReponse }, variantes = emptyList())
        else -> copy(calcul = true, erreur = "", variantes = emptyList())
    }
}

/** La prochaine manœuvre et ce qui reste à parcourir. */
data class Etape(val metres: Int, val texte: String, val rue: String, val type: Int, val sortie: Int, val secondes: Long, val reste: Int, val nom: String, val fin: Boolean, val fleche: Bitmap?, val court: String = "") {
    fun pas(): Step {
        val t = genre(type, sortie)
        val b = Maneuver.Builder(t)
        if (t == Maneuver.TYPE_ROUNDABOUT_ENTER_AND_EXIT_CCW) b.setRoundaboutExitNumber(sortie)
        fleche?.let { b.setIcon(CarIcon.Builder(IconCompat.createWithBitmap(it)).setTint(CarColor.DEFAULT).build()) }
        // la voiture prend la version la plus longue qui tient dans son bandeau
        val cue = CarText.Builder(texte).apply { if (court.isNotEmpty()) addVariant(court) }.build()
        return Step.Builder(cue).setManeuver(b.build()).apply { if (rue.isNotEmpty()) setRoad(rue) }.build()
    }
    fun distance() = distance(metres)
    fun estimation(): TravelEstimate = TravelEstimate.Builder(distance(reste), heure(secondes)).setRemainingTimeSeconds(secondes.coerceAtLeast(0)).build()
    fun resume(): Trip = Trip.Builder().addStep(pas(), TravelEstimate.Builder(distance(), heure(secondes)).build())
        .addDestination(Destination.Builder().setName(nom.ifEmpty { "Destination" }).build(), estimation()).setLoading(false).build()

    companion object {
        fun de(m: JSONObject, f: Bitmap?, sansTexte: String) = Etape(m.optInt("m"), m.optString("t").ifEmpty { sansTexte }, m.optString("rue"), m.optInt("ty"), m.optInt("ex"), m.optLong("rs"), m.optInt("rd"), m.optString("n"), m.optBoolean("fin"), f, m.optString("ct"))

        fun heure(s: Long): DateTimeWithZone = DateTimeWithZone.create(System.currentTimeMillis() + s.coerceAtLeast(0) * 1000, TimeZone.getDefault())

        fun distance(m: Int): Distance = when {
            m < 1000 -> Distance.create((if (m < 200) (m / 10f).roundToInt() * 10 else (m / 50f).roundToInt() * 50).coerceAtLeast(0).toDouble(), Distance.UNIT_METERS)
            m < 20_000 -> Distance.create((m / 100f).roundToInt() / 10.0, Distance.UNIT_KILOMETERS_P1)
            else -> Distance.create((m / 1000f).roundToInt().toDouble(), Distance.UNIT_KILOMETERS)
        }

        /** Types de manœuvre du calculateur (Valhalla) vers ceux de la voiture. Rond-points pris dans le sens français. */
        fun genre(ty: Int, sortie: Int) = when (ty) {
            1, 2, 3 -> Maneuver.TYPE_DEPART
            4 -> Maneuver.TYPE_DESTINATION; 5 -> Maneuver.TYPE_DESTINATION_RIGHT; 6 -> Maneuver.TYPE_DESTINATION_LEFT
            7 -> Maneuver.TYPE_NAME_CHANGE; 9 -> Maneuver.TYPE_TURN_SLIGHT_RIGHT; 10 -> Maneuver.TYPE_TURN_NORMAL_RIGHT; 11 -> Maneuver.TYPE_TURN_SHARP_RIGHT
            12 -> Maneuver.TYPE_U_TURN_RIGHT; 13 -> Maneuver.TYPE_U_TURN_LEFT
            14 -> Maneuver.TYPE_TURN_SHARP_LEFT; 15 -> Maneuver.TYPE_TURN_NORMAL_LEFT; 16 -> Maneuver.TYPE_TURN_SLIGHT_LEFT
            18 -> Maneuver.TYPE_ON_RAMP_NORMAL_RIGHT; 19 -> Maneuver.TYPE_ON_RAMP_NORMAL_LEFT
            20 -> Maneuver.TYPE_OFF_RAMP_NORMAL_RIGHT; 21 -> Maneuver.TYPE_OFF_RAMP_NORMAL_LEFT
            23 -> Maneuver.TYPE_KEEP_RIGHT; 24 -> Maneuver.TYPE_KEEP_LEFT
            25 -> Maneuver.TYPE_MERGE_SIDE_UNSPECIFIED; 37 -> Maneuver.TYPE_MERGE_RIGHT; 38 -> Maneuver.TYPE_MERGE_LEFT
            26 -> if (sortie > 0) Maneuver.TYPE_ROUNDABOUT_ENTER_AND_EXIT_CCW else Maneuver.TYPE_ROUNDABOUT_ENTER_CCW
            27 -> Maneuver.TYPE_ROUNDABOUT_EXIT_CCW
            28 -> Maneuver.TYPE_FERRY_BOAT; 29 -> Maneuver.TYPE_STRAIGHT
            else -> Maneuver.TYPE_STRAIGHT
        }
    }
}
