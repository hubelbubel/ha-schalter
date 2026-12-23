"""Einrichtung: Basis-Thema von Zigbee2MQTT eingeben, Geräteliste abwarten, anlegen."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import json
from typing import Any

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import TextSelector
import probatio

from .const import BASIS_VORGABE, CONF_BASIS, DOMAIN
from .geraet import geraete_lesen

TITLE = "Schalter"
WARTEN_S = 5


def _schema(defaults: Mapping[str, Any]) -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(
                CONF_BASIS, default=defaults.get(CONF_BASIS, BASIS_VORGABE)
            ): TextSelector()
        }
    )


async def _pruefen(hass: HomeAssistant, basis: str) -> str | None:
    """Fehlerschlüssel oder None. Zigbee2MQTT hält die Geräteliste im Broker bereit."""
    if not basis or "+" in basis or "#" in basis:
        return "basis_ungueltig"
    if not await mqtt.async_wait_for_mqtt_client(hass):
        return "mqtt_fehlt"
    liste: asyncio.Future[str] = hass.loop.create_future()

    @callback
    def da(msg: mqtt.ReceiveMessage) -> None:
        if not liste.done():
            liste.set_result(str(msg.payload))

    try:
        ab = await mqtt.async_subscribe(hass, f"{basis}/bridge/devices", da)
    except HomeAssistantError:
        return "mqtt_fehlt"
    try:
        async with asyncio.timeout(WARTEN_S):
            gefunden = geraete_lesen(json.loads(await liste))
    except (TimeoutError, ValueError):  # fmt: skip
        return "keine_antwort"
    finally:
        ab()
    return None if gefunden else "keine_schalter"


class SchalterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Richtet die Integration ein."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._schritt("user", user_input, {})

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._schritt("reconfigure", user_input, self._get_reconfigure_entry().data)

    async def _schritt(
        self, step: str, user_input: dict[str, Any] | None, vorgabe: Mapping[str, Any]
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_BASIS: user_input[CONF_BASIS].strip().strip("/")}
            if fehler := await _pruefen(self.hass, data[CONF_BASIS]):
                errors["base"] = fehler
            elif step == "user":
                return self.async_create_entry(title=TITLE, data=data)
            else:
                return self.async_update_reload_and_abort(self._get_reconfigure_entry(), data=data)
        return self.async_show_form(
            step_id=step, data_schema=_schema(user_input or vorgabe), errors=errors
        )
