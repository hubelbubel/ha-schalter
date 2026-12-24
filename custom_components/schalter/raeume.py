"""Räume der Schalter: die Bereiche von Home Assistant, nirgends sonst gespeichert.

Ein Schalter ist in Home Assistant bis zu zweimal ein Gerät: einmal hier und einmal über MQTT, wie
Zigbee2MQTT ihn anmeldet. Beide bekommen denselben Bereich; es zählt immer die letzte Änderung.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, floor_registry as fr

from .const import DOMAIN

MQTT_DOMAIN = "mqtt"
MQTT_PREFIX = "zigbee2mqtt_"


class Raeume:
    """Liest und setzt die Bereiche und hält beide Geräte eines Schalters gleich."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        schalter: Callable[[], Iterable[str]],
        geaendert: Callable[[], None],
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._schalter = schalter
        self._geaendert = geaendert
        self._bereiche = ar.async_get(hass)
        self._geraete = dr.async_get(hass)

    def async_starten(self) -> CALLBACK_TYPE:
        """Gleicht einmal ab und folgt dann jeder Änderung."""
        for ieee in self._schalter():
            self._abgleichen(ieee)
        abos = (
            self._hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._geraet_geaendert),
            self._hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, self._bereich_geaendert),
            self._hass.bus.async_listen(fr.EVENT_FLOOR_REGISTRY_UPDATED, self._etage_geaendert),
        )

        @callback
        def ab() -> None:
            for abo in abos:
                abo()

        return ab

    def _eigenes(self, ieee: str) -> dr.DeviceEntry | None:
        return self._geraete.async_get_device_by_identifier((DOMAIN, ieee), self._entry.entry_id)

    def _mqtt(self, ieee: str) -> dr.DeviceEntry | None:
        kennung = (MQTT_DOMAIN, f"{MQTT_PREFIX}{ieee}")
        for entry in self._hass.config_entries.async_entries(MQTT_DOMAIN):
            if geraet := self._geraete.async_get_device_by_identifier(kennung, entry.entry_id):
                return geraet
        return None

    def _beide(self, ieee: str) -> list[dr.DeviceEntry]:
        return [g for g in (self._mqtt(ieee), self._eigenes(ieee)) if g]

    def raum(self, ieee: str) -> str | None:
        """ID des Bereichs, sonst None."""
        return next((g.area_id for g in self._beide(ieee) if g.area_id), None)

    def setzen(self, ieee: str, raum: str | None) -> None:
        if raum is not None and self._bereiche.async_get_area(raum) is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="raum_unbekannt")
        for geraet in self._beide(ieee):
            if geraet.area_id != raum:
                self._geraete.async_update_device(geraet.id, area_id=raum)

    def _abgleichen(self, ieee: str) -> None:
        """Ohne bekannte letzte Änderung: Wer einen Bereich hat, gibt ihn weiter."""
        if raum := self.raum(ieee):
            self.setzen(ieee, raum)

    @callback
    def _geraet_geaendert(self, event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        daten = event.data
        if daten["action"] == "remove":
            return
        if daten["action"] == "update" and "area_id" not in daten["changes"]:
            return
        for ieee in self._schalter():
            geraet = next((g for g in self._beide(ieee) if g.id == daten["device_id"]), None)
            if geraet is None:
                continue
            if daten["action"] == "create":
                self._abgleichen(ieee)
            else:
                self.setzen(ieee, geraet.area_id)
            self._geaendert()
            return

    @callback
    def _bereich_geaendert(self, _: Event[ar.EventAreaRegistryUpdatedData]) -> None:
        self._geaendert()

    @callback
    def _etage_geaendert(self, _: Event[fr.EventFloorRegistryUpdatedData]) -> None:
        self._geaendert()
