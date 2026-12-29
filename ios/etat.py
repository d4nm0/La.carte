"""Où en est l'appli chez Apple : lecture seule. Le journal est public, donc ni adresse ni nom de testeur ici."""
import os, time
import jwt, requests
A = 'https://api.appstoreconnect.apple.com/v1/'; pem = open(os.environ['RUNNER_TEMP'] + '/cle.p8').read()
def lit(c):
    n = int(time.time()); r = requests.get(A + c, headers={'Authorization': 'Bearer ' + jwt.encode({'iss': os.environ['K_EM'], 'iat': n, 'exp': n + 600, 'aud': 'appstoreconnect-v1'}, pem, 'ES256', {'kid': os.environ['K_ID']})}, timeout=60)
    if not r.ok: print('REFUS', c.split('?')[0].split('/')[0], r.status_code, [e.get('title') for e in r.json().get('errors', [])]); return {'data': []}
    return r.json()
app = lit('apps?filter[bundleId]=org.tousco.lacarte')['data'][0]['id']
for v in lit(f'apps/{app}/appStoreVersions?limit=5')['data']: a = v['attributes']; print('VERSION', a['versionString'], a.get('appVersionState') or a['appStoreState'], a.get('releaseType'))
for s in lit(f'reviewSubmissions?filter[app]={app}&limit=5')['data']: print('ENVOI', s['attributes'].get('state'), s['attributes'].get('submittedDate'))
for b in lit(f'builds?filter[app]={app}&sort=-uploadedDate&limit=4')['data']:
    a = b['attributes']; d = lit(f"builds/{b['id']}/buildBetaDetail")['data']; r = lit(f"builds/{b['id']}/betaAppReviewSubmission")['data']
    print('BUILD', a['version'], a['processingState'], 'expire', a['expirationDate'][:10], '| interne', d and d['attributes']['internalBuildState'], '| externe', d and d['attributes']['externalBuildState'], '| examen', r and r['attributes']['betaReviewState'], r and r['attributes'].get('submittedDate'))
for g in lit(f'apps/{app}/betaGroups')['data']:
    a = g['attributes']; n = lit(f"betaGroups/{g['id']}/relationships/betaTesters?limit=200"); print('GROUPE', 'interne' if a['isInternalGroup'] else 'externe', 'lien public', a.get('publicLinkEnabled'), 'limite', a.get('publicLinkLimit'), '| testeurs', len(n['data']))
