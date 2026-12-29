"""Lit les enseignes sur les photos Panoramax proches des commerces du registre absents d'OpenStreetMap.
enseignes.py SORTIE [ANCIEN] : SORTIE/index.json {fait, lues, zones, l: [commerce, avec o: [photo, date, texte lu, lon, lat, fiabilité, abscisse, hauteur, photo à 360°]]}
et SORTIE/textes.json.gz (textes déjà lus, pour ne jamais relire une photo). Rien n'est envoyé à OpenStreetMap : une personne regarde chaque photo."""
import collections,concurrent.futures as cf,datetime as dt,gzip,io,json,math,multiprocessing as mp,os,re,sys,time,unicodedata,urllib.error,urllib.parse,urllib.request
UA={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'}
ICI=os.path.dirname(os.path.abspath(__file__));MAXI=int(os.environ.get('MAXI','2500'));DUREE=int(os.environ.get('DUREE','9000'))
def octets(u,ms=60):
    for n in range(5):
        try:return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=ms).read()
        except urllib.error.HTTPError as e:
            if e.code in(403,404) or n==4:raise
            time.sleep(3*(n+1))
        except OSError:
            if n==4:raise
            time.sleep(3*(n+1))
def js(u):return json.loads(octets(u))
nn=lambda s:unicodedata.normalize('NFD',s or '').encode('ascii','ignore').decode().lower()
GEN=set('sarl sas sasu eurl sa sci snc societe ets etablissements le les la l de du des d et a au aux en the chez un une boulangerie patisserie restaurant pizzeria pharmacie salon coiffure institut garage auto automobiles hotel bar cafe tabac presse optique opticien boucherie charcuterie agence magasin cie france centre'.split())
# mots que l'on lit partout dans une rue : seuls, ils ne prouvent rien
RUE=set('ouvert ferme entree sortie parking passage livraison livraisons police mairie gare ecole poste immobilier assurance assurances banque coiffeur beaute mode services service depot vente location espace maison habitat conseil cuisine cuisines sport sports loisirs nature marche plus pressing laverie vetements chaussures bijouterie fleurs fleuriste primeur epicerie alimentation sandwich kebab pizza burger tacos sushi traiteur glaces snack brasserie creperie boutique paris montargis taxi ambulance contact rapide drive station lavage carrosserie mecanique pneus controle technique occasion house shop store home market'.split())
def mots(s,X=()):return [w for w in re.split(r'[^a-z0-9]+',nn(s)) if len(w)>1 and w not in GEN and w not in X]
def pareil(a,b,X=()):
    A,B=mots(a,X),mots(b,X)
    if not A or not B:return 0
    x,y=''.join(A),''.join(B)
    if x==y or min(len(x),len(y))>3 and(x in y or y in x):return 1
    n=sum(any(v==w or len(v)>3 and len(w)>3 and(v.startswith(w) or w.startswith(v)) for w in B) for v in A);return n/min(len(A),len(B))
def dist(a,b):return math.hypot((a[0]-b[0])*111320*math.cos(math.radians(a[1])),(a[1]-b[1])*111320)
def cap(a,b):return math.degrees(math.atan2((b[0]-a[0])*math.cos(math.radians(a[1])),b[1]-a[1]))%360
def naf():
    """Même table d'activités que la page, lue dans index.html."""
    s=re.search(r'47\.11A shop=frozen_food[^`]*',open(os.path.join(ICI,'..','index.html'),encoding='utf-8').read())[0]
    return {l.split(' ')[0]:{l.split(' ')[1].split('=')[1],*l.split(' ')[2:]} for l in s.split('|')}
