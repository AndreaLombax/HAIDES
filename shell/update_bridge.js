'use strict';
/**
 * The update bridge's main-process half, as `folder.js` holds the folder dialog's: the two handlers
 * of `adeHost.checkForUpdates(onEvent)` and `adeHost.installUpdate()` (the page's half is `preload.js`), installed with
 * `ipcMain.handle` when the window is made. They take NO argument (any given is ignored: the page cannot steer the
 * feed or name a file), read the sender's frame at once (it may be null later) and answer only the page's origin
 * (`guard.sameOrigin`). The install's progress, `{percent}`, is sent on the event channel to the page that asked the
 * latest check, never to one that is gone. What they answer is `updates.js`'s.
 */
const { sameOrigin } = require('./guard');                                   // the one origin compare
const words = require('./words');                                            // the refusal's words

const CHECK_CHANNEL = 'ade-host:check-for-updates';                          // the same in preload.js
const INSTALL_CHANNEL = 'ade-host:install-update';                           // the same in preload.js
const EVENT_CHANNEL = 'ade-host:update-event';                               // the same in preload.js

/**
 * Install the two handlers.
 * @param {object} o what they need
 * @param {{handle: function}} o.ipcMain Electron's `ipcMain` (a check gives its own)
 * @param {string} o.origin the page's origin
 * @param {{check: function, install: function}} o.updates `updates.create`'s answer
 */
function install(o) {
  o.ipcMain.handle(CHECK_CHANNEL, (event) => {                               // `checkForUpdates`; arguments ignored
    if (!own(event, o.origin)) return refused();                             // not the page
    const sender = event.sender;                                             // the page that asked
    return o.updates.check((data) => tell(sender, data));                    // its progress goes back there only
  });
  o.ipcMain.handle(INSTALL_CHANNEL, (event) => {                             // `installUpdate`; arguments ignored
    if (!own(event, o.origin)) return refused();                             // not the page
    return o.updates.install();                                              // `updates.js` decides the rest
  });
}

/**
 * @param {object} event the call's event
 * @param {string} origin the page's origin
 * @returns {boolean} its frame, read at once, is there and of the page's origin
 */
function own(event, origin) {
  const frame = event.senderFrame;                                           // read at once: null later
  return Boolean(frame) && sameOrigin(frame.url, origin);                    // the page's own
}

/** @returns {Promise<{state: string, error: string}>} the answer to another origin */
function refused() {
  return Promise.resolve({ state: 'error', error: words.UPDATE_REFUSED });   // nothing asked
}

/** @param {object} sender the page's web contents @param {object} data `{percent}`: sent while the page lives */
function tell(sender, data) {
  try {
    if (sender && !sender.isDestroyed()) sender.send(EVENT_CHANNEL, data);   // never to a page that is gone
  } catch (error) { /* gone between the two calls */ }
}

module.exports = { CHECK_CHANNEL, EVENT_CHANNEL, INSTALL_CHANNEL, install };  // read by main.js and the checks
