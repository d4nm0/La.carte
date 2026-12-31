"""Limites de vitesse probables des routes où OpenStreetMap n'en a pas.
Apprises sur les routes dont la limite est connue : type de route, zone habitée, panneaux relevés par le ministère de l'Intérieur
(Licence Ouverte), entrées de ville, routes voisines. N'est gardé que ce qui est assez sûr ; la fiabilité est mesurée à chaque calcul.
usage : limites.py routes.osm.pbf panneaux/ sortie/   (routes.osm.pbf : routes, landuse, place et traffic_sign)"""
import collections, csv, glob, gzip, json, math, os, pickle, re, sys, time, zlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.spatial import cKDTree
from shapely import from_wkb, points
from shapely.geometry import LineString
from shapely.strtree import STRtree
CL = {'motorway': 0, 'trunk': 1, 'primary': 2, 'secondary': 3, 'tertiary': 4, 'unclassified': 5, 'residential': 6, 'living_street': 7, 'road': 5}
C = np.array([20, 30, 50, 70, 80, 90, 110, 130]); PAS = .5; MARGE = .03; TMP = os.environ.get('TMP_LIMITES', '/tmp/limites'); T0 = time.time()
rd = lambda v, k=0: round(float(v), k)
dit = lambda *a: print(f'{time.time() - T0:5.0f} s', *a, flush=True)
NUM = re.compile(r'^(\d+)$')
RUE = re.compile(r"^(rue|avenue|av\.|boulevard|place|impasse|allée|allee|square|cours|quai|passage|ruelle|venelle|clos|résidence|lotissement|faubourg|mail|esplanade|sente|villa|cité|rond-point|straed|straedig|bali|plasenn)\b", re.I)
CHE = re.compile(r"^(route|chemin|voie|vc|cr|hent|lieu-dit|lieu dit|hameau|le |la |les |l')", re.I)
GARDE = {'highway', 'oneway', 'junction', 'lanes', 'lit', 'sidewalk', 'sidewalk:both', 'sidewalk:left', 'sidewalk:right', 'surface', 'name', 'ref', 'traffic_calming', 'bridge', 'tunnel', 'cycleway', 'cycleway:both', 'cycleway:right', 'cycleway:left',
         'maxspeed', 'maxspeed:forward', 'maxspeed:backward', 'maxspeed:lanes', 'maxspeed:conditional', 'maxspeed:both_ways', 'zone:maxspeed', 'maxspeed:type', 'source:maxspeed', 'motorroad'}
def vitesse(t):
    v = t.get('maxspeed', '')
    if NUM.match(v): return int(v)
    a, b = t.get('maxspeed:forward', ''), t.get('maxspeed:backward', '')
    if NUM.match(a) and NUM.match(b): return max(int(a), int(b))
    z = (t.get('zone:maxspeed') or t.get('maxspeed:type') or v or t.get('source:maxspeed') or '').lower(); m = re.match(r'^(?:fr:)?(?:zone)?:?([2-9]0|1[13]0)$', z)
    return int(m[1]) if m else {'fr:urban': 50, 'fr:zone30': 30, 'fr:living_street': 20, 'fr:motorway': 130}.get(z, 0)
muette = lambda t: not any(k.startswith('maxspeed') for k in t)          # aucune limite du tout : c'est là qu'on en propose une
NOMS = ['cl', 'lien', 'sens', 'rond', 'voies', 'eclaire', 'trottoir', 'revetu', 'nom', 'rue', 'chemin', 'D', 'N', 'C', 'long', 'ville', 'ville0', 'ville1', 'dville', 'zi', 'dbourg', 'dhameau', 'dens150', 'dens400', 'croix', 'sinuo', 'ralent',
        'eb', 'ebosm', 'b14', 'b14v', 'osmv', 'dosmv', 'v1max', 'v1min', 'v1n', 'vref', 'vrefn', 'v30', 'v50', 'v80', 'v90', 'vn', 'vcl', 'vcln', 'p90', 'pont', 'cycl', 'expres', 'taille']
