// Boot: open the state socket, hand each pushed state to the store, and load each extension the state
// lists. The page's modules are mounted here, each in its region of index.html.
// `js/layout` shows what `state.view` says of the wings and the tab, and `js/theme` sets the palette's variables;
// this module routes two requests of the modules: where
// the focus goes (`ade:focus`) and which panel opens (`ade:panel`), both local to the page.
import { onPageLink, openState } from "./api.js";                    // the sockets; what the page says of them
import * as artifacts from "./artifacts.js";                         // the pages a session published
import * as barSplit from "./bar_split.js";                          // the bar's three sections balanced, resizable
import * as card from "./card.js";                                   // the pane's card where it shows no terminal
import * as contextMenu from "./context_menu.js";                    // no browser menu but over a field
import * as diff from "./diff.js";                                   // the Diff tab (it draws each pushed state)
import * as edit from "./edit.js";                                   // the list's edit mode
import * as filter from "./filter.js";                               // the filter's line
import * as filepane from "./filepane.js";                           // the file pane (it draws each pushed state)
import * as files from "./files.js";                                 // the Files tree
import * as keymenu from "./keymenu.js";                             // the key menu
import * as keysHere from "./keys_here.js";                          // where the keys go
import * as keys from "./keys.js";                                   // the key map
import * as launchLayer from "./launch_layer.js";                    // the launch layer's one step at its going
import * as layout from "./layout.js";                               // the wings and their controls
import * as links from "./links.js";                                 // a Shift+click on the screen
import * as linkHover from "./link_hover.js";                        // a plain click on a confirmed link
import * as marks from "./marks.js";                                 // the keys switch, an outside command
import * as noticeSound from "./notice_sound.js";                   // the notice's soft tap, for the harness
import * as notify from "./notify.js";                               // desktop notifications while hidden
import * as panelAbout from "./panel_about.js";                      // the About panel
import * as panelNew from "./panel_new.js";                          // the new-session panel
import * as panelHelp from "./panel_help.js";                        // the help panel
import * as panelSettings from "./panel_settings.js";                // the settings panel
import * as panelHistory from "./panel_history.js";                  // the history panel
import * as panelTab from "./panel_tab.js";                          // Tab while a panel is open
import * as peek from "./peek.js";                                   // a hidden region shown at its edge
import * as popupMenu from "./popup_menu.js";                       // the menu at a point (the Files rows')
import * as scrollBars from "./scroll_bars.js";                      // thin thumbs over the scrolled regions
import * as sessions from "./sessions.js";                           // the session list
import * as sessionsMenu from "./sessions_menu.js";                  // the session rows' menu
import * as shell from "./shell.js";                                 // the shell's drawer
import * as shellTab from "./shell_tab.js";                          // the Shell tab
import { getState, setState, subscribe } from "./store.js";          // the pushed state
import * as strip from "./strip.js";                                 // the subagent strip
import * as switcher from "./switcher.js";                           // the box to choose a session
import * as theme from "./theme.js";                                 // the palette's variables, the widget's theme
import * as terminal from "./terminal.js";                           // the widget
import * as title from "./title.js";                                 // the window's title
import * as topbar from "./topbar.js";                               // the window's top bar
import * as topline from "./topline.js";                             // the one line over the session
import * as updateLine from "./update_line.js";                      // the update line, the key menu's left

const loaded = new Set();                                            // extensions already asked for
const $ = (id) => document.getElementById(id);                       // a region by its id

/**
 * An extension's address when it has the one form the backend also tests (`usecases/layer_seam.ADDRESS`): a module
 * directly under `layer/`, the installed layer's own files. Anything else throws, so it is never imported.
 * @param {string} module the address the state lists
 * @returns {string} the same address
 */
