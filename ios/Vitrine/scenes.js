/* Écrans montrés sur l'App Store. Chaque scène met la vraie appli dans un état, puis pose window.__pret. */
(async () => {
  const scene = '__SCENE__', w = t => new Promise(f => setTimeout(f, t)), $ = s => document.querySelector(s);
  const quand = async (f, t = 45000) => { const fin = Date.now() + t; while (Date.now() < fin) { const r = f(); if (r) return r; await w(250); } throw Error('attente : ' + f); };
  const bouton = t => [...document.querySelectorAll('button,a,[role=tab]')].find(b => b.offsetParent && b.textContent.trim().startsWith(t));
  const tape = (s, v) => { const e = $(s); e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); };
  const vue = (c, z) => __carte.map.jumpTo({ center: c, zoom: z, bearing: 0, pitch: 0 });
  await quand(() => window.__carte); await w(4000);
  const S = {
    async commerces() { vue([1.9055, 47.9013], 16.4); },
    async fiche() {
      vue([1.9102, 47.9022], 16.3); await w(6000);
      const p = await quand(() => [...__carte.pois.values()].find(p => /^Musée des Beaux-Arts/i.test(p.n || p.nom || p.t?.name || p.tags?.name || '')));
      tape('#q', 'musée des beaux-arts'); await w(3000); const L = [...document.querySelectorAll('#sug li button')]; window.__vus = L.map(b => b.textContent);
      (L.find(b => /^Musée des Beaux-Arts.*(Orléans|Musée|m$)/i.test(b.textContent)) || L[0]).click(); $('#q').blur(); },
    async carburant() { vue([1.915, 47.895], 12.4); await w(2500); (await quand(() => bouton('Liste'))).click(); (await quand(() => bouton('Prix du carburant'))).click(); await w(9000); bouton('Lieux').click(); await w(800); bouton('Prix du carburant').click(); },
    async electrique() {
      __carte.routeVers([4.8357, 45.764], 'Lyon'); (await quand(() => $('#veO'))).click(); await w(2500);
      tape('#veQ', 'renault 5'); (await quand(() => [...document.querySelectorAll('#veL button')].find(b => b.textContent.includes('52kWh')))).click(); await w(800);
      (await quand(() => bouton('Utiliser cette voiture'))).click(); await quand(() => /\d recharge/.test($('.sheet').textContent), 60000); },
    async transports() { __carte.routeVers([2.3522, 48.8566], 'Paris'); await quand(() => bouton('Démarrer le guidage')); [...document.querySelectorAll('.sheet button')].find(b => b.textContent.trim() === 'Transports').click(); await w(12000); },
  };
  if (S[scene]) await S[scene]();
  await w(9000); window.__pret = scene;
})().catch(e => { window.__pret = 'ECHEC ' + e.message; });
