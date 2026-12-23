#!/usr/bin/env python3
"""Zeichen der Integration. Die Zeichnung in svg() für jede Integration neu gestalten.

Erzeugt docs/logo.svg, docs/logo-dark.svg und brand/icon.png, dark_icon.png (+@2x).
Aufruf: python dev/brand.py  (Playwright + Chrome/Chromium)
"""

from __future__ import annotations

from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

DOMAIN = "schalter"
LIGHT = {"ink": "#2a2925", "accent": "#d9a63a"}
DARK = {"ink": "#f5f2eb", "accent": "#edc96e"}


def svg(c: dict[str, str], size: int = 256) -> str:
    """Wandschalter mit zwei Wippen; die Taste links oben leuchtet."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="{size}" height="{size}">'
        f'<rect x="20" y="20" width="216" height="216" rx="42" fill="none" stroke="{c["ink"]}" stroke-width="16"/>'
        f'<path d="M72 60H118V124H60V72A12 12 0 0 1 72 60Z" fill="{c["accent"]}"/>'
        f'<path d="M60 136H118V196H72A12 12 0 0 1 60 184Z M138 60H184A12 12 0 0 1 196 72V184A12 12 0 0 1 184 196H138Z" fill="{c["ink"]}" opacity=".9"/></svg>'
    )


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out = root / "custom_components" / DOMAIN / "brand"
    out.mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "logo.svg").write_text(svg(LIGHT) + "\n")
    (root / "docs" / "logo-dark.svg").write_text(svg(DARK) + "\n")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or ("/opt/pw-browsers/chromium" if Path("/opt/pw-browsers/chromium").exists() else None)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch()
        for name, palette in (("icon", LIGHT), ("dark_icon", DARK)):
            for px, suffix in ((256, ""), (512, "@2x")):
                page = browser.new_page(viewport={"width": px, "height": px})
                page.set_content(f'<body style="margin:0;background:transparent">{svg(palette, px)}</body>')
                page.screenshot(
                    path=str(out / f"{name}{suffix}.png"),
                    omit_background=True,
                    clip={"x": 0, "y": 0, "width": px, "height": px},
                )
                page.close()
        browser.close()
    print("ok")


if __name__ == "__main__":
    main()
