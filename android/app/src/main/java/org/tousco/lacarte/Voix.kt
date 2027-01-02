package org.tousco.lacarte

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.os.Handler
import android.os.Looper
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Log
import android.widget.Toast

/** Synthèse vocale du téléphone. Baisse la musique le temps de l'annonce. */
class Voix(private val ctx: Context) {
    private val fil = Handler(Looper.getMainLooper())
    private val son = ctx.getSystemService(AudioManager::class.java)
    private val usage = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()
    private val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
        .setAudioAttributes(usage).build()

    private var prete = false
    private var absente = false
    private var langue = ""
    private val manquantes = mutableSetOf<String>()
    private var attente: Pair<String, String>? = null
    private var numero = 0
    private var apres: (() -> Unit)? = null
    private val moteur: TextToSpeech = TextToSpeech(ctx) { etat -> fil.post { ouverte(etat) } }

    private fun ouverte(etat: Int) {
        if (etat != TextToSpeech.SUCCESS) {
            absente = true
            Log.w("Carte", "aucune synthèse vocale ($etat)")
            previent()
            fini()
            return
        }
        moteur.setAudioAttributes(usage)
        moteur.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(id: String?) {}
            override fun onDone(id: String?) { fil.post { if (id == "$numero") fini() } }
            @Deprecated("Remplacée par la version avec code d'erreur")
            override fun onError(id: String?) { onDone(id) }
            override fun onError(id: String?, code: Int) { onDone(id) }
        })
        prete = true
        attente?.let { attente = null; dit(it.first, it.second) }
    }

    private fun previent() = Toast.makeText(ctx, ctx.dit(R.string.voix_absente), Toast.LENGTH_LONG).show()

    /** Règle le moteur sur la langue du texte ; faux si le téléphone n'a pas cette voix. */
    private fun regle(l: String): Boolean {
        if (l != langue) {
            langue = l
            val r = moteur.setLanguage(Langue.lieu(l))
            if (r >= TextToSpeech.LANG_AVAILABLE) manquantes -= l
            else { Log.w("Carte", "voix absente : $l ($r)"); if (manquantes.add(l)) previent() }
        }
        return l !in manquantes
    }

    /** [l] est la langue du texte, donnée par la page : « fr » ou « en ». */
    fun dit(texte: String, l: String = "") {
        val parlee = l.ifEmpty { Langue.code(ctx) }
        if (BuildConfig.ESSAI) Log.i("Carte", "voix : $texte ($parlee)")
        if (absente) return
        if (!prete) { attente = texte to parlee; return }
        if (!regle(parlee)) { fini(); return }
        son.requestAudioFocus(focus)
        numero++
        if (moteur.speak(texte, TextToSpeech.QUEUE_FLUSH, null, "$numero") != TextToSpeech.SUCCESS) fini()
    }

    fun tais() {
        attente = null
        numero++
        if (prete) moteur.stop()
        fini()
    }

    /** Lance [suite] quand l'annonce en cours est terminée, ou après 10 s au plus tard. */
    fun ensuite(suite: () -> Unit) {
        apres = suite
        if (absente || (prete && !moteur.isSpeaking && attente == null)) fil.postDelayed({ if (!prete || !moteur.isSpeaking) fini() }, 800)
        fil.postDelayed({ if (apres === suite) fini() }, 10_000)
    }

    private fun fini() {
        son.abandonAudioFocusRequest(focus)
        apres?.let { apres = null; it() }
    }
}
