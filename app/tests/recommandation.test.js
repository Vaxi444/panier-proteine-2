// Tests de la recommandation (fonctions pures). Recettes fictives.
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  BUDGETS,
  ALLERGENES,
  JOUR_MS,
  REGIMES_EXCLUS,
  exclusionsValides,
  composerPile,
  filtrer,
  graineDuJour,
  ingredientsDisponibles,
  melanger,
  pucesEnvie,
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
    sources_proteines: [],
    regimes: [],
    allergenes: [],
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

const GRAINE = "2026-12-04";

const ids = (recettes) => recettes.map((r) => r.id);
const LETTRES = "abcdefghijklmnopqrst".split("");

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
  const tries = trier(recettes, ["oeuf", "epinards"], {}, MAINTENANT, GRAINE);
  assert.deepEqual(ids(tries), ["deux", "un", "zero"]);
});

test("tri : les recettes vues dans les 7 jours passent après, les plus anciennes d'abord", () => {
  const recettes = [recette("a"), recette("b"), recette("c"), recette("d")];
  const historique = {
    a: MAINTENANT - 1 * JOUR_MS,
    b: MAINTENANT - 3 * JOUR_MS,
    d: MAINTENANT - 8 * JOUR_MS, // au-delà de 7 jours : comme jamais vue
  };
  const tries = ids(trier(recettes, [], historique, MAINTENANT, GRAINE));
  // c et d non vues (ordre du mélange), puis b, puis a.
  assert.deepEqual([...tries.slice(0, 2)].sort(), ["c", "d"]);
  assert.deepEqual(tries.slice(2), ["b", "a"]);
});

test("tri : le frigo passe avant l'anti-répétition", () => {
  const recettes = [recette("vue", { ingredients: [{ id: "oeuf" }] }), recette("neuve")];
  const historique = { vue: MAINTENANT - JOUR_MS };
  assert.deepEqual(ids(trier(recettes, ["oeuf"], historique, MAINTENANT, GRAINE)), ["vue", "neuve"]);
});

// --- Mélange du jour : départage des égalités ---

test("graine du jour : date locale AAAA-MM-JJ", () => {
  assert.equal(graineDuJour(new Date(2026, 11, 4, 23, 59).getTime()), "2026-12-04");
  assert.equal(graineDuJour(new Date(2026, 0, 9, 0, 1).getTime()), "2026-01-09");
});

test("mélange : même graine, même ordre ; liste reçue intacte", () => {
  const recettes = LETTRES.map((id) => recette(id));
  const premier = melanger(recettes, GRAINE);
  assert.deepEqual(ids(melanger(recettes, GRAINE)), ids(premier));
  assert.deepEqual([...ids(premier)].sort(), LETTRES);
  assert.deepEqual(ids(recettes), LETTRES);
});

test("mélange : graine différente, ordre différent", () => {
  const recettes = LETTRES.map((id) => recette(id));
  assert.notDeepEqual(ids(melanger(recettes, "2026-12-04")), ids(melanger(recettes, "2026-12-05")));
});

test("mélange : ne dépend pas de l'ordre reçu", () => {
  const recettes = LETTRES.map((id) => recette(id));
  assert.deepEqual(ids(melanger([...recettes].reverse(), GRAINE)), ids(melanger(recettes, GRAINE)));
});

test("tri : à égalité, ordre du mélange du jour (plus l'ordre alphabétique)", () => {
  const recettes = LETTRES.map((id) => recette(id));
  assert.deepEqual(ids(trier(recettes, [], {}, MAINTENANT, GRAINE)), ids(melanger(recettes, GRAINE)));
  assert.notDeepEqual(ids(trier(recettes, [], {}, MAINTENANT, GRAINE)), LETTRES);
});

test("tri : ne modifie pas la liste reçue", () => {
  const recettes = [recette("b"), recette("a")];
  trier(recettes, [], {}, MAINTENANT, GRAINE);
  assert.deepEqual(ids(recettes), ["b", "a"]);
});

// --- Composition diverse de la pile ---

test("pile diverse : pas deux fois la même cuisine si d'autres candidates existent", () => {
  const tries = [
    recette("bowl1", { cuisine: "asiatique" }),
    recette("bowl2", { cuisine: "asiatique" }),
    recette("pates", { cuisine: "italienne" }),
    recette("dal", { cuisine: "indienne" }),
  ];
  assert.deepEqual(ids(composerPile(tries, [], {}, MAINTENANT)), ["bowl1", "pates", "dal", "bowl2"]);
});

