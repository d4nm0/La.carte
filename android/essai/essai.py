"""Essai de l'application sur un téléphone simulé : trajet GPS joué, écran éteint, retour, liens, hors réseau."""
import re, json, math, os, subprocess, sys, time, urllib.request, base64
import websocket  # pip install websocket-client

PAQ = 'org.tousco.lacarte'; OUT = 'captures'; os.makedirs(OUT, exist_ok=True); BILAN = []

def adb(*a, ok=False):
    r = subprocess.run(['adb', *a], capture_output=True, text=True, timeout=90)
    if r.returncode and not ok: print('adb', a, r.stderr[:200])
    return r.stdout

sh = lambda c: adb('shell', c)

def capture(n):
    with open(f'{OUT}/{n}.png', 'wb') as f: f.write(subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True).stdout)

def note(n, bon, detail=''):
    BILAN.append((n, bool(bon))); print('OK' if bon else 'KO', '|', n, '|', str(detail)[:900], flush=True)

class Page:
    def __init__(s, ou='carte.tousco.org'):
        for _ in range(60):
            try:
                pid = sh(f'pidof {PAQ}').strip()
                adb('forward', 'tcp:9333', f'localabstract:webview_devtools_remote_{pid}')
                L = json.load(urllib.request.urlopen('http://127.0.0.1:9333/json', timeout=5))
                u = next(x for x in L if x['type'] == 'page' and ou in x['url'])['webSocketDebuggerUrl']
                s.ws = websocket.create_connection(u, timeout=60, suppress_origin=True); s.n = 0; return
            except Exception as e: err = e; time.sleep(2)
        raise RuntimeError(f'page introuvable : {err}')

    def __call__(s, js):
        s.n += 1
        s.ws.send(json.dumps({'id': s.n, 'method': 'Runtime.evaluate', 'params': {'expression': js, 'returnByValue': True, 'awaitPromise': True}}))
        while True:
            r = json.loads(s.ws.recv())
            if r.get('id') == s.n:
                if 'error' in r: return None  # objet de carte trop profond pour être renvoyé
                r = r['result']
                if 'exceptionDetails' in r: raise RuntimeError(r['exceptionDetails'].get('exception', {}).get('description', r))
                return r['result'].get('value')

    def attend(s, js, t=60):
        f = time.time() + t
        while time.time() < f:
            try:
                if s(js): return True
            except RuntimeError: pass
            time.sleep(1)
        return False

def lance(): sh(f'am start -W -n {PAQ}/.MainActivity')
def place(q): adb('emu', 'geo', 'fix', f'{q[0]:.6f}', f'{q[1]:.6f}')
def eveille(): return 'mWakefulness=Awake' in sh('dumpsys power')

