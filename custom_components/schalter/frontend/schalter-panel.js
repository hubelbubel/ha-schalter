// Panel „Schalter“: Schalter auswählen, Taste antippen, Klickart wählen, Aktion hinterlegen.
//
// Ohne Build-Schritt und in einer Datei: Nebendateien lädt Home Assistant ohne ?v=VERSION und behält
// sie lange im Zwischenspeicher. Bewusst ohne Bausteine aus dem Frontend von Home Assistant (außer
// dem Menüknopf): Die ändern sich mit Updates. Klickerkennung und Aktionen laufen ohne dieses Panel.

// --- Reine Funktionen (tests/panel.test.mjs) -----------------------------------------------------

export const ART_NAMEN = { einfach: "Einfach", zweifach: "Zweifach", dreifach: "Dreifach", halten: "Halten", loslassen: "Losgelassen" };

export const AKTIONEN = {
  licht: {
    name: "Licht", icon: "licht", domains: ["light"], orte: true,
    befehle: { um: ["Umschalten", "light.toggle"], an: ["Einschalten", "light.turn_on"], aus: ["Ausschalten", "light.turn_off"] },
  },
  szene: { name: "Szene", icon: "szene", domains: ["scene"], befehle: { an: ["Aktivieren", "scene.turn_on"] } },
  geraet: {
    name: "Gerät", icon: "geraet", domains: ["switch", "input_boolean", "fan", "humidifier"],
    befehle: { um: ["Umschalten", "homeassistant.toggle"], an: ["Einschalten", "homeassistant.turn_on"], aus: ["Ausschalten", "homeassistant.turn_off"] },
  },
  rollladen: {
    name: "Rollladen", icon: "rollladen", domains: ["cover"], orte: true,
    befehle: { um: ["Umschalten", "cover.toggle"], auf: ["Öffnen", "cover.open_cover"], zu: ["Schließen", "cover.close_cover"], stopp: ["Stoppen", "cover.stop_cover"] },
  },
  medien: {
    name: "Medien", icon: "medien", domains: ["media_player"], orte: true,
    befehle: {
      play: ["Wiedergabe/Pause", "media_player.media_play_pause"], lauter: ["Lauter", "media_player.volume_up"],
      leiser: ["Leiser", "media_player.volume_down"], weiter: ["Nächster Titel", "media_player.media_next_track"], aus: ["Ausschalten", "media_player.turn_off"],
    },
  },
  skript: { name: "Skript", icon: "skript", domains: ["script"], befehle: { an: ["Starten", "script.turn_on"] } },
  automation: { name: "Automation", icon: "skript", domains: ["automation"], befehle: { an: ["Auslösen", "automation.trigger"] } },
};

const liste = (x) => (x == null ? [] : Array.isArray(x) ? x : [x]);

/** Auswahl im Formular → Feld im Ziel von Home Assistant und beim Dimmen. */
export const ZIELE = {
  entitaeten: { name: "Einzeln", ziel: "entity_id", dimmen: "lampen" },
  raeume: { name: "Räume", ziel: "area_id", dimmen: "bereiche" },
  etagen: { name: "Etagen", ziel: "floor_id", dimmen: "etagen" },
};
const ZIEL_LISTE = Object.keys(ZIELE);
const hatOrt = (f) => f.raeume.length + f.etagen.length > 0;
export const zielLeer = (f) => !f.entitaeten.length && !hatOrt(f);
/** feld: „ziel“ oder „dimmen“; leere Listen fallen weg. */
export const zielSchreiben = (f, feld) => Object.fromEntries(ZIEL_LISTE.filter((k) => f[k].length).map((k) => [ZIELE[k][feld], [...f[k]]]));
export const zielLesen = (wert, feld) => Object.fromEntries(ZIEL_LISTE.map((k) => [k, [...liste(wert?.[ZIELE[k][feld]])]]));

/** Mit Räumen schaltet „Umschalten“ alle Lampen gemeinsam, light.toggle kehrt jede einzeln um. */
const dienst = (typ, befehl, f) => (typ === "licht" && befehl === "um" && hatOrt(f) ? "schalter.licht_umschalten" : AKTIONEN[typ].befehle[befehl][1]);

/** Formular → Aktion im Format von Home Assistant. */
export function aktionBauen(f) {
  const { typ, befehl, helligkeit } = f;
  const def = AKTIONEN[typ];
  if (!def?.befehle[befehl] || zielLeer(f) || (hatOrt(f) && !def.orte)) return null;
  const aktion = { action: dienst(typ, befehl, f), target: zielSchreiben(f, "ziel") };
  if (typ === "licht" && befehl === "an" && helligkeit) aktion.data = { brightness_pct: helligkeit };
  return aktion;
}

/** Aktion → Formular; null, wenn das Formular sie nicht darstellen kann. */
export function aktionLesen(aktion) {
  const { action, target, data, ...rest } = aktion || {};
  const ziel = zielLesen(target, "ziel");
  const bekannt = ZIEL_LISTE.map((k) => ZIELE[k].ziel);
  if (!action || zielLeer(ziel) || Object.keys(rest).length || !Object.keys(target).every((k) => bekannt.includes(k))) return null;
  for (const [typ, def] of Object.entries(AKTIONEN)) {
    if (hatOrt(ziel) && !def.orte) continue;
    for (const befehl of Object.keys(def.befehle)) {
      if (dienst(typ, befehl, ziel) !== action || !ziel.entitaeten.every((e) => def.domains.includes(e.split(".")[0]))) continue;
      const { brightness_pct: helligkeit = null, ...fremd } = data || {};
      if (Object.keys(fremd).length || (helligkeit && befehl !== "an")) return null;
      return { typ, befehl, ...ziel, helligkeit };
    }
  }
  return null;
}

export const entitaetName = (id, states) => states?.[id]?.attributes?.friendly_name || id;

export function aufzaehlen(namen) {
  if (namen.length <= 2) return namen.join(" und ");
  return `${namen[0]} und ${namen.length - 1} weitere`;
}

/** Namen der Ziele, das Größte zuerst. orte: { raeume, etagen } aus schalter/stand. */
export function zielNamen(f, states, orte) {
  const namen = (k, weg) => f[k].map((id) => orte?.[k]?.find((o) => o.id === id)?.name || weg);
  return [...namen("etagen", "Gelöschte Etage"), ...namen("raeume", "Gelöschter Raum"), ...f.entitaeten.map((e) => entitaetName(e, states))];
}

/** Räume oder Etagen, in denen es etwas Passendes gibt; ausgewählte bleiben immer sichtbar. */
export function orteSuchen(orte, domains, suche, gewaehlt = []) {
  const s = suche.trim().toLowerCase();
  return orte
    .map((o) => ({ id: o.id, name: o.name, anzahl: o.entitaeten.filter((e) => domains.includes(e.split(".")[0])).length }))
    .filter((o) => (o.anzahl || gewaehlt.includes(o.id)) && (!s || o.name.toLowerCase().includes(s)));
}

/** Zwei Zeilen Text zu einer Aktion. */
export function aktionText(aktion, states, orte) {
  const f = aktionLesen(aktion);
  if (!f) return { icon: "skript", titel: aktion?.alias || aktion?.action || "Eigene Aktion", unter: "Eigene Aktion, hier nicht änderbar" };
  const def = AKTIONEN[f.typ];
  const zusatz = f.helligkeit ? ` auf ${f.helligkeit} %` : "";
  return { icon: def.icon, titel: aufzaehlen(zielNamen(f, states, orte)), unter: (hatOrt(f) ? `${def.name}: ` : "") + def.befehle[f.befehl][0] + zusatz };
}

