// Recommandation déterministe, côté client : fonctions pures, sans accès au DOM
// ni au stockage. Règles (SPEC section 6, moment A) :
// - filtres stricts : envie (ET entre cuisines et types de plat, OU dans un groupe,
//   groupe vide = pas de filtre), budget par portion, temps total, équipement,
//   recettes masquées exclues ;
// - tri : ingrédients du frigo utilisés, puis recettes non vues depuis 7 jours,
//   puis vues le plus anciennement, puis identifiant (résultat déterministe) ;
// - moins de 5 résultats : on rend ce qu'il y a, rien n'est inventé.

export const TAILLE_PILE = 5;
export const JOUR_MS = 24 * 60 * 60 * 1000;
export const DUREE_ANTI_REPETITION_MS = 7 * JOUR_MS;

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
      recette.equipement.every((appareil) => equipement.has(appareil)),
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

/** Copie triée : frigo, puis non vues récemment, puis plus anciennement vues, puis id. */
export function trier(recettes, frigo, historique, maintenant) {
  const auFrigo = new Set(frigo);
  const cles = new Map(
    recettes.map((recette) => [
      recette.id,
      { frigo: nombreDuFrigo(recette, auFrigo), vue: vueRecente(historique, recette.id, maintenant) },
    ]),
  );
  return [...recettes].sort((a, b) => {
    const ca = cles.get(a.id);
    const cb = cles.get(b.id);
    if (ca.frigo !== cb.frigo) return cb.frigo - ca.frigo;
    if ((ca.vue === null) !== (cb.vue === null)) return ca.vue === null ? -1 : 1;
    if (ca.vue !== null && ca.vue !== cb.vue) return ca.vue - cb.vue;
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });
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
  const tries = trier(possibles, frigo, historique, maintenant);
  return { cartes: tries.slice(0, TAILLE_PILE), total: possibles.length };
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