def main():
    # laisse le téléphone simulé finir son premier démarrage : ses services Google redémarrent et emportent les applis ouvertes
    for x in ('com.google.android.googlequicksearchbox', 'com.google.android.apps.maps', 'com.google.android.gm', 'com.google.android.youtube', 'com.google.android.as'): sh(f'pm disable-user --user 0 {x}')
    time.sleep(75)
    # 0. données gardées à l'ancienne adresse par la version 0.1, puis mise à jour par-dessus
    adb('install', '-r', '-g', sys.argv[2]); lance(); time.sleep(20); a = Page('danmonceau.fr')
    a("localStorage.setItem('carte.fav',JSON.stringify([{k:'2.60000,48.10000',ll:[2.6,48.1],n:'Coin </script> « secret »',sub:'',note:'à l\\'ancienne \\\\ adresse',t:''}]));localStorage.setItem('carte.opt',JSON.stringify({theme:'auto',langue:'fr'}))")
    note('ancienne version', '0.1' in sh(f'dumpsys package {PAQ} | grep versionName'), a('location.href')); time.sleep(8); sh('input keyevent KEYCODE_HOME'); time.sleep(5); sh(f'am force-stop {PAQ}')
    adb('install', '-r', '-g', sys.argv[1]); adb('logcat', '-c')
    note('mise à jour installée', re.search(r'versionName = "([^"]+)"', open('android/app/build.gradle.kts').read())[1] in sh(f'dumpsys package {PAQ} | grep versionName'))
    print('Android', sh('getprop ro.build.version.release').strip(), '| WebView', sh('dumpsys webviewupdate | grep -m1 "Current WebView package"').strip())

    sh(f'am start -a android.settings.APPLICATION_DETAILS_SETTINGS -d package:{PAQ}'); time.sleep(6); capture('0-icone'); sh('input keyevent KEYCODE_HOME')
    # 1. sans réseau dès la première ouverture : message clair
    sh('cmd connectivity airplane-mode enable'); time.sleep(4); lance(); time.sleep(12); capture('1-sans-reseau')
    sh('uiautomator dump /sdcard/u.xml'); note('message sans réseau', re.search('Vérifiez la connexion|Check your connection', sh('cat /sdcard/u.xml')))
    sh('cmd connectivity airplane-mode disable'); time.sleep(12); sh(f'am force-stop {PAQ}'); place((2.7327, 47.9977)); lance()

    p = Page(); note('carte chargée', p.attend('!!window.__carte', 120)); note('relais présent', p('!!window.CarteAppli'))
    f = p("localStorage['carte.fav']"); note('favoris suivis à la nouvelle adresse', f and 'secret' in f and json.loads(f)[0]['note'] == "à l'ancienne \\ adresse" and '</script>' in f, f); note('adresse', True, p('location.href'))
    p("window.__temoin=1;location.hash='#14.6/47.9977/2.7327'"); time.sleep(3)
    p('__carte.map.jumpTo({center:[2.7327,47.9977],zoom:14.6})'); p.attend('__carte.pois.size>300', 60); time.sleep(8); capture('2-carte')
    note('lieux', p('__carte.pois.size') > 300, p('__carte.pois.size'))
    note('position de la page', p("new Promise(r=>navigator.geolocation.getCurrentPosition(g=>r(g.coords.latitude.toFixed(3)),e=>r('erreur '+e.message),{enableHighAccuracy:true,timeout:25000}))"), '')

    # 2. guidage complet, écran éteint au milieu
    p("window.__dit=[];__carte.routeVers([2.7430,48.0067],'Gare de Montargis')")
    for _ in range(25): place((2.7327, 47.9977)); time.sleep(1)
    note('trajet', p.attend('__carte.rt.R.length>0', 40)); capture('3-trajet')
    co = p('__carte.rt.R[0].co')
    p("[...document.querySelectorAll('button')].find(b=>b.textContent.includes('Démarrer le guidage')).click()"); time.sleep(3)
    d = lambda a, b: math.hypot((a[0]-b[0])*74500, (a[1]-b[1])*111320); Q = [co[0]]
    for a, z in zip(co, co[1:]):
        n = max(1, int(d(a, z)//22)); Q += [[a[0]+(z[0]-a[0])*k/n, a[1]+(z[1]-a[1])*k/n] for k in range(1, n+1)]
    print('positions à jouer', len(Q)); tiers = len(Q)//3; avant = 0
    for i, q in enumerate(Q):
        place(q); time.sleep(1.1)
        if i == tiers//2:
            capture('4-guidage'); sh('cmd uimode night yes'); time.sleep(2); capture('5-guidage-nuit')
            sh('settings put system accelerometer_rotation 0; settings put system user_rotation 1'); time.sleep(3); capture('6-guidage-paysage')
            sh('settings put system user_rotation 0; cmd uimode night no'); time.sleep(2)
            note('pas de rechargement (nuit, rotation)', p('window.__temoin===1&&!!__carte.nav()'))
        if i == tiers:
            sh('input keyevent KEYCODE_POWER'); time.sleep(2); avant = p('__dit.length'); note('écran éteint', not eveille())
            note('service actif', 'isForeground=true' in sh(f'dumpsys activity services {PAQ}'))
        if i == 2*tiers: note('position suivie écran éteint', p('__carte.nav().at') or 0, f"{p('Math.round(__carte.nav().at)')} m sur {p('Math.round(__carte.nav().L)')}, page {p('document.visibilityState')}")
    for _ in range(3): place(Q[-1]); time.sleep(1.2)
    dit = p('__dit'); note('écran resté éteint', not eveille()); note('annonces écran éteint', len(dit) > avant, dit[avant:])
    note('arrivée annoncée', any('arrivé' in x for x in dit)); print('toutes', dit)
    time.sleep(12); note('service arrêté après arrivée', 'GuidageService' not in sh(f'dumpsys activity services {PAQ} | grep ServiceRecord'))
    sh('input keyevent KEYCODE_WAKEUP; wm dismiss-keyguard'); time.sleep(3); capture('7-arrivee')
    p("[...document.querySelectorAll('button')].find(b=>b.textContent==='Quitter').click()"); time.sleep(1)

    # 3. notification et arrêt depuis la notification
    place(Q[0]); p("__carte.routeVers([2.7430,48.0067],'Gare de Montargis')"); p.attend('__carte.rt.R.length>0', 40)
    p("[...document.querySelectorAll('button')].find(b=>b.textContent.includes('Démarrer le guidage')).click()")
    for q in Q[:6]: place(q); time.sleep(1.2)
    sh('input keyevent KEYCODE_HOME'); time.sleep(1); sh('cmd statusbar expand-notifications'); time.sleep(3); capture('8-notification')
    note('notification', 'carte' in sh('dumpsys notification --noredact | grep -A40 "pkg=org.tousco"').lower(), sh('dumpsys notification --noredact | grep -E "android.title=.*(m|km) :"').strip()[:200])
    sh('cmd statusbar collapse'); time.sleep(1); lance(); time.sleep(2)
    sh('input keyevent KEYCODE_BACK'); time.sleep(2); note('retour garde le guidage', p('!!__carte.nav()'))
    lance(); time.sleep(1); p("[...document.querySelectorAll('button')].find(b=>b.textContent==='Quitter').click()"); time.sleep(3)
    note('service arrêté en quittant', 'GuidageService' not in sh(f'dumpsys activity services {PAQ} | grep ServiceRecord'))

    # 4. liens geo:, bouton retour, partage, export
    sh(f'am start -a android.intent.action.VIEW -d "geo:0,0?q=48.0021,2.7402(Essai)" -p {PAQ}'); time.sleep(5)
    t = p("document.querySelector('.sheet').innerText"); note('lien geo', 'Essai' in t, t[:80]); capture('9-lien')
    sh('input keyevent KEYCODE_BACK'); time.sleep(2); note('retour ferme la fiche', p("document.querySelector('.sheet').hidden"))
    p("__carte.showPoint([2.74,48],'Essai')"); time.sleep(1); p("[...document.querySelectorAll('button')].find(b=>b.textContent==='Partager').click()"); time.sleep(4); capture('10-partage')
    f = sh('dumpsys activity activities | grep -E "ResumedActivity"'); note('partage', 'hooser' in f or 'Resolver' in f, f.strip()[:200]); sh('input keyevent KEYCODE_BACK'); time.sleep(2); lance()
    p("CarteAppli.postMessage(JSON.stringify({a:'fichier',n:'ma-carte.geojson',t:'{}'}))"); time.sleep(5); capture('11-export')
    f = sh('dumpsys activity activities | grep -E "ResumedActivity"'); note('export', 'ocumentsui' in f, f.strip()[:200]); sh('input keyevent KEYCODE_BACK'); time.sleep(2)

    # transfert reçu depuis le navigateur, appli ouverte puis fermée
    tr = "TY2xCsMwDER_RWh2gi3SpOmaH8jQLfVgqAId6oBll0LIv1emQzsd9w7u7fjCCzgDuGouC7WDge5swCqawnor1vII9wLzljL-w1oypxREGL4o_xay1DeOGurRe-1vvd_xGR6yxWpSkVq7oR1PujpIhavlypINzCFGFvTH8QE"
    ouvre = lambda: sh(f"am start 'intent://carte.tousco.org/#transfert={tr}#Intent;scheme=https;package={PAQ};S.browser_fallback_url=https%3A%2F%2Fcarte.tousco.org;end'")
    lance(); ouvre(); time.sleep(4); t = p("document.querySelector('.sheet').innerText"); note('transfert, appli ouverte', 'Recevoir ces données' in t, t[:200])
    sh(f'am force-stop {PAQ}'); ouvre(); p = Page(); p.attend('!!window.__carte', 90); time.sleep(4); t = p("document.querySelector('.sheet').innerText"); note('transfert, appli fermée', 'Recevoir ces données' in t, t[:200]); capture('13-transfert')
    p("[...document.querySelectorAll('.sheet button')].find(b=>b.textContent==='Ajouter').click()"); time.sleep(2)
    note('transfert enregistré', p("JSON.parse(localStorage['carte.fav']).some(f=>f.n==='Café du Port'&&f.note==='terrasse été')&&JSON.parse(localStorage['carte.fixe']).maison.n.includes('Pannes')")); sh('input keyevent KEYCODE_BACK'); time.sleep(1)

    # position à l'ouverture
    sh(f'am force-stop {PAQ}'); place((4.8357, 45.764)); lance(); p = Page(); p.attend('!!window.__carte', 90)
    for _ in range(12): place((4.8357, 45.764)); time.sleep(1)
    note('carte centrée sur la position', p("(c=>Math.abs(c.lng-4.8357)<.02&&Math.abs(c.lat-45.764)<.02)(__carte.map.getCenter())"), p("__carte.map.getCenter().toString()+' '+__carte.geo._watchState")); capture('14-position')
    sh('input keyevent KEYCODE_HOME'); time.sleep(80); l = sh('dumpsys location'); i = l.find('gps provider'); g = l[i:i+2500]
    note('GPS coupé en arrière-plan', not [x for x in g.splitlines() if PAQ in x and 'foreground' in x.lower() and 'inactive' not in x.lower()], ' / '.join(x.strip() for x in g.splitlines() if PAQ in x)[:400])
    place((-1.6778, 48.1173)); lance(); time.sleep(2); p = Page()
    for _ in range(12): place((-1.6778, 48.1173)); time.sleep(1)
    note('recentrée au retour', p("Math.abs(__carte.map.getCenter().lng+1.6778)<.02"), p("__carte.map.getCenter().toString()"))

    # connexion OpenStreetMap : page d'autorisation dans le navigateur, puis retour dans l'appli avec un code sans valeur
    lance(); p = Page(); p("[...document.querySelectorAll('button')].find(b=>b.textContent==='Réglages').click()"); time.sleep(1)
    p("[...document.querySelectorAll('.sheet button')].find(b=>b.textContent==='Se connecter').click()"); time.sleep(8); capture('15-osm')
    f = sh('dumpsys activity activities | grep -E "ResumedActivity"'); note('autorisation dans le navigateur', PAQ not in f, f.strip()[:200])
    st = p("JSON.parse(localStorage['carte.osmP']).state"); note('demande gardée', st and st[0] == 'a')
    sh(f"am start 'intent://www.danmonceau.fr/La.carte/?code=essai-sans-valeur&state={st}#Intent;scheme=https;package={PAQ};end'"); p.attend("document.querySelector('.sheet').innerText.includes('Connexion impossible')", 40); t = p("document.querySelector('.sheet').innerText"); note('retour dans l\'appli', 'Connexion impossible' in t, t[:200]); capture('16-osm-retour')
    sh('input keyevent KEYCODE_BACK'); time.sleep(1)

    # 5. zone téléchargée, puis hors réseau sans la copie automatique
    try:
        sh(f'am force-stop {PAQ}'); lance(); z = Page(); z.attend('!!window.__carte', 60); time.sleep(4)
        clic = lambda t: z(f"(()=>{{const b=[...document.querySelectorAll('.sheet button')].find(b=>b.textContent==='{t}');b?.click();return!!b}})()")
        z("document.querySelector('#bLay').click()"); time.sleep(1); clic('Cartes hors réseau'); time.sleep(3)
        z("(()=>{const s=document.querySelector('#zR');s.value='10';s.onchange()})()"); time.sleep(2); clic('Télécharger')
        fini = z.attend("JSON.parse(localStorage.getItem('carte.zonesHR')||'[]').length===1", 240); note('zone téléchargée', fini, z("localStorage.getItem('carte.zonesHR')")); capture('11-zone')
        z("caches.delete('carte-tuiles-1').then(()=>1)"); time.sleep(2)
    except Exception as e: note('zone téléchargée', False, e)
    # 5. hors réseau après une première visite
    sh(f'am force-stop {PAQ}'); sh('cmd connectivity airplane-mode enable'); time.sleep(4); lance()
    try: q = Page(); note('ouverture hors réseau', q.attend('!!window.__carte', 60))
    except RuntimeError as e: note('ouverture hors réseau', False, e)
    time.sleep(8)
    try: n = q("__carte.map.queryRenderedFeatures().filter(f=>f.source==='openmaptiles').length"); note('carte et lieux dans la zone, sans réseau', n > 5 and q('__carte.pois.size') > 5, (n, q('__carte.pois.size')))
    except Exception as e: note('carte et lieux dans la zone, sans réseau', False, e)
    time.sleep(6); capture('12-hors-reseau'); sh('cmd connectivity airplane-mode disable')

if __name__ == '__main__':
    try: main()
    except Exception as e: import traceback; traceback.print_exc(); note('essai interrompu', False, e); capture('erreur')
    L = adb('logcat', '-d', '-v', 'time'); open(f'{OUT}/journal.txt', 'w').write(L)
    print('\n'.join(x[:220] for x in L.splitlines() if ' I/Carte' in x or ' W/Carte' in x or 'FATAL' in x or 'AndroidRuntime: ' in x and PAQ in x)[:7000])
    R = [n for n, b in BILAN if not b]; print('BILAN', len(BILAN)-len(R), '/', len(BILAN), R); sys.exit(bool(R))
