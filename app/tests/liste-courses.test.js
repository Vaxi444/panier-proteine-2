// Tests de la liste de courses agrégée et des modes (fonctions pures).
import { test } from "node:test";
import assert from "node:assert/strict";

import { formaterMasseCourses } from "../js/affichage.js";
import { cochesValides, consequenceGarder, listeCourses, modeValide } from "../js/liste-courses.js";

const OEUF = { singulier: "oeuf", pluriel: "oeufs" };
const POIVRON = { singulier: "poivron rouge", pluriel: "poivrons rouges" };

function ligne(id, quantite, autres = {}) {
  return {
    id,
    nom: id.charAt(0).toUpperCase() + id.slice(1),
    quantite,
    unite: "g",
    masse_g: quantite,
    nom_piece: null,
    rayon: "epicerie",
    cout_eur: 0.1,
    placard: false,
    ...autres,
  };
}

const piece = (id, quantite, nomPiece, autres = {}) =>
  ligne(id, quantite, { unite: "piece", masse_g: quantite * 100, nom_piece: nomPiece, rayon: "fruits_legumes", ...autres });

function recette(id, ingredients) {
  return { id, ingredients };
}

const rayon = (liste, nom) => liste.rayons.find((r) => r.rayon === nom);

// --- Grammes arrondis (affichage seulement) ---

test("grammes : arrondi à 5 g sous 100 g, jamais 0", () => {
  assert.equal(formaterMasseCourses(3), "5 g");
  assert.equal(formaterMasseCourses(12), "10 g");
  assert.equal(formaterMasseCourses(13), "15 g");
  assert.equal(formaterMasseCourses(97), "95 g");
  assert.equal(formaterMasseCourses(98), "100 g");
});

test("grammes : arrondi à 10 g à partir de 100 g", () => {
  assert.equal(formaterMasseCourses(104), "100 g");
  assert.equal(formaterMasseCourses(105), "110 g");
  assert.equal(formaterMasseCourses(994), "990 g");
});

test("grammes : en kg avec une décimale au-delà de 1 000 g", () => {
  assert.equal(formaterMasseCourses(996), "1,0 kg");
  assert.equal(formaterMasseCourses(1234), "1,2 kg");
  assert.equal(formaterMasseCourses(2560), "2,6 kg");
});

// --- Agrégation ---

test("somme des quantités d'un même ingrédient, affichage arrondi, coût exact", () => {
  const liste = listeCourses(
    [
      recette("a", [ligne("riz", 52, { cout_eur: 0.13 })]),
      recette("b", [ligne("riz", 61, { cout_eur: 0.16 })]),
    ],
    [],
  );
  assert.deepEqual(rayon(liste, "epicerie").lignes, [
    { id: "riz", libelle: "Riz", quantite: "110 g", achat: null, cout: 0.29, coche: false },
  ]);
  assert.equal(liste.cout.eur, 0.29);
});

test("mesure ménagère de la fiche ignorée : la liste de courses reste en grammes", () => {
  const liste = listeCourses([recette("a", [ligne("parmesan", 10, { mesure: "2 c. à soupe" })])], []);
  assert.equal(rayon(liste, "epicerie").lignes[0].quantite, "10 g");
});

test("pièces : quantité utilisée et nombre entier à acheter", () => {
  const liste = listeCourses(
    [
      recette("a", [piece("poivron", 0.5, POIVRON)]),
      recette("b", [piece("poivron", 0.25, POIVRON)]),
    ],
    [],
  );
  const [poivron] = rayon(liste, "fruits_legumes").lignes;
  assert.equal(poivron.libelle, "3/4 poivron rouge");
  assert.equal(poivron.achat, "(1 à acheter)");
});

test("pièces : rien à ajouter quand la somme est entière", () => {
  const liste = listeCourses(
    [recette("a", [piece("oeuf", 3, OEUF, { rayon: "cremerie" })]), recette("b", [piece("oeuf", 2, OEUF, { rayon: "cremerie" })])],
    [],
  );
  const [oeufs] = rayon(liste, "cremerie").lignes;
  assert.equal(oeufs.libelle, "5 oeufs");
  assert.equal(oeufs.achat, null);
});

const CITRON = { singulier: "citron", pluriel: "citrons" };

test("pièces : 1/3 citron, 1 à acheter", () => {
  const liste = listeCourses([recette("a", [piece("citron", 1 / 3, CITRON)])], []);
  const [citron] = rayon(liste, "fruits_legumes").lignes;
  assert.equal(citron.libelle, "1/3 citron");
  assert.equal(citron.achat, "(1 à acheter)");
});

test("pièces : trois tiers font un citron, rien à ajouter", () => {
  const liste = listeCourses(
    ["a", "b", "c"].map((id) => recette(id, [piece("citron", 1 / 3, CITRON)])),
    [],
  );
  const [citron] = rayon(liste, "fruits_legumes").lignes;
  assert.equal(citron.libelle, "1 citron");
  assert.equal(citron.achat, null);
});

test("pièces : somme à peine au-dessus d'un entier sans pièce de trop", () => {
  const liste = listeCourses([recette("a", [piece("citron", 2.0000000001, CITRON)])], []);
  const [citron] = rayon(liste, "fruits_legumes").lignes;
  assert.equal(citron.libelle, "2 citrons");
  assert.equal(citron.achat, null);
});

