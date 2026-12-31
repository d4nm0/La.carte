#!/bin/bash
# Installe l'appli sur le téléphone branché ou simulé, puis joue les scénarios. Usage : essais/lance.sh [true : avec l'exemple de panne]
mkdir -p sortie/captures; cd sortie; adb install -r ../android/app/build/outputs/apk/essai/app-essai.apk
adb shell settings put global window_animation_scale 0; adb shell settings put secure location_mode 3
maestro test --exclude-tags=exemple --format=html --output=rapport.html --debug-output=details --flatten-debug-output ${SCENARIOS:-../essais} 2>&1 | tee journal.txt; R=${PIPESTATUS[0]}
[ "$1" = true ] && maestro test --format=html --output=rapport-exemple.html --debug-output=details-exemple --flatten-debug-output ../essais/demo-panne.yaml 2>&1 | tee journal-exemple.txt
adb shell cmd connectivity airplane-mode disable; exit $R
