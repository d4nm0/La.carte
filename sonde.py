import asyncio,time,json,hashlib,urllib.request
from playwright.async_api import async_playwright as P
U='https://www.danmonceau.fr/La.carte/'
h=hashlib.sha256(open('index.html','rb').read()).hexdigest()
for _ in range(30):
    if hashlib.sha256(urllib.request.urlopen(U+'?'+str(time.time())).read()).hexdigest()==h:break
    time.sleep(10)
else:print('site pas à jour')
VE={'on':True,'soc':80,'min':15,'vmax':130,'v':{'n':'Renault 5 E-Tech','kwh':52,'c':16.3,'ac':11,'dc':100,'pr':'c','cu':[[0,80],[8,100],[35,100],[60,68],[80,40],[90,20],[100,8]]}}
async def main():
  async with P() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']);c=await b.new_context(viewport={'width':390,'height':780},locale='fr-FR',timezone_id='Europe/Paris',geolocation={'longitude':2.7327,'latitude':47.9977},permissions=['geolocation']);pg=await c.new_page();w=pg.wait_for_timeout
    pg.on('pageerror',lambda e:print('ERR',e));pg.on('console',lambda m:m.type in('error','warning') and 'GL' not in m.text and print(' log',m.text[:200]))
    await pg.goto(U+'#14.6/47.9977/2.7327');await pg.evaluate("v=>{localStorage.setItem('carte.ve',JSON.stringify(v));localStorage.setItem('carte.mode','\"car\"')}",VE);await pg.reload();await pg.wait_for_function('window.__carte',timeout=90000);await w(4000)
    for n,z in(('Marseille',[5.3698,43.2965]),('Rennes',[-1.6778,48.1173])):
      t=time.time();await pg.evaluate("([z,n])=>__carte.routeVers(z,n)",[z,n]);await w(400)
      await pg.wait_for_function("()=>/Démarrer le guidage|Aucun trajet trouvé|ne répond pas/.test(document.querySelector('.sheet').innerText)",timeout=120000)
      print(n,round(time.time()-t,1),'s');s=await pg.inner_text('.sheet');print(s[:1900]);print(s[s.find('Estimation'):][:120]);await w(2500);await pg.screenshot(path=n+'.jpg',type='jpeg');await pg.wait_for_timeout(1500)
    await pg.click('.sheet header button');await pg.evaluate("__carte.map.jumpTo({center:[2.7327,47.9977],zoom:13.5})");await w(500);await pg.evaluate("()=>[...document.querySelectorAll('.chip')].find(x=>/echarge|orne/.test(x.textContent))?.click()");await w(7000)
    L=await pg.evaluate("[...__carte.pois.values()].filter(p=>p.ir&&p.ir.ids.length).sort((a,b)=>b.ir.nb-a.ir.nb).slice(0,5).map(p=>p.id)");print('stations',L)
    for i in L:
      await pg.evaluate("i=>__carte.showPoi(__carte.pois.get(i))",i);await w(3500);print(' | '.join((await pg.inner_text('.sheet')).split('\n'))[:330])
    await pg.screenshot(path='borne.jpg',type='jpeg');await b.close()
asyncio.run(main())
