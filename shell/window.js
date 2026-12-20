'use strict';
/**
 * The page's ONE window, in two ages. FIRST: made once Electron is ready, before the backend's address, on the launch
 * page (`launch.js`), with no origin; SECOND: from the first address on, the page's origin (`main.js` sets it) and
 * today's behaviour. It is made at the kept size (`window_state.js`), in the kept ground (`backgroundColor`: the first
 * frame is already the right colour), in its frame (`frame.js`), fullscreen when it was left so, maximised then, and
 * shown at once in the same turn: never a frame at the wrong size. Guarded by `guard.js`; F11 is the shell's
 * (`fullscreen.js`, the first host only). The kept look the launch page is drawn from (its three colours, the bar, the
 * mark when one is kept) is handed to the page's preload as ONE added argument of its renderers
 * (`webPreferences.additionalArguments`, `--ade-kept=` and the look as JSON, `%`-escaped: `preload.js` reads it from
 * `process.argv` and gives it to the page as `adeHost.kept`), so that the page's first paint draws the launch page's
 * picture; it is fixed at the window's making (a reload paints the look of that making).
 *
 * Its title is the product's name, then the page's own when it is exactly one of three forms: the name; the name,
 * « · 1 needs you»; the name, « · », a number from 2 to 999, « need you». Every other title is cancelled (Chromium
 * would set an address as the title of a page with none). The window's title is what the desktop's switcher shows.
 *
 * Every listener of the window and of its contents is attached ONCE, here, and reads the origin at each event. With
 * none (the first age) a navigation is prevented, a new window refused, and no loss is watched: the launch page's own
 * load never reaches the reloader. A main-frame commit of another origin (the launch page again, on the second host)
 * is not the page's either.
 *
 * A page that is LOST is one of: the main frame's load failed (`did-fail-load`, an aborted load aside: a newer one
 * took its place); a main-frame navigation whose HTTP status, after the redirect, is not 2xx (a one-time code used
 * twice or older than 10 s answers 404 with a body, which Chromium shows as a page); the renderer gone outside the
 * quit; a FILE of the page that failed (a script or a style sheet of this window, `net::ERR_ABORTED`
 * aside, seen by the session's ONE `onErrorOccurred`; a network change fails the requests still waiting for a
 * connection, and a module that failed never loads, so the page never starts). Then `reloader` asks the backend for a
 * fresh address (5 s each) and loads it; three tries, then the message.
 *
 * A GOOD load, the one that starts the count of tries again, is a main-frame navigation that committed with 2xx and
 * then finished (`did-finish-load`) with no loss in between. One bit says whether the current load is good: set by the
 * 2xx commit, cleared by every loss; a file failure counts only while it is set, so the files of one load that fail
 * together are one loss. Electron 45.5.0 fires `did-finish-load` after a 404 page and after a refused main frame's
 * error page too (probed), which is why `did-finish-load` alone is never a good load.
 */
const frame = require('./frame');                                            // the frame's options
const fullscreen = require('./fullscreen');                                  // F11
const guard = require('./guard');                                            // what the page may do

const ABORTED = -3;                                                          // Chromium's ERR_ABORTED: superseded
const SIZE = { width: 1280, height: 800 };                                   // the look's smaller size, the default
const EVERY = '<all_urls>';                                                  // the files' watch: the origin read in it
const DOT = ' \u00b7 ';                                                      // between the name and the count
const ONE = '1 needs you';                                                   // the count of one
const MANY = / need you$/;                                                   // the count of more
const COUNT = /^[1-9][0-9]{0,2}$/;                                           // a whole number, 1 to 999, no leading 0
const TRIES = 3;                                                             // fresh addresses asked, at most
const FILES = new Set(['script', 'stylesheet']);                             // the page's files: the backend serves
                                                                             // only `.js`, `.mjs` and `.css` beside it
const SUPERSEDED = 'net::ERR_ABORTED';                                       // a newer load, or the window closed
const KEPT_SWITCH = '--ade-kept=';                                           // the same in preload.js