def tuile(lo,la,z):return int((lo+180)/360*2**z),int((1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*2**z)
def manquants(z,NAF):
    E=[];F=[list(NAF)]
    # le registre ne donne jamais plus de 10 000 entreprises par demande : au-delà, les activités sont partagées en deux
    while F:
        A=F.pop();p=fin=1
        while p<=fin:
            j=js('https://recherche-entreprises.api.gouv.fr/search?'+urllib.parse.urlencode({**{k:v for k,v in z.items() if k!='nom'},'activite_principale':','.join(A),'etat_administratif':'A','per_page':25,'page':p,'minimal':'true','include':'matching_etablissements','limite_matching_etablissements':100}))
            if p==1 and j['total_results']>=10000 and len(A)>1:F+=[A[:len(A)//2],A[len(A)//2:]];break
            fin=min(400,j['total_pages']);p+=1;time.sleep(.2)
            E+=[(r,m) for r in j['results'] for m in r['matching_etablissements'] or [] if m['etat_administratif']=='A' and m['activite_principale'] in NAF and re.match(r'-?\d',m['latitude'] or '')]
    X={w for _,m in E for w in re.split(r'[^a-z0-9]+',nn(m['libelle_commune']))};T={tuile(float(m['longitude'])+a,float(m['latitude'])+b,12) for _,m in E for a in(-.006,.006) for b in(-.004,.004)}
    G=collections.defaultdict(list);K=('shop','amenity','tourism','leisure','office','craft','healthcare');cl=lambda x,y:(math.floor(x/.006),math.floor(y/.004))
    for x,y in T:
        try:L=json.loads(gzip.decompress(octets(f'https://raw.githubusercontent.com/d4nm0/La.carte/donnees/12/{x}-{y}.json.gz')))
        except urllib.error.HTTPError:continue
        for o in L:
            v=[o[4][k] for k in K if o[4].get(k)]
            if v:G[cl(o[2],o[3])].append((o[2],o[3],v,[o[4][k] for k in('name','brand','operator') if o[4].get(k)]))
    M=[];vu=set()
    for r,m in E:
        if m['siret'] in vu:continue
        vu.add(m['siret']);ll=(float(m['longitude']),float(m['latitude']));part=str(r['nature_juridique'] or '1').startswith('1');civ=set(re.split(r'[^a-z0-9]+',nn(r['nom_complet'])));brut=[x for x in [*(m['liste_enseignes'] or []),m['nom_commercial']] if x]
        ens=[x for x in brut if any(len(w)>1 and w not in civ for w in re.split(r'[^a-z0-9]+',nn(x))) or '(' in r['nom_complet'] and ' ' not in x.strip()] if part else brut
        N=[x for x in ens+([] if part else [r['nom_raison_sociale'],*re.findall(r'\(([^)]*)\)',r['nom_complet'] or '')]) if x]
        if not N:continue
        i,j=cl(*ll);ok=False
        for x in range(i-1,i+2):
            for y in range(j-1,j+2):
                for a,b,v,noms in G.get((x,y),()):
                    d=dist(ll,(a,b))
                    if d>400:continue
                    f=any(w in NAF[m['activite_principale']] for w in v);s=max([pareil(n,q,X) for n in [*N,r['nom_complet']] for q in noms] or [0])
                    if s>=.6 or f and(d<35 or s>=.5 and d<250):ok=True
        if not ok:M.append({'s':m['siret'],'N':N,'ll':ll,'e':{'n':(ens or N)[0],'a':m['activite_principale'],'ad':re.sub(r' \d{5} .*$','',m['adresse'] or ''),'v':m['libelle_commune'] or '','ll':[round(x,5) for x in ll],'d':m['date_creation'] or '','p':1 if m['caractere_employeur']=='O' or re.fullmatch(r'0[1-9]|[1-9]\d',m['tranche_effectif_salarie'] or '') else 2 if ens else 3}})
    return M,X
def photos(M):
    """Photos à moins de 45 m de chaque commerce, les plus proches et les plus récentes d'abord."""
    def f(m):
        x,y=m['ll'];d=.00042
        try:F=js(f'https://api.panoramax.xyz/api/search?limit=60&bbox={x-d*1.5:.6f},{y-d:.6f},{x+d*1.5:.6f},{y+d:.6f}')['features']
        except (OSError,ValueError) as e:print('photos',m['s'],str(e)[:60]);return
        F=[p for p in F if p['properties'].get('datetime','')[:4]>=str(dt.date.today().year-4)];C=[]
        for p in sorted(F,key=lambda p:dist(m['ll'],p['geometry']['coordinates'])+4*(dt.date.today().year-int(p['properties']['datetime'][:4]))):
            c=p['geometry']['coordinates']
            if dist(m['ll'],c)<=45 and all(dist(c,q['ll'])>5 for q in C):
                q=p['properties'];C.append({'id':p['id'],'ll':c,'t':q['datetime'][:10],'az':q.get('view:azimuth'),'f':(q.get('pers:interior_orientation') or {}).get('field_of_view'),'u':p['assets']['hd']['href']})
            if len(C)>=6:break
        m['P']=C
    with cf.ThreadPoolExecutor(4) as P:list(P.map(f,M))
OCR=None
def lit(p):
    global OCR
    try:
        import numpy as np
        from PIL import Image
        Image.MAX_IMAGE_PIXELS=None
        if OCR is None:
            from rapidocr_onnxruntime import RapidOCR
            OCR=RapidOCR(intra_op_num_threads=1,inter_op_num_threads=1)
        im=Image.open(io.BytesIO(octets(p['u']))).convert('RGB');W,H=im.size;pano=abs(W/H-2)<.05;b=im.crop((0,int(H*.27),W,int(H*.56))) if pano else im;s=min(1,(6000 if pano else 2400)/W);b=b.resize((int(b.width*s),int(b.height*s)));w,h=b.size;n=max(1,round(w/1500)) if pano else 1;L=[]
        for k in range(n):
            x0=max(0,k*w//n-120);R,_=OCR(np.array(b.crop((x0,0,min(w,(k+1)*w//n+120),h)))[:,:,::-1])
            for q,t,c in R or []:
                if float(c)>.6 and len(re.sub(r'[^a-z]','',nn(t)))>2:L.append([t[:60],round(float(c),2),round((sum(z[0] for z in q)/4+x0)/w,4),round(sum(z[1] for z in q)/4/h,3)])
        return p['id'],L
    except Exception as e:print('photo',p['id'],str(e)[:80],flush=True);return p['id'],None
def vu(noms,L,X):
    """Meilleur texte qui porte l'un des noms : (note, texte, abscisse, hauteur dans la bande lue). Un nom fait de mots courants ne compte pas."""
    from difflib import SequenceMatcher as S
    B=(0,'',0,0);T=[tuple(l) for l in L]+[(a[0]+' '+b[0],min(a[1],b[1]),(a[2]+b[2])/2,a[3]) for a in L for b in L if a is not b and abs(a[2]-b[2])<.035 and abs(a[3]-b[3])<.12]
    for n in noms:
        A=[w for w in mots(n,X) if not w.isdigit()];U=[w for w in A if w not in RUE];x=''.join(A)
        if not U or len(''.join(U))<4:continue
        for t,c,p,h in T:
            y=re.sub(r'[^a-z0-9]','',nn(t))
            if len(y)<4:continue
            if x==y:s=1
            elif len(x)>=6 and x in y:s=.97
            elif len(x)<6:s=1 if x in re.split(r'[^a-z0-9]+',nn(t)) else 0
            else:s=S(None,x,y).ratio() if abs(len(x)-len(y))<=3 else max((S(None,x,y[i:i+len(x)]).ratio() for i in range(len(y)-len(x)+1)),default=0) if len(y)>len(x) else 0
            if s>=.86 and s*c>B[0]:B=(s*c,t,p,h)
    return B
def principal(sortie,ancien=None):
    t0=time.time();NAF=naf();lus={}
    if ancien and os.path.exists(f'{ancien}/textes.json.gz'):lus=json.loads(gzip.open(f'{ancien}/textes.json.gz').read())
    V={};Z=[];reste=0
    for z in json.load(open(os.path.join(ICI,'enseignes.json'))):
        M,X=manquants(z,NAF);photos(M);P={}
        for r in range(6):
            for m in M:
                if len(m.get('P') or [])>r:P.setdefault(m['P'][r]['id'],m['P'][r])
        A=[p for k,p in P.items() if k not in lus];F=A[:MAXI];reste+=len(A)-len(F);print(z['nom'],len(M),'absents,',sum(bool(m.get('P')) for m in M),'avec photo,',len(P),'photos dont',len(A),'à lire',flush=True)
        with mp.get_context('spawn').Pool(os.cpu_count()) as Q:
            for i,(k,L) in enumerate(Q.imap_unordered(lit,F)):
                if L is not None:lus[k]=L
                if i%100==99:print(i+1,round(time.time()-t0),'s',flush=True)
                if time.time()-t0>DUREE:reste+=len(F)-i;Q.terminate();break
        for m in M:
            B=[]
            for p in m.get('P') or []:
                s,t,x,h=vu(m['N'],lus.get(p['id'],[]),X)
                if not s:continue
                a=None if p['az'] is None else (p['az']+(x-.5)*(p['f'] or 70))%360;d=dist(p['ll'],m['ll'])
                if a is not None and d>18 and abs((cap(p['ll'],m['ll'])-a+180)%360-180)>80:continue
                B.append((s,p,t,a,x,.27+h*.29 if p['f']==360 else h))
            if not B:continue
            B.sort(key=lambda b:-b[0]);s,p,t,a,x,h=B[0];pos=None
            if a is not None:
                # deux photos qui voient la même enseigne : croisement des directions ; sinon, 9 m devant la photo
                c=math.cos(math.radians(p['ll'][1]));d=9
                for _,q,_,e,*_ in B[1:]:
                    if e is None:continue
                    dx,dy=(q['ll'][0]-p['ll'][0])*111320*c,(q['ll'][1]-p['ll'][1])*111320;sa,ca,se,ce=math.sin(math.radians(a)),math.cos(math.radians(a)),math.sin(math.radians(e)),math.cos(math.radians(e));D=sa*ce-ca*se
                    if abs(D)>.25 and 3<(k:=(dx*ce-dy*se)/D)<35:d=k;break
                pos=[round(p['ll'][0]+d*math.sin(math.radians(a))/111320/c,6),round(p['ll'][1]+d*math.cos(math.radians(a))/111320,6)]
            m['o']=[p['id'],p['t'],t,*(pos or [round(v,6) for v in p['ll']]),round(s,2),round(x,4),round(h,3),int(p['f']==360)]
        # une enseigne ne sert qu'à un commerce : celui dont le nom entier lui ressemble le plus
        from difflib import SequenceMatcher as S
        G=collections.defaultdict(list);plat=lambda t:re.sub(r'[^a-z0-9]','',nn(t))
        for m in M:
            if 'o' in m:G[m['o'][0],round(m['o'][6],2)].append(m)
        for L in G.values():
            L.sort(key=lambda m:-max(S(None,plat(n),plat(m['o'][2])).ratio() for n in m['N']))
            for m in L[1:]:
                if plat(m['N'][0])!=plat(L[0]['N'][0]):del m['o']
        for m in M:
            if 'o' in m:V[m['s']]={'s':m['s'],**m['e'],'o':m['o']};m['V']=1
        Z.append({**z,'absents':len(M),'photo':sum(bool(m.get('P')) for m in M),'lus':sum(m.get('V',0) for m in M)});print(Z[-1])
        if os.environ.get('MONTRE'):
            for m in M:
                if m['s'] in V:print(m['N'][:2],'<-',m['o'][2],m['o'][5:],m['o'][1],round(dist(m['ll'],m['o'][3:5])),'m')
    os.makedirs(sortie,exist_ok=True);json.dump({'fait':dt.date.today().isoformat(),'reste':reste,'zones':Z,'l':list(V.values())},open(f'{sortie}/index.json','w'),ensure_ascii=False,separators=(',',':'));open(f'{sortie}/textes.json.gz','wb').write(gzip.compress(json.dumps(lus,ensure_ascii=False,separators=(',',':')).encode(),9,mtime=0))
if __name__=='__main__':principal(*sys.argv[1:3])
