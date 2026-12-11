// Stockage local (localStorage) : chaque lecture et écriture est protégée,
// car Safari peut refuser l'accès (navigation privée, quota, réglages).

const PREFIXE = "panier-proteine:";

function stockageParDefaut() {
  try {
    return globalThis.localStorage;
  } catch {
    return undefined;
  }
}

/** Valeur JSON enregistrée sous `cle`, ou `defaut` si absente, illisible ou inaccessible. */
export function lire(cle, defaut, stockage = stockageParDefaut()) {
  try {
    const texte = stockage.getItem(PREFIXE + cle);
    return texte === null ? defaut : JSON.parse(texte);
  } catch {
    return defaut;
  }
}

/** Enregistre `valeur` en JSON ; renvoie false si le stockage a refusé. */
export function ecrire(cle, valeur, stockage = stockageParDefaut()) {
  try {
    stockage.setItem(PREFIXE + cle, JSON.stringify(valeur));
    return true;
  } catch {
    return false;
  }
}
