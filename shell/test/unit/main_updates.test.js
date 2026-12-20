'use strict';
// `shell/main.js`'s wiring of the update: the two handlers come with the window, for its origin, as
// the folder dialog's does; from source a check answers `off` (nothing loaded, nothing asked). Over the faked Electron
// of `electron_fakes.js`. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const main = require('../../main');                                          // under test
const updateBridge = require('../../update_bridge');                         // the two channels
const updates = require('../../updates');                                    // its `create`, recorded by one check
const words = require('../../words');                                        // the refusal's words
const { FakeApp, FakeSession, fakeWindowClass } = require('./electron_fakes');  // Electron's stand-ins
const { FakeChild, fakeSpawn } = require('./fakes');                         // the child's

const GOOD = 'http://127.0.0.1:41234/one-time-code';                         // the backend's first address
const ROOT = require('node:path').join(__dirname, '..', '..', '..');         // product.json there, no feed file
const settle = async () => { for (let i = 0; i < 5; i += 1) await new Promise((d) => setImmediate(d)); };

/** A start over fakes, packaged or not; the handlers `ipcMain.handle` was given. */
function rig({ packaged = false } = {}) {
  const calls = [];                                                          // every call, in order
  const app = new FakeApp({ calls, packaged });                              // recorded
  const child = new FakeChild();                                             // the backend
  const handlers = {};                                                       // `ipcMain.handle`'s
  const d = { app, BrowserWindow: fakeWindowClass(calls), Menu: { setApplicationMenu: () => {} },
    ipcMain: { handle: (channel, fn) => { handlers[channel] = fn; } }, dialog: { showOpenDialog: () => new Promise(() => {}) },
    session: { defaultSession: new FakeSession(calls) }, shell: { openExternal: () => Promise.resolve() },
    env: { HOME: '/home/made', ADE_SHELL_BACKEND: '["/made/up/backend"]' }, resourcesPath: ROOT,
    spawn: fakeSpawn(child), stderr: { write: () => {} },
    paths: { appFolders: (e, slug) => ({ app: `/data/${slug}`, shell: `/data/${slug}/shell` }), makeFolders: () => {} },
    exists: () => false };                                                   // no packaged icon: a run from source
  main.start(d);                                                             // the start
  return { app, child, handlers };                                           // for the check
}

test('the update\'s two handlers come with the window, not before', async () => {
  // Catches: a bridge with no handler (the page's call would hang), or one installed before the page's origin is known.
  const { app, child, handlers } = rig();                                    // started
  assert.deepEqual(Object.keys(handlers), []);                               // nothing before the window
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // made
  assert.ok(updateBridge.CHECK_CHANNEL in handlers && updateBridge.INSTALL_CHANNEL in handlers, Object.keys(handlers).join());
});

test('from source a check answers off and an install says no update was found; another origin is refused', async () => {
  // Catches: the run from source (a development window, the checks) asking a feed, or a handler open to any origin.
  for (const packaged of [false, true]) {                                    // from source; packaged with no feed
    const { app, child, handlers } = rig({ packaged });                      // started
    app.readyNow();                                                          // ready
    child.out(`ADDRESS ${GOOD}\n`);                                          // the load
    await settle();                                                          // made
    const own = { senderFrame: { url: `${GOOD}/` }, sender: { isDestroyed: () => false, send: () => {} } };
    assert.deepEqual(await handlers[updateBridge.CHECK_CHANNEL](own), { state: 'off' }, String(packaged));
    assert.deepEqual(await handlers[updateBridge.INSTALL_CHANNEL](own), { state: 'error', error: words.UPDATE_NOT_CHECKED });
    const other = { senderFrame: { url: 'http://127.0.0.1:9/' }, sender: own.sender };  // another origin
    assert.deepEqual(await handlers[updateBridge.CHECK_CHANNEL](other), { state: 'error', error: words.UPDATE_REFUSED });
  }
});

test('the updates are given the product\'s home page and its repository, as product.json writes them', async (t) => {
  // Catches: the install's page path given only the home page, so a deb or rpm never reaches the repository's release.
  const given = [];                                                          // each `updates.create`'s options
  const real = updates.create;                                               // put back after the check
  updates.create = (o) => { given.push(o); return real(o); };                // recorded, then made as before
  t.after(() => { updates.create = real; });                                 // never left patched
  const { app, child } = rig();                                              // started from the repository's root
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // made
  const product = JSON.parse(require('node:fs').readFileSync(require('node:path').join(ROOT, 'product.json'), 'utf8'));
  assert.deepEqual(given.map((o) => [o.homepage, o.repository]), [[product.homepage, product.repository]]);
});