K = {k: i for i, k in enumerate(NOMS)}

def lit(pbf, dossier):
    """un seul passage : chaque objet est rangé dans la ou les cases d'un demi-degré qui le touchent"""
    import osmium
    os.makedirs(TMP, exist_ok=True); F = {}; n = 0; wkb = osmium.geom.WKBFactory(); tampon = collections.defaultdict(list)
    def range_(genre, x0, y0, x1, y1, o):
        for i in range(math.floor((x0 - MARGE) / PAS), math.floor((x1 + MARGE) / PAS) + 1):
            for j in range(math.floor((y0 - MARGE) / PAS), math.floor((y1 + MARGE) / PAS) + 1):
                k = (i, j); tampon[k].append((genre, o))
                if len(tampon[k]) > 4000: vide(k)
    def vide(k):
        with open(f'{TMP}/{k[0]}_{k[1]}.pkl', 'ab') as f: pickle.dump(tampon.pop(k), f, 5)
    for o in osmium.FileProcessor(pbf).with_locations().with_areas(osmium.filter.KeyFilter('landuse')):
        if o.is_node():
            if not o.tags: continue
            t = o.tags; x, y = o.lon, o.lat
            if t.get('place') in ('town', 'city', 'village', 'hamlet'): range_('p', x, y, x, y, (x, y, t['place'], int(t['population']) if t.get('population', '').isdigit() else 0))
            s = t.get('traffic_sign', '')
            if 'city_limit' in s or 'EB10' in s or 'EB20' in s: range_('eo', x, y, x, y, (x, y))
            elif s and NUM.match(t.get('maxspeed', '')): range_('vo', x, y, x, y, (x, y, int(t['maxspeed'])))
        elif o.is_way():
            h = o.tags.get('highway', '')
            if h.removesuffix('_link') not in CL or o.tags.get('area') == 'yes' or (o.tags.get('motor_vehicle') or o.tags.get('vehicle') or o.tags.get('access')) in ('no', 'private', 'agricultural', 'forestry'): continue
            g = np.array([(m.lon, m.lat) for m in o.nodes if m.location.valid()], np.float64)
            if len(g) < 2: continue
            n += 1; range_('w', *g.min(0), *g.max(0), (o.id, {k.k: k.v for k in o.tags if k.k in GARDE}, g))
        elif o.is_area():
            l = o.tags.get('landuse')
            if l not in ('residential', 'commercial', 'retail', 'industrial'): continue
            try: b = wkb.create_multipolygon(o); q = from_wkb(b)
            except Exception: continue
            range_('z' if l == 'residential' else 'zi', *q.bounds, b)
    for f in glob.glob(dossier + '/**/*.csv', recursive=True):
        for r in csv.DictReader(open(f, encoding='utf-8-sig', errors='replace')):
            y, x = map(float, r['coords'].split(',')); L = re.findall(r'"([A-Za-z0-9]+)"=>(?:"([^"]*)"|NULL)', r['code'])
            if any(k in ('EB10', 'EB20') for k, v in L): range_('e', x, y, x, y, (x, y))
            for k, v in L:
                if k == 'B14' and v.isdigit(): range_('b', x, y, x, y, (x, y, int(v)))
    for k in list(tampon): vide(k)
    dit(n, 'routes rangées'); return n

