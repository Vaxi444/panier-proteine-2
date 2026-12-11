// Tests de la navigation par l'historique du navigateur (fonctions pures).
import { test } from "node:test";
import assert from "node:assert/strict";

import { lireEntree, prochaineEntree, retourParHistorique } from "../js/navigation.js";

const FILTRES = { ecran: "filtres", parametres: {}, precedent: null, defilement: 0 };

test("lire une entrée : état absent ou invalide, écran Filtres", () => {
  assert.deepEqual(lireEntree(null), FILTRES);
  assert.deepEqual(lireEntree({ ecran: "inconnu" }), FILTRES);
  assert.deepEqual(lireEntree("pile"), FILTRES);
});

test("lire une entrée : valeurs gardées, champs manquants complétés", () => {
  assert.deepEqual(lireEntree({ ecran: "recette", parametres: { id: "dal", origine: "pile" }, precedent: "pile" }), {
    ecran: "recette",
    parametres: { id: "dal", origine: "pile" },
    precedent: "pile",
    defilement: 0,
  });
  assert.deepEqual(lireEntree({ ecran: "courses", defilement: 120 }), {
    ecran: "courses",
    parametres: {},
    precedent: null,
    defilement: 120,
  });
});

test("aller vers un autre écran : nouvelle entrée, écran précédent noté", () => {
  const { mode, entree } = prochaineEntree(FILTRES, "pile", {});
  assert.equal(mode, "ajouter");
  assert.deepEqual(entree, { ecran: "pile", parametres: {}, precedent: "filtres", defilement: 0 });
});

test("redessiner le même écran (5 autres idées) : entrée remplacée, précédent gardé", () => {
  const pile = { ecran: "pile", parametres: {}, precedent: "filtres", defilement: 0 };
  const { mode, entree } = prochaineEntree(pile, "pile", {});
  assert.equal(mode, "remplacer");
  assert.equal(entree.precedent, "filtres");
});

test("écran inconnu : Filtres", () => {
  const pile = { ecran: "pile", parametres: {}, precedent: "filtres", defilement: 0 };
  assert.equal(prochaineEntree(pile, "nulle_part", {}).entree.ecran, "filtres");
});

test("retour : par l'historique si l'écran visé est l'entrée précédente", () => {
  const fiche = { ecran: "recette", parametres: { id: "dal" }, precedent: "pile", defilement: 0 };
  assert.equal(retourParHistorique(fiche, "pile"), true);
  assert.equal(retourParHistorique(fiche, "courses"), false);
});

test("retour : sans entrée précédente (premier écran), pas par l'historique", () => {
  const fiche = { ecran: "recette", parametres: { id: "dal" }, precedent: null, defilement: 0 };
  assert.equal(retourParHistorique(fiche, "pile"), false);
});
