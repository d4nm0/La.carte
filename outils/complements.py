"""Prépare trois bases publiques pour la carte, en tuiles compressées :
complements.py SORTIE [acces.csv dae.csv covoiturage.csv]
12/x-y.json.gz : accessibilité (Acceslibre) [lon, lat, nom, activité, détails, identifiant]
   détails : [plain-pied, marches, rampe, largeur cm, aide humaine, stationnement adapté, toilettes adaptées, intérieur de plain-pied, balise ou appel] ; 1 oui, 0 non, -1 inconnu ; rampe : 0 aucune, 1 fixe, 2 amovible
10/x-y.json.gz : {"d": défibrillateurs (Géo'DAE) [lon, lat, nom, extérieur, accès libre, étage, où, horaires, adresse, commune, relevé],
                  "c": covoiturage (BNLC) [lon, lat, nom, type, places, places PMR, éclairé, horaires, adresse, commune]}
velos.json : réseaux de vélos lisibles depuis un site, pour compléter le nombre de places libres [ouest, sud, est, nord, adresse de l'état des stations]"""
import collections,concurrent.futures,csv,datetime as dt,gzip,json,math,os,re,sys,time,urllib.request
csv.field_size_limit(10**7)
UA={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)','Origin':'https://carte.tousco.org'}
R='https://www.data.gouv.fr/api/1/datasets/r/'
SRC=[R+'5b0f44f2-e6ea-4a58-874d-6fe364b40342',R+'edb6a9e1-2f16-4bbf-99e7-c3eb6b90794c',R+'4fd78dee-e122-4c0d-8bf6-ff55d79f3af1']
def lit(src,nom):
    if os.path.exists(src):return src
    for e in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(src,headers=UA),timeout=300) as a,open(nom,'wb') as b:
                while c:=a.read(1<<20):b.write(c)
            return nom
        except OSError as x:
            print('essai',e+1,nom,x,flush=True)
            if e==3:raise
            time.sleep(30)
P=lambda x,n:re.sub(r'\s+',' ',(x or '')).strip()[:n]
B=lambda x:{'true':1,'t':1,'false':0,'f':0}.get((x or '').strip().lower(),-1)
def ou(x):
    """Emplacement, sans les coordonnées ni le nom des personnes à prévenir."""
    x=re.sub(r'(?i)\b(contact(er)?|appeler|demander|voir avec|s.adresser|joindre|tel|tél|responsable|resp)\b.*$','',P(x,300));x=re.sub(r'(\+33|0)[ .]?[1-9]([ .-]?\d{2}){4}|\S+@\S+','',x)
    return P(x.strip(' ,;:.-/('),140)
