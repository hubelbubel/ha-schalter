"""Gemeinsame Fixtures: echtes Home Assistant mit nachgebautem MQTT und fünf Schaltern."""

from __future__ import annotations

import json
from typing import Any

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_mqtt_message

from custom_components.schalter.const import CONF_BASIS, DOMAIN

GIRA, LIGHTBEE = "0x0000000001700001", "0x0000000001710002"
PAULMANN, YPHIX, XIAOMI = "0xb4e3f90000000003", "0x60a4230000000004", "0x00158d0000000005"


def z2m(ieee: str, name: str, modell: str | None) -> dict[str, Any]:
    return {
        "ieee_address": ieee,
        "friendly_name": name,
        "disabled": False,
        "definition": {"model": modell} if modell else None,
    }


LISTE = [
    z2m("0x00", "Coordinator", None),
    z2m("0x01", "Lampe", "LED2107C4"),
    z2m(GIRA, "Dachgeschoss_Wandschalter", "PTM 215Z"),
    z2m(LIGHTBEE, "Kinderzimmer_Wandschalter", "PTM 215Z"),
    z2m(PAULMANN, "Buero_Wandschalter", "501.34"),
    z2m(YPHIX, "Bad/Wandschalter", "VES-ZB-WAL-012"),
    z2m(XIAOMI, "PC_Schalter", "WXKG01LM"),
]


def liste_senden(
    hass: HomeAssistant, liste: list[dict[str, Any]] = LISTE, retain: bool = True
) -> None:
    """Beim Abonnieren kommt die gespeicherte Liste, jede spätere Änderung ohne ``retain``."""
    async_fire_mqtt_message(hass, "zigbee2mqtt/bridge/devices", json.dumps(liste), retain=retain)


def druecken(hass: HomeAssistant, name: str, *aktionen: str, retain: bool = False) -> None:
    for action in aktionen:
        payload = json.dumps({"action": action, "linkquality": 120})
        async_fire_mqtt_message(hass, f"zigbee2mqtt/{name}", payload, retain=retain)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    """Die Integration aus custom_components laden."""


@pytest.fixture
def expected_lingering_timers() -> bool:
    """Der MQTT-Client von Home Assistant lässt im Test seinen Takt laufen."""
    return True


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, title="Schalter", data={CONF_BASIS: "zigbee2mqtt"})


@pytest.fixture
async def loaded(hass: HomeAssistant, mqtt_mock: Any, entry: MockConfigEntry) -> MockConfigEntry:
    await hass.config.async_update(language="de")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    liste_senden(hass)
    await hass.async_block_till_done()
    return entry
