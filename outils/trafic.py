#!/usr/bin/env python3
"""Travaux, coupures et incidents : Bison Futé (routes nationales) et DiaLog (arrêtés des villes et départements), réunis dans un petit fichier JSON."""
import datetime as dt,json,re,sys,time,urllib.request
import xml.etree.ElementTree as ET
UA={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'};MAINT=dt.datetime.now(dt.timezone.utc);LIM=MAINT+dt.timedelta(days=7)
def lit(u):
    for e in range(3):
        try:return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read()
        except OSError as x:
            if e==2:raise
            print('nouvel essai',u[:60],x,file=sys.stderr);time.sleep(5)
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
# Autoroutes à péage : récapitulatif public de Bison Futé, placé grâce aux points de repère (PR) de l'IGN (BD TOPO)
def cnir():
    import html,os
    base='https://tipi.bison-fute.gouv.fr/bison-fute-ouvert/publicationsDIR/Evenementiel-DIR/cnir/'
    PR=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'pr-autoroutes.json')))
    T=lambda x:re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>','',x))).strip(' ,;')
    champ=lambda b,q:[T(x) for x in re.findall(r'<span[^>]*qname="'+q+r'"[^>]*>((?:(?!</span>).)*)</span>',b,re.S)]
    def place(axe,pr,dep,sens):
        L=PR.get(axe);m=re.search(r'(\d+)(?:\+(\d+))?',pr or '')
        if not L or not m:return None
        n,ab=int(m[1]),int(m[2] or 0);C=[x for x in L if x[1]==n];x=next((x for x in C if x[0]==dep),C[0] if len({c[0] for c in C})==1 else None)
        if not x:return None
        s=next((y for y in L if y[1]==n+1 and (y[0]==dep or abs(y[2]-x[2])+abs(y[3]-x[3])<.05)),None);v=(s[2]-x[2],s[3]-x[3]) if s else None
        if not v:
            av=next((y for y in L if y[1]==n-1 and abs(y[2]-x[2])+abs(y[3]-x[3])<.05),None);v=(x[2]-av[2],x[3]-av[3]) if av else (0,0)
        w={'nord-sud':(0,-1),'sud-nord':(0,1),'est-ouest':(-1,0),'ouest-est':(1,0)}.get(sens);g=0
        if w:g=(v[0]*w[0]+v[1]*w[1])<0
        i=4 if g else 2;p=[x[i],x[i+1]]
        if s and ab<1500:k=min(1,ab/1000);p=[p[0]+(s[i]-x[i])*k,p[1]+(s[i+1]-x[i+1])*k]
        return [round(p[0],5),round(p[1],5)],i,([round(-v[0] if g else v[0],4),round(-v[1] if g else v[1],4)] if w and v!=(0,0) else None)
    def ligne(axe,pr,dep,sens):  # tronçon entre deux PR, dans le sens de circulation
        N=re.findall(r'(\d+)(?:\+\d+)?',pr)
        if len(N)<2:return None
        g=re.search(r'entre les PR (\S+) et (\S+)',pr)
        if not g:return None
        A,B=g.groups()
        a,b=place(axe,A,dep,sens),place(axe,B,dep,sens)
        if not a or not b:return None
        x,y=int(N[0]),int(N[1]);lo,hi=min(x,y),max(x,y);i=a[1];D=lambda p,q:abs(p[0]-q[0])+abs(p[1]-q[1])
        if hi-lo>60:return None
        C=[[z[i],z[i+1]] for z in PR[axe] if lo<z[1]<=hi and (z[0]==dep or D([z[2],z[3]],a[0])<.6)]
        if x>y:C.reverse()
        l=[a[0]]
        for c in C+[b[0]]:
            if D(c,l[-1])>.12:continue
            if D(c,l[-1])>.002:l.append(c)
        v=a[2]
        if v and len(l)>1 and (l[-1][0]-l[0][0])*v[0]+(l[-1][1]-l[0][1])*v[1]<0:l.reverse()
        return l if len(l)>1 else None
    o=[];vus=set();perdus=0
    for f in ('RecapTraficFranceEntiere.html','RecapBouchonsFranceEntiere.html'):
        dep=''
        for m in re.finditer(r'<A NAME="(\w+)"|<div class="interligne">(.*?)</div>',lit(base+f).decode('utf-8','replace'),re.S):
            if m[1]:dep=m[1];continue
            b=m[2]
            if 'Origine : SCA' not in b or 'confidentialite-interne' in b:continue
            axe=next(iter(champ(b,'axe')),'').replace(' ','');sens=re.search(r'\(sens ([a-z]+-[a-z]+)',T(b));sens=sens[1] if sens else '';vers=re.search(r', de ([^,(]+?) vers ([^,(]+?) \(',T(b))
            best=None;pr=com=''
            for e in re.split(r'(?=<span qname="element")',b)[1:]:
                t=T(e);pr=next(iter(champ(e,'pr')),pr);com=next(iter(champ(e,'commune')),com)
                if re.search(r"Aire de (service|repos) ferm|distribution d'essence|tonnage|Convoi|gabarit",t):continue
                if 'nature_accident' in e or re.search(r'\bAccident',t):r=(0,'accident','Accident')
                elif ('route coupée, toutes les voies' in t and 'sur autre voie' not in t or 'Route fermée' in t) and not re.search(r'bretelle|échangeur|[Pp]oids lourd|\bPL\b',t):r=(1,'ferme','Route coupée')
                elif re.search(r'[Bb]ouchon|[Rr]alentissement|[Ss]aturation|Trafic (dense|bloqué)',t):r=(2,'bouchon','Bouchon' if re.search('[Bb]ouchon',t) else 'Ralentissement')
                elif 'nature_obstacle' in e:r=(3,'danger',next(iter(champ(e,'nature_obstacle')),'Obstacle').split(' - ')[0] or 'Obstacle')
                elif 'voies neutralisées' in t:r=(4,'travaux','Voies réduites')
                else:continue
                q=place(axe,pr,dep,sens)
                if not q:perdus+=1;continue
                L=ligne(axe,pr,dep,sens) if r[1] in('bouchon','ferme') and 'bretelle' not in t else None;lg=re.search(r'sur (\d+(?:,\d+)?) km',t)
                h=re.search(r'À (\d{1,2}h\d{0,2})',t);im=[x for x in ('voies neutralisées','voies rétrécies','1 voie concernée','2 voies concernées',"Sur bande d'arrêt d'urgence",'Sur voie de gauche','Sur voie de droite','Sur refuge') if x.lower() in t.lower()]
                if not best or r[0]<best[0]:best=(r[0],{'t':r[1],'d':r[2],'r':axe+(f', vers {vers[2]}' if vers else '')+(f' ({re.sub("^(à|de|en) ","",com)})' if com else ''),'a':'','b':'','h':'. '.join(([f'Signalé à {h[1]}'] if h else [])+([', '.join(im)] if im else [])),'s':'Bison Futé, société d\'autoroute','u':'','l':L or [q[0]],**({} if L else {'p':1}),**({'o':q[2]} if q[2] else {}),**({'km':float(lg[1].replace(',','.'))} if lg and r[1]=='bouchon' else {})})
            if best:
                k=(best[1]['t'],*best[1]['l'][0])
                if k not in vus:vus.add(k);o.append(best[1])
    if perdus:print(perdus,'événements sans position',file=sys.stderr)
    return o
