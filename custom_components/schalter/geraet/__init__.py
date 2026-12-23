"""Schalter-Bibliothek ohne Home Assistant: Modelle, Klickerkennung, Dimmen."""

from .dimmen import helligkeiten
from .erkennung import Erkennung, Klick, Zeiten
from .modelle import MODELLE, Geraet, Modell, Taste, geraete_lesen

__all__ = [
    "MODELLE",
    "Erkennung",
    "Geraet",
    "Klick",
    "Modell",
    "Taste",
    "Zeiten",
    "geraete_lesen",
    "helligkeiten",
]
