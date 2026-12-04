// Construction du DOM sans innerHTML : les textes des données sont toujours
// insérés comme texte, jamais interprétés comme HTML.

/**
 * el("button", { class: "puce", onclick: f, "aria-pressed": "true" }, "Asiatique")
 * Attributs : "on..." = écouteur, valeur false/null/undefined = attribut absent.
 */
export function el(balise, attributs = {}, ...enfants) {
  const element = document.createElement(balise);
  for (const [nom, valeur] of Object.entries(attributs)) {
    if (valeur === false || valeur === null || valeur === undefined) continue;
    if (nom.startsWith("on")) element.addEventListener(nom.slice(2), valeur);
    else if (nom === "class") element.className = valeur;
    else element.setAttribute(nom, valeur === true ? "" : String(valeur));
  }
  for (const enfant of enfants.flat()) {
    if (enfant === null || enfant === undefined || enfant === false) continue;
    element.append(enfant instanceof Node ? enfant : document.createTextNode(String(enfant)));
  }
  return element;
}

const SVG = "http://www.w3.org/2000/svg";

/** Petite icône à trait (chemin SVG), décorative. */
export function icone(chemin, { taille = 22, couleur = "currentColor", epaisseur = 2 } = {}) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("width", taille);
  svg.setAttribute("height", taille);
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", couleur);
  svg.setAttribute("stroke-width", epaisseur);
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  const trace = document.createElementNS(SVG, "path");
  trace.setAttribute("d", chemin);
  svg.append(trace);
  return svg;
}

export const ICONES = {
  retour: "M15 18l-6-6 6-6",
  croix: "M6 6l12 12M18 6L6 18",
  coche: "M5 12.5l4.5 4.5L19 7.5",
};
