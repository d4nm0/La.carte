#!/bin/bash
# Les vrais écrans, affichés par le système voiture de Google (Android Automotive) dans un simulateur
set -x; export ANDROID_AVD_HOME="$HOME/.android/avd"; mkdir -p "$ANDROID_AVD_HOME"; export PATH="$ANDROID_HOME/platform-tools:$PATH"; IMG="$1"; APK="$2"; mkdir -p captures; adb(){ timeout 60 "$ANDROID_HOME/platform-tools/adb" "$@"; }; df -h / | tail -1; S=$ANDROID_HOME/cmdline-tools/latest/bin; yes | $S/sdkmanager --install "$IMG" emulator platform-tools > /dev/null
$S/avdmanager list device -c | grep -i auto; echo no | $S/avdmanager create avd -n voiture -k "$IMG" -d automotive_1024p_landscape --force || echo no | $S/avdmanager create avd -n voiture -k "$IMG" --force
$ANDROID_HOME/emulator/emulator -avd voiture -no-window -gpu swiftshader_indirect -partition-size 6000 -no-metrics -noaudio -no-boot-anim -no-snapshot -memory 4096 -cores 4 > emu.txt 2>&1 &
for i in $(seq 90); do kill -0 $! 2>/dev/null || { echo 'simulateur arrêté'; cat emu.txt | tail -40; exit 1; }; [ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1 ] && break; sleep 4; done; sleep 60; tail -15 emu.txt
adb shell pm list packages | grep -iE "template|vending|lacarte"; adb install -g "$APK"; adb shell settings put secure location_mode 3; adb emu geo fix 2.7327 47.9977
U=$(adb shell am get-current-user | tr -d '\r'); P=org.tousco.lacarte; adb logcat -c
cap(){ adb exec-out screencap -p > captures/s-$1.png; }
vu(){ adb shell uiautomator dump /sdcard/u.xml > /dev/null; adb shell cat /sdcard/u.xml | grep -o 'text="[^"]\+"\|content-desc="[^"]\+"' | sort -u | tr '\n' ' ' | cut -c1-1500; echo; }
adb shell am start --user $U -n $P/androidx.car.app.activity.CarAppActivity; sleep 45; adb emu geo fix 2.7327 47.9977; cap 1-accueil; vu
adb shell am start --user $U -a androidx.car.app.action.NAVIGATE -d "'geo:48.0067,2.7430?q=48.0067,2.7430(Gare)'" -n $P/androidx.car.app.activity.CarAppActivity; sleep 25; cap 2-trajet; vu
adb shell dumpsys activity service $P/.voiture.VoitureService AUTO_DRIVE | tail -5
B=$(adb shell cat /sdcard/u.xml | grep -o 'text="Y aller"[^>]*bounds="[^"]*"' | grep -o '\[[0-9,]*\]\[[0-9,]*\]' | tr '][,' '   '); set -- $B; [ -n "$4" ] && adb shell input tap $((($1+$3)/2)) $((($2+$4)/2)); sleep 20; cap 3-guidage; vu; sleep 25; cap 4-guidage; vu
adb logcat -d -v time | grep -E "Carte|FATAL|AndroidRuntime|HostException|templates" | cut -c1-300 | tail -80
adb logcat -d > captures/s-journal.txt; adb emu kill; exit 0
