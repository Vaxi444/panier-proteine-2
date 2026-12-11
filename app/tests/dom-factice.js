// DOM minimal pour construire les écrans dans node:test, sans dépendance : juste ce
// qu'utilisent dom.js et les écrans (éléments, attributs, texte, écouteurs).

class NoeudFactice {
  constructor() {
    this.enfants = [];
    this.parentElement = null;
  }

  append(...noeuds) {
    for (const noeud of noeuds) {
      noeud.parentElement = this;
      this.enfants.push(noeud);
    }
  }

  get textContent() {
    return this.enfants.map((enfant) => enfant.textContent).join("");
  }
}

class TexteFactice extends NoeudFactice {
  constructor(texte) {
    super();
    this.texte = texte;
  }

  get textContent() {
    return this.texte;
  }
}

class ElementFactice extends NoeudFactice {
  constructor(balise) {
    super();
    this.balise = balise;
    this.attributs = new Map();
    this.ecouteurs = new Map();
    this.className = "";
    this.style = {};
    this.classList = { toggle: () => {}, add: () => {}, remove: () => {} };
  }

  setAttribute(nom, valeur) {
    this.attributs.set(nom, String(valeur));
  }

  getAttribute(nom) {
    return this.attributs.get(nom) ?? null;
  }

  addEventListener(type, ecouteur) {
    this.ecouteurs.set(type, [...(this.ecouteurs.get(type) ?? []), ecouteur]);
  }

  /** Déclenche les écouteurs `type` (clic simulé). */
  declencher(type) {
    for (const ecouteur of this.ecouteurs.get(type) ?? []) ecouteur({ target: this, preventDefault() {} });
  }

  replaceChildren(...noeuds) {
    this.enfants = [];
    this.append(...noeuds);
  }

  /** Tous les éléments descendants. */
  descendants() {
    return this.enfants
      .filter((enfant) => enfant instanceof ElementFactice)
      .flatMap((enfant) => [enfant, ...enfant.descendants()]);
  }

  parId(id) {
    return this.descendants().find((element) => element.getAttribute("id") === id) ?? null;
  }
}

/** Installe le DOM factice dans `globalThis` ; rend le conteneur d'écran. */
export function installerDomFactice() {
  globalThis.Node = NoeudFactice;
  globalThis.requestAnimationFrame = () => 0;
  globalThis.document = {
    createElement: (balise) => new ElementFactice(balise),
    createElementNS: (_espace, balise) => new ElementFactice(balise),
    createTextNode: (texte) => new TexteFactice(texte),
    getElementById: () => null,
    querySelectorAll: () => [],
    querySelector: () => null,
  };
  return new ElementFactice("main");
}
