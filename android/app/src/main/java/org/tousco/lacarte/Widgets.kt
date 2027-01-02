package org.tousco.lacarte

import android.app.PendingIntent
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.text.format.DateFormat
import android.text.format.DateUtils
import android.util.Log
import android.util.SizeF
import android.view.View
import android.widget.RemoteViews
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.concurrent.thread
import kotlin.math.cos
import kotlin.math.hypot

/** Ce que la page confie aux widgets (Maison, Travail, carburant choisi) et le dernier relevé des prix. Tout reste sur le téléphone. */
object Widgets {
    const val RAYON = 15
    private const val API = "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/prix-des-carburants-en-france-flux-instantane-v2/records"
    private val CARBURANTS = setOf("gazole", "e10", "sp95", "sp98", "e85", "gplc")

    class Station(val prix: Double, val nom: String, val ville: String, val lat: Double, val lon: Double, val m: Double)

    private fun notes(c: Context) = c.getSharedPreferences("widgets", Context.MODE_PRIVATE)
    fun reglages(c: Context): JSONObject = runCatching { JSONObject(notes(c).getString("page", "{}")!!) }.getOrDefault(JSONObject())
    fun maison(c: Context): JSONObject? = reglages(c).optJSONObject("maison")
    fun carburant(c: Context): String = reglages(c).optString("fuel").takeIf { it in CARBURANTS } ?: "gazole"
    fun releve(c: Context): JSONObject? = runCatching { JSONObject(notes(c).getString("prix", null)!!) }.getOrNull()

    /** Le relevé gardé vaut-il encore pour la maison et le carburant actuels ? */
    fun cle(c: Context): String = maison(c)?.let { "${carburant(c)} ${it.optDouble("lat")} ${it.optDouble("lon")}" } ?: ""

    /** La langue a changé : les widgets posés sont redessinés. */
    fun change(c: Context) { WidgetRecherche.redessine(c); WidgetCarburant.redessine(c) }

    fun recoit(c: Context, m: JSONObject) {
        val avant = cle(c)
        notes(c).edit().putString("page", m.toString()).apply()
        WidgetRecherche.redessine(c); WidgetCarburant.redessine(c)
        if (cle(c) != avant && WidgetCarburant.poses(c).isNotEmpty()) thread { relit(c) }
    }

    /** Interroge le fichier officiel ; à appeler hors du fil principal. Garde l'ancien relevé si le réseau manque. */
    @Synchronized
    fun relit(c: Context): Boolean {
        val m = maison(c) ?: return true.also { WidgetCarburant.redessine(c) }
        val f = carburant(c); val k = cle(c)
        val lu = runCatching {
            val u = Uri.parse(API).buildUpon()
                .appendQueryParameter("where", "within_distance(geom, geom'POINT(${m.getDouble("lon")} ${m.getDouble("lat")})', ${RAYON}km) and ${f}_prix is not null")
                .appendQueryParameter("order_by", "${f}_prix").appendQueryParameter("limit", "40")
                .appendQueryParameter("select", "id,adresse,ville,geom,${f}_prix,${f}_maj").build().toString()
            val h = URL(u).openConnection() as HttpURLConnection
            try {
                h.connectTimeout = 4000; h.readTimeout = 5000
                if (h.responseCode != 200) error("réponse ${h.responseCode}")
                JSONObject(h.inputStream.bufferedReader().use { it.readText() }).getJSONArray("results")
            } finally { h.disconnect() }
        }.onFailure { Log.w("Carte", "widget, prix : $it") }.getOrNull()
        if (lu != null) notes(c).edit().putString("prix", JSONObject().put("cle", k).put("f", f).put("t", System.currentTimeMillis()).put("L", lu).toString()).commit()
        WidgetCarburant.redessine(c, rate = lu == null)
        Log.i("Carte", "widget, prix : ${lu?.length()} stations")
        return lu != null
    }

