# Scénarios Maestro

Chaque fichier décrit un usage de l'appli Android, étape par étape. [Maestro](https://maestro.dev) (licence Apache 2.0) les joue sur un téléphone simulé ou branché.

- Chez GitHub : Actions, « Essai Maestro », « Run workflow ». Les images, la vidéo et le rapport sont dans le fichier `maestro` du passage.
- Un seul scénario : remplir « Un seul scénario », par exemple `3-guidage.yaml`.
- `demo-panne.yaml` échoue exprès, pour montrer à quoi ressemble une panne.

Maestro lit les textes et les boutons. Il ne voit pas le dessin de la carte (routes, icônes, tracé) : pour cela, regarder les images ou se fier à `outils/surveille.py`. Aucun scénario n'écrit dans OpenStreetMap.
