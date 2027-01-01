"""Contrôle quotidien de La Carte : ouvre le site comme un téléphone et vérifie ce dont on se sert tous les jours.
Un contrôle raté est refait 10 minutes plus tard ; seul un échec confirmé donne une alerte (un ticket GitHub, donc un mail à la personne responsable).
Usage : python outils/surveille.py resultat.json [adresse]"""
import asyncio,datetime as dt,json,os,re,socket,ssl,sys,time,urllib.request
from playwright.async_api import async_playwright
SITE='https://carte.tousco.org/';DON='https://raw.githubusercontent.com/d4nm0/La.carte/'
MTG=[2.7327,47.9977]
class Rate(Exception):pass
def veut(ok,m):
    if not ok:raise Rate(m)
def lis(u,t=40):
    with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'La.carte-surveillance/1.0 (https://github.com/d4nm0/La.carte)','Cache-Control':'no-cache'}),timeout=t) as r:return r.read()
def age(x):
    d=dt.datetime.fromisoformat(x.replace('Z','+00:00'));d=d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc);return (dt.datetime.now(dt.timezone.utc)-d).total_seconds()/3600

# ---------- fraîcheur des copies ----------
async def copies(_):
    P=[];ok=[]
    for b,k,h,n in(('donnees','osm',60,'lieux de France'),('recents','jusqu',30,'changements récents'),('bornes','fait',96,'bornes'),('complements','fait',24*12,'compléments'),('canada','osm',24*12,'Canada'),('enseignes','fait',96,'enseignes'),('vitesses','fait',24*23,'limitations probables')):
        try:
            j=json.loads(lis(f'{DON}{b}/index.json?v={int(time.time())}'));a=age(j[k]);(P if a>h else ok).append(f'{n} : {a:.0f} h')
            if b=='donnees' and j['lieux']<2.8e6:P.append(f"seulement {j['lieux']} lieux")
            if b=='bornes' and j.get('prix',0)<20000:P.append(f"seulement {j.get('prix',0)} prix de recharge")
        except Exception as e:P.append(f'{n} : illisible ({type(e).__name__})')
    veut(not P,'copie trop vieille ou incomplète : '+', '.join(P));return ', '.join(ok)
async def certificat(_):
    with socket.create_connection(('carte.tousco.org',443),timeout=20) as s,ssl.create_default_context().wrap_socket(s,server_hostname='carte.tousco.org') as t:f=t.getpeercert()['notAfter']
    j=(ssl.cert_time_to_seconds(f)-time.time())/86400;veut(j>10,f'certificat du site périmé dans {j:.0f} jours');return f'encore {j:.0f} jours'

# ---------- l'appli, comme sur un téléphone ----------
T="()=>{const s=document.querySelector('.sheet');return !s||s.hidden?'':s.innerText.replace(/\\s+/g,' ')}"
async def ferme(g):await g.keyboard.press('Escape');await g.wait_for_timeout(500)
async def ouverture(g):
    n=await g.evaluate("document.querySelectorAll('.chip').length");veut(n>8,f'{n} filtres affichés seulement')
    await g.wait_for_function("__carte.map.queryRenderedFeatures().length>150",timeout=45000);return f'{n} filtres'
async def lieux(g):
    await g.wait_for_function("__carte.pois.size>300",timeout=45000);await g.wait_for_function("__carte.map.queryRenderedFeatures({layers:['poiN','dotN']}).length>15",timeout=30000);return f"{await g.evaluate('__carte.pois.size')} lieux"
async def cherche(g,q,attendu):
    await g.fill('#q',q);await g.wait_for_timeout(3000);await g.press('#q','Enter')
    try:await g.wait_for_function("a=>{const s=document.querySelector('.sheet');return!s.hidden&&new RegExp(a,'i').test(s.innerText)&&!/en cours/.test(s.innerText)}",arg=attendu,timeout=35000)
    except Exception:raise Rate(f'« {q} » ne donne rien : {(await g.evaluate(T))[:90] or "aucune fiche"}')
    r=(await g.evaluate(T))[:70];await ferme(g);return r