/** Kurztext der Belegung einer Taste und Klickart. */
export function belegungText(wert, states, orte) {
  if (!wert) return "";
  if (wert.dimmen) {
    const wie = { heller: "heller dimmen", dunkler: "dunkler dimmen", wechselnd: "dimmen" }[wert.dimmen.richtung];
    return `${aufzaehlen(zielNamen(zielLesen(wert.dimmen, "dimmen"), states, orte))} ${wie}`;
  }
  const a = liste(wert.aktionen);
  if (!a.length) return "";
  const t = aktionText(a[0], states, orte);
  return `${t.titel}: ${t.unter}${a.length > 1 ? ` (+${a.length - 1})` : ""}`;
}

export const belegteArten = (schalter, taste) => schalter.arten.filter((a) => schalter.belegung[taste]?.[a]);
export const anzahlBelegt = (schalter) => schalter.tasten.reduce((n, t) => n + belegteArten(schalter, t.key).length, 0);

/** Passende Vorgabe beim Dimmen: oben und links heller, unten und rechts dunkler. */
export function dimmRichtung(schalter, taste) {
  if (schalter.tasten.length === 1) return "wechselnd";
  return ["2", "4"].includes(taste) || taste.startsWith("aus") ? "dunkler" : "heller";
}

export function entitaetenSuchen(states, domains, suche) {
  const s = suche.trim().toLowerCase();
  return Object.keys(states)
    .filter((id) => domains.includes(id.split(".")[0]))
    .map((id) => ({ id, name: entitaetName(id, states) }))
    .filter((e) => !s || e.name.toLowerCase().includes(s) || e.id.includes(s))
    .sort((a, b) => a.name.localeCompare(b.name, "de"));
}

/** Was beim Entfernen verloren geht, als Satz. */
export function entfernenText(schalter) {
  const n = schalter.reduce((summe, s) => summe + anzahlBelegt(s), 0);
  const wer = schalter.length === 1 ? `„${schalter[0].titel}“ wird` : `${schalter.length} Schalter werden`;
  return `${wer} hier und unter Geräte gelöscht${n ? `, mit ${n} ${n === 1 ? "Belegung" : "Belegungen"}` : ""}.`;
}

/** Schalter je Raum, Räume nach Namen, ohne Raum zuletzt. Gibt es keinen Raum, eine Gruppe ohne Namen. */
export function nachRaeumen(schalter, raeume) {
  const gruppen = raeume.map((r) => ({ name: r.name, schalter: schalter.filter((s) => s.raum === r.id) })).filter((g) => g.schalter.length);
  const rest = schalter.filter((s) => !raeume.some((r) => r.id === s.raum));
  if (rest.length) gruppen.push({ name: gruppen.length ? "Ohne Raum" : "", schalter: rest });
  return gruppen;
}

export function vorZeit(iso, jetzt = Date.now()) {
  const s = Math.max(0, Math.round((jetzt - new Date(iso).getTime()) / 1000));
  if (s < 10) return "gerade eben";
  if (s < 60) return `vor ${s} s`;
  if (s < 3600) return `vor ${Math.floor(s / 60)} min`;
  if (s < 86400) return `vor ${Math.floor(s / 3600)} h`;
  return new Date(iso).toLocaleDateString("de-DE", { day: "numeric", month: "short" });
}

const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// --- Bilder der Schalter -------------------------------------------------------------------------
//
// Alle Zeichnungen 300×300. FORMEN nennt je Bild die Flächen der Tasten; dieselben Flächen werden
// gezeichnet, hervorgehoben und angetippt.

const vier = (x, y, b, h, fuge) => ({
  1: [x, y, b, h], 2: [x, y + h, b, h], 3: [x + b + fuge, y, b, h], 4: [x + b + fuge, y + h, b, h],
});
export const FORMEN = {
  gira: vier(52, 52, 97, 98, 2),
  lightbee: vier(40, 40, 108.5, 110, 3),
  paulmann: { 1: [50, 50, 58, 99], 2: [50, 151, 58, 99], 3: [192, 50, 58, 99], 4: [192, 151, 58, 99] },
  yphix: Object.fromEntries([0, 1, 2, 3].flatMap((i) => [
    [`an${i + 1}`, [46, 46 + i * 52.4, 61, 50.8]], [`aus${i + 1}`, [193, 46 + i * 52.4, 61, 50.8]],
  ])),
  xiaomi: { 1: [44, 44, 212, 212] },
};
export const BILD_NAMEN = { gira: "Gira", lightbee: "Lightbee", paulmann: "Paulmann", yphix: "YPHIX", xiaomi: "Xiaomi" };

let bildNr = 0;

function rahmen(id, r) {
  return `<rect x="8" y="12" width="284" height="284" rx="${r}" fill="#000" opacity=".45" filter="url(#${id}w)"/>
  <rect x="8" y="8" width="284" height="284" rx="${r}" fill="url(#${id}r)"/>
  <rect x="9" y="9" width="282" height="282" rx="${r - 1}" fill="none" stroke="#fff" stroke-opacity=".9" stroke-width="1.5"/>
  <path d="M${8 + r} 291.3H${292 - r}" stroke="#a9a59b" stroke-width="1.4" stroke-linecap="round"/>`;
}

const verlauf = (id, art, stopps) => `<linearGradient id="${id}" ${art}>${stopps.map(([o, c, a = 1]) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join("")}</linearGradient>`;
const SENK = 'x1="0" y1="0" x2="0" y2="1"';
const SCHRAEG = 'x1="0" y1="0" x2="1" y2="1"';

/** Zwei blanke Wippen: jede oben heller, unten leicht abfallend, weiche Knickkante in der Mitte. */
function wippen(id, f, rx) {
  return [f[1], f[3]].map(([x, y, b, h]) => `<rect x="${x}" y="${y}" width="${b}" height="${h * 2}" rx="${rx}" fill="url(#${id}t)"/>
    <rect x="${x + 0.8}" y="${y + 0.8}" width="${b - 1.6}" height="${h * 2 - 1.6}" rx="${rx}" fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="1.2"/>
    <rect x="${x}" y="${y + h - 14}" width="${b}" height="28" fill="url(#${id}k)"/>`).join("");
}

/** Einzelne Taste mit eigener Kante und aufgedrucktem Zeichen. */
function einzeltaste([x, y, b, h], id, zeichen) {
  const cx = x + b / 2, cy = y + h / 2;
  const druck = zeichen === "I" ? `<path d="M${cx} ${cy - 7}v14" stroke="#8d8a83" stroke-width="1.8" stroke-linecap="round"/>`
    : `<circle cx="${cx}" cy="${cy}" r="6.5" fill="none" stroke="#8d8a83" stroke-width="1.7"/>`;
  return `<rect x="${x}" y="${y}" width="${b}" height="${h}" rx="3" fill="url(#${id}t)"/>
    <path d="M${x + 3} ${y + 0.9}h${b - 6}" stroke="#fff" stroke-width="1.4"/><path d="M${x + 3} ${y + h - 0.8}h${b - 6}" stroke="#b9b5ab" stroke-width="1.2"/>${druck}`;
}

