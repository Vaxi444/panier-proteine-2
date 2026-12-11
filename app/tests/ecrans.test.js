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
