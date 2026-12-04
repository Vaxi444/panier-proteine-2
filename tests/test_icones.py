"""Icônes de la PWA : PNG valides, à la bonne taille, reproductibles."""

import struct
import zlib
from pathlib import Path

from pipeline.icones import TAILLES, ecrire_icones, icone_png

SIGNATURE_PNG = b"\x89PNG\r\n\x1a\n"


def morceaux(png: bytes) -> list[tuple[bytes, bytes]]:
    """(type, données) de chaque morceau, CRC vérifié."""
    assert png.startswith(SIGNATURE_PNG)
    position, resultat = len(SIGNATURE_PNG), []
    while position < len(png):
        (longueur,) = struct.unpack(">I", png[position : position + 4])
        genre = png[position + 4 : position + 8]
        donnees = png[position + 8 : position + 8 + longueur]
        (crc,) = struct.unpack(">I", png[position + 8 + longueur : position + 12 + longueur])
        assert crc == zlib.crc32(genre + donnees)
        resultat.append((genre, donnees))
        position += 12 + longueur
    return resultat


def pixels(png: bytes) -> tuple[int, int, bytes]:
    parties = morceaux(png)
    largeur, hauteur, profondeur, couleur = struct.unpack(">IIBB", parties[0][1][:10])
    assert (profondeur, couleur) == (8, 2)  # RVB 8 bits
    brut = zlib.decompress(b"".join(d for g, d in parties if g == b"IDAT"))
    return largeur, hauteur, brut


def test_png_valide_et_dimensions() -> None:
    png = icone_png(48)
    parties = morceaux(png)
    assert parties[0][0] == b"IHDR"
    assert parties[-1][0] == b"IEND"
    largeur, hauteur, brut = pixels(png)
    assert (largeur, hauteur) == (48, 48)
    assert len(brut) == 48 * (1 + 48 * 3)


def test_coin_vert_et_centre_clair() -> None:
    taille = 64
    _, _, brut = pixels(icone_png(taille))
    ligne = 1 + taille * 3

    def pixel(x: int, y: int) -> tuple[int, int, int]:
        debut = y * ligne + 1 + x * 3
        return brut[debut], brut[debut + 1], brut[debut + 2]

    assert pixel(0, 0) == (0x1E, 0x6B, 0x45)
    assert pixel(taille // 2, taille // 2) != (0x1E, 0x6B, 0x45)


def test_reproductible() -> None:
    assert icone_png(32) == icone_png(32)


def test_ecrire_icones(tmp_path: Path) -> None:
    chemins = ecrire_icones(tmp_path)
    assert sorted(c.name for c in chemins) == sorted(f"icone-{t}.png" for t in TAILLES)
    for chemin in chemins:
        taille = int(chemin.stem.split("-")[1])
        assert pixels(chemin.read_bytes())[:2] == (taille, taille)
