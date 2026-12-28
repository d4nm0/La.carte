"""Vérifie les trois secrets Apple et range la clé dans un fichier. N'affiche jamais leur contenu."""
import json, os, re, sys, time, urllib.error, urllib.request

cle, ident, emet = (os.environ.get(k, '').strip().strip('"\'') for k in ('CLE', 'CLE_ID', 'EMETTEUR'))
UUID, ID = r'[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', r'[A-Z0-9]{10}'
if re.fullmatch(UUID, ident) and re.fullmatch(ID, emet): ident, emet = emet, ident; print('Les deux identifiants étaient inversés : corrigé ici.')
faute = []
m = re.search(r'-----BEGIN PRIVATE KEY-----(.*?)-----END PRIVATE KEY-----', cle, re.S)
corps = re.sub(r'\s|\\n', '', m[1] if m else cle)
if not m: print('APPLE_CLE : lignes BEGIN ou END absentes, remises ici.')
if not re.fullmatch(r'[A-Za-z0-9+/]{100,}={0,2}', corps): faute.append(f'APPLE_CLE ne ressemble pas au texte du fichier .p8 ({len(corps)} caractères utiles, environ 200 attendus)')
if not re.fullmatch(ID, ident): faute.append(f'APPLE_CLE_ID : 10 lettres majuscules et chiffres attendus, {len(ident)} caractères reçus')
if not re.fullmatch(UUID, emet): faute.append(f'APPLE_EMETTEUR : 36 caractères avec 4 tirets attendus, {len(emet)} caractères reçus')
if faute: sys.exit('\n'.join('ERREUR ' + f for f in faute))
pem = '-----BEGIN PRIVATE KEY-----\n' + '\n'.join(corps[i:i + 64] for i in range(0, len(corps), 64)) + '\n-----END PRIVATE KEY-----\n'

if '--verifie' in sys.argv:
    import jwt
    n = int(time.time())
    try: j = jwt.encode({'iss': emet, 'iat': n, 'exp': n + 600, 'aud': 'appstoreconnect-v1'}, pem, 'ES256', {'kid': ident})
    except Exception as e: sys.exit(f'ERREUR APPLE_CLE illisible : {type(e).__name__}')
    def lit(c):
        try: return 200, json.load(urllib.request.urlopen(urllib.request.Request('https://api.appstoreconnect.apple.com/v1/' + c, headers={'Authorization': 'Bearer ' + j}), timeout=30))
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
    s, r = lit('apps?limit=5')
    if s != 200: sys.exit(f"ERREUR Apple répond {s} : " + ' / '.join(e.get('title', '') + ' ' + e.get('detail', '') for e in r.get('errors', [])))
    print('Clé acceptée. Applis :', [a['attributes']['bundleId'] for a in r['data']])
    s, r = lit('certificates?limit=5'); print('Droit de signature :', 'oui' if s == 200 else f'non ({s}), rôle Admin nécessaire')
    if s != 200: sys.exit(1)
    def pose(c, type_, attr, rel=None):
        d = json.dumps({'data': {'type': type_, 'attributes': attr, **({'relationships': rel} if rel else {})}}).encode()
        try: return 201, json.load(urllib.request.urlopen(urllib.request.Request('https://api.appstoreconnect.apple.com/v1/' + c, d, {'Authorization': 'Bearer ' + j, 'Content-Type': 'application/json'}), timeout=30))
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
    # identifiant des widgets, et droit de partager les réglages entre l'appli et ses widgets
    s, r = lit('bundleIds?limit=20&include=bundleIdCapabilities'); ici = {b['attributes']['identifier']: b['id'] for b in r['data']}
    if 'org.tousco.lacarte.widgets' not in ici:
        s, x = pose('bundleIds', 'bundleIds', {'identifier': 'org.tousco.lacarte.widgets', 'name': 'La Carte Widgets', 'platform': 'IOS'}); print('Identifiant des widgets :', s, [e.get('detail') for e in x.get('errors', [])])
        if s == 201: ici['org.tousco.lacarte.widgets'] = x['data']['id']
    for n, i in ici.items():
        s, x = lit(f'bundleIds/{i}/bundleIdCapabilities'); C = [c['attributes']['capabilityType'] for c in x.get('data', [])]
        if n.startswith('org.tousco.lacarte') and 'APP_GROUPS' not in C:
            s, x = pose('bundleIdCapabilities', 'bundleIdCapabilities', {'capabilityType': 'APP_GROUPS', 'settings': []}, {'bundleId': {'data': {'type': 'bundleIds', 'id': i}}}); print('App Groups pour', n, s, [e.get('detail') for e in x.get('errors', [])])
        print(n, C)
    s, r = lit('profiles?limit=20'); print('Profils :', s, [(p['attributes']['name'], p['attributes']['profileState']) for p in r.get('data', [])])
    s, r = lit('bundleIds?limit=20'); print('Identifiants :', [(a['attributes']['identifier'], a['attributes'].get('seedId') == 'BQY7QP3PC5') for a in r.get('data', [])], 'horloge', time.strftime('%H:%M:%S', time.gmtime()))
else:
    f = os.environ['RUNNER_TEMP'] + '/cle.p8'
    with open(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as x: x.write(pem)
    with open(os.environ['GITHUB_ENV'], 'a') as x: x.write(f'K_ID={ident}\nK_EM={emet}\n')
