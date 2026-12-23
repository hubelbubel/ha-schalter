"""Diagnose-Download: gemeinsamer Teil (``diagnose.py``), Schalter, Belegung und letzte Klicks."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import VERSION
from .diagnose import async_diagnose
from .zentrale import SchalterConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SchalterConfigEntry
) -> dict[str, Any]:
    """Alles, was für eine Fehlersuche nötig ist; neue Zustände der Integration hier ergänzen."""
    teile = {"stand": lambda: entry.runtime_data.stand()}  # noqa: PLW0108 - erst spät auswerten
    return await async_diagnose(hass, entry, VERSION, teile)
