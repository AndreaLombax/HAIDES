// The Sessions head, the section's first line (`js/sessions` places it): the label, which folds the list; the count;
// the head's icon controls standing together as one group (Lucide's `plus` for the new-session panel, the edit mode's
// pencil, the history, the filter's `search`, and in the edit mode only the red trash that hides every session listed,
// `js/edit_all`, its armed words drawn after it), their 24 px boxes touching; the edit mode's tag; a spacer; «n need you»
// in its orange box, the oldest wait after it; the chevron that hides the bar. While the bar is the edge peek's
// (`js/peek`) a bar not shown cannot be hidden: in its place the head draws the arrow that keeps the list, the drawing
// and the action of «Show the left bar» (`js/topline`), titled «Keep the left bar». Both are built here, one drawn at
// a time by the sheets (bar.css hides the keep arrow, peek.css swaps the two in a peek); the chevron stays the head's
// last child. Built once; its words, the backend's, are patched.
// The head fits its room, a drawing of this page's own: no part shrinks, and when the line is too short for all of them
// the words give way whole, never cut, in this order: the oldest wait, the label's tracking (`tight`, bar.css: its
// capitals drawn without their spacing, an ornament that goes before any information), the head's 12 px sides (`snug`,
// the second ornament), the count, the words of «n need you» (its box then shows the number alone, its title the full
// words), the edit mode's tag; «need you» keeps its words
// longer than the count, since they are what the person reads. The number and the controls always stay, and each part
// comes back with the room. Only when even that is too long (the coloured labels' boxes at the narrowest bar, a large
// font) the label gives way last, cut with an ellipsis. A part given away for room keeps its words (`no-room`,
// bar.css), while `hidden` stays
// what the state says: nothing to say. The head fits again when its room changes (the bar dragged, the window, the
// zoom), when its words or the settings change, when the edit mode comes or goes, when a font arrives, and at the
// first push that finds it drawn after a fit that found it not drawn (the push that shows the bar: fitted before its
// first frame); each time the heads' icons are set on the label's capitals again (`js/head_caps`).
import { sendCommand } from "./api.js";                              // the label's one command
import * as edit from "./edit.js";                                   // the edit mode's pencil and tag
import * as editAll from "./edit_all.js";                            // the edit mode's trash for every row
import * as filter from "./filter.js";                               // the filter's control, a lens
import { refused, say } from "./keymenu.js";                         // a refused fold, said once
import { wingArrow } from "./layout.js";                             // the arrows that hide and keep the bar
import { control, icon, span } from "./look.js";                     // the look's small builders
import { align } from "./head_caps.js";                              // the heads' icons on the label's capitals
import { headControl as historyControl } from "./panel_history.js";  // the history's control
import { changed } from "./same.js";                                 // what was drawn last

const GIVES_WAY = ["waited", "tracking", "snug", "count", "words", "tag"];  // what gives way for room, first to last
const parts = { head: null, label: null, count: null, need: null, number: null, words: null, waited: null, tag: null,
  keep: null, hide: null };                                          // the head and its parts, built once
let fitted = false;                                                  // the last fit measured a drawn head

/**
 * Build the head once: its parts in their order, and what makes it fit again.
 * @param {function(): boolean} isFolded whether the list is folded now (the label asks for the other way)
 * @returns {HTMLElement} the head, placed by `js/sessions`
 */
export function build(isFolded) {
  const head = document.createElement("div");                        // the section's first line
  head.className = "section-head";                                   // the label, its notes, its controls
  parts.head = head;                                                 // measured by `fit`
  parts.label = span("label label-sessions", "Sessions");            // the purple box: a click folds the list
  parts.label.addEventListener("click", () => sendCommand("collapse", { section: "sessions", collapsed: !isFolded() })
    .then((answer) => { if (!answer.ok) say(refused("collapse", answer.error)); }));  // the other way; a refusal said
  parts.count = span("dim");                                         // how many
  const [pencil, tag] = edit.headParts();                            // the edit mode's pencil and tag
  parts.tag = tag;                                                   // gives way last but the label
  parts.need = needBox();                                            // orange means needs you
  parts.waited = span("need-waited");                                // the oldest wait, after the box
  parts.waited.hidden = true;                                        // until a wait reaches a minute
  parts.keep = wingArrow("bar", true, icon("panel-left-open"), "Keep the left bar");  // in a peek: the list stays
  parts.keep.classList.add("bar-keep");                              // drawn in a peek only (bar.css, peek.css)
  parts.hide = wingArrow("bar", false, icon("chevron-left"), "Hide the left bar");  // the bar goes; ctrl+q: back
  parts.hide.classList.add("bar-hide");                              // not drawn in a peek (peek.css)
  head.append(parts.label, parts.count, tools(pencil), tag, span("spacer"), parts.need, parts.waited, parts.keep,
    parts.hide);                                                     // the chevron last, the keep arrow before it
  new ResizeObserver(() => fit()).observe(head);                     // a new room: the bar, the window, the zoom
  document.addEventListener("ade:edit", () => fit());                // the edit mode's tag came or went
  if (document.fonts) document.fonts.addEventListener("loadingdone", () => fit());  // a font arrived: new widths
  return head;                                                       // placed by `js/sessions`
}

/**
 * The head's icon controls, one group: the plus, the pencil, the history, the search, the edit mode's trash for every
 * row (drawn in the mode only) and its armed words.
 * @param {HTMLElement} pencil the edit mode's control
 * @returns {HTMLElement} the group
 */
