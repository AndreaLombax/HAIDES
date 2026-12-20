// The account Claude Code is signed in with, in the window's top bar: a person icon (Lucide's `user`, a control of the
// bar's right group, its last, built here and placed by `js/topbar`) and the menu it opens. The icon carries the
// account's state on `data-state`: `in`, `out` or `unknown` (until the first answer, and whenever the read says so);
// only `out` draws a mark, a round orange dot at the icon's top right with a ring of the ground (topbar.css).
// The state is the `account` command's answer (one bounded `claude auth status` in the backend), read at three moments
// and nowhere else: once after the page's first frame (never holding it back), at each opening of the menu (the last
// answer drawn at once, the fresh one in its place when it comes), and once at every push where the pane stops running
// Claude Code's login (`state.terminal.kind` leaving `login`), whoever started it. The answer is kept in this module.
// The menu, a box fixed under the icon (its right edge on the icon's, `--s6` under it), says the state in words: signed
// in, the method in strong and «signed in» dim (with no method, «Signed in»), then «show the address» dim when the
// account has one, a rule, «Switch account…» and a dim note; not signed in, «Not signed in» in orange, a rule, «Sign
// in…» and its note; unknown, the backend's word dim, a rule, «Switch account…» and the note. The address is never in
// the page until «show the address» is pressed: that line then shows it, until the menu closes (its box is emptied).
// «Switch account…» and «Sign in…» send `account-login` once (nothing while one is unanswered): answered, an open
// panel closes, the menu closes and the keys go to the terminal, where Claude Code's own login runs; refused, the words
// are said in the menu in the problem colour and it stays. The icon lights while the menu is open. A second press on
// the icon, Esc, a press anywhere else (that press does nothing more), the window's blur, a resize and a change of the
// zoom close it; the focus goes back where it was. While it is open every key is held here before the page's other
// listeners (a window capture listener): Esc closes, ↓ lights the first line and ↓ ↑ move, stopping at the ends, ↵
// presses the lit line, and any other key does nothing, so no letter reaches a session and no page action runs.
// The session switcher (`js/switcher`), opening, closes it first through `close`.
import { sendCommand } from "./api.js";                              // the one way out
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import { control, icon, span } from "./look.js";                     // the small control, its icon, a span
import * as panels from "./panels.js";                              // an open panel closes when the login opens
import { subscribe } from "./store.js";                              // the pushed state

const SVG = "http://www.w3.org/2000/svg";                            // the dot is an inline drawing
const TITLE = "Account";                                             // the icon's hint and name
const OPENS = "Opens Claude Code's own login in the pane.";          // what the act does
const NOTE_IN = `${OPENS} Sessions already running may keep the old account until you reopen them.`;  // signed in
const UNKNOWN = "unknown";                                           // the state, and its word before any answer
const part = { ctl: null, box: null };                               // the icon's control; the menu's box
const s = {                                                          // the module's page-local state
  answer: null, readSaid: "", asked: 0,                              // the last answer, a refused read, reads sent
  open: false, revealed: false, lit: -1, acts: [], said: "", sending: false,  // the menu as drawn
  back: null, down: null, swallow: false,                            // the focus to give back; a press elsewhere
  seen: false, login: false, watch: false, zoom: null,               // the pushes followed
};

/**
 * Build the icon and the menu's box once; hold the keys and the presses while the menu is open; follow every push.
 * @returns {HTMLElement} the icon's control, for the bar's right group
 */
