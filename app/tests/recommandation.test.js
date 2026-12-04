// Tests de la recommandation (fonctions pures). Recettes fictives.
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  JOUR_MS,
  filtrer,
  ingredientsDisponibles,
  marquerVues,
  proposer,
  purgerHistorique,
  trier,
} from "../js/recommandation.js";

const MAINTENANT = Date.UTC(2026, 11, 4, 18, 0);

function recette(id, autres = {}) {
  return {
    id,
    nom: `Recette ${id}`,
    cuisine: "francaise",
    type_plat: "poelee",
    temps_total_min: 20,
    equipement: ["plaques"],
    ingredients: [{ id: "riz", nom: "Riz basmati sec" }],
    cout_portion: { eur: 2.0, complet: true },
    ...autres,
  };
}

const FILTRES_VIDES = {
  cuisines: [],
  types: [],
  budgetMax: null,
  tempsMax: null,
  equipement: ["plaques", "four", "micro_ondes", "airfryer", "mixeur"],
};

const ids = (recettes) => recettes.map((r) => r.id);

// --- Envie : ET entre groupes, OU dans un groupe, groupe vide = pas de filtre ---

test("envie : groupes vides, aucun filtre", () => {
  const recettes = [recette("a", { cuisine: "asiatique" }), recette("b", { type_plat: "soupe" })];
  assert.deepEqual(ids(filtrer(recettes, FILTRES_VIDES)), ["a", "b"]);
});

test("envie : OU à l'intérieur d'un groupe", () => {
  const recettes = [
    recette("a", { cuisine: "asiatique" }),
    recette("b", { cuisine: "indienne" }),
    recette("c", { cuisine: "italienne" }),
  ];
  const filtres = { ...FILTRES_VIDES, cuisines: ["asiatique", "indienne"] };
  assert.deepEqual(ids(filtrer(recettes, filtres)), ["a", "b"]);
});

test("envie : ET entre cuisines et types de plat", () => {
  const recettes = [
    recette("soupe_asiatique", { cuisine: "asiatique", type_plat: "soupe" }),
    recette("wok_asiatique", { cuisine: "asiatique", type_plat: "poelee" }),
    recette("soupe_francaise", { cuisine: "francaise", type_plat: "soupe" }),
  ];
  const filtres = { ...FILTRES_VIDES, cuisines: ["asiatique"], types: ["soupe"] };
  assert.deepEqual(ids(filtrer(recettes, filtres)), ["soupe_asiatique"]);
});

// --- Budget, temps, équipement, recettes masquées ---

test("budget : plafond inclus, coût incomplet exclu", () => {
  const recettes = [
    recette("a", { cout_portion: { eur: 2.5, complet: true } }),
    recette("b", { cout_portion: { eur: 2.51, complet: true } }),
    recette("c", { cout_portion: { eur: 1.0, complet: false } }),
  ];
  assert.deepEqual(ids(filtrer(recettes, { ...FILTRES_VIDES, budgetMax: 2.5 })), ["a"]);
});

test("budget libre : coût incomplet accepté", () => {
  const recettes = [recette("c", { cout_portion: { eur: 1.0, complet: false } })];
  assert.deepEqual(ids(filtrer(recettes, FILTRES_VIDES)), ["c"]);
});

test("temps : plafond inclus", () => {
  const recettes = [recette("a", { temps_total_min: 30 }), recette("b", { temps_total_min: 35 })];
  assert.deepEqual(ids(filtrer(recettes, { ...FILTRES_VIDES, tempsMax: 30 })), ["a"]);
});

test("équipement : tout l'équipement de la recette doit être disponible", () => {
  const recettes = [
    recette("plaques", { equipement: ["plaques"] }),
    recette("four", { equipement: ["four"] }),
    recette("rien", { equipement: [] }),
  ];
  const filtres = { ...FILTRES_VIDES, equipement: ["plaques"] };
  assert.deepEqual(ids(filtrer(recettes, filtres)), ["plaques", "rien"]);
});

test("recettes masquées exclues", () => {
  const recettes = [recette("a"), recette("b")];
  assert.deepEqual(ids(filtrer(recettes, FILTRES_VIDES, ["a"])), ["b"]);
});

// --- Tri : frigo, puis non vues récemment, puis id ---

test("tri : plus d'ingrédients du frigo d'abord", () => {
  const recettes = [
    recette("un", { ingredients: [{ id: "oeuf" }, { id: "riz" }] }),
    recette("deux", { ingredients: [{ id: "oeuf" }, { id: "epinards" }] }),
    recette("zero", { ingredients: [{ id: "tofu" }] }),
  ];
  const tries = trier(recettes, ["oeuf", "epinards"], {}, MAINTENANT);
  assert.deepEqual(ids(tries), ["deux", "un", "zero"]);
});

