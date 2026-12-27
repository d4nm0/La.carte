package org.tousco.lacarte

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.util.Log
import androidx.car.app.notification.CarAppExtender
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import org.json.JSONObject

/**
 * Garde le guidage vivant quand l'écran s'éteint ou qu'une autre application passe devant.
 * Lit la position du téléphone et la transmet à la page, qui calcule la suite du trajet.
 */
class GuidageService : Service(), LocationListener {
    private val gps by lazy { getSystemService(LocationManager::class.java) }
    private var eveil: PowerManager.WakeLock? = null
    private var precis = 0L
    private var dest = ""
    private var ligne1 = ""
    private var ligne2 = ""

    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(i: Intent?, drapeaux: Int, id: Int): Int {
        when (i?.action) {
            DEBUT -> commence(i.getStringExtra("n").orEmpty())
            ETAPE -> if (ouvert) etape(i.getStringExtra("d").orEmpty(), i.getStringExtra("t").orEmpty(), i.getStringExtra("r").orEmpty()) else stopSelf()
            ARRIVE -> {
                arreteGps()
                (application as Appli).voix.ensuite { if (!ouvert || arrive) stopSelf() }
                arrive = true
            }
            STOP -> { (application as Appli).versGuide(JSONObject().put("k", "stop")); stopSelf() }
            else -> stopSelf()
        }
        return START_NOT_STICKY
    }

    private var arrive = false

    @SuppressLint("MissingPermission", "WakelockTimeout")
    private fun commence(n: String) {
        dest = n; ligne1 = "Vers $n"; ligne2 = "Recherche de votre position…"; arrive = false
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CANAL, "Guidage en cours", NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) })
        try {
            ServiceCompat.startForeground(this, 1, notif(),
                if (Build.VERSION.SDK_INT >= 29) ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION else 0)
        } catch (e: Exception) { // position refusée entre-temps, ou démarrage interdit par le système
            Log.w("Carte", "guidage impossible", e); gps("Position refusée : autorisez-la dans les réglages."); stopSelf(); return
        }
        ouvert = true
        if (eveil == null) eveil = getSystemService(PowerManager::class.java)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "carte:guidage").apply { acquire(12 * 3600_000L) }
        gps.removeUpdates(this)
        val sources = gps.allProviders.filter { it in SOURCES }
        for (s in sources) try { gps.requestLocationUpdates(s, 1000L, 0f, this, Looper.getMainLooper()) }
            catch (e: Exception) { Log.w("Carte", "source $s", e) }
        if (sources.none { gps.isProviderEnabled(it) }) gps("Activez la localisation du téléphone.")
    }

    override fun onLocationChanged(l: Location) {
        // le GPS prime ; le réseau ne sert qu'à l'attendre
        val t = SystemClock.elapsedRealtime()
        if (l.provider == LocationManager.GPS_PROVIDER) precis = t else if (precis != 0L && t - precis < 15_000) return
        (application as Appli).versGuide(JSONObject().apply {
            put("k", "pos"); put("lat", l.latitude); put("lon", l.longitude); put("t", l.time)
            put("pr", if (l.hasAccuracy()) l.accuracy.toDouble() else 50.0)
            if (l.hasSpeed()) put("vit", l.speed.toDouble())
            if (l.hasBearing()) put("cap", l.bearing.toDouble())
        })
    }

    override fun onProviderDisabled(p: String) { if (p == LocationManager.GPS_PROVIDER) gps("Activez la localisation du téléphone.") }
    override fun onProviderEnabled(p: String) { if (p == LocationManager.GPS_PROVIDER) gps("Recherche de votre position…") }
    @Deprecated("Appelée par les anciennes versions d'Android")
    override fun onStatusChanged(p: String?, s: Int, b: Bundle?) {}

    private fun gps(e: String) { (application as Appli).versGuide(JSONObject().put("k", "gps").put("e", e)) }

    private fun etape(d: String, t: String, r: String) {
        val a = if (d.isEmpty()) t else "$d : $t"
        if (a == ligne1 && r == ligne2) return
        ligne1 = a; ligne2 = r
        getSystemService(NotificationManager::class.java).notify(1, notif())
    }

    private fun notif(): Notification {
        val ouvre = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val stop = PendingIntent.getService(this, 1, Intent(this, GuidageService::class.java).setAction(STOP), PendingIntent.FLAG_IMMUTABLE)
        return NotificationCompat.Builder(this, CANAL).setSmallIcon(R.drawable.guidage).setColor(getColor(R.color.marque))
            .setContentTitle(ligne1).setContentText(ligne2).setSubText(dest).setContentIntent(ouvre)
            .setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false).setSilent(true)
            .setCategory(NotificationCompat.CATEGORY_NAVIGATION).setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .addAction(0, "Arrêter", stop)
            .extend(CarAppExtender.Builder().setImportance(NotificationManager.IMPORTANCE_LOW).build()).build()
    }

    private fun arreteGps() { gps.removeUpdates(this) }

    /** Application balayée de la liste des applications récentes : la page n'existe plus, on arrête. */
    override fun onTaskRemoved(i: Intent?) { if ((application as Appli).voiture) return; (application as Appli).voix.tais(); stopSelf() }

    override fun onDestroy() {
        ouvert = false
        arreteGps()
        eveil?.let { if (it.isHeld) it.release() }; eveil = null
        super.onDestroy()
    }

    companion object {
        const val DEBUT = "debut"; const val ETAPE = "etape"; const val ARRIVE = "arrive"; const val STOP = "stop"
        private const val CANAL = "guidage"
        private val SOURCES = setOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
        var ouvert = false; private set

        fun intention(c: Context, a: String) = Intent(c, GuidageService::class.java).setAction(a)
    }
}
