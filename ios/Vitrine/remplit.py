"""Remplit le BROUILLON de la fiche App Store : textes, liens, catégories, images. N'envoie rien en validation."""
import hashlib, json, os, re, sys, time
import jwt, requests
ici = os.path.dirname(os.path.abspath(__file__)); F = json.load(open(ici + '/fiche.json')); A = 'https://api.appstoreconnect.apple.com/v1/'
pem, ident, emet = open(os.environ['RUNNER_TEMP'] + '/cle.p8').read(), os.environ['K_ID'], os.environ['K_EM']
faute = []

def appel(m, c, corps=None, grave=True):
    n = int(time.time()); j = jwt.encode({'iss': emet, 'iat': n, 'exp': n + 600, 'aud': 'appstoreconnect-v1'}, pem, 'ES256', {'kid': ident})
    r = requests.request(m, A + c, json=corps, headers={'Authorization': 'Bearer ' + j}, timeout=60)
    if r.ok: return r.json() if r.content else {}
    t = f"{m} {c.split('?')[0]} : {r.status_code} " + ' / '.join(e.get('detail', '') for e in r.json().get('errors', []))
    if grave: sys.exit('ERREUR ' + t)
    print('REFUS', t); faute.append(t)

def pose(type_, i, attr=None, rel=None): return appel('PATCH', f'{type_}/{i}', {'data': {'type': type_, 'id': i, **({'attributes': attr} if attr else {}), **({'relationships': rel} if rel else {})}}, False)

app = appel('GET', 'apps?filter[bundleId]=org.tousco.lacarte')['data'][0]['id']
info = [i for i in appel('GET', f'apps/{app}/appInfos')['data'] if i['attributes'].get('state', i['attributes'].get('appStoreState')) not in ('READY_FOR_DISTRIBUTION', 'READY_FOR_SALE')][0]['id']
for l in appel('GET', f'appInfos/{info}/appInfoLocalizations')['data']:
    if l['attributes']['locale'].startswith('fr'): pose('appInfoLocalizations', l['id'], {'subtitle': F['sous_titre'], 'privacyPolicyUrl': F['vie_privee']}); print('Sous-titre et vie privée :', l['attributes']['locale'], '|', l['attributes']['name'])
pose('appInfos', info, rel={k: {'data': {'type': 'appCategories', 'id': c}} for k, c in zip(('primaryCategory', 'secondaryCategory'), F['categories'])})

V = [v for v in appel('GET', f'apps/{app}/appStoreVersions?filter[platform]=IOS')['data'] if v['attributes']['appStoreState'] in ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED')]
if not V: sys.exit('ERREUR aucune version modifiable')
v = V[0]['id']; pose('appStoreVersions', v, {'versionString': F['version'], 'copyright': F['copyright'], 'releaseType': 'MANUAL'})
d = appel('GET', f'appStoreVersions/{v}/appStoreReviewDetail', grave=False)
if d and d.get('data'): pose('appStoreReviewDetails', d['data']['id'], {'notes': F['notes'], 'demoAccountRequired': False})
else: appel('POST', 'appStoreReviewDetails', {'data': {'type': 'appStoreReviewDetails', 'attributes': {'notes': F['notes'], 'demoAccountRequired': False}, 'relationships': {'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': v}}}}}, False)
L = [l for l in appel('GET', f'appStoreVersions/{v}/appStoreVersionLocalizations')['data'] if l['attributes']['locale'].startswith('fr')][0]['id']
pose('appStoreVersionLocalizations', L, {'description': F['description'], 'keywords': F['mots'], 'promotionalText': F['promo'], 'supportUrl': F['assistance'], 'marketingUrl': F['site']})
print('Textes posés.')

S = {s['attributes']['screenshotDisplayType']: s['id'] for s in appel('GET', f'appStoreVersionLocalizations/{L}/appScreenshotSets')['data']}
for dossier, t in (('grand', 'APP_IPHONE_67'), ('moyen', 'APP_IPHONE_61')):
    D = f'{ici}/images/{dossier}'
    if not os.path.isdir(D): continue
    if t in S:
        for x in appel('GET', f'appScreenshotSets/{S[t]}/appScreenshots?limit=20')['data']: appel('DELETE', 'appScreenshots/' + x['id'])
        s = S[t]
    else: s = appel('POST', 'appScreenshotSets', {'data': {'type': 'appScreenshotSets', 'attributes': {'screenshotDisplayType': t}, 'relationships': {'appStoreVersionLocalization': {'data': {'type': 'appStoreVersionLocalizations', 'id': L}}}}})['data']['id']
    I = []
    for f in sorted(os.listdir(D)):
        o = open(f'{D}/{f}', 'rb').read()
        x = appel('POST', 'appScreenshots', {'data': {'type': 'appScreenshots', 'attributes': {'fileName': f, 'fileSize': len(o)}, 'relationships': {'appScreenshotSet': {'data': {'type': 'appScreenshotSets', 'id': s}}}}})['data']
        for u in x['attributes']['uploadOperations']: requests.request(u['method'], u['url'], data=o[u['offset']:u['offset'] + u['length']], headers={h['name']: h['value'] for h in u['requestHeaders']}, timeout=120).raise_for_status()
        appel('PATCH', 'appScreenshots/' + x['id'], {'data': {'type': 'appScreenshots', 'id': x['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(o).hexdigest()}}}); I.append(x['id'])
    appel('PATCH', f'appScreenshotSets/{s}/relationships/appScreenshots', {'data': [{'type': 'appScreenshots', 'id': i} for i in I]})
    for _ in range(20):
        E = [x['attributes']['assetDeliveryState'] for x in appel('GET', f'appScreenshotSets/{s}/appScreenshots?limit=20')['data']]
        if all(e['state'] in ('COMPLETE', 'FAILED') for e in E): break
        time.sleep(6)
    print('Images', dossier, [e['state'] for e in E], [e['errors'] for e in E if e.get('errors')])
    if any(e['state'] == 'FAILED' for e in E): faute.append('image ' + dossier)
B = appel('GET', f'builds?filter[app]={app}&sort=-uploadedDate&limit=3&include=preReleaseVersion')['data']
print('Versions reçues :', [(b['attributes']['version'], b['attributes']['processingState']) for b in B])
sys.exit(1 if faute else 0)
