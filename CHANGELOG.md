# Änderungen

## 0.2.0 – 24.12.2026

- Räume und Etagen als Ziel: Licht, Rollladen, Medien und Dimmen steuern jetzt auch ganze Bereiche und Etagen von Home Assistant. Neue Lampen im Raum gehören sofort dazu.
- „Umschalten“ für einen Raum schaltet gemeinsam: Brennt eine Lampe, gehen alle aus, sonst alle an.
- Beim Dimmen eines Raums ändern sich nur die Lampen, die schon brennen. Ist alles aus, gehen mit „Heller“ alle an.
- Neue Aktion „Lichter gemeinsam umschalten“ auch für eigene Automationen.

## 0.1.1 – 23.12.2026

- Schalter entfernen: Was in Zigbee2MQTT gelöscht ist, steht in der Übersicht unter „Nicht mehr in Zigbee2MQTT“ und lässt sich dort einzeln oder zusammen entfernen, samt Gerät und Belegungen.
- Solange Zigbee2MQTT noch startet, gilt kein Schalter mehr als gelöscht.

## 0.1.0 – 23.12.2026

- Erste Version: Wandschalter aus Zigbee2MQTT mit Bild, Taste antippen, Klickart wählen, Aktion hinterlegen.
- Einfach, zweifach und halten an jeder Taste, auch bei Schaltern, die nur „gedrückt“ und „losgelassen“ melden.
- Dimmen, solange die Taste gehalten wird: heller, dunkler oder im Wechsel.
- Übersicht nach Räumen: Es gelten die Bereiche von Home Assistant, nichts wird doppelt gepflegt.
- Je Taste ein Ereignis für eigene Automationen.
- Unterstützt: Friends of Hue mit PTM 215Z (Gira, Lightbee), Paulmann 501.34, YPHIX mit 8 Tasten, Xiaomi WXKG01LM.
