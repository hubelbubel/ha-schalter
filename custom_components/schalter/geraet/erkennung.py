"""Klickerkennung: macht aus den Meldungen eines Schalters einfach, zweifach, dreifach, halten.

Kennt weder Home Assistant noch eine Uhr: Wer sie benutzt, gibt ``spaeter`` (Funktion nach x
Sekunden aufrufen, liefert das Abbrechen) und bekommt fertige Klicks über ``melden``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .modelle import Modell

type Abbrechen = Callable[[], None]
type Spaeter = Callable[[float, Callable[[], None]], Abbrechen]

ZAHLWORT = {1: "einfach", 2: "zweifach", 3: "dreifach"}


@dataclass(frozen=True)
class Klick:
    """Ein erkannter Klick. art: einfach, zweifach, dreifach, halten, loslassen."""

    taste: str
    art: str


@dataclass
class Zeiten:
    """Einstellbare Zeiten in Sekunden."""

    doppelklick: float = 0.35
    """So lange wartet ein Klick auf den nächsten."""
    halten: float = 0.5
    """Ab hier gilt eine gedrückte Taste als gehalten."""


@dataclass
class _Lauf:
    """Was an einer Taste gerade geschieht."""

    klicks: int = 0
    gedrueckt: bool = False
    gehalten: bool = False
    timer: Abbrechen | None = field(default=None, repr=False)


class Erkennung:
    """Ein Schalter. ``mehrfach`` sagt je Taste, auf wie viele Klicks gewartet werden soll;
    bei 1 meldet sich der einfache Klick sofort."""

    def __init__(
        self,
        modell: Modell,
        zeiten: Zeiten,
        mehrfach: Callable[[str], int],
        spaeter: Spaeter,
        melden: Callable[[Klick], None],
    ) -> None:
        self._modell = modell
        self._zeiten = zeiten
        self._mehrfach = mehrfach
        self._spaeter = spaeter
        self._melden = melden
        self._lauf = {t.key: _Lauf() for t in modell.tasten}

    def eingang(self, action: str) -> bool:
        """Verarbeitet einen Wert von ``action``; False, wenn er unbekannt ist."""
        meldung = self._modell.meldungen.get(action)
        if meldung is None:
            return False
        match meldung.signal:
            case "druck":
                self._druck(meldung.tasten[0])
            case "los":
                self._los(meldung.tasten[0])
            case "klick":
                self._klick(meldung.tasten[0], meldung.anzahl)
            case "halten":
                self._halten(meldung.tasten[0])
            case "stopp":
                for key in meldung.tasten:
                    self._ende(key)
        return True

    def beenden(self) -> None:
        """Bricht alle Wartezeiten ab; ein laufendes Halten wird sauber beendet."""
        for key, lauf in self._lauf.items():
            self._stoppen(lauf)
            lauf.klicks = 0
            lauf.gedrueckt = False
            self._ende(key)

    # --- Signale ---------------------------------------------------------------------

    def _druck(self, key: str) -> None:
        lauf = self._lauf[key]
        # Ging das letzte Loslassen verloren, endet das alte Halten hier.
        self._ende(key)
        lauf.gedrueckt = True
        self._warten(lauf, self._zeiten.halten, lambda: self._halten(key))

    def _los(self, key: str) -> None:
        lauf = self._lauf[key]
        if lauf.gehalten:
            self._ende(key)
        elif lauf.gedrueckt:
            lauf.gedrueckt = False
            self._gezaehlt(key)

    def _klick(self, key: str, anzahl: int) -> None:
        self._ende(key)
        if self._modell.klicks_fertig:
            self._melden(Klick(key, ZAHLWORT[anzahl]))
        else:
            self._gezaehlt(key)

    def _halten(self, key: str) -> None:
        lauf = self._lauf[key]
        if lauf.gehalten:
            return  # Wiederholte Meldung verlängert nichts und startet nichts neu.
        offen, lauf.klicks = lauf.klicks, 0
        self._stoppen(lauf)
        if offen:
            self._melden(Klick(key, ZAHLWORT[offen]))
        lauf.gehalten = True
        self._warten(lauf, self._modell.halten_max_s, lambda: self._ende(key))
        self._melden(Klick(key, "halten"))

    def _ende(self, key: str) -> None:
        lauf = self._lauf[key]
        if not lauf.gehalten:
            return
        lauf.gehalten = lauf.gedrueckt = False
        self._stoppen(lauf)
        self._melden(Klick(key, "loslassen"))

    # --- Zählen ----------------------------------------------------------------------

    def _gezaehlt(self, key: str) -> None:
        lauf = self._lauf[key]
        lauf.klicks += 1
        if lauf.klicks >= min(self._mehrfach(key), 3):
            self._fertig(key)
        else:
            self._warten(lauf, self._zeiten.doppelklick, lambda: self._fertig(key))

    def _fertig(self, key: str) -> None:
        lauf = self._lauf[key]
        self._stoppen(lauf)
        anzahl, lauf.klicks = min(lauf.klicks, 3), 0
        if anzahl:
            self._melden(Klick(key, ZAHLWORT[anzahl]))

    def _warten(self, lauf: _Lauf, sekunden: float, danach: Callable[[], None]) -> None:
        self._stoppen(lauf)

        def abgelaufen() -> None:
            lauf.timer = None
            danach()

        lauf.timer = self._spaeter(sekunden, abgelaufen)

    @staticmethod
    def _stoppen(lauf: _Lauf) -> None:
        if lauf.timer is not None:
            lauf.timer()
            lauf.timer = None
