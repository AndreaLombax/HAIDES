// The settings panel, in three groups named after what they change and one «More»: Look (`Theme` and `Font`, one row
// each that opens its list in place; `Text size`, `Zoom`: `js/settings_look`), Alerts (notifications with the
// browser's permission, Sound: `js/settings_alerts`), Start (`Open on`: three buttons, «start screen» first, the
// person's setting `start`, built here), then «More» in a box of its own, closed at every opening, that opens a second
// box with the rows set once (Corners … the keys switch, the import: `js/settings_more`); then the refusal's line,
// the rule and the foot (the account is the top bar's, `js/account_menu`). Every row has one shape: its word
// at the left, its value or its buttons at the right; each value chosen drawn by the panels' one rule (panel.css).
// Each choice sends its command at once.
// It takes the centre pane like the new-session panel (which panel is open is local to the page). What it
// draws comes from the backend: the palettes (`themes`), the families (`fonts`), the terminal's profiles
// (`profiles`), and `state.settings` / `state.driving` as pushed; a refusal is said on its line, never hidden, and
// a settings file the start could not use is said at the top while it lasts (`state.settings.problems`).
// Its small builders are `js/settings_builders`; each group module builds and draws its rows, handed `send`, the
// values and the reads; this module keeps the panel's life, `send`, the keys, and assembles them.
import { sendCommand } from "./api.js";                              // the one way out
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import * as alerts from "./settings_alerts.js";                      // notifications, Sound
import * as lookGroup from "./settings_look.js";                     // Theme, Font, Text size, Zoom
import * as more from "./settings_more.js";                          // «More» and the rows set once
import { box as group, button, div, head, row, said } from "./settings_builders.js";  // its small builders
import { span } from "./look.js";                                    // the look's small builders

let region = null;                                                   // `#panel`, while this panel is open
let parts = null;                                                    // the panel's elements
let last = null;                                                     // the last pushed state
let reads = {};                                                      // the answers of `themes`, `fonts`, `profiles`
const START = [["start_screen", "start screen"], ["as_left", "as I left it"],  // `Open on`: values, words, in order
  ["session_alone", "session alone"]];
let kindAtOpen = null;                                               // the palette's kind when the panel opened

document.addEventListener("ade:panel-shown", (event) => {            // another panel took the centre
  if (region && event.detail !== null && event.detail !== "settings") region = parts = null;  // this one is gone
});

/**
 * Show the panel over the centre pane (which panel is open is local to the page).
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  region = el;                                                       // the panel's place
  reads = {};                                                        // asked again at each opening
  kindAtOpen = last ? last.settings.kind : null;                     // to say when a change of kind needs restarts
  parts = build();                                                   // its elements
  region.replaceChildren(parts.box);                                 // drawn
  region.hidden = false;                                             // shown
  showTitle("settings", "Settings");                                 // it takes the centre and names it
  parts.box.focus();                                                 // Esc closes it
  for (const name of ["themes", "fonts", "profiles"]) ask(name);     // the three reads
  draw();                                                            // what is known now
}

/**
 * Hide the panel and give the centre pane back. Its own Esc and buttons give the focus to the terminal; an action
 * that leaves for something else (`js/panels`) closes it without moving the focus.
 * @param {boolean} [focus] give the focus to the terminal (left out: yes)
 * @returns {boolean} whether it was open
 */
export function close(focus = true) {
  if (!region) return false;                                         // not open
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  region = parts = null;                                             // closed
  if (focus) document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // back to the session
  return true;                                                       // it was open
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  last = state;                                                      // the settings and who is driving
  if (region) draw();                                                // only while open
}

/**
 * Send one read and draw its answer when it comes.
 * @param {string} name `themes`, `fonts` or `profiles`
 */
function ask(name) {
  const asked = name === "themes" ? sendCommand("themes") : name === "fonts" ? sendCommand("fonts")  // literal names
    : sendCommand("profiles");                                       // (the guard reads each)
  asked.then((answer) => { reads[name] = answer; if (parts) draw(); });  // kept, then drawn
}

