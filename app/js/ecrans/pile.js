// Écran "Idées pour ce soir" : pile de 5 cartes au plus (maquette Resultats.dc.html).
// Glisser à droite : mode Ce soir = "Je cuisine ça" (ouvre la fiche, rien n'est ajouté
// aux courses) ; mode Mes courses = garder (ajout aux courses). À gauche = passer.
// Boutons équivalents sous la pile.
// Pendant le glissement, seule la carte est déplacée (style.transform), sans re-rendu.

import { el, icone, ICONES } from "../dom.js";
import {
  LIBELLES_CUISINES,
  classeBandeau,
  formaterPrix,
  formaterProteines,
  formaterTemps,
  libelleBilan,
  libelleBilanCeSoir,
  resumeFiltres,
} from "../affichage.js";
import { consequenceGarder } from "../liste-courses.js";
import { badgeNutriScore } from "./commun.js";

const ceSoir = (app) => app.etat.filtres.mode !== "courses";

const SEUIL_PX = 100;
const ENVOL_PX = 460;
const DUREE_ENVOL_MS = 320;
const MOUVEMENT_MIN_PX = 6;

// Animation d'entrée à jouer au prochain affichage (après un envol).
let entreeAJouer = false;

function entete(app) {
  const pile = app.etat.pile;
  const enCours = pile.index < pile.cartes.length;
  return [
    el(
      "div",
      { class: "entete" },
      el(
        "button",
        { type: "button", class: "bouton-icone", "aria-label": "Retour aux filtres", onclick: () => app.retour("filtres") },
        icone(ICONES.retour),
      ),
      el("h1", { class: "titre titre--entete" }, "Idées pour ce soir"),
      enCours && pile.cartes.length
        ? el("span", { class: "compteur" }, `${pile.index + 1} / ${pile.cartes.length}`)
        : null,
    ),
    el("p", { class: "resume-filtres" }, resumeFiltres(app.etat.filtres)),
  ];
}

function stat(valeur, libelle) {
  return el("div", { class: "stat" }, el("span", { class: "stat__valeur" }, valeur), el("span", { class: "stat__libelle" }, libelle));
}

function carte(app, recette) {
  const cuisine = LIBELLES_CUISINES[recette.cuisine] ?? recette.cuisine;
  const prix = recette.cout_portion.complet ? formaterPrix(recette.cout_portion.eur) : "prix incomplet";
  return el(
    "article",
    { class: "carte carte--dessus", "aria-label": recette.nom },
    el(
      "div",
      { class: classeBandeau(recette) },
      el("span", { class: "carte__cuisine" }, cuisine),
      el("span", { class: "tampon tampon--garder", "aria-hidden": "true" }, ceSoir(app) ? "JE CUISINE" : "GARDER"),
      el("span", { class: "tampon tampon--passer", "aria-hidden": "true" }, "PASSER"),
    ),
    el("div", { class: "carte__titre" }, el("h2", { class: "carte__nom" }, recette.nom), badgeNutriScore(recette.nutriscore.lettre)),
    el(
      "div",
      { class: "stats stats--3" },
      stat(formaterProteines(recette.nutrition_par_portion.proteines_g), "protéines"),
      stat(prix, "la portion"),
      stat(formaterTemps(recette.temps_total_min), "en tout"),
    ),
    el("p", { class: "carte__resume" }, recette.resume),
    el(
      "button",
      {
        type: "button",
        class: "lien-bouton carte__lien",
        onclick: () => app.aller("recette", { id: recette.id, origine: "pile" }),
      },
      "Voir la recette",
    ),
  );
}

/** Position de la carte et intensité des tampons, sans re-rendu. */
function poser(element, dx, transition) {
  element.style.transition = transition;
  element.style.transform = `translateX(${dx}px) rotate(${dx / 18}deg)`;
  const force = Math.min(Math.abs(dx) / SEUIL_PX, 1);
  element.querySelector(".tampon--garder").style.opacity = dx > 0 ? force : 0;
  element.querySelector(".tampon--passer").style.opacity = dx < 0 ? force : 0;
}

function decider(app, element, sens) {
  if (element.dataset.anime) return;
  element.dataset.anime = "1";
  poser(element, sens * ENVOL_PX, `transform ${DUREE_ENVOL_MS / 1000}s cubic-bezier(0.3, 0.6, 0.4, 1)`);
  element.querySelector(sens > 0 ? ".tampon--garder" : ".tampon--passer").style.opacity = 1;
  for (const bouton of document.querySelectorAll(".decision")) bouton.disabled = true;
  setTimeout(() => {
    const pile = app.etat.pile;
    const recette = pile.cartes[pile.index];
    const effet = sens > 0 ? consequenceGarder(app.etat.filtres.mode) : null;
    if (effet) pile.gardees = [...pile.gardees, recette.id];
    if (effet?.ajouterAuxCourses) {
      app.ajouterAuxCourses(recette.id);
      app.toast("Recette ajoutée à la liste de courses");
    }
    // La carte est décidée : au retour de la fiche, la pile reprend à la suivante.
    pile.index += 1;
    entreeAJouer = true;
    if (effet?.ouvrirFiche) app.aller("recette", { id: recette.id, origine: "pile" });
    else app.rafraichir();
  }, DUREE_ENVOL_MS);
}

