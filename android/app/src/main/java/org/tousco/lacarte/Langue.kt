package org.tousco.lacarte

import android.content.Context
import android.content.res.Configuration
import androidx.annotation.StringRes
import java.util.Locale

/**
 * Français ou anglais. La page dit quelle langue elle affiche (celle du téléphone, ou celle choisie dans Réglages) ;
 * avant son premier message, le téléphone décide : français s'il est en français, anglais pour tous les autres.
 */
object Langue {
    private fun notes(c: Context) = c.getSharedPreferences("carte", Context.MODE_PRIVATE)
    private val telephone: Locale get() = Locale.getDefault()

    fun code(c: Context): String = notes(c).getString("langue", null) ?: if (telephone.language == "fr") "fr" else "en"

    /** Vrai si la langue a changé. */
    fun note(c: Context, l: String): Boolean {
        if (l != "fr" && l != "en") return false
        val avant = code(c)
        notes(c).edit().putString("langue", l).apply()
        return avant != l
    }

    /** Garde l'accent du téléphone quand il parle déjà cette langue : un Américain n'entend pas une voix de Londres. */
    fun lieu(l: String): Locale = if (telephone.language == l) telephone else if (l == "fr") Locale.FRANCE else Locale.UK

    fun habille(c: Context): Context = c.createConfigurationContext(Configuration(c.resources.configuration).apply { setLocale(lieu(code(c))) })
}

fun Context.dit(@StringRes t: Int, vararg x: Any): String = Langue.habille(this).getString(t, *x)