async def recherche(g):return await cherche(g,'boulangerie',r'\d+ résultat')
async def adresse(g):return await cherche(g,'place de la république montargis','montargis')
async def trajet(g):
    await g.evaluate("m=>{__carte.rt.mode='car';__carte.rt.from=m;__carte.routeVers([1.9040,47.9020],'Orléans')}",MTG)
    try:await g.wait_for_function("__carte.rt.R[0]?.co?.length>50",timeout=60000)
    except Exception:raise Rate('aucun itinéraire Montargis-Orléans')
    await g.wait_for_timeout(1500);t=await g.evaluate(T);l=await g.evaluate("()=>(document.querySelector('.choixr li')?.innerText||'').replace(/\\s+/g,' ')");veut(re.search(r'\d+ (min|h)',l),'durée absente : '+t[:90]);veut('ne répond pas' not in t,'le service habituel ne répond pas, trajet de secours utilisé');o=l[:80]
    # trajet à péage : le choix sans péage, le coût du carburant et la durée des quatre modes
    await g.evaluate("m=>{__carte.rt.from=m;__carte.routeVers([2.6960,48.2676],'Nemours')}",MTG)
    try:await g.wait_for_function("__carte.rt.compl&&['car','bus','foot','bike'].every(k=>document.getElementById('du_'+k)?.textContent)&&/de carburant/.test(document.querySelector('.sheet').innerText)",timeout=60000)
    except Exception:raise Rate('choix du trajet incomplet : '+(await g.evaluate(T))[:160])
    t=await g.evaluate(T);await ferme(g);veut('Le plus économe' in t and 'sans péage' in t,'trajet sans péage absent vers Nemours : '+t[:160]);return o

async def transports(g):
    await g.evaluate("()=>{const p=[...__carte.pois.values()].filter(p=>p.g==='transit'&&p.n&&/bus/i.test(p.label))[0];if(p)__carte.showPoi(p)}")
    try:await g.wait_for_function("/Prochains départs|Départs du/.test(document.querySelector('.sheet').innerText)",timeout=40000)
    except Exception:raise Rate('horaires de bus : '+(await g.evaluate(T))[-120:])
    t=await g.evaluate(T);await ferme(g);return t[:50]
async def village(g):
    await g.evaluate("()=>{__carte.rt.mode='bus';__carte.rt.from=[2.5146,47.8893];__carte.routeVers([2.3522,48.8566],'Paris')}")
    try:await g.wait_for_function("document.querySelectorAll('.sheet .traj').length>0",timeout=60000)
    except Exception:raise Rate('aucun trajet Lorris-Paris : '+(await g.evaluate(T))[-160:])
    n=await g.evaluate("document.querySelectorAll('.sheet .traj').length");await ferme(g);await g.evaluate("()=>{__carte.rt.mode='car'}");return f'{n} trajets Lorris-Paris'
async def photo(g):
    veut(json.loads(lis('https://explore.panoramax.fr/api/search?limit=1&bbox=2.7300,47.9960,2.7360,48.0000'))['features'],'aucune photo Panoramax trouvée à Montargis');A=[]
    async def dlg(d):A.append(d.message[:80]);await d.dismiss()
    f=lambda d:asyncio.ensure_future(dlg(d));g.on('dialog',f)
    try:
        for i in await g.evaluate("()=>{const c=__carte.map.getCenter();return[...__carte.pois.values()].filter(p=>p.n&&/commerce|resto/.test(p.g)).map(p=>[Math.hypot(p.ll[0]-c.lng,p.ll[1]-c.lat),p.id]).sort((a,b)=>a[0]-b[0]).slice(0,5).map(x=>x[1])}"):
            await g.evaluate("i=>__carte.showPoi(__carte.pois.get(i))",i)
            try:await g.wait_for_selector('.ph',timeout=15000)
            except Exception:continue
            async with g.expect_response(lambda r:r.url.endswith('/sd.jpg') and r.request.frame!=g.main_frame,timeout=30000) as r:await g.click('.ph')
            q=await r.value;await g.wait_for_timeout(5000);await g.click('#sX');await ferme(g);veut(q.ok,f'la visionneuse reçoit une erreur {q.status}');veut(not A,'message de la visionneuse : '+(A or [''])[0]);return 'aperçu et visionneuse'
        raise Rate('aucun aperçu sur cinq commerces')
    except Rate:raise
    except Exception as e:raise Rate(f'la photo ne s\'ouvre pas ({type(e).__name__})')
    finally:g.remove_listener('dialog',f)
async def prix(g,f,nom):
    # les accolades comptent : sans elles, Playwright recopie tout l'objet carte (deux minutes chez GitHub)
    await g.evaluate("k=>{for(const b of document.querySelectorAll('.chip[data-g]'))if((b.getAttribute('aria-pressed')==='true')!==(b.dataset.g===k))b.click()}",f);await g.evaluate("m=>{__carte.map.jumpTo({center:m,zoom:12.6})}",MTG)
    # les étiquettes doivent être du bon type : juste après le changement de filtre, les anciennes sont encore dessinées
    lus="__carte.map.queryRenderedFeatures({layers:['prix']}).map(f=>f.properties.pr||'').filter(x=>/^\\d,\\d+\\s€/.test(x)&&/kWh/.test(x)===%s)"%('true' if f=='charge' else 'false')
    try:await g.wait_for_function(lus+'.length>1',timeout=40000)
    except Exception:raise Rate(f'aucun prix de {nom} affiché autour de Montargis')
    return await g.evaluate(lus+".slice(0,3).join(', ')")
