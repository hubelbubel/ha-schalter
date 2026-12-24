"""Vom Tastendruck bis zur Aktion in einem echten Home Assistant."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)

from custom_components.schalter import async_remove_config_entry_device
from custom_components.schalter.const import DOMAIN
from custom_components.schalter.zentrale import Zentrale

from .conftest import GIRA, LISTE, PAULMANN, XIAOMI, druecken, liste_senden, z2m

LICHT = {"action": "light.toggle", "target": {"entity_id": ["light.flur"]}}
SZENE = {"action": "scene.turn_on", "target": {"entity_id": ["scene.lesen"]}}


async def _spaeter(hass: HomeAssistant, freezer: FrozenDateTimeFactory, sekunden: float) -> None:
    freezer.tick(timedelta(seconds=sekunden))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def _ereignis(hass: HomeAssistant, ieee: str, taste: str) -> Any:
    entity_id = er.async_get(hass).async_get_entity_id("event", DOMAIN, f"{ieee}_{taste}")
    assert entity_id
    return hass.states.get(entity_id)


async def test_je_taste_ein_ereignis(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert loaded.state is ConfigEntryState.LOADED
    assert len(hass.states.async_entity_ids("event")) == 4 + 4 + 4 + 8 + 1
    druecken(hass, "PC_Schalter", "double")
    await hass.async_block_till_done()
    zustand = _ereignis(hass, XIAOMI, "1")
    assert zustand.attributes["event_type"] == "double_press"
    assert zustand.name == "PC Schalter Taste"
    # Namen mit Schrägstrich sind in Zigbee2MQTT erlaubt
    druecken(hass, "Bad/Wandschalter", "off_3")
    await hass.async_block_till_done()
    assert loaded.runtime_data.verlauf[0]["taste"] == "aus3"


async def test_klicks_starten_ihre_aktion(
    hass: HomeAssistant, loaded: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    licht = async_mock_service(hass, "light", "toggle")
    szene = async_mock_service(hass, "scene", "turn_on")
    z: Zentrale = loaded.runtime_data
    await z.async_belegen(GIRA, "1", "einfach", {"aktionen": [LICHT]})
    druecken(hass, "Dachgeschoss_Wandschalter", "press_1", "release_1")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert licht[0].data["entity_id"] == ["light.flur"]

    await z.async_belegen(GIRA, "1", "zweifach", {"aktionen": [SZENE]})
    druecken(hass, "Dachgeschoss_Wandschalter", "press_1", "release_1", "press_1", "release_1")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (len(licht), len(szene)) == (1, 1)
    druecken(hass, "Dachgeschoss_Wandschalter", "press_1", "release_1")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(licht) == 1
    await _spaeter(hass, freezer, 0.4)
    assert (len(licht), len(szene)) == (2, 1)


async def test_gespeicherter_klick_schaltet_nicht(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    licht = async_mock_service(hass, "light", "toggle")
    await loaded.runtime_data.async_belegen(XIAOMI, "1", "einfach", {"aktionen": [LICHT]})
    druecken(hass, "PC_Schalter", "single", retain=True)
    druecken(hass, "PC_Schalter", "")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not licht


async def test_dimmen_bis_zum_loslassen(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    an = async_mock_service(hass, "light", "turn_on")
    hass.states.async_set("light.flur", "on", {"brightness": 100})
    z: Zentrale = loaded.runtime_data
    dimmen = {"lampen": ["light.flur"], "richtung": "wechselnd", "schritt": 6}
    await z.async_belegen(PAULMANN, "1", "halten", {"dimmen": dimmen})
    druecken(hass, "Buero_Wandschalter", "brightness_move_up_1")
    await hass.async_block_till_done()
    assert an[0].data["brightness"] == 115
    druecken(hass, "Buero_Wandschalter", "brightness_stop_1")
    await hass.async_block_till_done()
    assert not z._dimmer
    # Beim nächsten Halten geht es in die andere Richtung
    druecken(hass, "Buero_Wandschalter", "brightness_move_up_1")
    await hass.async_block_till_done()
    assert an[-1].data["brightness"] == 85
    druecken(hass, "Buero_Wandschalter", "brightness_stop_1")


async def test_ungueltige_belegung(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    z: Zentrale = loaded.runtime_data
    for art, wert in (
        ("einfach", {"aktionen": []}),
        ("einfach", {"aktionen": [{"unsinn": 1}]}),
        ("einfach", {"dimmen": {"lampen": ["light.a"], "richtung": "heller"}}),
        ("halten", {"dimmen": {"lampen": ["switch.a"], "richtung": "heller"}}),
        ("dreifach", {"aktionen": [LICHT]}),
    ):
        with pytest.raises(HomeAssistantError):
            await z.async_belegen(GIRA, "1", art, wert)
    with pytest.raises(HomeAssistantError):
        await z.async_belegen(GIRA, "9", "einfach", {"aktionen": [LICHT]})
    with pytest.raises(HomeAssistantError):
        await z.async_testen(GIRA, "1", "einfach", Context())
    assert z.tasten(GIRA).get("1", {}) == {}


async def test_neustart_auch_ohne_zigbee2mqtt(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """Nach dem Neustart gehen die Tasten, bevor Zigbee2MQTT seine Geräteliste schickt. Eine
    Aktion, die Home Assistant nicht mehr versteht, stört die anderen nicht."""
    licht = async_mock_service(hass, "light", "toggle")
    z: Zentrale = loaded.runtime_data
    await z.async_belegen(XIAOMI, "1", "einfach", {"aktionen": [LICHT]})
    z.belegung[XIAOMI]["tasten"]["1"]["zweifach"] = {"aktionen": [{"veraltet": 1}]}
    await z._store.async_save(z._daten())
    assert await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done()
    z = loaded.runtime_data
    druecken(hass, "PC_Schalter", "single", "double")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(licht) == 1
    assert list(z.fehler) == [(XIAOMI, "1", "zweifach")]


async def test_umbenannt_in_zigbee2mqtt(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    licht = async_mock_service(hass, "light", "toggle")
    await loaded.runtime_data.async_belegen(XIAOMI, "1", "einfach", {"aktionen": [LICHT]})
    liste_senden(hass, [*LISTE[:-1], z2m(XIAOMI, "Arbeitszimmer", "WXKG01LM")], retain=False)
    await hass.async_block_till_done()
    druecken(hass, "PC_Schalter", "single")
    druecken(hass, "Arbeitszimmer", "single")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(licht) == 1
    assert loaded.runtime_data.geraete[XIAOMI].name == "Arbeitszimmer"
    assert len(hass.states.async_entity_ids("event")) == 21


async def test_geraet_loeschen(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    geraet = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, XIAOMI), loaded.entry_id)
    assert geraet
    assert not await async_remove_config_entry_device(hass, loaded, geraet)
    liste_senden(hass, LISTE[:-1], retain=False)
    await hass.async_block_till_done()
    assert await async_remove_config_entry_device(hass, loaded, geraet)
    assert XIAOMI not in loaded.runtime_data.geraete


async def test_entfernen_aus_dem_panel(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client: Any
) -> None:
    """Belegungen, Gerät und Entitäten gehen mit; neu angelernt kommt der Schalter leer zurück."""
    async_mock_service(hass, "light", "toggle")
    z = loaded.runtime_data
    await z.async_belegen(XIAOMI, "1", "einfach", {"aktionen": [LICHT]})
    druecken(hass, "PC_Schalter", "single")
    ws = await hass_ws_client(hass)
    befehl = {"type": "schalter/entfernen", "ieees": [XIAOMI]}
    await ws.send_json_auto_id(befehl)
    assert (await ws.receive_json())["error"]["code"] == "noch_vorhanden"
    assert XIAOMI in z.geraete
    liste_senden(hass, LISTE[:-1], retain=False)
    await hass.async_block_till_done()
    assert [s["ieee"] for s in z.stand()["schalter"] if not s["vorhanden"]] == [XIAOMI]
    await ws.send_json_auto_id(befehl)
    assert (await ws.receive_json())["success"]
    await hass.async_block_till_done()
    assert XIAOMI not in z._daten()["geraete"]
    assert XIAOMI not in z._daten()["belegung"]
    assert not [e for e in z.verlauf if e["ieee"] == XIAOMI]
    geraete = dr.async_get(hass)
    assert geraete.async_get_device_by_identifier((DOMAIN, XIAOMI), loaded.entry_id) is None
    assert len(hass.states.async_entity_ids("event")) == 20
    liste_senden(hass, LISTE, retain=False)
    await hass.async_block_till_done()
    assert z.tasten(XIAOMI) == {}
    assert len(hass.states.async_entity_ids("event")) == 21


async def test_ohne_liste_gilt_kein_schalter_als_geloescht(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    """Startet Zigbee2MQTT noch, darf nichts zum Entfernen angeboten werden."""
    z = loaded.runtime_data
    z.vorhanden = None
    assert all(s["vorhanden"] for s in z.stand()["schalter"])
    with pytest.raises(HomeAssistantError):
        z.entfernen([XIAOMI])


async def test_raeume_sind_die_bereiche_von_ha(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    """Der Schalter und sein MQTT-Gerät haben immer denselben Bereich, egal wo er geändert wird."""
    geraete, bereiche = dr.async_get(hass), ar.async_get(hass)
    bad, flur = bereiche.async_create("Bad"), bereiche.async_create("Flur")
    mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
    eigenes = geraete.async_get_device_by_identifier((DOMAIN, XIAOMI), loaded.entry_id)
    assert eigenes
    r = loaded.runtime_data.raeume

    def ids() -> list[str | None]:
        return [g.area_id for i in (eigenes.id, mqtt.id) if (g := geraete.async_get(i))]

    geraete.async_update_device(eigenes.id, area_id=bad.id)
    await hass.async_block_till_done()
    # Erst jetzt meldet Zigbee2MQTT das Gerät bei MQTT an
    mqtt = geraete.async_get_or_create(
        config_entry_id=mqtt_entry.entry_id, identifiers={("mqtt", f"zigbee2mqtt_{XIAOMI}")}
    )
    await hass.async_block_till_done()
    assert ids() == [bad.id, bad.id]
    geraete.async_update_device(mqtt.id, area_id=flur.id)
    await hass.async_block_till_done()
    assert ids() == [flur.id, flur.id]
    r.setzen(XIAOMI, bad.id)
    await hass.async_block_till_done()
    assert ids() == [bad.id, bad.id]
    with pytest.raises(HomeAssistantError):
        r.setzen(XIAOMI, "keller")
    geraete.async_update_device(eigenes.id, area_id=None)
    await hass.async_block_till_done()
    assert ids() == [None, None]
    assert [b["name"] for b in loaded.runtime_data.stand()["raeume"]] == ["Bad", "Flur"]


async def test_raum_vom_mqtt_geraet_bei_der_einrichtung(
    hass: HomeAssistant, mqtt_mock: Any, entry: MockConfigEntry
) -> None:
    bad = ar.async_get(hass).async_create("Bad")
    geraete = dr.async_get(hass)
    mqtt = geraete.async_get_or_create(
        config_entry_id=hass.config_entries.async_entries("mqtt")[0].entry_id,
        identifiers={("mqtt", f"zigbee2mqtt_{XIAOMI}")},
    )
    geraete.async_update_device(mqtt.id, area_id=bad.id)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    liste_senden(hass)
    await hass.async_block_till_done()
    eigenes = geraete.async_get_device_by_identifier((DOMAIN, XIAOMI), entry.entry_id)
    assert eigenes
    assert eigenes.area_id == bad.id
    stand = entry.runtime_data.stand()
    assert next(s for s in stand["schalter"] if s["ieee"] == XIAOMI)["raum"] == bad.id


async def test_websocket(hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client: Any) -> None:
    licht = async_mock_service(hass, "light", "toggle")
    ws = await hass_ws_client(hass)

    async def frage(typ: str, **daten: Any) -> Any:
        await ws.send_json_auto_id({"type": f"schalter/{typ}", **daten})
        while (antwort := await ws.receive_json())["type"] != "result":
            pass
        return antwort

    assert (await frage("abonnieren"))["success"]
    wo = {"ieee": GIRA, "taste": "1", "art": "einfach"}
    assert (await frage("belegen", **wo, wert={"aktionen": [LICHT]}))["success"]
    assert (await frage("testen", **wo))["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(licht) == 1
    assert (await frage("belegen", **wo, wert=None))["success"]
    assert (await frage("testen", **wo))["error"]["code"] == "nicht_belegt"
    assert (await frage("ansicht", ieee=GIRA, titel="Oben", bild="lightbee", raum=None))["success"]
    assert (await frage("doppelklick", ieee=GIRA, taste="2", an=True))["success"]
    assert (await frage("zeiten", doppelklick_ms=400, halten_ms=600))["success"]
    assert not (await frage("zeiten", doppelklick_ms=5, halten_ms=600))["success"]
    stand = (await frage("stand"))["result"]
    gira = next(s for s in stand["schalter"] if s["ieee"] == GIRA)
    assert (gira["titel"], gira["bild"]) == ("Oben", "lightbee")
    assert gira["belegung"]["2"] == {"doppelklick": True}
    assert loaded.runtime_data.mehrfach(GIRA, "2") == 2
    assert stand["zeiten"] == {"doppelklick_ms": 400, "halten_ms": 600}


async def test_diagnose(hass: HomeAssistant, loaded: MockConfigEntry, hass_client: Any) -> None:
    druecken(hass, "PC_Schalter", "shake")
    await hass.async_block_till_done()
    out = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    assert out["stand"]["verlauf"][0]["unbekannt"] == "shake"


async def test_entladen(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert "schalter" not in hass.data["frontend_panels"]