def traits(W, Z, ZI, PL, EB, EBO, B14, OSMV):
    n = len(W); L = [LineString(w[2]) for w in W]; lon = np.array([l.length for l in L]); mid = np.array([l.interpolate(.5, normalized=True).coords[0] for l in L]); T = [w[1] for w in W]
    V = np.array([vitesse(t) for t in T]); cl = np.array([CL[t['highway'].removesuffix('_link')] for t in T]); X = np.full((n, len(NOMS)), np.nan, np.float32); S = lambda k, v: X.__setitem__((slice(None), K[k]), v)
    S('cl', cl); S('lien', [t['highway'].endswith('_link') for t in T]); S('sens', [t.get('oneway') == 'yes' or t.get('junction') == 'roundabout' for t in T]); S('rond', [t.get('junction') in ('roundabout', 'circular') for t in T])
    S('voies', [float(t['lanes']) if t.get('lanes', '').isdigit() else np.nan for t in T]); S('eclaire', [{'yes': 1, 'no': 0}.get(t.get('lit'), np.nan) for t in T]); S('expres', [t.get('motorroad') == 'yes' for t in T])
    S('trottoir', [1 if any(t.get(k) in ('both', 'right', 'left', 'yes', 'separate') for k in ('sidewalk', 'sidewalk:both', 'sidewalk:left', 'sidewalk:right')) else 0 if any(t.get(k) in ('no', 'none') for k in ('sidewalk', 'sidewalk:both')) else np.nan for t in T])
    S('revetu', [1 if t.get('surface') in ('asphalt', 'paved', 'concrete', 'sett', 'paving_stones') else 0 if t.get('surface') else np.nan for t in T]); S('nom', ['name' in t for t in T]); S('rue', [bool(RUE.match(t.get('name', ''))) for t in T]); S('chemin', [bool(CHE.match(t.get('name', ''))) for t in T])
    for c in 'DNC': S(c, [t.get('ref', '').strip().upper().startswith(c) for t in T])
    S('long', lon); S('pont', ['bridge' in t or 'tunnel' in t for t in T]); S('ralent', ['traffic_calming' in t for t in T]); S('cycl', [any(k.startswith('cycleway') and v not in ('no', 'none') for k, v in t.items()) for t in T]); S('sinuo', [l / max(1, math.dist(w[2][0], w[2][-1])) for l, w in zip(lon, W)])
    fr = np.array([[l.interpolate(q, normalized=True).coords[0] for q in (.02, .25, .5, .75, .98)] for l in L]).reshape(-1, 2); pt = points(fr); pm = points(mid)
    def dans(P):
        o = np.zeros(n * 5, bool)
        if len(P): o[STRtree(P).query(pt, predicate='within')[0]] = True
        return o.reshape(n, 5)
    d = dans(Z); S('ville', d.mean(1)); S('ville0', d[:, 0]); S('ville1', d[:, 4]); S('zi', dans(ZI).mean(1))
    dz = np.full(n, 3000, np.float32)
    if len(Z): i, dd = STRtree(Z).query_nearest(pm, max_distance=3000, return_distance=True, all_matches=False); dz[i[0]] = dd
    S('dville', dz)
    def proche(P, mx):
        o = np.full(n, mx, np.float32)
        if len(P): o = np.minimum(cKDTree(np.array([p[:2] for p in P])).query(mid)[0], mx)
        return o
    B = [p for p in PL if p[2] != 'hamlet']; S('dbourg', proche(B, 5000)); S('dhameau', proche([p for p in PL if p[2] == 'hamlet'], 2000)); S('ebosm', proche(EBO, 1500))
    if B: i = cKDTree(np.array([p[:2] for p in B])).query(mid)[1]; S('taille', [math.log10(1 + B[j][3]) if B[j][3] else np.nan for j in i])
    # sans aucun panneau du ministère à 8 km à la ronde, la zone n'est pas relevée : on ne sait pas
    e = proche(EB, 8000); S('eb', np.where(e >= 8000, np.nan, np.minimum(e, 1500)))
    al = np.concatenate([np.array([l.interpolate(s).coords[0] for s in np.arange(10, max(11, l.length), 25)]) for l in L]); A = cKDTree(al); S('dens150', A.query_ball_point(mid, 150, return_length=True)); S('dens400', A.query_ball_point(mid, 400, return_length=True))
    b = np.full(n, np.nan, np.float32); bv = np.zeros(n)
    if B14:
        i, j = STRtree(L).query_nearest(points(np.array([p[:2] for p in B14])), max_distance=16, all_matches=False); D = collections.defaultdict(list)
        for a, c in zip(i, j): D[c].append(B14[a][2])
        for c, vs in D.items(): b[c] = max(set(vs), key=vs.count); bv[c] = len(vs)
    S('b14', b); S('b14v', np.where(e >= 8000, np.nan, bv)); o = np.full(n, np.nan, np.float32); od = np.full(n, 2000, np.float32)
    if OSMV: q = cKDTree(np.array([p[:2] for p in OSMV])).query(mid, distance_upper_bound=2000); ok = np.isfinite(q[0]); o[ok] = np.array([p[2] for p in OSMV])[q[1][ok]]; od[ok] = q[0][ok]
    S('osmv', o); S('dosmv', od)
    cle = lambda p: (round(p[0]), round(p[1])); bouts = collections.defaultdict(list); som = collections.Counter()
    for i, w in enumerate(W):
        som.update(map(cle, w[2]))
        for p in (w[2][0], w[2][-1]): bouts[cle(p)].append(i)
    S('croix', [sum(som[cle(p)] > 1 for p in w[2]) / max(.05, l / 1000) for w, l in zip(W, lon)])
    grp = np.array([zlib.crc32(repr((t.get('name') or t.get('ref') or w[0], round(w[2][0][0] / 3000), round(w[2][0][1] / 3000))).encode()) for t, w in zip(T, W)])
    return X, V, cl, lon, mid, grp, [{j for p in (w[2][0], w[2][-1]) for j in bouts[cle(p)]} - {i} for i, w in enumerate(W)], [t.get('ref') or t.get('name') for t in T]

