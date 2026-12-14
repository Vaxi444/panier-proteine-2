// Écrans construits avec un DOM factice : puces cliquables et bien étiquetées.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { installerDomFactice } from "./dom-factice.js";

const conteneur = installerDomFactice();
const { afficherFiltres } = await import("../js/ecrans/filtres.js");
const { afficherRecette } = await import("../js/ecrans/recette.js");
const { afficherCourses } = await import("../js/ecrans/courses.js");
const MENTION = 'Les traces ("peut contenir") ne sont pas prises en compte. Vérifiez toujours les étiquettes des produits.';

const RECETTES = JSON.parse(
  readFileSync(join(dirname(fileURLToPath(import.meta.url)), "..", "data", "recettes.json"), "utf8"),
);

function appFactice() {
  const app = {
    etat: {
      recettes: RECETTES,
      filtres: {
        cuisines: [],
        types: [],
        budgetMax: null,
        tempsMax: null,
        equipement: ["plaques"],
        exclusions: { regimes: [], allergenes: [] },
        mode: "ce_soir",
      },
      frigo: [],
      masquees: [],
    },
    enregistrements: 0,
    enregistrerFiltres() {
      app.enregistrements += 1;
    },
    rafraichir() {
      conteneur.replaceChildren();
      afficherFiltres(conteneur, app);
    },
    aller() {},
    nouvellePile() {},
  };
  return app;
}

function boutons(prefixe) {
  return conteneur
    .descendants()
    .filter((element) => element.balise === "button" && (element.getAttribute("id") ?? "").startsWith(prefixe));
}

test("équipement : chaque puce est cliquable, étiquetée sans valeur parasite", () => {
  const app = appFactice();
  app.rafraichir();
  conteneur.parId("equipement-modifier").declencher("click");
  const puces = boutons("equipement-").filter((b) => b.getAttribute("id") !== "equipement-modifier");
  assert.equal(puces.length, 5);
  for (const puce of puces) {
    assert.ok(puce.ecouteurs.get("click")?.length, `${puce.getAttribute("id")} sans action`);
    assert.match(puce.getAttribute("aria-pressed"), /^(true|false)$/);
    assert.doesNotMatch(puce.textContent, /true|false|undefined/);
  }
  conteneur.parId("equipement-four").declencher("click");
  assert.deepEqual(app.etat.filtres.equipement, ["plaques", "four"]);
  assert.equal(app.enregistrements, 1);
});

test("envie : puces Tout et puces de cuisine cliquables, avec leur compte", () => {
  const app = appFactice();
  app.rafraichir();
  const tout = conteneur.parId("envie-tout-cuisines");
  assert.equal(tout.getAttribute("aria-pressed"), "true");
  assert.ok(tout.ecouteurs.get("click")?.length);
  conteneur.parId("envie-indienne").declencher("click");
  assert.deepEqual(app.etat.filtres.cuisines, ["indienne"]);
});

test("Je ne mange pas : 3 régimes et 14 allergènes, choix mémorisés, mention affichée", () => {
  const app = appFactice();
  app.rafraichir();
  assert.ok(conteneur.textContent.includes(MENTION));
  conteneur.parId("exclusions-modifier").declencher("click");
  const regimes = boutons("exclusion-regime-");
  const allergenes = boutons("exclusion-allergene-");
  assert.equal(regimes.length, 3);
  assert.equal(allergenes.length, 14);
  for (const puce of [...regimes, ...allergenes]) assert.ok(puce.ecouteurs.get("click")?.length);
  conteneur.parId("exclusion-regime-vegetarien").declencher("click");
  conteneur.parId("exclusion-allergene-gluten").declencher("click");
  assert.deepEqual(app.etat.filtres.exclusions, { regimes: ["vegetarien"], allergenes: ["gluten"] });
  assert.equal(app.enregistrements, 2);
  assert.equal(conteneur.parId("exclusion-regime-vegetarien").getAttribute("aria-pressed"), "true");
  // Refermer, puis rouvrir à la fin du test suivant : état du module remis à zéro.
  conteneur.parId("exclusions-modifier").declencher("click");
});

test("Je ne mange pas : les comptes des puces d'envie suivent les exclusions", () => {
  const app = appFactice();
  app.etat.filtres.exclusions = { regimes: ["vegetarien"], allergenes: [] };
  app.etat.filtres.equipement = ["plaques", "four", "micro_ondes", "airfryer", "mixeur"];
  app.rafraichir();
  const vegetariennes = RECETTES.filter((r) => !r.regimes.some((e) => ["viande", "volaille", "porc", "poisson", "fruits_de_mer"].includes(e)));
  assert.ok(conteneur.parId("envie-tout-cuisines").textContent.endsWith(String(vegetariennes.length)));
});

