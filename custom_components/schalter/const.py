"""Konstanten der Integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "schalter"
VERSION: Final = "0.2.0"

CONF_BASIS: Final = "basis"
BASIS_VORGABE: Final = "zigbee2mqtt"

PANEL_URL: Final = "schalter"
STATIC_URL: Final = "/schalter_static"

STORAGE_KEY: Final = "schalter.daten"
STORAGE_VERSION: Final = 1

ARTEN: Final = ("einfach", "zweifach", "dreifach", "halten")

# Ereignisse der Tasten. Eigene Texte statt der Konstanten aus homeassistant.components.event:
# Deren Namen für Mehrfachklicks haben sich 2026 geändert, eigene Automationen sollen halten.
EREIGNISSE: Final = {
    "einfach": "single_press",
    "zweifach": "double_press",
    "dreifach": "triple_press",
    "halten": "long_press_start",
    "loslassen": "long_press_end",
}

DOPPELKLICK_MS: Final = (200, 800, 350)
"""Kleinster, größter und vorgegebener Wert."""
HALTEN_MS: Final = (300, 1500, 500)

DIMM_TAKT_S: Final = 0.25
VERLAUF_MAX: Final = 60
