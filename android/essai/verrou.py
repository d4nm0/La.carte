"""Verrou du téléphone : tant que La Carte est ouverte sur l'écran de la voiture, le téléphone n'affiche qu'un panneau."""
import re, sys, time, traceback
from voiture import PAQ, BILAN, adb, sh, capture, attend, ordre, place
import voiture
def note(n, bon, d=''): BILAN.append((n, bool(bon))); print('OK' if bon else 'KO', '| verrou,', n, '|', str(d)[:400], flush=True)
def textes():
    sh('uiautomator dump /sdcard/u.xml'); return ' | '.join(t for t in re.findall(r'(?:text|content-desc)="([^"]+)"', sh('cat /sdcard/u.xml')))
def voit(motif, oui=True, t=60):
    z = time.time() + t; d = time.time(); x = ''
    while time.time() < z:
        x = textes()
        if x and bool(re.search(motif, x)) == oui: return round(time.time() - d, 1), x
        time.sleep(1)
    print('   vu :', x[:500]); return None
TEL = f'am start -W -n {PAQ}/.MainActivity'; V = 'écran de votre voiture'
def main():
    sh(f'am force-stop {PAQ}'); adb('logcat', '-c'); place((2.7327, 47.9977)); sh(TEL); time.sleep(25); capture('l1-seul')
    note('sans voiture, téléphone normal', not re.search(V, textes()))
    sh(f'am start -W -n {PAQ}/.BancVoiture'); note('écran de la voiture prêt', attend('vpret')); ordre(f='lieux'); time.sleep(2)
    sh(TEL); r = voit(V); note('téléphone verrouillé', r, r); time.sleep(1); capture('l2-verrou')
    sh('input tap 540 300'); sh('input tap 200 1900'); time.sleep(2); note('toucher sans effet', re.search(V, textes()) and not re.search('Favoris|Réglages', textes()))
    sh("am start -W -a android.intent.action.VIEW -d 'geo:0,0?q=48.0067,2.7430(Chez%20Paul)' -p " + PAQ); r = voit('Chez Paul est dans la liste', t=25); note('lieu envoyé à la voiture', r, r); capture('l3-lieu')
    m = attend('vlieux', lambda m: any(x['n'] == 'Chez Paul' for x in m['L']), 20); note('lieu reçu par la voiture', m, m and [x['n'] for x in m['L']])
    r = voit('utiliser le téléphone', t=60); note("bouton à l'arrêt", r, r); capture('l4-arret')
    ordre(f='vferme'); time.sleep(1); sh(TEL); r = voit(V, False, 40); note('voiture débranchée, téléphone rendu', r, r); time.sleep(1); capture('l5-rendu')
if __name__ == '__main__':
    try: main()
    except Exception as e: traceback.print_exc(); note('essai interrompu', False, e); capture('erreur')
    L = adb('logcat', '-d', '-v', 'time'); print('\n'.join(x[:260] for x in L.splitlines() if ' W/Carte' in x or 'FATAL' in x)[:3000])
    R = [n for n, b in BILAN if not b]; print('BILAN VERROU', len(BILAN) - len(R), '/', len(BILAN), R); sys.exit(bool(R))
