"""Téléphone en anglais : page, voix, notification, widgets et écran de la voiture suivent. À lancer après les autres essais."""
import json, re, runpy, sys, time
M = runpy.run_path('android/essai/essai.py', run_name='outils'); V = runpy.run_path('android/essai/voiture.py', run_name='outils')
sh, adb, note, capture, lance, place, Page = (M[k] for k in ('sh', 'adb', 'note', 'capture', 'lance', 'place', 'Page')); P = 'org.tousco.lacarte'
voix = lambda: re.findall(r'voix : (.*) \((\w\w)\)\s*$', adb('logcat', '-d', '-v', 'raw', '-s', 'Carte:I'), re.M)
def tout():
    sh(f'am force-stop {P}'); adb('logcat', '-c'); place((2.7327, 47.9977)); lance(); p = Page(); p.attend('!!window.__carte', 90)
    p("localStorage['carte.opt']=JSON.stringify({});localStorage.removeItem('carte.voix');location.reload()"); time.sleep(4); p = Page(); note('page en anglais', p.attend('!!window.__carte', 90) and p('document.documentElement.lang') == 'en', p('navigator.language+" "+navigator.userAgent.slice(-40)')); time.sleep(5)
    p("window.__dit=[];__carte.routeVers([2.7430,48.0067],'Gare de Montargis')")
    for _ in range(8): place((2.7327, 47.9977)); time.sleep(1)
    p.attend('__carte.rt.R.length>0', 40); time.sleep(2); co = p('__carte.rt.R[0].co'); capture('en-1-trajet')
    note('départ', p("(()=>{const b=[...document.querySelectorAll('button')].find(b=>b.offsetParent&&b.textContent.trim()==='Start');b?.click();return!!b})()")); time.sleep(3)
    for q in co[:10]: place(q); time.sleep(1.4)
    capture('en-2-guidage'); v = voix(); note('voix en anglais', v and all(l == 'en' for _, l in v) and not any(re.search('[Tt]ournez|parti|Dirigez', t) for t, _ in v), v); note('voix anglaise trouvée', 'voix absente' not in adb('logcat', '-d', '-s', 'Carte'))
    sh('input keyevent KEYCODE_HOME'); time.sleep(1); sh('cmd statusbar expand-notifications'); time.sleep(3); capture('en-3-notification'); n = sh('dumpsys notification --noredact | grep -A60 "pkg=org.tousco"')
    note('notification en anglais', re.search('"Stop"|Stop', n) and not re.search('Arrêter|Arrivée|Vers ', n), re.findall(r'android\.(?:title|text)=\S+ \(?([^\n]*)', n)[:3]); sh('cmd statusbar collapse'); time.sleep(1)
    lance(); time.sleep(2); p("[...document.querySelectorAll('button')].find(b=>b.textContent==='Exit')?.click()"); time.sleep(2)
    sh('input keyevent KEYCODE_HOME'); time.sleep(5); sh('uiautomator dump /sdcard/u.xml'); x = sh('cat /sdcard/u.xml'); capture('en-4-widgets')
    note('widgets en anglais', 'Where to?' in x and 'near Home' in x and 'Bakery' in x and not re.search('Boulangerie|près de Maison', x), re.findall(r'text="([^"]+)"', x)[:14])
    # la voiture
    ordre, attend = V['ordre'], V['attend']; sh(f'am force-stop {P}'); adb('logcat', '-c'); place((2.7327, 47.9977)); sh(f'am start -W -n {P}/.BancVoiture'); note('voiture prête', attend('vpret')); time.sleep(8)
    ordre(f='cherche', t='bakery', id=1); m = attend('vres'); note('voiture, recherche en anglais', m and len(m['L']) > 0, m and [(x['n'], x['s']) for x in m['L']][:3])
    for _ in range(3): place((2.7327, 47.9977)); time.sleep(1)
    ordre(f='va', lat=48.0067, lon=2.7430, n='Gare de Montargis'); m = attend('vtraj', lambda m: m['etat'] == 'ok'); note('voiture, itinéraire', m, m); ordre(f='demarre', essai=1)
    m = attend('vetape', lambda m: m['rs'] > 0 and 'location' not in m['av']); time.sleep(12); v = voix(); note('voiture, consigne en anglais', m and not re.search('Tournez|Prenez|Continuez', m['t']), m and m['t']); note('voiture, voix en anglais', v and all(l == 'en' for _, l in v), v[:4]); capture('en-5-voiture'); ordre(f='arrete'); time.sleep(2)
try: tout()
except Exception as e: import traceback; traceback.print_exc(); note('essai interrompu', False, e); capture('en-erreur')
print('\n'.join(x[:200] for x in adb('logcat', '-d', '-v', 'time').splitlines() if ' W/Carte' in x or 'FATAL' in x or 'AndroidRuntime: ' in x and P in x)[-2500:])
R = [n for n, b in M['BILAN'] if not b]; print('BILAN ANGLAIS', len(M['BILAN'])-len(R), '/', len(M['BILAN']), R); sys.exit(bool(R))