    /** Les stations du relevé, de la moins chère à la plus chère ; un prix de plus de dix jours n'est pas montré. */
    fun stations(r: JSONObject, maison: JSONObject, noms: JSONArray?, maintenant: Long = System.currentTimeMillis()): List<Station> {
        val f = r.getString("f"); val L = r.getJSONArray("L"); val la = maison.getDouble("lat"); val lo = maison.getDouble("lon")
        fun d(a: Double, b: Double, x: Double, y: Double) = hypot((a - x) * 111320, (b - y) * 111320 * cos(Math.toRadians(a)))
        return (0 until L.length()).mapNotNull { i ->
            val s = L.getJSONObject(i); val g = s.optJSONObject("geom") ?: return@mapNotNull null
            val prix = s.optDouble("${f}_prix").takeIf { it > 0 } ?: return@mapNotNull null
            val maj = runCatching { java.time.OffsetDateTime.parse(s.getString("${f}_maj")).toInstant().toEpochMilli() }.getOrDefault(0L)
            if (maintenant - maj > 10 * DateUtils.DAY_IN_MILLIS) return@mapNotNull null
            val a = g.getDouble("lat"); val b = g.getDouble("lon"); val id = s.optString("id")
            var nom = ""; var pres = 350.0
            if (noms != null) for (j in 0 until noms.length()) {
                val n = noms.getJSONArray(j)
                if (n.optString(3) == id) { nom = n.getString(2); break }
                if (n.optString(3).isEmpty()) { val m = d(a, b, n.getDouble(0), n.getDouble(1)); if (m < pres) { pres = m; nom = n.getString(2) } }
            }
            Station(prix, nom.ifEmpty { s.optString("adresse").trim().lowercase(Locale.FRANCE).replaceFirstChar { it.titlecase(Locale.FRANCE) } },
                commune(s.optString("ville")),
                a, b, d(la, lo, a, b))
        }.sortedWith(compareBy({ it.prix }, { it.m }))
    }

    private val PETITS = setOf("sur", "sous", "en", "de", "du", "des", "la", "le", "les", "et", "lès", "aux", "au", "à")

    /** SAINT-MAURICE-SUR-FESSARD devient Saint-Maurice-sur-Fessard. */
    fun commune(v: String): String {
        var premier = true
        return Regex("\\p{L}+").replace(v.trim().lowercase(Locale.FRANCE)) { x ->
            if (!premier && x.value in PETITS) x.value else x.value.replaceFirstChar { it.titlecase(Locale.FRANCE) }.also { premier = false }
        }
    }

    /** Ouvre La Carte sur un lien du site. */
    fun ouvre(c: Context, p: String, code: Int): PendingIntent = PendingIntent.getActivity(c, code,
        Intent(Intent.ACTION_VIEW, Uri.parse(MainActivity.SITE + p), c, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    /** Hauteurs possibles du widget, avant Android 12. */
    fun hauteur(o: Bundle): Int = o.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 0).takeIf { it > 0 } ?: 110

    /** Demande au téléphone de poser un widget ; faux si l'écran d'accueil ne sait pas le faire. */
    fun pose(c: Context, quoi: String): Boolean {
        val g = AppWidgetManager.getInstance(c)
        val w = if (quoi == "carburant") WidgetCarburant::class.java else WidgetRecherche::class.java
        return runCatching { g.isRequestPinAppWidgetSupported && g.requestPinAppWidget(ComponentName(c, w), null, null) }.getOrDefault(false)
    }
}

/** Barre de recherche, Maison, Travail et trois envies. */
class WidgetRecherche : AppWidgetProvider() {
    override fun onUpdate(c: Context, g: AppWidgetManager, ids: IntArray) = ids.forEach { dessine(c, g, it) }
    override fun onAppWidgetOptionsChanged(c: Context, g: AppWidgetManager, id: Int, o: Bundle) = dessine(c, g, id)

