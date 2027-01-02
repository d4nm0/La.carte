"""Les widgets : posés depuis Réglages, lus à l'écran d'accueil, puis touchés."""
import re, runpy, sys, time, json
M = runpy.run_path('android/essai/essai.py', run_name='outils')
sh, adb, note, capture, lance, place, Page = (M[k] for k in ('sh', 'adb', 'note', 'capture', 'lance', 'place', 'Page')); P = 'org.tousco.lacarte'
def ecran(): sh('uiautomator dump /sdcard/u.xml'); return sh('cat /sdcard/u.xml')
def ou(motif, x=None):
    for n in re.findall(r'<node [^>]*>', x or ecran()):
        t = re.search(r' text="([^"]*)"', n)[1], re.search(r'content-desc="([^"]*)"', n)[1]
        if any(re.search(motif, v) for v in t if v):
            a, b, c, d = map(int, re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n).groups()); return (a+c)//2, (b+d)//2
def touche(motif, essais=8):
    for _ in range(essais):
        q = ou(motif)
        if q: sh(f'input tap {q[0]} {q[1]}'); return True
        time.sleep(1.5)
    return False
def fiche(p, mot, t=40): p.attend(f"document.querySelector('.sheet').innerText.includes({json.dumps(mot)})", t); return p("document.querySelector('.sheet').innerText.replace(/\\n+/g,' | ').slice(0,160)") or ''
def tout():
    # le simulateur doit avoir fini son premier démarrage et retrouvé le réseau après l'essai précédent
    sh('cmd connectivity airplane-mode disable'); d = time.time()
    while time.time()-d < 120 and (float(sh('cat /proc/uptime').split()[0]) < 150 or '1 received' not in sh('ping -c 1 -W 2 carte.tousco.org')): time.sleep(3)
    sh(f'pm clear {P}')
    for x in ('ACCESS_FINE_LOCATION', 'ACCESS_COARSE_LOCATION', 'POST_NOTIFICATIONS'): sh(f'pm grant {P} android.permission.{x}')
    place((2.7327, 47.9977)); adb('logcat', '-c'); lance(); p = Page(); note('carte chargée', p.attend('!!window.__carte', 120)); time.sleep(6)
    # le téléphone simulé est en anglais : La Carte réglée en français, widgets compris
    p("localStorage['carte.opt']=JSON.stringify({langue:'fr'});location.reload()"); time.sleep(4); p = Page(); p.attend('!!window.__carte', 60); time.sleep(4)
    clic = lambda t: p(f"[...document.querySelectorAll('button')].find(b=>b.textContent==={json.dumps(t)}).click()")
    for n, t in (('recherche', 'Recherche et raccourcis'), ('carburant', 'Prix du carburant')):
        clic('Réglages'); time.sleep(1); clic(t); time.sleep(4); capture(f'w-pose-{n}'); note(f'pose du widget {n}', touche(r'(?i)^(add to home screen|add automatically|ajouter.*|add)$')); time.sleep(3)
    sh('input keyevent KEYCODE_HOME'); time.sleep(4)
    for _ in range(12):  # premier démarrage chargé : Android livre parfois la mise à jour en retard
        x = ecran()
        if 'définir Maison' in x: break
        time.sleep(3)
    capture('w-1-sans-maison'); note('widgets posés', 'Où allez-vous' in x and 'près de Maison' in x); note('demande Maison', 'définir Maison' in x)
    note('relevé prévu', P in sh('dumpsys jobscheduler | grep -E "JOB #.*lacarte"'))
    # Maison définie dans l'application : le widget se remplit
    lance(); time.sleep(2); p("localStorage['carte.fixe']=JSON.stringify({maison:{ll:[2.7327,47.9977],n:'Montargis'}});location.reload()"); time.sleep(4); p = Page(); p.attend('!!window.__carte', 60); time.sleep(12)
    p.attend("JSON.parse(localStorage['carte.stN']||'{\"L\":[]}').L.length>0", 60); time.sleep(3)
    sh('input keyevent KEYCODE_HOME'); time.sleep(4); capture('w-2-prix'); x = ecran(); prix = re.findall(r'text="(\d,\d{3} €)"', x); note('prix affichés', prix and prix == sorted(prix), prix); note('relevé à l\'heure', 'Relevé à' in x)
    note('noms des stations', any(e in x for e in ('Carrefour', 'Intermarché', 'Total', 'Super U', 'Leclerc')), re.findall(r'text="([^"]*, à [^"]*)"', x))
    sh('cmd uimode night yes'); time.sleep(4); capture('w-3-nuit'); sh('cmd uimode night no'); time.sleep(3)
    # chaque geste, application ouverte
    note('toucher Maison', touche('^Maison$')); t = fiche(p, 'Vers Maison'); note('trajet vers Maison', 'Vers Maison' in t, t); sh('input keyevent KEYCODE_HOME'); time.sleep(2)
    for _ in range(3):
        note('toucher Boulangerie', touche('^Boulangerie$')); time.sleep(3); print('  à l\'écran :', sh('dumpsys activity activities | grep -m1 -E "ResumedActivity"').strip()[-60:], p("document.querySelector('.sheet').innerText.slice(0,40)")); t = fiche(p, 'autour', 20)
        if 'résultat' in t: break
        sh('input keyevent KEYCODE_HOME'); time.sleep(3)
    note('boulangeries', 'Boulangerie' in t and 'résultat' in t, t); sh('input keyevent KEYCODE_HOME'); time.sleep(2)
    touche('Où allez-vous'); time.sleep(4); k = 'mInputShown=true' in sh('dumpsys input_method'); note('recherche prête', p("document.activeElement.id") == 'q', f'clavier {k}'); note('clavier ouvert', k); capture('w-4-recherche'); sh('input keyevent KEYCODE_HOME'); time.sleep(2)
    # application fermée : la station la moins chère
    sh(f'am kill {P}'); time.sleep(2); q = ou(prix[0]) if prix else None
    if q: sh(f'input tap {q[0]} {q[1]}'); time.sleep(3); p = Page(); p.attend('!!window.__carte', 60); t = fiche(p, 'Vers '); note('trajet vers la station', 'Vers ' in t, t); capture('w-5-station'); sh('input keyevent KEYCODE_HOME'); time.sleep(2)
    # sans réseau : l'ancien relevé reste
    sh('cmd connectivity airplane-mode enable'); time.sleep(4); touche('Mettre à jour les prix'); time.sleep(8); x = ecran(); note('sans réseau, prix gardés', bool(re.search(r'text="\d,\d{3} €"', x)) and 'pas de réseau' in x); capture('w-6-sans-reseau')
    sh('cmd connectivity airplane-mode disable'); time.sleep(12); touche('Mettre à jour les prix'); time.sleep(8); x = ecran(); note('réseau revenu', 'Relevé à' in x and 'pas de réseau' not in x)
try: tout()
except Exception as e: import traceback; traceback.print_exc(); note('essai interrompu', False, e); capture('w-erreur')
print('\n'.join(x[:200] for x in adb('logcat', '-d', '-v', 'time').splitlines() if '/Carte' in x or 'FATAL' in x or 'AndroidRuntime: ' in x and P in x)[-3000:])
R = [n for n, b in M['BILAN'] if not b]; print('BILAN', len(M['BILAN'])-len(R), '/', len(M['BILAN']), R); sys.exit(bool(R))
