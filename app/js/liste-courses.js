// Liste de courses agrégée et modes de la pile : fonctions pures, sans accès au DOM.
// Règles (SPEC section 12) :
// - quantités additionnées par ingrédient sur les recettes gardées ; même unité partout :
//   unité gardée (pièces : quantité utilisée et nombre entier à acheter), sinon somme des
//   masses en grammes ; grammes arrondis à l'affichage seulement ;
// - groupées par rayon dans l'ordre du magasin, par nom dans un rayon ; eau exclue ;
// - fond de placard (champ `placard` du référentiel) : section à part, sans quantité ;
// - "déjà chez moi" : ligne cochée, hors du coût des portions ; coût des portions =
//   somme des coûts des lignes non cochées, incomplet si l'un d'eux manque.

import { formaterMasseCourses, ligneIngredient, quantiteNette } from "./affichage.js";

export const MODES = ["ce_soir", "courses"];

/** Mode mémorisé, "ce_soir" par défaut. */
export function modeValide(brut) {
  return MODES.includes(brut) ? brut : "ce_soir";
}

/** Effet d'un glissement à droite (ou du bouton ✓) selon le mode. */
export function consequenceGarder(mode) {
  return mode === "courses"
    ? { ajouterAuxCourses: true, ouvrirFiche: false }
    : { ajouterAuxCourses: false, ouvrirFiche: true };
}

export const RAYONS = {
  fruits_legumes: "Fruits et légumes",
  boucherie: "Boucherie",
  poissonnerie: "Poissonnerie",
  cremerie: "Crèmerie",
  epicerie: "Épicerie",
  conserves: "Conserves",
  surgeles: "Surgelés",
  boulangerie: "Boulangerie",
};

const centimes = (eur) => Math.round(eur * 100) / 100;

/** Lignes d'un même ingrédient additionnées. */
function agreger(recettes) {
  const parId = new Map();
  for (const recette of recettes) {
    for (const ligne of recette.ingredients) {
      if (ligne.rayon === "aucun") continue;
      const cumul = parId.get(ligne.id) ?? { ...ligne, quantite: 0, masse_g: 0, cout_eur: 0, unites: new Set() };
      cumul.quantite += ligne.quantite;
      cumul.masse_g += ligne.masse_g ?? 0;
      cumul.cout_eur = cumul.cout_eur === null || ligne.cout_eur === null ? null : cumul.cout_eur + ligne.cout_eur;
      cumul.unites.add(ligne.unite);
      parId.set(ligne.id, cumul);
    }
  }
  return [...parId.values()];
}

function ligneAchat(cumul, coche) {
  const cout = cumul.cout_eur === null ? null : centimes(cumul.cout_eur);
  if (cumul.unites.size === 1 && cumul.unite === "piece") {
    const { libelle, quantite: texte } = ligneIngredient(cumul);
    const quantite = quantiteNette(cumul.quantite);
    const achat = Number.isInteger(quantite) ? null : `(${Math.ceil(quantite)} à acheter)`;
    return { id: cumul.id, libelle, quantite: texte || null, achat, cout, coche };
  }
  const masse = cumul.unites.size === 1 ? cumul.quantite : cumul.masse_g;
  return { id: cumul.id, libelle: cumul.nom, quantite: formaterMasseCourses(masse), achat: null, cout, coche };
}

const parNom = (a, b) => a.nom.localeCompare(b.nom, "fr");

/** Coches "déjà chez moi" encore utiles : ingrédients présents dans les recettes. */
export function cochesValides(dejaChezMoi, recettes) {
  const presents = new Set(recettes.flatMap((recette) => recette.ingredients.map((ligne) => ligne.id)));
  return dejaChezMoi.filter((id) => presents.has(id));
}

/** Liste de courses des recettes gardées ; `dejaChezMoi` : ids cochés. */
export function listeCourses(recettes, dejaChezMoi) {
  const coches = new Set(dejaChezMoi);
  const cumuls = agreger(recettes);
  const rayons = Object.entries(RAYONS)
    .map(([rayon, libelle]) => ({
      rayon,
      libelle,
      lignes: cumuls
        .filter((c) => !c.placard && c.rayon === rayon)
        .sort(parNom)
        .map((c) => ligneAchat(c, coches.has(c.id))),
    }))
    .filter((r) => r.lignes.length > 0);
  const placard = cumuls
    .filter((c) => c.placard)
    .sort(parNom)
    .map((c) => ({ id: c.id, libelle: c.nom, cout: c.cout_eur === null ? null : centimes(c.cout_eur), coche: coches.has(c.id) }));
  const aPayer = [...rayons.flatMap((r) => r.lignes), ...placard].filter((l) => !l.coche);
  return {
    rayons,
    placard,
    cout: {
      eur: centimes(aPayer.reduce((somme, l) => somme + (l.cout ?? 0), 0)),
      complet: aPayer.every((l) => l.cout !== null),
    },
  };
}
