"""Nouvelle version sur l'App Store, à partir de la précédente : crée la version, y met la construction reçue et les nouveautés.
   python3 version.py prepare VERSION NOTES     remplit le brouillon
   python3 version.py envoie VERSION NOTES      le remplit puis l'envoie en validation ; mise en vente automatique une fois acceptée
Le journal est public : ni adresse ni nom ici."""
import os, sys, time
import jwt, requests
A = 'https://api.appstoreconnect.apple.com/v1/'; pem = open(os.environ['RUNNER_TEMP'] + '/cle.p8').read()
but, VERSION, NOTES = sys.argv[1:4]
MODIF = ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED', 'INVALID_BINARY')

def appel(m, c, corps=None):
    n = int(time.time()); j = jwt.encode({'iss': os.environ['K_EM'], 'iat': n, 'exp': n + 600, 'aud': 'appstoreconnect-v1'}, pem, 'ES256', {'kid': os.environ['K_ID']})
    r = requests.request(m, A + c, json=corps, headers={'Authorization': 'Bearer ' + j}, timeout=60)
    if r.ok: return r.json() if r.content else {}
    E = r.json().get('errors', []); D = [x.get('detail', '') for e in E for L in (e.get('meta') or {}).get('associatedErrors', {}).values() for x in L]
    sys.exit(f"ERREUR {m} {c.split('?')[0]} : {r.status_code} " + ' / '.join([e.get('detail', '') for e in E] + D))

lien = lambda t, i: {'data': {'type': t, 'id': i}}
app = appel('GET', 'apps?filter[bundleId]=org.tousco.lacarte')['data'][0]['id']
V = appel('GET', f'apps/{app}/appStoreVersions?filter[platform]=IOS&limit=10')['data']; etat = lambda v: v['attributes'].get('appVersionState') or v['attributes']['appStoreState']
print('Versions :', [(v['attributes']['versionString'], etat(v)) for v in V])
L = [v for v in V if etat(v) in MODIF]
if L:
    v = L[0]['id']
    if L[0]['attributes']['versionString'] != VERSION: appel('PATCH', f'appStoreVersions/{v}', {'data': {'type': 'appStoreVersions', 'id': v, 'attributes': {'versionString': VERSION}}})
else: v = appel('POST', 'appStoreVersions', {'data': {'type': 'appStoreVersions', 'attributes': {'platform': 'IOS', 'versionString': VERSION}, 'relationships': {'app': lien('apps', app)}}})['data']['id']; print('Version', VERSION, 'créée')
appel('PATCH', f'appStoreVersions/{v}', {'data': {'type': 'appStoreVersions', 'id': v, 'attributes': {'releaseType': 'AFTER_APPROVAL', 'copyright': time.strftime('%Y') + ' Tousco'}}})

for essai in range(50):  # Apple met de quelques minutes à une demi-heure à préparer un envoi
    B = appel('GET', f'builds?filter[app]={app}&filter[preReleaseVersion.version]={VERSION}&sort=-uploadedDate&limit=1')['data']
    e = B and B[0]['attributes']['processingState']
    if e == 'VALID': break
    if e in ('FAILED', 'INVALID'): sys.exit('ERREUR construction refusée par Apple : ' + e)
    if not essai % 5: print('Construction pas encore prête :', e or 'absente', flush=True)
    time.sleep(30)
else: sys.exit('ERREUR construction toujours pas prête')
print('Construction', B[0]['attributes']['version'])
appel('PATCH', f'appStoreVersions/{v}/relationships/build', lien('builds', B[0]['id']))

for l in appel('GET', f'appStoreVersions/{v}/appStoreVersionLocalizations')['data']:
    a = l['attributes']; appel('PATCH', f"appStoreVersionLocalizations/{l['id']}", {'data': {'type': 'appStoreVersionLocalizations', 'id': l['id'], 'attributes': {'whatsNew': NOTES}}})
    S = appel('GET', f"appStoreVersionLocalizations/{l['id']}/appScreenshotSets?include=appScreenshots")
    print('Fiche', a['locale'], '| description', len(a.get('description') or ''), 'caractères | images', [(s['attributes']['screenshotDisplayType'], len(s['relationships']['appScreenshots'].get('data') or [])) for s in S['data']])
d = appel('GET', f'appStoreVersions/{v}/appStoreReviewDetail').get('data'); print('Notes pour Apple :', len((d or {}).get('attributes', {}).get('notes') or ''), 'caractères')
if but != 'envoie': print('Brouillon prêt, rien envoyé.'); sys.exit()

R = [r for r in appel('GET', f'reviewSubmissions?filter[app]={app}&filter[platform]=IOS&filter[state]=READY_FOR_REVIEW')['data']]
r = R[0]['id'] if R else appel('POST', 'reviewSubmissions', {'data': {'type': 'reviewSubmissions', 'attributes': {'platform': 'IOS'}, 'relationships': {'app': lien('apps', app)}}})['data']['id']
if not appel('GET', f'reviewSubmissions/{r}/items')['data']: appel('POST', 'reviewSubmissionItems', {'data': {'type': 'reviewSubmissionItems', 'relationships': {'reviewSubmission': lien('reviewSubmissions', r), 'appStoreVersion': lien('appStoreVersions', v)}}})
appel('PATCH', f'reviewSubmissions/{r}', {'data': {'type': 'reviewSubmissions', 'id': r, 'attributes': {'submitted': True}}}); time.sleep(8)
print('ENVOYÉE :', VERSION, etat(appel('GET', f'appStoreVersions/{v}')['data']), appel('GET', f'reviewSubmissions/{r}')['data']['attributes']['state'])
