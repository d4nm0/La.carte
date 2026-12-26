#!/usr/bin/env python3
"""Radars fixes publiés par le ministère de l'Intérieur (Licence Ouverte 2.0) : radars.py SORTIE.json
L'application n'en montre jamais l'emplacement : elle en tire des « zones de danger » étendues (article R413-15 du code de la route)."""
import csv,io,json,re,sys,unicodedata,urllib.request
def lit(u):return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'La.carte/1.0 (https://github.com/d4nm0/La.carte)'}),timeout=90).read()
J=json.loads(lit('https://www.data.gouv.fr/api/1/datasets/liste-des-radars-fixes-en-france/'))
R=max((r for r in J['resources'] if (r.get('format') or '').lower()=='csv'),key=lambda r:r['last_modified']);b=lit(R['url'])
try:t=b.decode('utf-8-sig')
except UnicodeDecodeError:t=b.decode('cp1252')
sep=max(';,\t',key=t.split('\n')[0].count);L=[l for l in csv.reader(io.StringIO(t),delimiter=sep) if any(l)]
sa=lambda s:unicodedata.normalize('NFD',s).encode('ascii','ignore').decode().lower().strip()
H=[sa(x) for x in L[0]];print(R['title'],H,L[1])
col=lambda *m:next((i for i,h in enumerate(H) if any(x in h for x in m)),None)
la,lo,ty,vm=col('latitude'),col('longitude'),col('type'),col('vma','vitesse');assert None not in(la,lo),H
n=lambda s:float(s.replace(',','.').strip());O=[]
for l in L[1:]:
    try:y,x=n(l[la]),n(l[lo])
    except (ValueError,IndexError):continue
    if abs(y)>90 or abs(x)>180 or not(x or y):continue
    v=re.search(r'\d+',l[vm]) if vm is not None and vm<len(l) else None
    O.append([round(x,5),round(y,5),int(v[0]) if v else 0,l[ty].strip() if ty is not None else ''])
assert len(O)>2000,len(O)
json.dump({'date':R['last_modified'][:10],'r':O},open(sys.argv[1],'w'),separators=(',',':'),ensure_ascii=False);print(len(O),'radars')
