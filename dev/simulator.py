#!/usr/bin/env python3
"""Simulator: MQTT-Broker und Nachbau von Zigbee2MQTT mit fünf Schaltern und drei Lampen.

Veröffentlicht die Geräteliste wie Zigbee2MQTT (``bridge/devices``, gespeichert) und drückt alle
paar Sekunden Tasten mit den Meldungen aus der Zigbee2MQTT-Dokumentation. Die Lampen kommen über
MQTT-Discovery und folgen ihren Befehlen.

Aufruf (im Hauptordner, in der .venv):  python dev/simulator.py
Broker: 127.0.0.1:1883 ohne Anmeldung.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from typing import Any

from amqtt.broker import Broker
import paho.mqtt.client as mqtt

BASIS = "zigbee2mqtt"
SCHALTER = [
    ("0x0000000001700001", "Dachgeschoss_Wandschalter", "PTM 215Z"),
    ("0x0000000001710002", "Kinderzimmer_Wandschalter", "PTM 215Z"),
    ("0xb4e3f90000000003", "Buero_Wandschalter", "501.34"),
    ("0x60a4230000000004", "Badezimmer_Wandschalter", "VES-ZB-WAL-012"),
    ("0x00158d0000000005", "PC_Schalter", "WXKG01LM"),
]
LAMPEN = {"flur": "Flur", "buero": "Büro", "dachgeschoss": "Dachgeschoss"}
# Schalter, dann abwechselnd Meldung und Pause in Sekunden
SZENEN: list[tuple[str, list[str | float]]] = [
    ("Dachgeschoss_Wandschalter", ["press_1", 0.1, "release_1"]),
    ("Dachgeschoss_Wandschalter", ["press_1", 0.1, "release_1", 0.1, "press_1", 0.1, "release_1"]),
    ("Dachgeschoss_Wandschalter", ["press_2", 1.6, "release_2"]),
    ("Buero_Wandschalter", ["on_1"]),
    ("Buero_Wandschalter", ["brightness_move_up_2", 1.5, "brightness_stop_2"]),
    ("Badezimmer_Wandschalter", ["off_3"]),
    ("PC_Schalter", ["double"]),
]


class Zigbee2Mqtt:
    """Die nachgebaute Gegenstelle."""

    def __init__(self) -> None:
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.on_connect = self._verbunden
        self.client.on_message = self._befehl
        self.lampen: dict[str, dict[str, Any]] = {k: {"state": "ON", "brightness": 90} for k in LAMPEN}

    def senden(self, thema: str, daten: Any, retain: bool = False) -> None:
        self.client.publish(thema, json.dumps(daten), retain=retain)

    def _verbunden(self, *_: Any) -> None:
        liste = [
            {"ieee_address": i, "friendly_name": n, "disabled": False, "definition": {"model": m}}
            for i, n, m in SCHALTER
        ]
        self.senden(f"{BASIS}/bridge/devices", liste, retain=True)
        for key, name in LAMPEN.items():
            config = {
                "name": name, "unique_id": f"lampe_{key}", "schema": "json", "brightness": True,
                "supported_color_modes": ["brightness"], "default_entity_id": f"light.{key}",
                "state_topic": f"{BASIS}/{key}", "command_topic": f"{BASIS}/{key}/set",
            }  # fmt: skip
            self.senden(f"homeassistant/light/{key}/config", config, retain=True)
            self.senden(f"{BASIS}/{key}", self.lampen[key], retain=True)
        self.client.subscribe(f"{BASIS}/+/set")

    def _befehl(self, _c: Any, _u: Any, msg: mqtt.MQTTMessage) -> None:
        key = msg.topic.split("/")[1]
        neu = {k: v for k, v in json.loads(msg.payload).items() if k in ("state", "brightness")}
        print(f"Lampe {key}: {neu}", flush=True)
        self.lampen[key].update(neu)
        self.senden(f"{BASIS}/{key}", self.lampen[key], retain=True)

    def druecken(self) -> None:
        while True:
            for name, folge in SZENEN:
                for teil in folge:
                    if isinstance(teil, str):
                        self.senden(f"{BASIS}/{name}", {"action": teil, "linkquality": 120})
                    else:
                        time.sleep(teil)
                time.sleep(1.5)


async def main() -> None:
    broker = Broker(
        {
            "listeners": {"default": {"type": "tcp", "bind": "127.0.0.1:1883"}},
            "plugins": {"amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True}},
        }
    )
    await broker.start()
    z2m = Zigbee2Mqtt()
    await asyncio.to_thread(z2m.client.connect, "127.0.0.1", 1883)
    z2m.client.loop_start()
    threading.Thread(target=z2m.druecken, daemon=True).start()
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
