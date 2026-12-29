"""Points du trajet routier entre deux lieux « lat,lon », pour simuler un déplacement."""
import json, sys, urllib.parse, urllib.request
L = [dict(zip(('lat', 'lon'), map(float, a.split(',')))) for a in sys.argv[1:3]]
u = 'https://valhalla1.openstreetmap.de/route?json=' + urllib.parse.quote(json.dumps({'locations': L, 'costing': 'auto'}))
s = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'LaCarte essais'}), timeout=30))['trip']['legs'][0]['shape']
i = la = lo = 0; R = []
def n():
    global i
    r = d = 0
    while True:
        b = ord(s[i]) - 63; i += 1; r |= (b & 31) << d; d += 5
        if b < 32: return ~(r >> 1) if r & 1 else r >> 1
while i < len(s): la += n(); lo += n(); R.append(f'{la/1e6},{lo/1e6}')
print(' '.join(R))