async def carburant(g):return await prix(g,'fuel','carburant')
async def recharge(g):return await prix(g,'charge','recharge')
async def favoris(g):
    # un favori enregistré doit être écrit dans le téléphone tout de suite, sinon il est perdu à la fermeture
    L="JSON.parse(localStorage.getItem('carte.fav')||'[]').length";n=await g.evaluate(L);await g.evaluate("()=>__carte.showPoi([...__carte.pois.values()].find(p=>p.n))");await g.click('#sheet [aria-pressed]');await g.wait_for_timeout(400)
    veut(await g.evaluate(L)==n+1,'un favori enregistré n\'est pas gardé');await g.click('#sheet [aria-pressed]');await g.wait_for_timeout(400);veut(await g.evaluate(L)==n,'un favori retiré reste enregistré');await ferme(g);return 'enregistré puis retiré'
async def erreurs(g):
    veut(not g.pepins,'erreur dans la page : '+' ; '.join(g.pepins[:3]));return 'aucune'
SANS=[('Copies de la nuit',copies),('Certificat du site',certificat)]
PAGE=[('Ouverture de la carte',ouverture),('Lieux sur la carte',lieux),('Recherche d\'un commerce',recherche),('Recherche d\'une adresse',adresse),('Itinéraire en voiture',trajet),('Horaires de bus',transports),('Bus et train depuis un village',village),('Photos de rue Panoramax',photo),('Prix du carburant',carburant),('Prix de la recharge',recharge),('Favoris enregistrés',favoris),('Erreurs de la page',erreurs)]

async def tour(site,noms=None):
    R=[]
    async def fait(n,f,a):
        t=time.time()
        try:R.append({'n':n,'ok':True,'d':str(await asyncio.wait_for(f(a),150)),'s':round(time.time()-t,1)})
        except Rate as e:R.append({'n':n,'ok':False,'d':str(e)[:240],'s':round(time.time()-t,1)})
        except Exception as e:R.append({'n':n,'ok':False,'d':f'{type(e).__name__} : {str(e).splitlines()[0][:160] if str(e) else "délai dépassé"}','s':round(time.time()-t,1)})
        print('  ','ok  ' if R[-1]['ok'] else 'RATÉ',n,'|',R[-1]['d'],f"({R[-1]['s']} s)",flush=True)
    for n,f in SANS:
        if not noms or n in noms:await fait(n,f,None)
    if noms and not any(n in noms for n,_ in PAGE):return R
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist'])
        c=await b.new_context(viewport={'width':390,'height':844},locale='fr-FR',timezone_id='Europe/Paris',is_mobile=True,has_touch=True,service_workers='block')
        await c.add_init_script("""try{localStorage['carte.modes']??='1';localStorage['carte.on']??='["commerce","resto","sante","service","transit"]'}catch{}""")
        for m in filter(None,os.environ.get('COUPE','').split()):await c.route(re.compile(m),lambda r:r.abort())  # essai : COUPE='economie.gouv' simule une source en panne
        g=await c.new_page();g.pepins=[];hote=site.split('/')[2]
        # seulement les erreurs de La Carte, pas celles de la visionneuse intégrée
        g.on('pageerror',lambda e:hote in (e.stack or '') and g.pepins.append(e.message[:120]))
        try:
            await g.goto(site+f'#16/{MTG[1]}/{MTG[0]}',timeout=60000);await g.wait_for_function('window.__carte',timeout=60000)
        except Exception as e:
            R.append({'n':'Ouverture de la carte','ok':False,'d':f"l'appli ne s'ouvre pas ({type(e).__name__})",'s':60});print('   RATÉ ouverture',e,flush=True);await b.close();return R
        for n,f in PAGE:
            if not noms or n in noms or n in('Ouverture de la carte','Lieux sur la carte'):await fait(n,f,g)
        await b.close()
    return R
def principal(sortie,site=SITE):
    print('premier passage',flush=True);R=asyncio.run(tour(site));K=[r['n'] for r in R if not r['ok']]
    if K:
        print('échecs, nouvel essai dans 10 minutes :',K,flush=True);time.sleep(int(os.environ.get('ATTENTE','600')));N={r['n']:r for r in asyncio.run(tour(site,K))};R=[N.get(r['n'],r) if not r['ok'] else r for r in R]
    json.dump({'le':dt.datetime.now(dt.timezone.utc).isoformat()[:16],'r':R},open(sortie,'w'),ensure_ascii=False,indent=1);print('bilan :',sum(r['ok'] for r in R),'sur',len(R))
if __name__=='__main__':principal(*sys.argv[1:])