function tools(pencil) {
  const panel = () => document.dispatchEvent(new CustomEvent("ade:panel", { detail: "new" }));  // `js/main` opens it
  const plus = control(icon("plus"), "New session (n)", panel);      // the new-session panel
  plus.classList.add("plus");                                        // named for the harness and the style
  const group = span("head-tools");                                  // side by side, their boxes touching (bar.css)
  group.append(plus, pencil, historyControl(), filter.headControl(), ...editAll.headParts());  // the lens, then the
                                                                     // trash for every row
  return group;                                                      // placed by `build`
}

/**
 * «n need you»: the number and its words, each in an element of its own, so that the words can give way whole.
 * @returns {HTMLElement} the box, hidden until someone needs you
 */
function needBox() {
  const box = span("label label-need");                              // orange means needs you
  parts.number = span("need-n");                                     // the number: always drawn
  parts.words = span("need-words");                                  // ` need you`: gives way for room
  box.append(parts.number, parts.words);                             // read together: `2 need you`
  box.hidden = true;                                                 // until someone needs you
  return box;                                                        // placed by `build`
}

/**
 * The head's words as pushed: how many rows, «n need you» while n is not zero (its title the whole words), and after
 * it the oldest wait; the head fits again when they or the settings (font, size, zoom, the labels' colours) changed.
 * @param {object} state `model/state.State`
 */
export function draw(state) {
  const n = state.need_you;                                          // rows that need the person
  const count = state.view.filter === null ? String(state.rows.length) : state.search.count;  // `n of m`
  const words = changed("sessions.head", [count, n, state.waited]);  // the words differ from those drawn
  const look = changed("sessions.head-look", [state.settings.values, state.settings.vars]);  // their widths may
  if (words) {                                                       // the words changed: patched
    const said = n ? `${n} ${n === 1 ? "needs" : "need"} you` : "";  // «n need you», whole
    set(parts.count, "textContent", count);                          // how many
    set(parts.number, "textContent", n ? String(n) : "");            // the number
    set(parts.words, "textContent", n ? said.slice(String(n).length) : "");  // ` need you`
    set(parts.need, "title", n && state.waited ? `${said} · ${state.waited}` : said);  // the whole words, on hover
    set(parts.need, "hidden", !n);                                   // takes no room at zero
    set(parts.waited, "textContent", n && state.waited ? ` · ${state.waited}` : "");  // the oldest wait, its words
    set(parts.waited, "hidden", !(n && state.waited));               // under a minute: nothing
  }
  if (words || look || !fitted) fit();                               // the parts as wide as they are now; a head
                                                                     // not measured since it was hidden: now
}

/**
 * Give the head's parts the room there is: all of them at their own widths while they fit; else, one after the
 * other, the parts of `GIVES_WAY` give way (the label's tracking goes, the head's sides go, a part is not drawn) until
 * the arrow at the end stands inside the head's content edge (its right side, read from the sheet, left out: a part
 * that does not shrink would run into that side first); past that the label is let shrink (`squeezed`, bar.css). A
 * head not drawn (its bar hidden) measures nothing and gives nothing away: its parts stay as last fitted (all of them
 * before a first fit); the push that shows it fits it before its first frame (`draw`), and its room observed fits it
 * again (a box of nothing measured would give away the tracking and the sides, drawn for one frame at the next show).
 * Then the heads' icons are set on the label's capitals (`js/head_caps`).
 */
function fit() {
  if (!parts.head || !parts.head.isConnected) return;                // not built or not placed yet
  fitted = parts.head.getClientRects().length > 0;                   // drawn now, or measured at a later push
  if (!fitted) return;                                               // not drawn: nothing to measure, nothing given
  room();                                                            // the parts that fit
  align(parts.label, parts.head);                                    // the icons on the capitals
}

/**
 * The parts of `GIVES_WAY` given away, one after the other, until the arrow stands inside the head's content edge;
 * past that the label is squeezed (`fit`'s rule).
 */
function room() {
  const { head } = parts, arrow = endArrow();                        // the line and its drawn last part
  head.classList.remove("squeezed");                                 // every part at its own width
  for (let step = 0; step <= GIVES_WAY.length; step += 1) {          // nothing given away, then one more each time
    GIVES_WAY.forEach((name, i) => giveWay(name, i < step));         // the first `step` go
    const edge = head.getBoundingClientRect().right - parseFloat(getComputedStyle(head).paddingRight);  // its content
    if (arrow.getBoundingClientRect().right <= edge + 0.5) return;   // fits now
  }
  head.classList.add("squeezed");                                    // nothing else can go: the label gives way
}

/**
 * The arrow at the head's end as drawn now: the keep arrow while the bar is a peek, else the chevron (`fit` measures a
 * drawn head only). Both have the same 24 px box.
 * @returns {HTMLElement} the one of the two the sheets draw
 */
function endArrow() {
  return parts.keep.getClientRects().length ? parts.keep : parts.hide;  // a box only while it is drawn
}

/**
 * One step of `GIVES_WAY` given away or back: the label's tracking (`tight`), the head's sides (`snug`), or a part not
 * drawn (`no-room`).
 * @param {string} name a name of `GIVES_WAY`
 * @param {boolean} away given away
 */
function giveWay(name, away) {
  if (name === "tracking") parts.label.classList.toggle("tight", away);  // its capitals without their spacing
  else if (name === "snug") parts.head.classList.toggle("snug", away);  // its sides at 0
  else parts[name].classList.toggle("no-room", away);                // not drawn, its words kept
}

/**
 * Set one property only when it differs (a write of the same value is still a change of the page).
 * @param {object} target an element
 * @param {string} name the property
 * @param {*} value its value
 */
function set(target, name, value) {
  if (target[name] !== value) target[name] = value;                  // only what changed
}
