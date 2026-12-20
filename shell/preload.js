'use strict';
/**
 * The bridge between the page and the shell: a self-contained classic script, run by Electron in the page's sandbox
 * before the page (a sandboxed preload loads `electron` and nothing else, so each channel's name is written here AND
 * in the main process's module, `folder.js` or `update_bridge.js`; a check reads both). It exposes ONE object to the
 * page, `adeHost` (not `shell`: the page's `shell` is its drawer), with exactly seven calls and one value:
 * - `chooseFolder(start)`, the desktop's folder dialog, answered `{path}` (null: cancelled) or `{error}`;
 * - `checkForUpdates(onEvent)`, answered `{state}` (`off`, `none`, `available` with `version`, `error`
 *   with `error`, `installed` with `version`); `onEvent` is the ONE listener kept (a new check replaces it) for the
 *   install's `{percent}`;
 * - `installUpdate()`, answered `{state}` (`error`, `page` with `url`, `installed` with `version`);
 * - `windowState()`, answered `{frame, fullscreen}` (`window_bridge.js`, as the four below);
 * - `toggleFullscreen()`, answered the state asked for (true: fullscreen);
 * - `look({ground, accent, dim, bar, mark?})`, answered whether everything given was kept: only those fields, as plain
 *   values, are sent; the mark as `{x, y, size}` and its viewport's `w` and `h` when the page gave them;
 * - `onWindow(callback)`: the ONE listener kept (a later call replaces it) of the window's changes, called with a plain
 *   `{frame, fullscreen}`, never the event.
 * - `kept`: the look the window was made with, the one its launch page was drawn from (`window.js` hands it as the
 *   renderers' one added argument, `--ade-kept=`, read here from the sandbox's `process.argv`), passed through the same
 *   `plain` as `look` and frozen: `{ground, accent, dim, bar, mark?}`; absent with no argument or an unreadable one.
 *   The page's first paint draws the launch page's picture from it (`ade/web/js/first_paint.js`).
 * The update calls and the toggle send no argument of the page's (the feed and the file are not the page's to name).
 * Nothing of Electron or Node reaches the page.
 */
const { contextBridge, ipcRenderer } = require('electron');                  // the only module a sandboxed preload has

const CHANNEL = 'ade-host:choose-folder';                                    // the same in folder.js
const CHECK_CHANNEL = 'ade-host:check-for-updates';                          // the same in update_bridge.js
const INSTALL_CHANNEL = 'ade-host:install-update';                           // the same in update_bridge.js
const EVENT_CHANNEL = 'ade-host:update-event';                               // the same in update_bridge.js
const STATE_CHANNEL = 'ade-host:window-state';                               // the same in window_bridge.js
const TOGGLE_CHANNEL = 'ade-host:toggle-fullscreen';                         // the same in window_bridge.js
const LOOK_CHANNEL = 'ade-host:look';                                        // the same in window_bridge.js
const WINDOW_CHANNEL = 'ade-host:window-event';                              // the same in window_bridge.js
const KEPT_SWITCH = '--ade-kept=';                                           // the same in window.js

let listener = null;                                                         // the latest check's, alone
let hearing = false;                                                         // the event channel heard once
let watcher = null;                                                          // the page's window listener, alone
let watching = false;                                                        // the window's channel heard once

/** Hear the install's progress once, handing the percent alone to the latest check's listener. */
function hear() {
  if (hearing) return;                                                       // once for the page's life
  hearing = true;                                                            // from now on
  ipcRenderer.on(EVENT_CHANNEL, (event, data) => {                           // the main process's progress
    if (!listener) return;                                                   // no check asked for it
    try { listener({ percent: Number(data && data.percent) || 0 }); } catch (error) { /* the page's own fault */ }
  });
}

/** Hear the window's changes once, handing a plain `{frame, fullscreen}` to the page's one listener. */
function watch() {
  if (watching) return;                                                      // once for the page's life
  watching = true;                                                           // from now on
  ipcRenderer.on(WINDOW_CHANNEL, (event, data) => {                          // the main process's change
    if (!watcher) return;                                                    // nobody asked
    const told = { frame: String(data && data.frame), fullscreen: Boolean(data && data.fullscreen) };  // plain
    try { watcher(told); } catch (error) { /* the page's own fault */ }
  });
}

/** @param {*} v what the page gave `look`, or the window's kept look @returns {object} only the five fields, as plain
 *  values */
function plain(v) {
  const o = v && typeof v === 'object' ? v : {};                             // an object, or nothing
  const m = o.mark && typeof o.mark === 'object' ? { x: o.mark.x, y: o.mark.y, size: o.mark.size } : undefined;
  if (m) for (const key of ['w', 'h']) if (o.mark[key] !== undefined) m[key] = o.mark[key];  // its viewport, if given
  return { ground: o.ground, accent: o.accent, dim: o.dim, bar: o.bar, ...(m ? { mark: m } : {}) };  // checked there
}

/**
 * @returns {?object} the window's kept look from its added argument, through `plain`, frozen; null with no argument, an
 *   unreadable one, or no `process` (a check's context)
 */
function keptLook() {
  const argv = typeof process === 'object' && process && Array.isArray(process.argv) ? process.argv : [];  // the sandbox's
  const arg = argv.find((a) => typeof a === 'string' && a.startsWith(KEPT_SWITCH));  // the window's one
  if (!arg) return null;                                                     // a window made without it
  try {
    const look = plain(JSON.parse(decodeURIComponent(arg.slice(KEPT_SWITCH.length))));  // only the five fields
    if (look.mark) Object.freeze(look.mark);                                 // the rectangle, as given
    return Object.freeze(look);                                              // a value, never changed
  } catch (error) {
    return null;                                                             // unreadable: none
  }
}

const kept = keptLook();                                                     // read once, before the page

contextBridge.exposeInMainWorld('adeHost', {                                 // the page's one way to the shell
  chooseFolder: (start) => ipcRenderer.invoke(CHANNEL, typeof start === 'string' ? start : ''),  // text only
  checkForUpdates: (onEvent) => {                                            // the feed, asked once
    listener = typeof onEvent === 'function' ? onEvent : null;               // the one listener
    hear();                                                                  // the progress channel
    return ipcRenderer.invoke(CHECK_CHANNEL);                                // no argument of the page's
  },
  installUpdate: () => ipcRenderer.invoke(INSTALL_CHANNEL),                  // no argument of the page's
  windowState: () => ipcRenderer.invoke(STATE_CHANNEL),                      // `{frame, fullscreen}`
  toggleFullscreen: () => ipcRenderer.invoke(TOGGLE_CHANNEL),                // no argument of the page's
  look: (values) => ipcRenderer.invoke(LOOK_CHANNEL, plain(values)),         // the five fields alone
  onWindow: (callback) => {                                                  // the window's changes
    watcher = typeof callback === 'function' ? callback : null;              // the one listener
    watch();                                                                 // the window's channel
  },
  ...(kept ? { kept } : {}),                                                 // the launch page's look, when handed
});
