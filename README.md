# La Carte

Fait par [Tousco.org](https://tousco.org).

**Ouvrir la carte : https://carte.tousco.org/**

Carte de France en données ouvertes : lieux, transports et horaires, voies douces, chemins, prix du carburant, bornes de recharge, photos Panoramax, champignons, itinéraires, favoris.

## Application Android

Le dossier `android/` contient l'application (Android 8 ou plus). Elle affiche cette même carte et ajoute le guidage vocal écran éteint, avec la position et la voix du téléphone, sans service Google obligatoire. Elle ouvre aussi les liens de lieux `geo:` des autres applications.

- Installer : [carte.tousco.org/application.html](https://carte.tousco.org/application.html). `La-Carte.apk` est signé ; Android Auto n'affiche les applications de navigation que si elles viennent du Play Store.
- Nouvelle version : `outils/publie-apk.sh FICHIER.apk`, puis mettre à jour `application.json` et `application.html`.
- Compiler : `cd android && ./gradlew assembleRelease`. Sans `android/cle/cle.properties` (lignes `fichier`, `motdepasse`, `alias`), le fichier produit n'est pas signé. La clé ne doit jamais être déposée ici.
- `.github/workflows/android.yml` joue un trajet complet sur deux téléphones simulés à chaque modification.

## Mettre en ligne avec GitHub Pages

1. Créer un dépôt **public** et y déposer tous les fichiers de ce dossier, à la racine.
2. **Settings > Pages > Deploy from a branch**, branche `main`, dossier `/ (root)`, puis **Save**.

## Contribuer à OpenStreetMap

Depuis une fiche (« Corriger ce lieu ») ou un appui long (« Ajouter un lieu ici ») : modifier, déclarer fermé, ajouter, signaler. Connexion OAuth 2 avec PKCE, sans serveur ni secret ; l'identifiant client dans `index.html` est public. Chaque envoi part de la dernière version du lieu, cherche les doublons à 60 m pour un ajout, montre un résumé et demande confirmation.

## Application iPhone

`ios/` : projet Swift fabriqué par XcodeGen (`project.yml`), essayé sur iPhone simulé par `.github/workflows/ios.yml`. La page est celle du site ; l'appli prête la voix, la position, l'écran verrouillé et les widgets, et guide seule (`Secours.swift`) si iOS endort la page écran éteint. Pas encore publiée.

## Données personnelles

Circulation en direct, uniquement avec des données publiques : vitesses des routes nationales (Bison Futé, relayées par OpenEventDatabase), Île-de-France (Sytadin), autoroutes à péage (relevé Bison Futé), rues de Rennes, Nantes, Bordeaux, Strasbourg et Grenoble. Le temps perdu est une estimation. Un incident relevé il y a plus de 90 minutes n'est plus affiché.

Bases publiques ajoutées aux fiches et à la carte (`outils/complements.py`, branche `complements`, copie quotidienne) : accessibilité (Acceslibre), défibrillateurs (Géo'DAE, sans les contacts), covoiturage (BNLC). Vélos en libre-service en direct par Transitous ; places libres lues chez l'exploitant quand il l'autorise.

Commerces à vérifier (Réglages, OpenStreetMap) : les commerces ouverts du registre des entreprises (API Recherche d'entreprises) sont comparés à la copie d'OpenStreetMap, par commune ou intercommunalité. C'est une liste de contrôle pour le terrain, pas une source d'import : rien n'est ajouté sans vérification sur place. Les indépendants sans enseigne ne sont pas montrés.

Enseignes lues sur les photos (`outils/enseignes.py`, chaque nuit, branche `enseignes`) : pour les zones de `outils/enseignes.json`, les photos Panoramax proches des commerces manquants sont lues par RapidOCR, et le texte est comparé au nom du registre. Les trouvailles arrivent en tête de « Commerces à vérifier », avec la photo. Rien n'est envoyé à OpenStreetMap sans qu'une personne ait regardé la photo. Pour ajouter une zone : le code Siren d'une intercommunalité (`epci`) ou le code Insee d'une commune (`code_commune`).

Hors réseau (`sw.js` et « Cartes hors réseau » dans `index.html`) : l'utilisateur télécharge un disque de 10, 20 ou 30 km (fond de carte, lieux, bornes, communes), dans la limite fixée par OpenFreeMap (3 000 tuiles, 50 Mo, 4 demandes à la fois). Le fond le long du trajet est gardé au départ d'un guidage. Le calcul de trajet demande du réseau.

Secours en cas de panne : Valhalla (FOSSGIS), puis OSRM (FOSSGIS), puis IGN pour les trajets ; OpenFreeMap, puis plan de l'IGN pour le fond de carte. Les transports (Transitous) n'ont pas de remplaçant libre national.

Aides à la conduite sur les trajets en voiture : limitations (étiquette `maxspeed` d'OpenStreetMap, lue par Valhalla), ralentisseurs, passages à niveau et dangers (OpenStreetMap, copie quotidienne). Les radars fixes publiés par le ministère de l'Intérieur ne servent qu'à dessiner des « zones de danger » étendues, sans jamais montrer leur emplacement (code de la route, article R413-15). Les panneaux passent toujours avant.

Limitations probables : là où OpenStreetMap n'a pas de limitation (deux tiers des kilomètres en France fin 2026), `outils/limites.py` propose la plus probable, apprise sur les routes renseignées et les panneaux relevés par le ministère de l'Intérieur ([jeu de données](https://www.data.gouv.fr/datasets/donnees-de-signalisation-routiere-determinant-la-vitesse-maximale-autorisee/), Licence Ouverte 2.0). Seules celles qui restent justes à 95 % dans des zones jamais vues sont gardées, le bilan est dans `index.json`. Elles sont recalculées chaque dimanche (`.github/workflows/limites.yml`, branche `vitesses`, ODbL), toujours montrées en gris et en pointillés, sans alerte de dépassement, et ne sont jamais envoyées à OpenStreetMap.

Ni compte ni serveur : favoris, carnet, voiture, maison et travail restent dans l'appareil. « Transférer vers un autre appareil » les met dans un lien (après le `#`, jamais envoyé au site) affiché en QR code ; tout est contrôlé et confirmé à la réception. Page « Vie privée » : <https://carte.tousco.org/#vie-privee>. QR code : `qr.js`, qrcode-generator de Kazuhiko Arase (MIT).

## Trajet en voiture électrique

Le calcul se fait dans le téléphone : consommation selon la vitesse, le relief (IGN) et la température (Open-Meteo), courbe de recharge de la voiture, puis choix des arrêts qui donnent le trajet le plus court. Le tracé réel par les bornes est ensuite vérifié, pour écarter celles de l'autre côté de l'autoroute.

- `voitures.json` : fiches issues d'[Open EV Data](https://github.com/KilowattApp/open-ev-data) (MIT avec mention), triées et complétées par `outils/voitures.py`.
- Anglais : `en.js` (dictionnaire et règles), chargé seulement quand le téléphone n'est pas en français ou quand « English » est choisi dans les Réglages. Noms anglais des types de lieux : [id-tagging-schema](https://github.com/openstreetmap/id-tagging-schema) (licence ISC). Pages : `help.html`, `privacy.html`, `app.html`.
- Applis : la page leur dit sa langue (`{a:'langue'}`) ; voix, notification, widgets, écran verrouillé et écran de la voiture suivent. Textes : `android/app/src/main/res/values` (anglais) et `values-fr`, `ios/Commun/Langue.swift` et les dossiers `.lproj`.
- Envois : `play.yml` (Play Store, pistes de test), `testflight.yml` puis `version.yml` (App Store : brouillon ou envoi en validation).
- Frontières : la copie des lieux s'arrête à la France (et au Canada). `outils/frontieres.py` calcule, carré par carré, ce qui est à cheval ou chez le voisin ; ces carrés sont lus en direct dans OpenStreetMap. Tracés : IGN Admin Express (Licence Ouverte, via [france-geojson](https://github.com/gregoiredavid/france-geojson)) et [Natural Earth](https://www.naturalearthdata.com/) (domaine public).
- Branche `bornes` : base nationale IRVE de transport.data.gouv.fr (Licence Ouverte 2.0), refaite par `outils/bornes.py` (`.github/workflows/bornes.yml`, une fois par jour).
- État des prises (libre, occupée, en panne) : lu en direct dans la base nationale dynamique.

## Tâches automatiques

| Tâche | Rythme | Résultat |
|---|---|---|
| `lieux.yml` | chaque nuit | Copie des lieux d'OpenStreetMap pour la France métropolitaine, sur la branche `donnees` |
| `recents.yml` | plusieurs fois par jour, chaque heure si la minuterie `attente-une-heure` est réglée | Lieux ajoutés, changés ou fermés dans OpenStreetMap depuis ces copies (France et Canada), sur la branche `recents` |
| `canada.yml` | chaque lundi | Même copie pour le Canada (dix provinces et le Yukon), sur la branche `canada` |
| `trafic.yml` | toutes les 10 minutes demandées, souvent moins en pratique | Travaux, routes coupées, bouchons et accidents (Bison Futé, autoroutes à péage, DiaLog), stations de mesure, sur la branche `trafic` |

Ces branches ne gardent qu'un seul commit, remplacé à chaque fois : le dépôt ne grossit pas. Si une tâche échoue, la version précédente reste en place. Pour en lancer une à la main : **Actions**, choisir la tâche, **Run workflow**. Sans copie, l'application lit les lieux en direct sur Overpass.

Si le dépôt est copié sous un autre nom, adapter l'adresse `DON` dans `index.html`.

## Avis

« Importer depuis Google Maps » (<https://carte.tousco.org/#import-google>) lit l'export Google Takeout sur l'appareil, retrouve les lieux dans OpenStreetMap et publie sur Mangrove les avis cochés, avec leur date d'origine.

Les avis viennent de [Mangrove](https://mangrove.reviews) (licence CC BY 4.0). Pour en retirer un de cette carte, ajouter son identifiant (fourni dans la demande de retrait) dans `avis-masques.json` :

```json
{"signatures": ["identifiant-1", "identifiant-2"]}
```

L'avis reste visible ailleurs : seul son auteur ou Mangrove peut le supprimer de la base.

## Limites

- **Usage non commercial**, sans publicité ni abonnement : condition d'[Open-Meteo](https://open-meteo.com/en/terms) et de [Transitous](https://transitous.org/api/).
- Transitous demande aussi un code publié sous licence libre, un lien vers ses sources et un moyen de contact : l'application affiche les liens vers ce dépôt et ses « Issues », à laisser activées.
- **Transitous** demande de le contacter au-delà de 720 calculs de trajets en transports par 24 h, tous visiteurs réunis.
- Le guidage est une aide : les bouchons connus sont annoncés, mais beaucoup de rues et de départementales ne sont pas mesurées. Sur le site, l'écran doit rester allumé (pas dans l'appli Android). La signalisation et le code de la route passent avant.
- Overpass, FOSSGIS, CyclOSM, Waymarked Trails et Transitous sont des services associatifs : usage modéré.
- Champignons : version détaillée dans le Loiret, estimation simplifiée ailleurs. La carte indique où chercher, jamais si un champignon est comestible.

La licence MIT couvre le code. Les données gardent leurs propres licences.

## Sources

OpenStreetMap (ODbL), OpenFreeMap, CyclOSM, Waymarked Trails, Panoramax, IGN Géoplateforme (BD Forêt, BD TOPO, photographies, itinéraires, adresses), API Géo (communes), INPN, SoilGrids (ISRIC, CC BY 4.0), prix-carburants.gouv.fr, IRVE via ODRÉ, Transitous, FOSSGIS, Open-Meteo (CC BY 4.0), GBIF, Météo-France, INRAE, Global Forest Change, extraits OpenStreetMap France, Bison Futé, DiaLog, avis Mangrove (CC BY 4.0), contrôles d'hygiène Alim'confiance (Licence Ouverte), icônes Maki (CC0).

## Types de lieux

Les types de commerces, artisans, bureaux et soins viennent du catalogue de l'éditeur d'OpenStreetMap, [id-tagging-schema](https://github.com/openstreetmap/id-tagging-schema) (licence ISC, © ses contributeurs), avec des noms français raccourcis (`outils/catalogue.py`).
