"""Je Taste ein Ereignis für eigene Automationen."""

from __future__ import annotations

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, EREIGNISSE
from .geraet import MODELLE, Geraet, Klick, Taste
from .zentrale import SchalterConfigEntry, Zentrale

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SchalterConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    zentrale = entry.runtime_data

    @callback
    def anlegen(geraet: Geraet) -> None:
        async_add_entities(
            TastenEreignis(zentrale, geraet, t) for t in MODELLE[geraet.modell].tasten
        )

    for geraet in list(zentrale.geraete.values()):
        anlegen(geraet)
    entry.async_on_unload(zentrale.neue_abonnieren(anlegen))


class TastenEreignis(EventEntity):
    """Feuert bei jedem erkannten Klick, auch wenn im Panel nichts hinterlegt ist."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_device_class = EventDeviceClass.BUTTON

    def __init__(self, zentrale: Zentrale, geraet: Geraet, taste: Taste) -> None:
        modell = MODELLE[geraet.modell]
        self._zentrale = zentrale
        self._ieee = geraet.ieee
        self._taste = taste.key
        self._attr_unique_id = f"{geraet.ieee}_{taste.key}"
        self._attr_translation_key = f"taste_{taste.key}" if len(modell.tasten) > 1 else "taste"
        self._attr_event_types = [EREIGNISSE[a] for a in (*modell.arten, "loslassen")]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, geraet.ieee)},
            name=zentrale.titel(geraet.ieee),
            model=modell.name,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._zentrale.klicks_abonnieren(self._klick))

    @callback
    def _klick(self, ieee: str, klick: Klick) -> None:
        if ieee == self._ieee and klick.taste == self._taste:
            self._trigger_event(EREIGNISSE[klick.art])
            self.async_write_ha_state()
