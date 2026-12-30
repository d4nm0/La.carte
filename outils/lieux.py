#!/usr/bin/env python3
"""Copie des lieux d'OpenStreetMap pour La.carte, découpée en tuiles web compressées.
lieux.py SORTIE [region...]   télécharge chaque extrait régional (Geofabrik, sinon OpenStreetMap France) et le traite.
Les extraits d'OpenStreetMap France ont parfois plusieurs semaines : index.json note l'heure des données les plus anciennes (« osm »),
et recents.py ajoute chaque heure ce qui a changé depuis.
Sortie : 12/x-y.json.gz (tous les lieux), 9/x-y.json.gz (carburant, bornes, gares), index.json."""
import collections,datetime as dt,gzip,json,math,os,re,sys,tempfile,time,urllib.request
import osmium
# EXTRAITS=north-america/canada : même copie pour un autre pays
PAYS=os.environ.get('EXTRAITS','europe/france')
SOURCES=[lambda r:f'https://download.geofabrik.de/{PAYS}/{r.replace("_","-")}-latest.osm.pbf',lambda r:f'https://download.openstreetmap.fr/extracts/{PAYS}/{r}-latest.osm.pbf']
DATES={}
REGIONS='alsace aquitaine auvergne basse_normandie bourgogne bretagne centre champagne_ardenne corse franche_comte haute_normandie ile_de_france languedoc_roussillon limousin lorraine midi_pyrenees nord_pas_de_calais pays_de_la_loire picardie poitou_charentes provence_alpes_cote_d_azur rhone_alpes'.split()
# catégories connues de l'application (extraites de index.html)
SRC=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','index.html'),encoding='utf-8').read()
VAL=collections.defaultdict(set)
for k,liste in re.findall(r"def\('(amenity|tourism|leisure|natural|railway)','\w+',[`']([^`']*(?:'[^`'|\n]*\|[^`']*)*)[`']\)",SRC):
    for l in liste.split('\n'):VAL[k].add(l.split('|')[0].strip())
for k in('amenity','tourism','leisure','natural','railway'):
    for m in re.finditer(r"def\('"+k+r"','\w+',`(.*?)`\)",SRC,re.S):
        for l in m[1].split('\n'):VAL[k].add(l.split('|')[0].strip())
for k,v in re.findall(r'^(?:.*`)?(amenity|leisure)=([\w-]+)\|',SRC,re.M):VAL[k].add(v)
assert len(VAL['amenity'])>40 and 'fuel' in VAL['amenity'] and 'station' in VAL['railway'],VAL
CLES=('amenity','tourism','leisure','natural','railway','shop','historic','healthcare','highway','emergency','traffic_calming','hazard','office','craft','club')
# étiquettes utiles aux fiches ; le reste est laissé de côté
GARDE=re.compile(r'^(name|brand|operator|network|ref|ref:FR:prix-carburants|access|opening_hours|phone|contact:(phone|mobile|website|housenumber|street|postcode|city)|website|url|cuisine|wheelchair|fee|capacity|description|addr:(housenumber|street|postcode|city)|socket:.*|charging_station:output|amenity|tourism|leisure|natural|railway|shop|historic|healthcare|highway|emergency|office|craft|club|beauty|social_facility|studio|clothes|hairdresser|healthcare:speciality)$')
def voulu(t):
    if t.get('access') in('private','no') and 'shop' not in t and t.get('amenity')!='school':return False
    for k in('amenity','tourism','leisure','natural','railway'):
        if (t.get(k) or '').split(';')[0] in VAL[k]:return True
    return bool(t.get('shop') or t.get('healthcare') or ((t.get('office') or t.get('craft') or t.get('club')) and t.get('club')!='no' and t.get('office') not in('no','vacant') and t.get('craft')!='no' and (t.get('name') or t.get('brand') or t.get('operator'))) or (t.get('historic') and t.get('name')) or t.get('highway')=='bus_stop' or t.get('emergency')=='defibrillator')
# ce qui compte au volant : r ralentisseur, c rétrécissement, p passage à niveau, d autre danger signalé
DANGERS={'animal_crossing':'Passage d\'animaux','children':'Enfants','school_zone':'École','curve':'Virage dangereux','curves':'Virages dangereux','dangerous_curve':'Virage dangereux','falling_rocks':'Chutes de pierres','landslide':'Chutes de pierres','slippery':'Chaussée glissante','slippery_road':'Chaussée glissante','ice':'Verglas fréquent','flooding':'Route inondable','side_winds':'Vent latéral','dangerous_junction':'Carrefour dangereux','low_flying_aircraft':'Avions à basse altitude'}
def danger(t):
    c=t.get('traffic_calming')
    if c in('bump','hump','table','cushion','mini_bumps','dip','raised_crosswalk','yes'):return ['r']
    if c in('choker','chicane'):return ['c']
    if t.get('railway')=='level_crossing':return ['p']
    h=DANGERS.get((t.get('hazard') or '').split(';')[0])
    return ['d',h] if h else None
def loin(t):return t.get('amenity') in('fuel','charging_station','bus_station') or t.get('railway') in('station','halt')
def tuile(lo,la,z):
    r=math.radians(la);return int((lo+180)/360*2**z),int((1-math.asinh(math.tan(r))/math.pi)/2*2**z)
FILTRE=lambda:osmium.filter.KeyFilter(*CLES)
def milieu(w):
    X=[n.lon for n in w.nodes if n.location.valid()];Y=[n.lat for n in w.nodes if n.location.valid()]
    return ((min(X)+max(X))/2,(min(Y)+max(Y))/2) if X else None