export function mount() {
  part.ctl = control(icon("user"), TITLE, toggle);                   // a 24 px control, as the bar's others
  part.ctl.classList.add("tb-account");                              // named for the sheets and the checks
  part.ctl.dataset.state = UNKNOWN;                                  // no answer yet: no dot
  part.ctl.append(dot());                                            // drawn only while signed out (topbar.css)
  part.ctl.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  part.box = document.createElement("div");                          // the menu's box
  part.box.id = "tb-menu";                                           // topbar.css
  part.box.tabIndex = -1;                                            // takes the focus while open
  part.box.setAttribute("role", "menu");                             // read as a menu
  part.box.hidden = true;                                            // until the icon is pressed
  document.body.append(part.box);                                    // fixed over the page
  window.addEventListener("keydown", onKey, true);                   // before every other listener of the page
  for (const kind of ["pointerdown", "pointerup", "mousedown", "mouseup", "click"]) {
    window.addEventListener(kind, onPointer, true);                  // a press elsewhere, consumed whole
  }
  for (const kind of ["blur", "resize"]) window.addEventListener(kind, () => close(true));  // the window moved on
  subscribe(follow);                                                 // the first frame, the login's end, the zoom
  return part.ctl;                                                   // placed by `js/topbar`
}

/**
 * The dot of «not signed in»: an orange circle ringed with the ground, on a 10-unit grid (topbar.css sizes it).
 * @returns {SVGElement} the drawing
 */
function dot() {
  const svg = document.createElementNS(SVG, "svg");                  // its box
  svg.setAttribute("viewBox", "0 0 10 10");                          // the dot and its ring
  svg.setAttribute("class", "tb-dot");                               // placed, filled and ringed by the sheet
  svg.setAttribute("aria-hidden", "true");                           // the state is said in the menu
  const circle = document.createElementNS(SVG, "circle");            // the dot
  for (const [key, value] of [["cx", "5"], ["cy", "5"], ["r", "4"]]) circle.setAttribute(key, value);  // ring outside
  svg.append(circle);                                                // in the drawing
  return svg;                                                        // placed by the caller
}

/**
 * Every push: the first one reads the account after its frame is drawn; a change of zoom closes the menu; the pane
 * leaving Claude Code's login reads it once more; after this page's own press, the keys go to the login.
 * @param {object} state `model/state.State`
 */
function follow(state) {
  if (!s.seen) { s.seen = true; requestAnimationFrame(() => setTimeout(read, 0)); }  // after the first frame
  const zoom = state.settings ? state.settings.vars["--zoom"] : null; // the pushed factor
  if (s.zoom !== null && zoom !== s.zoom) close(true);               // the box was placed at the old one
  s.zoom = zoom;                                                     // kept for the next push
  const running = Boolean(state.terminal && state.terminal.kind === "login");  // the pane runs the login
  if (s.watch && running) { s.watch = false; setTimeout(toTerminal, 0); }  // its pty drawn: the keys there
  if (s.login && !running) read();                                   // it ended, or was cancelled: read once
  s.login = running;                                                 // for the next push
}

/**
 * Send one read; its answer is kept and drawn if no later read was sent meanwhile.
 */
function read() {
  const asked = ++s.asked;                                           // this read's number
  sendCommand("account").then((answer) => {                          // one bounded `auth status` in the backend
    if (asked !== s.asked) return;                                   // a later read answers for now
    s.answer = answer.ok ? answer.result : null;                     // the facts, never on `window`
    s.readSaid = answer.ok ? "" : refused("account", answer.error);  // a refused read: unknown, said
    drawIcon();                                                      // the dot
    if (s.open) drawMenu();                                          // the fresh answer in place
  });
}

/**
 * The account's state as last answered: `in`, `out` or `unknown`.
 * @returns {string} the state
 */
function stateOf() {
  return s.answer ? s.answer.state : UNKNOWN;                        // nothing answered: unknown
}

/**
 * The icon's state, read by the sheet (the dot).
 */
function drawIcon() {
  const now = stateOf();                                             // as answered
  if (part.ctl.dataset.state !== now) part.ctl.dataset.state = now;  // only on a change
}

/**
 * A press on the icon: the menu opens, or closes when open.
 */
function toggle() {
  if (s.open) return close(true);                                    // the second press
  s.back = s.down || document.activeElement;                         // where the focus was before the press
  s.open = true;                                                     // from now on
  Object.assign(s, { revealed: false, lit: -1, said: "" });          // a fresh opening: nothing asked, lit or said
  part.ctl.classList.add("on");                                      // lit while open
  place();                                                           // under the icon
  drawMenu();                                                        // the last known state, at once
  part.box.hidden = false;                                           // shown
  part.box.focus({ preventScroll: true });                           // the keys come here
  read();                                                            // the fresh answer replaces it
}

