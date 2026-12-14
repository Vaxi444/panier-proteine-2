// Lisibilité (SPEC section 12) : tailles de texte et contraste AA, lus dans style.css.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const CSS = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "..", "style.css"), "utf8");

const TAILLE_MIN_PX = 14;
const TAILLE_MIN_MENTIONS_PX = 13;
const CONTRASTE_MIN = 4.5;

/** Règles CSS : [sélecteur, déclarations], sans les commentaires ni les @font-face. */
function regles() {
  const sansCommentaires = CSS.replace(/\/\*[\s\S]*?\*\//g, "");
  return [...sansCommentaires.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .map(([, selecteur, corps]) => [selecteur.trim(), corps])
    .filter(([selecteur]) => !selecteur.startsWith("@"));
}

function variable(nom) {
  const trouve = CSS.match(new RegExp(`--${nom}:\\s*(#[0-9A-Fa-f]{6})`));
  assert.ok(trouve, `variable --${nom} absente`);
  return trouve[1];
}

function couleur(valeur) {
  return valeur.startsWith("#") ? valeur : variable(valeur);
}

function luminance(hex) {
  const [r, v, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * v + 0.0722 * b;
}

function contraste(a, b) {
  const [claire, sombre] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (claire + 0.05) / (sombre + 0.05);
}

test("texte à 14 px au moins, 13 px pour les mentions légales", () => {
  const trop_petits = [];
  for (const [selecteur, corps] of regles()) {
    for (const [, taille] of corps.matchAll(/font-size:\s*(\d+(?:\.\d+)?)px/g)) {
      const minimum = selecteur === ".mentions" ? TAILLE_MIN_MENTIONS_PX : TAILLE_MIN_PX;
      if (Number(taille) < minimum) trop_petits.push(`${selecteur} : ${taille}px`);
    }
  }
  assert.deepEqual(trop_petits, []);
});

test("hauteur de ligne confortable pour le corps du texte", () => {
  const corps = regles().find(([selecteur]) => selecteur === "html, body")[1];
  const hauteur = Number(corps.match(/line-height:\s*([\d.]+)/)?.[1]);
  assert.ok(hauteur >= 1.4, `line-height ${hauteur}`);
});

// Paires texte / fond utilisées dans l'appli (variables de style.css ou couleurs littérales).
const PAIRES = [
  ["texte", "fond"],
  ["texte", "carte"],
  ["texte-secondaire", "fond"],
  ["texte-secondaire", "carte"],
  ["texte-secondaire", "segment"],
  ["accent", "fond"],
  ["accent", "carte"],
  ["accent-survol", "accent-clair"],
  ["texte", "accent-clair"],
  ["#FFFFFF", "accent"],
  ["#FFFFFF", "accent-survol"],
  ["#FFFFFF", "texte"],
  ["#FFFFFF", "nutri-a"],
  ["texte", "nutri-b"],
  ["texte", "nutri-c"],
  ["texte", "nutri-d"],
  ["#FFFFFF", "nutri-e"],
];

test("contraste AA (4,5:1) pour chaque paire texte / fond", () => {
  const insuffisants = PAIRES.map(([texte, fond]) => [texte, fond, contraste(couleur(texte), couleur(fond))])
    .filter(([, , ratio]) => ratio < CONTRASTE_MIN)
    .map(([texte, fond, ratio]) => `${texte} sur ${fond} : ${ratio.toFixed(2)}`);
  assert.deepEqual(insuffisants, []);
});

test("les couleurs de texte des pastilles Nutri-Score sont celles des paires testées", () => {
  for (const [lettre, texte] of [["a", "#FFFFFF"], ["b", "var(--texte)"], ["c", "var(--texte)"], ["d", "var(--texte)"], ["e", "#FFFFFF"]]) {
    const regle = regles().find(([selecteur]) => selecteur === `.nutri--${lettre}`);
    assert.ok(regle, `.nutri--${lettre}`);
    assert.match(regle[1], new RegExp(`color:\\s*${texte.replace(/[()]/g, "\\$&")}`), `.nutri--${lettre}`);
  }
});
