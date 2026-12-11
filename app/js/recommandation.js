// Recommandation déterministe, côté client : fonctions pures, sans accès au DOM
// ni au stockage. Règles (SPEC section 6, moment A) :
// - filtres stricts : envie (ET entre cuisines et types de plat, OU dans un groupe,
//   groupe vide = pas de filtre), budget par portion, temps total, équipement,
//   recettes masquées exclues, "Je ne mange pas" (régimes et allergènes, exclusion
//   stricte : une seule étiquette exclue suffit ; traces non comptées) ;
// - tri : ingrédients du frigo utilisés, puis recettes non vues depuis 7 jours,
//   puis vues le plus anciennement, puis mélange du jour (graine = date locale :
//   même pile toute la journée, autre ordre le lendemain) ;
// - pile diverse : dans un même palier de priorité (frigo, vue ou non), on saute
//   une recette qui répète une cuisine ou une source de protéines déjà dans la
//   pile s'il en reste une autre ; un palier n'est jamais doublé par le suivant ;
// - moins de 5 résultats : on rend ce qu'il y a, rien n'est inventé.

export const TAILLE_PILE = 5;
/** Budgets max par portion proposés dans les filtres (euros) ; null : sans limite. */
export const BUDGETS = [3, 4, 5, null];
export const JOUR_MS = 24 * 60 * 60 * 1000;
export const DUREE_ANTI_REPETITION_MS = 7 * JOUR_MS;

/** Régimes proposés -> étiquettes de régime exclues (fromages comptés végétariens). */
export const REGIMES_EXCLUS = {
  vegetarien: ["viande", "volaille", "porc", "poisson", "fruits_de_mer"],
  sans_porc: ["porc"],
  sans_poisson_fruits_de_mer: ["poisson", "fruits_de_mer"],
};

/** Les 14 allergènes de l'annexe II du règlement (UE) 1169/2011. */
export const ALLERGENES = [
  "gluten",
  "crustaces",
  "oeufs",
  "poissons",
  "arachides",
  "soja",
  "lait",
  "fruits_a_coque",
  "celeri",
  "moutarde",
  "sesame",
  "sulfites",
  "lupin",
  "mollusques",
];

/** Réglage "Je ne mange pas" relu du stockage : valeurs connues seulement. */
export function exclusionsValides(brut) {
  const liste = (valeur, connues) => (Array.isArray(valeur) ? valeur.filter((v) => connues.includes(v)) : []);
  if (!brut || typeof brut !== "object" || Array.isArray(brut)) return { regimes: [], allergenes: [] };
  return {
    regimes: liste(brut.regimes, Object.keys(REGIMES_EXCLUS)),
    allergenes: liste(brut.allergenes, ALLERGENES),
  };
}

/** Vrai si la recette respecte les exclusions. Étiquettes absentes : exclue dès
 * qu'une exclusion est active (jamais "à peu près"). */
function respecteExclusions(recette, exclusions) {
  const regimes = exclusions?.regimes ?? [];
  const allergenes = exclusions?.allergenes ?? [];
  if (regimes.length === 0 && allergenes.length === 0) return true;
  if (!Array.isArray(recette.regimes) || !Array.isArray(recette.allergenes)) return false;
  const interdits = new Set(regimes.flatMap((regime) => REGIMES_EXCLUS[regime] ?? []));
  return (
    !recette.regimes.some((etiquette) => interdits.has(etiquette)) &&
    !recette.allergenes.some((allergene) => allergenes.includes(allergene))
  );
}

function dansGroupe(valeur, groupe) {
  return groupe.length === 0 || groupe.includes(valeur);
}

function dansBudget(recette, budgetMax) {
  if (budgetMax === null) return true;
  const cout = recette.cout_portion;
  // Coûts arrondis au centime dans les données : comparaison au centime près.
  return cout.complet && Math.round(cout.eur * 100) <= Math.round(budgetMax * 100);
}

/** Recettes qui passent tous les filtres, dans l'ordre reçu. */
export function filtrer(recettes, filtres, masquees = []) {
  const exclues = new Set(masquees);
  const equipement = new Set(filtres.equipement);
  return recettes.filter(
    (recette) =>
      !exclues.has(recette.id) &&
      dansGroupe(recette.cuisine, filtres.cuisines) &&
      dansGroupe(recette.type_plat, filtres.types) &&
      dansBudget(recette, filtres.budgetMax) &&
      (filtres.tempsMax === null || recette.temps_total_min <= filtres.tempsMax) &&
      recette.equipement.every((appareil) => equipement.has(appareil)) &&
      respecteExclusions(recette, filtres.exclusions),
  );
}

function nombreDuFrigo(recette, frigo) {
  return recette.ingredients.filter((ingredient) => frigo.has(ingredient.id)).length;
}

/** Date de dernière vue si elle date de moins de 7 jours, sinon null. */
function vueRecente(historique, id, maintenant) {
  const date = historique[id];
  return date !== undefined && maintenant - date < DUREE_ANTI_REPETITION_MS ? date : null;
}

