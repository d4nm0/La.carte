"""Transforme le bilan de surveille.py en ticket GitHub : ouvert en cas d'échec confirmé, complété si la liste change, fermé quand tout remarche.
GitHub prévient par mail la personne assignée. Usage : python outils/alerte.py resultat.json"""
import json,os,subprocess,sys
REPO=os.environ['GITHUB_REPOSITORY'];QUI=os.environ.get('RESPONSABLE') or REPO.split('/')[0];ET='surveillance';SUIVI=f"{os.environ.get('GITHUB_SERVER_URL','https://github.com')}/{REPO}/actions/runs/{os.environ.get('GITHUB_RUN_ID','')}"
def gh(*a):
    r=subprocess.run(['gh',*a],capture_output=True,text=True)
    if r.returncode:raise SystemExit('gh '+' '.join(a[:3])+' : '+r.stderr[:300])
    return r.stdout
def main(f):
    try:R=json.load(open(f))['r']
    except Exception:R=[{'n':'Le contrôle lui-même','ok':False,'d':"le robot s'est arrêté avant la fin"}]
    K=[r for r in R if not r['ok']];T=[t for t in json.loads(gh('issue','list','-R',REPO,'--label',ET,'--state','open','--json','number,body,comments','--limit','5'))]
    cle='<!-- '+' | '.join(sorted(r['n'] for r in K))+' -->'
    corps=f"@{QUI} Le contrôle du matin a trouvé un problème, confirmé par un second essai 10 minutes plus tard.\n\n"+'\n'.join(f"- **{r['n']}** : {r['d'].replace('@','(a)')}" for r in K)+f"\n\nLe reste fonctionne ({len(R)-len(K)} contrôles sur {len(R)}). [Voir le détail]({SUIVI})\n\nCe ticket se ferme tout seul dès que le contrôle repasse.\n{cle}"
    if K and not T:
        gh('label','create',ET,'-R',REPO,'--force','--color','1c684e','--description','Contrôle automatique du matin')
        print('ticket ouvert',gh('issue','create','-R',REPO,'--title','La Carte : '+(K[0]['n'] if len(K)==1 else f'{len(K)} contrôles')+' en panne','--label',ET,'--assignee',QUI,'--body',corps))
    elif K:
        t=T[0];dernier=([c['body'] for c in t['comments'] if '<!-- ' in c['body']] or [t['body']])[-1]
        if cle in dernier:print('même panne qu\'hier, ticket déjà ouvert')
        else:gh('issue','comment',str(t['number']),'-R',REPO,'--body',corps);print('ticket complété')
    elif T:
        for t in T:gh('issue','close',str(t['number']),'-R',REPO,'--comment',f'@{QUI} Tout remarche : {len(R)} contrôles sur {len(R)}. [Voir le détail]({SUIVI})')
        print('ticket fermé')
    else:print('rien à signaler')
if __name__=='__main__':main(sys.argv[1])
