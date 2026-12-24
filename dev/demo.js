// Vorschau ohne Home Assistant: erfundene Schalter, Lampen und Klicks; Änderungen bleiben im Speicher.
const VIER = [["1", "Links oben"], ["2", "Links unten"], ["3", "Rechts oben"], ["4", "Rechts unten"]].map(([key, name]) => ({ key, name }));
const ACHT = [1, 2, 3, 4].flatMap((n) => [{ key: `an${n}`, name: `Reihe ${n} links` }, { key: `aus${n}`, name: `Reihe ${n} rechts` }]);
const vor = (min) => new Date(Date.now() - min * 60000).toISOString();
const a = (action, id, data) => ({ action, target: { entity_id: [id] }, ...(data ? { data } : {}) });
const ALLE = ["einfach", "zweifach", "halten"];
const schalter = (ieee, titel, modell, bilder, bild, tasten, belegung, mehr = {}) => ({
  ieee, titel, z2m_name: titel.replaceAll(" ", "_"), modell, bilder, bild, vorhanden: true, arten: ALLE, wartet: true, tasten, belegung, fehler: [], letzter: null, ...mehr,
});
const licht = (id, richtung) => ({ dimmen: { lampen: [id], richtung, schritt: 6 } });
const PTM = "EnOcean PTM 215Z (Friends of Hue)";
const ORTE = {
  bad: ["light.bad_decke", "light.bad_spiegel"], buero: ["light.buero_schreibtisch"], dach: ["light.dachgeschoss_decke"], kind: ["light.kinderzimmer", "cover.kinderzimmer"], wohnen: ["light.wohnzimmer"],
};
const stand = {
  raeume: [["bad", "Bad"], ["buero", "Büro"], ["dach", "Dachgeschoss"], ["kind", "Kinderzimmer"], ["wohnen", "Wohnzimmer"]].map(([id, name]) => ({ id, name, entitaeten: ORTE[id] })),
  etagen: [{ id: "eg", name: "Erdgeschoss", entitaeten: ["light.wohnzimmer", "light.flur", "light.buero_schreibtisch"] }, { id: "og", name: "Obergeschoss", entitaeten: [...ORTE.bad, ...ORTE.dach, ...ORTE.kind] }],
  schalter: [
    schalter("a1", "Badezimmer Wandschalter", "YPHIX / Vesternet, 8 Tasten", ["yphix"], "yphix", ACHT, {
      an1: { einfach: { aktionen: [a("light.turn_on", "light.bad_decke")] }, halten: licht("light.bad_decke", "heller") },
      aus1: { einfach: { aktionen: [a("light.turn_off", "light.bad_decke")] }, halten: licht("light.bad_decke", "dunkler") },
      an2: { einfach: { aktionen: [a("light.toggle", "light.bad_spiegel")] } },
    }),
    schalter("a2", "Büro Wandschalter", "Paulmann 501.34", ["paulmann"], "paulmann", VIER, {
      1: { einfach: { aktionen: [a("light.toggle", "light.buero_schreibtisch")] } },
    }),
    schalter("a3", "Dachgeschoss Wandschalter", PTM, ["gira", "lightbee"], "gira", VIER, {
      1: { einfach: { aktionen: [a("light.toggle", "light.dachgeschoss_decke")] }, zweifach: { aktionen: [a("scene.turn_on", "scene.leselicht")] }, halten: licht("light.dachgeschoss_decke", "heller") },
      2: { halten: licht("light.dachgeschoss_decke", "dunkler") },
    }),
    schalter("a4", "Kinderzimmer Wandschalter", PTM, ["gira", "lightbee"], "lightbee", VIER, {
      1: { einfach: { aktionen: [{ action: "schalter.licht_umschalten", target: { floor_id: ["og"], area_id: ["wohnen"] } }] }, halten: { dimmen: { bereiche: ["kind"], richtung: "heller", schritt: 6 } } }, 3: { einfach: { aktionen: [a("scene.turn_on", "scene.gute_nacht")] } },
    }),
    schalter("a5", "PC Schalter", "Xiaomi WXKG01LM", ["xiaomi"], "xiaomi", [{ key: "1", name: "Taste" }], {
      1: { einfach: { aktionen: [a("homeassistant.toggle", "switch.pc_steckdose")] } },
    }, { arten: ["einfach", "zweifach", "dreifach", "halten"], wartet: false }),
    schalter("a6", "Alter Flurschalter", PTM, ["gira", "lightbee"], "gira", VIER, {
      1: { einfach: { aktionen: [a("light.toggle", "light.flur")] } },
    }, { vorhanden: false }),
    schalter("a7", "Alter Kellerschalter", PTM, ["gira", "lightbee"], "gira", VIER, {}, { vorhanden: false }),
  ],
  zeiten: { doppelklick_ms: 350, halten_ms: 500 },
  grenzen: { doppelklick_ms: [200, 800, 350], halten_ms: [300, 1500, 500] },
  verlauf: [
    { ieee: "a3", taste: "1", art: "zweifach", zeit: vor(2) }, { ieee: "a2", taste: "1", art: "einfach", zeit: vor(18) }, { ieee: "a5", taste: "1", art: "einfach", zeit: vor(75) },
  ],
};
const RAUM = { a1: "bad", a2: "buero", a3: "dach", a4: "kind", a5: "buero" };
for (const s of stand.schalter) s.raum = RAUM[s.ieee];
for (const s of stand.schalter) s.letzter = stand.verlauf.find((v) => v.ieee === s.ieee) || null;
const NAMEN = {
  "light.bad_decke": "Bad Decke", "light.bad_spiegel": "Bad Spiegel", "light.buero_schreibtisch": "Büro Schreibtisch", "light.dachgeschoss_decke": "Dachgeschoss Decke",
  "light.kinderzimmer": "Kinderzimmer", "light.wohnzimmer": "Wohnzimmer", "light.flur": "Flur", "scene.leselicht": "Leselicht", "scene.gute_nacht": "Gute Nacht", "scene.filmabend": "Filmabend",
  "switch.pc_steckdose": "PC Steckdose", "switch.kaffeemaschine": "Kaffeemaschine", "cover.kinderzimmer": "Rollladen Kinderzimmer", "media_player.kueche": "Radio Küche",
  "script.alles_aus": "Alles aus", "automation.nachtlicht": "Nachtlicht",
};
const states = Object.fromEntries(Object.entries(NAMEN).map(([id, friendly_name]) => [id, { state: "off", attributes: { friendly_name } }]));
let hoerer = () => {};
const finde = (m) => stand.schalter.find((s) => s.ieee === m.ieee);
const klick = (m, art) => hoerer({ typ: "klick", ieee: m.ieee, taste: m.taste, art, zeit: new Date().toISOString() });
const befehle = {
  stand: () => structuredClone(stand),
  belegen(m) {
    const t = (finde(m).belegung[m.taste] ??= {});
    if (m.wert) t[m.art] = m.wert;
    else delete t[m.art];
  },
  testen: (m) => klick(m, m.art),
  doppelklick: (m) => { (finde(m).belegung[m.taste] ??= {}).doppelklick = m.an; hoerer({ typ: "stand" }); },
  ansicht(m) { Object.assign(finde(m), m.titel ? { titel: m.titel } : {}, m.bild ? { bild: m.bild } : {}, "raum" in m ? { raum: m.raum } : {}); hoerer({ typ: "stand" }); },
  entfernen({ ieees }) { stand.schalter = stand.schalter.filter((s) => !ieees.includes(s.ieee)); hoerer({ typ: "stand" }); },
  zeiten({ doppelklick_ms, halten_ms }) { stand.zeiten = { doppelklick_ms, halten_ms }; hoerer({ typ: "stand" }); },
};
const frage = new URLSearchParams(location.search);
const panel = document.createElement("schalter-panel");
panel.hass = {
  states, themes: { darkMode: frage.get("theme") !== "light" }, user: { is_admin: true },
  callWS: async (m) => befehle[m.type.split("/")[1]](m),
  connection: { subscribeMessage: async (f) => { hoerer = f; return () => {}; } },
};
document.body.appendChild(panel);
