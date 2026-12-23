"""Die Schaltermodelle: welche Tasten sie haben und was Zigbee2MQTT je Taste meldet.

Quelle der Meldungen: Gerätedokumentation von Zigbee2MQTT, Feld ``action``. An der Anlage noch
nicht geprüft.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final, Literal

type Signal = Literal["druck", "los", "klick", "halten", "stopp"]
"""druck/los: Taste geht runter/hoch, alles Weitere wird berechnet. klick: fertiger Klick des
Schalters. halten/stopp: der Schalter meldet selbst, dass gehalten bzw. losgelassen wird."""


@dataclass(frozen=True)
class Taste:
    """Eine Taste; ``name`` ist deutsch und beschreibt die Lage."""

    key: str
    name: str


@dataclass(frozen=True)
class Meldung:
    """Bedeutung eines Werts von ``action``. ``tasten`` sind mehrere, wenn der Schalter nur die
    Wippe nennt (Stopp gilt für die Taste, die gerade gehalten wird)."""

    signal: Signal
    tasten: tuple[str, ...]
    anzahl: int = 1


@dataclass(frozen=True)
class Modell:
    """Ein Schaltermodell von Zigbee2MQTT."""

    name: str
    bilder: tuple[str, ...]
    """Bilder im Panel, die zu diesem Modell passen; das erste ist die Vorgabe."""
    tasten: tuple[Taste, ...]
    meldungen: Mapping[str, Meldung]
    klicks_fertig: bool = False
    """Der Schalter zählt Mehrfachklicks selbst."""
    halten_max_s: float = 15.0
    """Bleibt das Loslassen aus, endet das Halten nach dieser Zeit."""

    @property
    def arten(self) -> tuple[str, ...]:
        if self.klicks_fertig:
            return ("einfach", "zweifach", "dreifach", "halten")
        return ("einfach", "zweifach", "halten")


VIER: Final = (
    Taste("1", "Links oben"),
    Taste("2", "Links unten"),
    Taste("3", "Rechts oben"),
    Taste("4", "Rechts unten"),
)


def _druck_und_los(tasten: tuple[Taste, ...]) -> dict[str, Meldung]:
    out: dict[str, Meldung] = {}
    for t in tasten:
        out[f"press_{t.key}"] = Meldung("druck", (t.key,))
        out[f"release_{t.key}"] = Meldung("los", (t.key,))
    return out


def _an_aus(paare: tuple[tuple[str, str], ...]) -> dict[str, Meldung]:
    """Schalter mit An/Aus-Paaren: on_N, off_N, brightness_move_up/down_N, brightness_stop_N."""
    out: dict[str, Meldung] = {}
    for n, (an, aus) in enumerate(paare, start=1):
        out[f"on_{n}"] = Meldung("klick", (an,))
        out[f"off_{n}"] = Meldung("klick", (aus,))
        out[f"brightness_move_up_{n}"] = Meldung("halten", (an,))
        out[f"brightness_move_down_{n}"] = Meldung("halten", (aus,))
        out[f"brightness_stop_{n}"] = Meldung("stopp", (an, aus))
        out[f"stop_{n}"] = Meldung("stopp", (an, aus))
    return out


MODELLE: Final[dict[str, Modell]] = {
    "PTM 215Z": Modell(
        "EnOcean PTM 215Z (Friends of Hue)", ("gira", "lightbee"), VIER, _druck_und_los(VIER)
    ),
    "501.34": Modell("Paulmann 501.34", ("paulmann",), VIER, _an_aus((("1", "2"), ("3", "4")))),
    "VES-ZB-WAL-012": Modell(
        "YPHIX / Vesternet, 8 Tasten",
        ("yphix",),
        tuple(
            Taste(f"{seite}{n}", f"Reihe {n} {name}")
            for n in range(1, 5)
            for seite, name in (("an", "links"), ("aus", "rechts"))
        ),
        _an_aus(tuple((f"an{n}", f"aus{n}") for n in range(1, 5))),
    ),
    "WXKG01LM": Modell(
        "Xiaomi WXKG01LM",
        ("xiaomi",),
        (Taste("1", "Taste"),),
        {
            "single": Meldung("klick", ("1",), 1),
            "double": Meldung("klick", ("1",), 2),
            "triple": Meldung("klick", ("1",), 3),
            "hold": Meldung("halten", ("1",)),
            "release": Meldung("stopp", ("1",)),
        },
        klicks_fertig=True,
        # Zigbee2MQTT meldet das Loslassen nur bis 4 s nach „hold“ (hold_timeout_expire).
        halten_max_s=4.5,
    ),
}


@dataclass(frozen=True)
class Geraet:
    """Ein Schalter aus der Geräteliste von Zigbee2MQTT."""

    ieee: str
    name: str
    """Name in Zigbee2MQTT; aus ihm entsteht das MQTT-Thema."""
    modell: str


def geraete_lesen(liste: Any) -> list[Geraet]:
    """Bekannte Schalter aus ``<Basis>/bridge/devices``; alles andere wird übergangen."""
    if not isinstance(liste, list):
        return []
    gefunden = []
    for eintrag in liste:
        if not isinstance(eintrag, dict) or eintrag.get("disabled"):
            continue
        modell = (eintrag.get("definition") or {}).get("model")
        ieee, name = eintrag.get("ieee_address"), eintrag.get("friendly_name")
        if modell in MODELLE and isinstance(ieee, str) and isinstance(name, str):
            gefunden.append(Geraet(ieee, name, modell))
    return gefunden
