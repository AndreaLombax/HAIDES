'use strict';
// `shell/fullscreen.js`: F11 alone, a key down, not held, is the shell's on the first host; the toggle asks the other
// state and answers it. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fullscreen = require('../../fullscreen');                              // under test
const { fakeEvent, fakeWindowClass } = require('./electron_fakes');          // Electron's stand-ins

const F11 = { type: 'keyDown', key: 'F11', control: false, shift: false, alt: false, meta: false, isAutoRepeat: false };

/** A window over fakes with the key watched on `host`; `press(input)` fires it and answers whether it was prevented. */
function rig(host) {
  const win = new (fakeWindowClass([]))({});                                 // a living window
  fullscreen.watchKey(win, host);                                            // watched
  const press = (input) => { const e = fakeEvent(); win.webContents.emit('before-input-event', e, input); return e.prevented; };
  return { win, press };                                                     // for the check
}

test('F11 alone, a key down: prevented and toggled, in then out', () => {
  // Catches: a key that reaches the page (and a program in its terminal) as well as toggling, or no way into fullscreen.
  const { win, press } = rig('linux');                                       // the first host
  assert.equal(press(F11), true);                                            // never the page's
  assert.equal(win.fullscreen, true);                                        // in
  assert.equal(press(F11), true);                                            // again
  assert.deepEqual(win.asked, ['fullscreen:true', 'fullscreen:false']);      // then out
});

test('with a modifier, a key up, a key held, another key, or Esc: untouched', () => {
  // Catches: the shell taking keys that are the terminal's (Ctrl+F11, Esc in an editor), or a held key flickering.
  const { win, press } = rig();                                              // no host: the first
  const others = [{ ...F11, control: true }, { ...F11, shift: true }, { ...F11, alt: true }, { ...F11, meta: true },
    { ...F11, type: 'keyUp' }, { ...F11, isAutoRepeat: true }, { ...F11, key: 'F10' }, { ...F11, key: 'Escape' }];
  for (const input of others) assert.equal(press(input), false, JSON.stringify(input));  // the page's
  assert.deepEqual(win.asked, []);                                           // nothing asked of the window
});

test('on the second host F11 is untouched', () => {
  // Catches: the first host's key taken where its keys are a later piece's.
  const { win, press } = rig('macos');                                       // the second host
  assert.equal(press(F11), false);                                           // the page's
  assert.deepEqual(win.asked, []);                                           // nothing asked
});

test('the toggle answers the state it asked for, the opposite of isFullScreen() before', () => {
  // Catches: an answer read back at once (the window may not have moved yet), the page then told the wrong state.
  const win = new (fakeWindowClass([]))({});                                 // not fullscreen
  win.setFullScreen = (on) => { win.asked.push(`fullscreen:${on}`); };       // a window slow to move
  assert.equal(fullscreen.toggle(win), true);                                // asked for fullscreen
  assert.equal(fullscreen.toggle(win), true);                                // still not there: asked again
  assert.deepEqual(win.asked, ['fullscreen:true', 'fullscreen:true']);       // the opposite of what it was each time
  assert.deepEqual([fullscreen.isKey(F11), fullscreen.isKey(null)], [true, false]);  // the key, and nothing
});