test("pile diverse : pas deux fois la même source de protéines si possible", () => {
  const tries = [
    recette("poulet1", { cuisine: "indienne", sources_proteines: ["blanc_poulet"] }),
    recette("poulet2", { cuisine: "italienne", sources_proteines: ["blanc_poulet"] }),
    recette("thon", { cuisine: "mediterraneenne", sources_proteines: ["thon_naturel", "pois_chiches"] }),
    recette("chili", { cuisine: "mexicaine", sources_proteines: ["pois_chiches"] }),
    recette("oeuf", { cuisine: "francaise", sources_proteines: ["oeuf"] }),
  ];
  assert.deepEqual(ids(composerPile(tries, [], {}, MAINTENANT)), [
    "poulet1",
    "thon",
    "oeuf",
    "poulet2",
    "chili",
  ]);
});

test("pile diverse : répétition acceptée quand il n'y a pas d'autre candidate", () => {
  const tries = ["a", "b", "c"].map((id) => recette(id, { sources_proteines: ["oeuf"] }));
  assert.deepEqual(ids(composerPile(tries, [], {}, MAINTENANT)), ["a", "b", "c"]);
});

test("pile diverse : 5 cartes au plus", () => {
  const tries = LETTRES.map((id) => recette(id, { cuisine: id }));
  assert.deepEqual(ids(composerPile(tries, [], {}, MAINTENANT)), ["a", "b", "c", "d", "e"]);
});

test("pile diverse : le frigo reste prioritaire sur la diversité", () => {
  const tries = [
    recette("frigo1", { cuisine: "asiatique", ingredients: [{ id: "oeuf" }] }),
    recette("frigo2", { cuisine: "asiatique", ingredients: [{ id: "oeuf" }] }),
    recette("autre", { cuisine: "italienne" }),
  ];
  assert.deepEqual(ids(composerPile(tries, ["oeuf"], {}, MAINTENANT)), ["frigo1", "frigo2", "autre"]);
});

test("pile diverse : une recette vue récemment ne passe pas devant une recette neuve", () => {
  const tries = [
    recette("neuve1", { cuisine: "asiatique" }),
    recette("neuve2", { cuisine: "asiatique" }),
    recette("vue", { cuisine: "italienne" }),
  ];
  const historique = { vue: MAINTENANT - JOUR_MS };
  assert.deepEqual(ids(composerPile(tries, [], historique, MAINTENANT)), ["neuve1", "neuve2", "vue"]);
});

test("pile diverse : sans champ sources_proteines, seule la cuisine compte", () => {
  const { sources_proteines: _, ...sans } = recette("a");
  const tries = [sans, recette("b", { cuisine: "italienne" })];
  assert.deepEqual(ids(composerPile(tries, [], {}, MAINTENANT)), ["a", "b"]);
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
  assert.equal(resultat.cartes.length, 5);
  assert.equal(new Set(ids(resultat.cartes)).size, 5);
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
  const neuves = ["a", "b", "c", "d", "e", "f", "g"].filter((id) => !ids(premieres.cartes).includes(id));
  assert.deepEqual([...ids(suivantes.cartes).slice(0, 2)].sort(), neuves);
  assert.equal(suivantes.cartes.length, 5);
});

test("proposer : même jour, même pile ; autre jour, autre ordre", () => {
  const recettes = LETTRES.map((id) => recette(id));
  const options = { filtres: FILTRES_VIDES, frigo: [], historique: {}, masquees: [] };
  const jour = new Date(2026, 11, 4, 9, 0).getTime();
  const soir = new Date(2026, 11, 4, 21, 0).getTime();
  const lendemain = new Date(2026, 11, 5, 9, 0).getTime();
  const pile = (maintenant) => ids(proposer(recettes, { ...options, maintenant }).cartes);
  assert.deepEqual(pile(jour), pile(soir));
  assert.notDeepEqual(pile(jour), pile(lendemain));
});