def traite(f,T,vus):
    n=0;attente={}
    def pose(ty,i,p,t):
        nonlocal n
        if (ty,i) in vus:return
        vus.add((ty,i));n+=1;e=[ty,i,round(p[0],5),round(p[1],5),{k:v for k,v in t.items() if GARDE.match(k)}]
        T[12][tuile(*p,12)].append(e)
        if loin(t):T[9][tuile(*p,9)].append(e)
    for r in osmium.FileProcessor(f,osmium.osm.RELATION).with_filter(FILTRE()):
        t=dict((x.k,x.v) for x in r.tags)
        if voulu(t):
            m=[x.ref for x in r.members if x.type=='w' and x.role in('outer','outline','')]
            if m:attente.setdefault(m[0],[]).append((r.id,t))
    fp=osmium.FileProcessor(f,osmium.osm.NODE|osmium.osm.WAY).with_locations('flex_mem')
    if attente:
        g=osmium.FileProcessor(f,osmium.osm.NODE|osmium.osm.WAY).with_locations('flex_mem').with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.IdFilter(attente.keys()))
        for w in g:
            p=milieu(w)
            if p:
                for i,t in attente[w.id]:pose('r',i,p,t)
    for o in fp.with_filter(FILTRE()):
        t=dict((x.k,x.v) for x in o.tags)
        k=danger(t)
        if k and (o.is_node() or k[0]=='r') and ('n' if o.is_node() else 'w',-o.id) not in vus:
            p=(o.lon,o.lat) if o.is_node() and o.location.valid() else None if o.is_node() else milieu(o)
            if p:vus.add(('n' if o.is_node() else 'w',-o.id));T['s'][tuile(*p,10)].append([k[0],round(p[0],5),round(p[1],5),*k[1:]])
        if not voulu(t):continue
        if o.is_node():
            if o.location.valid():pose('n',o.id,(o.lon,o.lat),t)
        else:
            p=milieu(o)
            if p:pose('w',o.id,p,t)
    return n
def date_de(f):
    h=osmium.io.Reader(f);d=h.header().get('osmosis_replication_timestamp') or h.header().get('timestamp');h.close();return d or None
def telecharge(r,loc):
    """Geofabrik, refait chaque jour ; si le fichier manque ou a plus de 3 jours, celui d'OpenStreetMap France quand il est plus récent"""
    date=None;erreur=None
    for u in SOURCES:
        f=loc.replace('.osm.pbf','-essai.osm.pbf')
        for essai in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(u(r),headers={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'}),timeout=120) as a,open(f,'wb') as b:
                    while c:=a.read(1<<20):b.write(c)
                d=date_de(f) or '2000-01-01T00:00:00Z'
                if date is None or d>date:os.replace(f,loc);date=d
                break
            except (OSError,RuntimeError) as e:erreur=e;print(r,'essai',essai+1,':',e,flush=True);time.sleep(20)
        if os.path.exists(f):os.unlink(f)
        if date and date>(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=3)).isoformat():break
    if date is None:raise erreur
    return date
# heure des données de la copie en ligne : on ne la remplace jamais par plus vieux (Geofabrik est parfois injoignable depuis la machine de GitHub)
AVANT=os.environ.get('AVANT') or None
def principal(sortie,regions):
    T={12:collections.defaultdict(list),9:collections.defaultdict(list),'s':collections.defaultdict(list)};vus=set();echec=[]
    for r in regions:
        t0=time.time();loc=r if os.path.exists(r) else None
        try:
            if not loc:
                fd,loc=tempfile.mkstemp(suffix='.osm.pbf');os.close(fd)
                DATES[r]=telecharge(r,loc)
            if AVANT and DATES.get(r) and DATES[r]<AVANT:sys.exit(f"{r} : données du {DATES[r]}, plus vieilles que la copie en ligne ({AVANT}). Copie précédente conservée.")
            t1=time.time();n=traite(loc,T,vus);print(f'{r} : {n} lieux, données du {DATES.get(r)}, {t1-t0:.0f} s + {time.time()-t1:.0f} s',flush=True)
        except Exception as e:print(r,': ÉCHEC',type(e).__name__,e,flush=True);echec.append(r)
        finally:
            if loc!=r and loc and os.path.exists(loc):os.unlink(loc)
    if echec:sys.exit(f'Régions manquantes : {echec}. Copie précédente conservée.')
    for z in T:
        os.makedirs(f'{sortie}/{z}',exist_ok=True)
        for (x,y),l in T[z].items():
            with open(f'{sortie}/{z}/{x}-{y}.json.gz','wb') as f:f.write(gzip.compress(json.dumps(l,ensure_ascii=False,separators=(',',':')).encode(),9,mtime=0))
    D=[d for d in DATES.values() if d]
    json.dump({'fait':dt.date.today().isoformat(),'v':int(time.time()),'osm':min(D) if D else None,'lieux':sum(i>0 for _,i in vus),'12':sorted(f'{x}-{y}' for x,y in T[12]),'9':sorted(f'{x}-{y}' for x,y in T[9]),'s':sorted(f'{x}-{y}' for x,y in T['s'])},open(f'{sortie}/index.json','w'),separators=(',',':'))
    n=collections.Counter(e[0] for l in T['s'].values() for e in l);print(len(vus),'éléments au total, au volant :',dict(n))
if __name__=='__main__':principal(sys.argv[1],sys.argv[2:] or REGIONS)
