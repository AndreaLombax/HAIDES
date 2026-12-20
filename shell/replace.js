'use strict';
/**
 * The AppImage's replace: pure of the updater and of any process (files only), so that `updates.js`
 * keeps the updater and this module keeps the steps a check can run on real files. The downloaded file is copied into
 * a temporary file in the AppImage's OWN folder while its sha512 is computed again (a process of the same account could
 * swap the cached file after the library checked it) and compared with the feed's; the copy is flushed, given mode
 * 0o755, then renamed over the AppImage in one step (the running app keeps its open file and its mount; the file keeps
 * its old NAME; the new version runs from the app's next start). Any failure before the rename removes the temporary
 * file and leaves the AppImage whole; the error says the stage, never a path.
 */
const crypto = require('node:crypto');                                       // the copy's checksum, a unique name
const fs = require('node:fs');                                               // the files
const path = require('node:path');                                           // the folder, by path
const { Transform } = require('node:stream');                                // the checksum computed while copying
const { pipeline } = require('node:stream/promises');                        // the copy, awaited

const MODE = 0o755;                                                          // the AppImage runs
const DRAFT = 0o600;                                                         // the copy's mode until it is checked

/** A replace that did not happen: `stage` is `copy`, `checksum` or `rename`; the message names no path. */
class ReplaceError extends Error {
  /** @param {string} stage where it failed @param {string} [cause] the system's code, when there is one */
  constructor(stage, cause) {
    super(`the replace failed at its ${stage}${cause ? ` (${cause})` : ''}`);  // words with no path
    this.stage = stage;                                                      // for the caller's words
  }
}

/**
 * Copy `source` beside `target` with its sha512 computed again, compare, make it runnable, rename it over `target`.
 * @param {object} o what it needs
 * @param {string} o.source the verified download (the updater's cache)
 * @param {string} o.target the AppImage the app runs from (`APPIMAGE`)
 * @param {string} o.sha512 the feed's checksum of that file, base64 (as `latest-linux.yml` writes it)
 * @param {object} [o.fsys] the file system (a check gives its own)
 * @returns {Promise<void>} once renamed
 * @throws {ReplaceError} before the rename, with the temporary file removed
 */
async function replaceVerified({ source, target, sha512, fsys = fs }) {
  const draft = path.join(path.dirname(target), `.${path.basename(target)}.update-${crypto.randomBytes(6).toString('hex')}`);
  const drop = () => fsys.promises.unlink(draft).catch(() => {});            // the draft gone, whatever happened
  let digest = '';                                                           // the copy's sha512
  try {
    digest = await copied(source, draft, fsys);                              // copied and hashed in one pass
  } catch (error) {
    await drop();                                                            // a half copy goes
    throw new ReplaceError('copy', error && error.code);                     // said by its stage
  }
  if (digest !== sha512) { await drop(); throw new ReplaceError('checksum'); }  // swapped or damaged: refused
  try {
    await fsys.promises.chmod(draft, MODE);                                  // runnable
    await fsys.promises.rename(draft, target);                               // one step; N keeps its open file
  } catch (error) {
    await drop();                                                            // nothing beside the AppImage
    throw new ReplaceError('rename', error && error.code);                   // said by its stage
  }
}

/**
 * @param {string} source the file read
 * @param {string} draft the new file, made here (never an existing one) with the owner's mode alone
 * @param {object} fsys the file system
 * @returns {Promise<string>} the sha512 of the bytes written, base64
 */
async function copied(source, draft, fsys) {
  const hash = crypto.createHash('sha512');                                  // over the bytes as they pass
  const hasher = new Transform({ transform(chunk, encoding, done) { hash.update(chunk); done(null, chunk); } });
  await pipeline(fsys.createReadStream(source), hasher,                      // read, hashed,
    fsys.createWriteStream(draft, { flags: 'wx', mode: DRAFT, flush: true }));  // written and flushed before close
  return hash.digest('base64');                                              // as the feed writes it
}

module.exports = { MODE, ReplaceError, replaceVerified };                  // read by updates.js and the checks
