'use strict';
// `shell/updates.js`, the feed's address: the library is loaded only for a generic provider whose one url is
// `https:`, or the loopback form a test build writes; anything else answers `error` and loads nothing. The
// feed file's text comes from the rig (`update_fakes.js`); the real `electron-updater` is never loaded. Each test's
// first comment line says what it would catch. Expected values are written out here.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const updates = require('../../updates');                                    // under test
const words = require('../../words');                                        // the words said
const { FEED, rig } = require('./update_fakes');                             // the stand-ins

const REFUSED = { state: 'error', error: words.UPDATE_UNREACHABLE };         // the module's existing error answer

/** @param {string} url the url line's value @returns {string} a generic provider's feed file with it */
function generic(url) {
  return `provider: generic\nurl: ${url}\nupdaterCacheDirName: ade-updater\n`;  // as the build writes one
}

test('a plain-http feed answers error and loads no library', async () => {
  // Catches: an update fetched over plain http (no signature: whoever is on the way serves the next start's code).
  const { o, lib } = rig({ feed: generic('http://example.invalid/') });     // a real host, plain http
  assert.deepEqual(await updates.create(o).check(), REFUSED);                // refused
  assert.equal(lib.loads, 0);                                                // never loaded
});

test('an https feed and the loopback test form load the library; the resources\' feed file is the one read', async () => {
  // Catches: the two forms a release and a test build carry refused (no update could ever be found), or a feed
  // read from somewhere else than the read-only resources.
  for (const url of ['https://releases.example.org/ade/', "'https://releases.example.org/ade/'", 'http://127.0.0.1:47431/',
    'http://127.0.0.1:65535/feed/latest/']) {
    const { o, lib, reads } = rig({ feed: generic(url) });                   // accepted forms
    assert.deepEqual(await updates.create(o).check(), { state: 'available', version: '0.1.1' }, url);
    assert.equal(lib.loads, 1, url);                                         // loaded once
    assert.deepEqual(reads, [[FEED, 'utf8']], url);                          // the resources' copy, as text
  }
});

test('every other address or form of the feed file answers error and loads no library', async () => {
  // Catches: a loose reading that lets through another loopback name, a query, a port of another form, another
  // scheme, credentials, another provider, a url given twice or nested, a comment after it, or no url at all.
  const texts = [
    generic('http://127.0.0.1:47431/feed?x=1'), generic('http://localhost:47431/'), generic('http://127.0.0.1/'),
    generic('http://127.0.0.1:0/'), generic('http://127.0.0.1:65536/'), generic('http://127.0.0.10:80/'),
    generic('ftp://releases.example.org/'), generic('https://user:secret@releases.example.org/'),
    generic('https://releases.example.org/ #a comment'), generic('"https://releases.example.org/\\u0041"'),
    'provider: github\nurl: https://releases.example.org/ade/\n',            // another provider
    'provider: generic\nupdaterCacheDirName: ade-updater\n',                // no url
    `${generic('https://releases.example.org/ade/')}url: http://example.invalid/\n`,  // a second url
    'provider: generic\npublish:\n  url: https://releases.example.org/ade/\n',  // nested, not the provider's
    '{provider: generic, url: https://releases.example.org/ade/}\n', '',     // a flow mapping; an empty file
  ];
  for (const text of texts) {                                                // each on a shell of its own
    const { o, lib } = rig({ feed: text });                                  // that feed file
    assert.deepEqual(await updates.create(o).check(), REFUSED, text);        // refused
    assert.equal(lib.loads, 0, text);                                        // never loaded
  }
});

test('a feed file that exists but cannot be read answers error and loads no library', async () => {
  // Catches: an unreadable feed taken as a pass (the library would then read it on its own terms).
  const { o, lib } = rig({ feed: null });                                    // the read throws
  assert.deepEqual(await updates.create(o).check(), REFUSED);                // refused
  assert.equal(lib.loads, 0);                                                // never loaded
});

test('the rule alone: feedAccepted', () => {
  // Catches: the rule exported for main.js and the checks drifting from what the check applies.
  assert.equal(updates.feedAccepted(generic('https://releases.example.org/ade/')), true);  // a release's
  assert.equal(updates.feedAccepted(generic('http://127.0.0.1:1/')), true);  // a test build's, the lowest port
  assert.equal(updates.feedAccepted(generic('http://example.invalid/')), false);  // plain http elsewhere
  assert.equal(updates.feedAccepted(''), false);                             // nothing
});