def voisins(X, V, cl, mid, grp, vois, ref, meme):
    """indices tirés des limites connues autour ; meme : la même rue compte aussi (sinon on fait comme si elle était inconnue)"""
    X = X.copy(); n = len(V); ok = V > 0; X[:, K['v1n']] = 0
    for i in range(n):
        q = [j for j in vois[i] if ok[j] and (meme or grp[j] != grp[i])]
        if q: v = V[q]; X[i, K['v1max']], X[i, K['v1min']], X[i, K['v1n']] = v.max(), v.min(), len(v)
        if meme and ref[i]:
            v = [V[j] for j in q if ref[j] == ref[i]]
            if v: X[i, K['vref']] = max(set(v), key=v.count); X[i, K['vrefn']] = len(v)
    k = np.flatnonzero(ok)
    if not len(k): return X
    I = cKDTree(mid[k]).query(mid, k=min(24, len(k)), distance_upper_bound=700)[1].reshape(n, -1); k_ = np.append(k, -1); J = k_[np.minimum(I, len(k))]
    bon = (J >= 0) & (J != np.arange(n)[:, None])
    if not meme: bon &= grp[J] != grp[:, None]
    v = np.where(bon, V[J], 0); m = bon.sum(1); X[:, K['vn']] = m; m = np.maximum(m, 1); f = m > 0; r = bon.any(1)
    for nom, z in (('v30', (v > 0) & (v <= 30)), ('v50', v == 50), ('v80', (v == 70) | (v == 80)), ('v90', v >= 90)): X[r, K[nom]] = (z.sum(1) / m)[r]
    q = bon & (cl[J] == cl[:, None]); X[r, K['vcln']] = q.sum(1)[r]
    cpt = np.stack([((v == c) & q).sum(1) for c in C], 1); a = q.any(1); X[a, K['vcl']] = C[cpt.argmax(1)][a]
    h = np.flatnonzero(ok & np.isin(V, (80, 90)) & (cl >= 2) & (X[:, K['sens']] == 0))
    if len(h) > 20: I = cKDTree(mid[h]).query(mid, k=min(40, len(h)))[1]; X[:, K['p90']] = (V[h][I] == 90).mean(1)
    return X