test("pièces : 1 1/2 à arrondir à 2 à acheter", () => {
  const liste = listeCourses([recette("a", [piece("poivron", 1.5, POIVRON)])], []);
  assert.equal(rayon(liste, "fruits_legumes").lignes[0].achat, "(2 à acheter)");
});

test("unités mélangées pour un ingrédient : somme des masses en grammes", () => {
  const liste = listeCourses(
    [recette("a", [piece("tomate", 1, { singulier: "tomate", pluriel: "tomates" })]), recette("b", [ligne("tomate", 80, { rayon: "fruits_legumes" })])],
    [],
  );
  const [tomate] = rayon(liste, "fruits_legumes").lignes;
  assert.equal(tomate.quantite, "180 g");
  assert.equal(tomate.achat, null);
});

test("rayons dans l'ordre du magasin, lignes par nom, eau exclue", () => {
  const liste = listeCourses(
    [
      recette("a", [
        ligne("riz", 50),
        ligne("eau", 300, { rayon: "aucun", cout_eur: 0 }),
        ligne("saumon", 120, { rayon: "poissonnerie" }),
        ligne("carotte", 80, { rayon: "fruits_legumes" }),
        ligne("ail", 5, { rayon: "fruits_legumes" }),
      ]),
    ],
    [],
  );
  assert.deepEqual(
    liste.rayons.map((r) => [r.libelle, r.lignes.map((l) => l.id)]),
    [
      ["Fruits et légumes", ["ail", "carotte"]],
      ["Poissonnerie", ["saumon"]],
      ["Épicerie", ["riz"]],
    ],
  );
});

// --- Placard ---

test("placard : section à part, sans quantité, coût compté", () => {
  const liste = listeCourses(
    [
      recette("a", [ligne("riz", 50, { cout_eur: 0.13 }), ligne("sel", 1, { cout_eur: 0.01, placard: true })]),
      recette("b", [ligne("huile", 5, { cout_eur: 0.05, placard: true }), ligne("sel", 0.5, { cout_eur: 0.01, placard: true })]),
    ],
    [],
  );
  assert.deepEqual(liste.placard, [
    { id: "huile", libelle: "Huile", cout: 0.05, coche: false },
    { id: "sel", libelle: "Sel", cout: 0.02, coche: false },
  ]);
  assert.deepEqual(
    liste.rayons.flatMap((r) => r.lignes.map((l) => l.id)),
    ["riz"],
  );
  assert.equal(liste.cout.eur, 0.2);
});

// --- Déjà chez moi et coût des portions ---

test("déjà chez moi : ligne cochée, hors du coût des portions", () => {
  const liste = listeCourses(
    [recette("a", [ligne("riz", 50, { cout_eur: 0.13 }), ligne("sel", 1, { cout_eur: 0.01, placard: true }), ligne("pates", 80, { cout_eur: 0.2 })])],
    ["riz", "sel"],
  );
  assert.equal(rayon(liste, "epicerie").lignes.find((l) => l.id === "riz").coche, true);
  assert.equal(liste.placard[0].coche, true);
  assert.deepEqual(liste.cout, { eur: 0.2, complet: true });
});

test("coût des portions incomplet si une ligne non cochée n'a pas de coût", () => {
  const recettes = [recette("a", [ligne("riz", 50, { cout_eur: 0.13 }), ligne("coriandre", 3, { cout_eur: null })])];
  assert.deepEqual(listeCourses(recettes, []).cout, { eur: 0.13, complet: false });
  // Cochée : son coût manquant ne compte plus.
  assert.deepEqual(listeCourses(recettes, ["coriandre"]).cout, { eur: 0.13, complet: true });
});

test("aucune recette : liste vide, coût nul", () => {
  assert.deepEqual(listeCourses([], []), { rayons: [], placard: [], cout: { eur: 0, complet: true } });
});

// --- Modes ---

test("mode : Ce soir par défaut, valeur inconnue ignorée", () => {
  assert.equal(modeValide(undefined), "ce_soir");
  assert.equal(modeValide("n'importe"), "ce_soir");
  assert.equal(modeValide("courses"), "courses");
  assert.equal(modeValide("ce_soir"), "ce_soir");
});

test("glisser à droite : Ce soir ouvre la fiche, Mes courses ajoute aux courses", () => {
  assert.deepEqual(consequenceGarder("ce_soir"), { ajouterAuxCourses: false, ouvrirFiche: true });
  assert.deepEqual(consequenceGarder("courses"), { ajouterAuxCourses: true, ouvrirFiche: false });
});

test("coches oubliées quand l'ingrédient n'est plus dans la liste", () => {
  const recettes = [recette("a", [ligne("riz", 50), ligne("sel", 1, { placard: true })])];
  assert.deepEqual(cochesValides(["riz", "sel", "saumon"], recettes), ["riz", "sel"]);
  assert.deepEqual(cochesValides(["riz"], []), []);
});

test("lignes triées par nom d'ingrédient, pas par libellé (quantité en tête des pièces)", () => {
  const liste = listeCourses(
    [
      recette("a", [
        piece("oignon", 1, { singulier: "oignon", pluriel: "oignons" }),
        ligne("champignons", 90, { rayon: "fruits_legumes" }),
        piece("ail", 2, { singulier: "gousse d'ail", pluriel: "gousses d'ail" }),
      ]),
    ],
    [],
  );
  assert.deepEqual(
    rayon(liste, "fruits_legumes").lignes.map((l) => l.id),
    ["ail", "champignons", "oignon"],
  );
});
