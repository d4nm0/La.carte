"""Prépare voitures.json à partir d'Open EV Data (https://github.com/KilowattApp/open-ev-data, MIT avec mention).
Écarte les fiches dont la puissance rapide n'est qu'une supposition, corrige les erreurs repérées et ajoute des modèles vendus en France.
Usage : python3 outils/voitures.py ev-data.json voitures.json
Une voiture : [marque, modèle, année, kWh utiles, kWh/100 km, kW en alternatif, kW en continu, prise rapide (c = CCS, h = CHAdeMO), courbe [[%, kW], …], masse en kg avec conducteur (facultatif)]"""
import json,re,sys
D=json.load(open(sys.argv[1]))['data']
TYPE=[[0,.8],[8,1],[35,1],[60,.68],[80,.4],[90,.2],[100,.08]]  # allure habituelle d'une recharge rapide
def courbe(kw):return [[p,round(kw*f,1)] for p,f in TYPE]
SANS_DC=re.compile(r'(zoe.*(q ?210|r ?240|q ?90|r ?90|(?<!ze50 )r110(?! ?ze50)|ze40)|zoe.*r110 ?ze40|twingo|kangoo (maxi )?ze|fluence|^(fortwo|forfour|eq for)|focus|b-klasse|b 250|evito.*tourer 41)',re.I)
FIXE={('Nissan','leaf 24'):(50,'h'),('Nissan','e-nv200'):(46,'h'),('Citroën','c-zero'):(40,'h'),('Peugeot','ion'):(40,'h'),('Peugeot','i-on'):(40,'h'),('Mitsubishi','i-miev'):(40,'h'),('Volkswagen','e-up'):(37,'c')}
L={}
def pose(b,n,an,kwh,c,ac,dc,pr,cu,masse=None):
    n=re.sub(r'\s+',' ',n).strip();k=(b.lower(),n.lower(),an)
    L[k]=[b,n,an,kwh,c,ac,dc,pr if dc else '',cu if dc else []]+([masse] if masse else [])
for x in D:
    if x.get('vehicle_type')!='car':continue
    b=x['brand'].replace('Opel / Vauxhall','Opel').replace('smart','Smart');m=x['model'];v=x.get('variant') or ''
    n=m if v and v.lower() in m.lower() else (m+' '+v).strip();n=n[0].upper()+n[1:] if n[:2] not in('e-','ë-','i3','i4','i5','i7','iX','iO','i-') else n
    B=x['usable_battery_size'];c=x['energy_consumption']['average_consumption'];d=x.get('dc_charger') or {};dc=d.get('max_power') or 0;ac=(x.get('ac_charger') or {}).get('max_power') or 0
    if not 9<=c<=40 or not 10<B<250:continue
    sans=bool(SANS_DC.search(n)) or b=='Smart' and B<20
    fixe=next((f for (bb,mm),f in FIXE.items() if b==bb and n.lower().startswith(mm)),None)
    if not sans and not fixe and abs(dc-B)<.01:continue   # valeur par défaut recopiée de la batterie
    if ac>43 or abs(ac-B)<.01:ac=11
    P=d.get('ports') or [];pr=('c' if any('ccs' in p for p in P) else '')+('h' if 'chademo' in P else '')
    if 'tesla_suc' in P and 'c' not in pr:pr+='c'
    if b=='Nissan' and re.match(r'(leaf|e-nv200)',n,re.I):pr='h'
    if sans:pose(b,n,x['release_year'],B,c,22 if ac<22 and b in('Renault',) and not re.search('kangoo',n,re.I) else 43 if re.search(r'q ?(210|90)',n,re.I) else ac or 7.4,0,'',[]);continue
    cu=[[p['percentage'],round(p['power'],1)] for p in d.get('charging_curve') or []]
    if fixe:dc,pr=fixe;cu=courbe(dc)
    elif dc>3.6*B and (x.get('charging_voltage') or 400)<600 and dc<300:continue
    elif dc==150 and B<65:dc=100;cu=courbe(dc)                # utilitaires Stellantis et proches
    elif d.get('is_default_charging_curve') or len(cu)<4:cu=courbe(dc)
    pose(b,n,x['release_year'],B,c,ac,round(dc,1),pr or 'c',cu)
# Modèles absents ou erronés dans la source : caractéristiques annoncées par les constructeurs, consommation moyenne réelle estimée
for b,n,an,kwh,c,ac,dc in [
 ('Citroën','ë-C3 44 kWh',2024,43.7,16.9,7.4,100),('Citroën','ë-C3 Autonomie urbaine 30 kWh',2025,29.2,16.5,7.4,30),
 ('Fiat','600e',2023,50.8,16.4,11,100),('Peugeot','e-308',2023,50.8,16,11,100),('Opel','Mokka-e 50 kWh',2021,46.3,17.4,11,100),
 ('Opel','Frontera Electric 44 kWh',2025,43.7,17.8,7.4,100),('Opel','Corsa-e 50 kWh',2020,46.3,16.3,11,100),
 ('Tesla','Model Y Propulsion (LFP)',2022,57.5,15.8,11,170),('Tesla','Model Y Grande Autonomie Propulsion',2025,75,15,11,250),('Tesla','Model 3 Propulsion (LFP)',2024,57.5,13.7,11,170),
 ('Hyundai','Inster 42 kWh',2025,39,15,11,73),('Hyundai','Inster 49 kWh',2025,46,15.1,11,85),('Kia','EV3 58 kWh',2024,55,16.5,11,102),
 ('Renault','Zoe ZE50 sans charge rapide',2019,52,16.5,22,0),('Renault','Zoe ZE40 (R90, R110)',2017,41,16.1,22,0)]:
    pose(b,n,an,kwh,c,ac,dc,'c',courbe(dc))
# Nouvelle Twingo : batterie et puissances de Renault, consommation calée sur les mesures de la presse (13,5 mixte, 16,3 à 110, 20,6 à 130 km/h)
pose('Renault','Twingo E-Tech électrique, pack recharge rapide',2026,27.5,14.6,11,50,'c',[[0,42],[8,48],[45,46],[60,42],[80,31],[90,18],[100,6]],1350)
pose('Renault','Twingo E-Tech électrique, sans recharge rapide',2026,27.5,14.6,6.6,0,'',[],1350)
O=sorted(L.values(),key=lambda x:(x[0].lower(),x[1].lower(),x[2]))
json.dump(O,open(sys.argv[2],'w'),ensure_ascii=False,separators=(',',':'))
print(len(O),'voitures,',len(open(sys.argv[2]).read())//1000,'ko')
if '-v' in sys.argv:
    for x in O:
        if x[0] in('Renault','Dacia','Peugeot','Citroën','Fiat','Smart','Nissan','Volkswagen','Tesla','MG'):print(*x[:8])
