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

// --- Publication sous un sous-chemin (GitHub Pages : /panier-proteine-2/) ---

test("aucun chemin absolu : l'appli marche sous un sous-chemin", () => {
  const sources = ["index.html", "sw.js", ...fichiers("js", ".js")];
  const absolu = /(?:href|src)=["']\/|(?:fetch|register|import)\s*\(\s*["']\/|from\s+["']\//;
  for (const chemin of sources) {
    const contenu = readFileSync(join(APP, chemin), "utf8");
    assert.doesNotMatch(contenu, absolu, chemin);
  }
  for (const chemin of fichiersPrecharges()) assert.ok(!chemin.startsWith("/"), `sw.js : ${chemin}`);
});

test("manifest : start_url, scope et icônes relatifs", () => {
  const manifest = JSON.parse(readFileSync(join(APP, "manifest.webmanifest"), "utf8"));
  assert.equal(manifest.start_url, "./");
  assert.equal(manifest.scope, "./");
  for (const icone of manifest.icons) assert.match(icone.src, /^[^/:]+\//, icone.src);
});

test("service worker enregistré par un chemin relatif (scope = dossier de l'appli)", () => {
  const app = readFileSync(join(APP, "js", "app.js"), "utf8");
  assert.match(app, /serviceWorker\.register\("sw\.js"\)/);
});

test("version du cache : marqueur remplacé par le commit au déploiement", () => {
  const source = readFileSync(join(APP, "sw.js"), "utf8");
  assert.equal(source.match(/^const VERSION = "dev";\r?$/gm)?.length, 1);
  assert.match(source, /^const CACHE = `panier-proteine-\$\{VERSION\}`;\r?$/m);
  const workflow = readFileSync(join(APP, "..", ".github", "workflows", "qualite.yml"), "utf8");
  assert.ok(workflow.includes('s/^const VERSION = \\"dev\\";$/'), "remplacement absent du workflow");
});
