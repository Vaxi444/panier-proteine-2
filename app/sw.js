// Service worker simple : réseau d'abord, cache en secours.
// En ligne, l'appli et les recettes sont toujours à jour ; hors ligne, la
// dernière version reçue est servie. Tous les fichiers sont pré-chargés à
// l'installation pour que l'appli marche hors ligne dès la première visite.

// Remplacé par le commit publié au déploiement (.github/workflows/qualite.yml) :
// chaque version publiée change ce fichier, le navigateur installe le nouveau
// service worker et l'activation supprime les caches des versions précédentes.
const VERSION = "dev";
const CACHE = `panier-proteine-${VERSION}`;

const FICHIERS = [
  "./",
  "index.html",
  "style.css",
  "manifest.webmanifest",
  "data/recettes.json",
  "fonts/inter-latin.woff2",
  "fonts/space-grotesk-latin.woff2",
  "icones/icone-180.png",
  "icones/icone-192.png",
  "icones/icone-512.png",
  "js/app.js",
  "js/affichage.js",
  "js/dom.js",
  "js/liste-courses.js",
  "js/navigation.js",
  "js/recommandation.js",
  "js/stockage.js",
  "js/ecrans/commun.js",
  "js/ecrans/courses.js",
  "js/ecrans/filtres.js",
  "js/ecrans/pile.js",
  "js/ecrans/recette.js",
];

self.addEventListener("install", (evenement) => {
  evenement.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(FICHIERS))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (evenement) => {
  evenement.waitUntil(
    caches
      .keys()
      .then((noms) => Promise.all(noms.filter((nom) => nom !== CACHE).map((nom) => caches.delete(nom))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (evenement) => {
  const requete = evenement.request;
  if (requete.method !== "GET" || new URL(requete.url).origin !== self.location.origin) return;
  evenement.respondWith(
    fetch(requete)
      .then((reponse) => {
        if (reponse.ok) {
          const copie = reponse.clone();
          caches.open(CACHE).then((cache) => cache.put(requete, copie));
        }
        return reponse;
      })
      .catch(() =>
        caches
          .match(requete, { ignoreSearch: true })
          .then((trouvee) => trouvee ?? (requete.mode === "navigate" ? caches.match("index.html") : Response.error())),
      ),
  );
});