/**
 * Make the page's window, shown at once (nothing loaded yet: the caller loads the launch page).
 * @param {object} o what it needs
 * @param {function} o.BrowserWindow Electron's class (a check gives its own)
 * @param {string} o.title the product's name
 * @param {string} o.preload the bridge's script
 * @param {function(): ?string} o.origin reads the page's origin (none before the first address)
 * @param {function(string): Promise} o.openExternal the desktop's browser
 * @param {function(): boolean} o.isQuitting whether the app is ending
 * @param {function(string): void} o.onLost the page was lost: `failed`, `status`, `gone` or `files` (never once closed)
 * @param {function(): void} o.onLoaded a good load: committed 2xx, then finished with no loss
 * @param {string} [o.icon] the window's icon, a PNG (a package's; none from source)
 * @param {object} [o.kept] the kept state, its size already limited to the display (`window_state.js`; the defaults)
 * @param {string} [o.frame] `frame.OWN` or `frame.SYSTEM` (the system's when left out)
 * @param {string} [o.host] the host (`host.js`; none: the first): F11 is taken on the first only
 * @returns {object} the window
 */
function createWindow(o) {
  const kept = o.kept || { ...SIZE, ground: undefined, maximized: false, fullscreen: false };  // a window of today's
  const win = new o.BrowserWindow(windowOptions(o, kept));                   // shown below, in the same turn
  win.on('page-title-updated', (event, title) => { if (!titled(o.title, title)) event.preventDefault(); });  // the three forms
  if (kept.maximized && !kept.fullscreen) win.maximize();                    // maximised before its first frame
  win.show();                                                                // at once: the launch page, the ground
  const contents = win.webContents;                                          // the page
  guard.guardContents(contents, o.origin, { openExternal: o.openExternal }); // the origin read at each event
  fullscreen.watchKey(win, o.host);                                          // F11, before the page
  let good = false;                                                          // the current load is good so far
  let closed = false;                                                        // closed by the person: never lost after
  win.on('closed', () => { closed = true; });                                // whatever its page does then
  const watched = () => Boolean(o.origin()) && !closed;                      // the second age, the window open
  const lost = (why) => { if (watched()) { good = false; o.onLost(why); } };  // every loss clears it
  contents.on('did-fail-load', (event, code, description, url, isMainFrame) => {  // a load that failed
    if (isMainFrame && code !== ABORTED) lost('failed');                     // the page itself
  });
  contents.on('did-navigate', (event, url, status) => {                      // a main-frame navigation, committed
    if (!watched() || !guard.sameOrigin(url, o.origin())) return;            // the launch page: not the page's
    if (status >= 200 && status < 300) good = true;                          // the page: good until a loss
    else lost('status');                                                     // «not found» and the like
  });
  contents.on('did-finish-load', () => { if (good && watched()) o.onLoaded(); });  // a good load, finished
  contents.on('render-process-gone', () => {                                 // the renderer died
    if (!o.isQuitting()) lost('gone');                                       // not at the quit
  });
  watchFiles(contents, o.origin, () => { if (good) lost('files'); });        // one loss for the files of one load
  return win;                                                                // loaded by the caller
}

/**
 * @param {string} name the product's name
 * @param {*} title the page's title
 * @returns {boolean} one of the three forms: the name; the name and «1 needs you»; the name and «<n> need you», 2 to 999
 */
function titled(name, title) {
  if (typeof title !== 'string') return false;                               // nothing to show
  if (title === name || title === `${name}${DOT}${ONE}`) return true;        // the name, or one needs you
  if (!title.startsWith(`${name}${DOT}`) || !MANY.test(title)) return false; // another title
  const count = title.slice(name.length + DOT.length, -' need you'.length);  // between the two
  return COUNT.test(count) && Number(count) >= 2;                            // 2 to 999
}

/**
 * @param {object} o `createWindow`'s
 * @param {object} kept the kept state
 * @returns {object} the window's options: the kept size and ground, fullscreen when kept so, the frame's, hidden until
 *   `createWindow` shows it; the guard's preferences, and the kept look as the renderers' one added argument
 */
