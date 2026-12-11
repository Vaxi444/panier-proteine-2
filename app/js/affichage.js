// Mise en forme pour l'écran : fonctions pures, testées avec node:test.

export const LIBELLES_CUISINES = {
  asiatique: "Asiatique",
  italienne: "Italien",
  mexicaine: "Mexicain",
  indienne: "Indien",
  moyen_orientale: "Moyen-Orient",
  mediterraneenne: "Méditerranéen",
  francaise: "Français",
  africaine: "Africain",
  americaine: "Américain",
};

export const LIBELLES_TYPES = {
  bowl: "Bowl",
  pates: "Pâtes",
  soupe: "Soupe",
  salade: "Salade",
  riz: "Riz",
  poelee: "Poêlée",
  curry: "Curry",
  mijote: "Mijoté",
  omelette: "Omelette",
  plat_au_four: "Au four",
  gratin: "Gratin",
  wrap: "Wrap",
};

export const LIBELLES_EQUIPEMENT = {
  plaques: "Plaques",
  four: "Four",
  micro_ondes: "Micro-ondes",
  airfryer: "Airfryer",
  mixeur: "Mixeur",
};

const JOURS = ["Dimanche", "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"];
const FRACTIONS = { 0.25: "1/4", 0.5: "1/2", 0.75: "3/4" };

function nombre(valeur, decimales = 0) {
  return valeur.toFixed(decimales).replace(".", ",");
}

/** 1,90 € */
export function formaterPrix(eur) {
  return `${nombre(eur, 2)} €`;
}

/** 2,50 € ou 3 € : montant rond sans décimales. */
function formaterPlafond(eur) {
  return Number.isInteger(eur) ? `${eur} €` : formaterPrix(eur);
}

export function formaterProteines(grammes) {
  return `${Math.round(grammes)} g`;
}

export function formaterTemps(minutes) {
  return `${minutes} min`;
}

/** 3 -> "3", 0.5 -> "1/2", 1.5 -> "1 1/2" ; autre décimale : virgule. */
function quantitePieces(quantite) {
  const entier = Math.floor(quantite);
  const reste = Math.round((quantite - entier) * 100) / 100;
  if (reste === 0) return String(entier);
  const fraction = FRACTIONS[reste];
  if (fraction === undefined) return nombre(quantite, 2).replace(/,?0+$/, "");
  return entier === 0 ? fraction : `${entier} ${fraction}`;
}

function quantiteGrammes(quantite) {
  return Number.isInteger(quantite) ? `${quantite} g` : `${nombre(quantite, 1)} g`;
}

/**
 * Ligne d'ingrédient pour 1 portion. Pièces : "3 oeufs", "1/2 poivron rouge"
 * (pluriel à partir de 2) ; grammes : nom et "50 g".
 */
export function ligneIngredient(ingredient) {
  if (ingredient.unite === "piece") {
    const quantite = quantitePieces(ingredient.quantite);
    if (!ingredient.nom_piece) return { libelle: ingredient.nom, quantite };
    const nom = ingredient.quantite >= 2 ? ingredient.nom_piece.pluriel : ingredient.nom_piece.singulier;
    return { libelle: `${quantite} ${nom}`, quantite: "" };
  }
  return { libelle: ingredient.nom, quantite: quantiteGrammes(ingredient.quantite) };
}

/** "Asiatique · Soupe · 3 € max · 30 min" */
export function resumeFiltres(filtres) {
  const morceaux = [
    ...filtres.cuisines.map((c) => LIBELLES_CUISINES[c] ?? c),
    ...filtres.types.map((t) => LIBELLES_TYPES[t] ?? t),
  ];
  if (filtres.budgetMax !== null) morceaux.push(`${formaterPlafond(filtres.budgetMax)} max`);
  if (filtres.tempsMax !== null) morceaux.push(formaterTemps(filtres.tempsMax));
  return morceaux.length ? morceaux.join(" · ") : "Toutes les recettes";
}

export function jourDuSoir(date) {
  return `${JOURS[date.getDay()]} soir`;
}

export function libelleBilan(nombreGardees) {
  if (nombreGardees === 0) return "Aucune recette gardée";
  return nombreGardees === 1 ? "1 recette gardée" : `${nombreGardees} recettes gardées`;
}

export function libelleBudget(eur) {
  return eur === null ? "Libre" : formaterPlafond(eur);
}

/** Classe du bandeau de la carte : réduit tant que la recette n'a pas de photo. */
export function classeBandeau(recette) {
  return recette.photo ? "carte__bandeau" : "carte__bandeau carte__bandeau--sans-photo";
}

/** Défilement horizontal d'une rangée pour qu'une puce soit entièrement visible
 * entre les marges (gauche, et droite où se trouve le fondu) ; inchangé si elle
 * l'est déjà. Positions en px depuis le début du contenu de la rangée. */
export function defilementPourVoir({ debut, fin }, { defilement, largeur, margeGauche, margeDroite }) {
  if (debut < defilement + margeGauche) return Math.max(0, debut - margeGauche);
  if (fin > defilement + largeur - margeDroite) return Math.max(0, fin - (largeur - margeDroite));
  return defilement;
}
