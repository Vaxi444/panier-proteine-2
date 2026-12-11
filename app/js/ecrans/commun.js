// Éléments partagés entre écrans.

import { el } from "../dom.js";

/** Pastille Nutri-Score (lettre calculée par le pipeline). */
export function badgeNutriScore(lettre, taille = "normale") {
  return el(
    "span",
    {
      class: `nutri nutri--${lettre.toLowerCase()}${taille === "petite" ? " nutri--petite" : ""}`,
      role: "img",
      "aria-label": `Nutri-Score ${lettre}`,
    },
    lettre,
  );
}