/**
 * Close the menu: its box hidden and emptied (the address with it), the icon unlit; the focus given back when `back`.
 * @param {boolean} back give the focus back where it was
 */
export function close(back) {
  if (!s.open) return;                                               // closed already
  s.open = false;                                                    // from now on
  part.box.hidden = true;                                            // gone
  part.box.replaceChildren();                                        // nothing of it left in the page
  part.ctl.classList.remove("on");                                   // unlit
  const was = s.back;                                                // the focus before
  s.back = null;                                                     // used
  if (back && was && was.isConnected && typeof was.focus === "function") was.focus({ preventScroll: true });
}

/**
 * The box under the icon: its top `--s6` under the icon's bottom, its right edge on the icon's right edge.
 */
function place() {
  const r = part.ctl.getBoundingClientRect();                        // the icon as drawn now
  part.box.style.top = `calc(${r.bottom}px + var(--s6))`;            // a small gap under it
  part.box.style.right = `${document.documentElement.clientWidth - r.right}px`;  // the two right edges on one line
}

/**
 * The menu's lines for the state as last answered, the act lit by the keys drawn raised; a refusal at its end.
 */
function drawMenu() {
  const now = stateOf(), a = s.answer;                               // the state; its facts
  s.acts = [];                                                       // the pressable lines, in order
  const lines = now === "in" ? signedIn(a) : now === "out"           // by the state
    ? [head(span("tb-menu-strong orange", "Not signed in")), rule(), act("Sign in…", "", login), note(OPENS)]
    : [head(span("dim", a ? a.shown : UNKNOWN)), rule(), act("Switch account…", "", login), note(NOTE_IN)];
  const said = div("problem tb-menu-said");                          // a refusal, as written (hidden when empty)
  said.textContent = s.said || s.readSaid;                           // the login's, else the read's
  part.box.replaceChildren(...lines, said);                          // drawn whole
  s.lit = Math.min(s.lit, s.acts.length - 1);                        // a line that went away is no longer lit
  drawLit();                                                         // the keys' line
}

/**
 * The lines of a signed-in account: the head, the address's line when there is one, the rule, the act, the note.
 * @param {object} a the answer: `method`, `who`
 * @returns {HTMLElement[]} the lines
 */
function signedIn(a) {
  const words = a.method ? [span("tb-menu-strong", a.method), span("dim", "signed in")]  // how, then the state
    : [span("tb-menu-strong", "Signed in")];                         // nothing to name it by: one word
  const lines = [head(...words)];                                    // the head
  if (a.who && s.revealed) lines.push(address(a.who));               // asked: the address itself
  else if (a.who) lines.push(act("show the address", "dim", reveal)); // not asked: the line that asks
  return [...lines, rule(), act("Switch account…", "", login), note(NOTE_IN)];  // the act, its note
}

/**
 * The head line, holding its spans.
 * @param {...HTMLElement} words its spans
 * @returns {HTMLElement} the line
 */
function head(...words) {
  const el = div("tb-menu-head");                                    // strong, the dim part apart
  el.append(...words);                                               // in order
  return el;                                                         // placed by the caller
}

/**
 * A pressable line: its words, a press (or ↵ while lit) runs `run`.
 * @param {string} words what it does
 * @param {string} tone `dim`, or "" for the text's colour
 * @param {function(): void} run what a press does
 * @returns {HTMLElement} the line
 */
function act(words, tone, run) {
  const el = div(`tb-menu-line${tone ? ` ${tone}` : ""}`);           // raised under the pointer and when lit
  el.setAttribute("role", "menuitem");                               // read as an entry
  el.textContent = words;                                            // as worded
  el.addEventListener("click", run);                                 // a press
  s.acts.push({ el, run });                                          // in the keys' order
  return el;                                                         // placed by the caller
}

/**
 * The address, in place of the line that asked for it.
 * @param {string} who the address
 * @returns {HTMLElement} the line
 */
