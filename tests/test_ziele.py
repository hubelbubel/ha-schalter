"""Räume und Etagen als Ziel von Aktionen und beim Dimmen."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    area_registry as ar,
    entity_registry as er,
    floor_registry as fr,
)
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from .conftest import PAULMANN, druecken


@pytest.fixture
def raum(hass: HomeAssistant) -> str:
    """Bad im Erdgeschoss: zwei Lampen, eine ausgeblendete, ein Rollladen, eine Steckdose."""
    etage = fr.async_get(hass).async_create("Erdgeschoss")
    bad = ar.async_get(hass).async_create("Bad", floor_id=etage.floor_id)
    reg = er.async_get(hass)
    for domain, name in (
        ("light", "decke"),
        ("light", "spiegel"),
        ("light", "versteckt"),
        ("cover", "rollo"),
        ("switch", "dose"),
    ):
        e = reg.async_get_or_create(domain, "test", name, suggested_object_id=name)
        verstecken = er.RegistryEntryHider.USER if name == "versteckt" else None
        reg.async_update_entity(e.entity_id, area_id=bad.id, hidden_by=verstecken)
    return bad.id


async def test_stand_nennt_raeume_und_etagen(
    hass: HomeAssistant, raum: str, loaded: MockConfigEntry
) -> None:
    stand = loaded.runtime_data.stand()
    drin = ["cover.rollo", "light.decke", "light.spiegel"]
    assert stand["raeume"] == [{"id": raum, "name": "Bad", "entitaeten": drin}]
    assert stand["etagen"] == [{"id": "erdgeschoss", "name": "Erdgeschoss", "entitaeten": drin}]


@pytest.mark.parametrize("ziel", [{"area_id": ["bad"]}, {"floor_id": ["erdgeschoss"]}])
async def test_raum_schaltet_gemeinsam(
    hass: HomeAssistant, raum: str, loaded: MockConfigEntry, ziel: dict[str, Any]
) -> None:
    an = async_mock_service(hass, "light", "turn_on")
    aus = async_mock_service(hass, "light", "turn_off")
    aktion = {"action": "schalter.licht_umschalten", "target": ziel}
    await loaded.runtime_data.async_belegen(PAULMANN, "1", "einfach", {"aktionen": [aktion]})
    lampen = ["light.decke", "light.spiegel"]

    async def druck() -> None:
        druecken(hass, "Buero_Wandschalter", "on_1")
        await hass.async_block_till_done(wait_background_tasks=True)

    # Eine an, eine aus: alles aus. Die ausgeblendete zählt nicht.
    hass.states.async_set("light.decke", "on")
    hass.states.async_set("light.spiegel", "off")
    hass.states.async_set("light.versteckt", "on")
    await druck()
    assert [c.data["entity_id"] for c in aus] == [lampen]
    hass.states.async_set("light.decke", "off")
    await druck()
    assert [c.data["entity_id"] for c in an] == [lampen]
    assert len(aus) == 1


async def test_ohne_lampe_gibt_es_einen_fehler(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    leer = ar.async_get(hass).async_create("Keller")
    with pytest.raises(HomeAssistantError, match=r"keine erreichbare|no available"):
        await hass.services.async_call(
            "schalter", "licht_umschalten", target={"area_id": leer.id}, blocking=True
        )


async def test_raum_dimmen(hass: HomeAssistant, raum: str, loaded: MockConfigEntry) -> None:
    """Nur brennende Lampen; eine Gruppe aus denselben Lampen wird nicht doppelt gedimmt."""
    an = async_mock_service(hass, "light", "turn_on")
    reg = er.async_get(hass)
    gruppe = reg.async_get_or_create("light", "group", "g", suggested_object_id="gruppe")
    reg.async_update_entity(gruppe.entity_id, area_id=raum)
    hass.states.async_set("light.decke", "on", {"brightness": 100})
    hass.states.async_set("light.spiegel", "off")
    mitglieder = {"brightness": 100, "entity_id": ["light.decke", "light.spiegel"]}
    hass.states.async_set("light.gruppe", "on", mitglieder)
    z = loaded.runtime_data
    dimmen = {"bereiche": [raum], "richtung": "heller", "schritt": 6}
    await z.async_belegen(PAULMANN, "1", "halten", {"dimmen": dimmen})

    async def halten() -> list[tuple[list[str], int]]:
        an.clear()
        druecken(hass, "Buero_Wandschalter", "brightness_move_up_1")
        await hass.async_block_till_done()
        druecken(hass, "Buero_Wandschalter", "brightness_stop_1")
        return [(c.data["entity_id"], c.data["brightness"]) for c in an]

    assert (await halten())[0] == (["light.decke"], 115)
    assert not [1 for lampen, _ in await halten() if "light.spiegel" in lampen]
    hass.states.async_set("light.decke", "off")
    hass.states.async_set("light.gruppe", "off", {"entity_id": mitglieder["entity_id"]})
    assert (await halten())[0] == (["light.decke", "light.spiegel"], 15)


async def test_dimmen_braucht_ein_ziel(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    for ziel in ({}, {"bereiche": []}):
        with pytest.raises(HomeAssistantError):
            await loaded.runtime_data.async_belegen(
                PAULMANN, "1", "halten", {"dimmen": {**ziel, "richtung": "heller"}}
            )
