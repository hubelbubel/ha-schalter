"""Dimmen beim Halten: die nächste Helligkeit jeder Lampe."""

from __future__ import annotations

from collections.abc import Mapping

DUNKELSTE = 3
HELLSTE = 255


def helligkeiten(stand: Mapping[str, int], richtung: int, schritt_prozent: int) -> dict[str, int]:
    """Ein Schritt heller (1) oder dunkler (-1), Helligkeit 0 bis 255.

    Dunkler schaltet nie aus: Bei ``DUNKELSTE`` ist Schluss, ausgeschaltete Lampen bleiben aus.
    Genannt werden nur Lampen, die sich ändern.
    """
    schritt = max(1, round(HELLSTE * schritt_prozent / 100)) * richtung
    neu = {}
    for lampe, alt in stand.items():
        if alt == 0 and richtung < 0:
            continue
        wert = max(DUNKELSTE, min(HELLSTE, alt + schritt))
        if wert != alt:
            neu[lampe] = wert
    return neu
