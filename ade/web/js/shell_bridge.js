// The ONE page module that knows a host window may be there: the app's own window, whose bridge
// puts `window.adeHost` on the page before its scripts run. `has()` says whether it is there; `chooseFolder(start)`
// asks it for the desktop's folder dialog. Without one (the run from source in a browser) `has()` is false and
// `chooseFolder` answers that there is none: nothing else of the page changes. No region, no `render`: the folder
// field (`js/folder_complete`) and the new-session panel (`js/panel_new`) import it. It also carries the update's
// two calls, `checkForUpdates(onEvent)` and `installUpdate()`, answered `{state: "off"}` without a host window; the
// update line (`js/update_line`) calls them, and the settings panel reads `has()` for its row. And the window's three,
// each looked up by its own name and answering «not there» when the bridge lacks it (a page beside an older shell, or
// in a plain tab, draws and works with none of them): `windowState()` (its frame and fullscreen, or null),
// `look(values)` (true once the shell kept them, else false) and `onWindow(callback)` (one listener, a later call
// replaces it; false when not there). The window's state is read by `js/window_frame`, the look sent by
// `js/window_look`. The page never asks for fullscreen (the window's key, F11). No other name of the bridge is read.
const NONE = "no host window here";                                  // said only if asked without one
const FAILED = "the folder dialog could not open";                   // a bridge that broke: the backend's words
const UPDATE_FAILED = "the update could not be asked";               // an update call that broke
const STATES = ["off", "none", "available", "installed", "error", "page"];  // every state the shell answers
const FRAMES = ["own", "system"];                                    // the window's two frames: the app's own top, the desktop's

/**
 * Whether the host window's bridge is there.
 * @returns {boolean} `window.adeHost` with its `chooseFolder`
 */
export function has() {
  const host = window.adeHost;                                       // put there by the host window, or absent
  return typeof host === "object" && host !== null && typeof host.chooseFolder === "function";  // the one call
}

/**
 * The desktop's folder dialog, opened by the host window at `start`.
 * @param {string} start an absolute folder, or "" (the host opens it at the home)
 * @returns {Promise<{path: (string|null)}|{error: string}>} the folder chosen (null: cancelled), or the words to say
 */
export function chooseFolder(start) {
  if (!has()) return Promise.resolve({ error: NONE });               // none: said, nothing asked
  return Promise.resolve(window.adeHost.chooseFolder(start)).then(read, () => ({ error: FAILED }));  // its answer
}

/**
 * The host's answer, kept to its two shapes.
 * @param {object} answer what the bridge gave
 * @returns {{path: (string|null)}|{error: string}} as `chooseFolder` promises
 */
function read(answer) {
  if (answer && typeof answer.error === "string") return { error: answer.error };  // its words
  if (answer && (answer.path === null || typeof answer.path === "string")) return { path: answer.path };  // a folder
  return { error: FAILED };                                          // anything else: it broke
}

/**
 * Ask the host window whether a newer release exists (its one request to the outside, made only when asked).
 * @param {function({percent: number}): void} onEvent the install's progress (the latest check's listener is kept)
 * @returns {Promise<{state: string}>} `off` (no host window, or no feed), `none`, `available` with `version`,
 *   `installed` with `version` (already put in place by this run), `error` with `error`
 */
export function checkForUpdates(onEvent) {
  const host = window.adeHost;                                       // the host window's bridge, or none
  if (!has() || typeof host.checkForUpdates !== "function") return Promise.resolve({ state: "off" });  // nothing asked
  return Promise.resolve(host.checkForUpdates(onEvent)).then(readUpdate, () => ({ state: "error", error: UPDATE_FAILED }));
}

/**
 * Ask the host window to install the release its last check found (or open the release's page).
 * @returns {Promise<{state: string}>} `off` (no host window), `error` with `error`, `page` with `url`, `installed` with
 *   `version` (it runs from the app's next start)
 */
export function installUpdate() {
  const host = window.adeHost;                                       // the host window's bridge, or none
  if (!has() || typeof host.installUpdate !== "function") return Promise.resolve({ state: "off" });  // nothing asked
  return Promise.resolve(host.installUpdate()).then(readUpdate, () => ({ state: "error", error: UPDATE_FAILED }));
}

/**
 * An update answer, kept to its shapes.
 * @param {object} answer what the bridge gave
 * @returns {{state: string}} one of `STATES`, with its one field when it has one; anything else is an error
 */
function readUpdate(answer) {
  const state = answer && STATES.includes(answer.state) ? answer.state : null;  // a known state
  const field = { available: "version", installed: "version", error: "error", page: "url" }[state];  // its one field
  if (!state || (field && typeof answer[field] !== "string")) return { state: "error", error: UPDATE_FAILED };
  return field ? { state, [field]: answer[field] } : { state };      // nothing else passed on
}

/**
 * A call of the host window's bridge, by its own name, bound to it; null when the bridge or that call is not there.
 * @param {string} name one of the window's four calls
 * @returns {function|null} the call, or null
 */
function call(name) {
  const host = window.adeHost;                                       // the host window's bridge, or absent
  const fn = typeof host === "object" && host !== null ? host[name] : null;  // the call, if the bridge has it
  return typeof fn === "function" ? fn.bind(host) : null;            // callable, or not there
}

/**
 * The window's frame and fullscreen, as the shell says them now.
 * @returns {Promise<{frame: string, fullscreen: boolean}|null>} `own` or `system`, and the fullscreen; null when not
 *   there, broken or answered in another shape
 */
export function windowState() {
  const ask = call("windowState");                                   // the shell's call, or none
  if (!ask) return Promise.resolve(null);                            // not there: nothing asked
  return Promise.resolve().then(() => ask()).then(readWindow, () => null);  // its answer, kept to its shape
}

/**
 * Tell the shell the page's look for its first frame at the next start (`mark` with `w`, `h`: the inner size it was
 * measured in).
 * @param {{ground: string, accent: string, dim: string, bar: number,
 *   mark?: {x: number, y: number, size: number, w: number, h: number}}} values
 * @returns {Promise<boolean>} true once the shell kept them; false when not there, refused or broken
 */
export function look(values) {
  const send = call("look");                                         // the shell's call, or none
  if (!send) return Promise.resolve(false);                          // not there: nothing sent
  return Promise.resolve().then(() => send(values)).then((ok) => ok === true, () => false);  // kept, or not
}

/**
 * Listen to the window's changes: `callback({frame, fullscreen})` at every change, a plain value kept to its shape.
 * @param {function({frame: string, fullscreen: boolean}): void} callback the one listener
 * @returns {boolean} listening; false when not there or broken
 */
export function onWindow(callback) {
  const listen = call("onWindow");                                   // the shell's call, or none
  if (!listen) return false;                                         // not there: nothing heard
  try {
    listen((answer) => { const state = readWindow(answer); if (state) callback(state); });  // each change, checked
    return true;                                                     // heard from now on
  } catch (error) {                                                  // a bridge that broke
    return false;                                                    // as if not there
  }
}

/**
 * A window state, kept to its shape.
 * @param {object} answer what the bridge gave
 * @returns {{frame: string, fullscreen: boolean}|null} the two fields, or null for anything else
 */
function readWindow(answer) {
  if (!answer || !FRAMES.includes(answer.frame) || typeof answer.fullscreen !== "boolean") return null;  // another shape
  return { frame: answer.frame, fullscreen: answer.fullscreen };     // nothing else passed on
}