    companion object {
        // textes posés ici et non dans la mise en page : l'écran d'accueil, lui, suit la langue du téléphone
        private val NOMS = listOf(Triple(R.id.w_maison, R.id.w_maison_n, R.string.maison), Triple(R.id.w_travail, R.id.w_travail_n, R.string.travail), Triple(R.id.w_carburant, R.id.w_carburant_n, R.string.carburant),
            Triple(R.id.w_pain, R.id.w_pain_n, R.string.boulangerie), Triple(R.id.w_borne, R.id.w_borne_n, R.string.borne))
        fun redessine(c: Context) { val g = AppWidgetManager.getInstance(c); g.getAppWidgetIds(ComponentName(c, WidgetRecherche::class.java)).forEach { dessine(c, g, it) } }

        private fun dessine(c: Context, g: AppWidgetManager, id: Int) = g.updateAppWidget(id,
            if (Build.VERSION.SDK_INT >= 31) RemoteViews(mapOf(SizeF(180f, 40f) to vue(c, 0), SizeF(250f, 124f) to vue(c, 1), SizeF(320f, 148f) to vue(c, 2)))
            else vue(c, Widgets.hauteur(g.getAppWidgetOptions(id)).let { if (it >= 148) 2 else if (it >= 124) 1 else 0 }))

        /** 0 : la barre et Maison ; 1 : les ronds sans leur nom ; 2 : tout. */
        fun vue(c: Context, taille: Int) = RemoteViews(c.packageName, if (taille > 0) R.layout.w_recherche else R.layout.w_recherche_petit).apply {
            setOnClickPendingIntent(R.id.w_cherche, Widgets.ouvre(c, "?ouvre=cherche", 1))
            setOnClickPendingIntent(R.id.w_maison, Widgets.ouvre(c, "?aller=maison", 2))
            val d = Langue.habille(c)
            setTextViewText(R.id.w_ou, d.getString(R.string.w_ou)); setContentDescription(R.id.w_maison, d.getString(R.string.maison))
            if (taille > 0) {
                for ((rond, nom, t) in NOMS) {
                    setViewVisibility(nom, if (taille > 1) View.VISIBLE else View.GONE)
                    setTextViewText(nom, d.getString(t)); setContentDescription(rond, d.getString(t))
                }
                setOnClickPendingIntent(R.id.w_travail, Widgets.ouvre(c, "?aller=travail", 3))
                setOnClickPendingIntent(R.id.w_carburant, Widgets.ouvre(c, "?envie=carburant", 4))
                setOnClickPendingIntent(R.id.w_pain, Widgets.ouvre(c, "?envie=boulangerie", 5))
                setOnClickPendingIntent(R.id.w_borne, Widgets.ouvre(c, "?envie=borne", 6))
            }
        }
    }
}

/** Stations les moins chères autour de Maison. */
class WidgetCarburant : AppWidgetProvider() {
    override fun onUpdate(c: Context, g: AppWidgetManager, ids: IntArray) { redessine(c); ReleveService.prevoit(c); perime(c) }
    override fun onAppWidgetOptionsChanged(c: Context, g: AppWidgetManager, id: Int, o: Bundle) = redessine(c)
    override fun onDisabled(c: Context) = ReleveService.arrete(c)

    override fun onReceive(c: Context, i: Intent) {
        if (i.action == RELIRE) { redessine(c, enCours = true); relit(c) } else super.onReceive(c, i)
    }

    private fun perime(c: Context) { val r = Widgets.releve(c); if (r == null || r.optString("cle") != Widgets.cle(c) || System.currentTimeMillis() - r.optLong("t") > DateUtils.HOUR_IN_MILLIS) relit(c) }

    private fun relit(c: Context) { val fin = goAsync(); thread { try { Widgets.relit(c.applicationContext) } finally { fin?.finish() } } }

