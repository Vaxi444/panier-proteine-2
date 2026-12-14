// Fiche recette pour 1 portion (maquette Recette.dc.html).

import { el, icone, ICONES } from "../dom.js";
import {
  LIBELLES_CUISINES,
  formaterPrix,
  formaterProteines,
  MENTION_ETIQUETTES,
  formaterTemps,
  ligneAllergenes,
  ligneIngredient,
} from "../affichage.js";
import { badgeNutriScore } from "./commun.js";

const RETOURS = {
  pile: { ecran: "pile", libelle: "Idées" },
  courses: { ecran: "courses", libelle: "Courses" },
};

function stat(valeur, libelle) {
  return el(
    "div",
    { class: "stat stat--centre" },
    typeof valeur === "string" ? el("span", { class: "stat__valeur" }, valeur) : valeur,
    el("span", { class: "stat__libelle" }, libelle),
  );
}

/** Étape {texte, duree_min} : durée affichée à droite quand l'étape en a une. */
function etape({ texte, duree_min: duree }) {
  return el(
    "li",
    { class: "etape" },
    el("span", { class: "etape__texte" }, texte),
    duree ? el("span", { class: "etape__duree" }, formaterTemps(duree)) : null,
  );
}

function ingredient(ing) {
  const { libelle, quantite } = ligneIngredient(ing);
  return el(
    "li",
    { class: "ingredient" },
    el(
      "span",
      {},
      libelle,
      ing.preparation ? el("span", { class: "ingredient__preparation" }, `, ${ing.preparation}`) : null,
    ),
    quantite ? el("span", { class: "ingredient__quantite" }, quantite) : null,
  );
}

function boutonCourses(app, recette) {
  const dedans = app.etat.courses.includes(recette.id);
  return el(
    "button",
    {
      type: "button",
      id: "fiche-courses",
      class: dedans ? "bouton bouton--fait" : "bouton",
      "aria-pressed": String(dedans),
      onclick: () => {
        if (dedans) app.retirerDesCourses(recette.id);
        else {
          app.ajouterAuxCourses(recette.id);
          app.toast("Recette ajoutée à la liste de courses");
        }
        app.rafraichir();
      },
    },
    dedans ? el("span", { class: "bouton__icone" }, icone(ICONES.coche, { taille: 18 }), "Ajoutée aux courses") : "Ajouter aux courses",
  );
}

function masquer(app, recette, retour) {
  const ok = window.confirm(`Masquer "${recette.nom}" ? Elle ne sera plus proposée.`);
  if (!ok) return;
  app.masquer(recette.id);
  app.retirerDesCourses(recette.id);
  const pile = app.etat.pile;
  // Retirée de la pile en cours si elle n'a pas encore été décidée.
  if (pile) {
    const rang = pile.cartes.findIndex((carte) => carte.id === recette.id);
    if (rang >= pile.index) pile.cartes = pile.cartes.filter((carte) => carte.id !== recette.id);
    pile.gardees = pile.gardees.filter((id) => id !== recette.id);
  }
  app.retour(retour.ecran, { toast: "Recette masquée" });
}

export function afficherRecette(conteneur, app) {
  const recette = app.recette(app.etat.parametres.id);
  const retour = RETOURS[app.etat.parametres.origine] ?? RETOURS.pile;
  if (!recette) {
    app.retour(retour.ecran);
    return;
  }
  const cuisine = LIBELLES_CUISINES[recette.cuisine] ?? recette.cuisine;
  const prix = recette.cout_portion.complet ? formaterPrix(recette.cout_portion.eur) : "incomplet";
  conteneur.append(
    el(
      "div",
      { class: "contenu contenu--fiche" },
      el(
        "button",
        { type: "button", class: "retour", onclick: () => app.retour(retour.ecran) },
        icone(ICONES.retour, { taille: 20 }),
        retour.libelle,
      ),
      el(
        "div",
        { class: "section", style: "gap: 6px; margin-top: -6px" },
        el("span", { class: "surtitre surtitre--majuscules" }, `${cuisine} · 1 portion`),
        el("h1", { class: "titre titre--moyen" }, recette.nom),
      ),
      el(
        "div",
        { class: "stats stats--4 stats--encadre" },
        stat(formaterProteines(recette.nutrition_par_portion.proteines_g), "protéines"),
        stat(prix, "portion"),
        stat(formaterTemps(recette.temps_total_min), "temps"),
        stat(badgeNutriScore(recette.nutriscore.lettre, "petite"), "Nutri-Score"),
      ),
      el(
        "section",
        { class: "section", "aria-labelledby": "titre-ingredients" },
        el("h2", { class: "section__titre", id: "titre-ingredients" }, "Ingrédients"),
        el("ul", { class: "ingredients" }, recette.ingredients.map(ingredient)),
        el("p", { class: "allergenes" }, ligneAllergenes(recette.allergenes)),
        el("p", { class: "note" }, MENTION_ETIQUETTES),
      ),
      el(
        "section",
        { class: "section", "aria-labelledby": "titre-etapes" },
        el("h2", { class: "section__titre", id: "titre-etapes" }, "Étapes"),
        el("ol", { class: "etapes" }, recette.etapes.map(etape)),
        recette.astuce
          ? el("p", { class: "astuce" }, el("strong", {}, "Astuce : "), recette.astuce)
          : null,
      ),
    ),
    el(
      "div",
      { class: "pied" },
      boutonCourses(app, recette),
      el("button", { type: "button", class: "bouton-texte", onclick: () => masquer(app, recette, retour) }, "Masquer cette recette"),
      el("p", { class: "mentions" }, "Prix : Open Prices (ODbL) · Nutriments : Ciqual, Anses"),
    ),
  );
}
