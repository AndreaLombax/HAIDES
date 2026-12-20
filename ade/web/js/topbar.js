// The window's top bar (`#topbar`, index.html: its own element before `#app`, across the window's top at the
// measure `--topbar`, topbar.css): at the left the brand, the HAIDES mark as a control (`js/mark`'s `markControl`, its
// 24 px drawing: a press opens About) with the name after it (`wordmark`, dim; not a control), at the same place in
// every layout and width; the name is not shown while the window is under 900 px in the 100 % scale, read as
// `js/layout` reads the window (`innerWidth` over the pushed zoom). At the right a group of controls (`.tb-right`) with
// the 24 px box and the 8 px step of the pane's line. While `#app` carries `data-alone` (the one predicate, decided
// in `js/layout`) the group holds the session alone's controls: the marks (`#marks`, drawn by `js/marks`, moved here
// from the line and back after, shown while one of them has something to say), the help control
// (`js/help_control`), and the way back, lit, the fold's icon while it brings back (Lucide's `minimize-2`): a press
// sends `unfold`. Otherwise they are not in the bar. Last in the group, in every layout, the account's person icon
// and its menu (`js/account_menu`), at the same step. The bar draws no control of the window's own: fullscreen is the
// window's key, F11 (the shell's); the window's state (`js/window_frame`) only moves the group's end, through the
// sheet's room. Nothing is hidden at rest and nothing waits on the pointer; a press on a control of the bar never
// takes the focus, so the next letter typed is still the session's (the help panel, opened, takes it, as the account's
// menu does while open). The notice's
// line (`js/notice`) stands in the bar's row, centred on the window:
// the room it may take is written here on its layer, `--notice-room`, twice the smaller distance from the window's
// middle to the brand's right edge (the name's when shown, else the mark's) or to the right group's left edge, less
// 12 px each side, measured again whenever either end or the window changes size. The bar's height as drawn (it
// follows the zoom) is told to `js/window_look` for the host window's next start. Nothing is sent to the backend from
// here but the way back's `unfold` (the account's two commands are its module's).
import * as account from "./account_menu.js";                       // the account's icon and its menu
import { helpControl } from "./help_control.js";                     // the help panel's control
import { control, icon } from "./look.js";                           // the small control and its icon
import { markControl, wordmark } from "./mark.js";                   // the mark as a control, the name
import * as panels from "./panels.js";                              // `unfold`, closing an open panel first
import { NAME } from "./title.js";                                   // the page's own name
import * as windowFrame from "./window_frame.js";                   // the window's frame and fullscreen
import * as windowLook from "./window_look.js";                     // what the host window keeps for its next start

const NAME_MIN_PX = 900;                                             // narrower (100 % scale): the name is not shown
const parts = { bar: null, brand: null, name: null, right: null, help: null, back: null };  // built once
let app = null;                                                      // `#app`, which carries `data-alone`
let zoom = 1;                                                        // the pushed factor (`--zoom`; none yet: 1)

/**
 * Build the bar once inside its region: the brand, then the right group; follow the window's width and the
 * session alone.
 * @param {HTMLElement} el `#topbar`
 * @param {HTMLElement} root `#app`
 */
export function mount(el, root) {
  app = root;                                                        // carries `data-alone`
  parts.bar = el;                                                    // the region
  parts.name = wordmark(NAME);                                       // the name, as outlines
  parts.name.classList.add("tb-name");                               // 11 px, dim (topbar.css)
  parts.brand = div("tb-brand", markControl(), parts.name);          // the mark first, the name after it
  parts.help = helpControl();                                        // the help panel, as in the line
  parts.help.classList.add("tb-help");                               // named for the sheets and the checks
  parts.back = control(icon("minimize-2"), "Back", () => panels.unfold());  // what the last fold hid comes back
  parts.back.classList.add("tb-back", "on");                         // lit: the session is alone
  parts.back.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  parts.right = div("tb-right", parts.help, parts.back, account.mount());  // the right group, the account last
  el.replaceChildren(parts.brand, parts.right);                      // left to right
  windowFrame.mount(() => room());                                   // the window's state: the group's end may move
  window.addEventListener("resize", drawName);                       // the name follows the window
  window.addEventListener("resize", room);                           // the window's middle moves
  new ResizeObserver(room).observe(parts.brand);                     // the brand grows with the name
  new ResizeObserver(room).observe(parts.right);                     // the group with the session alone's
  new ResizeObserver(() => windowLook.bar(el.getBoundingClientRect().height)).observe(el);  // its height, at any zoom
  new MutationObserver(drawAlone).observe(root, { attributes: true, attributeFilter: ["data-alone"] });  // in, out
  drawName();                                                        // as the page starts
  drawAlone();                                                       // the same
  room();                                                            // the same
}

/**
 * Draw the pushed state; called at every push: the zoom, for the name's rule.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  zoom = Number(state.settings.vars["--zoom"]) || 1;                 // the factor as pushed; the empty state: 1
  drawName();                                                        // the rule at that factor
}

/**
 * The name, shown from 900 px of window in the 100 % scale up, not under.
 */
function drawName() {
  const narrow = window.innerWidth / zoom < NAME_MIN_PX;             // this window, in the 100 % scale
  if (parts.name.hasAttribute("hidden") !== narrow) parts.name.toggleAttribute("hidden", narrow);  // only on a change
}

/**
 * The session alone's controls in the right group while `#app` carries `data-alone`, the marks first; the marks back
 * in the line, before its controls, otherwise.
 */
function drawAlone() {
  const alone = app.hasAttribute("data-alone");                      // as `js/layout` decided it
  const marks = document.getElementById("marks");                    // drawn by `js/marks`, wherever it stands
  if (alone && marks.parentElement !== parts.right) parts.right.prepend(marks);  // first in the group
  if (!alone && marks.parentElement === parts.right) document.getElementById("controls").before(marks);  // the line
  parts.help.hidden = !alone;                                        // only with the session alone
  parts.back.hidden = !alone;                                        // the same
}

/**
 * The room the notice's line may take in the bar's row, written on its layer: twice the smaller distance from the
 * window's middle to the brand's right edge or to the right group's left edge, less `--s12` on each side.
 */
function room() {
  const notice = document.getElementById("notice");                  // index.html's layer
  const middle = window.innerWidth / 2;                              // the line's centre
  const brand = (parts.name.hasAttribute("hidden") ? parts.brand.firstChild : parts.name).getBoundingClientRect();
  const right = parts.right.getBoundingClientRect();                 // the group's box, the marks in it
  const half = Math.max(0, Math.min(middle - brand.right, right.left - middle));  // the nearer end
  notice.style.setProperty("--notice-room", `calc(${2 * half}px - 2 * var(--s12))`);  // notice.css reads it
}

/**
 * A `div` with its class and its children.
 * @param {string} cls its class
 * @param {...Node} kids its children, in order
 * @returns {HTMLElement} the element
 */
function div(cls, ...kids) {
  const el = document.createElement("div");                          // a box
  el.className = cls;                                                // topbar.css's
  el.append(...kids);                                                // in order
  return el;                                                         // placed by the caller
}