function extensionAddress(module) {
  if (typeof module !== "string" || !/^\.\.\/layer\/[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*\.m?js$/.test(module)) {
    throw new TypeError("not an extension's address");               // another form: refused here too
  }
  return module;                                                     // relative to js/: `../layer/<file>`
}

/**
 * Load every extension the state lists, once each: a module of the installed layer that exports `mount()` (the
 * backend decides which, the page only loads what it is told, and only in the one form).
 * @param {object} state `model/state.State`
 */
function loadExtensions(state) {
  for (const extension of state.extensions) {                        // {name, module}
    if (loaded.has(extension.module)) continue;                      // already loading, loaded or refused
    loaded.add(extension.module);                                    // once
    try {
      import(extensionAddress(extension.module)).then((module) => module.mount());  // the one dynamic import
    } catch (error) {                                                // not of the one form: never requested
      continue;                                                      // the next one
    }
  }
}

/**
 * Draw one pushed state with every module of the page.
 * @param {object} state `model/state.State`
 */
function render(state) {
  layout.render(state);                                              // first: the modules measure what is shown
  theme.render(state);                                               // the palette's variables, before any drawing
  topbar.render(state);                                              // the bar's name at the zoom
  title.render(state);                                               // the window's title
  sessions.render(state);                                            // the list
  topline.render(state);                                             // the name, the tabs
  keymenu.render(state);                                             // the keys that apply
  updateLine.render(state);                                          // the update line
  keys.render(state);                                                // the key map
  panelNew.render(state);                                            // the folders, when open
  panelSettings.render(state);                                       // the settings, when open
  panelHelp.render(state);                                           // the key map, when open
  terminal.render(state);                                            // the pane's note, what is on screen
  shell.render(state);                                               // the shell's drawer
  shellTab.render(state);                                            // the Shell tab
  card.render(state);                                                // the card where no pty is shown
  marks.render(state);                                               // the keys switch, an outside command
  files.render(state);                                               // the Files tree
  artifacts.render(state);                                           // the Artifacts list
  strip.render(state);                                               // the subagent strip
  switcher.render(state);                                            // its entries, while open
  notify.render(state);                                              // the events not shown yet
  peek.render(state);                                                // the edge peek's setting
}

/**
 * Route the modules' two requests: the focus (`terminal` or `list`) and a panel to open.
 */
function route() {
  document.addEventListener("ade:focus", (event) => {                // where the keys go next
    const onShell = (getState() || { view: {} }).view.tab === "shell";  // the Shell tab takes the terminal's place
    if (event.detail === "terminal") (onShell ? shellTab.focus : terminal.focus)(); else sessions.focus();  // or the bar
  });
  document.addEventListener("ade:panel", (event) => {                // `+` in the list
    if (event.detail === "new") panelNew.open($("panel"));           // the new-session panel
    if (event.detail === "settings") { panelNew.close(); panelHelp.close(); panelSettings.open($("panel")); }  // settings
    if (event.detail === "help") { panelNew.close(); panelSettings.close(); panelHelp.open($("panel")); }  // help
    if (event.detail === "history") { panelNew.close(false); panelHistory.open($("panel")); }  // the others
    if (event.detail === "about") { panelNew.close(); panelSettings.close(); panelHelp.close();  // About, the
      panelAbout.open($("panel")); }                                 // others closed first
                                                                     // let go when it takes the centre
  });
}

/**
 * Start the page: the store follows the state socket, and the document says when the first state has arrived.
 */
export function boot() {
  const root = document.documentElement;                             // carries the page's own status
  layout.mount($("app"));                                            // the one control of the line, the handles
  topbar.mount($("topbar"), $("app"));                               // the mark, the name, the session alone's group
  sessions.mount($("sessions"));                                     // each module in its region
  topline.mount($("tabs"));                                         // the one line over the session
  keymenu.mount($("keymenu"), keys.run);                             // its entries run what their keys run
  keysHere.mount($("app"));                                          // where the keys go, on the app's root
  updateLine.mount($("keymenu").querySelector(".menu-left"));        // the update line in its left cell
  keys.useModes({ takes: (v) => filter.takes(v) || edit.takes(v), closeLine: filter.close, leaveMode: edit.leave,
                  edit: edit.toggle, filter: filter.open });                 // the filter's highlight, then the mode
  terminal.mount($("term"));
  shell.mount($("shell"));                                           // the shell's drawer
  shellTab.mount($("shell-tab"));                                    // the Shell tab
  card.mount($("session-tab"));                                      // the card, before the terminal
  marks.mount($("marks"));                                           // the keys switch, an outside command
  popupMenu.mount();                                                 // its box; the press that opens it, read first
  sessionsMenu.mount();                                              // the session rows' right press and keys
  files.mount($("files"));                                           // the Files tree
  artifacts.mount($("artifacts"));                                   // the Artifacts list
  barSplit.mount($("bar"));                                          // after its three sections: their split
  strip.mount($("strip"));                                           // the subagent strip
  switcher.mount($("app"), keys.openRow, keys.chordOf);              // after the strip's list; a press, a name
  links.mount($("term"));                                            // a Shift+click on the screen
  linkHover.mount($("term"));                                        // a plain click on a confirmed link
  diff.mount($("diff-tab"));                                         // it subscribes to the store itself
  filepane.mount($("filepane"));                                     // it subscribes to the store itself
  peek.mount();                                                      // the pointer at the window's edges
  scrollBars.mount();                                                // the thumbs' layer, under `body`
  contextMenu.mount();                                               // the browser's menu kept from the page
  keys.mount();                                                      // listens on the document
  panelTab.mount();                                                  // Tab never leaves an open panel
  route();                                                           // focus and panels
  window.__ade = { state: getState, screen: terminal.screenText, size: terminal.size,  // the browser harness's
                   cell: terminal.cell, focus: terminal.focus, selection: terminal.selection,  // one reading hook
                   shellScreen: shell.screenText };                  // the drawer's screen
  window.__ade.widget = terminal.widget;                             // the pane's widget, for the stream's counts
  window.__ade.shellSlotScreen = shell.slotScreen;                   // a place of the drawer's screen, by its number
  window.__ade.shellTabScreen = shellTab.screenText;                 // the Shell tab's screen
  window.__ade.noticeSounds = noticeSound.plays;                     // the notice's taps, as recorded
  subscribe(loadExtensions);                                         // the extensions follow the state
  subscribe(render);                                                 // every module draws each state
  subscribe(() => {                                                  // a state has been drawn from
    if (root.dataset.state !== "ready") launchLayer.handOver();      // once: the launch layer's breath to the card
    root.dataset.state = "ready";                                    // the layer goes (launch.css)
  });
  onPageLink((said) => link(root, said));                            // sockets that cannot reach the backend: said
  openState(setState);                                               // it opens again by itself after a close
  terminal.focus();                                                  // the home state is the session alone
}

/**
 * What the page says while its sockets cannot reach the backend (they open again by themselves, `js/reconnect`):
 * nothing for 2 s, then a quiet line, and from 30 s that the backend stopped, in the product's name (the page's own
 * name, `js/title`'s: never the title as it stands, which may count the sessions that need you); all of it gone at
 * the next open. The words are drawn by centre.css from the body's `data-link-words`.
 * @param {HTMLElement} root the document's root, which carries the state as `data-link`
 * @param {string} said "", "reconnecting" or "stopped"
 */
function link(root, said) {
  const name = title.NAME;                                           // HAIDES, as index.html names the page
  const words = { reconnecting: "reconnecting…", stopped: `the ${name} backend stopped: restart ${name}` };  // by state
  if (said) root.dataset.link = said; else delete root.dataset.link;  // the line, the banner, or nothing
  document.body.dataset.linkWords = words[said] || "";               // what the line or the banner says
}

boot();                                                              // this module is the page's entry
