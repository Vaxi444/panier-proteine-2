"""Icônes PNG de la PWA, dessinées par le code (bibliothèque standard seulement).

Motif : une assiette vue de dessus (disque blanc, garniture vert clair) sur le
vert de l'appli. Le motif tient dans la zone sûre des icônes "maskable"
(cercle de 80 % du côté), donc une même image sert partout.

Usage : python -m pipeline.icones  (écrit app/icones/icone-<taille>.png)
"""

import math
import struct
import sys
import zlib
from pathlib import Path

# 180 : écran d'accueil iPhone (apple-touch-icon) ; 192 et 512 : manifest.
TAILLES = (180, 192, 512)

FOND = (0x1E, 0x6B, 0x45)
ASSIETTE = (0xFF, 0xFF, 0xFF)
GARNITURE = (0x9C, 0xCB, 0x5B)

# Rayons en fraction du côté.
RAYON_ASSIETTE = 0.30
RAYON_GARNITURE = 0.18

Couleur = tuple[int, int, int]


def _melange(dessous: Couleur, dessus: Couleur, part: float) -> Couleur:
    r, v, b = (round(a + (c - a) * part) for a, c in zip(dessous, dessus, strict=True))
    return r, v, b


def _couverture(distance: float, rayon: float) -> float:
    """Part du pixel couverte par le disque (bord lissé sur un pixel)."""
    return min(1.0, max(0.0, rayon - distance + 0.5))


def _pixel(x: int, y: int, taille: int) -> Couleur:
    centre = taille / 2
    distance = math.hypot(x + 0.5 - centre, y + 0.5 - centre)
    couleur = _melange(FOND, ASSIETTE, _couverture(distance, RAYON_ASSIETTE * taille))
    return _melange(couleur, GARNITURE, _couverture(distance, RAYON_GARNITURE * taille))


def _morceau(genre: bytes, donnees: bytes) -> bytes:
    crc = zlib.crc32(genre + donnees)
    return struct.pack(">I", len(donnees)) + genre + donnees + struct.pack(">I", crc)


def icone_png(taille: int) -> bytes:
    """PNG RVB 8 bits, carré de `taille` pixels."""
    lignes = bytearray()
    for y in range(taille):
        lignes.append(0)  # filtre "aucun"
        for x in range(taille):
            lignes.extend(_pixel(x, y, taille))
    entete = struct.pack(">IIBBBBB", taille, taille, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _morceau(b"IHDR", entete)
        + _morceau(b"IDAT", zlib.compress(bytes(lignes), 9))
        + _morceau(b"IEND", b"")
    )


def ecrire_icones(dossier: Path) -> list[Path]:
    dossier.mkdir(parents=True, exist_ok=True)
    chemins = []
    for taille in TAILLES:
        chemin = dossier / f"icone-{taille}.png"
        chemin.write_bytes(icone_png(taille))
        chemins.append(chemin)
    return chemins


def main() -> int:
    racine = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    for chemin in ecrire_icones(racine / "app" / "icones"):
        print(chemin)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
