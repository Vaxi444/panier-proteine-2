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
```

La CI GitHub Actions (`.github/workflows/qualite.yml`) relance les mêmes vérifications à chaque push sur `main` et à chaque pull request.
