/* Écrans montrés sur l'App Store, dans la langue du téléphone. Chaque scène met la vraie appli dans un état, puis pose window.__pret. */
(async () => {
  const scene = '__SCENE__', w = t => new Promise(f => setTimeout(f, t)), $ = s => document.querySelector(s);
  const quand = async (f, t = 120000) => { const fin = Date.now() + t; while (Date.now() < fin) { const r = f(); if (r) return r; await w(250); } throw Error('attente : ' + f); };
  const bouton = re => [...document.querySelectorAll('#sheet button,#sheet a')].find(b => b.offsetParent && re.test(b.textContent.trim()));
  const vue = (c, z) => __carte.map.jumpTo({ center: c, zoom: z, bearing: 0, pitch: 0 });
  await quand(() => window.__carte); localStorage.setItem('carte.vu', '1'); await w(4000); $('#bv')?.remove();
  const S = {
    async commerces() { vue([1.9055, 47.9013], 16.8); },
    async fiche() {
      vue([1.9102, 47.9022], 16.3); await w(6000);
      __carte.showPoi(await quand(() => [...__carte.pois.values()].find(p => /^Musée des Beaux-Arts/i.test(p.n || '')))); await w(6000); },
    async carburant() {
      vue([1.915, 47.895], 12.4); await w(2500); CarteAppli.onmessage({ data: JSON.stringify({ k: 'lien', u: location.origin + '/?envie=carburant' }) });
      await quand(() => /€/.test($('#sheet .rows')?.textContent || '')); await w(4000); },
    async transports() {
      /* la voiture du trajet électrique, montré au lancement suivant */
      localStorage.setItem('carte.ve', JSON.stringify({ on: true, soc: 80, min: 15, vmax: 130, v: { n: 'Renault 5 E-Tech 52kWh 150hp', kwh: 52, c: 14.9, ac: 11, dc: 100, pr: 'c', cu: [[0, 80], [8, 100], [35, 100], [60, 68], [80, 40], [90, 20], [100, 8]] } }));
      __carte.routeVers([2.3522, 48.8566], 'Paris'); (await quand(() => bouton(/^(Transports|Transit)/))).click(); await quand(() => /→/.test($('#sheet').textContent)); await w(6000); },
    async electrique() {
      /* le mode de déplacement est retenu d'un trajet à l'autre : revenir à la voiture, pour le guidage aussi */
      __carte.routeVers([4.8357, 45.764], 'Lyon'); (await quand(() => bouton(/^(Voiture|Car)(?! [ée])/))).click();
      await quand(() => /\d (recharge|charging stop)/.test($('#sheet').textContent), 200000); await w(3000); localStorage.removeItem('carte.ve'); },
  };
  if (S[scene]) await S[scene]();
  $('#q').blur(); await w(9000); window.__pret = scene;
})().catch(e => { window.__pret = 'ECHEC ' + e.message; });