test("tri : les recettes vues dans les 7 jours passent après, les plus anciennes d'abord", () => {
  const recettes = [recette("a"), recette("b"), recette("c"), recette("d")];
  const historique = {
    a: MAINTENANT - 1 * JOUR_MS,
    b: MAINTENANT - 3 * JOUR_MS,
    d: MAINTENANT - 8 * JOUR_MS, // au-delà de 7 jours : comme jamais vue
  };
  assert.deepEqual(ids(trier(recettes, [], historique, MAINTENANT)), ["c", "d", "b", "a"]);
});

test("tri : le frigo passe avant l'anti-répétition", () => {
  const recettes = [recette("vue", { ingredients: [{ id: "oeuf" }] }), recette("neuve")];
  const historique = { vue: MAINTENANT - JOUR_MS };
  assert.deepEqual(ids(trier(recettes, ["oeuf"], historique, MAINTENANT)), ["vue", "neuve"]);
});

test("tri déterministe : à égalité, ordre des identifiants", () => {
  const recettes = [recette("c"), recette("a"), recette("b")];
  assert.deepEqual(ids(trier(recettes, [], {}, MAINTENANT)), ["a", "b", "c"]);
});

test("tri : ne modifie pas la liste reçue", () => {
  const recettes = [recette("b"), recette("a")];
  trier(recettes, [], {}, MAINTENANT);
  assert.deepEqual(ids(recettes), ["b", "a"]);
});

// --- Historique ---

test("purger : retire les vues de plus de 7 jours", () => {
  const historique = { a: MAINTENANT - 2 * JOUR_MS, b: MAINTENANT - 7 * JOUR_MS - 1 };
  assert.deepEqual(purgerHistorique(historique, MAINTENANT), { a: MAINTENANT - 2 * JOUR_MS });
});

test("marquer comme vues : nouvelle date, sans modifier l'original", () => {
  const historique = { a: 1 };
  const nouveau = marquerVues(historique, ["a", "b"], MAINTENANT);
  assert.deepEqual(nouveau, { a: MAINTENANT, b: MAINTENANT });
  assert.deepEqual(historique, { a: 1 });
});

// --- Proposition de 5 cartes ---

test("proposer : 5 cartes au plus, avec le total des recettes possibles", () => {
  const recettes = ["a", "b", "c", "d", "e", "f", "g"].map((id) => recette(id));
  const resultat = proposer(recettes, {
    filtres: FILTRES_VIDES,
    frigo: [],
    historique: {},
    masquees: [],
    maintenant: MAINTENANT,
  });
  assert.deepEqual(ids(resultat.cartes), ["a", "b", "c", "d", "e"]);
  assert.equal(resultat.total, 7);
});

test("proposer : moins de 5 résultats, rien n'est inventé", () => {
  const recettes = [recette("a", { cuisine: "asiatique" }), recette("b")];
  const resultat = proposer(recettes, {
    filtres: { ...FILTRES_VIDES, cuisines: ["asiatique"] },
    frigo: [],
    historique: {},
    masquees: [],
    maintenant: MAINTENANT,
  });
  assert.deepEqual(ids(resultat.cartes), ["a"]);
  assert.equal(resultat.total, 1);
});

test("proposer : 5 autres idées après avoir vu les 5 premières", () => {
  const recettes = ["a", "b", "c", "d", "e", "f", "g"].map((id) => recette(id));
  const options = { filtres: FILTRES_VIDES, frigo: [], masquees: [], maintenant: MAINTENANT };
  const premieres = proposer(recettes, { ...options, historique: {} });
  const historique = marquerVues({}, ids(premieres.cartes), MAINTENANT);
  const suivantes = proposer(recettes, { ...options, historique });
  assert.deepEqual(ids(suivantes.cartes), ["f", "g", "a", "b", "c"]);
});

// --- Ingrédients proposés pour le frigo ---

test("ingrédients disponibles : uniques, triés par nom", () => {
  const recettes = [
    recette("a", {
      ingredients: [
        { id: "riz", nom: "Riz basmati sec" },
        { id: "oeuf", nom: "Oeuf" },
      ],
    }),
    recette("b", {
      ingredients: [
        { id: "oeuf", nom: "Oeuf" },
        { id: "epinards_surgeles", nom: "Épinards surgelés" },
      ],
    }),
  ];
  assert.deepEqual(ingredientsDisponibles(recettes), [
    { id: "epinards_surgeles", nom: "Épinards surgelés" },
    { id: "oeuf", nom: "Oeuf" },
    { id: "riz", nom: "Riz basmati sec" },
  ]);
});
