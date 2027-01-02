// Fonctionnement hors réseau : garde l'application et les tuiles déjà vues, sans rien télécharger d'avance.
const APP='carte-app-75',TUILES='carte-tuiles-1',MAX=5000,VIE=14*864e5,PANO=36e5; // traces Panoramax : une heure, comme le demande leur serveur
const vie=u=>/api\.panoramax\.xyz\/api\/map/.test(u)?PANO:VIE;
const LIBS=['https://cdn.jsdelivr.net/npm/maplibre-gl@5.24.1/dist/maplibre-gl.css','https://cdn.jsdelivr.net/npm/maplibre-gl@5.24.1/dist/maplibre-gl.js','https://cdn.jsdelivr.net/npm/opening_hours@3.16.0/build/opening_hours.js'];
const LOCAL=['./','manifest.webmanifest','icone-192.png','icone-512.png','icone-180.png','logo.svg','qr.js'];
// dictionnaire anglais : gardé seulement chez ceux qui s'en servent
const EN='en.js?v='+APP.slice(10);
async function anglais(r){const c=await caches.open(APP),m=await c.match(r);if(m)return m;try{const x=await fetch(r);if(x.ok)await c.put(r,x.clone());return x}catch(e){const a=await c.match(r,{ignoreSearch:true});if(a)return a;throw e}}
self.addEventListener('install',e=>e.waitUntil((async()=>{const c=await caches.open(APP);await Promise.all([...LOCAL,...LIBS].map(u=>c.add(new Request(u,{cache:'no-cache',mode:'cors'})).catch(()=>{})));if(!/^fr\b/i.test(self.navigator.language||'fr')||await caches.match(EN,{ignoreSearch:true}))await c.add(EN).catch(()=>{});await self.skipWaiting()})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('carte-')&&k!==APP&&k!==TUILES&&!/^carte-(zone|essai)-/.test(k)){if(k.startsWith('carte-app-')){const a=await caches.open(k),b=await caches.open(APP);for(const r of await a.keys())if(DESCR.test(r.url)&&!await b.match(r))await b.put(r,await a.match(r))}await caches.delete(k)}await self.clients.claim()})()));
const FONDS=/^https:\/\/(tiles\.openfreemap\.org|api\.panoramax\.xyz\/api\/map|data\.geopf\.fr\/(wmts|wfs)|tile\.waymarkedtrails\.org|[abc]\.tile-cyclosm\.openstreetmap\.fr|raw\.githubusercontent\.com\/d4nm0\/La\.carte\/(donnees|canada|bornes|complements|recents\/donnees|recents\/canada)\/(\d+\/|velos|s\/|zones|rapides))/;
const DESCR=/openfreemap\.org\/(styles\/|planet$)|La\.carte\/(donnees\/index|recents\/index|canada\/index|bornes\/index|complements\/index|enseignes\/index|trafic\/(trafic|stations))\.json/;
// l'adresse des tuiles change à chaque version : on la retire pour les retrouver hors réseau
const cle=u=>u.replace(/(openfreemap\.org\/planet\/)[^/]+\/(\d+\/)/,'$1$2').replace(/(\/La\.carte\/[^?]+)\?v=.*/,'$1').replace(/(panoramax\.xyz\/api\/map\/[^?]+)\?t=.*/,'$1');
// copies quotidiennes des lieux et des bornes : la version demandée d'abord, l'ancienne si le réseau manque
const version=u=>/\/La\.carte\/[^?]+\?v=(.+)/.exec(u)?.[1]||'';
const delai=(p,ms)=>Promise.race([p,new Promise((_,j)=>setTimeout(j,ms,Error('delai')))]);
// zones téléchargées par l'utilisateur, jamais effacées par le ménage
async function zone(k){for(const n of await caches.keys())if(n.startsWith('carte-zone-')){const m=await(await caches.open(n)).match(k);if(m)return m}}
async function reseauDabord(req,k,ms){const c=await caches.open(APP),net=fetch(req).then(r=>{if(r.ok)c.put(k,r.clone());return r});net.catch(()=>{});const m=await c.match(k)||await zone(k);if(!m)return net;try{const r=await delai(net,ms);return r.ok?r:m}catch{return m}}
// ouverture rapide : la copie de moins de max est servie tout de suite et refaite en arrière-plan ; plus vieille, le réseau d'abord
async function vif(e,k,max,suite){const c=await caches.open(APP),m=await c.match(k),net=async()=>{const r=await fetch(e.request.mode==='navigate'?new Request(e.request.url.split('#')[0],{cache:'no-cache'}):e.request);if(!r.ok)return r;const h=new Headers(r.headers);h.set('x-t',String(Date.now()));h.delete('content-encoding');h.delete('content-length');const t=await r.clone().text();await c.put(k,new Response(t,{headers:h}));if(suite&&m&&await vieux!==t)await suite(e);return r};
 const vieux=suite&&m?m.clone().text():null;if(m&&Date.now()-(+m.headers.get('x-t')||0)<max){e.waitUntil(net().catch(()=>{}));return m}
 const p=net();p.catch(()=>{});if(!m)return p;try{const r=await delai(p,4000);return r.ok?r:m}catch{return m}}
