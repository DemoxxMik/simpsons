# Simpsons au hasard

Un site statique qui tire au sort un épisode des Simpson, avec son titre français,
sa note IMDb, une capture de l'épisode et un lien vers Disney+.

## Fonctionnalités

- Tirage aléatoire (bouton, touche Espace ou R), sans retomber sur un épisode récent
- Filtres par saisons et par note IMDb minimum, mémorisés dans le navigateur
- Lien partageable vers un épisode : `…/#S05E20`
- Thème clair ou sombre, version mobile

## Lancer en local

```powershell
python -m http.server 8420
```

Puis ouvrir http://localhost:8420.

## Mettre à jour les données

```powershell
python scripts/build_data.py
```

Le script régénère `data/episodes.js` à partir de TVmaze (épisodes, images),
Wikidata (titres français) et IMDb (notes). Aucune clé n'est nécessaire.

Options :

- `TMDB_API_KEY` : si cette variable est définie, le script ajoute les synopsis
  en français et les captures TMDB.
- `data/disney-links.json` : liens directs vers les épisodes sur Disney+, au format
  `{"S05E20": "https://www.disneyplus.com/…"}`. Sans lien, le bouton ouvre la page
  de la série.

## Mise en ligne sur GitHub Pages

1. Pousser le dépôt sur GitHub.
2. Dans Settings → Pages, choisir la branche `main` et le dossier `/ (root)`.
