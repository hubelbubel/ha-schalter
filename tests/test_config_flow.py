"""Einrichtung und Ändern des Basis-Themas."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.schalter import config_flow
from custom_components.schalter.const import CONF_BASIS, DOMAIN

from .conftest import LISTE, liste_senden


async def _eingeben(
    hass: HomeAssistant, flow_id: str, basis: str, liste: list[dict[str, Any]] | None
) -> Any:
    aufgabe = hass.async_create_task(
        hass.config_entries.flow.async_configure(flow_id, {CONF_BASIS: basis})
    )
    if liste is not None:
        for _ in range(5):
            await asyncio.sleep(0.01)
            liste_senden(hass, liste)
    return await aufgabe


async def test_einrichten_mit_fehlern(hass: HomeAssistant, mqtt_mock: Any) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    flow = result["flow_id"]
    with patch.object(config_flow, "WARTEN_S", 0.05):
        assert (await _eingeben(hass, flow, "a/#", None))["errors"] == {"base": "basis_ungueltig"}
        assert (await _eingeben(hass, flow, "leer", None))["errors"] == {"base": "keine_antwort"}
    result = await _eingeben(hass, flow, "zigbee2mqtt", LISTE[:2])
    assert result["errors"] == {"base": "keine_schalter"}
    result = await _eingeben(hass, flow, " zigbee2mqtt/ ", LISTE)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_BASIS: "zigbee2mqtt"}


async def test_ohne_mqtt(hass: HomeAssistant) -> None:
    assert await config_flow._pruefen(hass, "zigbee2mqtt") == "mqtt_fehlt"


async def test_nur_einmal(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_basis_aendern(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    result = await loaded.start_reconfigure_flow(hass)
    result = await _eingeben(hass, result["flow_id"], "zigbee2mqtt", LISTE)
    assert result["reason"] == "reconfigure_successful"