function koerper(form, id) {
  const f = FORMEN[form];
  const defs = `<defs>
    <filter id="${id}w" x="-20%" y="-20%" width="140%" height="150%"><feGaussianBlur stdDeviation="9"/></filter>
    <filter id="${id}g" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="7"/></filter>
    ${verlauf(`${id}r`, SCHRAEG, [[0, "#ffffff"], [0.55, "#f3f1ec"], [1, "#dedad1"]])}
    ${verlauf(`${id}t`, SENK, [[0, "#fdfcfa"], [0.5, "#f4f2ed"], [1, "#e6e3db"]])}
    ${verlauf(`${id}k`, SENK, [[0, "#cfcbc1", 0], [0.5, "#cfcbc1", 0.34], [0.52, "#ffffff", 0.5], [1, "#ffffff", 0]])}
    ${verlauf(`${id}m`, SCHRAEG, [[0, "#e9edf0"], [0.45, "#dfe4e8"], [1, "#cfd5da"]])}
    <radialGradient id="${id}x" cx=".38" cy=".3" r=".85"><stop offset="0" stop-color="#ffffff"/><stop offset=".6" stop-color="#f3f1ed"/><stop offset="1" stop-color="#d6d2c9"/></radialGradient>
  </defs>`;
  if (form === "gira") {
    return `${defs}${rahmen(id, 16)}<rect x="48.5" y="48.5" width="203" height="203" rx="5" fill="#a8a499"/><rect x="50" y="50.5" width="200" height="200" rx="4" fill="#6f6c64"/>${wippen(id, f, 2.5)}`;
  }
  if (form === "lightbee") {
    // Breite Schräge ringsum mit Gehrung in den Ecken, matte flache Wippen
    return `${defs}<rect x="8" y="14" width="284" height="284" rx="9" fill="#000" opacity=".45" filter="url(#${id}w)"/>
      <rect x="8" y="8" width="284" height="284" rx="9" fill="#e4e2df"/>
      <path d="M12 9H288L262 35H38Z" fill="#f7f6f4"/><path d="M9 12V288L35 262V38Z" fill="#ebe9e6"/><path d="M291 12V288L265 262V38Z" fill="#d9d6d2"/><path d="M12 291H288L262 265H38Z" fill="#cac7c2"/>
      <rect x="33" y="33" width="234" height="234" rx="7" fill="#f1efec"/><rect x="33.7" y="33.7" width="232.6" height="232.6" rx="6.5" fill="none" stroke="#fff" stroke-width="1.3"/>
      <rect x="38.5" y="38.5" width="223" height="223" rx="3" fill="#77736c"/>${wippen(id, f, 2)}`;
  }
  if (form === "paulmann") {
    return `${defs}${rahmen(id, 20)}<rect x="46.5" y="46.5" width="207" height="207" rx="6" fill="#8f8b82"/>
      <rect x="109.5" y="50" width="81" height="200" rx="2" fill="#efeeea"/><path d="M109.5 51h81" stroke="#fff" stroke-width="1.5"/>
      ${["1", "2", "3", "4"].map((k) => einzeltaste(f[k], id, k === "1" || k === "3" ? "I" : "O")).join("")}
      <circle cx="150" cy="70" r="5" fill="#8fd14f" opacity=".3"/><circle cx="150" cy="70" r="2.4" fill="#8fd14f"/>`;
  }
  if (form === "yphix") {
    return `${defs}${rahmen(id, 22)}<rect x="42.5" y="42.5" width="215" height="215" rx="6" fill="#8f8b82"/>
      <rect x="108.6" y="46" width="82.8" height="208" rx="2" fill="url(#${id}m)"/><path d="M109 47h82M109 253h82" stroke="#fff" stroke-width="1.6"/>
      <path d="M112 50L176 50 124 250 112 250Z" fill="#fff" opacity=".22"/>
      ${Object.entries(f).map(([k, r]) => einzeltaste(r, id, k.startsWith("an") ? "I" : "O")).join("")}<rect x="147.5" y="63" width="5" height="5" rx="1" fill="#5b6066"/>`;
  }
  return `${defs}<ellipse cx="150" cy="166" rx="112" ry="112" fill="#000" opacity=".45" filter="url(#${id}w)"/>
    <circle cx="146" cy="153" r="112" fill="#a9a59c"/><circle cx="147.5" cy="152" r="111" fill="#c9c5bc"/>
    <circle cx="150" cy="150" r="110" fill="url(#${id}x)"/><circle cx="150" cy="150" r="109" fill="none" stroke="#fff" stroke-width="1.6"/>
    <circle cx="150" cy="150" r="96" fill="none" stroke="#d9d5cc" stroke-width="1"/><circle cx="150" cy="232" r="2.2" fill="#b7b3aa"/>`;
}

function flaeche(form, r, extra) {
  if (form === "xiaomi") return `<circle cx="150" cy="150" r="106" ${extra}/>`;
  const [x, y, b, h] = r;
  return `<rect x="${x + 2}" y="${y + 2}" width="${b - 4}" height="${h - 4}" rx="4" ${extra}/>`;
}

/** Bild eines Schalters. tasten: Beschriftungen je Taste; nur mit `waehlbar` antippbar. */
export function schalterBild(form, { tasten = [], gewaehlt = null, belegt = [], gedrueckt = null, waehlbar = false } = {}) {
  const id = `b${++bildNr}`;
  const flaechen = tasten.filter((t) => FORMEN[form]?.[t.key]).map((t) => {
    const r = FORMEN[form][t.key];
    const an = t.key === gewaehlt;
    const [px, py] = form === "xiaomi" ? [150, 78] : [r[0] + r[2] - 12, r[1] + 12];
    const teile = [
      an ? flaeche(form, r, `fill="none" stroke="#e2b04a" stroke-width="7" opacity=".55" filter="url(#${id}g)"`) : "",
      an ? flaeche(form, r, 'fill="#edc96e" fill-opacity=".26" stroke="#d9a63a" stroke-width="2.6"') : "",
      t.key === gedrueckt ? flaeche(form, r, 'class="druck" fill="#d99a1f"') : "",
      belegt.includes(t.key) ? `<circle cx="${px}" cy="${py}" r="4.6" fill="#c98f1d" stroke="#fff" stroke-width="1.4"/>` : "",
    ].join("");
    if (!waehlbar) return teile;
    const text = `${t.name}${belegt.includes(t.key) ? ", belegt" : ""}`;
    return `<g class="taste" data-aktion="taste" data-taste="${esc(t.key)}" role="button" tabindex="0" aria-pressed="${an}" aria-label="${esc(text)}">${teile}${flaeche(form, r, 'class="treffer" fill="transparent"')}</g>`;
  }).join("");
  return `<svg class="schalterbild" viewBox="0 0 300 310" ${waehlbar ? 'role="group" aria-label="Tasten"' : 'aria-hidden="true"'}>${koerper(form, id)}${flaechen}</svg>`;
}

// --- Gestaltung ----------------------------------------------------------------------------------
// Design-System „Anthrazit & Gold“: Werte wie ha-mova-vacuum-card/frontend/src/design.ts, gemeinsam ändern.

const ICON = {
  schalter: '<rect x="4" y="3.5" width="16" height="17" rx="3"/><path d="M12 3.5v17M8 9v2M16 9v2"/>',
  liste: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1.2"/><circle cx="4.5" cy="12" r="1.2"/><circle cx="4.5" cy="18" r="1.2"/>',
  regler: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
  zurueck: '<path d="M15 6l-6 6 6 6"/>', weiter: '<path d="M9 6l6 6-6 6"/>', zu: '<path d="M6 6l12 12M18 6L6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>', haken: '<path d="M5 12.5l4.5 4.5L19 7.5"/>', start: '<path d="M8 5.5v13l10.5-6.5z"/>',
  licht: '<path d="M9 17.5h6M10 20.5h4M8.5 14.5C6.8 13.3 6 11.700 6 10a6 6 0 0 1 12 0c0 1.700-.8 3.300-2.500 4.500v0H8.500z"/>',
  szene: '<path d="M12 3.500l2.300 5.200 5.700.6-4.300 3.800 1.200 5.600L12 15.800l-4.900 2.900 1.200-5.600L4 9.300l5.700-.6z"/>',
  geraet: '<path d="M12 3.500v8M7.200 6.500a7.500 7.500 0 1 0 9.600 0"/>',
  rollladen: '<path d="M4 4h16M5.500 4v16M18.500 4v16M5.500 8h13M5.500 12h13M5.500 16h13"/>',
  medien: '<path d="M4 9.500v5h3.500L12 18.500v-13L7.500 9.500zM15.500 9a4 4 0 0 1 0 6M18 6.500a7.500 7.500 0 0 1 0 11"/>',
  skript: '<path d="M8 6l-5 6 5 6M16 6l5 6-5 6"/>',
};
const icon = (name, g = 22) => `<svg width="${g}" height="${g}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name]}</svg>`;

