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
n'active pas le service worker : l'appli marche, mais pas hors ligne. L'installation complète
(écran d'accueil + hors ligne) viendra avec GitHub Pages, en HTTPS.
