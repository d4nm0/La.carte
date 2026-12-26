#!/usr/bin/env python3
"""Travaux, coupures et incidents : Bison Futé (routes nationales) et DiaLog (arrêtés des villes et départements), réunis dans un petit fichier JSON."""
import datetime as dt,json,re,sys,urllib.request
import xml.etree.ElementTree as ET
UA={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'};MAINT=dt.datetime.now(dt.timezone.utc);LIM=MAINT+dt.timedelta(days=7)
lit=lambda u:urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=90).read()
def date(s):
    try:d=dt.datetime.fromisoformat(s);return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except (TypeError,ValueError):return None
def simplifie(l,tol=6e-5):  # Douglas-Peucker, environ 5 m
    if len(l)<3:return l
    (x0,y0),(x1,y1)=l[0],l[-1];n=((x1-x0)**2+(y1-y0)**2)**.5;m=0;k=0
    for i in range(1,len(l)-1):
        x,y=l[i];d=abs((x1-x0)*(y0-y)-(x0-x)*(y1-y0))/n if n else ((x-x0)**2+(y-y0)**2)**.5
        if d>m:m,k=d,i
    return simplifie(l[:k+1],tol)[:-1]+simplifie(l[k:],tol) if m>tol else [l[0],l[-1]]
garde=lambda a,b:(not a or a<=LIM) and (not b or b>=MAINT)
iso=lambda d:d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ') if d else ''
def dialog():
    o=[]
    for i in ET.fromstring(lit('https://dialog.beta.gouv.fr/api/regulations/cifs.xml')).iter('incident'):
        a,b=date(i.findtext('starttime')),date(i.findtext('endtime'))
        if not garde(a,b):continue
        v=[float(x) for x in (i.findtext('polyline') or '').split()];l=[[round(v[k+1],5),round(v[k],5)] for k in range(0,len(v)-1,2)]
        if not l:continue
        sch=i.find('schedule');h=''
        if sch is not None:h='; '.join(f'{e.tag} {(e.text or "").strip()}' for e in sch)
        o.append({'t':'ferme' if i.findtext('type')=='ROAD_CLOSED' else 'travaux','d':i.findtext('description') or '','r':i.findtext('street') or '','a':iso(a),'b':iso(b),'h':h,'s':i.findtext('source/name') or 'DiaLog','u':i.findtext('source/url') or '','l':simplifie(l)})
    return o
N='{http://datex2.eu/schema/2/2_0}';XT='{http://www.w3.org/2001/XMLSchema-instance}type'
TYPE={'Accident':('accident','Accident'),'AbnormalTraffic':('bouchon','Circulation difficile'),'VehicleObstruction':('danger','Véhicule en panne ou arrêté'),'GeneralObstruction':('danger','Obstacle sur la route'),'AnimalPresenceObstruction':('danger','Animal sur la route'),'EnvironmentalObstruction':('danger','Obstacle sur la route'),'InfrastructureDamageObstruction':('danger','Chaussée endommagée'),'WeatherRelatedRoadConditions':('danger','Conditions de route difficiles'),'NonWeatherRelatedRoadConditions':('danger','Conditions de route difficiles'),'PoorEnvironmentConditions':('danger','Visibilité ou météo difficile'),'MaintenanceWorks':('travaux','Travaux'),'ConstructionWorks':('travaux','Travaux'),'RoadOrCarriagewayOrLaneManagement':('gestion','Voie réduite ou fermée')}
def bison():
    o=[]
    for s in ET.fromstring(lit('https://tipi.bison-fute.gouv.fr/bison-fute-ouvert/publicationsDIR/Evenementiel-DIR/grt/RRN/content.xml')).iter(N+'situation'):
        best=None;ferme=False
        for r in s.findall(N+'situationRecord'):
            ty=r.get(XT,'').split(':')[-1]
            if ty not in TYPE or r.find(N+'forVehiclesWithCharacteristicsOf') is not None:continue
            if r.findtext(f'{N}validity/{N}validityStatus')=='suspended':continue
            a,b=date(next(r.iter(N+'overallStartTime'),ET.Element('x')).text),date(next(r.iter(N+'overallEndTime'),ET.Element('x')).text)
            if not garde(a,b):continue
            g=(r.findtext(N+'roadOrCarriagewayOrLaneManagementType') or '');ferme|=g in('roadClosed','carriagewayClosures')
            pts=[]
            for c in r.iter(N+'pointCoordinates'):
                p=[round(float(c.findtext(N+'longitude')),5),round(float(c.findtext(N+'latitude')),5)]
                if p not in pts:pts.append(p)
            if not pts:continue
            com=[' '.join((v.text or '').split()) for c in r.findall(N+'generalPublicComment') if c.findtext(N+'commentType')!='internalNote' for v in c.iter(N+'value')]
            route=next((v.text for n in r.iter(N+'name') if n.findtext(N+'tpegOtherPointDescriptorType')=='linkName' for v in n.iter(N+'value')),'')
            rang=['accident','danger','bouchon','travaux','gestion'].index(TYPE[ty][0])
            e=(rang,{'t':TYPE[ty][0],'d':TYPE[ty][1],'r':route or '','a':iso(a),'b':iso(b),'h':'. '.join(dict.fromkeys(x for x in com if x and not x.startswith('DIR ')))[:400],'s':'Bison Futé','u':'','l':pts[:2],'p':1})
            if not best or rang<best[0]:best=e
        if best:
            e=best[1]
            if ferme:e['t']='ferme';e['d']='Route ou chaussée fermée'
            elif e['t']=='gestion':e['t']='travaux'
            o.append(e)
    return o
out=[];src={}
for nom,f in(('DiaLog',dialog),('Bison Futé',bison)):
    try:l=f();out+=l;src[nom]=len(l)
    except Exception as e:print(nom,'échec',e,file=sys.stderr);src[nom]=None
if not out:sys.exit('Aucune source : fichier précédent conservé')
json.dump({'fait':iso(MAINT),'sources':src,'e':out},open(sys.argv[1],'w'),ensure_ascii=False,separators=(',',':'));print(src)
