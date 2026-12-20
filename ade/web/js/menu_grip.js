// The key menu's way back while the person's setting `key_menu` hides it: one small dim grip centred at the window's
// bottom edge, in the margin the menu left, out of the flow (the centre keeps its height; `centre.css`). The pointer
// over it shows the menu as the lower edge's peek, at once and whatever «Edge peek» says (`peek.peekMenu`), with the
// edge's own rules otherwise: a mouse only, and nothing while a button is held (a selection or a drag crossing it); a
// press on it shows the menu for good, as the menu's own arrow does (`setting key_menu shown`), and moves no focus.
// It is drawn only while `js/layout` says so: the setting hides the menu, the window is not the session alone (there
// the fold brings the manager back) and no panel is open (the panel's Esc brings the window back). No key and no
// setting of its own.
import { sendCommand } from "./api.js";                              // the one command: the setting
import { refused, say } from "./keymenu.js";                         // a refusal, said with its name once
import * as peek from "./peek.js";                                   // the lower edge's peek, opened at once

const WORDS = "Show the key menu";                                   // its title and accessible name
let grip = null;                                                     // the grip, built once

/**
 * Build the grip once, hidden, in `#app`.
 * @param {HTMLElement} root the `#app` element
 */
export function mount(root) {
  grip = document.createElement("div");                              // a box for the pointer, the grip drawn in it
  grip.className = "menu-grip";                                      // centre.css
  grip.setAttribute("role", "button");                               // read as a button
  grip.setAttribute("aria-label", WORDS);                            // its name
  grip.title = WORDS;                                                // its hint
  grip.hidden = true;                                                // until the setting hides the menu
  grip.addEventListener("pointerenter", (event) => {                 // the pointer came over it
    if (event.pointerType === "mouse" && !event.buttons) peek.peekMenu();  // the menu seen at once; a pen, a finger,
  });                                                                // a held button: nothing, as at the edge
  grip.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  grip.addEventListener("click", () => sendCommand("setting", { name: "key_menu", value: "shown" })  // for good
    .then((answer) => { if (!answer.ok) say(refused("setting", answer.error)); }));  // a refusal, in words
  root.append(grip);                                                 // out of the flow (fixed)
}

/**
 * Show or hide the grip, as `js/layout` decides at each draw.
 * @param {boolean} shown the setting hides the menu, the window is not the session alone and no panel is open
 */
export function draw(shown) {
  if (grip && grip.hidden === shown) grip.hidden = !shown;           // only when it changed
}
