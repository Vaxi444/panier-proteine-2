// Cohérence de la PWA : le service worker pré-charge tous les fichiers de l'appli,
// et le manifest pointe vers des icônes qui existent.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const APP = join(dirname(fileURLToPath(import.meta.url)), "..");

function fichiersPrecharges() {
  const source = readFileSync(join(APP, "sw.js"), "utf8");
  const liste = source.match(/const FICHIERS = \[([\s\S]*?)\];/)[1];
  return [...liste.matchAll(/"([^"]+)"/g)].map((m) => m[1]);
}

function fichiers(dossier, extension) {
  return readdirSync(join(APP, dossier), { recursive: true })
    .filter((nom) => nom.endsWith(extension))
    .map((nom) => relative(APP, join(APP, dossier, nom)).replaceAll("\\", "/"));
}

test("chaque fichier pré-chargé existe", () => {
  for (const chemin of fichiersPrecharges().filter((c) => c !== "./")) {
    assert.ok(existsSync(join(APP, chemin)), chemin);
  }
});

test("tous les modules, polices et icônes sont pré-chargés (hors ligne)", () => {
  const precharges = new Set(fichiersPrecharges());
  const attendus = [...fichiers("js", ".js"), ...fichiers("fonts", ".woff2"), ...fichiers("icones", ".png")];
  for (const chemin of attendus) assert.ok(precharges.has(chemin), `${chemin} absent de sw.js`);
});

test("les icônes du manifest existent", () => {
  const manifest = JSON.parse(readFileSync(join(APP, "manifest.webmanifest"), "utf8"));
  assert.ok(manifest.icons.length > 0);
  for (const icone of manifest.icons) assert.ok(existsSync(join(APP, icone.src)), icone.src);
});