    companion object {
        private const val RELIRE = "org.tousco.lacarte.RELIRE_PRIX"
        fun poses(c: Context): IntArray = AppWidgetManager.getInstance(c).getAppWidgetIds(ComponentName(c, WidgetCarburant::class.java))

        fun redessine(c: Context, enCours: Boolean = false, rate: Boolean = false) {
            val g = AppWidgetManager.getInstance(c)
            for (id in poses(c)) g.updateAppWidget(id,
                if (Build.VERSION.SDK_INT >= 31) RemoteViews((1..6).associate { SizeF(180f, 62f + 44f * it) to vue(c, it, enCours, rate) })
                else vue(c, ((Widgets.hauteur(g.getAppWidgetOptions(id)) - 62) / 44).coerceIn(1, 6), enCours, rate))
        }

        fun vue(c: Context, n: Int, enCours: Boolean, rate: Boolean) = RemoteViews(c.packageName, R.layout.w_carburant).apply {
            val d = Langue.habille(c); val en = Langue.code(c) == "en"
            val m = Widgets.maison(c); val r = Widgets.releve(c)?.takeIf { it.optString("cle") == Widgets.cle(c) }
            val L = if (m != null && r != null) Widgets.stations(r, m, Widgets.reglages(c).optJSONArray("noms")) else emptyList()
            setTextViewText(R.id.w_titre, d.getString(R.string.w_pres, Widgets.reglages(c).optString("fuelN").ifEmpty { d.getString(R.string.gazole) }))
            setTextViewText(R.id.w_heure, when {
                enCours -> d.getString(R.string.w_maj)
                r != null -> d.getString(R.string.w_releve, quand(d, r.optLong("t"))) + if (rate) d.getString(R.string.w_sans_reseau) else ""
                else -> d.getString(R.string.w_rayon, Widgets.RAYON)
            })
            setContentDescription(R.id.w_relire, d.getString(R.string.w_relire))
            setOnClickPendingIntent(R.id.w_tete, Widgets.ouvre(c, "?envie=carburant", 4))
            setOnClickPendingIntent(R.id.w_relire, PendingIntent.getBroadcast(c, 7, Intent(c, WidgetCarburant::class.java).setAction(RELIRE), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
            removeAllViews(R.id.w_lignes)
            setViewVisibility(R.id.w_lignes, if (L.isEmpty()) View.GONE else View.VISIBLE)
            setViewVisibility(R.id.w_message, if (L.isEmpty()) View.VISIBLE else View.GONE)
            setViewVisibility(R.id.w_relire, if (m == null) View.GONE else View.VISIBLE)
            if (L.isEmpty()) {
                setTextViewText(R.id.w_message, when {
                    m == null -> d.getString(R.string.w_definir)
                    r != null -> d.getString(R.string.w_aucun, Widgets.RAYON)
                    rate -> d.getString(R.string.w_indisponible)
                    else -> d.getString(R.string.w_lecture)
                })
                setOnClickPendingIntent(R.id.w_message, Widgets.ouvre(c, if (m == null) "?aller=maison" else "?envie=carburant", if (m == null) 2 else 4))
            }
            L.take(n).forEachIndexed { i, s ->
                addView(R.id.w_lignes, RemoteViews(c.packageName, R.layout.w_ligne).apply {
                    setTextViewText(R.id.w_prix, if (en) String.format(Locale.UK, "€%.3f", s.prix) else String.format(Locale.FRANCE, "%.3f €", s.prix))
                    setInt(R.id.w_prix, "setBackgroundResource", if (s.prix == L[0].prix) R.drawable.w_prix_bas else R.drawable.w_prix_haut)
                    setTextViewText(R.id.w_nom, s.nom)
                    setTextViewText(R.id.w_detail, d.getString(R.string.w_station, s.ville, if (s.m < 950) "${(s.m / 50).toInt() * 50} m" else String.format(if (en) Locale.UK else Locale.FRANCE, "%.1f km", s.m / 1000)))
                    setOnClickPendingIntent(R.id.w_ligne, Widgets.ouvre(c, "?aller=${s.lat},${s.lon}&nom=${Uri.encode(s.nom)}", 20 + i))
                })
            }
        }

        /** [d] est le contexte dans la langue de La Carte. */
        private fun quand(d: Context, t: Long): String {
            val h = DateFormat.getTimeFormat(d).format(Date(t))
            if (DateUtils.isToday(t)) return d.getString(R.string.w_heure_auj, h)
            val l = d.resources.configuration.locales[0]
            return d.getString(R.string.w_heure_jour, SimpleDateFormat(DateFormat.getBestDateTimePattern(l, if (l.language == "fr") "ddMM" else "dMMM"), l).format(Date(t)), h)
        }
    }
}

/** Relit les prix toutes les trois heures, seulement si le widget est posé et qu'il y a du réseau. */
class ReleveService : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        thread { val bon = Widgets.relit(applicationContext); jobFinished(p, !bon) }
        return true
    }

    override fun onStopJob(p: JobParameters) = true

    companion object {
        private const val N = 1
        fun prevoit(c: Context) {
            val j = c.getSystemService(JobScheduler::class.java)
            if (j.getPendingJob(N) != null) return
            j.schedule(JobInfo.Builder(N, ComponentName(c, ReleveService::class.java)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(3 * DateUtils.HOUR_IN_MILLIS).build())
        }
        fun arrete(c: Context) = c.getSystemService(JobScheduler::class.java).cancel(N)
    }
}
