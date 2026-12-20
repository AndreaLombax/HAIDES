'use strict';
// `shell/host.js`: Node's word for the system, given as one of the two hosts' names; any word that is not the second
// host's is the first host's. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const { LINUX, MACOS, host, named } = require('../../host');                 // under test

test('named: the second host for darwin, the first for every other word', () => {
  // Catches: a system that is neither host (or an empty word) taken for the second one, so that today's behaviour
  // changes on it; or the second host's word not recognised.
  for (const [word, name] of [['linux', LINUX], ['darwin', MACOS], ['freebsd', LINUX], ['', LINUX]]) {
    assert.equal(named(word), name, word);                                   // one word is the second host's
  }
});

test('the two names are the backend\'s two names', () => {
  // Catches: the shell and the backend naming the hosts apart, so that one would pick a half the other does not.
  assert.deepEqual([LINUX, MACOS], ['linux', 'macos']);                      // as `ade/adapters/host.py` names them
});

test('host reads the process it is given', () => {
  // Catches: a host read from anywhere but the process's own word, so that a check could not force it.
  assert.equal(host({ platform: 'darwin' }), MACOS);                         // the second host
  assert.equal(host({ platform: 'linux' }), LINUX);                          // the first
  assert.equal(host(), named(process.platform));                             // this process, by default
});
