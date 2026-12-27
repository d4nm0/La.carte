"""L'écran de la voiture change de disposition : la carte doit toujours remplir sa surface, avec l'ancienne et la nouvelle méthode."""
import runpy, sys, time
V = runpy.run_path('android/essai/voiture.py', run_name='outils'); g = V['ordre'], V['attend'], V['note'], V['capture'], V['sh'], V['adb']
ordre, attend, note, capture, sh, adb = g; P = 'org.tousco.lacarte'
print(adb('shell', 'wm density'), adb('shell', 'dumpsys package com.google.android.webview | grep versionName'))
def mesure(n, im):
    adb('logcat', '-c'); m = None
    for _ in range(3):
        ordre(f='vmesure'); m = attend('vmesure', t=12)
        if m: break
    note(n, m and abs(m['k'] - 1) < .03, m); capture(im)
def taille(l, h, d): ordre(f='vtaille', l=l, h=h, dpi=d, methode=0); time.sleep(5)
T = ((800, 480, 160), (1200, 620, 160), (720, 620, 160), (1200, 620, 200), (720, 620, 200), (800, 480, 160))
sh(f'am force-stop {P}'); adb('logcat', '-c'); sh(f'am start -W -n {P}/.BancVoiture'); note('page prête', attend('vpret')); time.sleep(8)
for i, t in enumerate(T): taille(*t); mesure('taille %dx%d@%d' % t, f'd-{i}')
# la voiture retire la surface puis la rend, comme en passant par une autre application
ordre(f='vretire', v=True); time.sleep(4); ordre(f='vretire', v=False); time.sleep(4); mesure('surface rendue', 'd-6'); taille(1200, 620, 200)
for _ in range(3): V['place']((2.7327, 47.9977)); time.sleep(1)
ordre(f='va', lat=48.0067, lon=2.7430, n='Gare de Montargis'); note('itinéraire', attend('vtraj', lambda m: m['etat'] == 'ok')); time.sleep(3)
ordre(f='demarre', essai=1); a = attend('vetape', lambda m: m['rs'] > 0); time.sleep(10); mesure('guidage, plein écran', 'd-7')
taille(720, 620, 200); time.sleep(4); mesure('guidage, carte et musique', 'd-8')
ordre(f='vretire', v=True); time.sleep(6); ordre(f='vretire', v=False); taille(1200, 620, 200); time.sleep(4); mesure('guidage, surface rendue plus grande', 'd-9')
b = attend('vetape'); note('le guidage continue', a and b and b['rd'] < a['rd'], (a and a['rd'], b and b['rd']))
print(adb('logcat', '-d', '-s', 'Carte:W', 'AndroidRuntime:E')[-1500:])
sys.exit(any(not x for _, x in V['BILAN']))
