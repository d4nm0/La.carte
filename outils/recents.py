#!/usr/bin/env python3
"""Ce qui a changé dans OpenStreetMap depuis la dernière copie des lieux (lieux.py), d'après les fichiers horaires d'OpenStreetMap.
recents.py CACHE SORTIE NOM=DOSSIER...   chaque DOSSIER est une copie déjà faite (branches « donnees » et « canada »).
Sortie : NOM/8/x-y.json.gz : [type, id, 0] lieu disparu ou fermé, [type, id, lon, lat, étiquettes] lieu nouveau ou changé ; index.json.
Limite : une étiquette de commerce ajoutée sur un bâtiment déjà dessiné, sans toucher à ses points, attend la copie de la nuit (sa position n'est pas dans ces fichiers)."""
import concurrent.futures as cf,datetime as dt,glob,gzip,io,json,os,sys,time,urllib.request,xml.etree.ElementTree as ET
import numpy as np
from lieux import GARDE,voulu,tuile
BASE='https://planet.openstreetmap.org/replication/hour/'
TY={'node':'n','way':'w','relation':'r'};BOITES={'donnees':(-5.4,41.2,9.8,51.3),'canada':(-141,41.6,-52.5,70)}
lis=lambda p:json.loads(gzip.decompress(open(p,'rb').read()))
def prend(u):
    for essai in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'}),timeout=90) as r:return r.read()
        except OSError:
            if essai==4:raise
            time.sleep(5*(essai+1))
def reduit(brut):
    """Fichier horaire -> (lieux voulus, identifiants des autres éléments modifiés ou supprimés)"""
    P={};V={};A={'n':set(),'w':set(),'r':set()}
    for _,a in ET.iterparse(io.BytesIO(gzip.decompress(brut)),('end',)):
        if a.tag not in('create','modify','delete'):continue
        for e in a:
            y=TY[e.tag];i=int(e.get('id'));t={x.get('k'):x.get('v') for x in e if x.tag=='tag'};p=None
            if y=='n' and e.get('lon'):p=P[i]=(float(e.get('lon')),float(e.get('lat')))
            if a.tag!='delete' and voulu(t):
                n=[int(x.get('ref')) for x in e if x.tag=='nd'] if y=='w' else None
                V[y,i]=[p,n,{k:v for k,v in t.items() if GARDE.match(k)}];A[y].discard(i)
            else:
                V.pop((y,i),None)
                if a.tag!='create':A[y].add(i)
        a.clear()
    L=[]
    for (y,i),(p,n,t) in V.items():
        if n:
            q=[P[x] for x in n if x in P]
            if len(q)>=min(3,len(set(n))):X=[a for a,_ in q];Y=[b for _,b in q];p=((min(X)+max(X))/2,(min(Y)+max(Y))/2)
        L.append([y,i,round(p[0],5) if p else None,round(p[1],5) if p else None,t])
    return L,A
def heure(cache,n):
    f=f'{cache}/{n}.npz'
    if not os.path.exists(f):
        s=f'{n:09d}';L,A=reduit(prend(f'{BASE}{s[:3]}/{s[3:6]}/{s[6:]}.osc.gz'))
        np.savez_compressed(f+'.tmp.npz',l=np.frombuffer(json.dumps(L,ensure_ascii=False).encode(),np.uint8),**{k:np.array(sorted(v),np.int64) for k,v in A.items()});os.replace(f+'.tmp.npz',f)
    return n
