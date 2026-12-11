// Écran "Ce soir" : filtres (maquette Main.dc.html). Budget en 2,50 / 3 / 4 € / Libre.

import { el, icone, ICONES } from "../dom.js";
import {
  LIBELLES_ALLERGENES,
  LIBELLES_CUISINES,
  LIBELLES_REGIMES_EXCLUS,
  MENTION_ETIQUETTES,
  defilementPourVoir,
  LIBELLES_EQUIPEMENT,
  LIBELLES_MODES,
  LIBELLES_TYPES,
  formaterTemps,
  jourDuSoir,
  libelleBudget,
  resumeExclusions,
} from "../affichage.js";
import { ingredientsDisponibles, pucesEnvie } from "../recommandation.js";

const BUDGETS = [2.5, 3, 4, null];
const TEMPS = [15, 30, 45];

// État d'interface seulement (non mémorisé) : le frigo est replié par défaut.
let frigoOuvert = false;
let equipementOuvert = false;
let exclusionsOuvert = false;
let messageFrigo = "";

function basculer(liste, valeur) {
  return liste.includes(valeur) ? liste.filter((v) => v !== valeur) : [...liste, valeur];
}

/** Minuscules, sans accents : "Épinards" et "epinards" se valent. */
function normaliser(texte) {
  return texte.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
}

/** Puce à bascule sans compte (équipement, "Je ne mange pas"). */
function puceSimple(id, libelle, active, surClic) {
  return el("button", { type: "button", id, class: "puce", "aria-pressed": String(active), onclick: surClic }, libelle);
}

function puceEnvie(id, libelle, compte, active, surClic) {
  const recettes = compte === 1 ? "1 recette" : `${compte} recettes`;
  return el(
    "button",
    { type: "button", id, class: "puce", "aria-pressed": String(active), "aria-label": `${libelle}, ${recettes}`, onclick: surClic },
    libelle,
    el("span", { class: "puce__compte", "aria-hidden": "true" }, String(compte)),
  );
}

/** Puces d'un groupe : "Tout" en tête (vide le groupe), puis une puce par valeur
 * avec son nombre de recettes ; puces à 0 masquées sauf si sélectionnées. */
function groupeEnvie(app, groupe, libelles, libelleGroupe) {
  const { etat } = app;
  const f = etat.filtres;
  // Après le re-rendu, la rangée défile jusqu'à la puce touchée (rien si elle est déjà visible).
  const changer = (valeurs, idPuce) => () => {
    f[groupe] = valeurs;
    app.enregistrerFiltres();
    app.rafraichir();
    const puce = document.getElementById(idPuce);
    if (puce) amenerEnVue(puce.parentElement, puce);
  };
  const { tout, puces } = pucesEnvie(etat.recettes, f, etat.masquees, groupe, Object.keys(libelles));
  const idTout = `envie-tout-${groupe}`;
  const idTitre = `titre-envie-${groupe}`;
  return [
    el("h3", { class: "etiquette", id: idTitre }, libelleGroupe),
    rangee(idTitre, [
      puceEnvie(idTout, "Tout", tout.compte, tout.active, changer([], idTout)),
      ...puces.map((puce) => {
        const id = `envie-${puce.valeur}`;
        return puceEnvie(id, libelles[puce.valeur], puce.compte, puce.active, changer(basculer(f[groupe], puce.valeur), id));
      }),
    ]),
  ];
}

// Marges de la rangée : padding gauche, et fondu à droite (voir style.css).
const MARGE_GAUCHE_PX = 20;
const MARGE_DROITE_PX = 48;

/** Défile la rangée, sans animation, pour que la puce soit entièrement visible. */
function amenerEnVue(rangee, puce) {
  const origine = rangee.getBoundingClientRect().left - rangee.scrollLeft;
  const cadre = puce.getBoundingClientRect();
  rangee.scrollLeft = defilementPourVoir(
    { debut: cadre.left - origine, fin: cadre.right - origine },
    { defilement: rangee.scrollLeft, largeur: rangee.clientWidth, margeGauche: MARGE_GAUCHE_PX, margeDroite: MARGE_DROITE_PX },
  );
}