def tuile(lo,la,z):return int((lo+180)/360*2**z),int((1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*2**z)
def point(x,y):
    try:x,y=float(x),float(y)
    except (TypeError,ValueError):return None
    return (round(x,5),round(y,5)) if -63.5<x<56 and -22<y<51.5 and (x or y) else None
def dms(la,lo):return math.hypot(la[0]-lo[0],la[1]-lo[1])
def acces(f,T):
    n=0
    for r in csv.DictReader(open(f,encoding='utf-8-sig')):
        p=point(r['longitude'],r['latitude'])
        if not p or not r['name'].strip():continue
        try:m=int(float(r['entree_marches'])) if r['entree_marches'] else -1
        except ValueError:m=-1
        try:l=int(float(r['entree_largeur_mini'])) if r['entree_largeur_mini'] else -1
        except ValueError:l=-1
        pk=[B(r['stationnement_pmr']),B(r['stationnement_ext_pmr'])]
        d=[B(r['entree_plain_pied']),m,{'aucune':0,'fixe':1,'amovible':2}.get(r['entree_marches_rampe'],-1),l if 40<=l<=400 else -1,B(r['entree_aide_humaine']),1 if 1 in pk else 0 if 0 in pk else -1,B(r['sanitaires_adaptes']),B(r['accueil_cheminement_plain_pied']),B(r['entree_dispositif_appel'])]
        if all(d[i]<0 for i in(0,1,2,5,6,7)):continue
        T[tuile(*p,12)].append([*p,P(r['name'],70),P(r['activite'],40),d,r['id']]);n+=1
    return n
def dae(f,T):
    n=0;vus=set();C=collections.Counter()
    for r in csv.DictReader(open(f,encoding='utf-8-sig',errors='replace'),delimiter=';'):
        C[r['c_etat_fonct']]+=1
        if r['c_etat_fonct']!='En fonctionnement' or r['c_doublon']=='t' or r['c_dae_mobile']=='t' or r['c_etat_valid']=='mises en doute' or r['c_etat']=='A supprimer':continue
        p=point(r['c_long_coor1'],r['c_lat_coor1'])
        if not p:continue
        ext=int(P(r['c_acc'],20).lower().startswith('ext'));k=(round(p[0],4),round(p[1],4),ext)
        if k in vus:continue
        vus.add(k);h=P(r['c_dispo_horaires'],120);h='' if re.fullmatch(r'Mo-Su off(; *PH off)?',h) else h
        T[tuile(*p,10)]['d'].append([*p,P(r['c_nom'],70),ext,B(r['c_acc_lib']),P(r['c_acc_etg'],12),ou(r['c_acc_complt']),h,P((r['c_adr_num'] or '')+' '+(r['c_adr_voie'] or ''),90),P(r['c_com_nom'],50),P(r['c_maj_don'] or r['c__edit_datemaj'],10)]);n+=1
    print(C);return n
def covoiturage(f,T):
    n=0;vus=[]
    for r in csv.DictReader(open(f,encoding='utf-8-sig')):
        p=point(r['Xlong'],r['Ylat'])
        if not p or r['ouvert'].lower()!='true':continue
        k=(round(p[0],3),round(p[1],3),P(r['nom_lieu'],70).lower())
        if k in vus[-400:]:continue
        vus.append(k);e=lambda x:int(float(x)) if re.fullmatch(r'\d+(\.0)?',x or '') else 0
        T[tuile(*p,10)]['c'].append([*p,P(r['nom_lieu'],70),P(r['type'],40),e(r['nbre_pl']),e(r['nbre_pmr']),B(r['lumiere']),P(r['horaires'],80),P(r['ad_lieu'],90),P(r['com_lieu'],50)]);n+=1
    return n
def velos():
    def g(u):
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25);return json.loads(r.read()),r.headers.get('access-control-allow-origin')
    try:D=g('https://transport.data.gouv.fr/api/datasets')[0]
    except (OSError,ValueError) as x:print('vélos',x);return None
    U={r.get('original_url') or r['url'] for d in D if d['type']=='vehicles-sharing' and not re.search('Autopartage|Trottinettes|Dott|Lime|Voi |Pony|Bird',d['title']) for r in d['resources'] if (r.get('format') or '').lower()=='gbfs'}
    def f(u):
        try:
            d=g(u)[0]['data'];F={a['name']:a['url'] for a in d.get('feeds') or (d.get('fr') or d.get('en') or next(iter(d.values())))['feeds']}
            S=[p for s in g(F['station_information'])[0]['data']['stations'] if (p:=point(s.get('lon'),s.get('lat')))];e,c=g(F['station_status'])
            if not S or c not in('*',UA['Origin']) or not any('num_docks_available' in s for s in e['data']['stations']):return None
            X=[p[0] for p in S];Y=[p[1] for p in S];return [round(min(X)-.01,3),round(min(Y)-.01,3),round(max(X)+.01,3),round(max(Y)+.01,3),F['station_status']]
        except Exception as x:print('  vélos',u[:70],str(x)[:60]);return None
    with concurrent.futures.ThreadPoolExecutor(12) as P_:L=[x for x in P_.map(f,sorted(U)) if x]
    return L
def principal(sortie,srcs=SRC):
    F=[lit(s,n) for s,n in zip(srcs,('acces.csv','dae.csv','covoiturage.csv'))]
    A=collections.defaultdict(list);T=collections.defaultdict(lambda:{'d':[],'c':[]});N={'acces':acces(F[0],A),'dae':dae(F[1],T),'covoiturage':covoiturage(F[2],T)};print(N)
    if N['acces']<300000 or N['dae']<80000 or N['covoiturage']<6000:sys.exit('Fichiers incomplets : copie précédente conservée.')
    for z,D in((12,A),(10,T)):
        os.makedirs(f'{sortie}/{z}',exist_ok=True)
        for (x,y),L in D.items():
            if z==10:L={k:v for k,v in L.items() if v}
            open(f'{sortie}/{z}/{x}-{y}.json.gz','wb').write(gzip.compress(json.dumps(L,ensure_ascii=False,separators=(',',':')).encode(),9,mtime=0))
    v=velos();json.dump(v or [],open(f'{sortie}/velos.json','w'),separators=(',',':'));print('réseaux de vélos',len(v or []))
    json.dump({'fait':dt.date.today().isoformat(),'v':int(time.time()),'n':N,'12':[f'{x}-{y}' for x,y in sorted(A)],'10':[f'{x}-{y}' for x,y in sorted(T)]},open(f'{sortie}/index.json','w'),separators=(',',':'))
if __name__=='__main__':principal(sys.argv[1],sys.argv[2:] or SRC)