/** Date locale AAAA-MM-JJ de `maintenant` : graine du mélange du jour. */
export function graineDuJour(maintenant) {
  const date = new Date(maintenant);
  const deux = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${deux(date.getMonth() + 1)}-${deux(date.getDate())}`;
}

/** Empreinte 32 bits d'un texte (FNV-1a). */
function empreinte(texte) {
  let h = 0x811c9dc5;
  for (let i = 0; i < texte.length; i += 1) {
    h ^= texte.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/** Générateur pseudo-aléatoire déterministe (mulberry32), valeurs dans [0, 1). */
function generateur(graine) {
  let etat = empreinte(graine);
  return () => {
    etat = (etat + 0x6d2b79f5) >>> 0;
    let t = etat;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Copie mélangée selon la graine, indépendante de l'ordre reçu (Fisher-Yates
 * sur la liste triée par id). */
export function melanger(recettes, graine) {
  const aleatoire = generateur(graine);
  const copie = [...recettes].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  for (let i = copie.length - 1; i > 0; i -= 1) {
    const j = Math.floor(aleatoire() * (i + 1));
    [copie[i], copie[j]] = [copie[j], copie[i]];
  }
  return copie;
}

function cleDePriorite(recette, auFrigo, historique, maintenant) {
  return { frigo: nombreDuFrigo(recette, auFrigo), vue: vueRecente(historique, recette.id, maintenant) };
}

/** Copie triée : frigo, puis non vues récemment, puis plus anciennement vues,
 * puis ordre du mélange du jour. */
export function trier(recettes, frigo, historique, maintenant, graine) {
  const auFrigo = new Set(frigo);
  const rang = new Map(melanger(recettes, graine).map((recette, i) => [recette.id, i]));
  const cles = new Map(recettes.map((r) => [r.id, cleDePriorite(r, auFrigo, historique, maintenant)]));
  return [...recettes].sort((a, b) => {
    const ca = cles.get(a.id);
    const cb = cles.get(b.id);
    if (ca.frigo !== cb.frigo) return cb.frigo - ca.frigo;
    if ((ca.vue === null) !== (cb.vue === null)) return ca.vue === null ? -1 : 1;
    if (ca.vue !== null && ca.vue !== cb.vue) return ca.vue - cb.vue;
    return rang.get(a.id) - rang.get(b.id);
  });
}

function repete(recette, pile) {
  const sources = new Set(pile.flatMap((r) => r.sources_proteines ?? []));
  return (
    pile.some((r) => r.cuisine === recette.cuisine) ||
    (recette.sources_proteines ?? []).some((source) => sources.has(source))
  );
}

/** Pile de 5 cartes au plus, prises dans l'ordre de `tries` : à chaque carte, la
 * première recette du meilleur palier restant (frigo, vue ou non) qui ne répète
 * ni une cuisine ni une source de protéines de la pile ; à défaut, la première
 * du palier. Choix glouton : simple et prévisible, pas toujours optimal. */
export function composerPile(tries, frigo, historique, maintenant) {
  const auFrigo = new Set(frigo);
  const palier = (recette) => {
    const cle = cleDePriorite(recette, auFrigo, historique, maintenant);
    return `${cle.frigo}|${cle.vue === null}`;
  };
  const restantes = [...tries];
  const pile = [];
  while (pile.length < TAILLE_PILE && restantes.length > 0) {
    const meilleur = palier(restantes[0]);
    const choix = restantes.findIndex((r) => palier(r) === meilleur && !repete(r, pile));
    pile.push(...restantes.splice(Math.max(choix, 0), 1));
  }
  return pile;
}

/** Historique sans les vues de plus de 7 jours. */
export function purgerHistorique(historique, maintenant) {
  return Object.fromEntries(
    Object.entries(historique).filter(([, date]) => maintenant - date <= DUREE_ANTI_REPETITION_MS),
  );
}

/** Nouvel historique où les recettes `ids` sont vues à `maintenant`. */
export function marquerVues(historique, ids, maintenant) {
  return { ...historique, ...Object.fromEntries(ids.map((id) => [id, maintenant])) };
}

/** Les cartes à présenter (5 au plus) et le nombre de recettes qui passent les filtres. */
export function proposer(recettes, { filtres, frigo, historique, masquees, maintenant }) {
  const possibles = filtrer(recettes, filtres, masquees);
  const tries = trier(possibles, frigo, historique, maintenant, graineDuJour(maintenant));
  return { cartes: composerPile(tries, frigo, historique, maintenant), total: possibles.length };
}

const CLE_GROUPE = { cuisines: "cuisine", types: "type_plat" };

/** Puces d'un groupe d'envie ("cuisines" ou "types"), dans l'ordre `ordre` :
 * - `tout` : recettes possibles sans filtre sur ce groupe, active si le groupe est vide ;
 * - `puces` : nombre de recettes si la puce était seule choisie dans son groupe, compte
 *   tenu des autres filtres ; puce à 0 masquée, sauf si elle est sélectionnée. */
export function pucesEnvie(recettes, filtres, masquees, groupe, ordre) {
  const choisies = filtres[groupe];
  const possibles = filtrer(recettes, { ...filtres, [groupe]: [] }, masquees);
  const presentes = new Set(recettes.map((recette) => recette[CLE_GROUPE[groupe]]));
  const puces = ordre
    .filter((valeur) => presentes.has(valeur))
    .map((valeur) => ({
      valeur,
      compte: possibles.filter((recette) => recette[CLE_GROUPE[groupe]] === valeur).length,
      active: choisies.includes(valeur),
    }))
    .filter((puce) => puce.compte > 0 || puce.active);
  return { tout: { compte: possibles.length, active: choisies.length === 0 }, puces };
}

/** Ingrédients des recettes, sans doublon, triés par nom : choix du frigo. */
export function ingredientsDisponibles(recettes) {
  const parId = new Map();
  for (const recette of recettes) {
    for (const ingredient of recette.ingredients) {
      if (!parId.has(ingredient.id)) parId.set(ingredient.id, { id: ingredient.id, nom: ingredient.nom });
    }
  }
  return [...parId.values()].sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
}
