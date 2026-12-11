// Tests du stockage local : lecture et écriture toujours protégées.
import { test } from "node:test";
import assert from "node:assert/strict";

import { ecrire, lire } from "../js/stockage.js";

function stockageMemoire() {
  const donnees = new Map();
  return {
    getItem: (cle) => (donnees.has(cle) ? donnees.get(cle) : null),
    setItem: (cle, valeur) => donnees.set(cle, String(valeur)),
  };
}

const stockageEnPanne = {
  getItem: () => {
    throw new Error("accès refusé");
  },
  setItem: () => {
    throw new Error("quota dépassé");
  },
};

test("écrire puis lire une valeur JSON", () => {
  const stockage = stockageMemoire();
  assert.equal(ecrire("filtres", { budgetMax: 3 }, stockage), true);
  assert.deepEqual(lire("filtres", null, stockage), { budgetMax: 3 });
});

test("clé absente : valeur par défaut", () => {
  assert.deepEqual(lire("courses", [], stockageMemoire()), []);
});

test("JSON illisible : valeur par défaut", () => {
  const stockage = stockageMemoire();
  stockage.setItem("panier-proteine:filtres", "{ pas du json");
  assert.equal(lire("filtres", "defaut", stockage), "defaut");
});

test("stockage en panne ou absent : pas d'exception", () => {
  assert.equal(lire("filtres", "defaut", stockageEnPanne), "defaut");
  assert.equal(ecrire("filtres", 1, stockageEnPanne), false);
  assert.equal(lire("filtres", "defaut", undefined), "defaut");
  assert.equal(ecrire("filtres", 1, undefined), false);
});