/**
 * The panel's elements, built once per opening: the blocks of the column, in their drawn order.
 * @returns {object} the elements by name
 */
function build() {
  const box = div("panel-settings");                                 // one centred column
  const problems = div("settings-problems");                         // a file the start could not use
  box.tabIndex = -1;                                                 // takes the keys (Esc)
  box.addEventListener("keydown", onKey);                            // Esc closes
  const openOn = row("Open on");                                     // the person's setting `start`
  const refusal = div("problem settings-said");                      // a refusal, as written
  const foot = div("settings-foot");                                 // `esc close` … the dim line
  foot.append(button("act cancel", "esc close", () => close()), span("spacer"),
    span("dim", "applies at once · kept for the next start"));       // the panel's words
  box.append(problems, head("Look"), group("look", ...lookGroup.build(send, () => last.settings.values, draw,
    kindAtOpen)), head("Alerts"), group("alerts", ...alerts.build(send, draw)),  // the groups, in order
    head("Start"), group("start", openOn.box), ...more.build(send, draw, () => ask("themes")),  // «More», closed
    refusal, div("rule rule-last"), foot);                           // the refusal's line; the foot
  return { box, problems, openOn, said: refusal };                   // by name
}

/**
 * Draw what is known now: the pushed settings and the answers of the reads.
 */
function draw() {
  if (!parts || !last) return;                                       // closed, or nothing pushed yet
  const values = last.settings.values;                               // as the backend checked them
  parts.problems.replaceChildren(...last.settings.problems.map((p) => said("", p.message)));  // while they last
  lookGroup.draw(values, reads, last.settings.kind);                 // Theme, Font, Text size, Zoom
  alerts.draw(values);                                               // notifications, Sound
  parts.openOn.end.replaceChildren(...START.map(([value, word]) =>   // `Open on`, drawn as Corners is
    button(`settings-btn${values.start === value ? " chosen" : ""}`, word,
      () => send("setting", { name: "start", value }))));            // the person's setting, pushed back
  more.draw(values, last.driving, reads.profiles);                   // «More» and what it holds
}

/**
 * Send one change; a refusal is said on the panel's line, an acceptance clears it (the push draws the rest).
 * @param {string} name `palette`, `font`, `size`, `zoom-in`, `zoom-out`, `corners`, `colours`, `edge-peek`, `setting` or
 *   `keys-switch`
 * @param {object} args its arguments
 */
function send(name, args) {
  const sent = name === "palette" ? sendCommand("palette", args) : name === "font" ? sendCommand("font", args)
    : name === "size" ? sendCommand("size", args) : name === "zoom-in" ? sendCommand("zoom-in", args)
      : name === "zoom-out" ? sendCommand("zoom-out", args) : name === "corners" ? sendCommand("corners", args)
        : name === "colours" ? sendCommand("colours", args)          // «Coloured labels»
        : name === "edge-peek" ? sendCommand("edge-peek", args)      // the edge peek
        : name === "setting" ? sendCommand("setting", args)          // the person's settings
          : sendCommand("keys-switch", args);                        // literal names: the guard reads each
  sent.then((answer) => { if (parts) parts.said.textContent = answer.ok ? "" : refused(name, answer.error); });  // once
}

/**
 * The panel's keys: Esc closes it; Enter in a field is that field's own.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  event.stopPropagation();                                           // the key map is not asked
  if (event.key === "Escape") { event.preventDefault(); close(); }   // `esc close`
}

/**
 * Say which panel takes the centre: the line over the session hides its tabs and shows the title at their place.
 * @param {string|null} name the panel, or null when it closes
 * @param {string} title the words over the panel
 */
function showTitle(name, title) {
  const pane = document.getElementById("pane");                      // the centre
  pane.classList.toggle("panel-open", name !== null);                // it takes the centre (centre.css)
  if (name) pane.dataset.panel = name; else delete pane.dataset.panel;  // read by `js/topline`
  document.getElementById("pane-title").textContent = title;         // over the panel, in the tab row
  document.dispatchEvent(new CustomEvent("ade:panel-shown", { detail: name }));  // the top line redraws
}
