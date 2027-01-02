#!/bin/bash
# Trajet joué en vrai : guidage lancé, application quittée, annonces attendues.
APP=org.tousco.lacarte; mkdir -p captures
s() { xcrun simctl "$@"; }
P=$(python3 - <<'PY'
import json,urllib.request,urllib.parse
q={"locations":[{"lon":2.7327,"lat":47.9977},{"lon":2.7430,"lat":48.0063}],"costing":"auto"}
s=json.load(urllib.request.urlopen(urllib.request.Request('https://valhalla1.openstreetmap.de/route?json='+urllib.parse.quote(json.dumps(q)),headers={'User-Agent':'LaCarte essais'}),timeout=30))['trip']['legs'][0]['shape']
i=la=lo=0;R=[]
def n():
    global i
    r=d=0
    while True:
        b=ord(s[i])-63;i+=1;r|=(b&31)<<d;d+=5
        if b<32:return ~(r>>1) if r&1 else r>>1
while i<len(s):la+=n();lo+=n();R.append(f'{la/1e6},{lo/1e6}')
print(' '.join(R))
PY
)
s terminate booted $APP; s location booted set 47.9977,2.7327
s spawn booted log stream --level debug --predicate 'subsystem == "org.tousco.lacarte"' >> captures/journal.txt & J=$!
SIMCTL_CHILD_ESSAI_GUIDE=1 SIMCTL_CHILD_ESSAI_LIEN='lacarte://carte?aller=48.0063,2.7430&nom=Gare' s launch booted $APP; sleep 12; s io booted screenshot captures/1-ouverture.png
for i in $(seq 40); do grep -q 'guidage vers' captures/journal.txt && break; sleep 2; done
s io booted screenshot captures/3-depart.png
s location booted start --speed=11 --interval=1 $P; sleep 22; s io booted screenshot captures/4-guidage.png
sleep 1; date '+%T === quitte' >> captures/journal.txt
s launch booted com.apple.Preferences; sleep 40; s io booted screenshot captures/5-ailleurs.png; sleep 110
date '+%T === revient' >> captures/journal.txt
s launch booted $APP; sleep 5; s io booted screenshot captures/6-retour.png
kill $J; sed 's/.*lacarte:carte\] //' captures/journal.txt
A=$(sed -n "/=== quitte/,/=== revient/p" captures/journal.txt | grep -c "voix :"); echo "BILAN annonces hors de l'application : $A"; [ "$A" -ge 2 ] && grep -qE 'arrivé|have arrived' captures/journal.txt