const STIL = `
:host{
  --ds-bg:#151412;--ds-surface:#1f1e1b;--ds-surface-2:#2a2925;--ds-surface-3:#353430;
  --ds-line:rgba(255,248,235,.08);--ds-glass:rgba(42,41,37,.72);
  --ds-text:#f5f2eb;--ds-text-2:#bdb7ab;--ds-gold:#edc96e;--ds-gold-soft:rgba(237,201,110,.16);--ds-gold-text:#edc96e;--ds-on-gold:#1d1b16;
  --ds-ok:#7cc59a;--ds-error:#e8735f;--ds-radius-l:24px;--ds-radius-m:16px;--ds-radius-s:12px;--ds-pill:999px;
  --ds-shadow:0 8px 24px rgba(0,0,0,.35);--ds-blur:blur(18px) saturate(140%);--ds-ease:cubic-bezier(.2,.8,.2,1);
  --wand:radial-gradient(circle at 34% 18%,#4a4740,#2b2924 72%);
  --primary-text-color:var(--ds-text);--sidebar-icon-color:var(--ds-text);
  display:block;min-height:100vh;min-height:100dvh;background:var(--ds-bg);color:var(--ds-text);font-family:var(--paper-font-body1_-_font-family,Roboto,system-ui,sans-serif);-webkit-font-smoothing:antialiased;
}
:host([hell]){
  --ds-bg:#f3efe6;--ds-surface:#fffdf8;--ds-surface-2:#ece6da;--ds-surface-3:#e0d9cb;--ds-line:rgba(40,34,20,.1);--ds-glass:rgba(255,253,248,.78);
  --ds-text:#1f1d19;--ds-text-2:#5c574d;--ds-gold:#e2b54d;--ds-gold-soft:rgba(201,150,40,.16);--ds-gold-text:#8a6410;--ds-on-gold:#1f1d19;
  --ds-ok:#2f8a57;--ds-error:#c2412d;--ds-shadow:0 6px 20px rgba(60,45,15,.12);--wand:radial-gradient(circle at 34% 18%,#d9d0bf,#bfb5a1 78%);
}
*{box-sizing:border-box}
button,input{font:inherit;color:inherit}
button{cursor:pointer;-webkit-tap-highlight-color:transparent}
:focus-visible{outline:2px solid var(--ds-gold);outline-offset:2px}
.app{max-width:900px;margin:0 auto;padding:0 16px 104px}
.kopf{display:flex;align-items:center;gap:8px;min-height:60px}
.kopf h1{font-size:20px;font-weight:600;margin:0;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rund{width:44px;height:44px;flex:none;border:0;border-radius:22px;background:none;display:grid;place-items:center}
.menue:empty{display:none}
.raster{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px}
.karte{background:var(--ds-surface);border:1px solid var(--ds-line);border-radius:var(--ds-radius-l);padding:16px}
.kachel{padding:0;overflow:hidden;text-align:left;display:flex;flex-direction:column}
.kachel .wand{padding:20px 24px 12px}
.kachel .txt{padding:12px 14px 14px}
.kachel b{display:block;font-size:15px;font-weight:600;line-height:1.3;overflow-wrap:anywhere}
.neben{font-size:13px;color:var(--ds-text-2);line-height:1.45}
.wand{background:var(--wand)}
.schalterbild{display:block;width:100%;height:auto}
.buehne{border-radius:var(--ds-radius-l);padding:18px 20px 8px;display:flex;justify-content:center;position:relative}
.buehne .schalterbild{max-width:256px;overflow:visible}
@media(min-width:760px){.buehne .schalterbild{max-width:320px}}
.taste{cursor:pointer;outline:none}
.taste:focus-visible .treffer{stroke:#8a6410;stroke-width:3}
.druck{animation:druck 1.1s ease-out forwards}
@keyframes druck{0%{opacity:.85}100%{opacity:0}}
.zuletzt{text-align:center;margin:10px 0 0;min-height:20px}
.zuletzt.frisch{color:var(--ds-gold-text);font-weight:600}
.spalten{display:grid;gap:16px}
@media(min-width:760px){.spalten{grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);align-items:start}.links{position:sticky;top:12px}}
h2{font-size:18px;font-weight:600;margin:4px 0 12px}
h2.raum{margin:24px 4px 12px}main>h2.raum:first-child{margin-top:4px}
select{width:100%;min-height:48px;padding:0 40px 0 16px;font:inherit;font-size:16px;color:inherit;border-radius:var(--ds-radius-s);border:1px solid var(--ds-line);background:var(--ds-surface-2);appearance:none;-webkit-appearance:none}
option{color:var(--ds-text);background:var(--ds-surface-2)}
.liste-feld{position:relative;display:block!important;margin:0!important}.liste-feld svg{position:absolute;right:12px;top:14px;transform:rotate(90deg);pointer-events:none}
.wahl{display:flex;gap:4px;padding:4px;background:var(--ds-surface-2);border-radius:var(--ds-pill);margin-bottom:14px}
.wahl button{flex:1;min-width:0;min-height:40px;border:0;border-radius:var(--ds-pill);background:none;font-size:14px;font-weight:600;color:var(--ds-text-2);position:relative;padding:0 6px}
.wahl button[aria-pressed=true]{background:var(--ds-gold);color:var(--ds-on-gold)}
.wahl button.hat::after{content:"";position:absolute;top:6px;right:10px;width:6px;height:6px;border-radius:3px;background:var(--ds-gold)}
.wahl button.hat[aria-pressed=true]::after{background:var(--ds-on-gold)}
.zeile{display:flex;align-items:center;gap:12px;width:100%;min-height:60px;padding:8px 0;background:none;border:0;border-bottom:1px solid var(--ds-line);text-align:left}
.zeile>span:nth-child(2),.zeile .mitte{flex:1;min-width:0;overflow-wrap:anywhere;background:none;border:0;text-align:left;padding:0}
.zeile b{display:block;font-size:15px;font-weight:600}
.sym{width:40px;height:40px;flex:none;border-radius:12px;background:var(--ds-surface-2);color:var(--ds-gold-text);display:grid;place-items:center}
.knopf{min-height:48px;padding:0 20px;border-radius:var(--ds-pill);border:1px solid var(--ds-line);background:var(--ds-surface-2);font-size:15px;font-weight:600;display:inline-flex;align-items:center;justify-content:center;gap:8px}
.knopf.gold{background:var(--ds-gold);color:var(--ds-on-gold);border-color:transparent}
.knopf:disabled{opacity:.45;cursor:default}
.knoepfe{display:flex;gap:10px;margin-top:16px;flex-wrap:wrap}.knoepfe .knopf{flex:1 1 auto}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 14px}
.chip{min-height:40px;padding:0 14px;border-radius:var(--ds-pill);border:1px solid var(--ds-line);background:var(--ds-surface-2);font-size:14px;font-weight:600;color:var(--ds-text-2)}
.chip[aria-pressed=true]{background:var(--ds-gold-soft);color:var(--ds-gold-text);border-color:var(--ds-gold)}
.feld{display:block;margin:0 0 14px}.feld>span{display:flex;justify-content:space-between;font-size:14px;margin-bottom:8px;color:var(--ds-text-2)}.feld output{color:var(--ds-text);font-weight:600}
.feld input:not([type=range]),.suche{width:100%;min-height:48px;padding:0 16px;font-size:16px;border-radius:var(--ds-radius-s);border:1px solid var(--ds-line);background:var(--ds-surface-2)}
input[type=range]{width:100%;height:32px;margin:0;accent-color:var(--ds-gold)}
.hinweis{margin:14px 0 0}.warnung{color:var(--ds-error);margin:0 0 12px}
.schalten{display:flex;align-items:center;gap:12px;margin-top:14px;font-size:14px;line-height:1.4}
.schalten input{width:22px;height:22px;flex:none;accent-color:var(--ds-gold)}
.leer{color:var(--ds-text-2);font-size:15px;line-height:1.5;margin:4px 0 0}
.nav{position:fixed;left:50%;transform:translateX(-50%);bottom:12px;display:flex;gap:4px;padding:6px;border-radius:var(--ds-pill);background:var(--ds-glass);backdrop-filter:var(--ds-blur);-webkit-backdrop-filter:var(--ds-blur);border:1px solid var(--ds-line);box-shadow:var(--ds-shadow);z-index:3}
.nav button{min-width:92px;min-height:50px;border:0;border-radius:var(--ds-pill);background:none;color:var(--ds-text-2);font-size:12px;font-weight:600;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px}
.nav button[aria-current=page]{background:var(--ds-gold);color:var(--ds-on-gold)}
.decke{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:5;display:flex;align-items:flex-end;justify-content:center}
.blatt{width:100%;max-width:560px;max-height:88vh;max-height:88dvh;display:flex;flex-direction:column;background:var(--ds-surface);border-radius:var(--ds-radius-l) var(--ds-radius-l) 0 0;padding:8px 16px 16px;animation:rein .25s var(--ds-ease)}
@keyframes rein{from{transform:translateY(40px);opacity:0}to{transform:none;opacity:1}}
.blatt .kopf{flex:none}.auswahl{overflow-y:auto;flex:1 1 auto;min-height:120px;margin-top:8px;overscroll-behavior:contain}
.blatt .chips{flex:none}.blatt .feld{flex:none}.blatt .suche{flex:none}
.kasten{width:24px;height:24px;flex:none;border-radius:8px;border:2px solid var(--ds-text-2);display:grid;place-items:center;color:transparent}
[aria-checked=true] .kasten{background:var(--ds-gold);border-color:var(--ds-gold);color:var(--ds-on-gold)}
.meldung{position:fixed;left:50%;bottom:92px;transform:translateX(-50%);background:var(--ds-surface-3);border-radius:var(--ds-radius-m);padding:12px 18px;font-size:14px;box-shadow:var(--ds-shadow);z-index:9;max-width:min(90vw,480px)}
@media (prefers-reduced-motion:reduce){.blatt{animation:none}.druck{animation-duration:.01s}}
`;

