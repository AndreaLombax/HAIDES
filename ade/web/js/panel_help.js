// The help panel: the keys of `state.keys`, what the session list's dot means, the table's commands (`commands`),
// and the known limits of this shell (the keys the browser keeps, Ctrl+Enter).
// It takes the centre pane like the other panels. It holds no list of keys of its own: every chord is the key map
// the backend checked, each told by its command's own help from the table, or by the words of the page's own
// action; the commands are the table's listing. Only the limits and the dot's legend are the page's words (the
// person asked for the dot's colours to be explained). The legend draws each glyph
// in the class the list draws it with, so that it shows the list's own colours. Its first line, between the «Keys»
// head and the key list (no row of the list), is About's: the 16 px mark and what About says; a press opens it.
import { sendCommand } from "./api.js";                              // the one way out
import { span } from "./look.js";                                    // the look's small builders
import { markIcon } from "./mark.js";                                // the 16 px mark of About's line
import { makeList } from "./scroll.js";                              // lists without a native scroll bar

const ACTIONS = {                                                    // a page action of the key map → its words
  "page:up": "move up the list", "page:down": "move down the list", "page:type": "type in the session, or open it",
  "page:open": "open the highlighted file", "page:new": "a new session", "page:settings": "the settings",
  "page:help": "this help", "page:back": "go back: close a panel, or leave the session alone",
  "page:waiting": "go to the next session that needs you, longest wait first",  // `w`
  "page:edit": "the list's edit mode: ↵ renames a row, d hides it, p pins it, esc leaves",  // `m`
  "page:filter": "filter the list and the history by words; esc closes the line",  // `/`
  "page:history": "the history: the hidden sessions, to restore or forget",  // `h`
  "page:switch": "choose a session",                                 // Ctrl+Tab: the switcher's box
};
const LIMITS = [                                                     // what this shell cannot pass on
  "Ctrl+Enter reaches the session as a plain Enter.",
  "Shift+Enter is sent as a line feed: a new line, never a submit.",
  "In a browser tab, Ctrl+T, Ctrl+N and Ctrl+W are the browser's and never reach the session; in the app's own "
    + "window no key is known to be kept.",
  "In a browser tab, Ctrl+Tab is the browser's own (its tabs); in the app's own window it chooses a session.",
];
const LEGEND = [                                                     // the list's dot: glyph, its class, what it means
  ["●", "dot orange", "needs you"],                                  // the backend's tone `orange`
  ["●", "dot alive", "working"],                                     // `alive`: the accent, breathing
  ["●", "dot ready", "ready: finished, not looked at yet"],          // `ready`: its own green, lit and still
  ["●", "dot dim", "idle: your turn, or not running"],               // `dim`
  ["○", "dot dim", "open in another terminal"],                      // an interactive row's hollow dot
  ["a dimmed name", "dim", "not running: ↵ or a click wakes it"],    // `.row.still .name`, in the same role
];
const KEYS = { up: "↑", down: "↓", enter: "↵", tab: "tab", esc: "esc" };  // how a chord's key is drawn
let region = null;                                                   // `#panel`, while this panel is open
let parts = null;                                                    // the panel's elements
let last = null;                                                     // the last pushed state
let listing = null;                                                  // the `commands` answer
let back = "terminal";                                               // where the focus goes when it closes

document.addEventListener("ade:panel-shown", (event) => {            // another panel took the centre
  if (region && event.detail !== null && event.detail !== "help") region = parts = null;  // this one is gone
});

/**
 * Show the panel over the centre pane (which panel is open is local to the page).
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  const had = document.activeElement;                                // where the keys were when help was asked for
  back = had && had.closest("#sessions") ? "list" : "terminal";      // the list, else the terminal
  region = el;                                                       // the panel's place
  listing = null;                                                    // asked again at each opening
  parts = build();                                                   // its elements
  region.replaceChildren(parts.box);                                 // drawn
  region.hidden = false;                                             // shown
  showTitle("help", "Help");                                         // it takes the centre and names it
  parts.box.focus();                                                 // Esc closes it
  sendCommand("commands").then((answer) => { listing = answer; draw(); });  // the table's own listing
  draw();                                                            // what is known now
}

/**
 * Hide the panel and give the centre pane back. Its own Esc and buttons give the focus back to where it was when help
 * was asked for, the list or the terminal; an action that leaves for something else
 * (`js/panels`) closes it without moving the focus.
 * @param {boolean} [focus] give the focus back (left out: yes)
 * @returns {boolean} whether it was open
 */
export function close(focus = true) {
  if (!region) return false;                                         // not open
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  region = parts = null;                                             // closed
  if (focus) document.dispatchEvent(new CustomEvent("ade:focus", { detail: back }));  // back where it was
  return true;                                                       // it was open
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  last = state;                                                      // the key map, as checked
  if (region) draw();                                                // only while open
}

/**
 * The panel's elements: Keys, the terminal's line, The dot, Limits, Commands, then `esc close`.
 * @returns {object} the elements by name
 */
