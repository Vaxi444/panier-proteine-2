# Panier Protéiné

Appli pour décider vite quoi manger ce soir et faire ses courses : recettes saines, pas chères, pour 1 portion.

Voir `SPEC.md` pour le périmètre et `CLAUDE.md` pour les conventions.

## Installation (Windows)

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m pre_commit install
```

## Vérifications

```
python -m pytest
python -m pre_commit run --all-files
node --test app/tests/*.test.js
```

La CI GitHub Actions (`.github/workflows/qualite.yml`) relance les mêmes vérifications à chaque push sur `main` et à chaque pull request.

## Appli (PWA)

`app/` est une appli statique (HTML, CSS, JavaScript sans framework ni build).
Elle lit `app/data/recettes.json`, copié par le pipeline (`python -m pipeline`) :
ne jamais le modifier à la main. Les icônes se régénèrent avec `python -m pipeline.icones`.

Lancer en local, puis ouvrir http://localhost:8000 :

```
cd app
python -m http.server 8000
```

Sur l'iPhone, même réseau Wi-Fi : lancer `python -m http.server 8000 --bind 0.0.0.0` dans `app/`,
trouver l'adresse IPv4 du PC (`ipconfig`), puis ouvrir `http://<adresse>:8000` dans Safari
(autoriser Python dans le pare-feu Windows, réseau privé). En HTTP sur le réseau local, iOS
n'active pas le service worker : l'appli marche, mais pas hors ligne.

Version publiée (HTTPS, installable, hors ligne) : https://vaxi444.github.io/panier-proteine-2/.
Chaque push sur `main` la republie (job `deploiement` de `.github/workflows/qualite.yml`),
seulement si toutes les vérifications passent. Le job remplace la version du cache du
service worker (`VERSION` dans `app/sw.js`) par le commit publié : les appareils prennent
la nouvelle version au prochain lancement en ligne.

## Licences

Code sous licence MIT (`LICENSE`). Données : prix dérivés d'Open Prices sous ODbL 1.0,
extrait de la table Ciqual de l'Anses sous Licence Ouverte 2.0 (Etalab), polices sous
SIL Open Font License 1.1 ; détail fichier par fichier dans `data/LICENCE.md`.
