package fr.danmonceau.carte

import android.app.Application
import org.json.JSONObject

/** Ce que l'écran et le service de guidage partagent : la voix et le fil vers la page. */
class Appli : Application() {
    val voix by lazy { Voix(this) }

    /** Envoie un message à la page. Fourni par l'écran tant qu'il existe. */
    var versPage: ((JSONObject) -> Unit)? = null
}
