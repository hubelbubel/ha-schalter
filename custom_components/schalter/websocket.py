"""Websocket-Befehle für das Panel, nur für Administratoren."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
import probatio

from .const import ARTEN, DOMAIN, DOPPELKLICK_MS, HALTEN_MS
from .zentrale import Zentrale

type Befehl = Callable[
    [websocket_api.ActiveConnection, dict[str, Any], Zentrale],
    Awaitable[Any],
]


def _befehl(
    name: str, felder: dict[Any, Any] | None = None
) -> Callable[[Befehl], websocket_api.const.WebSocketCommandHandler]:
    """Meldet einen Befehl an; Fehler gehen mit ihrem Schlüssel an das Panel."""

    def rahmen(func: Befehl) -> websocket_api.const.WebSocketCommandHandler:
        @wraps(func)
        async def wrapper(
            hass: HomeAssistant, conn: websocket_api.ActiveConnection, msg: dict[str, Any]
        ) -> None:
            eintraege = hass.config_entries.async_loaded_entries(DOMAIN)
            if not eintraege:
                conn.send_error(msg["id"], "nicht_eingerichtet", "Schalter ist nicht eingerichtet")
                return
            try:
                ergebnis = await func(conn, msg, eintraege[0].runtime_data)
            except HomeAssistantError as err:
                conn.send_error(msg["id"], err.translation_key or "fehler", str(err))
            else:
                conn.send_result(msg["id"], ergebnis)

        return websocket_api.websocket_command(
            {probatio.Required("type"): f"{DOMAIN}/{name}", **(felder or {})}
        )(websocket_api.require_admin(websocket_api.async_response(wrapper)))

    return rahmen


TASTE: dict[Any, Any] = {probatio.Required("ieee"): str, probatio.Required("taste"): str}
ART: dict[Any, Any] = {probatio.Required("art"): probatio.In(ARTEN)}


@_befehl("stand")
async def ws_stand(
    conn: websocket_api.ActiveConnection, msg: dict[str, Any], z: Zentrale
) -> dict[str, Any]:
    return z.stand()


@_befehl("abonnieren")
async def ws_abonnieren(
    conn: websocket_api.ActiveConnection, msg: dict[str, Any], z: Zentrale
) -> None:
    @callback
    def senden(nachricht: dict[str, Any]) -> None:
        conn.send_message(websocket_api.event_message(msg["id"], nachricht))

    conn.subscriptions[msg["id"]] = z.panel_abonnieren(senden)


@_befehl("belegen", {**TASTE, **ART, probatio.Required("wert"): probatio.Any(dict, None)})
async def ws_belegen(
    conn: websocket_api.ActiveConnection, msg: dict[str, Any], z: Zentrale
) -> None:
    await z.async_belegen(msg["ieee"], msg["taste"], msg["art"], msg["wert"])


@_befehl("testen", {**TASTE, **ART})
async def ws_testen(conn: websocket_api.ActiveConnection, msg: dict[str, Any], z: Zentrale) -> None:
    await z.async_testen(msg["ieee"], msg["taste"], msg["art"], conn.context(msg))


@_befehl("doppelklick", {**TASTE, probatio.Required("an"): bool})
async def ws_doppelklick(
    conn: websocket_api.ActiveConnection, msg: dict[str, Any], z: Zentrale
) -> None:
    z.doppelklick(msg["ieee"], msg["taste"], msg["an"])


@_befehl(
    "ansicht",
    {
        probatio.Required("ieee"): str,
        probatio.Optional("titel"): str,
        probatio.Optional("bild"): str,
        probatio.Optional("raum"): probatio.Any(str, None),
    },
)
async def ws_ansicht(
    conn: websocket_api.ActiveConnection, msg: dict[str, Any], z: Zentrale
) -> None:
    z.ansicht(msg["ieee"], msg.get("titel"), msg.get("bild"))
    if "raum" in msg:
        z.raeume.setzen(msg["ieee"], msg["raum"])


@_befehl("entfernen", {probatio.Required("ieees"): [str]})
async def ws_entfernen(
    conn: websocket_api.ActiveConnection, msg: dict[str, Any], z: Zentrale
) -> None:
    z.entfernen(msg["ieees"])


def _bereich(grenzen: tuple[int, int, int]) -> Any:
    return probatio.All(int, probatio.Range(min=grenzen[0], max=grenzen[1]))


@_befehl(
    "zeiten",
    {
        probatio.Required("doppelklick_ms"): _bereich(DOPPELKLICK_MS),
        probatio.Required("halten_ms"): _bereich(HALTEN_MS),
    },
)
async def ws_zeiten(conn: websocket_api.ActiveConnection, msg: dict[str, Any], z: Zentrale) -> None:
    z.zeiten_setzen(msg["doppelklick_ms"], msg["halten_ms"])


@callback
def async_register(hass: HomeAssistant) -> None:
    for befehl in (
        ws_stand,
        ws_abonnieren,
        ws_belegen,
        ws_testen,
        ws_doppelklick,
        ws_ansicht,
        ws_entfernen,
        ws_zeiten,
    ):
        websocket_api.async_register_command(hass, befehl)
