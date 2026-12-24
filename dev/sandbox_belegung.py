#!/usr/bin/env python3
"""Belegungen für den Sandkasten als Websocket-Befehle (sandbox.json, ``ws_befehle``)."""

from __future__ import annotations

import json
import time

GIRA, PAULMANN = "0x0000000001700001", "0xb4e3f90000000003"


def belegen(ieee: str, taste: str, art: str, wert: dict[str, object]) -> dict[str, object]:
    return {"type": "schalter/belegen", "ieee": ieee, "taste": taste, "art": art, "wert": wert}


def licht(dienst: str, lampe: str) -> dict[str, object]:
    return {"aktionen": [{"action": f"light.{dienst}", "target": {"entity_id": [lampe]}}]}


def dimmen(lampe: str, richtung: str) -> dict[str, object]:
    return {"dimmen": {"lampen": [lampe], "richtung": richtung, "schritt": 6}}


time.sleep(3)  # Die Geräteliste kommt kurz nach der Einrichtung
print(
    json.dumps(
        [
            {"type": "config/area_registry/create", "name": "Dachgeschoss"},
            {"type": "config/floor_registry/create", "name": "Oben"},
            {"type": "config/area_registry/update", "area_id": "dachgeschoss", "floor_id": "oben"},
            *(
                {"type": "config/entity_registry/update", "entity_id": e, "area_id": "dachgeschoss"}
                for e in ("light.dachgeschoss", "light.flur")
            ),
            belegen(
                PAULMANN,
                "2",
                "einfach",
                {
                    "aktionen": [
                        {"action": "schalter.licht_umschalten", "target": {"floor_id": ["oben"]}}
                    ]
                },
            ),
            {"type": "schalter/ansicht", "ieee": GIRA, "raum": "dachgeschoss"},
            belegen(GIRA, "1", "einfach", licht("toggle", "light.dachgeschoss")),
            belegen(GIRA, "1", "zweifach", licht("toggle", "light.flur")),
            belegen(GIRA, "2", "halten", dimmen("light.dachgeschoss", "dunkler")),
            belegen(PAULMANN, "1", "einfach", licht("toggle", "light.buero")),
            belegen(PAULMANN, "3", "halten", dimmen("light.buero", "heller")),
        ]
    )
)
