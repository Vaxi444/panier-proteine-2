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
// Pièces en quarts ou en tiers (SPEC section 12), comptées en douzièmes.
const FRACTIONS = { 3: "1/4", 4: "1/3", 6: "1/2", 8: "2/3", 9: "3/4" };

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

/** Quantité débarrassée du bruit de calcul flottant (somme de tiers). */
export function quantiteNette(quantite) {
  return Math.round(quantite * 1e6) / 1e6;
}

/** 3 -> "3", 0.5 -> "1/2", 1/3 -> "1/3", 1.5 -> "1 1/2" ; autre décimale : virgule. */
function quantitePieces(brute) {
  const quantite = quantiteNette(brute);
  const entier = Math.floor(quantite);
  const douziemes = (quantite - entier) * 12;
  if (douziemes === 0) return String(entier);
  const fraction = Math.abs(douziemes - Math.round(douziemes)) < 1e-4 ? FRACTIONS[Math.round(douziemes)] : undefined;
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
    const nom = quantiteNette(ingredient.quantite) >= 2 ? ingredient.nom_piece.pluriel : ingredient.nom_piece.singulier;
    return { libelle: `${quantite} ${nom}`, quantite: "" };
  }
  // Mesure ménagère calculée par le pipeline (moins de 15 g) : fiche seulement,
  // la liste de courses additionne les grammes.
  return { libelle: ingredient.nom, quantite: ingredient.mesure ?? quantiteGrammes(ingredient.quantite) };
}

/** "Asiatique · Soupe · 3 € max · 30 min" */
export function resumeFiltres(filtres) {
  const morceaux = [
    ...filtres.cuisines.map((c) => LIBELLES_CUISINES[c] ?? c),
    ...filtres.types.map((t) => LIBELLES_TYPES[t] ?? t),
  ];
  if (filtres.budgetMax !== null) morceaux.push(`${formaterPlafond(filtres.budgetMax)} max`);
  if (filtres.tempsMax !== null) morceaux.push(formaterTemps(filtres.tempsMax));
  const resume = morceaux.length ? morceaux.join(" · ") : "Toutes les recettes";
  return filtres.mode ? `${LIBELLES_MODES[filtres.mode]} · ${resume}` : resume;
}

export function jourDuSoir(date) {
  return `${JOURS[date.getDay()]} soir`;
}

export function libelleBilan(nombreGardees) {
  if (nombreGardees === 0) return "Aucune recette gardée";
  return nombreGardees === 1 ? "1 recette gardée" : `${nombreGardees} recettes gardées`;
}

export function libelleBilanCeSoir(nombreChoisies) {
  if (nombreChoisies === 0) return "Aucune recette choisie";
  return nombreChoisies === 1 ? "1 recette choisie" : `${nombreChoisies} recettes choisies`;
}

export const LIBELLES_MODES = { ce_soir: "Ce soir", courses: "Mes courses" };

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

// --- "Je ne mange pas" et allergènes ---

export const MENTION_ETIQUETTES =
  'Les traces ("peut contenir") ne sont pas prises en compte. Vérifiez toujours les étiquettes des produits.';

export const LIBELLES_REGIMES_EXCLUS = {
  vegetarien: "Végétarien",
  sans_porc: "Sans porc",
  sans_poisson_fruits_de_mer: "Sans poisson ni fruits de mer",
};

/** Les 14 allergènes du règlement 1169/2011, dans l'ordre de son annexe II. */
export const LIBELLES_ALLERGENES = {
  gluten: "Gluten",
  crustaces: "Crustacés",
  oeufs: "Oeufs",
  poissons: "Poissons",
  arachides: "Arachides",
  soja: "Soja",
  lait: "Lait",
  fruits_a_coque: "Fruits à coque",
  celeri: "Céleri",
  moutarde: "Moutarde",
  sesame: "Sésame",
  sulfites: "Sulfites",
  lupin: "Lupin",
  mollusques: "Mollusques",
};

const minuscule = (texte) => texte.charAt(0).toLowerCase() + texte.slice(1);

/** "Allergènes : gluten, soja" pour la fiche recette. */
export function ligneAllergenes(allergenes) {
  if (!Array.isArray(allergenes)) return "Allergènes : non renseignés";
  if (allergenes.length === 0) return "Allergènes : aucun des 14 allergènes réglementaires";
  return `Allergènes : ${allergenes.map((a) => minuscule(LIBELLES_ALLERGENES[a] ?? a)).join(", ")}`;
}

/** Résumé du réglage replié : "Végétarien, sans porc ; sans gluten, sans lait". */
export function resumeExclusions({ regimes, allergenes }) {
  const parRegime = Object.keys(LIBELLES_REGIMES_EXCLUS)
    .filter((r) => regimes.includes(r))
    .map((r) => minuscule(LIBELLES_REGIMES_EXCLUS[r]));
  const parAllergene = Object.keys(LIBELLES_ALLERGENES)
    .filter((a) => allergenes.includes(a))
    .map((a) => `sans ${minuscule(LIBELLES_ALLERGENES[a])}`);
  const morceaux = [parRegime.join(", "), parAllergene.join(", ")].filter(Boolean).join(" ; ");
  return morceaux ? morceaux.charAt(0).toUpperCase() + morceaux.slice(1) : "Rien d'exclu";
}

/** Masse dans la liste de courses (affichage seulement) : arrondie à 5 g sous 100 g
 * (jamais 0), à 10 g au-dessus, en kg avec une décimale à partir de 1 000 g. */
export function formaterMasseCourses(grammes) {
  const arrondi = grammes < 100 ? Math.max(5, Math.round(grammes / 5) * 5) : Math.round(grammes / 10) * 10;
  if (arrondi >= 1000) return `${nombre(grammes / 1000, 1)} kg`;
  return `${arrondi} g`;
}
