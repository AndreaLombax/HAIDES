# Changelog

The notable changes of each version, in the form of [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## 0.1.0 — unreleased

### Added

- HAIDES: one window over Claude Code's background sessions: the list of the sessions started in the app or opened
  into it, each with Claude Code's own state, the sessions that need you marked, and those that finished while you
  were looking elsewhere marked «ready» until you open them, a restart of the app included.
- The selected session live in a terminal, with Claude Code's own keys, and beside it what it changed (the Diff tab),
  a live tree of its folder, the pages it published, its subagents and any file opened next to it.
- Start (with a model and an effort), stop, restart and delete from the window; hide, restore, forget and rename.
- A row keeps the name given in the app and its pin through `/clear` and `/branch`; the conversation left goes to the
  history.
- Pin a session («Pin» and «Unpin» in the rows' menu, the key `p`, a pin beside the trash in the edit mode): pinned
  sessions stay at the top of the list, the last pinned first, each with a small pin under its number, in the accent.
- Every listed session hidden at once from the edit mode: a red trash after the lens, pressed twice; each goes to the
  history, where it can be restored.
- A session open in another terminal brought over, and a session running elsewhere opened into the app.
- A fork of a session (`/fork`) made while the app runs joins the list as `<original> - Fork`, quietly; forks that
  already existed stay among the sessions elsewhere.
- The sessions open when the app or the machine stopped come back asleep in the list, and wake on a click.
- A drawer under the session with the person's own login shell, in the folder the Files tree shows.
- Each session keeps its own tab, open file and shell drawer across a switch and across starts; «Resume where I left»
  brings back the window as it was left.
- Every action one command of one table, which another program reaches with `haides <command>`; typing into a session
  from outside only while the person's Remote typing switch is on.
- Palettes (four built in, more imported from a GNOME Terminal profile or a file), the font, the size, the zoom and
  the corners; the key map; desktop notifications while the window is hidden.
- What is missing said in the window, with the command that fixes it: Claude Code absent, too old, or signed out.
- A desktop window of its own over the same backend, packaged as an AppImage, a deb and an rpm.
- The licence, the GNU Affero General Public License, version 3 (`AGPL-3.0-only`, `LICENSE`), with the name and the
  logo reserved, a `NOTICE` and the third-party notices generated from the pinned dependencies' own files
  (`THIRD_PARTY_NOTICES.md`); all three ship in every package.
- The app's icon set (hicolor 16 to 512 and scalable, a symbolic icon), in the three packages and the window.
- A user's README and a guide with pictures (`docs/guide.md`), the pictures made by a script from the fake app.
- The filter (`/`, or the lens) narrows the list as you type and, opened with nothing typed, offers the folders the
  sessions run in: a press shows one folder's sessions alone, and with more than six folders one line unfolds the rest
  and folds them back.
- «New session in <folder>» in a row's menu: one more session in that row's folder, in one press.
- A check for a newer release when the window opens, switched off in Settings; nothing is downloaded unless you press
  install.

### Changed

- One name, `haides`, wherever a person or the system sees one: the command, the folders (`~/.config/haides`,
  `~/.local/share/haides`, `$XDG_RUNTIME_DIR/haides`), the log `haides.log`, the autostart entry `haides.desktop`, the
  icons and the packages' files (`HAIDES-<version>-x86_64.AppImage`, `HAIDES_<version>_amd64.deb`,
  `HAIDES-<version>.x86_64.rpm`). A source install keeps its old command `ade` until `pip install -e .` runs again.
