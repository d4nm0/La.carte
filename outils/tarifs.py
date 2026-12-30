"""Prix du kWh des bornes, en euros TTC, pour outils/bornes.py.
1. Registre des tarifs QualiCharge (État, Licence Ouverte 2.0) : tarifs à l'acte, au format OCPI, envoyés par les exploitants.
2. À défaut, le texte libre du fichier national, lu seulement quand il est sans ambiguïté.
Un tarif : [prix ou [[prix, début, fin, jours], …], frais en clair, source (0 registre, 1 texte), date]
Hors taxes ou TTC : la règle d'OCPI (prix hors taxes sauf mention contraire) a été recoupée le 30 décembre 2026 avec les textes des exploitants."""
import collections,csv,datetime as dt,json,re,time,urllib.request
URL='https://proxy.transport.data.gouv.fr/resource/qualicharge-irve-ocpi-tarifs'
JOURS=['MONDAY','TUESDAY','WEDNESDAY','THURSDAY','FRIDAY','SATURDAY','SUNDAY']
fr=lambda v,n=2:f'{v:.{n}f}'.replace('.',',')
def ttc(prix,tva,compris):
    """None si on ne peut pas trancher."""
    if compris=='YES':return prix
    if tva:return prix*(1+tva/100)
    if compris=='NO':return prix*1.2
    # taxe non précisée : 0,4916 est un hors taxes (0,59 TTC) ; un prix rond peut être l'un ou l'autre
    return prix*1.2 if abs(prix*100-round(prix*100))>.02 else None
def h(x):
    m=re.match(r'(\d\d?):(\d\d)',x or '');return int(m[1])*60+int(m[2]) if m else None
def lis_tarif(t):
    if t.get('currency')!='EUR':return None
    c=t.get('tax_included');E=[];F=[];rang=False
    for e in t.get('elements') or []:
        r=e.get('restrictions') or {};autres=set(r)-{'start_time','end_time','day_of_week','min_power','max_power','max_duration'}-({'min_duration'} if not r.get('min_duration') else set())
        for p in e.get('price_components') or []:
            k,v=p.get('type'),p.get('price')
            if v is None:continue
            if k=='ENERGY':
                if autres or (r.get('min_power') or 0)>900 or 0<(r.get('max_duration') or 0)<3600:continue
                x=ttc(v,p.get('vat'),c)
                if x is None:return None
                j=sum(1<<JOURS.index(d) for d in r.get('day_of_week') or [] if d in JOURS) or 127;a,b=h(r.get('start_time')),h(r.get('end_time'))
                if a is None or b is None or a==b or a==0 and b==1439:a,b=0,1440
                E.append([round(x,3),a,b or 1440,j])
            elif v>0:
                x=ttc(v,p.get('vat'),c);x=x if x is not None else v*1.2
                if k=='FLAT':F.append((0,f'{fr(x)} € par recharge'))
                elif k=='TIME':
                    d=r.get('min_duration') or 0;F.append((1,(f'{fr(x/60)} € par minute de recharge' if x>=.6 else '')+(f' après {round(d/60)} min' if x>=.6 and d>=120 else '')))
                elif k=='PARKING_TIME':F.append((2,(round(x/60,2),)))
                elif k=='CONGESTION_TIME':F.append((3,(round(x/60,2),)))
    if not E or not all(.05<=e[0]<=1.6 for e in E):return None
    # la première règle qui convient l'emporte : ce qui suit une règle valable tout le temps ne sert plus
    for i,e in enumerate(E):
        if e[1:]==[0,1440,127]:E=E[:i+1];break
    prix=E[0][0] if len({e[0] for e in E})==1 else E
    T=[]
    for n in(0,1):
        for x in dict.fromkeys(f for k,f in F if k==n and f):T.append(x)
    for n,b in{2:' si vous restez branché après la recharge',3:' si la station est très fréquentée'}.items():
        m=max((f[0] for k,f in F if k==n),default=0)
        if m>=.01:T.append(f"jusqu'à {fr(m)} € par minute{b}")
    return prix,' ; '.join(T)
def registre(chemin):
    csv.field_size_limit(1<<30);M=dt.datetime.now(dt.timezone.utc).isoformat();P={};C=collections.Counter()
    for r in csv.DictReader(open(chemin,encoding='utf-8')):
        if r['end'] and r['end'].replace(' ','T')<M or r['start'].replace(' ','T')>M:C['clos']+=1;continue
        try:t=json.loads(r['raw']);I=json.loads(r['id_pdc_itinerance'])
        except ValueError:C['illisible']+=1;continue
        if (t.get('start_date_time') or '')>M or '' <(t.get('end_date_time') or '')<M:C['hors période']+=1;continue
        if t.get('type') not in(None,'AD_HOC_PAYMENT'):C[t['type']]+=1;continue
        x=lis_tarif(t);C['lu' if x else 'écarté']+=1
        if not x:continue
        # à l'acte déclaré comme tel d'abord, puis le plus récent
        q=(t.get('type')=='AD_HOC_PAYMENT',r['start'])
        for i in I:
            if i not in P or P[i][0]<q:P[i]=(q,[x[0],x[1],0,(t.get('last_updated') or r['start'])[:10]])
    return{i:v[1] for i,v in P.items()},C
R=re.compile(r"(\d{1,2}(?:[.,]\d+)?)\s*(€|eur(?:os?)?\b|e\b|cts?\b|c€)?\s*(ttc|ht)?\s*(?:/|par|le|du)\s*k\s*w\s*h\s*(\(?\s*(?:ttc|ht)\b)?",re.I)
def lis_texte(t,maj=''):
    """« 0,54 € TTC / kWh », « HPC 49cts/Kwh », « entre 07:00 et 22:00 : 0.3333€ par kwh de charge » (cette dernière forme est hors taxes)."""
    if not t or 'kw' not in t.lower():return None
    auto=re.match(r'\s*(entre \d|par défaut)',t);S=set()
    for m in R.finditer(t):
        v=float(m[1].replace(',','.'));u=(m[2] or '').lower();x=(m[3] or m[4] or '').lower()
        if u[:1]=='c':v/=100
        elif not u and not auto:continue
        if auto or 'ht' in x:v*=1.2
        S.add((round(v,2),'ttc' in x))
    if any(s[1] for s in S):S={s for s in S if s[1]}
    # plusieurs prix différents dans le texte : on ne choisit pas à la place de l'exploitant
    V={s[0] for s in S}
    return[V.pop(),'',1,maj] if len(V)==1 and .05<=min(V)<=1.6 else None
FRAIS=(dt.date.today()-dt.timedelta(days=365)).isoformat()
def choisit(reg,tex):
    """Un texte de plus d'un an ne vaut plus rien. S'il contredit le registre, le plus récent des deux l'emporte."""
    if tex and (not re.fullmatch(r'\d{4}-\d\d-\d\d',tex[3] or '') or tex[3]<FRAIS or tex[3]>dt.date.today().isoformat()):tex=None
    if reg and tex and not isinstance(reg[0],list) and abs(reg[0]-tex[0])>.0151 and tex[3]>reg[3]:return[tex[0],reg[1],1,tex[3]]
    return reg or tex
def telecharge(dest):
    for e in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL,headers={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'}),timeout=180) as a,open(dest,'wb') as b:
                while c:=a.read(1<<20):b.write(c)
            return dest
        except OSError as x:
            print('tarifs, essai',e+1,x,flush=True)
            if e<3:time.sleep(30)
    return None
