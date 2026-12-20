// The pane's card in `#session-tab`: where the pane shows no terminal, `state.terminal.card`
// says why, centred in the tab: its title in the strong weight, its lines dim under it. While there is one the Session
// tab carries the class `carded`, which takes the widget off the screen (`centre.css`): nothing of another session
// can stay in sight, and the widget takes no focus. A click on a card that `opens` is the explicit open of the selected
// session (`select … open`); whether it opens is the backend's, never read from the words. The card's text can be
// selected (a click that ends a selection opens nothing). The words the page says by itself when its terminal socket
// closed stay above it (`js/terminal`'s note, placed before the card). The card carries its kind (`data-kind`): the
// sheet draws the spinner of `attaching`, `bringing` and `waking`, which stays over an open pty until its first bytes.
// The card of nothing selected is the start card (`js/card_empty`): the mark, the name and the actions that start
// something, with no title or line drawn.
// A card may carry a control under its lines (`bring it here`), pressed twice: the first press arms
// `js/twice` with the value `bring` and the selected row and the control then says what the card's `armed` says; the
// second, within five seconds on the same row, sends `bring`. What cancels it is what cancels `r` (`js/keys`: another
// key, Esc, a moved selection, the five seconds) and a press of the pointer anywhere but on the control; that pointer
// rule cancels a pending `bring` only. A press on the control never takes the focus. No key arms or sends it. A
// control that carries `trust` (a resume refused for its folder) is pressed once and sends `trust` (`js/trust`).
// While the card is `asleep`, the cover (`state.panels.cover`, a sleeping session's last lines as the
// backend wrote them) is drawn dim above its title, wrapped, its first lines cut when it is taller than the pane (the
// sheet keeps the newest in sight). No terminal is replayed; nothing of it is decided here.
import { sendCommand } from "./api.js";                              // the one way out
import { refused, say } from "./keymenu.js";                         // a refused answer, on the message line
import * as panels from "./panels.js";                              // `select`, closing an open panel first
import { control, span } from "./look.js";                           // the look's small builders
import * as trust from "./trust.js";                                 // a control pressed once: the trust act
import * as twice from "./twice.js";                                 // a control pressed twice
import * as empty from "./card_empty.js";                            // the start card's mark and actions

const BRING = "bring";                                               // the value the control arms (no key runs it)
const parts = { tab: null, card: null, cover: null, title: null, lines: null, control: null };  // built once
let current = null;                                                  // the last pushed state

/**
 * Build this module's part of the page inside its region, once: the card, before the terminal.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  parts.tab = el;                                                    // `#session-tab`
  parts.card = document.createElement("div");                        // the card
  parts.card.className = "pane-card";                                // centred, no box (centre.css)
  parts.card.hidden = true;                                          // until a card is pushed
  parts.cover = document.createElement("div");                       // a sleeping session's last lines
  parts.cover.className = "pane-card-cover";                         // dim, wrapped, newest at the bottom
  parts.cover.hidden = true;                                         // until a card is `asleep` with a cover
  parts.title = span("pane-card-title");                             // strong
  parts.lines = document.createElement("div");                       // dim, one block per line
  parts.lines.className = "pane-card-lines";                         // `--s8` apart
  parts.control = control("", "", press);                            // a `.ctl` (style.css), its words drawn later
  parts.control.classList.add("pane-card-control");                  // under the lines (centre.css)
  parts.control.hidden = true;                                       // until a card carries one
  parts.control.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  parts.card.append(parts.cover, parts.title, parts.lines, parts.control);  // top to bottom
  empty.mount(parts.card);                                           // the mark above the title, the actions under the lines
  parts.card.addEventListener("click", open);                        // the explicit open, when it opens
  el.insertBefore(parts.card, document.getElementById("term"));      // where the terminal is
  document.addEventListener("pointerdown", pressedElsewhere, true);  // capture: before anything else acts on it
  document.addEventListener("ade:twice", () => { if (current) drawControl(current); });  // armed or cancelled
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  current = state;                                                   // for a click
  const card = state.terminal.card;                                  // as pushed, or null
  parts.tab.classList.toggle("carded", Boolean(card));               // the widget off the screen while there is one
  parts.card.hidden = !card;                                         // the card, or nothing
  drawControl(state);                                                // the control, or none
  empty.draw(state);                                                 // the start card's mark and actions, or none
  if (!card) return;                                                 // a pty is shown
  parts.card.classList.toggle("opens", card.opens);                  // a pointer that says a click opens
  if (parts.card.dataset.kind !== card.kind) parts.card.dataset.kind = card.kind;  // the sheet's spinner
  if (parts.title.textContent !== card.title) parts.title.textContent = card.title;  // its title
  const lines = card.lines.map((text) => span("pane-card-line", text));  // its lines
  if (parts.lines.textContent !== card.lines.join("")) parts.lines.replaceChildren(...lines);  // when they changed
  drawCover(card.kind === "asleep" ? state.panels.cover : []);       // the cover, while the card is `asleep`
  const term = document.getElementById("term");                      // the widget's region
  if (term.contains(document.activeElement)) {                       // it had the focus, and is not shown now
    document.activeElement.blur();                                   // no key reaches it from here on
    document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the list takes the keys
  }
}

/**
 * The cover as pushed: its lines, newest last, as one text the sheet wraps; hidden when there is none.
 * @param {string[]} lines `state.panels.cover`, or none
 */
