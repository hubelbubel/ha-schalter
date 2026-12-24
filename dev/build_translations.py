#!/usr/bin/env python3
"""Erzeugt strings.json, translations/de.json und translations/en.json aus einer Quelle.

Aufruf (im Hauptordner):  python dev/build_translations.py
Texte nur hier ändern; die JSON-Dateien sind generiert. Jeder Text ist (deutsch, englisch).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DOMAIN = "schalter"
ROOT = Path(__file__).parents[1] / "custom_components" / DOMAIN

T = tuple[str, str]

DATA: dict[str, dict[str, T]] = {
    "basis": {
        "data": ("Basis-Thema von Zigbee2MQTT", "Zigbee2MQTT base topic"),
        "help": (
            "Steht in Zigbee2MQTT unter Einstellungen → MQTT. Fast immer „zigbee2mqtt“.",
            "Found in Zigbee2MQTT under Settings → MQTT. Almost always “zigbee2mqtt”.",
        ),
    }
}
CONFIG: dict[str, Any] = {
    "step": {
        "user": {
            "title": ("Schalter einrichten", "Set up switches"),
            "description": (
                "Die Schalter werden aus Zigbee2MQTT übernommen. Tasten belegst du danach in der Seitenleiste unter „Schalter“.",
                "The switches are taken from Zigbee2MQTT. Assign buttons afterwards in the sidebar under “Schalter”.",
            ),
        },
        "reconfigure": {"title": ("Basis-Thema ändern", "Change base topic")},
    },
    "error": {
        "basis_ungueltig": ("Das Thema darf nicht leer sein und kein + oder # enthalten.", "The topic must not be empty or contain + or #."),
        "mqtt_fehlt": ("Die MQTT-Integration ist nicht verbunden.", "The MQTT integration is not connected."),
        "keine_antwort": ("Unter diesem Thema gibt es keine Geräteliste von Zigbee2MQTT.", "No Zigbee2MQTT device list was found under this topic."),
        "keine_schalter": ("Zigbee2MQTT kennt keinen der unterstützten Schalter.", "Zigbee2MQTT knows none of the supported switches."),
    },
    "abort": {
        "single_instance_allowed": ("Schalter ist schon eingerichtet.", "Already configured."),
        "reconfigure_successful": ("Das Basis-Thema wurde geändert.", "The base topic was changed."),
    },
}
EREIGNISSE: dict[str, T] = {
    "single_press": ("Einfach gedrückt", "Single press"),
    "double_press": ("Zweifach gedrückt", "Double press"),
    "triple_press": ("Dreifach gedrückt", "Triple press"),
    "long_press_start": ("Halten beginnt", "Long press start"),
    "long_press_end": ("Losgelassen", "Long press end"),
}
TASTEN: dict[str, T] = {
    "taste": ("Taste", "Button"),
    "taste_1": ("Links oben", "Top left"),
    "taste_2": ("Links unten", "Bottom left"),
    "taste_3": ("Rechts oben", "Top right"),
    "taste_4": ("Rechts unten", "Bottom right"),
    **{f"taste_an{n}": (f"Reihe {n} links", f"Row {n} left") for n in range(1, 5)},
    **{f"taste_aus{n}": (f"Reihe {n} rechts", f"Row {n} right") for n in range(1, 5)},
}
DIENSTE: dict[str, dict[str, T]] = {
    "licht_umschalten": {
        "name": ("Lichter gemeinsam umschalten", "Toggle lights together"),
        "description": (
            "Brennt mindestens eine Lampe des Ziels, gehen alle aus, sonst gehen alle an.",
            "If at least one light of the target is on, all are turned off, otherwise all are turned on.",
        ),
    }
}
EXCEPTIONS: dict[str, T] = {
    "mqtt_fehlt": ("Die MQTT-Integration ist nicht bereit.", "The MQTT integration is not ready."),
    "keine_lampe": ("Im gewählten Ziel gibt es keine erreichbare Lampe.", "The selected target has no available light."),
    "nicht_belegt": ("Hier ist keine gültige Aktion hinterlegt.", "No valid action is assigned here."),
    "noch_vorhanden": ("Diesen Schalter gibt es in Zigbee2MQTT noch. Lösche ihn zuerst dort.", "This switch still exists in Zigbee2MQTT. Delete it there first."),
    "raum_unbekannt": ("Diesen Bereich gibt es in Home Assistant nicht mehr.", "This area no longer exists in Home Assistant."),
    "unbekannt": ("Diesen Schalter oder diese Taste gibt es nicht.", "This switch or button does not exist."),
    "ungueltig": ("Home Assistant versteht die Aktion nicht: {error}", "Home Assistant does not understand the action: {error}"),
}


def pick(value: Any, lang: int) -> Any:
    """Wählt aus (deutsch, englisch) rekursiv eine Sprache."""
    if isinstance(value, tuple):
        return value[lang]
    if isinstance(value, dict):
        return {k: pick(v, lang) for k, v in value.items()}
    return value


def build(lang: int) -> dict[str, Any]:
    config = pick(CONFIG, lang)
    for step in config["step"].values():
        step["data"] = {k: v["data"][lang] for k, v in DATA.items()}
        step["data_description"] = {k: v["help"][lang] for k, v in DATA.items()}
    arten = {"event_type": {"state": pick(EREIGNISSE, lang)}}
    return {
        "config": config,
        "entity": {
            "event": {k: {"name": v[lang], "state_attributes": arten} for k, v in TASTEN.items()}
        },
        "services": pick(DIENSTE, lang),
        "exceptions": {k: {"message": v[lang]} for k, v in EXCEPTIONS.items()},
    }


def main() -> None:
    dump = lambda d: json.dumps(d, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "translations").mkdir(exist_ok=True)
    (ROOT / "strings.json").write_text(dump(build(1)))
    (ROOT / "translations" / "en.json").write_text(dump(build(1)))
    (ROOT / "translations" / "de.json").write_text(dump(build(0)))


if __name__ == "__main__":
    main()
