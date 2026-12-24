# Schalter

Integration für Home Assistant: Wandschalter aus Zigbee2MQTT mit Bild anzeigen, Taste antippen, Klickart wählen und Aktion hinterlegen.

> [!WARNING]
> **Nutzung auf eigene Gefahr.** Privates, inoffizielles Projekt ohne Verbindung zu den genannten Herstellern. Für Probleme, Fehlfunktionen oder Schäden an Geräten, Anlagen, Gebäuden oder anderen Dingen, die durch die Nutzung entstehen, wird keine Haftung und keine Verantwortung übernommen. Es gilt die MIT-Lizenz ohne jede Gewährleistung (siehe `LICENSE`).

## Unterstützte Schalter

| Schalter | Modell in Zigbee2MQTT | Tasten | Was der Schalter selbst meldet |
|---|---|---|---|
| Friends of Hue (Gira), Lightbee | PTM 215Z | 4 | gedrückt, losgelassen |
| Paulmann 501.34 | 501.34 | 4 | Klick, Halten, Loslassen |
| YPHIX, Vesternet | VES-ZB-WAL-012 | 8 | Klick, Halten, Loslassen |
| Xiaomi Mi Wireless Switch | WXKG01LM | 1 | 1 bis 3 Klicks, Halten, Loslassen |

Die Meldungen stammen aus der Dokumentation von Zigbee2MQTT und sind an echten Schaltern noch nicht bestätigt.

## Klickerkennung

| Klickart | Erkannt | Einstellbar |
|---|---|---|
| Einfach | sofort; 0,35 s später, wenn an der Taste auch „Zweifach“ belegt oder eingeschaltet ist | 0,2 bis 0,8 s |
| Zweifach | zweiter Klick innerhalb von 0,35 s | 0,2 bis 0,8 s |
| Dreifach | nur Xiaomi, zählt der Schalter selbst | nein |
| Halten | nach 0,5 s (PTM 215Z), sonst entscheidet der Schalter | 0,3 bis 1,5 s |

Geht das Loslassen im Funk verloren, endet das Halten nach 15 s, beim Xiaomi nach 4,5 s (Zigbee2MQTT meldet das Loslassen dort nur bis 4 s).

**Dimmen:** Solange die Taste gehalten wird, ändert sich die Helligkeit alle 0,25 s um 3, 6 oder 12 %. Dunkler dimmen schaltet nie aus, ausgeschaltete Lampen bleiben dabei aus. „Im Wechsel“ kehrt die Richtung bei jedem Halten um.

## Installation

1. Marketplace bzw. HACS → Benutzerdefinierte Repositories → `https://github.com/hubelbubel/ha-schalter`, Kategorie Integration.
2. „Schalter“ installieren, Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → „Schalter“. Voraussetzung: Die MQTT-Integration ist eingerichtet und Zigbee2MQTT läuft.
4. Basis-Thema bestätigen (fast immer `zigbee2mqtt`). Es steht in Zigbee2MQTT unter Einstellungen → MQTT und lässt sich später über „Neu konfigurieren“ ändern.

Die Schalter erscheinen von selbst in der Seitenleiste unter „Schalter“, auch später angelernte.

## Räume

Die Übersicht ist nach den Bereichen von Home Assistant gegliedert. Hat das Gerät von Zigbee2MQTT schon einen Bereich, übernimmt der Schalter ihn. Beide Geräte bleiben gleich, egal ob der Bereich hier im Panel oder in Home Assistant geändert wird. Neue Räume werden in Home Assistant angelegt (Einstellungen → Bereiche).

## Räume und Etagen als Ziel

Bei Licht, Rollladen, Medien und beim Dimmen lassen sich statt einzelner Geräte auch Räume und Etagen wählen, auch gemischt. Welche Geräte dazugehören, bestimmt Home Assistant bei jedem Tastendruck neu, wie bei Automationen. Ausgeblendete Entitäten bleiben unberührt.

| Aktion | Verhalten im Raum oder auf der Etage |
|---|---|
| Licht umschalten | brennt mindestens eine Lampe, gehen alle aus, sonst alle an (`schalter.licht_umschalten`) |
| Licht ein- und ausschalten, Medien | alle gleich |
| Rollladen umschalten | jeder für sich (`cover.toggle`); für gleiche Stellung „Öffnen“ und „Schließen“ nehmen |
| Dimmen | nur brennende Lampen; ist alles aus, macht „Heller“ alle an |

„Gerät“ (Steckdosen, Lüfter), Szenen, Skripte und Automationen werden einzeln gewählt, damit keine Steckdose versehentlich mit ausgeht. Liegen eine Gruppe aus Zigbee2MQTT und ihre Lampen im selben Raum, besser die Gruppe oder die Lampen ausblenden, sonst werden sie doppelt gedimmt.

## Eigene Automationen

Jede Taste ist ein Ereignis (`event.…`), auch ohne Belegung im Panel.

| Ereignis | Bedeutung |
|---|---|
| `single_press` | einfach |
| `double_press` | zweifach (bei Schaltern ohne eigenes Zählen nur, wenn belegt oder im Panel eingeschaltet) |
| `triple_press` | dreifach, nur Xiaomi |
| `long_press_start`, `long_press_end` | Halten beginnt, losgelassen |

```yaml
triggers:
  - trigger: state
    entity_id: event.dachgeschoss_wandschalter_links_oben
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.dachgeschoss_wandschalter_links_oben
    attribute: event_type
    state: double_press
actions:
  - action: scene.turn_on
    target:
      entity_id: scene.leselicht
```

## Grenzen und Fehlersuche

- Ohne die Integration gibt es auch ihre Ereignisse nicht mehr.
- Zwei Tasten gleichzeitig (PTM 215Z) werden nicht ausgewertet und stehen im Verlauf als unbekannte Meldung.
- Zigbee2MQTT muss JSON senden (Einstellung `advanced.output`: `json`, das ist die Vorgabe, oder `attribute_and_json`).
- Löst eine Taste doppelt aus, gibt es für sie noch eine alte Automation.
- Tut eine Taste nichts: Reiter „Verlauf“ zeigt, was ankommt. Für die Fehlersuche die Diagnose-Datei am Integrationseintrag herunterladen.

## Schalter entfernen

Zuerst in Zigbee2MQTT löschen. Danach steht der Schalter in der Übersicht unter „Nicht mehr in Zigbee2MQTT“ und lässt sich dort entfernen, einzeln oder alle zusammen. Gerät, Ereignisse und Belegungen gehen mit. Von selbst löscht die Integration nichts, damit ein neu angelernter Schalter seine Belegungen behält.

## Entfernen

Integrationseintrag löschen (löscht auch die Belegungen), dann im Marketplace bzw. in HACS entfernen und Home Assistant neu starten.

## Entwicklung

```bash
bash dev/setup.sh && source .venv/bin/activate
pytest tests -q && node --test tests/*.mjs
python dev/screenshot.py /tmp/shots
python dev/ha_sandbox.py /tmp/ha-shots
```

## Stand

Version 0.2.0. Getestet in einem echten Home Assistant 2026.10 mit nachgebautem Zigbee2MQTT, noch nicht an echten Schaltern.