/** Glissement au doigt ou à la souris (événements pointer). */
function rendreGlissable(app, element) {
  let depart = null;
  let dx = 0;
  element.addEventListener("pointerdown", (e) => {
    if (element.dataset.anime || e.target.closest("button")) return;
    depart = e.clientX;
    dx = 0;
    try {
      element.setPointerCapture(e.pointerId);
    } catch {
      // Capture refusée (pointeur déjà relâché) : le glissement marche quand même.
    }
    element.classList.add("carte--saisie");
  });
  element.addEventListener("pointermove", (e) => {
    if (depart === null) return;
    dx = e.clientX - depart;
    if (Math.abs(dx) >= MOUVEMENT_MIN_PX) poser(element, dx, "none");
  });
  const finir = () => {
    if (depart === null) return;
    depart = null;
    element.classList.remove("carte--saisie");
    if (Math.abs(dx) >= SEUIL_PX) decider(app, element, Math.sign(dx));
    else poser(element, 0, "transform 0.2s ease-out");
  };
  element.addEventListener("pointerup", finir);
  element.addEventListener("pointercancel", finir);
}

function jouerEntree(element) {
  element.style.transition = "none";
  element.style.transform = "translateY(12px) scale(0.96)";
  void element.offsetWidth; // force le calcul du style avant la transition
  element.style.transition = "transform 0.22s ease-out";
  element.style.transform = "translateX(0px) rotate(0deg)";
}

function enCours(app) {
  const pile = app.etat.pile;
  const recette = pile.cartes[pile.index];
  app.marquerVue(recette.id);
  const restantes = pile.cartes.length - pile.index;
  const dessus = carte(app, recette);
  rendreGlissable(app, dessus);
  if (entreeAJouer) {
    entreeAJouer = false;
    requestAnimationFrame(() => jouerEntree(dessus));
  }
  // Moins de 5 recettes : on le dit, on n'invente rien.
  const avertissement =
    pile.total < 5 ? el("p", { class: "note note--centre" }, avertissementPeu(pile.total)) : null;
  return [
    avertissement,
    el(
      "div",
      { class: "pile" },
      restantes > 2 ? el("div", { class: "pile__derriere pile__derriere--2", "aria-hidden": "true" }) : null,
      restantes > 1 ? el("div", { class: "pile__derriere pile__derriere--1", "aria-hidden": "true" }) : null,
      dessus,
    ),
    el(
      "div",
      { class: "decisions" },
      el(
        "button",
        { type: "button", class: "decision decision--passer", "aria-label": "Passer", onclick: () => decider(app, dessus, -1) },
        icone(ICONES.croix, { taille: 26, couleur: "#5C5B57", epaisseur: 2.2 }),
      ),
      el(
        "button",
        {
          type: "button",
          class: "decision decision--garder",
          "aria-label": ceSoir(app) ? "Je cuisine ça" : "Garder et ajouter aux courses",
          onclick: () => decider(app, dessus, 1),
        },
        icone(ICONES.coche, { taille: 26, couleur: "#FFFFFF", epaisseur: 2.4 }),
      ),
    ),
    el(
      "p",
      { class: "note note--centre" },
      ceSoir(app) ? "Glisse à droite pour cuisiner, à gauche pour passer" : "Glisse à droite pour garder, à gauche pour passer",
    ),
  ];
}

function avertissementPeu(total) {
  return total === 1
    ? "Une seule recette correspond à tes filtres."
    : `Seulement ${total} recettes correspondent à tes filtres.`;
}

function boutonAutresIdees(app, classe) {
  return el(
    "button",
    {
      type: "button",
      class: classe,
      onclick: () => {
        app.nouvellePile();
        app.aller("pile");
      },
    },
    "5 autres idées",
  );
}

function bilan(app) {
  const pile = app.etat.pile;
  const gardees = pile.gardees.map((id) => app.recette(id)).filter(Boolean);
  if (ceSoir(app)) {
    // Mode Ce soir : les recettes choisies, chacune rouvre sa fiche.
    return el(
      "div",
      { class: "bilan" },
      el("h2", { class: "titre titre--moyen" }, libelleBilanCeSoir(gardees.length)),
      gardees.length
        ? el(
            "ul",
            { class: "liste-simple" },
            gardees.map((recette) =>
              el(
                "li",
                {},
                el(
                  "button",
                  {
                    type: "button",
                    class: "liste-simple__ligne liste-simple__bouton",
                    onclick: () => app.aller("recette", { id: recette.id, origine: "pile" }),
                  },
                  recette.nom,
                ),
              ),
            ),
          )
        : null,
      boutonAutresIdees(app, "bouton"),
    );
  }
  return el(
    "div",
    { class: "bilan" },
    el("h2", { class: "titre titre--moyen" }, libelleBilan(gardees.length)),
    gardees.length
      ? el(
          "ul",
          { class: "liste-simple" },
          gardees.map((recette) => el("li", { class: "liste-simple__ligne" }, recette.nom)),
        )
      : null,
    el("button", { type: "button", class: "bouton", onclick: () => app.aller("courses") }, "Voir mes courses"),
    boutonAutresIdees(app, "bouton bouton--secondaire"),
  );
}

function aucune(app) {
  return el(
    "div",
    { class: "bilan" },
    el("h2", { class: "titre titre--moyen" }, "Aucune recette ne correspond"),
    el("p", { class: "note" }, "Élargis l'envie, le budget, le temps ou l'équipement."),
    el("button", { type: "button", class: "bouton", onclick: () => app.retour("filtres") }, "Modifier les filtres"),
  );
}

export function afficherPile(conteneur, app) {
  if (!app.etat.pile) app.nouvellePile();
  const pile = app.etat.pile;
  let corps;
  if (pile.cartes.length === 0) corps = aucune(app);
  else if (pile.index < pile.cartes.length) corps = enCours(app);
  else corps = bilan(app);
  conteneur.append(el("div", { class: "contenu contenu--pile" }, entete(app), corps));
}