function address(who) {
  const el = div("tb-menu-address");                                 // in the text's colour, selectable
  el.textContent = who;                                              // as Claude Code printed it
  return el;                                                         // placed by the caller
}

/**
 * The rule between the state and the act.
 * @returns {HTMLElement} the rule
 */
function rule() {
  return div("tb-menu-rule");                                        // one line of `--line`
}

/**
 * The dim note under the act, wrapping.
 * @param {string} words the note
 * @returns {HTMLElement} the note
 */
function note(words) {
  const el = div("tb-menu-note dim");                                // wraps within the box
  el.textContent = words;                                            // as worded
  return el;                                                         // placed by the caller
}

/**
 * A `div` with its classes.
 * @param {string} cls its classes
 * @returns {HTMLElement} the element
 */
function div(cls) {
  const el = document.createElement("div");                          // a line of the menu
  el.className = cls;                                                // topbar.css
  return el;                                                         // placed by the caller
}

/**
 * «show the address»: the line shows the address until the menu closes; nothing lit after it.
 */
function reveal() {
  s.revealed = true;                                                 // until the close
  s.lit = -1;                                                        // the line it was is gone
  drawMenu();                                                        // drawn in place
}

/**
 * «Switch account…» or «Sign in…»: `account-login` sent once; answered, the panel and the menu close and the keys go
 * to the login; refused, said in the menu, which stays.
 */
function login() {
  if (s.sending) return;                                             // one is unanswered: nothing more is sent
  s.sending = true;                                                  // until its answer
  s.watch = true;                                                    // its pty, once pushed, takes the keys
  sendCommand("account-login").then((answer) => {                    // opened and shown, or refused
    s.sending = false;                                               // answered
    if (!answer.ok) {                                                // a launch holds the pane, or no pty
      s.watch = false;                                               // nothing to follow
      s.said = refused("account-login", answer.error);               // said, the command named once
      if (s.open) drawMenu();                                        // in the menu, which stays
      return;                                                        // nothing else
    }
    panels.closeOpen(false);                                         // the pane is the login's now
    close(false);                                                    // the menu goes, the focus with the login
    toTerminal();                                                    // the keys to the terminal
  });
}

/**
 * The keys to the terminal (`js/main` routes them).
 */
function toTerminal() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // the login's prompt
}

/**
 * The lit line drawn raised; none when nothing is lit.
 */
function drawLit() {
  s.acts.forEach((a, at) => a.el.classList.toggle("lit", at === s.lit));  // one at most
}

/**
 * A key while the menu is open: held whole; Esc closes, ↓ ↑ light, ↵ presses the lit line, any other does nothing.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!s.open) return;                                               // the page's keys as always
  event.preventDefault();                                            // nothing typed, nothing scrolled
  event.stopImmediatePropagation();                                  // no session, no panel, no key map
  if (event.key === "Escape") return close(true);                    // the focus back where it was
  if (event.key === "ArrowDown") s.lit = Math.min(s.lit + 1, s.acts.length - 1);  // the first, then down; the end stays
  if (event.key === "ArrowUp" && s.lit > 0) s.lit -= 1;              // up; the first stays, nothing lit stays so
  if (event.key === "Enter" && s.lit >= 0) return s.acts[s.lit].run();  // the lit line pressed
  drawLit();                                                         // where the keys are now
}

/**
 * Every press: where the focus was before it moved. While the menu is open, a press in it or on the icon is theirs; a
 * press anywhere else is consumed whole (down, up and click) and closes it, so that it does nothing else.
 * @param {Event} event a pointer or mouse event
 */
function onPointer(event) {
  if (event.type === "pointerdown") {                                // a new press
    s.down = document.activeElement;                                 // before the press moves the focus
    s.swallow = s.open && !part.box.contains(event.target) && !part.ctl.contains(event.target);  // elsewhere
  }
  if (!s.swallow) return;                                            // the menu's, the icon's, or none
  close(true);                                                       // the menu goes, the focus back
  event.preventDefault();                                            // no focus moved, no default action
  event.stopImmediatePropagation();                                  // nobody else hears it
}
