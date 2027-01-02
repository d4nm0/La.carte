#!/bin/bash
# Captures de l'appli pour l'App Store : LG=fr ./captures.sh "iPhone 17 Pro" dossier (ou LG=en)
cd "$(dirname "$0")"; APP=org.tousco.lacarte; LG=${LG:-fr}; [ $LG = en ] && { LA=en-GB; BUT=Park; } || { LA=fr-FR; BUT=Parc; }; O=../captures/$2; mkdir -p "$O"; L=$O/journal.txt; D=47.9025,1.9090
ID=$(xcrun simctl list devices available -j | python3 -c "import json,sys;d=json.load(sys.stdin)['devices'];print([x['udid'] for k in sorted(d) if 'iOS' in k for x in d[k] if x['name']==sys.argv[1]][-1])" "$1")
s() { local c=$1; shift; xcrun simctl "$c" $ID "$@"; }
s boot; s bootstatus -b | tail -1
s spawn defaults write -g AppleLanguages -array $LA; s spawn defaults write -g AppleLocale ${LA/-/_}; s shutdown; s boot; s bootstatus -b | tail -1
s install ../build/Build/Products/Debug-iphonesimulator/LaCarte.app; s privacy grant location $APP; s location set $D; s ui appearance light
photo() { s status_bar override --time "$(date +%H:%M)" --batteryState discharging --batteryLevel 90 --cellularBars 4 --wifiBars 3 --dataNetwork wifi; sleep 1; s io screenshot "$O/$1.png"; }
s spawn log stream --level debug --predicate 'subsystem == "org.tousco.lacarte"' >> $L & J=$!
attend() { for i in $(seq $2); do tail -n +$N $L | grep -q "$1" && return 0; sleep 2; done; echo "PAS PRÊT : $1"; }
marque() { N=$(($(wc -l < $L) + 1)); }
s privacy grant location $APP; sleep 3; s launch $APP; sleep 60; s terminate $APP   # premier démarrage : garde les tuiles et les lieux
for S in ${SCENES:-commerces fiche carburant transports electrique}; do
  marque; s privacy grant location $APP; sleep 2; SIMCTL_CHILD_ESSAI_JS="$(sed "s/__SCENE__/$S/" scenes.js)" s launch $APP; attend "scène prête" 200; tail -1 $L | sed 's/.*carte\] //'; photo $S; s terminate $APP; sleep 2
done
if [ -n "$3" ]; then kill $J; exit 0; fi   # troisième argument : sans le guidage
P=$(python3 trajet.py $D 47.9120,1.9235)
for M in light dark; do
  s ui appearance $M; s location set $D; marque
  SIMCTL_CHILD_ESSAI_GUIDE=1 SIMCTL_CHILD_ESSAI_LIEN='lacarte://carte?aller=47.9120,1.9235&nom='$BUT s launch $APP; attend "guidage vers" 60; sleep 6
  s location start --speed=8 --interval=1 $P; for i in 1 2 3 4 5; do sleep 9; photo guidage-$M-$i; done
  if [ $M = light ]; then s launch com.apple.springboard; sleep 4; photo accueil; fi
  s terminate $APP; s location clear
done
kill $J; ls -la "$O"