/** Ouverture de l'écran Filtres : chaque rangée montre sa première puce sélectionnée. */
export function montrerPucesChoisies() {
  for (const rangee of document.querySelectorAll("#ecran .puces--rangee")) {
    const puce = rangee.querySelector('.puce[aria-pressed="true"]');
    if (puce) amenerEnVue(rangee, puce);
  }
}

/** Rangée de puces qui défile horizontalement : fondu sur le bord droit tant
 * qu'il reste des puces cachées (classe `puces--au-bout` sinon). */
function rangee(idTitre, puces) {
  const conteneur = el("div", { class: "puces puces--rangee", role: "group", "aria-labelledby": idTitre }, puces);
  const majFondu = () => {
    const reste = conteneur.scrollWidth - conteneur.clientWidth - conteneur.scrollLeft;
    conteneur.classList.toggle("puces--au-bout", reste <= 1);
  };
  conteneur.addEventListener("scroll", majFondu, { passive: true });
  // Mesure possible seulement une fois la rangée dans la page.
  requestAnimationFrame(majFondu);
  return conteneur;
}

function sectionEnvie(app) {
  return el(
    "section",
    { class: "section", "aria-labelledby": "titre-envie" },
    el("h2", { class: "section__titre", id: "titre-envie" }, "Envie"),
    ...groupeEnvie(app, "cuisines", LIBELLES_CUISINES, "Cuisine"),
    ...groupeEnvie(app, "types", LIBELLES_TYPES, "Type de plat"),
  );
}

function ajouterAuFrigo(app, texte) {
  const cherche = normaliser(texte);
  if (!cherche) return;
  const disponibles = ingredientsDisponibles(app.etat.recettes);
  const exact = disponibles.find((i) => normaliser(i.nom) === cherche);
  const debut = disponibles.filter((i) => normaliser(i.nom).startsWith(cherche));
  const trouve = exact ?? (debut.length === 1 ? debut[0] : null);
  if (!trouve) {
    messageFrigo = debut.length > 1 ? "Précise l'ingrédient." : "Aucune recette n'utilise cet ingrédient.";
  } else {
    messageFrigo = "";
    if (!app.etat.frigo.includes(trouve.id)) app.etat.frigo = [...app.etat.frigo, trouve.id];
    app.enregistrerFiltres();
  }
  app.rafraichir();
  document.getElementById("frigo-champ")?.focus({ preventScroll: true });
}

function sectionFrigo(app) {
  const { etat } = app;
  const disponibles = ingredientsDisponibles(etat.recettes);
  const noms = new Map(disponibles.map((i) => [i.id, i.nom]));
  const nombre = etat.frigo.length;
  const libelle = frigoOuvert
    ? "- Masquer mon frigo"
    : `+ Partir de ce que j'ai dans le frigo${nombre ? ` (${nombre})` : ""}`;
  const bouton = el(
    "button",
    {
      type: "button",
      id: "frigo-bouton",
      class: "frigo__bouton",
      "aria-expanded": String(frigoOuvert),
      "aria-controls": "frigo-contenu",
      onclick: () => {
        frigoOuvert = !frigoOuvert;
        app.rafraichir();
      },
    },
    el("span", {}, libelle),
    el("span", { class: "note" }, "optionnel"),
  );
  if (!frigoOuvert) return el("section", { class: "section" }, bouton);

  const champ = el("input", {
    id: "frigo-champ",
    class: "champ",
    type: "text",
    list: "frigo-suggestions",
    placeholder: "Ajouter un ingrédient",
    autocomplete: "off",
    enterkeyhint: "done",
    onchange: (e) => ajouterAuFrigo(app, e.target.value),
    onkeydown: (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        ajouterAuFrigo(app, e.target.value);
      }
    },
  });
  const suggestions = el(
    "datalist",
    { id: "frigo-suggestions" },
    disponibles.filter((i) => !etat.frigo.includes(i.id)).map((i) => el("option", { value: i.nom })),
  );
  const puces = etat.frigo.map((id) =>
    el(
      "span",
      { class: "puce-frigo" },
      noms.get(id) ?? id,
      el(
        "button",
        {
          type: "button",
          "aria-label": `Retirer ${noms.get(id) ?? id}`,
          onclick: () => {
            etat.frigo = etat.frigo.filter((autre) => autre !== id);
            app.enregistrerFiltres();
            app.rafraichir();
            document.getElementById("frigo-champ")?.focus({ preventScroll: true });
          },
        },
        icone(ICONES.croix, { taille: 14, epaisseur: 2.4 }),
      ),
    ),
  );
  return el(
    "section",
    { class: "section" },
    bouton,
    el(
      "div",
      { id: "frigo-contenu", class: "section" },
      el("label", { for: "frigo-champ", class: "visuellement-cache" }, "Ajouter un ingrédient"),
      champ,
      suggestions,
      el("p", { class: "note", "aria-live": "polite", style: messageFrigo ? false : "display: none" }, messageFrigo),
      puces.length ? el("div", { class: "puces" }, puces) : null,
    ),
  );
}