# Stations de mesure du réseau de l'État : début et fin de chaque tronçon, dans le sens de circulation
def stations(f):
    import csv,io,math
    def wgs(x,y):  # Lambert 93 vers WGS 84
        n,c,xs,ys=.7256077650532670,11754255.426096,700000,12655612.049876;R=math.hypot(x-xs,y-ys);g=math.atan((x-xs)/(ys-y));l=-math.log(R/c)/n;e=.08181919106;p=2*math.atan(math.exp(l))-math.pi/2
        for _ in range(8):p=2*math.atan(((1+e*math.sin(p))/(1-e*math.sin(p)))**(e/2)*math.exp(l))-math.pi/2
        return [round(math.degrees(g/n)+3,5),round(math.degrees(p),5)]
    S={}
    # l'en-tête du fichier compte une colonne de trop : on lit par position
    for r in csv.reader(io.StringIO(lit('https://tipi.bison-fute.gouv.fr/bison-fute-ouvert/publicationsDIR/QTV-DIR/refDir.csv').decode('utf-8','replace')),delimiter=';'):
        try:a,b=(float(r[14]),float(r[15])),(float(r[16]),float(r[17]))
        except (ValueError,IndexError):continue
        d=math.hypot(a[0]-b[0],a[1]-b[1])
        if not 80<d<12000 or not 0<a[0]<1.3e6:continue
        c={'NORD_SUD':(0,-1),'SUD_NORD':(0,1),'EST_OUEST':(-1,0),'OUEST_EST':(1,0)}.get(r[9]);g=r[4][-1:]
        inv=g=='G' if g in('D','G') else c and (b[0]-a[0])*c[0]+(b[1]-a[1])*c[1]<0
        if g not in('D','G') and not c:continue
        if inv:a,b=b,a
        L=float(r[12] or 0);S[r[0]]=[*wgs(*a),*wgs(*b),round(L if d*.9<L<d*2 else d)]
    if len(S)>300:json.dump(S,open(f,'w'),separators=(',',':'))
    return len(S)
out=[];src={}
for nom,f in(('DiaLog',dialog),('Bison Futé',bison),('Autoroutes à péage',cnir)):
    try:l=f();out+=l;src[nom]=len(l)
    except Exception as e:print(nom,'échec',e,file=sys.stderr);src[nom]=None
if not out:sys.exit('Aucune source : fichier précédent conservé')
json.dump({'fait':iso(MAINT),'sources':src,'e':out},open(sys.argv[1],'w'),ensure_ascii=False,separators=(',',':'));print(src)
if len(sys.argv)>2:
    try:print(stations(sys.argv[2]),'stations')
    except Exception as e:print('stations',e,file=sys.stderr)
