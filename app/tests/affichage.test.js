// Tests des fonctions d'affichage (pures).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  MENTION_ETIQUETTES,
  classeBandeau,
  ligneAllergenes,
  resumeExclusions,
  defilementPourVoir,
  formaterPrix,
  formaterProteines,
  jourDuSoir,
  libelleBilan,
  libelleBilanCeSoir,
  ligneIngredient,
  resumeFiltres,
} from "../js/affichage.js";

const OEUF = { singulier: "oeuf", pluriel: "oeufs" };
const POIVRON = { singulier: "poivron rouge", pluriel: "poivrons rouges" };
const AIL = { singulier: "gousse d'ail", pluriel: "gousses d'ail" };

function piece(quantite, nomPiece) {
  return { nom: "Nom du référentiel", quantite, unite: "piece", nom_piece: nomPiece };
}

test("pièces : pluriel à partir de 2", () => {
  assert.deepEqual(ligneIngredient(piece(3, OEUF)), { libelle: "3 oeufs", quantite: "" });
  assert.deepEqual(ligneIngredient(piece(2, OEUF)), { libelle: "2 oeufs", quantite: "" });
  assert.deepEqual(ligneIngredient(piece(1, AIL)), { libelle: "1 gousse d'ail", quantite: "" });
});

test("pièces : demi et quart avec une barre oblique simple, au singulier", () => {
  assert.equal(ligneIngredient(piece(0.5, POIVRON)).libelle, "1/2 poivron rouge");
  assert.equal(ligneIngredient(piece(0.25, OEUF)).libelle, "1/4 oeuf");
  assert.equal(ligneIngredient(piece(0.75, OEUF)).libelle, "3/4 oeuf");
});

test("pièces : tiers (exportés exacts par le pipeline)", () => {
  const CITRON = { singulier: "citron", pluriel: "citrons" };
  assert.equal(ligneIngredient(piece(1 / 3, CITRON)).libelle, "1/3 citron");
  assert.equal(ligneIngredient(piece(2 / 3, CITRON)).libelle, "2/3 citron");
  assert.equal(ligneIngredient(piece(4 / 3, CITRON)).libelle, "1 1/3 citron");
  assert.equal(ligneIngredient(piece(7 / 3, CITRON)).libelle, "2 1/3 citrons");
});

test("pièces : somme de tiers presque entière lue comme entière", () => {
  const CITRON = { singulier: "citron", pluriel: "citrons" };
  assert.equal(ligneIngredient(piece(0.1 + 0.2 + 0.7, CITRON)).libelle, "1 citron");
  assert.equal(ligneIngredient(piece(1.9999999999, CITRON)).libelle, "2 citrons");
});

test("pièces : une pièce et demie", () => {
  assert.equal(ligneIngredient(piece(1.5, POIVRON)).libelle, "1 1/2 poivron rouge");
  assert.equal(ligneIngredient(piece(2.5, OEUF)).libelle, "2 1/2 oeufs");
});

test("pièces sans nom de pièce : nom du référentiel en repli", () => {
  assert.deepEqual(ligneIngredient(piece(2, null)), {
    libelle: "Nom du référentiel",
    quantite: "2",
  });
});

test("grammes : nom et quantité arrondie", () => {
  const riz = { nom: "Riz basmati sec", quantite: 50, unite: "g", nom_piece: null };
  assert.deepEqual(ligneIngredient(riz), { libelle: "Riz basmati sec", quantite: "50 g" });
  const sel = { nom: "Sel", quantite: 0.5, unite: "g", nom_piece: null };
  assert.equal(ligneIngredient(sel).quantite, "0,5 g");
});

test("prix en euros, virgule décimale", () => {
  assert.equal(formaterPrix(1.9), "1,90 €");
  assert.equal(formaterPrix(2.456), "2,46 €");
});

test("protéines arrondies au gramme", () => {
  assert.equal(formaterProteines(26.5), "27 g");
  assert.equal(formaterProteines(21.4), "21 g");
});

test("résumé des filtres", () => {
  const filtres = {
    cuisines: ["asiatique"],
    types: ["soupe"],
    budgetMax: 3,
    tempsMax: 30,
  };
  assert.equal(resumeFiltres(filtres), "Asiatique · Soupe · 3 € max · 30 min");
  assert.equal(resumeFiltres({ cuisines: [], types: [], budgetMax: 2.5, tempsMax: null }), "2,50 € max");
  assert.equal(
    resumeFiltres({ cuisines: [], types: [], budgetMax: null, tempsMax: null }),
    "Toutes les recettes",
  );
});

test("jour du soir", () => {
  assert.equal(jourDuSoir(new Date(2026, 11, 7)), "Lundi soir");
  assert.equal(jourDuSoir(new Date(2026, 11, 6)), "Dimanche soir");
});

