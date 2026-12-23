"""Klickerkennung je Modell, mit einer Uhr zum Vorstellen."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from custom_components.schalter.geraet import MODELLE, Erkennung, Klick, Zeiten, helligkeiten


class Probe:
    """Ein Schalter mit eigener Uhr."""

    def __init__(self, modell: str, mehrfach: int = 1) -> None:
        self.zeit = 0.0
        self.wecker: list[tuple[float, Callable[[], None]]] = []
        self.klicks: list[tuple[str, str]] = []
        self.schalter = Erkennung(
            MODELLE[modell], Zeiten(), lambda _: mehrfach, self._spaeter, self._melden
        )

    def _melden(self, klick: Klick) -> None:
        self.klicks.append((klick.taste, klick.art))

    def _spaeter(self, sekunden: float, funktion: Callable[[], None]) -> Callable[[], None]:
        eintrag = (self.zeit + sekunden, funktion)
        self.wecker.append(eintrag)
        return lambda: self.wecker.remove(eintrag)

    def warten(self, sekunden: float) -> None:
        ziel = self.zeit + sekunden
        while faellig := [w for w in self.wecker if w[0] <= ziel]:
            naechster = min(faellig, key=lambda w: w[0])
            self.wecker.remove(naechster)
            self.zeit = naechster[0]
            naechster[1]()
        self.zeit = ziel

    def __call__(self, *folge: str | float) -> list[tuple[str, str]]:
        for teil in folge:
            if isinstance(teil, str):
                assert self.schalter.eingang(teil), teil
            else:
                self.warten(teil)
        return self.klicks


def test_gira_einfach_kommt_sofort_ohne_doppelklick() -> None:
    assert Probe("PTM 215Z")("press_1", 0.1, "release_1") == [("1", "einfach")]


def test_gira_doppelklick() -> None:
    p = Probe("PTM 215Z", mehrfach=2)
    assert p("press_2", 0.1, "release_2") == []
    assert p(0.2, "press_2", 0.1, "release_2") == [("2", "zweifach")]
    assert p(2.0) == [("2", "zweifach")]


def test_gira_einfach_nach_der_wartezeit() -> None:
    p = Probe("PTM 215Z", mehrfach=2)
    assert p("press_1", 0.1, "release_1", 0.3) == []
    assert p(0.1) == [("1", "einfach")]


def test_gira_halten_und_loslassen() -> None:
    p = Probe("PTM 215Z")
    assert p("press_4", 0.6) == [("4", "halten")]
    assert p(2.0, "release_4") == [("4", "halten"), ("4", "loslassen")]


def test_gira_klick_und_dann_halten() -> None:
    p = Probe("PTM 215Z", mehrfach=2)
    p("press_1", 0.1, "release_1", 0.1, "press_1", 0.6, "release_1")
    assert p.klicks == [("1", "einfach"), ("1", "halten"), ("1", "loslassen")]


def test_verlorenes_loslassen_endet_von_selbst() -> None:
    p = Probe("PTM 215Z")
    assert p("press_1", 20.0) == [("1", "halten"), ("1", "loslassen")]
    assert p("release_1") == [("1", "halten"), ("1", "loslassen")]


def test_zwei_tasten_stoeren_sich_nicht() -> None:
    p = Probe("PTM 215Z")
    p("press_1", "press_3", 0.1, "release_3", 0.6, "release_1")
    assert p.klicks == [("3", "einfach"), ("1", "halten"), ("1", "loslassen")]


def test_paulmann_klick_halten_und_doppelklick() -> None:
    p = Probe("501.34", mehrfach=2)
    p("on_1", 0.2, "on_1", 1.0, "brightness_move_down_2", 1.0, "brightness_stop_2")
    assert p.klicks == [("1", "zweifach"), ("4", "halten"), ("4", "loslassen")]


def test_stopp_ohne_halten_macht_nichts() -> None:
    assert Probe("501.34")("brightness_stop_1") == []


@pytest.mark.parametrize("reihe", [1, 2, 3, 4])
def test_yphix_alle_reihen(reihe: int) -> None:
    p = Probe("VES-ZB-WAL-012")
    p(f"on_{reihe}", f"off_{reihe}", f"brightness_move_up_{reihe}", f"stop_{reihe}")
    an, aus = f"an{reihe}", f"aus{reihe}"
    assert p.klicks == [(an, "einfach"), (aus, "einfach"), (an, "halten"), (an, "loslassen")]


def test_xiaomi_zaehlt_selbst() -> None:
    p = Probe("WXKG01LM", mehrfach=3)
    p("single", "double", "triple", "hold", 1.0, "release")
    assert [art for _, art in p.klicks] == [
        "einfach", "zweifach", "dreifach", "halten", "loslassen",
    ]  # fmt: skip


def test_xiaomi_loslassen_bleibt_nach_vier_sekunden_aus() -> None:
    p = Probe("WXKG01LM")
    assert p("hold", 5.0) == [("1", "halten"), ("1", "loslassen")]


def test_unbekannte_meldung() -> None:
    assert not Probe("WXKG01LM").schalter.eingang("shake")


def test_beenden_stoppt_halten_und_wartezeiten() -> None:
    p = Probe("PTM 215Z", mehrfach=2)
    p("press_1", 0.6, "press_2", 0.1, "release_2")
    p.schalter.beenden()
    assert p.klicks == [("1", "halten"), ("1", "loslassen")]
    assert p.wecker == []


def test_dimmen_schaltet_nie_aus() -> None:
    assert helligkeiten({"a": 10, "b": 0}, -1, 6) == {"a": 3}
    assert helligkeiten({"a": 3, "b": 0}, -1, 6) == {}
    assert helligkeiten({"a": 250, "b": 0}, 1, 6) == {"a": 255, "b": 15}
    assert helligkeiten({"a": 255}, 1, 6) == {}
