// Écran Courses (maquette Courses.dc.html) : recettes gardées, puis ingrédients
// agrégés par rayon, fond de placard à vérifier, cases "déjà chez moi" mémorisées
// et coût des portions (règles dans liste-courses.js).

import { el, icone, ICONES } from "../dom.js";
import { formaterPrix } from "../affichage.js";
import { listeCourses } from "../liste-courses.js";
import { badgeNutriScore } from "./commun.js";

function ligneRecette(app, recette) {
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

/** Ligne à cocher "déjà chez moi" ; cochée : barrée, hors du coût des portions. */
function ligneAchat(app, ligne) {
  const id = `deja-${ligne.id}`;
  return el(
    "li",
    { class: ligne.coche ? "achat achat--coche" : "achat" },
    el("input", {
      type: "checkbox",
      id,
      class: "achat__case",
      checked: ligne.coche,
      onchange: () => {
        app.basculerDejaChezMoi(ligne.id);
        app.rafraichir();
      },
    }),
    el(
      "label",
      { for: id, class: "achat__libelle" },
      el("span", { class: "achat__nom" }, ligne.libelle, ligne.achat ? el("span", { class: "achat__acheter" }, ` ${ligne.achat}`) : null),
      ligne.quantite ? el("span", { class: "achat__quantite" }, ligne.quantite) : null,
    ),
  );
}

function rayon(app, titre, lignes, idTitre) {
  return el(
    "section",
    { class: "section", "aria-labelledby": idTitre },
    el("h2", { class: "section__titre", id: idTitre }, titre),
    el("ul", { class: "achats" }, lignes.map((ligne) => ligneAchat(app, ligne))),
  );
}

export function afficherCourses(conteneur, app) {
  const recettes = app.etat.courses.map((id) => app.recette(id)).filter(Boolean);
  if (recettes.length === 0) {
    conteneur.append(
      el(
        "div",
        { class: "contenu" },
        el("h1", { class: "titre" }, "Courses"),
        el(
          "div",
          { class: "bilan" },
          el("h2", { class: "titre titre--moyen" }, "Aucune recette gardée"),
          el("p", { class: "note" }, "En mode \"Mes courses\", les idées gardées s'ajoutent ici."),
          el("button", { type: "button", class: "bouton", onclick: () => app.aller("filtres") }, "Trouver des idées"),
        ),
      ),
    );
    return;
  }
  const liste = listeCourses(recettes, app.etat.dejaChezMoi);
  conteneur.append(
    el(
      "div",
      { class: "contenu" },
      el("h1", { class: "titre" }, "Courses"),
      el("p", { class: "resume-filtres" }, `${recettes.length} recette${recettes.length > 1 ? "s" : ""} · 1 portion chacune`),
      el("ul", { class: "liste-courses" }, recettes.map((recette) => ligneRecette(app, recette))),
      ...liste.rayons.map((r) => rayon(app, r.libelle, r.lignes, `rayon-${r.rayon}`)),
      liste.placard.length ? rayon(app, "À vérifier dans le placard", liste.placard, "rayon-placard") : null,
      el(
        "p",
        { class: "total" },
        el("span", {}, liste.cout.complet ? "Coût des portions" : "Coût des portions (incomplet)"),
        el("span", { class: "total__valeur", id: "cout-portions" }, formaterPrix(liste.cout.eur)),
      ),
      el("p", { class: "note" }, "Coché : déjà chez moi, retiré du coût."),
    ),
  );
}
