// Écran Courses : pour l'instant, simple liste des recettes gardées.
// La liste agrégée par rayon (maquette Courses.dc.html) viendra ensuite.

import { el, icone, ICONES } from "../dom.js";
import { formaterPrix } from "../affichage.js";
import { badgeNutriScore } from "./commun.js";

function ligne(app, recette) {
  const prix = recette.cout_portion.complet ? formaterPrix(recette.cout_portion.eur) : "prix incomplet";
  return el(
    "li",
    { class: "course" },
    el(
      "button",
      {
        type: "button",
        class: "course__ouvrir",
        onclick: () => app.aller("recette", { id: recette.id, origine: "courses" }),
      },
      badgeNutriScore(recette.nutriscore.lettre, "petite"),
      el("span", { class: "course__nom" }, recette.nom),
      el("span", { class: "course__prix" }, prix),
    ),
    el(
      "button",
      {
        type: "button",
        class: "course__retirer",
        "aria-label": `Retirer ${recette.nom} des courses`,
        onclick: () => {
          app.retirerDesCourses(recette.id);
          app.rafraichir();
        },
      },
      icone(ICONES.croix, { taille: 18 }),
    ),
  );
}

export function afficherCourses(conteneur, app) {
  const recettes = app.etat.courses.map((id) => app.recette(id)).filter(Boolean);
  const total = recettes.reduce((somme, recette) => somme + recette.cout_portion.eur, 0);
  const complet = recettes.every((recette) => recette.cout_portion.complet);
  const corps = recettes.length
    ? [
        el("p", { class: "resume-filtres" }, `${recettes.length} recette${recettes.length > 1 ? "s" : ""} · 1 portion chacune`),
        el("ul", { class: "liste-courses" }, recettes.map((recette) => ligne(app, recette))),
        el(
          "p",
          { class: "total" },
          el("span", {}, complet ? "Total estimé" : "Total estimé (prix incomplets)"),
          el("span", { class: "total__valeur" }, formaterPrix(total)),
        ),
        el("p", { class: "note" }, "La liste des ingrédients regroupés par rayon arrive bientôt."),
      ]
    : [
        el(
          "div",
          { class: "bilan" },
          el("h2", { class: "titre titre--moyen" }, "Aucune recette gardée"),
          el("p", { class: "note" }, "Garde des idées depuis \"Ce soir\" : elles s'ajoutent ici."),
          el("button", { type: "button", class: "bouton", onclick: () => app.aller("filtres") }, "Trouver des idées"),
        ),
      ];
  conteneur.append(
    el("div", { class: "contenu" }, el("h1", { class: "titre" }, "Courses"), corps),
  );
}