function build() {
  const box = document.createElement("div");                         // one centred column
  box.className = "panel-help";                                      // settings.css
  box.tabIndex = -1;                                                 // takes the keys (Esc)
  box.addEventListener("keydown", (event) => {                       // the panel's keys
    event.stopPropagation();                                         // the key map is not asked
    if (event.key === "Escape") { event.preventDefault(); close(); } // `esc close`
  });
  const keys = div("settings-list help-keys");                       // the key map
  const commands = div("settings-list help-commands");               // the table
  keys.dataset.wheel = commands.dataset.wheel = "pass";              // a turn neither list uses scrolls the help
  const terminal = div("settings-note help-terminal");               // focus in the terminal
  const limits = LIMITS.map((text) => { const el = div("settings-note"); el.textContent = text; return el; });
  const foot = div("settings-foot");                                 // `esc close`
  const closer = span("act cancel", "esc close");                    // dim
  closer.setAttribute("role", "button");                             // read as a button
  closer.addEventListener("click", () => close());                   // as Esc
  foot.append(closer);                                               // alone
  box.append(head("Keys", "focus in the list"), aboutLine(), keys, terminal, div("rule"), head("The dot", ""), legend(),
    div("rule"), head("Limits", "of this shell"), ...limits, div("rule"),
    head("Commands", "also from a terminal: haides <command>"), commands, div("rule rule-last"), foot);  // reading order
  return { box, keys: makeList(keys), commands: makeList(commands), terminal };  // by name
}

/**
 * Draw the key map and the table as known now.
 */
function draw() {
  if (!parts || !last) return;                                       // closed, or nothing pushed yet
  const helps = new Map((listing && listing.ok ? listing.result : []).map((c) => [c.name, c.help]));  // name → help
  const map = Object.entries(last.keys);                             // chord → value, in the map's order
  parts.keys.setRows(map.map(([chord, value]) => line(drawn(chord),  // one line per chord
    ACTIONS[value] || helps.get(value) || value)));                  // the action's words, the command's help
  const kept = (last.window_keys || []).map((c) => `${drawn(c)} (${last.keys[c] === "unfold" ? "brings the list back"
    : ACTIONS[last.keys[c]] || helps.get(last.keys[c]) || last.keys[c]})`);  // each chord the page keeps, what it does
  parts.terminal.textContent = `Focus in the terminal: every key goes to the session`
    + (kept.length ? `, except ${kept.join(", ")}.` : ".");           // the reserved chord and the zoom chords
  if (listing && !listing.ok) return parts.commands.setRows([said(`commands: ${listing.error}`)]);  // said
  parts.commands.setRows((listing ? listing.result : []).map((c) => line(c.name, c.help)));  // the table, by name
}

/**
 * About's line: the 16 px mark in the names' column, what About says in the words'; a press opens it.
 * @returns {HTMLElement} the line, outside the key list
 */
function aboutLine() {
  const el = div("help-row help-about");                             // 24 px, as the key list's lines
  el.setAttribute("role", "button");                                 // read as a button
  const name = span("help-name");                                    // the names' column
  name.append(markIcon());                                           // the mark at its own 16 px
  el.append(name, span("help-what", "about HAIDES: version, creator, repository, licence"));  // what About says
  el.addEventListener("click", () => document.dispatchEvent(new CustomEvent("ade:panel", { detail: "about" })));
  return el;                                                         // placed by `build`
}

/**
 * The dot's legend: one line per kind of dot, its glyph drawn in the class the session list gives
 * it, then what it means, dim; the last line a dimmed name, as a row that is not running draws it.
 * @returns {HTMLElement} the five lines
 */
function legend() {
  const el = div("help-legend");                                     // its own block, not a list: five lines fit
  for (const [glyph, cls, what] of LEGEND) {                         // in the order of the list's groups
    const row = div("help-row");                                     // 24 px, as the key list's lines
    row.append(span(`help-name ${cls}`, glyph), span("help-what", what));  // the glyph in its class | its meaning
    el.append(row);                                                  // in order
  }
  return el;                                                         // placed by `build`
}

/**
 * One line of a list: a name in its column, then what it does, dim.
 * @param {string} name a chord or a command
 * @param {string} what what it does
 * @returns {HTMLElement} the line
 */
function line(name, what) {
  const el = div("help-row");                                        // 24 px
  el.append(span("help-name", name), span("help-what", what));       // name | what
  return el;                                                         // in a list
}

/**
 * A chord as the key menu draws it: `ctrl+q`, `↵`, `?`.
 * @param {string} chord the key map's name
 * @returns {string} for the eye
 */
function drawn(chord) {
  const bits = chord.split("+");                                     // modifiers, then the key
  const key = bits.pop() || "+";                                     // `+` itself splits into empty parts
  return [...bits.filter((b) => b), KEYS[key] || key].join("+");     // e.g. `ctrl+q`
}

/**
 * Say which panel takes the centre: the pane hides its tabs and shows the title, and the top line is told.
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

/**
 * A block's head: its name, and a dim note at the right (`.field-head`).
 * @param {string} text the name
 * @param {string} note the note
 * @returns {HTMLElement} the head
 */
function head(text, note) {
  const el = div("field-head");                                      // panel.css
  el.append(span("help-head", text), span("", note));                // name | note
  return el;                                                         // placed by the caller
}

/**
 * A line that says a refusal as written.
 * @param {string} text the backend's words
 * @returns {HTMLElement} the line
 */
function said(text) {
  const el = div("problem help-row");                                // yellow (style.css)
  el.textContent = text;                                             // as written
  return el;                                                         // in a list
}

/**
 * A div with its classes.
 * @param {string} cls its classes
 * @returns {HTMLElement} the div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by the sheets
  return el;                                                         // placed by the caller
}