def tuile(f):
    O = collections.defaultdict(list)
    with open(f, 'rb') as h:
        while True:
            try: P = pickle.load(h)
            except EOFError: break
            for g, o in P: O[g].append(o)
    if not O['w']: return 0
    i, j = map(int, os.path.basename(f)[:-4].split('_')); x0, y0 = (i + .5) * PAS, (j + .5) * PAS; kx, ky = 111320 * math.cos(math.radians(y0)), 111200
    pr = lambda x, y, *r: ((x - x0) * kx, (y - y0) * ky, *r); from shapely import transform
    po = lambda L: [q for q in (transform(from_wkb(b), lambda a: (a - [x0, y0]) * [kx, ky]) for b in L) if q.is_valid]
    W = [(w[0], w[1], (w[2] - [x0, y0]) * [kx, ky]) for w in O['w']]; W = [w for w in W if np.abs(np.diff(w[2], axis=0)).sum() > .5]
    X, V, cl, lon, mid, grp, vois, ref = traits(W, po(O['z']), po(O['zi']), [pr(*p) for p in O['p']], [pr(*p) for p in O['e']], [pr(*p) for p in O['eo']], [pr(*p) for p in O['b']], [pr(*p) for p in O['vo']])
    Y = np.where(V > 0, C[np.abs(V[:, None] - C).argmin(1)], 0); A = voisins(X, Y, cl, mid, grp, vois, ref, False); B = voisins(X, Y, cl, mid, grp, vois, ref, True)
    ici = (np.abs(mid[:, 0]) <= PAS / 2 * kx) & (np.abs(mid[:, 1]) <= PAS / 2 * ky); mu = np.array([muette(w[1]) for w in W])
    q = ici & (Y > 0); m = ici & (Y == 0) & mu; ll = mid / [kx, ky] + [x0, y0]; bb = np.array([(*(w[2].min(0) / [kx, ky] + [x0, y0]), *(w[2].max(0) / [kx, ky] + [x0, y0])) for w in W])
    # part des routes voisines du même type déjà renseignées : là où tout l'est, les limites connues ne sont pas seulement les exceptions
    tot, con = collections.Counter(), collections.Counter(); cc = [(int(c), math.floor(x / 2000), math.floor(y / 2000)) for c, (x, y) in zip(cl, mid)]
    for k, l_, y in zip(cc, lon, Y): tot[k] += l_; con[k] += l_ * (y > 0)
    vo = lambda Q, k: sum(Q[k[0], k[1] + a, k[2] + b] for a in (-1, 0, 1) for b in (-1, 0, 1)); pl = np.array([vo(con, k) / vo(tot, k) for k in cc])
    np.savez(f[:-4] + '.npz', pl=pl[q], A=A[q], B=B[q], Y=Y[q], g=grp[q], l=lon[q], ll=ll[q], mB=B[m], mid=np.array([w[0] for w in W], np.int64)[m], ml=lon[m], mll=ll[m], mbb=bb[m]); os.remove(f); return int(ici.sum())

def vide(X):
    """la même route si aucune limite n'était connue autour : la plupart des routes à deviner sont dans ce cas"""
    X = X.copy(); X[:, [K[k] for k in ('v1max', 'v1min', 'vref', 'vrefn', 'v30', 'v50', 'v80', 'v90', 'vcl', 'vcln')]] = np.nan; X[:, K['v1n']] = 0; X[:, K['vn']] = 0; return X
