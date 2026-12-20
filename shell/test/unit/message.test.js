'use strict';
// `shell/message.js`: the plain message window. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const message = require('../../message');                                    // under test
const { FakeApp, fakeEvent, fakeWindowClass } = require('./electron_fakes');  // Electron's stand-ins

const settle = () => new Promise((done) => setImmediate(done));             // promises run

test('the page is the text escaped, under a policy with no script and no request', () => {
  // Catches: a backend's line read as markup or script in the message window.
  const html = decodeURIComponent(message.page('<script>alert(1)</script> & "x"').split(',').slice(1).join(','));
  assert.ok(html.includes('&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;x&quot;'));  // as text
  assert.ok(!html.includes('<script>'));                                     // no markup of its own
  assert.ok(html.includes('default-src \'none\''));                          // no request, no script
});

test('nothing is shown before ready; then one window that goes nowhere; closed, the promise resolves', async () => {
  // Catches: a message shown before ready (Electron on Linux would print it to standard error and show nothing).
  const calls = [];                                                          // the order
  const app = new FakeApp({ calls });                                        // not ready yet
  const BrowserWindow = fakeWindowClass(calls);                              // recorded
  let done = false;                                                          // the promise's end
  message.show({ app, BrowserWindow }, 'Made', 'it failed').then(() => { done = true; });
  await settle();                                                            // waiting for ready
  assert.equal(BrowserWindow.made.length, 0);                                // nothing yet
  app.readyNow();                                                            // ready
  await settle();                                                            // shown
  const win = BrowserWindow.made[0];                                         // the one window
  assert.equal(win.options.title, 'Made');                                   // the product's name
  assert.deepEqual([win.options.webPreferences.sandbox, win.options.webPreferences.javascript], [true, false]);
  const nav = fakeEvent();                                                   // a navigation
  win.webContents.emit('will-navigate', nav);                                // asked
  assert.equal(nav.prevented, true);                                         // refused
  assert.deepEqual(win.webContents.openHandler({ url: 'https://x.example/' }), { action: 'deny' });
  assert.equal(message.bringForward(), true);                                // a second launch brings it forward
  assert.deepEqual(win.asked, ['show', 'focus']);                            // shown, in front
  win.close();                                                               // the person closes it
  await settle();                                                            // resolved
  assert.equal(done, true);                                                  // the app may end
  assert.equal(message.bringForward(), false);                               // none is up any more
});
