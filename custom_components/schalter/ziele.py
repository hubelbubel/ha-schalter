"""Räume und Etagen als Ziel: welche Entitäten sie meinen, und ein Raum als ein Licht.

Die Auflösung macht Home Assistant selbst, genau wie bei den Zielen in Automationen: Ausgeblendete
und technische Entitäten bleiben draußen, neue Lampen im Raum gehören sofort dazu.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.light import DOMAIN as LIGHT_DOMAIN
from homeassistant.const import (
    ATTR_AREA_ID,
    ATTR_ENTITY_ID,
    ATTR_FLOOR_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    area_registry as ar,
    config_validation as cv,
    floor_registry as fr,
)
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids

from .const import DOMAIN

LICHT_UMSCHALTEN = "licht_umschalten"
DOMAINS = ("cover", "light", "media_player")
"""Wofür das Panel Räume und Etagen anbietet."""


@callback
def entitaeten(
    hass: HomeAssistant, ziel: Mapping[str, Any], domains: tuple[str, ...] = (LIGHT_DOMAIN,)
) -> list[str]:
    """Entitäten eines Ziels (entity_id, area_id, floor_id …), sortiert."""
    gefunden = async_extract_referenced_entity_ids(
        hass, TargetSelection(dict(ziel)), expand_group=False
    )
    alle = gefunden.referenced | gefunden.indirectly_referenced
    return sorted(e for e in alle if e.split(".")[0] in domains)


@callback
def lampen_im_raum(hass: HomeAssistant, bereiche: list[str], etagen: list[str]) -> list[str]:
    """Lampen zum Dimmen, ohne Gruppen, deren Lampen alle schon einzeln dabei sind."""
    lampen = set(entitaeten(hass, {ATTR_AREA_ID: bereiche, ATTR_FLOOR_ID: etagen}))

    def doppelt(lampe: str) -> bool:
        zustand = hass.states.get(lampe)
        mitglieder = set(zustand.attributes.get(ATTR_ENTITY_ID) or ()) if zustand else set()
        return bool(mitglieder) and mitglieder <= lampen

    return sorted(e for e in lampen if not doppelt(e))


@callback
def orte(hass: HomeAssistant) -> dict[str, list[dict[str, Any]]]:
    """Räume und Etagen für das Panel, je mit den Entitäten, die es dort steuern kann."""

    def eintrag(schluessel: str, kennung: str, name: str) -> dict[str, Any]:
        return {
            "id": kennung,
            "name": name,
            "entitaeten": entitaeten(hass, {schluessel: [kennung]}, DOMAINS),
        }

    raeume = [eintrag(ATTR_AREA_ID, b.id, b.name) for b in ar.async_get(hass).async_list_areas()]
    etagen = sorted(
        fr.async_get(hass).async_list_floors(), key=lambda e: (e.level or 0, e.name.casefold())
    )
    return {
        "raeume": sorted(raeume, key=lambda r: str(r["name"]).casefold()),
        "etagen": [eintrag(ATTR_FLOOR_ID, e.floor_id, e.name) for e in etagen],
    }


async def _licht_umschalten(call: ServiceCall) -> None:
    """Brennt eine Lampe, gehen alle aus, sonst alle an. ``light.toggle`` kehrt dagegen jede Lampe
    einzeln um: Aus „eine an, zwei aus“ würde „eine aus, zwei an“."""
    hass = call.hass
    lampen = [
        lampe
        for lampe in entitaeten(hass, call.data)
        if (zustand := hass.states.get(lampe)) and zustand.state != STATE_UNAVAILABLE
    ]
    if not lampen:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="keine_lampe")
    an = any(hass.states.is_state(lampe, STATE_ON) for lampe in lampen)
    await hass.services.async_call(
        LIGHT_DOMAIN,
        SERVICE_TURN_OFF if an else SERVICE_TURN_ON,
        {ATTR_ENTITY_ID: lampen},
        blocking=True,
        context=call.context,
    )


@callback
def async_register(hass: HomeAssistant) -> None:
    hass.services.async_register(
        DOMAIN, LICHT_UMSCHALTEN, _licht_umschalten, schema=cv.make_entity_service_schema({})
    )
