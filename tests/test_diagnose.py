"""Gemeinsamer Teil der Diagnose (``diagnose.py``): Verlauf, Statistik, Protokoll, Schwärzung."""

from __future__ import annotations

from datetime import timedelta
import json
import logging
from types import SimpleNamespace
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.schalter.const import DOMAIN
from custom_components.schalter.diagnose import (
    _automationen,
    _protokoll,
    async_diagnose,
    bereinigen,
    entitaeten_in,
    kuerzen,
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock: Any, enable_custom_integrations: Any) -> None:
    """Hier mit Recorder."""


async def test_verlauf_automationen_und_protokoll(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-12-20T10:00:00+00:00")
    assert await async_setup_component(hass, "system_log", {})
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Überschuss nutzen",
                "triggers": {"trigger": "state", "entity_id": "sensor.leistung"},
                "actions": {"action": "test.schalten", "data": {"code": "4711"}},
            }
        },
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"host": "192.168.1.5", "quelle": "sensor.leistung", "weg": "sensor.leistng"},
        options={"handy": "notify.mobile_app_anna", "status": "sensor.status"},
    )
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    entry.runtime_data = None
    messung = {"unit_of_measurement": "W", "device_class": "power", "state_class": "measurement"}
    for minute, watt in ((0, "100"), (5, "300"), (20, "unavailable"), (40, "50")):
        freezer.move_to(
            dt_util.parse_datetime("2026-12-20T10:00:00+00:00") + timedelta(minutes=minute)
        )
        hass.states.async_set("sensor.leistung", watt, messung)
        hass.states.async_set("sensor.status", f"Anna hat {watt}")
        await async_wait_recording_done(hass)
    freezer.move_to("2026-12-20T12:30:00+00:00")
    logging.getLogger("custom_components.schalter").error("Kein Kontakt zu 192.168.1.5")
    await hass.async_block_till_done()

    async def kaputt() -> None:
        raise ValueError("Teil geht nicht")

    out = await async_diagnose(
        hass, entry, "1.0", {"gut": lambda: {1: {"a", "b"}}, "schlecht": kaputt},
        ersetzen={"Anna": "Person 1"},
    )  # fmt: skip
    json.dumps(out)
    assert out["gut"] == {"1": ["a", "b"]}
    assert out["schlecht"] == {"fehler": "ValueError: Teil geht nicht"}
    assert out["entry"]["host"] == "**REDACTED**"

    zeilen = [z for z in out["verlauf"]["sensor.leistung"] if z.startswith("20.12.")]
    assert "20.12. 11:00  200 – 50 50 | 50…300" in zeilen
    assert "20.12. 12:00  50 50 50 50 | 50…50" in zeilen
    assert out["verlauf"]["sensor.status"][0] == "20.12. 11:00:00  Person 1 hat 100"
    assert "sensor.status" in out["statistik"]["ohne_statistik"]

    gewaehlt = {e["entity_id"]: e for e in out["gewaehlte_entitaeten"]}
    assert gewaehlt["sensor.leistung"]["einheit"] == "W"
    assert gewaehlt["sensor.leistng"] == {
        "entity_id": "sensor.leistng",
        "fehlt": True,
        "aehnlich": ["sensor.leistung"],
    }
    assert "notify.mobile_app_anna" not in gewaehlt

    (auto,) = out["automationen"]
    assert auto["benutzt"] == ["sensor.leistung"]
    assert "4711" not in str(auto["konfiguration"])
    assert auto["konfiguration"]["alias"] == "Überschuss nutzen"

    # asyncio meldet sich hier nur, weil der Test die Uhr verstellt
    (meldung,) = [m for m in out["protokoll"] if m["logger"] != "asyncio"]
    assert meldung["meldung"] == ["Kein Kontakt zu **REDACTED**"]
    assert "Anna" not in str(out)
    assert "192.168" not in str(out)


async def test_automation_mit_entitaet_nur_in_der_vorlage(hass: HomeAssistant) -> None:
    """So stand der verschwundene sensor.pv_power in der Automation für die Wallbox."""
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Wallbox",
                "triggers": {"trigger": "event", "event_type": "takt"},
                "conditions": "{{ states('sensor.pv_power') | float(0) > 0 }}",
                "actions": {
                    "action": "switch.turn_on",
                    "data": {"x": "{{ states.sensor.netz.state }}"},
                },
            }
        },
    )
    await hass.async_block_till_done()
    (auto,) = _automationen(hass, ["sensor.pv_power", "sensor.pv", "switch.turn_on"])
    assert auto["entity_id"] == "automation.wallbox"
    assert auto["benutzt"] == ["sensor.pv_power"]


async def test_letzter_fehler_sagt_ob_behoben(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    entry.runtime_data = SimpleNamespace(last_exception=ValueError("weg"), last_update_success=True)
    out = await async_diagnose(hass, entry, "1.0", {})
    assert out["letzter_fehler"] == {"text": "ValueError: weg", "behoben": True}


async def test_auch_ohne_geladenen_eintrag(hass: HomeAssistant) -> None:
    """Gerade wenn die Einrichtung scheitert, wird die Datei gebraucht."""
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "demo"})
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.SETUP_RETRY, "Keine Antwort von 10.0.0.7")
    out = await async_diagnose(
        hass, entry, "1.0", {"teil": lambda: entry.runtime_data.data},
        quellen=lambda: entry.runtime_data.sensoren(),  # noqa: PLW0108 - erst spät auswerten
    )  # fmt: skip
    assert "teil" not in out
    assert out["eintrag"]["zustand"] == "setup_retry"
    assert out["eintrag"]["grund"] == "Keine Antwort von **REDACTED**"


def test_schwaerzen() -> None:
    assert bereinigen("http://nutzer:geheim@ha.local/a?token=abc123&x=1") == (
        "http://**REDACTED**@ha.local/a?token=**REDACTED**&x=1"
    )
    assert bereinigen("AA:BB:CC:DD:EE:FF an 10.0.0.1:502") == "**REDACTED** an **REDACTED**:502"
    assert bereinigen("Version 2026.10.4 um 12:30:45") == "Version 2026.10.4 um 12:30:45"
    assert bereinigen({"token": "x", "host": "", "Latitude": 51.2}) == {
        "token": "**REDACTED**",
        "host": "",
        "Latitude": "**REDACTED**",
    }
    namen = {"Anna": "Person 1", "Anna Muster": "Person 2"}
    assert bereinigen("anna, Anna Muster, Annahme, sensor.anna_da", namen) == (
        "Person 1, Person 2, Annahme, sensor.Person 1_da"
    )


def test_kuerzen() -> None:
    assert kuerzen({"karte": "x" * 5000})["karte"].endswith("… (5000 Zeichen)")
    assert len(kuerzen(list(range(500)))) == 41


async def test_protokoll_nur_eigene_meldungen(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "system_log", {})
    logging.getLogger("etwas.anderes").error("gehört nicht hierher")
    logging.getLogger("frontend.js").error("Fehler in /mein-panel.js:12")
    await hass.async_block_till_done()
    assert [m["logger"] for m in _protokoll(hass, ("mein-panel",))] == ["frontend.js"]


async def test_entitaeten_in_einstellungen(hass: HomeAssistant) -> None:
    werte = {"a": ["sensor.x", {"b": "lock.tuer"}], "c": "person.anna", "d": "1.5", "e": "foo.bar"}
    assert entitaeten_in(hass, werte) == ["sensor.x", "lock.tuer"]
