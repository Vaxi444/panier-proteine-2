// Écrans construits avec un DOM factice : puces cliquables et bien étiquetées.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { installerDomFactice } from "./dom-factice.js";

const conteneur = installerDomFactice();
const { afficherFiltres } = await import("../js/ecrans/filtres.js");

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
