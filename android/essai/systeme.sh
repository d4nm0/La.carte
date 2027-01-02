#!/bin/bash
# Langue en troisième argument : fr-FR (par défaut) ou en-GB.
# Les vrais écrans, affichés par le système voiture de Google (Android Automotive) dans un simulateur
set -x; export ANDROID_AVD_HOME="$HOME/.android/avd"; mkdir -p "$ANDROID_AVD_HOME"; export PATH="$ANDROID_HOME/platform-tools:$PATH"; IMG="$1"; APK="$2"; LG="${3:-fr-FR}"; mkdir -p captures; adb(){ timeout 60 "$ANDROID_HOME/platform-tools/adb" "$@"; }; df -h / | tail -1; S=$ANDROID_HOME/cmdline-tools/latest/bin; yes | $S/sdkmanager --install "$IMG" emulator platform-tools > /dev/null
$S/avdmanager list device -c | grep -i auto; echo no | $S/avdmanager create avd -n voiture -k "$IMG" -d automotive_1024p_landscape --force || echo no | $S/avdmanager create avd -n voiture -k "$IMG" --force
# la clé d'adb doit exister avant le simulateur : il ne lit l'autorisation qu'au démarrage
K="$HOME/.android/adbkey"; [ -s "$K" ] || adb keygen "$K"; [ -s "$K.pub" ] || adb pubkey "$K" > "$K.pub"; export ADB_VENDOR_KEYS="$HOME/.android"; adb kill-server; adb start-server; ls -la "$HOME/.android"
$ANDROID_HOME/emulator/emulator -avd voiture -no-window -gpu swiftshader_indirect -partition-size 6000 -no-metrics -noaudio -no-boot-anim -no-snapshot -change-locale $LG -memory 4096 -cores 4 > emu.txt 2>&1 &
for i in $(seq 90); do kill -0 $! 2>/dev/null || { echo 'simulateur arrêté'; cat emu.txt | tail -40; exit 1; }; [ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1 ] && break; sleep 4; done; sleep 60; tail -15 emu.txt
adb shell pm list packages | grep -iE "template|vending|lacarte"; adb install -g "$APK"; adb shell settings put secure location_mode 3; adb emu geo fix 2.7327 47.9977
U=$(adb shell am get-current-user | tr -d '\r'); P=org.tousco.lacarte; adb logcat -c
# captures pour la fiche : même écran, 1,875 fois plus fin, en français
adb shell wm size 1920x1440; adb shell wm density 300; adb shell settings put system time_12_24 24
adb shell getprop persist.sys.locale; for a in $P $(adb shell pm list packages | tr -d '\r' | grep -iE 'templates|carapp' | cut -d: -f2); do adb shell cmd locale set-app-locales $a --user $U --locales $LG; done; sleep 15
tape(){ adb shell input tap $(( $1 * 15 / 8 )) $(( $2 * 15 / 8 )); }
cap(){ sleep 1; adb exec-out screencap -d $D -p > captures/s-$1.png; python3 -c "
b=open('captures/s-$1.png','rb').read();i=b.find(b'\x89PNG');open('captures/s-$1.png','wb').write(b[max(i,0):])"; }
D=$(adb shell dumpsys SurfaceFlinger --display-id | grep -o 'Display [0-9]*' | head -1 | cut -d' ' -f2); G='adb emu geo fix'
va(){ adb shell am start --user $U -a androidx.car.app.action.NAVIGATE -d "'geo:$1?q=$1($2)'" -n $P/androidx.car.app.activity.CarAppActivity; }
adb shell am start --user $U -n $P/androidx.car.app.activity.CarAppActivity; sleep 45; $G 2.7327 47.9977; sleep 3; cap 1-accueil; tape 590 130; sleep 6; cap 1b-recherche; tape 56 123; sleep 5; tape 860 130; sleep 20; cap 1c-carburant; tape 56 123; sleep 4
va 48.0067,2.7430 Gare; sleep 25; cap 2-trajet; tape 250 235; sleep 4; for i in 1 2 3; do $G 2.7327 47.9977; sleep 2; done; cap 3-guidage
# avance vers le nord par la rue Dorée puis le boulevard
for y in 47.9980 47.9984 47.9988 47.9992 47.9996 48.0000; do $G 2.7329 $y; sleep 2; done; cap 4-guidage
tape 500 400; sleep 2; cap 5-boutons; adb shell cmd uimode night yes; sleep 8; cap 6-nuit; adb shell cmd uimode night no
# vues de la fiche : la flèche avance, de jour puis de nuit
for y in 48.0004 48.0008 48.0012 48.0016; do $G 2.7331 $y; sleep 1; done; cap v1-jour; for y in 48.0020 48.0024 48.0028; do $G 2.7332 $y; sleep 1; done; cap v2-jour
adb shell cmd uimode night yes; sleep 6; for y in 48.0030 48.0033 48.0036; do $G 2.7332 $y; sleep 1; done; cap v3-nuit; adb shell cmd uimode night no; sleep 3
adb shell input keyevent KEYCODE_HOME; sleep 8; cap 7-ailleurs; adb shell am start --user $U -n $P/androidx.car.app.activity.CarAppActivity; sleep 8; cap 8-retour
adb shell am force-stop --user $U $P; sleep 3; adb shell am start --user $U -n $P/androidx.car.app.activity.CarAppActivity; sleep 25; $G 2.7329 48.0000; sleep 5; cap 9-relance
adb logcat -d -v time | grep -E " [IWE]/Carte|FATAL|AndroidRuntime.*lacarte|HostException|IllegalArg|IllegalState" | cut -c1-300 | tail -70
adb logcat -d > captures/s-journal.txt; adb emu kill; exit 0
