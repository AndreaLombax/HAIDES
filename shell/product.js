'use strict';
/**
 * The product's identity (`product.json`): the ONLY module of the shell that reads
 * the product's file. From source it is the repository's root, one folder above this one; packaged it is the app's
 * resources (`<process.resourcesPath>/product.json`). Every sentence that names the product takes the name from here;
 * the slug names the app's folders and equals the backend's own `APP_NAME` today.
 *
 * A file with a field missing is refused by the field's name. An empty value means «not chosen yet» and is never
 * replaced by a guess: the shell refuses an empty name or slug (it cannot title a window or name a folder with none),
 * and passes the other fields on as they are. `repositoryAddresses` is the shell's ONE reader of the repository's form,
 * the build's rule (`tools/product.py`) to the letter: both are checked against `tests/fixtures/repository_forms.json`.
 */
const fs = require('node:fs');                                               // the file, read once
const path = require('node:path');                                           // where it is

const FILE = 'product.json';                                                 // its name, here and nowhere else
const FIELDS = ['name', 'slug', 'appId', 'homepage', 'maintainer', 'repository', 'copyright'];  // the contract's seven
const SLUG = /^[a-z0-9][a-z0-9._-]*$/;                                       // one plain path segment, never `.` or `..`
// The repository's one form, anchored, no multiline flag (no newline after it): the host, an owner of 1 to 39 letters,
// digits or inner hyphens, a name of 1 to 100 letters, digits, `.`, `_` or `-`
const REPOSITORY = /^https:\/\/github\.com\/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)\/([A-Za-z0-9._-]{1,100})$/;

/**
 * Where the product's file is.
 * @param {{packaged: boolean, resourcesPath?: string}} where packaged or not; the app's resources when packaged
 * @returns {string} the file's absolute path
 */
function productFile({ packaged, resourcesPath }) {
  return packaged ? path.join(resourcesPath, FILE) : path.join(__dirname, '..', FILE);  // resources, or the root
}

/**
 * Read and check the product's file.
 * @param {{packaged: boolean, resourcesPath?: string, read?: function(string): string}} where as `productFile`'s;
 *   `read` reads a file's text (a check gives its own)
 * @returns {{name: string, slug: string, appId: string, homepage: string, maintainer: string, repository: string,
 *   copyright: string}} the seven fields as written
 * @throws {Error} a file that cannot be read or parsed, a field missing or not text, an empty name, a slug that is
 *   not one plain segment; the message names what is wrong, never a value
 */
function readProduct({ packaged, resourcesPath, read = (file) => fs.readFileSync(file, 'utf8') }) {
  const data = JSON.parse(read(productFile({ packaged, resourcesPath })));   // a broken file throws here
  if (data === null || typeof data !== 'object' || Array.isArray(data)) {    // not an object of fields
    throw new Error(`${FILE}: not an object of fields`);                     // said
  }
  for (const field of FIELDS) {                                              // each field of the contract
    if (typeof data[field] !== 'string') throw new Error(`${FILE}: the field ${field} is missing or not text`);
  }
  if (!data.name.trim()) throw new Error(`${FILE}: the name is not chosen yet`);  // no window without a title
  if (!SLUG.test(data.slug)) throw new Error(`${FILE}: the slug is not one plain path segment`);  // the folders' name
  return Object.fromEntries(FIELDS.map((field) => [field, data[field]]));    // the seven, nothing else
}

/**
 * The repository read by its one form.
 * @param {*} repository `product.json`'s `repository`
 * @returns {?{owner: string, name: string, feed: string, page: string}} its two segments, the update feed's base
 *   (`…/releases/latest/download`) and the release's page (`…/releases/latest`), each the text AS WRITTEN plus its
 *   suffix; null for an empty value, a value that is not text, or any other form
 */
function repositoryAddresses(repository) {
  const match = typeof repository === 'string' ? REPOSITORY.exec(repository) : null;  // the whole text, or nothing
  if (!match || match[2] === '.' || match[2] === '..' || match[2].endsWith('.git')) return null;  // dot segment, clone URL
  return { owner: match[1], name: match[2], feed: `${repository}/releases/latest/download`,  // never parsed again
    page: `${repository}/releases/latest` };                                 // the latest release's page
}

module.exports = { FIELDS, productFile, readProduct, repositoryAddresses };  // read by main.js, updates.js, the checks
