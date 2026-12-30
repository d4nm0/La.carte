"""Prépare les bornes de recharge de France pour la carte, à partir de la base nationale IRVE
(transport.data.gouv.fr, Licence Ouverte 2.0) : une tuile z9 par zone, et un fichier des seules bornes rapides.
Une station : [lon, lat, nom, enseigne, exploitant, adresse, horaires, réservé, tarif, gratuit, carte bancaire, mise à jour, [[kW, prises, [identifiants], tarif si connu (voir tarifs.py)], …], e-mail de l'exploitant, commune déclarée si le point en est à plus d'un kilomètre, 1 si La Carte a corrigé la position (2 : à la rue près), position officielle]
prises : 1 domestique, 2 type 2, 4 combo CCS, 8 CHAdeMO"""
import collections,csv,datetime as dt,gzip,json,math,os,re,sys,time,urllib.request
import tarifs
URL='https://www.data.gouv.fr/api/1/datasets/r/4ca78c71-4ea4-475d-bd3a-d4aef88f7bf8'
def lit(src):
    if os.path.exists(src):return src
    for e in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(src,headers={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'}),timeout=180) as a,open('irve.csv','wb') as b:
                while c:=a.read(1<<20):b.write(c)
            return 'irve.csv'
        except OSError as x:
            print('essai',e+1,x,flush=True)
            if e==3:raise
            time.sleep(30)
V=lambda x:(x or '').strip().lower() in('true','1','oui','vrai')
P=lambda x,n:re.sub(r'\s+',' ',(x or '')).strip()[:n]
ASC=lambda x:(x or '').strip()
def communes():
    try:
        q=urllib.request.Request('https://geo.api.gouv.fr/communes?fields=code,nom,bbox',headers={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'})
        o={}
        for c in json.load(urllib.request.urlopen(q,timeout=120)):
            if c.get('bbox'):
                b=c['bbox']['coordinates'][0];X=[p[0] for p in b];Y=[p[1] for p in b];o[c['code']]=(c['nom'],min(X),min(Y),max(X),max(Y))
        return o
    except (OSError,ValueError,KeyError) as x:print('communes indisponibles :',x,flush=True);return {}
def loin(c,x,y):
    """Commune déclarée, si le point est à plus d'un kilomètre de ses limites."""
    if not c:return ''
    return c[0] if math.hypot(max(c[1]-x,0,x-c[3])*math.cos(math.radians(y)),max(c[2]-y,0,y-c[4]))*111.3>1 else ''
def lit_tarifs(src):
    f=src or tarifs.telecharge('tarifs.csv')
    if f:
        P,C=tarifs.registre(f);print('registre des tarifs :',len(P),'points de charge',dict(C),flush=True)
        if len(P)>20000:return P
    # registre muet : la copie en ligne, avec ses prix, vaut mieux qu'une copie sans, pendant quelques jours
    try:
        with urllib.request.urlopen('https://raw.githubusercontent.com/d4nm0/La.carte/bornes/index.json',timeout=60) as r:j=json.load(r)
        if j.get('prix') and (dt.date.today()-dt.date.fromisoformat(j['fait'])).days<5:sys.exit('Registre des tarifs indisponible : copie précédente conservée.')
    except (OSError,ValueError) as x:print(x)
    return {}
def principal(sortie,src=URL,srct=None):
    TAR=lit_tarifs(srct);nt=collections.Counter()
    COM=communes();PLUS={};COR=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'bornes-corrections.json'),encoding='utf-8'));cor=set();S={};G=collections.defaultdict(collections.Counter);vus=set();n=rej=0;C=collections.Counter()
    for r in csv.DictReader(open(lit(src),encoding='utf-8')):
        n+=1;i=ASC(r['id_pdc_itinerance'])
        try:lon,lat=float(r['consolidated_longitude']),float(r['consolidated_latitude'])
        except ValueError:rej+=1;continue
        if i and i in vus or not(-63.5<lon<56 and -22<lat<51.5):rej+=1;continue
        o=COR.get(ASC(r['id_station_itinerance']));c1=0
        if o and math.hypot(lon-o['de'][0],lat-o['de'][1])<2e-4:(lon,lat),c1=o['a'],2 if o.get('rue') else 1;cor.add(ASC(r['id_station_itinerance']))
        if V(r['station_deux_roues']):rej+=1;continue
        vus.add(i)
        try:kw=float(r['puissance_nominale'].replace(',','.'))
        except ValueError:kw=0
        if kw>1000:kw/=1000
        if kw>500:kw=0
        m=V(r['prise_type_ef'])|V(r['prise_type_2'])<<1|V(r['prise_type_combo_ccs'])<<2|V(r['prise_type_chademo'])<<3
        res=int('réserv' in (r['condition_acces'] or '').lower());C[r['condition_acces']]+=1
        k=(round(lon,4),round(lat,4),res)
        s=S.get(k)
        if not s:s=S[k]=[round(lon,5),round(lat,5),P(r['nom_station'],70),P(r['nom_enseigne'],50),P(r['nom_operateur'],50),P(r['adresse_station'],110),P(r['horaires'],80),res,P(r['tarification'],160),int(V(r['gratuit'])),int(V(r['paiement_cb'])),P(r['date_maj'],10),{}]
        if k not in PLUS:PLUS[k]=[c if re.fullmatch(r'[\w.+-]+@[\w-]+(\.[\w-]+)+',c:=P(r.get('contact_operateur'),80)) else '',loin(COM.get(ASC(r.get('code_insee_commune'))),lon,lat)]+([c1,o['de']] if c1 else [])
        s[12].setdefault((round(kw,1),m),[]).append(i if i.startswith('FR') else '')
        t=tarifs.choisit(TAR.get(i),None if V(r['gratuit']) else tarifs.lis_texte(r['tarification'],P(r['date_maj'],10)));nt['sans' if not t else 'texte' if t[2] else 'registre']+=1
        if t:G[k,round(kw,1),m][json.dumps(t,ensure_ascii=False)]+=1
    L=[s[:12]+[[[a,b,[x for x in ids if x] if any(ids) else len(ids)]+([json.loads(G[k,a,b].most_common(1)[0][0])] if (k,a,b) in G else []) for (a,b),ids in sorted(s[12].items(),reverse=True)]]+PLUS[k] for k,s in S.items()]
    if len(L)<30000:sys.exit(f'Seulement {len(L)} stations : copie précédente conservée.')
    T=collections.defaultdict(list)
    for s in L:
        x=int((s[0]+180)/360*512);y=int((1-math.asinh(math.tan(math.radians(s[1])))/math.pi)/2*512);T[x,y].append(s)
    os.makedirs(sortie+'/9',exist_ok=True)
    def ecrit(f,o):
        d=gzip.compress(json.dumps(o,ensure_ascii=False,separators=(',',':')).encode(),9,mtime=0);open(f'{sortie}/{f}','wb').write(d);return len(d)
    t=sum(ecrit(f'9/{x}-{y}.json.gz',l) for (x,y),l in T.items())
    R=[]
    for s in L:
        g=[q for q in s[12] if q[0]>=43 and q[1]&12]
        if g and not s[7] and s[0]>-6:R.append(s[:12]+[g])
    q=ecrit('rapides.json.gz',R)
    json.dump({'fait':dt.date.today().isoformat(),'v':int(time.time()),'stations':len(L),'points':len(vus),'rapides':len(R),'prix':nt['registre']+nt['texte'],'9':sorted(f'{x}-{y}' for x,y in T)},open(sortie+'/index.json','w'),separators=(',',':'))
    print(n,'lignes',rej,'écartées',len(L),'stations',len(T),'tuiles',t//1000,'ko ;',len(R),'rapides',q//1000,'ko');print(C.most_common(6));print('prix du kWh :',dict(nt),';',sum(any(len(g)>3 for g in s[12]) for s in L),'stations ; rapides',sum(any(len(g)>3 for g in s[12]) for s in R));print('corrections utilisées',sorted(cor),'; devenues inutiles',sorted(set(COR)-cor-{'_'}))
if __name__=='__main__':principal(*sys.argv[1:])
