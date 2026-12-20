'use strict';
/**
 * Whether this process runs with Chromium's sandbox switched off. The ONE module of the shell that names the switch
 * that does it, and only to READ it (the guard's sandbox rule allows the name here and nowhere else, and refuses its
 * being added anywhere): electron-builder's AppImage launcher adds `--no-sandbox` by itself wherever the system refuses
 * user namespaces, with no option to stop it, and the app never runs with its sandbox off. The shell then refuses to
 * start (`main.js`: no backend, no page, the message, code 1).
 */

/**
 * @param {{hasSwitch: function(string): boolean}} commandLine Electron's `app.commandLine` (a check gives its own)
 * @returns {boolean} the process was started with the sandbox switched off
 */
function sandboxOff(commandLine) {
  return commandLine.hasSwitch('no-sandbox');                                // as Chromium parsed the command line
}

module.exports = { sandboxOff };                                             // read by main.js
