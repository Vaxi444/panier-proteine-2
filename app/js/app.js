// Point d'entrée : état de l'appli, stockage local, navigation entre écrans.
// Toute la logique de choix des recettes est dans recommandation.js (fonctions pures).

import { lire, ecrire } from "./stockage.js";
import { marquerVues, proposer, purgerHistorique } from "./recommandation.js";
import { afficherFiltres } from "./ecrans/filtres.js";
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

const app = {
  etat,

  recette(id) {
    return etat.recettes.find((recette) => recette.id === id);
  },

  /** Change d'écran ; le focus passe au nouvel écran (lecteurs d'écran). */
  aller(ecran, parametres = {}) {
    etat.ecran = ecrans[ecran] ? ecran : "filtres";
    etat.parametres = parametres;
    afficher();
    const conteneur = document.getElementById("ecran");
    conteneur.scrollTop = 0;
    conteneur.focus({ preventScroll: true });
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
    const { cuisines, types, budgetMax, tempsMax, equipement } = etat.filtres;
    ecrire("filtres", { cuisines, types, budgetMax, tempsMax });
    ecrire("equipement", equipement);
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

  retirerDesCourses(id) {
    etat.courses = etat.courses.filter((autre) => autre !== id);
    ecrire("courses", etat.courses);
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
  afficher();
}

demarrer();

// Hors ligne : service worker (HTTPS ou localhost seulement).
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("sw.js").catch(() => {
    // Pas de service worker (HTTP sur le réseau local, navigation privée) : l'appli marche en ligne.
  });
}
