/* Ce que l'appli prête à la page : messages, position et boussole. Injecté avant la page, sur notre site seulement. */
(() => {
  if (location.origin !== 'https://carte.tousco.org') return;
  const vers = o => webkit.messageHandlers.carte.postMessage(typeof o === 'string' ? o : JSON.stringify(o));
  window.CarteAppli = { postMessage: vers, onmessage: null };
  window.__natif = t => { window.CarteAppli.onmessage?.({ data: t }); return window.__etatNav?.() ?? null; };

  const veille = new Map(); let n = 0, actif = false, derniere = null;
  const regle = () => { const v = veille.size > 0; if (v !== actif) { actif = v; vers({ a: 'geo', on: v }); } };
  const ote = i => { const w = veille.get(i); if (!w) return; clearTimeout(w.m); veille.delete(i); regle(); };
  const pose = (ok, ko, o = {}, une) => {
    const i = ++n, w = { ok, ko, une };
    if (o.timeout < 1e8) w.m = setTimeout(() => { if (veille.has(i)) { w.ko?.({ code: 3, message: 'délai', PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 }); if (une) ote(i); } }, o.timeout);
    veille.set(i, w); regle();
    if (derniere && Date.now() - derniere.timestamp < Math.max(o.maximumAge || 0, 3000)) setTimeout(() => donne(i, derniere));
    return i;
  };
  const donne = (i, p) => { const w = veille.get(i); if (!w) return; clearTimeout(w.m); if (w.une) ote(i); w.ok(p); };
  window.__geo = g => {
    if (g.e) { for (const [i, w] of [...veille]) { clearTimeout(w.m); if (w.une) ote(i); w.ko?.({ code: g.e, message: '', PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 }); } return; }
    derniere = { timestamp: g.t, coords: { latitude: g.lat, longitude: g.lon, accuracy: g.pr, speed: g.vit ?? null, heading: g.cap ?? null, altitude: null, altitudeAccuracy: null } };
    for (const i of [...veille.keys()]) donne(i, derniere);
  };
  window.__cap = c => dispatchEvent(Object.assign(new Event('deviceorientationabsolute'), { alpha: (720 - c + (screen.orientation?.angle || 0)) % 360, beta: 0, gamma: 0, absolute: true }));
  const G = { watchPosition: (a, b, o) => pose(a, b, o, false), getCurrentPosition: (a, b, o) => { pose(a, b, o, true); }, clearWatch: ote };
  Object.defineProperty(navigator, 'geolocation', { value: G, configurable: true });
  const q = navigator.permissions?.query?.bind(navigator.permissions);
  if (q) navigator.permissions.query = d => d?.name === 'geolocation' ? Promise.resolve({ state: 'prompt', addEventListener() {}, removeEventListener() {} }) : q(d);
})();
