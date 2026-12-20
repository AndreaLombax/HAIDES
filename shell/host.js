'use strict';
/**
 * The one module of the shell that names the system it runs on (guard: `tests/guard/rules_shell.py`), the twin of
 * the backend's `ade/adapters/host.py`: the same two names. It is read ONCE, where the shell's real parts are composed
 * (`main.js`, `live()`), and handed on as `d.host`; a check forces it there. Any system that is not the second host
 * is the first: today's behaviour stays the first host's.
 */
const LINUX = 'linux';                                                       // the first host, and every one not named
const MACOS = 'macos';                                                       // the second host

/** @param {string} platform Node's word for the system @returns {string} `MACOS` for `darwin`, else `LINUX` */
function named(platform) {
  return platform === 'darwin' ? MACOS : LINUX;                              // one word is the second host's
}

/** @param {{platform: string}} [proc] the process (a check gives its own) @returns {string} the host it runs on */
function host(proc = process) {
  return named(proc.platform);                                               // read here and nowhere else
}

module.exports = { LINUX, MACOS, host, named };                              // read by main.js, paths.js and the checks