test("fiche : ligne Allergènes et mention sur les étiquettes", () => {
  const recette = RECETTES.find((r) => r.id === "tofu_saute_legumes_riz");
  const app = {
    etat: { parametres: { id: recette.id, origine: "pile" }, courses: [], pile: null },
    recette: (id) => RECETTES.find((r) => r.id === id),
    retour() {},
  };
  conteneur.replaceChildren();
  afficherRecette(conteneur, app);
  assert.ok(conteneur.textContent.includes("Allergènes : gluten, soja"));
  assert.ok(conteneur.textContent.includes(MENTION));
});

test("fiche : étapes avec leur durée et encadré Astuce", () => {
  const base = RECETTES.find((r) => r.id === "tofu_saute_legumes_riz");
  const recette = {
    ...base,
    etapes: [
      { texte: "Cuire le riz 11 min à petits bouillons.", duree_min: 11 },
      { texte: "Pendant ce temps, couper le tofu.", duree_min: null },
    ],
    astuce: "Bien sécher le tofu pour qu'il dore.",
  };
  const app = {
    etat: { parametres: { id: recette.id, origine: "pile" }, courses: [], pile: null },
    recette: () => recette,
    retour() {},
  };
  conteneur.replaceChildren();
  afficherRecette(conteneur, app);
  const etapes = conteneur.descendants().filter((e) => e.className === "etape");
  assert.equal(etapes.length, 2);
  assert.ok(etapes[0].textContent.includes("Cuire le riz 11 min à petits bouillons."));
  const durees = conteneur.descendants().filter((e) => e.className === "etape__duree");
  assert.deepEqual(durees.map((e) => e.textContent), ["11 min"]);
  const astuce = conteneur.descendants().find((e) => e.className === "astuce");
  assert.equal(astuce.textContent, "Astuce : Bien sécher le tofu pour qu'il dore.");
});

test("fiche : pas d'encadré Astuce sans astuce", () => {
  const base = RECETTES.find((r) => r.id === "tofu_saute_legumes_riz");
  const recette = { ...base, astuce: null };
  const app = {
    etat: { parametres: { id: recette.id, origine: "pile" }, courses: [], pile: null },
    recette: () => recette,
    retour() {},
  };
  conteneur.replaceChildren();
  afficherRecette(conteneur, app);
  assert.equal(conteneur.descendants().find((e) => e.className === "astuce"), undefined);
});

// --- Modes et liste de courses ---

test("mode : sélecteur Ce soir / Mes courses en haut des filtres, mémorisé", () => {
  const app = appFactice();
  app.rafraichir();
  const ceSoir = conteneur.parId("mode-ce_soir");
  const courses = conteneur.parId("mode-courses");
  assert.equal(ceSoir.textContent, "Ce soir");
  assert.equal(courses.textContent, "Mes courses");
  assert.equal(ceSoir.getAttribute("aria-pressed"), "true");
  courses.declencher("click");
  assert.equal(app.etat.filtres.mode, "courses");
  assert.equal(app.enregistrements, 1);
  assert.equal(conteneur.parId("mode-courses").getAttribute("aria-pressed"), "true");
});

function appCourses(ids, dejaChezMoi = []) {
  const app = {
    etat: { courses: ids, dejaChezMoi },
    recette: (id) => RECETTES.find((r) => r.id === id),
    basculerDejaChezMoi(id) {
      app.etat.dejaChezMoi = app.etat.dejaChezMoi.includes(id)
        ? app.etat.dejaChezMoi.filter((autre) => autre !== id)
        : [...app.etat.dejaChezMoi, id];
    },
    rafraichir() {
      conteneur.replaceChildren();
      afficherCourses(conteneur, app);
    },
    aller() {},
    retirerDesCourses() {},
  };
  return app;
}

test("courses : ingrédients par rayon, placard à vérifier, coût des portions", () => {
  const app = appCourses(["shakshuka", "omelette_epinards_feta"]);
  app.rafraichir();
  const texte = conteneur.textContent;
  for (const attendu of ["Fruits et légumes", "Crèmerie", "À vérifier dans le placard", "Coût des portions", "6 oeufs", "1/2 poivron rouge (1 à acheter)"]) {
    assert.ok(texte.includes(attendu), attendu);
  }
  assert.ok(!texte.includes("Total estimé"));
  assert.ok(!texte.includes("Eau"));
});

test("courses : cocher déjà chez moi enregistre et retire la ligne du coût", () => {
  const app = appCourses(["shakshuka"]);
  app.rafraichir();
  const total = () => conteneur.parId("cout-portions").textContent;
  const avant = total();
  const case_ = conteneur.parId("deja-oeuf");
  assert.equal(case_.getAttribute("type"), "checkbox");
  case_.declencher("change");
  assert.deepEqual(app.etat.dejaChezMoi, ["oeuf"]);
  assert.notEqual(total(), avant);
  assert.ok(conteneur.parId("deja-oeuf").getAttribute("checked") !== null);
});