const previens=async e=>{for(let i=0;i<20;i++){const c=e.resultingClientId&&await self.clients.get(e.resultingClientId);if(c)return c.postMessage({k:'neuf'});await new Promise(r=>setTimeout(r,500))}};
let n=0;
async function tuile(req){const c=await caches.open(TUILES),k=cle(req.url),m=await c.match(k)||await zone(k),v=version(req.url);if(m&&(v?m.headers.get('x-v')===v:Date.now()-(+m.headers.get('x-t')||0)<vie(req.url)))return m;
 const lit=async()=>{const r=await fetch(req);if(r.status===200){const b=await r.clone().blob();const h=new Headers({'content-type':r.headers.get('content-type')||'application/octet-stream','x-t':String(Date.now()),'x-v':v});c.put(k,new Response(b,{headers:h})).catch(()=>{});if(++n%200===0)menage(c)}return r};
 if(!m)return lit();const net=lit();net.catch(()=>{});try{const r=await delai(net,5000);return r.ok?r:m}catch{return m}}
// données des champignons : leur nom change avec leur contenu, une copie suffit pour toujours
async function champi(r){const c=await caches.open('champignons-1'),m=await c.match(r.url);if(m)return m;const x=await fetch(r);if(x.ok){const b=x.clone(),t=r.url.replace(/-\w+\.json$/,'-');for(const k of await c.keys())if(k.url.startsWith(t))await c.delete(k);await c.put(r.url,b)}return x}
async function menage(c){const K=await c.keys();for(const k of K.slice(0,Math.max(0,K.length-MAX)))await c.delete(k)}
self.addEventListener('fetch',e=>{const r=e.request,u=r.url;if(r.method!=='GET'||u.endsWith('/demenage-appli')||/\/(La-Carte\.apk|application\.json|\w+\.html)([?#]|$)/.test(u.replace(/index\.html/,'')))return;
 if(r.mode==='navigate'&&u.startsWith(self.registration.scope))return e.respondWith(vif(e,'./',7*864e5,previens));
 if(/openfreemap\.org\/(styles\/|planet$)/.test(u))return e.respondWith(vif(e,u,864e5));
 if(u.startsWith(self.registration.scope+'en.js'))return e.respondWith(anglais(r));
 if(u.startsWith(self.registration.scope+'champignons/'))return e.respondWith(champi(r));
 if(u.startsWith(self.registration.scope))return e.respondWith(reseauDabord(r,u.split('?')[0],4000));
 if(LIBS.includes(u))return e.respondWith(caches.match(u).then(m=>m||fetch(r)));
 if(DESCR.test(u))return e.respondWith(reseauDabord(r,u,4000));
 if(FONDS.test(u)&&r.cache!=='reload')return e.respondWith(tuile(r))});
