"""Envoi au Play Store, sur les pistes de test seulement. N'affiche jamais les secrets.
   python3 play.py prepare        vérifie l'accès, range la clé de signature, choisit le numéro de version
   python3 play.py envoie F PISTE NOTES"""
import base64, io, json, os, sys, zipfile
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

PAQ = 'org.tousco.lacarte'; RACINE = 'https://androidpublisher.googleapis.com/'; B = f'{RACINE}androidpublisher/v3/applications/{PAQ}/edits'

def stop(t): sys.exit('ERREUR ' + t)

def session():
    try: c = json.loads(os.environ.get('PLAY_COMPTE', ''))
    except ValueError: stop('PLAY_COMPTE : collez tout le contenu du fichier .json, accolades comprises')
    if c.get('type') != 'service_account': stop("PLAY_COMPTE n'est pas la clé d'un compte de service")
    return AuthorizedSession(service_account.Credentials.from_service_account_info(c, scopes=['https://www.googleapis.com/auth/androidpublisher']))

def lit(r, quoi):
    if r.ok: return r.json() if r.content else {}
    try: m = r.json()['error']['message']
    except Exception: m = r.text[:200]
    aide = ''
    if r.status_code == 403 and 'has not been used' in m: aide = " : activez l'API Google Play Android Developer dans Google Cloud"
    elif r.status_code in (401, 403): aide = " : invitez le compte de service dans la Play Console ; les droits peuvent mettre jusqu'à 48 h"
    stop(f'{quoi}, Google répond {r.status_code}{aide}\n{m}')

def prepare():
    t = ''.join(os.environ.get('ANDROID_CLE', '').split())
    try: z = zipfile.ZipFile(io.BytesIO(base64.b64decode(t, validate=True))); noms = z.namelist()
    except Exception: stop('ANDROID_CLE : collez tout le contenu du fichier Secret-Android.txt')
    if sorted(noms) != ['cle.properties', 'la-carte.jks']: stop('ANDROID_CLE : contenu inattendu')
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cle'); os.makedirs(d, exist_ok=True)
    for n in noms:
        with open(os.open(os.path.join(d, n), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'wb') as f: f.write(z.read(n))
    print('Clé de signature en place.')
    if '--sans-google' in sys.argv: return
    s = session(); e = lit(s.post(B, json={}), 'Accès')['id']
    L = [b['versionCode'] for b in lit(s.get(f'{B}/{e}/bundles'), 'Versions').get('bundles', [])]
    P = {t['track']: [r.get('versionCodes', []) for r in t.get('releases', [])] for t in lit(s.get(f'{B}/{e}/tracks'), 'Pistes').get('tracks', [])}
    s.delete(f'{B}/{e}'); v = max(max(L, default=0) + 1, 9)
    print('Accès accepté. Déjà envoyées :', sorted(L), 'pistes :', P, 'nouvelle version :', v)
    with open(os.environ['GITHUB_ENV'], 'a') as f: f.write(f'VC={v}\n')

def envoie(fichier, piste, notes):
    if piste not in ('internal', 'alpha'): stop('piste de test attendue')
    s = session()
    def essai(statut):
        e = lit(s.post(B, json={}), 'Ouverture')['id']
        with open(fichier, 'rb') as f: v = lit(s.post(f'{RACINE}upload/androidpublisher/v3/applications/{PAQ}/edits/{e}/bundles?uploadType=media', data=f, headers={'Content-Type': 'application/octet-stream'}, timeout=300), 'Fichier')['versionCode']
        r = {'versionCodes': [str(v)], 'status': statut}
        if notes.strip(): r['releaseNotes'] = [{'language': 'fr-FR', 'text': notes.strip()[:500]}]
        lit(s.put(f'{B}/{e}/tracks/{piste}', json={'track': piste, 'releases': [r]}), 'Piste')
        return v, s.post(f'{B}/{e}:commit')
    v, r = essai('completed'); suite = 'proposée aux testeurs'
    # appli jamais publiée : Google n'accepte que des brouillons, à valider dans la Play Console
    if r.status_code == 400 and 'draft' in r.text.lower(): v, r = essai('draft'); suite = 'en brouillon : ouvrez la Play Console et validez-la'
    lit(r, 'Validation'); print(f'Version {v} envoyée sur la piste {piste}, {suite}.')

if __name__ == '__main__': prepare() if sys.argv[1] == 'prepare' else envoie(*sys.argv[2:5])