function drawCover(lines) {
  const text = lines.join("\n");                                    // as the backend wrote them
  parts.cover.hidden = !text;                                        // shown only with lines
  parts.card.classList.toggle("covered", Boolean(text));             // the sheet's layout with a cover
  if (parts.cover.textContent !== text) parts.cover.textContent = text;  // when it changed
}

/**
 * The card's control as pushed: hidden when the card carries none; its words, or what the card says armed while a
 * first press of `bring` is pending on the selected row.
 * @param {object} state `model/state.State`
 */
function drawControl(state) {
  const card = state.terminal.card;                                  // as pushed, or null
  const ctl = card && card.control;                                  // its control, or null
  parts.control.hidden = !ctl;                                       // drawn only when there is one
  if (!ctl) return;                                                  // nothing more to draw
  const armed = isArmed(state.view.selected);                        // pressed once, on this row
  const words = armed ? ctl.armed : ctl.words;                       // the backend's words, both
  if (parts.control.textContent !== words) parts.control.textContent = words;  // when they changed
  parts.control.setAttribute("aria-label", words);                   // its name
  parts.control.title = words;                                       // its hint
  parts.control.classList.toggle("armed", armed);                    // the sheet's armed look
}

/**
 * True while a first press of `bring` is pending on the row `key`.
 * @param {string|null} key the selected row
 * @returns {boolean} armed
 */
function isArmed(key) {
  const held = twice.pressed();                                      // the pending press, if any
  return Boolean(held && held.value === BRING && held.row === key);  // ours, on this row
}

/**
 * A press on the control: the second within five seconds on the same row sends `bring`; any other arms it. The
 * card's own click (an open) is not run.
 * @param {MouseEvent} event the click
 */
function press(event) {
  event.stopPropagation();                                           // not the card's open
  const key = current && current.view.selected;                      // the selected row
  const card = current && current.terminal.card;                     // the card as pushed
  if (!key || !card || !card.control) return;                        // nothing to press
  if (card.control.trust) return trusted(card.control.trust);        // the trust act: one press (`js/trust`)
  if (!isArmed(key)) return twice.arm(BRING, key);                   // a first press: nothing sent
  twice.cancel();                                                    // spent
  send(key);                                                         // the second press
}

/**
 * The trust act's one press: `trust` (`js/trust`), its refused answer said on the message line, as a bring's.
 * @param {{session_id: string, folder: string}} offer the control's
 */
function trusted(offer) {
  trust.press(offer).then((answer) => { if (!answer.ok) say(refused("trust", answer.error)); });  // said
}

/**
 * The second press: `bring` for the row, its refused answer said on the message line (as `js/keys` says one), so
 * that a failure is said even when the person moved to another row meanwhile.
 * @param {string} key the selected row
 */
function send(key) {
  sendCommand("bring", { session: key }).then((answer) => { if (!answer.ok) say(refused("bring", answer.error)); });
}

/**
 * A press of the pointer anywhere but on the control cancels a pending `bring` (a pending `restart` is left alone:
 * its second press may be a click on the key menu).
 * @param {PointerEvent} event the press
 */
function pressedElsewhere(event) {
  const held = twice.pressed();                                      // the pending press, if any
  if (!held || held.value !== BRING) return;                         // not ours
  if (event.target instanceof Node && parts.control.contains(event.target)) return;  // the control itself
  twice.cancel();                                                    // cancelled, nothing else
}

/**
 * A click on the card: the explicit open of the selected session when the card opens (it restarts one that is not
 * running, which the card says); nothing when the click ended a selection of its text.
 */
function open() {
  const card = current && current.terminal.card;                     // the card as pushed
  const key = current && current.view.selected;                      // the selected row
  const picked = String(window.getSelection() || "");                 // text the person selected
  if (!card || !card.opens || !key || picked) return;                // nothing to open, or a selection
  panels.select({ session: key, open: true });                       // the explicit open
}
