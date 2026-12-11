// Point d'entrée : état de l'appli, stockage local, navigation entre écrans.
// Toute la logique de choix des recettes est dans recommandation.js (fonctions pures).

import { lire, ecrire } from "./stockage.js";
import { exclusionsValides, marquerVues, proposer, purgerHistorique } from "./recommandation.js";
import { lireEntree, prochaineEntree, retourParHistorique } from "./navigation.js";
import { cochesValides, modeValide } from "./liste-courses.js";
import { afficherFiltres, montrerPucesChoisies } from "./ecrans/filtres.js";
import { afficherPile } from "./ecrans/pile.js";
import { afficherRecette } from "./ecrans/recette.js";
import { afficherCourses } from "./ecrans/courses.js";

const EQUIPEMENT_COMPLET = ["plaques", "four", "micro_ondes", "airfryer", "mixeur"];
const BUDGETS = [2.5, 3, 4, null];
const TEMPS = [15, 30, 45, null];
const DUREE_TOAST_MS = 1800;

/** Tableau de chaînes, ou `defaut` si la valeur stockée n'a pas la bonne forme. */
function chaines(valeur, defaut) {
  return Array.isArray(valeur) && valeur.every((v) => typeof v === "string") ? valeur : defaut;
}

function filtresEnregistres() {
  const brut = lire("filtres", {});
  const filtres = brut && typeof brut === "object" ? brut : {};
  return {
    cuisines: chaines(filtres.cuisines, []),
    types: chaines(filtres.types, []),
    budgetMax: BUDGETS.includes(filtres.budgetMax) ? filtres.budgetMax : null,
    tempsMax: TEMPS.includes(filtres.tempsMax) ? filtres.tempsMax : null,
    equipement: chaines(lire("equipement", EQUIPEMENT_COMPLET), EQUIPEMENT_COMPLET),
    exclusions: exclusionsValides(lire("exclusions", null)),
    mode: modeValide(filtres.mode),
  };
}

function historiqueEnregistre() {
  const brut = lire("historique", {});
  const valide =
    brut && typeof brut === "object" && Object.values(brut).every((d) => typeof d === "number");
  return purgerHistorique(valide ? brut : {}, Date.now());
}

const etat = {
  recettes: [],
  filtres: filtresEnregistres(),
  frigo: chaines(lire("frigo", []), []),
  historique: historiqueEnregistre(),
  masquees: chaines(lire("masquees", []), []),
  courses: chaines(lire("courses", []), []),
  /** Ingrédients cochés "déjà chez moi" dans la liste de courses. */
  dejaChezMoi: chaines(lire("deja_chez_moi", []), []),
  /** Pile en cours : { cartes, total, index, gardees }. */
  pile: null,
  ecran: "filtres",
  parametres: {},
};

const ecrans = {
  filtres: afficherFiltres,
  pile: afficherPile,
  recette: afficherRecette,
  courses: afficherCourses,
};

let minuteurToast = null;
// Message à montrer une fois le prochain écran affiché (retour par l'historique, asynchrone).
let toastApresNavigation = null;

function contenu() {
  return document.querySelector("#ecran .contenu");
}

/** Affiche l'écran d'une entrée d'historique : toast effacé, défilement restauré. */
function montrer(entree) {
  cacherToast();
  etat.ecran = entree.ecran;
  etat.parametres = entree.parametres;
  afficher();
  const conteneur = document.getElementById("ecran");
  conteneur.scrollTop = 0;
  const zone = contenu();
  if (zone) zone.scrollTop = entree.defilement;
  if (entree.ecran === "filtres") montrerPucesChoisies();
  conteneur.focus({ preventScroll: true });
  if (toastApresNavigation) {
    app.toast(toastApresNavigation);
    toastApresNavigation = null;
  }
}

function cacherToast() {
  clearTimeout(minuteurToast);
  document.getElementById("toast").classList.remove("toast--visible");
}