groupe = lambda X: X[:, K['cl']].astype(int) * 10 + np.where(np.isfinite(X[:, K['vref']]), 5, np.digitize(X[:, K['vn']], [1, 6, 16]))      # type de route, et ce qu'on sait autour
seau = lambda X: groupe(X) * 10 + (X[:, K['ville']] > .5)
def risque(P): i = P.argmax(1); return i, P.max(1), np.cumsum(P, 1)[np.arange(len(P)), i] - P.max(1)
def seuils(P, X, y, l):
    """par groupe, le réglage qui affiche le plus de routes en restant juste à 95 %, et trop haut à moins de 3 %, là où le modèle n'est jamais allé ; sinon rien"""
    i, p, b = risque(P); g = groupe(X); v = C[i]; R = {}
    for k in np.unique(g):
        s = g == k; M = []
        for S in (.6, .65, .7, .75, .8, .85, .9, .95):
            for H_ in (.04, .08, .12):
                e = s & (p >= S) & (b <= H_); t = l[e].sum()
                if e.sum() >= int(os.environ.get("MINI", 120)) and l[e & (v == y)].sum() >= .95 * t and l[e & (v > y)].sum() <= .03 * t: M.append((t, S, H_))
        if M: R[int(k)] = max(M)[1:]
    return R
def choix(P, X, R):
    i, p, b = risque(P); g = groupe(X); ok = np.zeros(len(P), bool)
    for k, (S, H_) in R.items(): ok |= (g == k) & (p >= S) & (b <= H_)
    return i, ok
def regle(X):
    v = X[:, K['ville']] > .5; c = X[:, K['cl']]; o = np.where(v, 50, 80); o = np.where(c == 0, 130, o); o = np.where((c == 1) & ~v, 110, o); o = np.where(c == 6, 50, o); return np.where(c == 7, 20, o)

