// Navigation par l'historique du navigateur : fonctions pures, sans accès au DOM.
// Règles (SPEC section 12) :
// - chaque changement d'écran ajoute une entrée ; redessiner le même écran la remplace ;
// - le retour (système ou boutons de l'appli) remonte les écrans : fiche -> pile -> filtres ;
// - depuis le premier écran, le retour quitte l'appli normalement (aucune entrée de garde) ;
// - chaque entrée garde la position de défilement de son écran.

export const ECRANS = ["filtres", "pile", "recette", "courses"];

/** Entrée d'historique valide à partir de `history.state` (Filtres si absente ou invalide). */
export function lireEntree(etat) {
  if (!etat || typeof etat !== "object" || !ECRANS.includes(etat.ecran)) {
    return { ecran: "filtres", parametres: {}, precedent: null, defilement: 0 };
  }
  return {
    ecran: etat.ecran,
    parametres: etat.parametres && typeof etat.parametres === "object" ? etat.parametres : {},
    precedent: ECRANS.includes(etat.precedent) ? etat.precedent : null,
    defilement: Number.isFinite(etat.defilement) ? etat.defilement : 0,
  };
}

/** Entrée à écrire pour aller de `courante` à `ecran` : ajoutée, ou remplacée si
 * c'est le même écran (le précédent est alors gardé). */
export function prochaineEntree(courante, ecran, parametres) {
  const cible = ECRANS.includes(ecran) ? ecran : "filtres";
  if (cible === courante.ecran) {
    return { mode: "remplacer", entree: { ecran: cible, parametres, precedent: courante.precedent, defilement: 0 } };
  }
  return { mode: "ajouter", entree: { ecran: cible, parametres, precedent: courante.ecran, defilement: 0 } };
}

/** Vrai si revenir à `ecran` revient à reculer d'une entrée dans l'historique. */
export function retourParHistorique(courante, ecran) {
  return courante.precedent === ecran;
}
