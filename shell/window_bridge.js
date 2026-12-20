'use strict';
/**
 * The window's side of the bridge, as `folder.js` and `update_bridge.js` hold theirs (the page's half is `preload.js`;
 * each channel's name is written in both, and a check reads both):
 * - `adeHost.windowState()` answers `{frame, fullscreen}`;
 * - `adeHost.toggleFullscreen()` asks the window for the other state and answers the state ASKED for (what the window
 *   then did is told by its two events);
 * - `adeHost.look({ground, accent, dim, bar, mark?})` keeps what is valid (`window_keep.js`: each colour `#rrggbb`, the
 *   bar 24 to 96, the mark inside its own viewport `w` x `h`, or inside the window when it has none; a mark left out or
 *   refused leaves the kept one), repaints the window's overlay and ground (`frame.js`), and answers whether
 *   everything given was kept;
 * - the window's `enter-full-screen` and `leave-full-screen` are sent to the page as `{frame, fullscreen}`.
 * The three handlers are installed ONCE, at the first address, and read the sender's frame at once (it may be null
 * later): only the page's origin is answered (`guard.sameOrigin`; a `data:` frame's origin is `"null"`, so the launch
 * page is refused too). The events are sent only to contents of the page's origin.
 */
const frame = require('./frame');                                            // the repaint
const fullscreen = require('./fullscreen');                                  // the toggle
const { sameOrigin } = require('./guard');                                   // the one origin compare

const STATE_CHANNEL = 'ade-host:window-state';                               // the same in preload.js
const TOGGLE_CHANNEL = 'ade-host:toggle-fullscreen';                         // the same in preload.js
const LOOK_CHANNEL = 'ade-host:look';                                        // the same in preload.js
const WINDOW_CHANNEL = 'ade-host:window-event';                              // the same in preload.js

/**
 * Install the three handlers.
 * @param {object} o what they need
 * @param {{handle: function}} o.ipcMain Electron's `ipcMain` (a check gives its own)
 * @param {string} o.origin the page's origin
 * @param {function(): ?object} o.window the page's window now (a closed one is made again on the second host)
 * @param {function(): ?object} o.keeper that window's keeper (`window_keep.keep`'s)
 * @param {string} o.frame `frame.OWN` or `frame.SYSTEM`
 */
function install(o) {
  o.ipcMain.handle(STATE_CHANNEL, (event) => {                               // `windowState()`
    const win = asking(event, o);                                            // the page's window, or none
    return win ? { frame: o.frame, fullscreen: win.isFullScreen() } : null;  // refused: nothing said
  });
  o.ipcMain.handle(TOGGLE_CHANNEL, (event) => {                              // `toggleFullscreen()`; arguments ignored
    const win = asking(event, o);                                            // the page's window, or none
    return win ? fullscreen.toggle(win) : false;                             // the state asked for
  });
  o.ipcMain.handle(LOOK_CHANNEL, (event, values) => {                        // `look(values)`
    const win = asking(event, o);                                            // the page's window, or none
    const keeper = win ? o.keeper() : null;                                  // what it keeps
    if (!keeper) return false;                                               // refused: nothing kept
    const kept = keeper.look(values);                                        // each valid value kept
    frame.repaint(win, o.frame, keeper.state());                             // the overlay and the ground, now
    return kept;                                                             // everything given was kept, or not
  });
}

/**
 * @param {object} event the call's event
 * @param {object} o `install`'s
 * @returns {?object} the page's window when the sender's frame, read at once, is of the page's origin
 */
function asking(event, o) {
  const sender = event.senderFrame;                                          // read at once: null later
  if (!sender || !sameOrigin(sender.url, o.origin)) return null;             // not the page
  const win = o.window();                                                    // the window now
  return win && !win.isDestroyed() ? win : null;                             // one that lives
}

/**
 * Tell the page of a window each change of its fullscreen, attached once at the window's making.
 * @param {object} win the window
 * @param {{frame: string, origin: function(): ?string}} o its frame, and a way to read the page's origin
 */
function tell(win, o) {
  const send = (state) => {                                                  // one change
    try {
      const contents = win.webContents;                                      // the page, or the launch page
      const page = o.origin();                                               // none before the address
      if (page && !contents.isDestroyed() && sameOrigin(contents.getURL(), page)) {  // the page's own
        contents.send(WINDOW_CHANNEL, { frame: o.frame, fullscreen: state }); // a plain object, never the event
      }
    } catch (error) { /* the window went between the two calls */ }
  };
  win.on('enter-full-screen', () => send(true));                             // in
  win.on('leave-full-screen', () => send(false));                            // out
}

module.exports = { LOOK_CHANNEL, STATE_CHANNEL, TOGGLE_CHANNEL, WINDOW_CHANNEL, install, tell };  // main.js, the checks