function segments(app, { titre, idTitre, valeurs, courante, libelle, choisir, colonnes, prefixe, titreCache = false }) {
  return el(
    "section",
    { class: "section", "aria-labelledby": idTitre },
    el("h2", { class: titreCache ? "visuellement-cache" : "section__titre", id: idTitre }, titre),
    el(
      "div",
      { class: `segments segments--${colonnes}`, role: "group", "aria-labelledby": idTitre },
      valeurs.map((valeur) =>
        el(
          "button",
          {
            type: "button",
            id: `${prefixe}-${valeur ?? "libre"}`,
            class: "segment",
            "aria-pressed": String(courante === valeur),
            onclick: () => {
              choisir(valeur);
              app.enregistrerFiltres();
              app.rafraichir();
            },
          },
          libelle(valeur),
        ),
      ),
    ),
  );
}

/** "Je ne mange pas" : régimes et 14 allergènes, exclusion stricte, mémorisé. */
function sectionExclusions(app) {
  const f = app.etat.filtres;
  const basculerExclusion = (groupe, valeur) => () => {
    f.exclusions = { ...f.exclusions, [groupe]: basculer(f.exclusions[groupe], valeur) };
    app.enregistrerFiltres();
    app.rafraichir();
  };
  const contenuOuvert = exclusionsOuvert
    ? el(
        "div",
        { class: "section", id: "exclusions-liste" },
        el("h3", { class: "etiquette", id: "titre-exclusions-regimes" }, "Régime"),
        el(
          "div",
          { class: "puces", role: "group", "aria-labelledby": "titre-exclusions-regimes" },
          Object.entries(LIBELLES_REGIMES_EXCLUS).map(([valeur, nom]) =>
            puceSimple(`exclusion-regime-${valeur}`, nom, f.exclusions.regimes.includes(valeur), basculerExclusion("regimes", valeur)),
          ),
        ),
        el("h3", { class: "etiquette", id: "titre-exclusions-allergenes" }, "Allergènes"),
        el(
          "div",
          { class: "puces", role: "group", "aria-labelledby": "titre-exclusions-allergenes" },
          Object.entries(LIBELLES_ALLERGENES).map(([valeur, nom]) =>
            puceSimple(
              `exclusion-allergene-${valeur}`,
              nom,
              f.exclusions.allergenes.includes(valeur),
              basculerExclusion("allergenes", valeur),
            ),
          ),
        ),
      )
    : null;
  return el(
    "section",
    { class: "section", "aria-labelledby": "titre-exclusions" },
    el(
      "div",
      { class: "section__entete" },
      el("h2", { class: "section__titre", id: "titre-exclusions" }, "Je ne mange pas"),
      el("span", { class: "note" }, "mémorisé"),
    ),
    el(
      "p",
      { class: "resume-equipement" },
      el("span", {}, resumeExclusions(f.exclusions)),
      el(
        "button",
        {
          type: "button",
          id: "exclusions-modifier",
          class: "lien-bouton",
          "aria-expanded": String(exclusionsOuvert),
          "aria-controls": "exclusions-liste",
          onclick: () => {
            exclusionsOuvert = !exclusionsOuvert;
            app.rafraichir();
          },
        },
        exclusionsOuvert ? "Fermer" : "Modifier",
      ),
    ),
    contenuOuvert,
    el("p", { class: "note" }, MENTION_ETIQUETTES),
  );
}

