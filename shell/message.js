'use strict';
/**
 * The plain message window: one sentence of `words.js` (and the backend's last lines) in a small window of its own,
 * shown only once Electron is ready (before `ready`, Electron on Linux writes a message box to standard error and
 * shows nothing), closed by the person with the window's own frame. It holds no script and loads nothing: its page is
 * the text itself, escaped, in a `data:` address that allows no script and no request. One at a time.
 *
 * A second launch of the app brings it forward when it is up (`bringForward`).
 */

const SIZE = { width: 560, height: 280 };                                    // a few lines of text
const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', '\'': '&#39;' };  // text, never markup
const POLICY = 'default-src \'none\'; style-src \'unsafe-inline\'';         // no script, no request of any kind
const STYLE = 'body{font:14px/1.45 sans-serif;margin:20px;white-space:pre-wrap;overflow-wrap:anywhere}';  // plain

let current = null;                                                          // the window, while it is up

/**
 * @param {*} text any text (the backend's last lines among it)
 * @returns {string} it as text in a page, never markup: `&`, `<`, `>`, `"` and `'` escaped
 */
function escaped(text) {
  return String(text).replace(/[&<>"']/g, (c) => ESCAPES[c]);               // every character as itself
}

/**
 * The page of a message: the text escaped, under a policy that allows no script and no request.
 * @param {string} text the message
 * @returns {string} a `data:` address
 */
function page(text) {
  const body = escaped(text);                                                // every character as itself
  const html = `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${POLICY}">`
    + `<style>${STYLE}</style><body>${body}</body>`;                         // the whole page
  return `data:text/html;charset=utf-8,${encodeURIComponent(html)}`;         // loaded from memory
}

/**
 * Show a message once the app is ready, and wait until the person closes it.
 * @param {{app: object, BrowserWindow: function}} electron Electron's two parts (a check gives fakes)
 * @param {string} title the window's title (the product's name)
 * @param {string} text the message
 * @returns {Promise<void>} once the window is closed
 */
async function show(electron, title, text) {
  await electron.app.whenReady();                                            // before ready nothing can be shown
  const win = new electron.BrowserWindow({                                   // a small window of its own
    ...SIZE, title, autoHideMenuBar: true,                                   // no menu bar
    webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false, javascript: false, spellcheck: false },
  });
  current = win;                                                             // brought forward by a second launch
  win.on('page-title-updated', (event) => event.preventDefault());           // the product's name stays
  win.webContents.on('will-navigate', (event) => event.preventDefault());    // it goes nowhere
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));          // and opens nothing
  const closed = new Promise((done) => win.on('closed', done));              // the person closed it
  win.loadURL(page(text)).catch(() => {});                                   // its own text; a failure leaves it blank
  await closed;                                                              // until then
  if (current === win) current = null;                                       // gone
}

/**
 * Bring the message forward when one is up.
 * @returns {boolean} whether one was up
 */
function bringForward() {
  if (!current || current.isDestroyed()) return false;                       // none
  if (current.isMinimized()) current.restore();                              // out of the dock
  current.show();                                                            // shown
  current.focus();                                                           // in front
  return true;                                                               // it was up
}

module.exports = { POLICY, bringForward, escaped, page, show };              // read by main.js, launch.js, the checks