test("proposer : pile diverse, masquées exclues", () => {
  const recettes = [
    recette("bowl_asiatique", { cuisine: "asiatique", sources_proteines: ["saumon"] }),
    recette("wok_asiatique", { cuisine: "asiatique", sources_proteines: ["crevettes"] }),
    recette("riz_asiatique", { cuisine: "asiatique", sources_proteines: ["tofu"] }),
    recette("pates", { cuisine: "italienne", sources_proteines: ["thon_naturel"] }),
    recette("curry", { cuisine: "indienne", sources_proteines: ["blanc_poulet"] }),
    recette("dal", { cuisine: "indienne", sources_proteines: ["lentilles_corail"] }),
    recette("omelette", { cuisine: "francaise", sources_proteines: ["oeuf"] }),
    recette("chili", { cuisine: "mexicaine", sources_proteines: ["lentilles_vertes"] }),
  ];
  for (const jour of [1, 2, 3, 4, 5, 6, 7]) {
    const { cartes: pile } = proposer(recettes, {
      filtres: FILTRES_VIDES,
      frigo: [],
      historique: {},
      masquees: ["dal"],
      maintenant: new Date(2026, 11, jour, 12, 0).getTime(),
    });
    assert.equal(pile.length, 5);
    assert.ok(!ids(pile).includes("dal"));
    const cuisines = pile.map((r) => r.cuisine);
    assert.equal(new Set(cuisines).size, 5, `jour ${jour} : ${cuisines}`);
    const sources = pile.flatMap((r) => r.sources_proteines);
    assert.equal(new Set(sources).size, sources.length, `jour ${jour} : ${sources}`);
  }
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

// --- Puces d'envie : "Tout", nombre de recettes, puces à 0 masquées ---

const ORDRE_CUISINES = ["asiatique", "italienne", "indienne", "francaise"];
const RECETTES_ENVIE = [
  recette("wok", { cuisine: "asiatique", type_plat: "poelee" }),
  recette("bowl", { cuisine: "asiatique", type_plat: "bowl", cout_portion: { eur: 4.5, complet: true } }),
  recette("pates", { cuisine: "italienne", type_plat: "pates" }),
  recette("dal", { cuisine: "indienne", type_plat: "curry" }),
];

test("puces : nombre de recettes par puce, Tout sélectionnée si le groupe est vide", () => {
  const { tout, puces } = pucesEnvie(RECETTES_ENVIE, FILTRES_VIDES, [], "cuisines", ORDRE_CUISINES);
  assert.deepEqual(tout, { compte: 4, active: true });
  assert.deepEqual(puces, [
    { valeur: "asiatique", compte: 2, active: false },
    { valeur: "italienne", compte: 1, active: false },
    { valeur: "indienne", compte: 1, active: false },
  ]);
});

test("puces : une puce choisie désélectionne Tout ; les comptes ne dépendent pas du groupe lui-même", () => {
  const filtres = { ...FILTRES_VIDES, cuisines: ["italienne"] };
  const { tout, puces } = pucesEnvie(RECETTES_ENVIE, filtres, [], "cuisines", ORDRE_CUISINES);
  assert.deepEqual(tout, { compte: 4, active: false });
  assert.deepEqual(
    puces.map((p) => [p.valeur, p.compte, p.active]),
    [
      ["asiatique", 2, false],
      ["italienne", 1, true],
      ["indienne", 1, false],
    ],
  );
});

test("puces : comptes selon les autres filtres (autre groupe, budget, masquées)", () => {
  const filtres = { ...FILTRES_VIDES, types: ["poelee", "bowl", "curry"], budgetMax: 3 };
  const { tout, puces } = pucesEnvie(RECETTES_ENVIE, filtres, ["dal"], "cuisines", ORDRE_CUISINES);
  assert.equal(tout.compte, 1);
  // italienne : type pâtes exclu ; indienne : dal masqué ; asiatique : bowl trop cher.
  assert.deepEqual(puces, [{ valeur: "asiatique", compte: 1, active: false }]);
});

test("puces : une puce à 0 reste visible si elle est sélectionnée", () => {
  const filtres = { ...FILTRES_VIDES, cuisines: ["indienne"] };
  const { puces } = pucesEnvie(RECETTES_ENVIE, filtres, ["dal"], "cuisines", ORDRE_CUISINES);
  assert.deepEqual(
    puces.map((p) => [p.valeur, p.compte, p.active]),
    [
      ["asiatique", 2, false],
      ["italienne", 1, false],
      ["indienne", 0, true],
    ],
  );
});

test("puces : groupe des types de plat, ordre donné, valeurs hors ordre ignorées", () => {
  const { tout, puces } = pucesEnvie(RECETTES_ENVIE, FILTRES_VIDES, [], "types", ["curry", "poelee", "bowl"]);
  assert.equal(tout.compte, 4);
  assert.deepEqual(
    puces.map((p) => p.valeur),
    ["curry", "poelee", "bowl"],
  );
});

// --- "Je ne mange pas" : exclusion stricte par régime et allergène ---

const ETIQUETTES_REGIME = ["viande", "volaille", "porc", "poisson", "fruits_de_mer", "oeuf", "produit_laitier"];
// Une recette par étiquette de régime, plus une recette sans étiquette.
const PAR_REGIME = [
  ...ETIQUETTES_REGIME.map((etiquette) => recette(etiquette, { regimes: [etiquette], allergenes: [] })),
  recette("vegetale", { regimes: [], allergenes: [] }),
];
const avecExclusions = (regimes, allergenes = []) => ({ ...FILTRES_VIDES, exclusions: { regimes, allergenes } });

test("régimes proposés : végétarien, sans porc, sans poisson ni fruits de mer", () => {
  assert.deepEqual(Object.keys(REGIMES_EXCLUS).sort(), ["sans_poisson_fruits_de_mer", "sans_porc", "vegetarien"]);
});

for (const [regime, interdits] of [
  ["vegetarien", ["viande", "volaille", "porc", "poisson", "fruits_de_mer"]],
  ["sans_porc", ["porc"]],
  ["sans_poisson_fruits_de_mer", ["poisson", "fruits_de_mer"]],
]) {
  test(`régime ${regime} : exclut exactement ${interdits.join(", ")}`, () => {
    const restantes = ids(filtrer(PAR_REGIME, avecExclusions([regime])));
    const attendues = ids(PAR_REGIME).filter((id) => !interdits.includes(id));
    assert.deepEqual(restantes, attendues);
  });
}

test("végétarien : oeufs et produits laitiers gardés (fromages comptés végétariens)", () => {
  const restantes = ids(filtrer(PAR_REGIME, avecExclusions(["vegetarien"])));
  assert.ok(restantes.includes("oeuf") && restantes.includes("produit_laitier"));
});

test("les 14 allergènes du règlement 1169/2011", () => {
  assert.deepEqual([...ALLERGENES].sort(), [
    "arachides",
    "celeri",
    "crustaces",
    "fruits_a_coque",
    "gluten",
    "lait",
    "lupin",
    "mollusques",
    "moutarde",
    "oeufs",
    "poissons",
    "sesame",
    "soja",
    "sulfites",
  ]);
});

const PAR_ALLERGENE = [
  ...ALLERGENES.map((allergene) => recette(allergene, { regimes: [], allergenes: [allergene] })),
  recette("deux", { regimes: [], allergenes: ["gluten", "soja"] }),
  recette("aucun", { regimes: [], allergenes: [] }),
];

for (const allergene of ALLERGENES) {
  test(`allergène ${allergene} : exclut exactement les recettes qui le contiennent`, () => {
    const restantes = ids(filtrer(PAR_ALLERGENE, avecExclusions([], [allergene])));
    const attendues = ids(PAR_ALLERGENE).filter((id) => id !== allergene && !(id === "deux" && ["gluten", "soja"].includes(allergene)));
    assert.deepEqual(restantes, attendues);
  });
}

test("exclusions cumulées : régime et plusieurs allergènes", () => {
  const recettes = [...PAR_REGIME, ...PAR_ALLERGENE];
  const restantes = ids(filtrer(recettes, avecExclusions(["vegetarien"], ["gluten", "lait"])));
  for (const id of ["viande", "volaille", "porc", "poisson", "fruits_de_mer", "gluten", "lait", "deux"]) {
    assert.ok(!restantes.includes(id), id);
  }
  assert.ok(restantes.includes("vegetale") && restantes.includes("aucun") && restantes.includes("soja"));
});

test("exclusion stricte : recette sans étiquettes connues exclue dès qu'une exclusion est active", () => {
  const { regimes: _r, allergenes: _a, ...inconnue } = recette("inconnue");
  assert.deepEqual(ids(filtrer([inconnue], avecExclusions([], ["lupin"]))), []);
  assert.deepEqual(ids(filtrer([inconnue], FILTRES_VIDES)), ["inconnue"]);
});

test("exclusions : comptes des puces et pile en tiennent compte", () => {
  const recettes = [
    recette("poulet", { cuisine: "indienne", regimes: ["volaille"], allergenes: [] }),
    recette("dal", { cuisine: "indienne", regimes: [], allergenes: ["moutarde"] }),
    recette("tofu", { cuisine: "asiatique", regimes: [], allergenes: ["soja"] }),
  ];
  const filtres = avecExclusions(["vegetarien"], ["soja"]);
  const { tout, puces } = pucesEnvie(recettes, filtres, [], "cuisines", ["asiatique", "indienne"]);
  assert.equal(tout.compte, 1);
  assert.deepEqual(puces, [{ valeur: "indienne", compte: 1, active: false }]);
  const { cartes } = proposer(recettes, { filtres, frigo: [], historique: {}, masquees: [], maintenant: MAINTENANT });
  assert.deepEqual(ids(cartes), ["dal"]);
});

test("réglage stocké : valeurs inconnues ignorées, forme invalide = aucune exclusion", () => {
  assert.deepEqual(exclusionsValides({ regimes: ["vegetarien", "vegetalien"], allergenes: ["gluten", "miel", 3] }), {
    regimes: ["vegetarien"],
    allergenes: ["gluten"],
  });
  for (const brut of [null, "gluten", [], { regimes: "vegetarien" }, 42]) {
    assert.deepEqual(exclusionsValides(brut), { regimes: [], allergenes: [] }, JSON.stringify(brut));
  }
});

test("budget par portion : 3, 4 ou 5 euros, ou sans limite", () => {
  assert.deepEqual(BUDGETS, [3, 4, 5, null]);
});