function sectionEquipement(app) {
  const f = app.etat.filtres;
  const choisis = Object.keys(LIBELLES_EQUIPEMENT).filter((e) => f.equipement.includes(e));
  const resume = choisis.length
    ? choisis.map((e, rang) => (rang === 0 ? LIBELLES_EQUIPEMENT[e] : LIBELLES_EQUIPEMENT[e].toLowerCase())).join(", ")
    : "Aucun équipement";
  const liste = equipementOuvert
    ? el(
        "div",
        { class: "puces", id: "equipement-liste", role: "group", "aria-label": "Équipement disponible" },
        Object.entries(LIBELLES_EQUIPEMENT).map(([valeur, nom]) =>
          puceSimple(`equipement-${valeur}`, nom, f.equipement.includes(valeur), () => {
            f.equipement = basculer(f.equipement, valeur);
            app.enregistrerFiltres();
            app.rafraichir();
          }),
        ),
      )
    : null;
  return el(
    "section",
    { class: "section", "aria-labelledby": "titre-equipement" },
    el(
      "div",
      { class: "section__entete" },
      el("h2", { class: "section__titre", id: "titre-equipement" }, "Équipement"),
      el("span", { class: "note" }, "mémorisé"),
    ),
    el(
      "p",
      { class: "resume-equipement" },
      el("span", {}, resume),
      el(
        "button",
        {
          type: "button",
          id: "equipement-modifier",
          class: "lien-bouton",
          "aria-expanded": String(equipementOuvert),
          "aria-controls": "equipement-liste",
          onclick: () => {
            equipementOuvert = !equipementOuvert;
            app.rafraichir();
          },
        },
        equipementOuvert ? "Fermer" : "Modifier",
      ),
    ),
    liste,
  );
}

export function afficherFiltres(conteneur, app) {
  const f = app.etat.filtres;
  conteneur.append(
    el(
      "div",
      { class: "contenu" },
      el(
        "div",
        { class: "section", style: "gap: 4px" },
        el("p", { class: "surtitre" }, jourDuSoir(new Date())),
        el("h1", { class: "titre" }, "Qu'est-ce que je mange ?"),
      ),
      segments(app, {
        titre: "Mode",
        titreCache: true,
        idTitre: "titre-mode",
        valeurs: Object.keys(LIBELLES_MODES),
        courante: f.mode,
        libelle: (mode) => LIBELLES_MODES[mode],
        choisir: (mode) => {
          f.mode = mode;
        },
        colonnes: 2,
        prefixe: "mode",
      }),
      sectionEnvie(app),
      sectionFrigo(app),
      segments(app, {
        titre: "Budget max par portion",
        idTitre: "titre-budget",
        valeurs: BUDGETS,
        courante: f.budgetMax,
        libelle: libelleBudget,
        choisir: (valeur) => {
          f.budgetMax = valeur;
        },
        colonnes: 4,
        prefixe: "budget",
      }),
      segments(app, {
        titre: f.tempsMax === null ? "Temps (sans limite)" : "Temps",
        idTitre: "titre-temps",
        valeurs: TEMPS,
        courante: f.tempsMax,
        libelle: formaterTemps,
        // Un second appui sur le temps choisi enlève la limite.
        choisir: (valeur) => {
          f.tempsMax = f.tempsMax === valeur ? null : valeur;
        },
        colonnes: 3,
        prefixe: "temps",
      }),
      sectionEquipement(app),
      sectionExclusions(app),
    ),
    el(
      "div",
      { class: "pied" },
      el(
        "button",
        {
          type: "button",
          class: "bouton",
          onclick: () => {
            app.nouvellePile();
            app.aller("pile");
          },
        },
        "Voir 5 idées",
      ),
      el("p", { class: "mentions" }, "Prix : Open Prices (ODbL) · Nutriments : Ciqual, Anses"),
    ),
  );
}
