"""Verbindet Zigbee2MQTT, Klickerkennung und Aktionen.

Diese Datei ist der Teil, der beim Tastendruck arbeitet. Sie braucht weder das Panel noch etwas aus
dem Frontend von Home Assistant: MQTT-Abo, Speicher, Skript-Ausführung und Dienste sind alles.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable, Mapping
from functools import partial
import json
import logging
from typing import Any

from homeassistant.components import mqtt
from homeassistant.components.light import ATTR_BRIGHTNESS, ATTR_TRANSITION, DOMAIN as LIGHT_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import CALLBACK_TYPE, Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.script import Script, async_validate_actions_config
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
import probatio

from .const import (
    ARTEN,
    CONF_BASIS,
    DIMM_TAKT_S,
    DOMAIN,
    DOPPELKLICK_MS,
    HALTEN_MS,
    STORAGE_KEY,
    STORAGE_VERSION,
    VERLAUF_MAX,
)
from .geraet import (
    MODELLE,
    Erkennung,
    Geraet,
    Klick,
    Modell,
    Zeiten,
    geraete_lesen,
    helligkeiten,
)
from .raeume import Raeume
from .ziele import lampen_im_raum, orte

_LOGGER = logging.getLogger(__name__)

type SchalterConfigEntry = ConfigEntry[Zentrale]

_ORTE = probatio.All(cv.ensure_list, [str], probatio.Length(min=1))
DIMMEN_SCHEMA = probatio.Schema(
    probatio.All(
        {
            probatio.Optional("lampen"): probatio.All(
                cv.ensure_list, [cv.entity_domain(LIGHT_DOMAIN)], probatio.Length(min=1)
            ),
            probatio.Optional("bereiche"): _ORTE,
            probatio.Optional("etagen"): _ORTE,
            probatio.Required("richtung"): probatio.In(("heller", "dunkler", "wechselnd")),
            probatio.Optional("schritt", default=6): probatio.All(
                int, probatio.Range(min=1, max=25)
            ),
        },
        cv.has_at_least_one_key("lampen", "bereiche", "etagen"),
    )
)


class Zentrale:
    """Alle Schalter einer Zigbee2MQTT-Instanz."""

    def __init__(self, hass: HomeAssistant, entry: SchalterConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.basis: str = entry.data[CONF_BASIS]
        self.geraete: dict[str, Geraet] = {}
        self.vorhanden: set[str] | None = None
        """Schalter, die Zigbee2MQTT zurzeit nennt. None, solange seine Liste fehlt."""
        self.zeiten = Zeiten()
        self.belegung: dict[str, dict[str, Any]] = {}
        """Je Schalter: titel, bild und tasten → Klickart → Belegung."""
        self.fehler: dict[tuple[str, str, str], str] = {}
        """Belegungen, die Home Assistant nicht (mehr) versteht."""
        self.verlauf: deque[dict[str, Any]] = deque(maxlen=VERLAUF_MAX)
        self.raeume = Raeume(
            hass, entry, lambda: list(self.geraete), lambda: self._an_panel({"typ": "stand"})
        )
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._erkennung: dict[str, Erkennung] = {}
        self._abos: dict[str, CALLBACK_TYPE] = {}
        self._abo_liste: CALLBACK_TYPE | None = None
        self._skripte: dict[tuple[str, str, str], Script] = {}
        self._dimmer: dict[tuple[str, str], asyncio.Task[None]] = {}
        self._richtung: dict[tuple[str, str], int] = {}
        self._klick_hoerer: list[Callable[[str, Klick], None]] = []
        self._neu_hoerer: list[Callable[[Geraet], None]] = []
        self._panel_hoerer: list[Callable[[dict[str, Any]], None]] = []

    # --- Start und Ende --------------------------------------------------------------

    async def async_starten(self) -> None:
        """Lädt den Speicher und hört auf Zigbee2MQTT. Bekannte Schalter gehen sofort, auch wenn
        Zigbee2MQTT selbst noch startet."""
        daten = await self._store.async_load() or {}
        self.belegung = daten.get("belegung", {})
        zeiten = daten.get("zeiten", {})
        self.zeiten.doppelklick = zeiten.get("doppelklick_ms", DOPPELKLICK_MS[2]) / 1000
        self.zeiten.halten = zeiten.get("halten_ms", HALTEN_MS[2]) / 1000
        for ieee, g in daten.get("geraete", {}).items():
            if g["modell"] in MODELLE:
                await self._aufnehmen(Geraet(ieee, g["name"], g["modell"]))
        for ieee in self.geraete:
            await self._skripte_bauen(ieee)
        self.entry.async_on_unload(self.raeume.async_starten())
        self._abo_liste = await mqtt.async_subscribe(
            self.hass, f"{self.basis}/bridge/devices", self._liste
        )

    async def async_beenden(self) -> None:
        if self._abo_liste:
            self._abo_liste()
        for ab in self._abos.values():
            ab()
        for erkennung in self._erkennung.values():
            erkennung.beenden()
        for aufgabe in self._dimmer.values():
            aufgabe.cancel()
        for skript in self._skripte.values():
            await skript.async_stop()

    def _speichern(self) -> None:
        self._store.async_delay_save(self._daten, 1)

    @callback
    def _daten(self) -> dict[str, Any]:
        return {
            "geraete": {
                g.ieee: {"name": g.name, "modell": g.modell} for g in self.geraete.values()
            },
            "belegung": self.belegung,
            "zeiten": self.zeiten_ms(),
        }

    def zeiten_ms(self) -> dict[str, int]:
        return {
            "doppelklick_ms": round(self.zeiten.doppelklick * 1000),
            "halten_ms": round(self.zeiten.halten * 1000),
        }

    # --- Zigbee2MQTT -----------------------------------------------------------------

    async def _liste(self, msg: mqtt.ReceiveMessage) -> None:
        """Geräteliste: Zigbee2MQTT schickt sie beim Start und bei jeder Änderung."""
        try:
            gefunden = geraete_lesen(json.loads(msg.payload))
        except ValueError:
            _LOGGER.warning("Geräteliste von Zigbee2MQTT ist nicht lesbar")
            return
        self.vorhanden = {g.ieee for g in gefunden}
        for geraet in gefunden:
            alt = self.geraete.get(geraet.ieee)
            if alt == geraet:
                continue
            await self._aufnehmen(geraet)
            await self._skripte_bauen(geraet.ieee)
            if alt is None:
                for hoerer in list(self._neu_hoerer):
                    hoerer(geraet)
        self._speichern()
        self._an_panel({"typ": "stand"})

    async def _aufnehmen(self, geraet: Geraet) -> None:
        """Nimmt einen Schalter auf, auch wenn er umbenannt wurde (neues Thema)."""
        ieee = geraet.ieee
        if alt := self._abos.pop(ieee, None):
            alt()
        if alte := self._erkennung.pop(ieee, None):
            alte.beenden()
        self.geraete[ieee] = geraet
        self._erkennung[ieee] = Erkennung(
            MODELLE[geraet.modell],
            self.zeiten,
            lambda key: self.mehrfach(ieee, key),
            self._spaeter,
            lambda klick: self._klick(ieee, klick),
        )
        self._abos[ieee] = await mqtt.async_subscribe(
            self.hass, f"{self.basis}/{geraet.name}", partial(self._meldung, ieee)
        )

    def _spaeter(self, sekunden: float, funktion: Callable[[], None]) -> CALLBACK_TYPE:
        @callback
        def ablauf(_: Any) -> None:
            funktion()

        return async_call_later(self.hass, sekunden, ablauf)

    @callback
    def _meldung(self, ieee: str, msg: mqtt.ReceiveMessage) -> None:
        if msg.retain:
            return  # Ein gespeicherter alter Klick darf beim Neustart nichts schalten.
        try:
            action = json.loads(msg.payload).get("action")
        except (ValueError, AttributeError):  # fmt: skip
            return
        if not action:
            return
        if not self._erkennung[ieee].eingang(str(action)):
            self._merken(ieee, {"unbekannt": str(action)})

    # --- Klicks ----------------------------------------------------------------------

    def mehrfach(self, ieee: str, taste: str) -> int:
        """Auf wie viele Klicks gewartet wird: nur so viele, wie belegt oder gewünscht sind."""
        belegt = self.tasten(ieee).get(taste, {})
        if "dreifach" in belegt:
            return 3
        return 2 if "zweifach" in belegt or belegt.get("doppelklick") else 1

    def tasten(self, ieee: str) -> dict[str, dict[str, Any]]:
        tasten: dict[str, dict[str, Any]] = self.belegung.get(ieee, {}).get("tasten", {})
        return tasten

    @callback
    def _klick(self, ieee: str, klick: Klick) -> None:
        self._merken(ieee, {"taste": klick.taste, "art": klick.art})
        for hoerer in list(self._klick_hoerer):
            hoerer(ieee, klick)
        if klick.art == "loslassen":
            self._dimmen_stoppen(ieee, klick.taste)
        else:
            self.ausfuehren(ieee, klick.taste, klick.art, Context())

    def _merken(self, ieee: str, was: dict[str, Any]) -> None:
        eintrag = {"ieee": ieee, "zeit": dt_util.utcnow().isoformat(), **was}
        self.verlauf.appendleft(eintrag)
        self._an_panel({"typ": "klick", **eintrag})

    @callback
    def ausfuehren(self, ieee: str, taste: str, art: str, context: Context) -> bool:
        """Startet die Belegung; False, wenn keine (gültige) da ist."""
        if skript := self._skripte.get((ieee, taste, art)):
            self.entry.async_create_background_task(
                self.hass, skript.async_run(context=context), f"schalter_{ieee}_{taste}_{art}"
            )
            return True
        dimmen = self.tasten(ieee).get(taste, {}).get(art, {}).get("dimmen")
        if not dimmen or (ieee, taste, art) in self.fehler:
            return False
        self._dimmen_stoppen(ieee, taste)
        self._dimmer[(ieee, taste)] = self.entry.async_create_background_task(
            self.hass, self._dimmen((ieee, taste), dimmen, context), f"schalter_dimmen_{ieee}"
        )
        return True

    async def async_testen(self, ieee: str, taste: str, art: str, context: Context) -> None:
        """Aus dem Panel: Aktion einmal ausführen, Dimmen für eine Sekunde."""
        if not self.ausfuehren(ieee, taste, art, context):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="nicht_belegt")
        if (ieee, taste) in self._dimmer:
            await asyncio.sleep(1)
            self._dimmen_stoppen(ieee, taste)

    # --- Dimmen ----------------------------------------------------------------------

    def _dimmen_stoppen(self, ieee: str, taste: str) -> None:
        if aufgabe := self._dimmer.pop((ieee, taste), None):
            aufgabe.cancel()

    def _helligkeit(self, lampen: list[str]) -> dict[str, int]:
        """Helligkeit der erreichbaren Lampen, 0 bei ausgeschalteten."""
        return {
            lampe: int(zustand.attributes.get(ATTR_BRIGHTNESS) or 0)
            for lampe in lampen
            if (zustand := self.hass.states.get(lampe))
            and zustand.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
        }

    async def _dimmen(
        self, wer: tuple[str, str], dimmen: Mapping[str, Any], context: Context
    ) -> None:
        stand = self._helligkeit(dimmen.get("lampen", []))
        im_raum = self._helligkeit(
            lampen_im_raum(self.hass, dimmen.get("bereiche", []), dimmen.get("etagen", []))
        )
        # Brennt im Raum schon etwas, bleiben die ausgeschalteten Lampen dort aus
        if any(im_raum.values()):
            im_raum = {lampe: wert for lampe, wert in im_raum.items() if wert}
        stand = im_raum | stand
        match dimmen["richtung"]:
            case "heller":
                richtung = 1
            case "dunkler":
                richtung = -1
            case _:
                hell = max(stand.values(), default=0)
                richtung = -self._richtung.get(wer, 1 if hell > 128 else -1)
                # Am Anschlag oder bei ausgeschalteten Lampen gibt es nur eine sinnvolle Richtung
                richtung = 1 if hell <= 3 else -1 if hell >= 255 else richtung
                self._richtung[wer] = richtung
        while neu := helligkeiten(stand, richtung, dimmen.get("schritt", 6)):
            stand.update(neu)
            je_wert: dict[int, list[str]] = {}
            for lampe, wert in neu.items():
                je_wert.setdefault(wert, []).append(lampe)
            for wert, lampen in je_wert.items():
                await self.hass.services.async_call(
                    LIGHT_DOMAIN,
                    SERVICE_TURN_ON,
                    {ATTR_ENTITY_ID: lampen, ATTR_BRIGHTNESS: wert, ATTR_TRANSITION: DIMM_TAKT_S},
                    context=context,
                )
            await asyncio.sleep(DIMM_TAKT_S)

    # --- Belegung ändern -------------------------------------------------------------

    def _kennt(self, ieee: str, taste: str | None = None) -> Modell:
        geraet = self.geraete.get(ieee)
        modell = MODELLE[geraet.modell] if geraet else None
        if modell is None or (taste is not None and taste not in {t.key for t in modell.tasten}):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="unbekannt")
        return modell

    async def _pruefen(self, wert: Mapping[str, Any]) -> list[dict[str, Any]] | None:
        """Prüft eine Belegung; gibt die ausführbaren Aktionen zurück, None beim Dimmen."""
        if "dimmen" in wert:
            DIMMEN_SCHEMA(wert["dimmen"])
            return None
        aktionen: list[dict[str, Any]] = cv.SCRIPT_SCHEMA(wert.get("aktionen"))
        if not aktionen:
            raise probatio.Invalid("keine Aktion")
        return await async_validate_actions_config(self.hass, aktionen)

    async def async_belegen(
        self, ieee: str, taste: str, art: str, wert: dict[str, Any] | None
    ) -> None:
        """Speichert ``{"aktionen": [...]}`` (Format von Home Assistant) oder ``{"dimmen": {...}}``.
        None löscht die Belegung."""
        if art not in self._kennt(ieee, taste).arten:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="unbekannt")
        if wert is not None:
            try:
                if "dimmen" in wert and art != "halten":
                    raise probatio.Invalid("Dimmen geht nur beim Halten")
                await self._pruefen(wert)
            except (probatio.Invalid, HomeAssistantError) as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="ungueltig",
                    translation_placeholders={"error": str(err)},
                ) from err
        self._dimmen_stoppen(ieee, taste)
        tasten = self.belegung.setdefault(ieee, {}).setdefault("tasten", {})
        belegt = tasten.setdefault(taste, {})
        if wert is None:
            belegt.pop(art, None)
        else:
            belegt[art] = wert
        await self._skripte_bauen(ieee)
        self._geaendert()

    def ansicht(self, ieee: str, titel: str | None, bild: str | None) -> None:
        """Name und Bild im Panel."""
        modell = self._kennt(ieee)
        eigene = self.belegung.setdefault(ieee, {})
        if titel is not None:
            eigene["titel"] = titel.strip()
        if bild in modell.bilder:
            eigene["bild"] = bild
        self._geaendert()

    def doppelklick(self, ieee: str, taste: str, an: bool) -> None:
        """Doppelklick auch ohne Belegung erkennen, für eigene Automationen."""
        self._kennt(ieee, taste)
        tasten = self.belegung.setdefault(ieee, {}).setdefault("tasten", {})
        tasten.setdefault(taste, {})["doppelklick"] = an
        self._geaendert()

    def zeiten_setzen(self, doppelklick_ms: int, halten_ms: int) -> None:
        self.zeiten.doppelklick = doppelklick_ms / 1000
        self.zeiten.halten = halten_ms / 1000
        self._geaendert()

    async def _skripte_bauen(self, ieee: str) -> None:
        """Baut die Skripte eines Schalters neu. Eine ungültige Belegung stört die anderen nicht."""
        for schluessel in [k for k in self._skripte if k[0] == ieee]:
            await self._skripte.pop(schluessel).async_stop()
        for schluessel in [k for k in self.fehler if k[0] == ieee]:
            del self.fehler[schluessel]
        for taste, belegt in self.tasten(ieee).items():
            for art in ARTEN:
                if art not in belegt:
                    continue
                try:
                    aktionen = await self._pruefen(belegt[art])
                except (probatio.Invalid, HomeAssistantError) as err:
                    self.fehler[(ieee, taste, art)] = str(err)
                    _LOGGER.error(
                        "%s, Taste %s, %s: Aktion ist ungültig: %s",
                        self.titel(ieee), taste, art, err,
                    )  # fmt: skip
                    continue
                if aktionen:
                    self._skripte[(ieee, taste, art)] = Script(
                        self.hass,
                        aktionen,
                        f"{self.titel(ieee)} {taste} {art}",
                        DOMAIN,
                        script_mode="queued",
                        max_runs=10,
                        logger=_LOGGER,
                    )

    def _geaendert(self) -> None:
        self._speichern()
        self._an_panel({"typ": "stand"})

    def fehlt(self, ieee: str) -> bool:
        """Zigbee2MQTT nennt den Schalter nicht mehr. Ohne seine Liste gilt keiner als gelöscht."""
        return self.vorhanden is not None and ieee not in self.vorhanden

    def entfernen(self, ieees: list[str]) -> None:
        """Aus dem Panel: Schalter samt Gerät und Belegungen löschen, alle oder keinen."""
        for ieee in ieees:
            self._kennt(ieee)
            if not self.fehlt(ieee):
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="noch_vorhanden"
                )
        geraete = dr.async_get(self.hass)
        for ieee in ieees:
            self.vergessen(ieee)
            if geraet := geraete.async_get_device_by_identifier(
                (DOMAIN, ieee), self.entry.entry_id
            ):
                geraete.async_remove_device(geraet.id)

    def vergessen(self, ieee: str) -> None:
        """Entfernt einen Schalter, den es in Zigbee2MQTT nicht mehr gibt."""
        for wer in [k for k in self._dimmer if k[0] == ieee]:
            self._dimmen_stoppen(*wer)
        for eintrag in [e for e in self.verlauf if e["ieee"] == ieee]:
            self.verlauf.remove(eintrag)
        self.fehler = {k: v for k, v in self.fehler.items() if k[0] != ieee}
        self.geraete.pop(ieee, None)
        self.belegung.pop(ieee, None)
        if ab := self._abos.pop(ieee, None):
            ab()
        if erkennung := self._erkennung.pop(ieee, None):
            erkennung.beenden()
        for schluessel in [k for k in self._skripte if k[0] == ieee]:
            del self._skripte[schluessel]
        self._geaendert()

    # --- Auskunft und Hörer ----------------------------------------------------------

    def titel(self, ieee: str) -> str:
        eigener: str = self.belegung.get(ieee, {}).get("titel", "")
        return eigener or self.geraete[ieee].name.replace("_", " ")

    def stand(self) -> dict[str, Any]:
        """Alles, was das Panel zeigt."""
        schalter = []
        for ieee, g in self.geraete.items():
            modell = MODELLE[g.modell]
            letzter = next((e for e in self.verlauf if e["ieee"] == ieee and "art" in e), None)
            schalter.append(
                {
                    "ieee": ieee,
                    "titel": self.titel(ieee),
                    "raum": self.raeume.raum(ieee),
                    "z2m_name": g.name,
                    "modell": modell.name,
                    "bilder": list(modell.bilder),
                    "bild": self.belegung.get(ieee, {}).get("bild", modell.bilder[0]),
                    "vorhanden": not self.fehlt(ieee),
                    "arten": list(modell.arten),
                    "wartet": not modell.klicks_fertig,
                    "tasten": [{"key": t.key, "name": t.name} for t in modell.tasten],
                    "belegung": self.tasten(ieee),
                    "fehler": [
                        {"taste": t, "art": a, "text": text}
                        for (i, t, a), text in self.fehler.items()
                        if i == ieee
                    ],
                    "letzter": letzter,
                }
            )
        return {
            "schalter": sorted(schalter, key=lambda s: str(s["titel"]).casefold()),
            **orte(self.hass),
            "zeiten": self.zeiten_ms(),
            "grenzen": {"doppelklick_ms": DOPPELKLICK_MS, "halten_ms": HALTEN_MS},
            "verlauf": list(self.verlauf),
        }

    @staticmethod
    def _anmelden[T](liste: list[T], hoerer: T) -> CALLBACK_TYPE:
        liste.append(hoerer)

        @callback
        def ab() -> None:
            if hoerer in liste:
                liste.remove(hoerer)

        return ab

    def klicks_abonnieren(self, hoerer: Callable[[str, Klick], None]) -> CALLBACK_TYPE:
        return self._anmelden(self._klick_hoerer, hoerer)

    def neue_abonnieren(self, hoerer: Callable[[Geraet], None]) -> CALLBACK_TYPE:
        return self._anmelden(self._neu_hoerer, hoerer)

    def panel_abonnieren(self, hoerer: Callable[[dict[str, Any]], None]) -> CALLBACK_TYPE:
        return self._anmelden(self._panel_hoerer, hoerer)

    def _an_panel(self, nachricht: dict[str, Any]) -> None:
        for hoerer in list(self._panel_hoerer):
            hoerer(nachricht)