const app = {
  etat,

  recette(id) {
    return etat.recettes.find((recette) => recette.id === id);
  },

  /** Change d'écran (nouvelle entrée d'historique, ou remplacée si c'est le même
   * écran) ; le focus passe au nouvel écran (lecteurs d'écran). */
  aller(ecran, parametres = {}) {
    const courante = lireEntree(history.state);
    const { mode, entree } = prochaineEntree(courante, ecran, parametres);
    if (mode === "ajouter") {
      // L'écran quitté garde sa position de défilement pour le retour.
      history.replaceState({ ...courante, defilement: contenu()?.scrollTop ?? 0 }, "");
      history.pushState(entree, "");
    } else {
      history.replaceState(entree, "");
    }
    montrer(entree);
  },

  /** Revient à `ecran` : recul dans l'historique s'il précède l'écran courant,
   * sinon nouvel écran. `toast` : message montré une fois l'écran affiché. */
  retour(ecran, { toast = null } = {}) {
    toastApresNavigation = toast;
    if (retourParHistorique(lireEntree(history.state), ecran)) history.back();
    else app.aller(ecran);
  },

  /** Redessine l'écran courant en gardant le focus sur le même élément (même id). */
  rafraichir() {
    const actif = document.activeElement?.id;
    const defilement = document.querySelector("#ecran .contenu")?.scrollTop ?? 0;
    // Les rangées de puces gardent leur position : une puce touchée en bout de rangée reste visible.
    const rangees = [...document.querySelectorAll("#ecran .puces--rangee")].map((r) => r.scrollLeft);
    afficher();
    document.querySelectorAll("#ecran .puces--rangee").forEach((r, i) => {
      r.scrollLeft = rangees[i] ?? 0;
    });
    document.getElementById("ecran").scrollTop = 0;
    const contenu = document.querySelector("#ecran .contenu");
    if (contenu) contenu.scrollTop = defilement;
    if (actif) document.getElementById(actif)?.focus({ preventScroll: true });
  },

  enregistrerFiltres() {
    const { cuisines, types, budgetMax, tempsMax, equipement, mode } = etat.filtres;
    ecrire("filtres", { cuisines, types, budgetMax, tempsMax, mode });
    ecrire("equipement", equipement);
    ecrire("exclusions", etat.filtres.exclusions);
    ecrire("frigo", etat.frigo);
  },

  /** Nouvelle pile de 5 cartes au plus, selon les filtres et l'historique. */
  nouvellePile() {
    etat.historique = purgerHistorique(etat.historique, Date.now());
    const { cartes, total } = proposer(etat.recettes, {
      filtres: etat.filtres,
      frigo: etat.frigo,
      historique: etat.historique,
      masquees: etat.masquees,
      maintenant: Date.now(),
    });
    etat.pile = { cartes, total, index: 0, gardees: [] };
  },

  /** Une carte présentée compte comme vue (anti-répétition sur 7 jours). */
  marquerVue(id) {
    etat.historique = marquerVues(etat.historique, [id], Date.now());
    ecrire("historique", etat.historique);
  },

  ajouterAuxCourses(id) {
    if (!etat.courses.includes(id)) etat.courses = [...etat.courses, id];
    ecrire("courses", etat.courses);
    majNavigation();
  },

  basculerDejaChezMoi(id) {
    etat.dejaChezMoi = etat.dejaChezMoi.includes(id)
      ? etat.dejaChezMoi.filter((autre) => autre !== id)
      : [...etat.dejaChezMoi, id];
    ecrire("deja_chez_moi", etat.dejaChezMoi);
  },

  retirerDesCourses(id) {
    etat.courses = etat.courses.filter((autre) => autre !== id);
    ecrire("courses", etat.courses);
    oublierCochesInutiles();
    majNavigation();
  },

  masquer(id) {
    if (!etat.masquees.includes(id)) etat.masquees = [...etat.masquees, id];
    ecrire("masquees", etat.masquees);
  },

  toast(texte) {
    const toast = document.getElementById("toast");
    toast.textContent = texte;
    toast.classList.add("toast--visible");
    clearTimeout(minuteurToast);
    minuteurToast = setTimeout(() => toast.classList.remove("toast--visible"), DUREE_TOAST_MS);
  },
};

/** Les coches "déjà chez moi" d'ingrédients sortis de la liste sont oubliées. */
function oublierCochesInutiles() {
  const recettes = etat.courses.map((id) => app.recette(id)).filter(Boolean);
  etat.dejaChezMoi = cochesValides(etat.dejaChezMoi, recettes);
  ecrire("deja_chez_moi", etat.dejaChezMoi);
}

function majNavigation() {
  const coursesActif = etat.ecran === "courses" || etat.parametres.origine === "courses";
  const ceSoir = document.getElementById("nav-ce-soir");
  const courses = document.getElementById("nav-courses");
  courses.textContent = `Courses (${etat.courses.length})`;
  if (coursesActif) {
    courses.setAttribute("aria-current", "page");
    ceSoir.removeAttribute("aria-current");
  } else {
    ceSoir.setAttribute("aria-current", "page");
    courses.removeAttribute("aria-current");
  }
}

function afficher() {
  const conteneur = document.getElementById("ecran");
  conteneur.replaceChildren();
  ecrans[etat.ecran](conteneur, app);
  majNavigation();
}

async function demarrer() {
  for (const bouton of document.querySelectorAll(".navigation__lien")) {
    bouton.addEventListener("click", () => app.aller(bouton.dataset.ecran));
  }
  try {
    const reponse = await fetch("data/recettes.json", { cache: "no-cache" });
    if (!reponse.ok) throw new Error(`HTTP ${reponse.status}`);
    etat.recettes = await reponse.json();
  } catch {
    const conteneur = document.getElementById("ecran");
    conteneur.replaceChildren();
    const message = document.createElement("p");
    message.className = "erreur";
    message.textContent = "Impossible de charger les recettes. Vérifie ta connexion et réessaie.";
    conteneur.append(message);
    return;
  }
  // Une recette retirée des données ne reste ni dans les courses ni dans la pile.
  const connues = new Set(etat.recettes.map((recette) => recette.id));
  etat.courses = etat.courses.filter((id) => connues.has(id));
  oublierCochesInutiles();
  // Rechargement : l'écran de l'entrée courante est réaffiché (pile recréée si besoin).
  const entree = lireEntree(history.state);
  history.replaceState(entree, "");
  montrer(entree);
}

// Retour ou avance du navigateur : l'écran de l'entrée atteinte, sans nouvelle entrée.
window.addEventListener("popstate", (evenement) => {
  if (etat.recettes.length) montrer(lireEntree(evenement.state));
});

demarrer();

// Hors ligne : service worker (HTTPS ou localhost seulement).
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("sw.js").catch(() => {
    // Pas de service worker (HTTP sur le réseau local, navigation privée) : l'appli marche en ligne.
  });
}
