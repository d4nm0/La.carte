"""Dit, carré par carré (niveau 14, environ 1,6 km), ce qui est chez nous, à cheval sur la frontière ou chez le voisin.

La copie des lieux s'arrête à la frontière : sans cela, l'appli croit connaître tout un carré de 50 km dès qu'un bout
de France s'y trouve, et Genève ou Sarrebruck restent vides. À relancer seulement si une frontière change.

Sources : IGN Admin Express (Licence ouverte), via github.com/gregoiredavid/france-geojson ; Natural Earth (domaine public).
Usage : python3 frontieres.py dossier_des_sources index_canada.json sortie.js
"""
import json, math, sys
from shapely.geometry import shape, box
from shapely.ops import unary_union
from shapely.prepared import prep

D, CAN, OUT = sys.argv[1:4]
lit = lambda n: json.load(open(f'{D}/{n}'))
lon = lambda x, z: x / 2**z * 360 - 180
lat = lambda y, z: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / 2**z))))
X = lambda l, z: int((l + 180) / 360 * 2**z)
Y = lambda l, z: int((1 - math.asinh(math.tan(math.radians(l))) / math.pi) / 2 * 2**z)
carre = lambda z, x, y: box(lon(x, z), lat(y + 1, z), lon(x + 1, z), lat(y, z))

def formes(j):
    return [shape(f['geometry']).buffer(0) for f in j['features']] if 'features' in j else [shape(j['geometry']).buffer(0)]

ne = lit('ne_10m_admin_0_countries.geojson')['features']
code = lambda f: f['properties']['ADM0_A3']
monde = lambda ok, b: unary_union([shape(f['geometry']).buffer(0).intersection(b) for f in ne if ok(code(f))])
B = {}

def arbre(z, x, y, nous, eux):
    """0 chez nous, 1 à cheval, 2 chez le voisin, + suivi des quatre quarts quand le carré est partagé"""
    c = carre(z, x, y)
    e = eux.intersects(c)
    if not e: return '0'
    n = nous.intersects(c)
    if not n: return '2'
    if z == 14: return '1'
    q = [arbre(z + 1, 2 * x + i, 2 * y + j, nous, eux) for j in (0, 1) for i in (0, 1)]
    return q[0] if len(set(q)) == 1 and len(q[0]) == 1 else '+' + ''.join(q)

def pays(nous, eux, tuiles, tout):
    pn, pe = prep(nous), prep(eux)
    for x, y in tuiles:
        if not nous.intersects(carre(9, x, y)): continue
        a = arbre(9, x, y, pn, pe)
        if tout or a != '0': B[f'{x}-{y}'] = a

def grille(b): return [(x, y) for x in range(X(b[0], 9), X(b[2], 9) + 1) for y in range(Y(b[3], 9), Y(b[1], 9) + 1)]

# France : le tracé de l'IGN est précis, celui des voisins moins ; l'écart entre les deux compte comme le voisin
for nom, b in (('metropole.geojson', (-5.4, 41.2, 9.8, 51.3)), ('region-guyane.geojson', (-55, 2, -51.5, 6))):
    F = unary_union(formes(lit(nom)))
    E = monde(lambda c: c not in ('FRA', 'MAF', 'BLM'), box(b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1)).buffer(.015).difference(F)
    pays(F, E, grille(b), True)
# Canada : tracé moins précis des deux côtés, donc une bande d'un bon kilomètre est « à cheval »
b = (-141, 41.6, -52.5, 70)
C = monde(lambda c: c == 'CAN', box(*b)).buffer(.012)
U = monde(lambda c: c not in ('CAN',), box(*b)).buffer(.012)
pays(C, U, [tuple(map(int, k.split('-'))) for k in json.load(open(CAN))['9']], False)
t = json.dumps(B, separators=(',', ':'))
open(OUT, 'w').write('/* ---------- Frontières : 0 chez nous, 1 à cheval, 2 chez le voisin (outils/frontieres.py ; IGN Admin Express, Natural Earth) ---------- */\nconst BORD=' + t + ';\n')
print(len(B), 'carrés,', len(t), 'caractères ; partagés :', sum(len(v) > 1 for v in B.values()))