function windowOptions(o, kept) {
  const look = keptArgument(kept);                                           // for the page's first paint, or none
  return { width: kept.width, height: kept.height, title: o.title, show: false,  // shown in the same turn
    ...(kept.ground ? { backgroundColor: kept.ground } : {}),                // the first frame's colour
    ...(kept.fullscreen ? { fullscreen: true } : {}),                        // left in fullscreen
    ...frame.options(o.frame || frame.SYSTEM, kept),                         // no title bar, or the system's
    webPreferences: { ...guard.webPreferences(o.preload), ...(look ? { additionalArguments: [look] } : {}) },
    ...(o.icon ? { icon: o.icon } : {}) };                                   // the key only when given
}

/**
 * @param {object} kept the kept state (`window_state.js`: its colours already `#rrggbb`, its mark whole)
 * @returns {?string} the kept look as the preload reads it: `--ade-kept=` and `{ground, accent, dim, bar, mark?}` as
 *   JSON, `%`-escaped (letters, digits and `%` on the command line); none with no kept ground (a window of today's)
 */
function keptArgument(kept) {
  if (!kept.ground) return null;                                             // nothing kept to hand over
  const look = { ground: kept.ground, accent: kept.accent, dim: kept.dim, bar: kept.bar,
    ...(kept.mark ? { mark: kept.mark } : {}) };                             // the launch page's own fields
  return `${KEPT_SWITCH}${encodeURIComponent(JSON.stringify(look))}`;       // one argument
}

/**
 * The page's files that failed, from the window's session (the default one): its ONE `onErrorOccurred` listener (a
 * second would replace it: probed on Electron 45.5.0), set at the window's making, before the origin is known, so its
 * filter is every address and the origin is read at each request: only the page's origin counts. A request counts
 * when it is this window's (a window closed with a request in flight gives none), of the page's origin, a script or a
 * style sheet (a command answers `{ok: false}` and a socket that closes is said by the page: neither is a file), and
 * not superseded.
 * @param {object} contents the window's web contents
 * @param {function(): ?string} origin reads the page's origin (none yet: nothing counts)
 * @param {function(): void} onFailed a file of the page failed
 */
function watchFiles(contents, origin, onFailed) {
  const id = contents.id;                                                    // this window's, read once
  contents.session.webRequest.onErrorOccurred({ urls: [EVERY] }, (details) => {  // a request that failed
    if (details.webContentsId !== id || !FILES.has(details.resourceType)) return;  // not a file of this page
    const page = origin();                                                   // the origin, or none yet
    if (!page || !guard.sameOrigin(details.url, page)) return;               // not the page's own
    if (details.error !== SUPERSEDED) onFailed();                            // a file the page will not get
  });
}

/**
 * The tries to load a lost page again: each asks the backend for a fresh address and loads it; an answer that does
 * not come counts as a try; after three, `giveUp`. A good load starts the count again.
 * @param {{ask: function(): Promise<?string>, load: function(string): void, giveUp: function(number): void}} o
 * @returns {{lost: function(): Promise<void>, loaded: function(): void}} told by the window
 */
function reloader(o) {
  let tries = 0;                                                             // asked since the last good load
  let busy = null;                                                           // a question under way
  let over = false;                                                          // given up
  const lost = async () => {                                                 // one loss, or one under way
    while (tries < TRIES) {                                                  // a try left
      tries += 1;                                                            // counted
      const url = await o.ask();                                             // a fresh address, or none in 5 s
      if (url) return o.load(url);                                           // loaded: its own events tell the rest
    }
    over = true;                                                             // no try left
    o.giveUp(tries);                                                         // the message
  };
  return {
    lost: () => {                                                            // the window lost its page
      if (over) return Promise.resolve();                                    // the message is up
      if (!busy) busy = lost().finally(() => { busy = null; });              // one question at a time
      return busy;                                                           // for the check
    },
    loaded: () => { tries = 0; },                                            // a good load
  };
}

module.exports = { ABORTED, KEPT_SWITCH, SIZE, TRIES, createWindow, keptArgument, reloader, titled };  // read by
                                                                             // main.js and the checks
