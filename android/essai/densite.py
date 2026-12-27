"""L'écran de la voiture change de disposition : la carte doit toujours remplir sa surface, avec l'ancienne et la nouvelle méthode."""
import runpy, sys, time
V = runpy.run_path('android/essai/voiture.py', run_name='outils'); g = V['ordre'], V['attend'], V['note'], V['capture'], V['sh'], V['adb']
ordre, attend, note, capture, sh, adb = g; P = 'org.tousco.lacarte'
print(adb('shell', 'wm density'), adb('shell', 'dumpsys package com.google.android.webview | grep versionName'))
for M in (1, 0):
    sh(f'am force-stop {P}'); adb('logcat', '-c'); sh(f'am start -W -n {P}/.BancVoiture'); attend('vpret'); time.sleep(8)
    for i, (l, h, d) in enumerate(((800, 480, 160), (1200, 620, 160), (720, 620, 160), (1200, 620, 200), (720, 620, 200), (800, 480, 160))):
        ordre(f='vtaille', l=l, h=h, dpi=d, methode=M); time.sleep(5); adb('logcat', '-c'); ordre(f='vmesure'); m = attend('vmesure', t=15)
        note(f'méthode {M}, {l}x{h}@{d}', m and abs(m['k'] - 1) < .03, m); capture(f'd{M}-{i}')
sys.exit(0)