if __name__ == '__main__':
    pbf, pan, sortie = sys.argv[1:4]; lit(pbf, pan)
    with ProcessPoolExecutor(os.cpu_count()) as ex: dit(sum(ex.map(tuile, sorted(glob.glob(TMP + '/*.pkl'), key=os.path.getsize, reverse=True))), 'routes étudiées')
    from sklearn.ensemble import HistGradientBoostingClassifier as H
    from sklearn.model_selection import GroupKFold
    N = [np.load(f) for f in glob.glob(TMP + '/*.npz')]; J = lambda k: np.concatenate([n[k] for n in N]); A, B, Y, g, l, ll, pl = map(J, ('A', 'B', 'Y', 'g', 'l', 'll', 'pl')); mB, mid, ml, mll, mbb = map(J, ('mB', 'mid', 'ml', 'mll', 'mbb')); dit('connues', len(Y), 'à deviner', len(mid), round(ml.sum() / 1000), 'km')
    if os.environ.get('ECHANT'):
        q = np.random.default_rng(3); e = (ll[:, 0] > 1.5) & (ll[:, 0] < 3.15) & (ll[:, 1] > 47.45) & (ll[:, 1] < 48.36); m_ = (mll[:, 0] > 1.5) & (mll[:, 0] < 3.15) & (mll[:, 1] > 47.45) & (mll[:, 1] < 48.36)
        a_ = np.flatnonzero(e | (q.random(len(e)) < 260000 / len(e))); b_ = np.flatnonzero(m_ | (q.random(len(m_)) < 260000 / len(m_))); np.savez_compressed(os.environ['ECHANT'], A=A[a_], B=B[a_], Y=Y[a_], g=g[a_], l=l[a_], ll=ll[a_], pl=pl[a_], mB=mB[b_], mid=mid[b_], ml=ml[b_], mll=mll[b_], mbb=mbb[b_]); dit('échantillon', len(a_), len(b_))
    rng = np.random.default_rng(1); s = rng.permutation(len(Y))[:int(os.environ.get('MAX', 900000))]; A, B, Y, g, l, ll, pl = A[s], B[s], Y[s], g[s], l[s], ll[s], pl[s]; po_ = np.maximum(pl, .05) ** 6     # surtout là où tout est renseigné
    P = dict(max_iter=int(os.environ.get('ITER', 150)), learning_rate=.12, max_leaf_nodes=31, min_samples_leaf=60, l2_regularization=1., random_state=0); bon = [i for i in range(len(NOMS)) if len(np.unique(B[np.isfinite(B[:, i]), i])) > 1]
    colonnes = lambda M, Z, w: H(**P).fit(M[:, bon], Z, w / w.mean()); f3 = lambda m, M: (lambda o: (o.__setitem__((slice(None), [list(C).index(c) for c in m.classes_]), m.predict_proba(M[:, bon])), o)[1])(np.zeros((len(M), len(C))))
    # mesure : chaque case d'un demi-degré est devinée par un modèle qui ne l'a jamais vue, avec les limites voisines puis sans aucune ; pondérée pour ressembler aux routes sans limite
    def apprend(a): a = a[po_[a] > .003]; return colonnes(np.concatenate([A[a], B[a], vide(A[a])]), np.concatenate([Y[a]] * 3), np.concatenate([po_[a]] * 3))
    zc = np.flatnonzero(pl >= .85); PA, PB, PN = (np.zeros((len(Y), len(C))) for _ in range(3)); case = np.floor(ll[:, 0] / PAS) * 1000 + np.floor(ll[:, 1] / PAS)
    for a, b in GroupKFold(3).split(A, Y, case): m = apprend(a); b = b[pl[b] >= .85]; PA[b] = f3(m, A[b]); PB[b] = f3(m, B[b]); PN[b] = f3(m, vide(A[b])); dit('modèle de contrôle')
    vu = zc[np.isfinite(B[zc, K['vref']])]; Q = np.concatenate([PA[zc], PB[vu], PN[zc]]); QX = np.concatenate([A[zc], B[vu], vide(A[zc])]); QY = np.concatenate([Y[zc], Y[vu], Y[zc]]); Ql = np.concatenate([l[zc], l[vu], l[zc]]); QL = np.concatenate([ll[zc], ll[vu], ll[zc]]); a, b = seau(QX), seau(mB); SE = seuils(Q, QX, QY, Ql); dit('routes en zone complète', len(zc), 'réglages', SE)
    def bilan(nom, qa, qb):
        if qa.sum() < 150: return dit('BILAN', nom, 'trop peu de routes en zone complète', int(qa.sum()))
        sa, sb = collections.Counter(), collections.Counter()
        for k, v in zip(a[qa], Ql[qa]): sa[k] += v
        for k, v in zip(b[qb], ml[qb]): sb[k] += v
        w = np.array([v * sb[k] / sa[k] for k, v in zip(a[qa], Ql[qa])]); ne = w.sum() ** 2 / (w ** 2).sum()
        if ne < 200: return dit('BILAN', nom, 'mesure trop fragile', round(ne))
        i, ok = choix(Q[qa], QX[qa], SE); y = QY[qa]; v = C[i]; t = w.sum(); u = w[ok].sum()
        r = dict(n=int(qa.sum()), ne=round(ne), devine_km=round(ml[qb].sum() / 1000), regle_simple=rd(100 * (w * (regle(QX[qa]) == y)).sum() / t, 1), affiche=rd(100 * u / t, 1), juste=rd(100 * (w * (v == y))[ok].sum() / u, 1), trop_haut=rd(100 * (w * (v > y))[ok].sum() / u, 1), trop_bas=rd(100 * (w * (v < y))[ok].sum() / u, 1), a10=rd(100 * (w * (np.abs(v - y) <= 10))[ok].sum() / u, 1)); dit('BILAN', nom, r); return r
    tout = np.ones(len(QY), bool); R = {'france': bilan('France', tout, np.ones(len(ml), bool))}; ZN = {'loiret': (1.51, 47.48, 3.13, 48.35), 'montargis': (2.6, 47.9, 2.87, 48.09), 'gers': (-.28, 43.31, 1.2, 44.08), 'paris': (2.2, 48.8, 2.5, 48.92)}
    for z, (x0, y0, x1, y1) in ZN.items():
        d = lambda L: (L[:, 0] > x0) & (L[:, 0] < x1) & (L[:, 1] > y0) & (L[:, 1] < y1)
        if d(QL).sum() > 200 and d(mll).sum() > 50: R[z] = bilan(z, d(QL), d(mll))
    for c, nom in ((2, 'grandes routes'), (3, 'départementales principales'), (4, 'départementales secondaires'), (5, 'petites routes'), (6, 'rues')):
        qa, qb = QX[:, 0] == c, mB[:, 0] == c
        if qa.sum() > 200 and qb.sum() > 50: R[nom] = bilan(nom, qa, qb)
    i, ok = choix(Q, QX, SE)
    for c, v in enumerate(C): q = ok & (i == c); q.sum() > 50 and dit('AFFICHÉ', v, {int(x): rd(100 * float(np.mean(QY[q] == x)), 1) for x in C if np.mean(QY[q] == x) > .004})
    m = apprend(np.arange(len(Y))); i = np.zeros(len(mid), int); ok = np.zeros(len(mid), bool)
    for z in range(0, len(mid), 400000): i[z:z + 400000], ok[z:z + 400000] = choix(f3(m, mB[z:z + 400000]), mB[z:z + 400000], SE)
    for z, (x0, y0, x1, y1) in ZN.items():
        q = (mll[:, 0] > x0) & (mll[:, 0] < x1) & (mll[:, 1] > y0) & (mll[:, 1] < y1); q.any() and dit('REEL', z, round(ml[q].sum() / 1000), 'km sans limite, devinés', rd(100 * ml[q & ok].sum() / ml[q].sum(), 1), '%')
    for c in range(2, 7): q = mB[:, 0] == c; q.any() and dit('REEL classe', c, round(ml[q].sum() / 1000), 'km', rd(100 * ml[q & ok].sum() / ml[q].sum(), 1), '%', collections.Counter(C[i[q & ok]].tolist()).most_common(4))
    R['km_ajoutes'] = round(ml[ok].sum() / 1000); R['km_sans'] = round(ml.sum() / 1000); dit('ajoutées', int(ok.sum()), 'routes', R['km_ajoutes'], 'km sur', R['km_sans'], collections.Counter(C[i[ok]].tolist()))
    # une case par tuile de zoom 10 : identifiants triés, en écarts, et un chiffre par vitesse
    T = collections.defaultdict(list); X_ = lambda x: int((x + 180) / 360 * 1024); Y_ = lambda y: int((1 - math.asinh(math.tan(math.radians(y))) / math.pi) / 2 * 1024)
    for k in np.flatnonzero(ok):
        x0, y0, x1, y1 = mbb[k]
        for tx in range(X_(x0), X_(x1) + 1):
            for ty in range(Y_(y1), Y_(y0) + 1): T[tx, ty].append((int(mid[k]), int(i[k])))
    os.makedirs(sortie + '/v', exist_ok=True); o = 0
    for (tx, ty), L in T.items():
        L = sorted(set(L)); e = [L[0][0]] + [q[0] - p[0] for p, q in zip(L, L[1:])]; z = gzip.compress(json.dumps({'i': e, 'v': ''.join(str(q[1]) for q in L)}, separators=(',', ':')).encode(), 9, mtime=0); o += len(z); open(f'{sortie}/v/{tx}-{ty}.json.gz', 'wb').write(z)
    json.dump({'fait': time.strftime('%Y-%m-%d'), 'V': C.tolist(), 's': sorted(f'{a}-{b}' for a, b in T), 'bilan': R, 'reglages': SE}, open(sortie + '/index.json', 'w'), ensure_ascii=False, separators=(',', ':')); dit(len(T), 'cases', round(o / 1e6, 1), 'Mo')