test("bilan des recettes gardées", () => {
  assert.equal(libelleBilan(0), "Aucune recette gardée");
  assert.equal(libelleBilan(1), "1 recette gardée");
  assert.equal(libelleBilan(3), "3 recettes gardées");
});

test("bandeau de la carte : réduit tant que la recette n'a pas de photo", () => {
  assert.equal(classeBandeau({ id: "dal" }), "carte__bandeau carte__bandeau--sans-photo");
  assert.equal(classeBandeau({ id: "dal", photo: null }), "carte__bandeau carte__bandeau--sans-photo");
  assert.equal(classeBandeau({ id: "dal", photo: { fichier: "photos/dal.webp" } }), "carte__bandeau");
});

// Rangée de 300 px, marges 20 px à gauche et 48 px à droite (fondu).
const RANGEE = { largeur: 300, margeGauche: 20, margeDroite: 48 };

test("défilement : puce déjà entièrement visible, rien ne bouge", () => {
  assert.equal(defilementPourVoir({ debut: 40, fin: 120 }, { ...RANGEE, defilement: 0 }), 0);
  assert.equal(defilementPourVoir({ debut: 140, fin: 220 }, { ...RANGEE, defilement: 30 }), 30);
});

test("défilement : puce cachée à droite, amenée juste avant le fondu", () => {
  // fin 400 doit finir à 300 - 48 = 252 px du bord visible : défilement 148.
  assert.equal(defilementPourVoir({ debut: 320, fin: 400 }, { ...RANGEE, defilement: 0 }), 148);
});

test("défilement : puce cachée à gauche, amenée après la marge gauche", () => {
  assert.equal(defilementPourVoir({ debut: 60, fin: 140 }, { ...RANGEE, defilement: 200 }), 40);
});

test("défilement : jamais négatif", () => {
  assert.equal(defilementPourVoir({ debut: 10, fin: 90 }, { ...RANGEE, defilement: 100 }), 0);
});

// --- "Je ne mange pas" et allergènes ---

test("mention sur les étiquettes, texte exact", () => {
  assert.equal(
    MENTION_ETIQUETTES,
    'Les traces ("peut contenir") ne sont pas prises en compte. Vérifiez toujours les étiquettes des produits.',
  );
});

test("ligne Allergènes de la fiche", () => {
  assert.equal(ligneAllergenes(["gluten", "soja"]), "Allergènes : gluten, soja");
  assert.equal(ligneAllergenes(["fruits_a_coque", "celeri"]), "Allergènes : fruits à coque, céleri");
  assert.equal(ligneAllergenes([]), "Allergènes : aucun des 14 allergènes réglementaires");
  assert.equal(ligneAllergenes(undefined), "Allergènes : non renseignés");
});

test("résumé du réglage Je ne mange pas", () => {
  assert.equal(resumeExclusions({ regimes: [], allergenes: [] }), "Rien d'exclu");
  assert.equal(resumeExclusions({ regimes: ["vegetarien"], allergenes: [] }), "Végétarien");
  assert.equal(
    resumeExclusions({ regimes: ["sans_porc", "vegetarien"], allergenes: ["lait", "gluten"] }),
    "Végétarien, sans porc ; sans gluten, sans lait",
  );
  assert.equal(resumeExclusions({ regimes: [], allergenes: ["sesame"] }), "Sans sésame");
});

test("bilan du mode Ce soir", () => {
  assert.equal(libelleBilanCeSoir(0), "Aucune recette choisie");
  assert.equal(libelleBilanCeSoir(1), "1 recette choisie");
  assert.equal(libelleBilanCeSoir(3), "3 recettes choisies");
});

test("résumé des filtres : mode en tête quand il est connu", () => {
  const base = { cuisines: ["asiatique"], types: [], budgetMax: null, tempsMax: null };
  assert.equal(resumeFiltres({ ...base, mode: "ce_soir" }), "Ce soir · Asiatique");
  assert.equal(resumeFiltres({ ...base, mode: "courses" }), "Mes courses · Asiatique");
  assert.equal(resumeFiltres({ cuisines: [], types: [], budgetMax: null, tempsMax: null, mode: "ce_soir" }), "Ce soir · Toutes les recettes");
});

test("fiche : petite quantité en mesure ménagère, grammes sinon", () => {
  const cumin = { nom: "Cumin moulu", quantite: 2, unite: "g", mesure: "1 c. à café" };
  assert.deepEqual(ligneIngredient(cumin), { libelle: "Cumin moulu", quantite: "1 c. à café" });
  const riz = { nom: "Riz basmati", quantite: 60, unite: "g", mesure: null };
  assert.deepEqual(ligneIngredient(riz), { libelle: "Riz basmati", quantite: "60 g" });
});
