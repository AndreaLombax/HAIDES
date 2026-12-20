// Tab while a panel is open (the person's remark: Tab in the settings «switch the panel to
// diff»). The settings, help and history panels have no stop for Tab by design (their buttons are not focusable), so
// the browser's first Tab took the focus out of the panel, to the list, and the next one there ran the key map's
// `tab`. The rule, in one place: while a panel is open the key map's `tab` never runs, wherever the focus is (`js/keys`
// asks `holds`), and Tab never takes the focus out of the panel. A control that handles Tab itself keeps it (the folder
// field completes, the Model and Effort rows walk): this module acts only after the focused control's own listeners
// ran and left the key alone, and only where the browser would move the focus out of `#panel`; there Tab wraps to the
// panel's first stop and Shift+Tab to its last, and in a panel with no stop it does nothing. No button becomes
// focusable for this; Esc is not touched.

const STOP = "input, textarea, select, button, a[href], [tabindex]";      // what the browser may give the focus to
let waiting = null;                                                  // {target, listener}: the one armed for a Tab

/**
 * Listen for Tab on the document, once (`js/main`).
 */
export function mount() {
  document.addEventListener("keydown", onTab, true);                // capture: before the focused control's own
}

/**
 * Whether the open panel holds the key map's value (`js/keys` asks before it runs one): `tab` while a panel is open.
 * @param {string} value a value of the key map
 * @returns {boolean} true: nothing runs
 */
export function holds(value) {
  return value === "tab" && isOpen();                                // the Session or Diff switch waits for the close
}

/**
 * Whether a panel takes the centre now (`#panel` shown: `js/panel_*` show and hide it).
 * @returns {boolean} open
 */
function isOpen() {
  const panel = document.getElementById("panel");                    // the panels' one region
  return !!panel && !panel.hidden;                                   // shown
}

/**
 * A Tab pressed inside the open panel: a listener armed on the focused element, which runs after that element's own
 * (registered before it) and before the panel's (an ancestor's, which may stop the key).
 * @param {KeyboardEvent} event the key
 */
function onTab(event) {
  disarm();                                                          // one at a time: an older one goes
  if (event.key !== "Tab" || !isOpen()) return;                      // another key, or no panel
  const target = event.target instanceof Element ? event.target : null;  // where the focus is
  if (!target || !target.closest("#panel")) return;                  // outside the panel: `js/keys` holds `tab`
  const listener = (ev) => { disarm(); if (!ev.defaultPrevented) keepIn(ev, target); };  // after the control's own
  waiting = { target, listener };                                    // armed
  target.addEventListener("keydown", listener);                      // the target's phase, after its own listeners
}

/**
 * Forget the armed listener, if any.
 */
function disarm() {
  if (!waiting) return;                                              // none
  waiting.target.removeEventListener("keydown", waiting.listener);  // gone
  waiting = null;                                                    // forgotten
}

/**
 * The browser's own move when it stays in the panel; else the wrap to the panel's first stop (Tab) or its last
 * (Shift+Tab), or nothing in a panel with no stop.
 * @param {KeyboardEvent} event the Tab no control took
 * @param {Element} from the focused element
 */
function keepIn(event, from) {
  const stops = panelStops();                                        // in the order the browser walks them
  const back = event.shiftKey;                                       // Shift+Tab walks back
  const next = back ? stops.filter((s) => before(s, from)).pop() : stops.find((s) => after(s, from));  // the browser's
  if (next) return;                                                  // inside the panel: the browser moves it
  event.preventDefault();                                            // never out of the panel
  const wrap = back ? stops[stops.length - 1] : stops[0];            // the other end, or none
  if (wrap && wrap !== document.activeElement) wrap.focus();         // wrapped
}

/**
 * The panel's stops: the focusable elements with a place in the browser's Tab order, shown, in document order.
 * @returns {HTMLElement[]} the stops
 */
function panelStops() {
  const panel = document.getElementById("panel");                    // the open panel's region
  return [...panel.querySelectorAll(STOP)].filter((el) => el.tabIndex >= 0 && !el.disabled
    && el.getClientRects().length > 0);                              // in the order, not disabled, drawn
}

/**
 * True when `stop` comes after `from` in the document (a descendant of it included, as the browser walks).
 * @param {Element} stop a stop
 * @param {Element} from the focused element
 * @returns {boolean} after it
 */
function after(stop, from) {
  return stop !== from && !!(from.compareDocumentPosition(stop) & Node.DOCUMENT_POSITION_FOLLOWING);  // later
}

/**
 * True when `stop` comes before `from` in the document and does not contain it.
 * @param {Element} stop a stop
 * @param {Element} from the focused element
 * @returns {boolean} before it
 */
function before(stop, from) {
  const at = from.compareDocumentPosition(stop);                     // where the stop is from the focus
  return stop !== from && !!(at & Node.DOCUMENT_POSITION_PRECEDING) && !(at & Node.DOCUMENT_POSITION_CONTAINS);
}