def principal(cache,sortie,bases):
    os.makedirs(cache,exist_ok=True);E=dict(l.split('=',1) for l in prend(BASE+'state.txt').decode().splitlines() if '=' in l)
    fin=int(E['sequenceNumber']);tf=dt.datetime.fromisoformat(E['timestamp'].replace('\\','').replace('Z','+00:00'));I={n:json.load(open(d+'/index.json')) for n,d in bases.items()}
    # vieille copie sans heure connue : on remonte de trois jours
    deb={n:dt.datetime.fromisoformat((j.get('osm') or j['fait']+'T00:00:00Z').replace('Z','+00:00'))-dt.timedelta(hours=1 if j.get('osm') else 72) for n,j in I.items()}
    H={n:max(fin-24*30,fin-int((tf-d).total_seconds()//3600)) for n,d in deb.items()};S=range(min(H.values()),fin+1)
    with cf.ProcessPoolExecutor(4) as x:list(x.map(heure,[cache]*len(S),S))
    for f in glob.glob(cache+'/*.npz'):
        if int(os.path.basename(f).split('.')[0])<S[0]:os.unlink(f)
    X={'v':int(time.time()),'jusqu':tf.strftime('%Y-%m-%dT%H:%M:%SZ'),'t':{}}
    for nom,d in bases.items():
        F=glob.glob(d+'/12/*.json.gz');ids={'n':[],'w':[],'r':[]}
        for f in F:
            for e in lis(f):ids[e[0]].append(e[1])
        ids={k:np.unique(np.array(v,np.int64)) for k,v in ids.items()};C={}
        for n in range(H[nom],fin+1):
            z=np.load(f'{cache}/{n}.npz')
            for k in 'nwr':
                for i in z[k][np.isin(z[k],ids[k])].tolist():C[k,i]=0
                suivis=np.array([i for (y,i),c in C.items() if y==k and c],np.int64)
                for i in suivis[np.isin(suivis,z[k])].tolist():C[k,i]=0
            for y,i,lo,la,t in json.loads(z['l'].tobytes()):
                a=C.get((y,i))
                if lo is None and a:lo,la=a[0],a[1]
                C[y,i]=[lo,la,t]
        b=BOITES[nom];Z={tuple(int(v)>>3 for v in k.split('-')) for k in I[nom]['12']};T={};vu=set();nb=[0,0,0]
        def pose(p,e):T.setdefault(tuile(*p,8),{})[e[0]+str(e[1])]=e
        for f in F:
            for y,i,lo,la,t in lis(f):
                c=C.get((y,i),1)
                if c==1:continue
                vu.add((y,i))
                if c==0:pose((lo,la),[y,i,0]);nb[0]+=1;continue
                p=(lo if c[0] is None else c[0],la if c[1] is None else c[1])
                # le milieu d'un bâtiment recalculé à partir d'une partie de ses points bouge un peu : on garde l'ancien
                if y!='n' and abs(p[0]-lo)<.003 and abs(p[1]-la)<.002:p=(lo,la)
                if c[2]==t and abs(p[0]-lo)<2e-5 and abs(p[1]-la)<2e-5:continue
                e=[y,i,*p,c[2]];pose((lo,la),e);pose(p,e);nb[1]+=1
        for (y,i),c in C.items():
            if not c or (y,i) in vu or c[0] is None or not(b[0]<=c[0]<=b[2] and b[1]<=c[1]<=b[3]) or tuile(c[0],c[1],9) not in Z:continue
            pose(c[:2],[y,i,*c]);nb[2]+=1
        os.makedirs(f'{sortie}/{nom}/8',exist_ok=True);o=0
        for (x,y),l in T.items():
            g=gzip.compress(json.dumps(list(l.values()),ensure_ascii=False,separators=(',',':')).encode(),9,mtime=0);o+=len(g);open(f'{sortie}/{nom}/8/{x}-{y}.json.gz','wb').write(g)
        X['t'][nom]=sorted(f'{x}-{y}' for x,y in T);print(f'{nom} : depuis {deb[nom]:%F %HZ} ({fin+1-H[nom]} h), {nb[0]} disparus, {nb[1]} changés, {nb[2]} nouveaux, {o//1024} Ko',flush=True)
    json.dump(X,open(sortie+'/index.json','w'),separators=(',',':'));print("jusqu'à",X['jusqu'])
if __name__=='__main__':principal(sys.argv[1],sys.argv[2],dict(a.split('=',1) for a in sys.argv[3:]))
