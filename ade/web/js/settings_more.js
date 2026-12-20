// The settings panel's «More» (a part of `js/panel_settings`): one row in a box of its own that says, dim, what it
// holds, and opens a second box under it: Corners (`square` `round`), «Coloured labels» (`off` `on`), «Key menu»
// (`shown` `hidden`), «Updates» (`on` `off`, drawn only in the app's own window, `shell_bridge.has()`), the edge peek
// (`on` `off`), each drawn as Corners is; the keys switch («Remote typing») with the time it ends and its note; and the
// line `+ import a palette…` with the import's part under it (`js/settings_import`). Closed at every opening of the
// panel; a second press closes it. It builds its rows once per opening and draws them from the values the panel hands
// in; every change goes out through the panel's `send`. It decides nothing and imports nothing from the panel.
import { span } from "./look.js";                                    // the look's small builders
import { buildImports, drawImports } from "./settings_import.js";    // the import's part (it imports nothing from here)
import { box as group, button, div, field, fold, foldEnd, row, said } from "./settings_builders.js";  // the builders
import { has as hostWindow } from "./shell_bridge.js";               // the app's own window, or a browser

const NAMES = "corners · labels · key menu · edge peek · remote typing · import a palette";  // what it holds, dim
let parts = null;                                                    // this opening's elements
let send = null;                                                     // the panel's one way out
let open = false;                                                    // the second box shown
let importOpen = false;                                              // the import's part shown

/**
 * The row «More» in its box, and the second box it opens, built once per opening of the panel (both closed).
 * @param {function(string, object): void} sendTo the panel's `send` (a refusal said on its line)
 * @param {function(): void} redraw the panel's draw, after a press on «More» or on the import's line
 * @param {function(): void} onImported called after an import (the palettes are read again)
 * @returns {HTMLElement[]} the box of the row, then the second box, in order
 */
export function build(sendTo, redraw, onImported) {
  send = sendTo;                                                     // every change goes out through it
  open = importOpen = false;                                         // closed at every opening
  const toggle = div("settings-import");                             // `+ import a palette…`
  toggle.textContent = "+ import a palette…";                        // as worded
  toggle.addEventListener("click", () => { importOpen = !importOpen; redraw(); });  // opens or closes
  parts = { row: fold("More", () => { open = !open; redraw(); }), corners: row("Corners"),  // a press opens it
    colours: row("Coloured labels"), keyMenu: row("Key menu"), updates: hostWindow() ? row("Updates") : null,
    peek: row("Edge peek"), keys: row("Remote typing"), keysNote: div("settings-note settings-keys-note"),
    imports: buildImports({ div, field, button, said }, onImported) };  // the import's part
  parts.box = group("more", parts.corners.box, parts.colours.box, parts.keyMenu.box,  // the rows set once
    ...(parts.updates ? [parts.updates.box] : []), parts.peek.box, parts.keys.box, parts.keysNote, toggle,
    parts.imports.box);                                              // the import last
  return [group("more-row", parts.row.box), parts.box];              // placed by the panel
}

/**
 * Draw «More» and what it holds from what is known now.
 * @param {object} values `state.settings.values`
 * @param {object} driving `state.driving`
 * @param {object} [profiles] the `profiles` answer, once it came
 */
export function draw(values, driving, profiles) {
  foldEnd(parts.row, open, ...(open ? [] : [span("dim settings-more-names", NAMES)]));  // closed: what it holds
  parts.box.hidden = !open;                                          // the second box, built and hidden
  parts.corners.end.replaceChildren(...["square", "round"].map((name) =>  // the two corners
    button(`settings-btn${values.corners === name ? " chosen" : ""}`, name, () => send("corners", { value: name }))));
  parts.colours.end.replaceChildren(...[["quiet", "off"], ["coloured", "on"]].map(([value, word]) =>  // as Corners
    button(`settings-btn${values.colours === value ? " chosen" : ""}`, word, () => send("colours", { value }))));
  drawKeys(driving, values.keys_minutes);                            // the switch
  parts.peek.end.replaceChildren(...["on", "off"].map((value) =>     // the edge peek's two values, as Corners
    button(`settings-btn${values.edge_peek === value ? " chosen" : ""}`, value, () => send("edge-peek", { value }))));
  parts.keyMenu.end.replaceChildren(...["shown", "hidden"].map((value) =>  // the key menu's two values, as Edge peek
    button(`settings-btn${values.key_menu === value ? " chosen" : ""}`, value,
      () => send("setting", { name: "key_menu", value }))));        // the person's setting, pushed back
  if (parts.updates) parts.updates.end.replaceChildren(...["on", "off"].map((value) =>  // the check's two values
    button(`settings-btn${values.updates === value ? " chosen" : ""}`, value,
      () => send("setting", { name: "updates", value }))));         // the person's setting, pushed back
  drawImports(parts.imports, importOpen, profiles);                  // the import's part
}

/**
 * The keys switch's row: off, or on until hh:mm, and the button that turns it the other way; under it, what it does
 * and how long it lasts (the setting `keys_minutes`).
 * @param {object} driving `state.driving`
 * @param {number} minutes `state.settings.values.keys_minutes`
 */
function drawKeys(driving, minutes) {
  const until = driving.keys_on && driving.keys_until ? ` until ${clock(driving.keys_until)}` : "";  // its end
  parts.keys.end.replaceChildren(span("settings-state", driving.keys_on ? `on${until}` : "off"),
    button("settings-btn", driving.keys_on ? "switch off" : "switch on",
      () => send("keys-switch", { on: !driving.keys_on })));         // a person's command
  parts.keysNote.textContent = "lets another Claude session type into the selected one · switches itself off "
    + `after ${minutes} min`;                                        // the person's words
}

/**
 * Wall-clock seconds as the person's `hh:mm`.
 * @param {number} seconds since the epoch
 * @returns {string} e.g. `14:05`
 */
function clock(seconds) {
  const d = new Date(seconds * 1000);                                // the person's time zone
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;  // hh:mm
}
