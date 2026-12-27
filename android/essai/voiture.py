"""Essai de la carte de la voiture : banc 800 x 480 (sans Android Auto), écran du téléphone éteint, puis deux pages à la fois."""
import json, os, re, subprocess, sys, time
sys.argv.append(''); PAQ = 'org.tousco.lacarte'; OUT = 'captures'; os.makedirs(OUT, exist_ok=True); BILAN = []
def adb(*a): return subprocess.run(['adb', *a], capture_output=True, text=True, timeout=90).stdout
sh = lambda c: adb('shell', c)
def capture(n): open(f'{OUT}/v-{n}.png', 'wb').write(subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True).stdout)
def note(n, bon, d=''): BILAN.append((n, bool(bon))); print('OK' if bon else 'KO', '| voiture,', n, '|', str(d)[:500], flush=True)
def journal():
    return [json.loads(m[1]) for m in re.finditer(r'voiture : (\{.*\})\s*$', adb('logcat', '-d', '-v', 'raw', '-s', 'Carte:I'), re.M) if m[1].count('{') == m[1].count('}')]
def attend(a, f=lambda m: True, t=90):
    z = time.time() + t
    while time.time() < z:
        L = [m for m in journal() if m.get('a') == a and f(m)]
        if L: return L[-1]
        time.sleep(1.5)
def ordre(**k): sh("am start -n %s/.BancVoiture --es ordre '%s'" % (PAQ, json.dumps(k, ensure_ascii=False)))
def place(q): adb('emu', 'geo', 'fix', f'{q[0]:.6f}', f'{q[1]:.6f}')
def main():
    sh(f'am force-stop {PAQ}'); adb('logcat', '-c'); place((2.7327, 47.9977)); sh(f'am start -W -n {PAQ}/.BancVoiture')
    note('page prête', attend('vpret')); time.sleep(12); capture('1-jour')
    ordre(f='lieux'); m = attend('vlieux'); note('favoris du téléphone', m and any(x['n'] for x in m['L']), m); note('pastilles de couleur', m and m.get('I', 0) > 0, m and m.get('I'))
    ordre(f='cherche', t='station essence', id=1); m = attend('vres'); note('recherche', m and len(m['L']) > 2, m and [x['n'] for x in m['L']][:4])
    ordre(f='vnuit', v=True); time.sleep(12); capture('2-nuit'); adb('logcat', '-c')
    for _ in range(3): place((2.7327, 47.9977)); time.sleep(1)
    ordre(f='va', lat=48.0067, lon=2.7430, n='Gare de Montargis'); m = attend('vtraj', lambda m: m['etat'] == 'ok'); note('itinéraire', m, m); time.sleep(5); capture('3-trajet')
    ordre(f='demarre', essai=1); m = attend('vetape', lambda m: m['rs'] > 0 and 'Recherche' not in m['av']); note('manœuvre', m, m); time.sleep(15); capture('4-guidage')
    note('service de position', 'isForeground=true' in sh(f'dumpsys activity services {PAQ}'))
    a = attend('vetape')['rd']; sh('input keyevent KEYCODE_POWER'); time.sleep(20); b = attend('vetape')['rd']; note('avance, téléphone éteint', b < a - 60, f'{a} puis {b} m')
    sh('input keyevent KEYCODE_WAKEUP; wm dismiss-keyguard'); time.sleep(3); m = attend('arrive', t=240); note('arrivée', m); capture('5-arrivee')
    note('voix', 'arrivé' in adb('logcat', '-d', '-v', 'raw', '-s', 'Carte:I')); ordre(f='arrete'); time.sleep(3)
    note('service arrêté', 'GuidageService' not in sh(f'dumpsys activity services {PAQ} | grep ServiceRecord'))
if __name__ == '__main__':
    try: main()
    except Exception as e: import traceback; traceback.print_exc(); note('essai interrompu', False, e); capture('erreur')
    L = adb('logcat', '-d', '-v', 'time'); print('\n'.join(x[:260] for x in L.splitlines() if ' W/Carte' in x or 'FATAL' in x or 'AndroidRuntime: ' in x and PAQ in x)[:4000])
    R = [n for n, b in BILAN if not b]; print('BILAN VOITURE', len(BILAN)-len(R), '/', len(BILAN), R); sys.exit(bool(R))
