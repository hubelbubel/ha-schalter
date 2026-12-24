# CLAUDE.md

Home-Assistant-Integration (Domain `schalter`, per HACS installierbar). Entstanden aus `hubelbubel/ha-integration-vorlage`. Beschreibung für Nutzer: `README.md`.

## Aufbau

- `geraet/`: Modelle mit ihren Zigbee2MQTT-Meldungen (`modelle.py`), Klickerkennung als Zustandsautomat ohne Uhr (`erkennung.py`), Dimmschritte. Ohne HA-Importe.
- `zentrale.py`: MQTT-Abos (`<Basis>/bridge/devices`, je Schalter `<Basis>/<Name>`), Speicher `schalter.daten`, Skripte, Dimmen. Arbeitet ohne Panel: Fällt die Oberfläche nach einem HA-Update aus, schalten die Tasten weiter. Das bleibt so.
- `raeume.py`: Räume sind die Bereiche von HA, nicht im eigenen Speicher. Hält das eigene Gerät und das MQTT-Gerät von Zigbee2MQTT (`zigbee2mqtt_<ieee>`) im selben Bereich.
- `ziele.py`: Räume und Etagen als Ziel, aufgelöst von HA (`helpers/target.py`). Dienst `schalter.licht_umschalten` steht in Belegungen und Automationen des Nutzers und wird nicht umbenannt.
- `event.py`: je Taste ein Ereignis. Die Ereignisnamen (`EREIGNISSE` in `const.py`) stehen in Automationen des Nutzers und werden nicht umbenannt.
- Aktionen liegen im Format von Home Assistant im Speicher (`{"aktionen": [...]}`), Dimmen als `{"dimmen": {...}}`.
- `frontend/schalter-panel.js`: Panel ohne Build in einer Datei, Design „Anthrazit & Gold“ (Tokens wie `ha-mova-vacuum-card/frontend/src/design.ts`, gemeinsam ändern). Keine internen Bausteine des HA-Frontends außer `ha-menu-button`. Reine Funktionen und Bilder (`FORMEN`, `schalterBild`) als `export`, getestet in `tests/panel.test.mjs`.
- Neues Modell: Eintrag in `MODELLE`, Bild in `FORMEN`/`koerper`, Tastennamen in `dev/build_translations.py`, README. Meldungen an der Zigbee2MQTT-Dokumentation belegen.
- Noch nicht im gemeinsamen Test (`ha-zuhause/tests_gemeinsam`).

## Wer und wie

- Der Nutzer arbeitet vom Handy aus. Claude Code läuft in der Cloud und erreicht weder sein Home Assistant noch seine Geräte.
- Rückmeldungen von der echten Anlage kommen als Diagnose-Datei oder Screenshot im Chat. Daraus werden Testdaten.
- Neue Funktionen zum Ausprobieren erst als Beta-Version (`0.2.0b1`), stabile Version nach seiner Rückmeldung.
- Keine Pull Requests: Änderungen direkt auf `main`. Gepusht wird erst nach ausdrücklichem „pushen“.
- Screenshots nur schicken, wenn der Nutzer danach fragt (Projektanweisung); selbst ansehen zur Kontrolle ist richtig.

## Sprache und Stil

- Alles deutsch: Texte, README, Kommentare, Docstrings, Testnamen, Commit-Messages. Bezeichner im Code und Zustandsschlüssel der Entitäten englisch oder deutsch ohne Umlaute, immer klein mit Unterstrich.
- README sachlich, Schwellen und Bereiche als Tabellen mit echten Zahlen. Ganz oben der Hinweis „Nutzung auf eigene Gefahr“.

## Regeln für Home Assistant

- Einrichtung nur über die Oberfläche (`config_flow`), mit Prüfung vor dem Anlegen und Neu-Konfigurieren (`reconfigure`). Keine YAML-Konfiguration.
- Gerätelogik in einer eigenen Bibliothek ohne HA-Importe (`geraet/`); für Core müsste sie auf PyPI.
- `entry.runtime_data`, `has_entity_name`, Namen über `translation_key`, auch der Gerätename. Unique ID aus einer Seriennummer, wenn das Gerät eine liefert.
- Fehler als `UpdateFailed` bzw. `HomeAssistantError` mit `translation_key`. Zähler mit `TOTAL_INCREASING` behalten ihren Wert bei Ausfall (`RestoreSensor`).
- Selten Gebrauchtes `entity_registry_enabled_default=False`, Technisches `EntityCategory.DIAGNOSTIC`, Einstellungen `EntityCategory.CONFIG`, `PARALLEL_UPDATES` je Plattform.
- Diagnose mit geschwärzten Zugangsdaten. `quality_scale.yaml` ehrlich halten.
- Teilt sich das Gerät eine Verbindung mit anderen (Modbus), die gemeinsame Verbindung von HA nutzen (`homeassistant.components.modbus.async_get_unit`).

## Feste Abläufe

- **Texte** nur in `dev/build_translations.py`, dann `python dev/build_translations.py` und alle JSON committen. Ein Test prüft das.
- **Testbibliotheken:** CI und `dev/setup.sh` installieren die `.lock`-Datei. Änderungen nur in der `.txt`, dann `bash dev/sperren.sh` und beide committen; das setzt auch die Version von hassfest in der CI.
- **Diagnose:** `diagnose.py` ist der gemeinsame Teil aller Integrationen (Abschrift aus `ha-integration-vorlage`, dort getestet, gemeinsam ändern), `diagnostics.py` ergänzt die eigenen Teile. Der Nutzer schickt nur diese Datei: Neue Zustände und Quellen dort aufnehmen. Teile als `lambda`, weil sie erst bei geladenem Eintrag gerechnet werden.
- **Icon:** Motiv in `dev/brand.py`, dann `python dev/brand.py` und `brand/` committen.
- **Version** in `const.py`, `manifest.json` und README „Stand“, dazu „## x.y.z – TT.MM.JJJJ“ in `CHANGELOG.md` mit Punkten für Nutzer (deutsch, ohne Interna). Die CI legt daraus das Release an.
- **Sandkasten:** `dev/sandbox.json` beschreibt Simulator (falls nötig), Eingaben im Config-Flow und die Seiten für Screenshots.

## Prüfen (vor jedem Commit)

```bash
pytest tests -q && node --test tests/*.mjs
ruff check custom_components tests dev && ruff format --check custom_components && mypy
python dev/screenshot.py /tmp/shots        # Panel mit Beispieldaten (dev/preview.html, dev/demo.js)
python dev/ha_sandbox.py /tmp/ha-shots     # echtes HA mit nachgebautem Zigbee2MQTT
```

Grüne Tests heißen nicht „funktioniert an der Anlage“. Sag dem Nutzer, was er an der echten Anlage prüfen soll.
