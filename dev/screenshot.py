#!/usr/bin/env python3
"""Rendert dev/preview.html und meldet Konsolenfehler und seitliches Überlaufen.

Aufruf (im Hauptordner):  python dev/screenshot.py /tmp/shots
"""

from __future__ import annotations

import functools
import http.server
from pathlib import Path
import shutil
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parents[1]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/shots")
CLOUD_CHROME = "/opt/pw-browsers/chromium" if Path("/opt/pw-browsers/chromium").exists() else None
HANDY, TABLET = (390, 844), (820, 1180)
# Name, Größe, Thema, nacheinander angeklickte Elemente
SHOTS: list[tuple[str, tuple[int, int], str, list[str]]] = [
    ("uebersicht-handy", HANDY, "dark", []),
    ("uebersicht-tablet-hell", TABLET, "light", []),
    *[(f"detail-{b}", HANDY, "dark", [f"[data-ieee={i}]"]) for i, b in (("a1", "yphix"), ("a2", "paulmann"), ("a4", "lightbee"), ("a5", "xiaomi"))],
    ("detail-gira-halten", HANDY, "dark", ["[data-ieee=a3]", "[data-art=halten]"]),
    ("detail-gira-hell", HANDY, "light", ["[data-ieee=a3]", "[data-taste='4']"]),
    ("detail-tablet", TABLET, "dark", ["[data-ieee=a3]", "[data-art=zweifach]"]),
    ("aktion", HANDY, "dark", ["[data-ieee=a3]", "[data-taste='4']", "[data-aktion=neu]", "[data-befehl=an]", "[data-id='light.flur']"]),
    ("ansicht", HANDY, "dark", ["[data-ieee=a4]", "[data-aktion=ansicht]"]),
    ("ziel-raeume", HANDY, "dark", ["[data-ieee=a4]", "[data-aktion=neu]", "[data-ziel=raeume]", "[data-id=bad]"]),
    ("ziel-gespeichert", HANDY, "light", ["[data-ieee=a4]", "[data-aktion=neu]", "[data-ziel=raeume]", "[data-id=bad]", "[data-id=dach]", "[data-aktion=sichern]"]),
    ("ziel-dimmen", HANDY, "dark", ["[data-ieee=a4]", "[data-art=halten]"]),
    ("weg-schalter", HANDY, "light", ["[data-ieee=a6]"]),
    ("weg-frage", HANDY, "dark", ["[data-aktion=weg]"]),
    ("weg-danach", HANDY, "dark", ["[data-aktion=weg]", "[data-aktion=weg-ja]"]),
    ("uebersicht-tablet", TABLET, "dark", []),
    ("live", HANDY, "dark", ["[data-ieee=a3]", "[data-aktion=testen]"]),
    ("verlauf", HANDY, "dark", ["[data-tab=verlauf]"]),
    ("einstellungen", HANDY, "dark", ["[data-tab=zeiten]"]),
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    """Server ohne Zugriffszeilen."""

    def log_message(self, *args: object) -> None:
        """Nichts ausgeben."""


def main() -> int:
    """Macht alle Bilder."""
    OUT.mkdir(parents=True, exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    problems: list[str] = []
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or CLOUD_CHROME
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome)
        for name, (width, height), theme, clicks in SHOTS:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.on("pageerror", lambda e, n=name: problems.append(f"{n}: {e}"))
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/dev/preview.html?theme={theme}")
            for selector in clicks:
                page.locator(selector).first.click()
            page.wait_for_timeout(350)
            if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                problems.append(f"{name}: läuft seitlich über")
            page.screenshot(path=OUT / f"{name}.png")
            page.close()
        browser.close()
    print("\n".join(problems) or "Keine Fehler, kein Überlaufen")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