// --- Panel ---------------------------------------------------------------------------------------

const Basis = globalThis.HTMLElement ?? class {};

class SchalterPanel extends Basis {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    Object.assign(this, { _tab: "schalter", _ieee: null, _taste: null, _art: "einfach", _stand: null, _blatt: null, _frisch: null });
  }

  set hass(hass) {
    const erstes = !this._hass;
    this._hass = hass;
    this.toggleAttribute("hell", hass.themes?.darkMode === false);
    if (this._menue) this._menue.hass = hass;
    if (erstes) this._starten();
  }

  set narrow(n) {
    this._narrow = n;
    if (this._menue) this._menue.narrow = n;
  }

  async _starten() {
    if (!this._geruest) {
      this._geruest = true;
      this.shadowRoot.innerHTML = `<style>${STIL}</style><div class="app"></div><nav class="nav" aria-label="Hauptnavigation"></nav><div class="ebene"></div>`;
      this._app = this.shadowRoot.querySelector(".app");
      this._ebene = this.shadowRoot.querySelector(".ebene");
      this._menue = document.createElement("ha-menu-button");
      this.shadowRoot.addEventListener("click", (e) => this._klick(e));
      this.shadowRoot.addEventListener("input", (e) => this._eingabe(e));
      this.shadowRoot.addEventListener("change", (e) => this._aenderung(e));
      this.shadowRoot.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && this._blatt) this._blattZeigen(null);
        else if ((e.key === "Enter" || e.key === " ") && e.target.matches?.("g[data-aktion]")) {
          e.preventDefault();
          this._klick(e);
        }
      });
    }
    this._menue.hass = this._hass;
    this._menue.narrow = this._narrow;
    this._zeichnen();
    try {
      const ab = await this._hass.connection.subscribeMessage((n) => this._nachricht(n), { type: "schalter/abonnieren" });
      if (this.isConnected) this._abo = ab;
      else ab();
    } catch (err) {
      this._fehler(err);
    }
    await this._laden();
  }

  disconnectedCallback() {
    this._abo?.();
    this._abo = null;
    this._hass = null; // Beim Wiederanhängen setzt Home Assistant hass neu und _starten läuft erneut.
  }

  async _laden() {
    try {
      this._stand = await this._hass.callWS({ type: "schalter/stand" });
    } catch (err) {
      this._fehler(err);
    }
    this._zeichnen();
  }

  _nachricht(n) {
    if (n.typ === "stand") {
      this._laden();
      return;
    }
    if (!this._stand) return;
    this._stand.verlauf = [n, ...this._stand.verlauf].slice(0, 60);
    const s = this._stand.schalter.find((x) => x.ieee === n.ieee);
    if (s && n.art) {
      s.letzter = n;
      if (n.ieee === this._ieee) {
        this._frisch = n;
        clearTimeout(this._frischAus);
        this._frischAus = setTimeout(() => {
          this._frisch = null;
          this._zeichnen();
        }, 2500);
      }
    }
    this._zeichnen();
  }

  _ws(typ, daten = {}) {
    return this._hass.callWS({ type: `schalter/${typ}`, ...daten }).then(() => true, (err) => {
      this._fehler(err);
      return false;
    });
  }

  _fehler(err) {
    const texte = { nicht_eingerichtet: "Schalter ist nicht eingerichtet.", unauthorized: "Dafür sind Administratorrechte nötig.", nicht_belegt: "Hier ist noch nichts hinterlegt." };
    this._melden(texte[err?.code] || err?.message || "Das hat nicht geklappt.");
  }

  _melden(text) {
    this.shadowRoot.querySelector(".meldung")?.remove();
    const m = document.createElement("div");
    m.className = "meldung";
    m.setAttribute("role", "status");
    m.textContent = text;
    this.shadowRoot.appendChild(m);
    setTimeout(() => m.remove(), 3500);
  }

  get _schalter() {
    return this._stand?.schalter.find((s) => s.ieee === this._ieee);
  }

  get _wert() {
    return this._schalter?.belegung[this._taste]?.[this._art];
  }

  // --- Zeichnen ----------------------------------------------------------------------------------

  _zeichnen() {
    if (!this._app || !this._hass) return;
    const s = this._schalter;
    const titel = s ? s.titel : { schalter: "Schalter", verlauf: "Verlauf", zeiten: "Einstellungen" }[this._tab];
    const kopf = `<header class="kopf"><span class="menue"></span>${s ? `<button class="rund" data-aktion="zurueck" aria-label="Zurück">${icon("zurueck")}</button>` : ""}<h1>${esc(titel)}</h1>${s ? `<button class="rund" data-aktion="ansicht" aria-label="Name, Raum und Bild">${icon("regler")}</button>` : ""}</header>`;
    const inhalt = !this._stand ? '<p class="leer">Wird geladen …</p>' : s ? this._detail(s) : this[`_${this._tab}Seite`]();
    this._app.innerHTML = `${kopf}<main>${inhalt}</main>`;
    if (!s) this._app.querySelector(".menue").appendChild(this._menue);
    this.shadowRoot.querySelector(".nav").innerHTML = [["schalter", "Schalter", "schalter"], ["verlauf", "Verlauf", "liste"], ["zeiten", "Einstellungen", "regler"]]
      .map(([k, name, i]) => `<button data-aktion="tab" data-tab="${k}" ${this._tab === k ? 'aria-current="page"' : ""}>${icon(i, 20)}${name}</button>`).join("");
  }

  _schalterSeite() {
    if (!this._stand.schalter.length) return '<div class="karte"><p class="leer">Zigbee2MQTT nennt noch keinen unterstützten Schalter.</p></div>';
    const weg = this._stand.schalter.filter((s) => !s.vorhanden);
    const raster = (schalter) => `<div class="raster">${schalter.map((s) => this._kachel(s)).join("")}</div>`;
    const gruppen = nachRaeumen(this._stand.schalter.filter((s) => s.vorhanden), this._stand.raeume);
    return gruppen.map((g) => `${g.name ? `<h2 class="raum">${esc(g.name)}</h2>` : ""}${raster(g.schalter)}`).join("")
      + (weg.length ? `<h2 class="raum">Nicht mehr in Zigbee2MQTT</h2>${raster(weg)}<div class="knoepfe"><button class="knopf" data-aktion="weg" data-ieee="">${icon("zu", 18)}${weg.length === 1 ? "Schalter entfernen" : `Alle ${weg.length} entfernen`}</button></div>` : "");
  }

  _kachel(s) {
    const n = anzahlBelegt(s);
    const zeile = n ? `${n} ${n === 1 ? "Belegung" : "Belegungen"}` : "Noch nicht belegt";
    const belegt = s.tasten.filter((t) => belegteArten(s, t.key).length).map((t) => t.key);
    return `<button class="karte kachel" data-aktion="oeffnen" data-ieee="${esc(s.ieee)}"><span class="wand">${schalterBild(s.bild, { tasten: s.tasten, belegt })}</span>
      <span class="txt"><b>${esc(s.titel)}</b><span class="neben">${zeile}${s.letzter ? `<br>Gedrückt ${vorZeit(s.letzter.zeit)}` : ""}</span></span></button>`;
  }

  _detail(s) {
    const f = this._frisch;
    const name = (k) => s.tasten.find((t) => t.key === k)?.name ?? k;
    const letzter = f || s.letzter;
    const zuletzt = letzter ? `${esc(name(letzter.taste))}: ${ART_NAMEN[letzter.art].toLowerCase()}, ${vorZeit(letzter.zeit)}` : "Drück den echten Schalter, dann leuchtet die Taste hier auf.";
    const bild = schalterBild(s.bild, {
      tasten: s.tasten, gewaehlt: this._taste, gedrueckt: f?.taste, waehlbar: true,
      belegt: s.tasten.filter((t) => belegteArten(s, t.key).length).map((t) => t.key),
    });
    const raum = this._stand.raeume.find((r) => r.id === s.raum)?.name;
    const weg = s.vorhanden ? "" : `<section class="karte" style="margin-bottom:16px"><p style="margin:0">Zigbee2MQTT kennt diesen Schalter nicht mehr.</p><div class="knoepfe"><button class="knopf" data-aktion="weg" data-ieee="${esc(s.ieee)}">${icon("zu", 18)}Schalter entfernen</button></div></section>`;
    return `${raum ? `<p class="neben" style="margin:-8px 4px 12px">${esc(raum)}</p>` : ""}${weg}<div class="spalten"><div class="links"><div class="buehne wand">${bild}</div><p class="neben zuletzt ${f ? "frisch" : ""}" aria-live="polite">${zuletzt}</p></div>${this._editor(s, name(this._taste))}</div>`;
  }

  _editor(s, name) {
    const belegt = s.belegung[this._taste] || {};
    const wahl = s.arten.map((a) => `<button data-aktion="art" data-art="${a}" class="${belegt[a] ? "hat" : ""}" aria-pressed="${a === this._art}">${ART_NAMEN[a]}</button>`).join("");
    const fehler = s.fehler.find((f) => f.taste === this._taste && f.art === this._art);
    const test = `<button class="knopf" data-aktion="testen">${icon("start", 18)}Ausprobieren</button>`;
    const w = this._wert;
    const dimmt = this._art === "halten" && (w ? !!w.dimmen : this._modus !== "aktion");
    let inhalt = "";
    if (this._art === "halten") {
      inhalt += `<div class="chips"><button class="chip" data-aktion="modus" data-modus="dimmen" aria-pressed="${dimmt}">Dimmen</button><button class="chip" data-aktion="modus" data-modus="aktion" aria-pressed="${!dimmt}">Aktion auslösen</button></div>`;
    }
    if (dimmt) inhalt += this._dimmen(s, w?.dimmen, test);
    else {
      const aktionen = liste(w?.aktionen);
      inhalt += aktionen.map((a, i) => {
        const t = aktionText(a, this._hass.states, this._stand);
        return `<div class="zeile"><span class="sym">${icon(t.icon)}</span><button class="mitte" data-aktion="bearbeiten" data-i="${i}"><b>${esc(t.titel)}</b><span class="neben">${esc(t.unter)}</span></button><button class="rund" data-aktion="loeschen" data-i="${i}" aria-label="Entfernen">${icon("zu", 20)}</button></div>`;
      }).join("") || '<p class="leer">Noch keine Aktion hinterlegt.</p>';
      inhalt += `<div class="knoepfe"><button class="knopf gold" data-aktion="neu">${icon("plus", 18)}Aktion hinzufügen</button>${aktionen.length ? test : ""}</div>`;
    }
    return `<section class="karte"><h2>${esc(name)}</h2><div class="wahl" role="group" aria-label="Klickart">${wahl}</div>${fehler ? `<p class="warnung">Home Assistant versteht diese Aktion nicht: ${esc(fehler.text)}</p>` : ""}${inhalt}${this._hinweis(s, belegt)}</section>`;
  }

  _hinweis(s, belegt) {
    if (!s.wartet) return "";
    const zeit = (this._stand.zeiten.doppelklick_ms / 1000).toLocaleString("de-DE");
    if (this._art === "einfach" && (belegt.zweifach || belegt.doppelklick)) return `<p class="neben hinweis">Reagiert nach ${zeit} s, weil diese Taste auch auf „Zweifach“ wartet.</p>`;
    if (this._art !== "zweifach" || belegt.zweifach) return "";
    return `<label class="schalten"><input type="checkbox" data-feld="doppelklick" ${belegt.doppelklick ? "checked" : ""}><span>Doppelklick auch ohne Aktion erkennen, für eigene Automationen. „Einfach“ reagiert dann ${zeit} s später.</span></label>`;
  }

  _dimmen(s, d, test) {
    const richtung = d?.richtung || this._neueRichtung || dimmRichtung(s, this._taste);
    const schritt = d?.schritt || this._neuerSchritt || 6;
    const chips = (feld, werte, aktuell) => `<div class="chips">${werte.map(([k, n]) => `<button class="chip" data-aktion="${feld}" data-wert="${k}" aria-pressed="${k === aktuell}">${n}</button>`).join("")}</div>`;
    const lampen = zielNamen(zielLesen(d, "dimmen"), this._hass.states, this._stand);
    return `<button class="zeile" data-aktion="lampen"><span class="sym">${icon("licht")}</span><span><b>${lampen.length ? esc(lampen.join(", ")) : "Lampen oder Räume auswählen"}</b><span class="neben">Dimmt, solange du die Taste hältst</span></span>${icon("weiter", 20)}</button>
      <p class="neben" style="margin:16px 0 8px">Richtung</p>${chips("richtung", [["heller", "Heller"], ["dunkler", "Dunkler"], ["wechselnd", "Im Wechsel"]], richtung)}
      <p class="neben" style="margin:0 0 8px">Tempo</p>${chips("schritt", [[3, "Langsam"], [6, "Normal"], [12, "Schnell"]], schritt)}
      ${d ? `<div class="knoepfe">${test}<button class="knopf" data-aktion="entfernen">Entfernen</button></div>` : ""}`;
  }

  _verlaufSeite() {
    const v = this._stand.verlauf;
    if (!v.length) return '<div class="karte"><p class="leer">Seit dem letzten Start wurde noch keine Taste gedrückt.</p></div>';
    return `<div class="karte">${v.map((e) => {
      const s = this._stand.schalter.find((x) => x.ieee === e.ieee);
      const taste = s?.tasten.find((t) => t.key === e.taste)?.name;
      const was = e.art ? `${taste}: ${ART_NAMEN[e.art].toLowerCase()}` : `Unbekannte Meldung „${e.unbekannt}“`;
      const tut = e.art && belegungText(s?.belegung[e.taste]?.[e.art], this._hass.states, this._stand);
      return `<div class="zeile"><span class="sym">${icon("schalter")}</span><span><b>${esc(s?.titel || e.ieee)}</b><span class="neben">${esc(was)}${tut ? `<br>${esc(tut)}` : ""}</span></span><span class="neben">${vorZeit(e.zeit)}</span></div>`;
    }).join("")}</div>`;
  }

  _zeitenSeite() {
    const { zeiten, grenzen } = this._stand;
    const regler = (k, name, text) => `<label class="feld"><span>${name}<output>${(zeiten[k] / 1000).toLocaleString("de-DE")} s</output></span><input type="range" data-feld="${k}" min="${grenzen[k][0]}" max="${grenzen[k][1]}" step="50" value="${zeiten[k]}"><p class="neben" style="margin:4px 0 0">${text}</p></label>`;
    return `<div class="karte">${regler("doppelklick_ms", "Pause beim Doppelklick", "So lange wartet eine Taste auf den zweiten Klick. Kürzer reagiert schneller, länger verzeiht langsame Doppelklicks.")}
      ${regler("halten_ms", "Halten beginnt nach", "Gilt für Gira und Lightbee. Die anderen Schalter entscheiden das selbst.")}</div>`;
  }

  // --- Blatt von unten: Aktion, Lampen, Ansicht ---------------------------------------------------

  _blattZeigen(b) {
    this._blatt = b;
    if (!b) {
      this._ebene.innerHTML = "";
      return;
    }
    const kopf = (titel) => `<div class="kopf"><h1>${titel}</h1><button class="rund" data-aktion="schliessen" aria-label="Schließen">${icon("zu")}</button></div>`;
    let inhalt;
    if (b.art === "ansicht") {
      const s = this._schalter;
      const raeume = [["", "Ohne Raum"], ...this._stand.raeume.map((x) => [x.id, x.name])];
      inhalt = `${kopf("Name, Raum und Bild")}<label class="feld"><span>Name</span><input data-feld="titel" value="${esc(b.titel)}" maxlength="60"></label>
        <label class="feld"><span>Raum</span><span class="liste-feld"><select data-feld="raum">${raeume.map(([id, n]) => `<option value="${esc(id)}" ${id === (b.raum || "") ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>${icon("weiter", 20)}</span></label>
        <p class="neben" style="margin:-6px 0 14px">Die Räume sind die Bereiche von Home Assistant. Eine Änderung gilt auch dort.</p>
        ${s.bilder.length > 1 ? `<div class="chips">${s.bilder.map((x) => `<button class="chip" style="border-radius:var(--ds-radius-m);padding:4px 14px 10px" data-aktion="bild" data-bild="${x}" aria-pressed="${x === b.bild}"><span style="display:block;width:92px;padding:10px 0 4px">${schalterBild(x)}</span>${BILD_NAMEN[x]}</button>`).join("")}</div>` : ""}
        <p class="neben" style="margin:0 0 14px">${esc(s.modell)}<br>Zigbee2MQTT: ${esc(s.z2m_name)}</p><button class="knopf gold" data-aktion="ansicht-sichern">Speichern</button>`;
    } else if (b.art === "weg") {
      inhalt = `${kopf("Schalter entfernen?")}<p style="margin:0 0 14px">${esc(entfernenText(b.schalter))}</p>
        <div class="knoepfe"><button class="knopf" data-aktion="schliessen">Abbrechen</button><button class="knopf gold" data-aktion="weg-ja">Entfernen</button></div>`;
    } else {
      const lampen = b.art === "lampen";
      const typ = AKTIONEN[b.typ];
      const chips = lampen ? "" : `<div class="chips">${Object.entries(AKTIONEN).map(([k, d]) => `<button class="chip" data-aktion="typ" data-typ="${k}" aria-pressed="${k === b.typ}">${d.name}</button>`).join("")}</div>`;
      const befehle = !lampen && Object.keys(typ.befehle).length > 1 ? `<div class="wahl" style="flex:none;overflow-x:auto">${Object.entries(typ.befehle).map(([k, [n]]) => `<button data-aktion="befehl" data-befehl="${k}" aria-pressed="${k === b.befehl}" style="flex:1 0 auto;padding:0 12px">${n}</button>`).join("")}</div>` : "";
      const hell = b.typ === "licht" && b.befehl === "an" && !lampen
        ? `<label class="feld"><span>Helligkeit<output>${b.helligkeit ? `${b.helligkeit} %` : "wie zuletzt"}</output></span><input type="range" data-feld="helligkeit" min="0" max="100" step="5" value="${b.helligkeit || 0}"></label>` : "";
      inhalt = `${kopf(lampen ? "Was soll dimmen?" : b.i == null ? "Aktion hinzufügen" : "Aktion ändern")}${chips}${befehle}${hell}
${this._zielWahl(b)}
        <input class="suche" data-feld="suche" placeholder="Suchen" aria-label="Suchen" value="${esc(b.suche)}"><div class="auswahl"></div>
        <button class="knopf gold" style="margin-top:12px;flex:none" data-aktion="sichern">Speichern</button>`;
    }
    this._ebene.innerHTML = `<div class="decke" data-aktion="decke"><div class="blatt" role="dialog" aria-modal="true">${inhalt}</div></div>`;
    if (b.art === "aktion" || b.art === "lampen") this._auswahl();
  }

  /** Umschalter Einzeln/Räume/Etagen, nur wo es für die Aktion passende gibt. */
  _zielWahl(b) {
    const { domains, orte } = b.art === "lampen" ? AKTIONEN.licht : AKTIONEN[b.typ];
    const da = ZIEL_LISTE.filter((k) => k === "entitaeten" || (orte && orteSuchen(this._stand[k], domains, "", b[k]).length));
    if (da.length < 2) return "";
    return `<div class="wahl ziele" style="flex:none" role="group" aria-label="Ziel">${da.map((k) => `<button data-aktion="ziel" data-ziel="${k}" class="${b[k].length ? "hat" : ""}" aria-pressed="${k === b.ziel}">${ZIELE[k].name}</button>`).join("")}</div>`;
  }

  _auswahl() {
    const b = this._blatt;
    const domains = b.art === "lampen" ? ["light"] : AKTIONEN[b.typ].domains;
    const zeile = (id, name, unter) => `<button class="zeile" role="checkbox" aria-checked="${b[b.ziel].includes(id)}" data-aktion="entitaet" data-id="${esc(id)}"><span class="kasten">${icon("haken", 18)}</span><span><b>${esc(name)}</b><span class="neben">${esc(unter)}</span></span></button>`;
    this._ebene.querySelector("[data-aktion=sichern]").disabled = zielLeer(b);
    if (b.ziel !== "entitaeten") {
      const [eins, viele] = { light: ["Lampe", "Lampen"], cover: ["Rollladen", "Rollläden"], media_player: ["Gerät", "Geräte"] }[domains[0]];
      const orte = orteSuchen(this._stand[b.ziel], domains, b.suche, b[b.ziel]);
      this._ebene.querySelector(".auswahl").innerHTML = orte.map((o) => zeile(o.id, o.name, `${o.anzahl} ${o.anzahl === 1 ? eins : viele}`)).join("") || '<p class="leer">Nichts gefunden.</p>';
      return;
    }
    const treffer = entitaetenSuchen(this._hass.states, domains, b.suche);
    // Ausgewählte zuerst, solange nicht gesucht wird
    if (!b.suche) treffer.sort((x, y) => b.zuerst.includes(y.id) - b.zuerst.includes(x.id));
    this._ebene.querySelector(".auswahl").innerHTML = treffer.map((e) => zeile(e.id, e.name, e.id)).join("") || '<p class="leer">Nichts gefunden.</p>';
  }

  /** Beim Öffnen: die Liste zeigen, in der schon etwas gewählt ist. */
  _zielStart(f) {
    return { ...f, suche: "", zuerst: [...f.entitaeten], ziel: ZIEL_LISTE.find((k) => f[k].length) || "entitaeten" };
  }

  _aktionsblatt(aktion, i) {
    const f = aktion ? aktionLesen(aktion) : { typ: "licht", befehl: "um", ...zielLesen(), helligkeit: null };
    if (!f) {
      this._melden("Diese Aktion lässt sich hier nur entfernen.");
      return;
    }
    this._blattZeigen({ art: "aktion", i, ...this._zielStart(f) });
  }

  // --- Bedienung ----------------------------------------------------------------------------------

  async _belegen(wert) {
    const ok = await this._ws("belegen", { ieee: this._ieee, taste: this._taste, art: this._art, wert });
    if (ok) await this._laden();
    return ok;
  }

  _dimmenAendern(neu) {
    const d = this._wert?.dimmen;
    if (d) this._belegen({ dimmen: { ...d, ...neu } });
    else {
      if (neu.richtung) this._neueRichtung = neu.richtung;
      if (neu.schritt) this._neuerSchritt = neu.schritt;
      this._zeichnen();
    }
  }

  _waehlen(neu) {
    Object.assign(this, { _modus: null, _neueRichtung: null, _neuerSchritt: null, ...neu });
    this._zeichnen();
  }

  _klick(e) {
    const el = e.target.closest?.("[data-aktion]");
    if (!el) return;
    const d = el.dataset;
    const b = this._blatt;
    const aktionen = liste(this._wert?.aktionen);
    switch (d.aktion) {
      case "tab": this._waehlen({ _tab: d.tab, _ieee: null }); scrollTo(0, 0); break;
      case "oeffnen": {
        const s = this._stand.schalter.find((x) => x.ieee === d.ieee);
        this._waehlen({ _ieee: s.ieee, _taste: s.tasten[0].key, _art: "einfach", _frisch: null });
        scrollTo(0, 0);
        break;
      }
      case "zurueck": this._waehlen({ _ieee: null }); break;
      case "taste": this._waehlen({ _taste: d.taste }); break;
      case "art": this._waehlen({ _art: d.art }); break;
      case "modus":
        if (this._wert && !!this._wert.dimmen !== (d.modus === "dimmen")) this._melden("Entferne zuerst die jetzige Belegung.");
        else {
          this._modus = d.modus;
          this._zeichnen();
        }
        break;
      case "neu": this._aktionsblatt(null, null); break;
      case "bearbeiten": this._aktionsblatt(aktionen[+d.i], +d.i); break;
      case "loeschen": {
        const rest = aktionen.filter((_, i) => i !== +d.i);
        this._modus = "aktion";
        this._belegen(rest.length ? { aktionen: rest } : null);
        break;
      }
      case "entfernen": this._belegen(null); break;
      case "testen": this._ws("testen", { ieee: this._ieee, taste: this._taste, art: this._art }).then((ok) => ok && this._melden("Ausgeführt.")); break;
      case "richtung": this._dimmenAendern({ richtung: d.wert }); break;
      case "schritt": this._dimmenAendern({ schritt: +d.wert }); break;
      case "lampen": this._blattZeigen({ art: "lampen", ...this._zielStart(zielLesen(this._wert?.dimmen, "dimmen")) }); break;
      case "ziel": this._blattZeigen({ ...b, ziel: d.ziel, suche: "" }); break;
      case "ansicht": this._blattZeigen({ art: "ansicht", titel: this._schalter.titel, bild: this._schalter.bild, raum: this._schalter.raum }); break;
      case "weg": this._blattZeigen({ art: "weg", schalter: this._stand.schalter.filter((s) => !s.vorhanden && (!d.ieee || s.ieee === d.ieee)) }); break;
      case "weg-ja":
        this._ws("entfernen", { ieees: b.schalter.map((s) => s.ieee) }).then((ok) => {
          if (!ok) return;
          this._blattZeigen(null);
          this._waehlen({ _ieee: null });
          this._melden(b.schalter.length === 1 ? "Schalter entfernt." : `${b.schalter.length} Schalter entfernt.`);
        });
        break;
      case "bild": this._blattZeigen({ ...b, bild: d.bild }); break;
      case "ansicht-sichern":
        this._ws("ansicht", { ieee: this._ieee, titel: b.titel, bild: b.bild, raum: b.raum || null }).then((ok) => ok && this._blattZeigen(null));
        break;
      case "typ": this._blattZeigen({ ...b, typ: d.typ, befehl: Object.keys(AKTIONEN[d.typ].befehle)[0], helligkeit: null, ...this._zielStart(zielLesen()) }); break;
      case "befehl": this._blattZeigen({ ...b, befehl: d.befehl }); break;
      case "entitaet":
        b[b.ziel] = b[b.ziel].includes(d.id) ? b[b.ziel].filter((x) => x !== d.id) : [...b[b.ziel], d.id];
        el.setAttribute("aria-checked", b[b.ziel].includes(d.id));
        this._ebene.querySelector("[data-aktion=sichern]").disabled = zielLeer(b);
        this._ebene.querySelector(`[data-ziel=${b.ziel}]`)?.classList.toggle("hat", b[b.ziel].length > 0);
        break;
      case "sichern": this._sichern(b, aktionen); break;
      case "schliessen": this._blattZeigen(null); break;
      case "decke": if (e.target === el) this._blattZeigen(null); break;
    }
  }

  async _sichern(b, aktionen) {
    let wert;
    if (b.art === "lampen") {
      const { richtung = this._neueRichtung || dimmRichtung(this._schalter, this._taste), schritt = this._neuerSchritt || 6 } = this._wert?.dimmen || {};
      wert = { dimmen: { ...zielSchreiben(b, "dimmen"), richtung, schritt } };
    } else {
      const aktion = aktionBauen(b);
      wert = { aktionen: b.i == null ? [...aktionen, aktion] : aktionen.map((a, i) => (i === b.i ? aktion : a)) };
    }
    if (await this._belegen(wert)) this._blattZeigen(null);
  }

  _eingabe(e) {
    const feld = e.target.dataset?.feld;
    const b = this._blatt;
    if (feld === "suche") {
      b.suche = e.target.value;
      this._auswahl();
    } else if (feld === "titel") b.titel = e.target.value;
    else if (feld === "helligkeit") {
      b.helligkeit = +e.target.value || null;
      e.target.closest(".feld").querySelector("output").textContent = b.helligkeit ? `${b.helligkeit} %` : "wie zuletzt";
    } else if (feld?.endsWith("_ms")) e.target.closest(".feld").querySelector("output").textContent = `${(e.target.value / 1000).toLocaleString("de-DE")} s`;
  }

  _aenderung(e) {
    const feld = e.target.dataset?.feld;
    if (feld === "raum") this._blatt.raum = e.target.value || null;
    else if (feld === "doppelklick") this._ws("doppelklick", { ieee: this._ieee, taste: this._taste, an: e.target.checked });
    else if (feld?.endsWith("_ms")) this._ws("zeiten", { ...this._stand.zeiten, [feld]: +e.target.value });
  }
}

if (globalThis.customElements && !customElements.get("schalter-panel")) customElements.define("schalter-panel", SchalterPanel);
