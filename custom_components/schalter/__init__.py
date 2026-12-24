"""Schalter: Klicks von Zigbee2MQTT-Schaltern erkennen und mit Aktionen belegen."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, mqtt, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from . import websocket, ziele
from .const import DOMAIN, PANEL_URL, STATIC_URL, STORAGE_KEY, STORAGE_VERSION, VERSION
from .zentrale import SchalterConfigEntry, Zentrale

PLATFORMS: list[Platform] = [Platform.EVENT]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Einmal je Start: Datei des Panels, Websocket-Befehle und Dienst bereitstellen."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), True)]
    )
    websocket.async_register(hass)
    ziele.async_register(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SchalterConfigEntry) -> bool:
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="mqtt_fehlt")
    zentrale = Zentrale(hass, entry)
    await zentrale.async_starten()
    entry.runtime_data = zentrale
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="schalter-panel",
        sidebar_title="Schalter",
        sidebar_icon="mdi:light-switch",
        module_url=f"{STATIC_URL}/schalter-panel.js?v={VERSION}",
        require_admin=True,
        config={},
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SchalterConfigEntry) -> bool:
    frontend.async_remove_panel(hass, PANEL_URL)
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    await entry.runtime_data.async_beenden()
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: SchalterConfigEntry) -> None:
    """Mit dem Eintrag verschwinden auch die Belegungen."""
    await Store(hass, STORAGE_VERSION, STORAGE_KEY).async_remove()


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: SchalterConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Löschen geht nur bei Schaltern, die Zigbee2MQTT nicht mehr nennt."""
    zentrale = entry.runtime_data
    kennungen = {i for domain, i in device.identifiers if domain == DOMAIN}
    if not all(zentrale.fehlt(ieee) for ieee in kennungen):
        return False
    for ieee in kennungen:
        zentrale.vergessen(ieee)
    return True
