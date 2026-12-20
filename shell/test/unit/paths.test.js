'use strict';
// `shell/paths.js`: the app's folders by the backend's rule, made 0o700. Each test's first comment line says what it
// would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the folders made
const os = require('node:os');                                               // a temporary folder
const path = require('node:path');                                           // joined
const { appFolders, makeFolders } = require('../../paths');                  // under test
const { LINUX, MACOS } = require('../../host');                              // the two hosts' names

const account = () => '/account/home';                                       // the password database's home
const SHARED = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', '..', 'tests', 'fixtures', 'app_folders.json'),
  'utf8'));                                                                  // the cases the backend's check runs too
const unread = () => { throw new Error('the account was read'); };          // every shared case gives an absolute HOME

test('the backend\'s own cases: `app` is the backend\'s data folder, `shell` inside it', () => {
  // Catches: the shell's copy of the folders' rule parting from the backend's (`ade/adapters/env.py`): the window's
  // files, its lock and its logs would land where the backend never looks.
  const cases = SHARED.cases.filter((one) => one.host === 'linux');          // today's host
  assert.ok(cases.length >= 3);                                              // the three kinds of environment
  for (const c of cases) {                                                   // each made-up home and environment
    assert.deepEqual(appFolders(c.environ, SHARED.slug, unread),
      { app: c.want.data, shell: path.join(c.want.data, 'shell') }, c.name); // the backend's data folder
  }
});

test('the second host\'s cases: the application support folder, no XDG variable read', () => {
  // Catches: the shell's second-host folder parting from the backend's (`ade/adapters/macos/env.py`), or an XDG
  // variable read on a host whose convention has none.
  const cases = SHARED.cases.filter((one) => one.host === MACOS);            // the second host
  assert.ok(cases.length >= 2);                                              // with and without the variables
  for (const c of cases) {                                                   // each made-up home and environment
    assert.deepEqual(appFolders(c.environ, SHARED.slug, unread, MACOS),
      { app: c.want.data, shell: path.join(c.want.data, 'shell') }, c.name); // the backend's data folder there
  }
  assert.deepEqual(appFolders({ HOME: '/h' }, 'made', unread, LINUX), appFolders({ HOME: '/h' }, 'made', unread));  // none: first
});

test('a relative XDG_DATA_HOME does not count; an absolute one does', () => {
  // Catches: a shell that puts Electron's files where the backend would never look (the backend ignores it).
  assert.deepEqual(appFolders({ HOME: '/h', XDG_DATA_HOME: 'rel/data' }, 'made', account),
    { app: '/h/.local/share/made', shell: '/h/.local/share/made/shell' });
  assert.deepEqual(appFolders({ HOME: '/h', XDG_DATA_HOME: '/d' }, 'made', account), { app: '/d/made', shell: '/d/made/shell' });
  assert.equal(appFolders({ HOME: '', XDG_DATA_HOME: '' }, 'made', account).app, '/account/home/.local/share/made');
  assert.equal(appFolders({ HOME: 'rel' }, 'made', account).app, '/account/home/.local/share/made');
});

test('on empty folders both are made with mode 0o700', (t) => {
  // Catches: the backend's own folder made listable by other accounts (its control file may live there).
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'shell-paths-'));      // the check's own
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));          // removed after
  const folders = appFolders({ HOME: root, XDG_DATA_HOME: path.join(root, 'data') }, 'made', account);
  makeFolders(folders);                                                      // the first start
  assert.equal(fs.statSync(folders.app).mode & 0o777, 0o700);                // the backend's folder
  assert.equal(fs.statSync(folders.shell).mode & 0o777, 0o700);              // Electron's
});

test('an existing folder is left as it is, never tightened', (t) => {
  // Catches: a shell that changes the mode of a folder the person or the backend made.
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'shell-paths-'));      // the check's own
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));          // removed after
  const folders = appFolders({ HOME: root, XDG_DATA_HOME: root }, 'made', account);
  fs.mkdirSync(folders.app, { mode: 0o755 });                                // there already
  fs.chmodSync(folders.app, 0o755);                                          // whatever the umask
  makeFolders(folders);                                                      // a start
  assert.equal(fs.statSync(folders.app).mode & 0o777, 0o755);                // untouched
  assert.equal(fs.statSync(folders.shell).mode & 0o777, 0o700);              // the new one, the owner's
});
