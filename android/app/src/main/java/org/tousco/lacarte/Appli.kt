package org.tousco.lacarte

import android.app.Application
import org.json.JSONObject

/** Ce que les écrans (téléphone, voiture) et le service de guidage partagent : la voix et le fil vers les pages. */
class Appli : Application() {
    val voix by lazy { Voix(this) }

    /** Page qui guide en ce moment : elle seule reçoit la position et l'ordre d'arrêt. */
    var guide: ((JSONObject) -> Unit)? = null
        private set

    /** Vrai tant qu'un écran de voiture est ouvert. */
    var voiture = false

    fun versGuide(o: JSONObject) { guide?.invoke(o) }

    /** Une page commence à guider : l'autre s'arrête, pour ne jamais avoir deux voix. */
    fun prendGuide(page: (JSONObject) -> Unit) {
        val avant = guide
        guide = page
        if (avant != null && avant !== page) avant(JSONObject().put("k", "stop"))
    }

    /** Renvoie vrai si cette page guidait vraiment. */
    fun rendGuide(page: (JSONObject) -> Unit): Boolean = (guide === page).also { if (it) guide = null }
}
