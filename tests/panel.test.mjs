// Tests der Panel-Funktionen: node --test tests/*.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
  AKTIONEN, FORMEN, aktionBauen, aktionLesen, aktionText, anzahlBelegt, aufzaehlen, belegungText, dimmRichtung, entitaetenSuchen, entfernenText, nachRaeumen, orteSuchen, schalterBild, vorZeit,
} from "../custom_components/schalter/frontend/schalter-panel.js";

const states = {
  "light.flur": { attributes: { friendly_name: "Flur" } }, "light.bad": { attributes: { friendly_name: "Bad" } }, "switch.pc": { attributes: {} },
};

test("jede Aktion übersteht den Weg Formular → Home Assistant → Formular", () => {
  for (const [typ, def] of Object.entries(AKTIONEN)) {
    for (const befehl of Object.keys(def.befehle)) {
      const f = { typ, befehl, entitaeten: [`${def.domains[0]}.x`], raeume: [], etagen: [], helligkeit: null };
      assert.deepEqual(aktionLesen(aktionBauen(f)), f);
      const raum = { ...f, entitaeten: [], raeume: ["bad"], etagen: ["eg"] };
      assert.deepEqual(aktionLesen(aktionBauen(raum)), def.orte ? raum : null);
    }
  }
});

test("Licht mit Helligkeit", () => {
  const a = aktionBauen({ typ: "licht", befehl: "an", entitaeten: ["light.flur"], raeume: [], etagen: [], helligkeit: 40 });
  assert.deepEqual(a, { action: "light.turn_on", target: { entity_id: ["light.flur"] }, data: { brightness_pct: 40 } });
  assert.equal(aktionText(a, states).unter, "Einschalten auf 40 %");
  assert.equal(aktionBauen({ typ: "licht", befehl: "an", entitaeten: [], raeume: [], etagen: [] }), null);
});

test("fremde Aktionen bleiben unangetastet", () => {
  assert.equal(aktionLesen({ delay: 5 }), null);
  assert.equal(aktionLesen({ action: "light.turn_on", target: { entity_id: "light.flur" }, data: { color_name: "red" } }), null);
  assert.equal(aktionLesen({ action: "light.toggle", target: { entity_id: "light.flur", area_id: "bad" } }), null);
  assert.equal(aktionText({ action: "notify.anna" }, states).titel, "notify.anna");
});

test("Texte", () => {
  assert.equal(aufzaehlen(["A", "B", "C"]), "A und 2 weitere");
  assert.equal(belegungText({ dimmen: { lampen: ["light.flur"], richtung: "dunkler" } }, states), "Flur dunkler dimmen");
  assert.equal(belegungText(undefined, states), "");
  assert.equal(vorZeit("2026-01-01T10:00:00Z", Date.parse("2026-01-01T10:03:10Z")), "vor 3 min");
});

test("Suche nach Name und Kennung", () => {
  assert.deepEqual(entitaetenSuchen(states, ["light"], "").map((e) => e.name), ["Bad", "Flur"]);
  assert.deepEqual(entitaetenSuchen(states, ["light"], "FLU").map((e) => e.id), ["light.flur"]);
  assert.deepEqual(entitaetenSuchen(states, ["switch"], "pc").map((e) => e.name), ["switch.pc"]);
});

test("Vorgabe beim Dimmen", () => {
  const s = { tasten: [1, 2] };
  assert.equal(dimmRichtung(s, "1"), "heller");
  assert.equal(dimmRichtung(s, "4"), "dunkler");
  assert.equal(dimmRichtung(s, "aus2"), "dunkler");
  assert.equal(dimmRichtung({ tasten: [1] }, "1"), "wechselnd");
});

test("Belegungen zählen", () => {
  assert.equal(anzahlBelegt({ arten: ["einfach", "halten"], tasten: [{ key: "1" }, { key: "2" }], belegung: { 1: { einfach: {}, doppelklick: true }, 2: { halten: {} } } }), 2);
});

test("jedes Bild hat genau die Tasten seines Modells", () => {
  const code = "import json,sys;sys.path.insert(0,'custom_components/schalter');from geraet import MODELLE;print(json.dumps([[m.bilder,[t.key for t in m.tasten]] for m in MODELLE.values()]))";
  for (const [bilder, tasten] of JSON.parse(execFileSync("python3", ["-c", code], { encoding: "utf8" }))) {
    for (const b of bilder) {
      assert.deepEqual(Object.keys(FORMEN[b]).sort(), [...tasten].sort());
      const svg = schalterBild(b, { tasten: tasten.map((key) => ({ key, name: key })), waehlbar: true, gewaehlt: tasten[0] });
      assert.equal(svg.match(/data-taste=/g).length, tasten.length);
    }
  }
});

test("Übersicht nach Räumen", () => {
  const raeume = [{ id: "bad", name: "Bad" }, { id: "flur", name: "Flur" }];
  const s = [{ ieee: 1, raum: null }, { ieee: 2, raum: "bad" }, { ieee: 3, raum: "weg" }];
  assert.deepEqual(nachRaeumen(s, raeume).map((g) => [g.name, g.schalter.map((x) => x.ieee)]), [["Bad", [2]], ["Ohne Raum", [1, 3]]]);
  assert.deepEqual(nachRaeumen([s[0]], raeume).map((g) => g.name), [""]);
});

test("Entfernen sagt, was verloren geht", () => {
  const s = (titel, belegung = {}) => ({ titel, belegung, arten: ["einfach"], tasten: [{ key: "1" }] });
  assert.equal(entfernenText([s("Flur")]), "„Flur“ wird hier und unter Geräte gelöscht.");
  assert.equal(entfernenText([s("Flur", { 1: { einfach: { aktionen: [{}] } } }), s("Bad")]), "2 Schalter werden hier und unter Geräte gelöscht, mit 1 Belegung.");
});

test("Räume und Etagen als Ziel", () => {
  const orte = { raeume: [{ id: "bad", name: "Bad", entitaeten: ["light.bad", "cover.bad"] }, { id: "keller", name: "Keller", entitaeten: [] }], etagen: [{ id: "eg", name: "Erdgeschoss", entitaeten: ["light.bad"] }] };
  const a = aktionBauen({ typ: "licht", befehl: "um", entitaeten: ["light.flur"], raeume: ["bad"], etagen: [] });
  assert.deepEqual(a, { action: "schalter.licht_umschalten", target: { entity_id: ["light.flur"], area_id: ["bad"] } });
  assert.deepEqual(aktionText(a, states, orte), { icon: "licht", titel: "Bad und Flur", unter: "Licht: Umschalten" });
  assert.equal(aktionText({ action: "light.turn_off", target: { floor_id: "eg", area_id: "weg" } }, states, orte).titel, "Erdgeschoss und Gelöschter Raum");
  assert.equal(aktionLesen({ action: "light.turn_off", target: { label_id: "nacht" } }), null);
  assert.equal(belegungText({ dimmen: { bereiche: ["bad"], richtung: "heller" } }, states, orte), "Bad heller dimmen");
  assert.deepEqual(orteSuchen(orte.raeume, ["light"], ""), [{ id: "bad", name: "Bad", anzahl: 1 }]);
  assert.deepEqual(orteSuchen(orte.raeume, ["light"], "", ["keller"]).map((o) => o.id), ["bad", "keller"]);
  assert.deepEqual(orteSuchen(orte.raeume, ["light"], "kel"), []);
});
