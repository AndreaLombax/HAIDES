"""The commands of the account's menu (`usecases.account.Account`): `account` reads which account Claude Code is
signed in with, `account-login` opens the documented login in the pane (`PtyKind.LOGIN`). Both are a person's
only («Person only»): the table refuses them at the control endpoint before any handler runs, so that no other session
can read the person's address or start a login on the person's screen; the table logs no page's call.
"""
from __future__ import annotations

from typing import Mapping                                                   # the checked arguments

from ade.model.command import Kind, Spec                                     # an entry
from ade.model.view_state import view_state                                  # `account-login`'s answer
from ade.usecases.commands.table import Caller, Deps, Handler, Table         # the table and its collaborators

FAMILY = "account"                                                           # this file's name in a stub's message
NO_ACCOUNT = "account: this backend reads no account"                        # built without the account
SPECS: tuple[Spec, ...] = (
    Spec("account", Kind.PERSON, (), "which account Claude Code is signed in with, for the account's menu: "
         "the address when it gives one, else how it is signed in, else signed out or unknown"),
    Spec("account-login", Kind.PERSON, (), "open Claude Code's own login in the pane, to sign in with another account "
         "(the account menu's act); nothing needs to be selected", changes_view=True),
)
STAGE: Mapping[str, str] = {spec.name: "4F" for spec in SPECS}               # the person family's label, read by the checks


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands: `account` is `deps.account.read`, `account-login` `deps.account.switch`."""
    handlers = {"account": _read(deps), "account-login": _login(deps)}       # one each
    for spec in SPECS:                                                       # both commands
        table.register(spec, handlers[spec.name])                            # bound to its collaborators


def _read(deps: Deps) -> Handler:
    """`account`: the row's facts and words (`Account.read`), for the person at the window only."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """One bounded `auth status`, reduced; an absent `claude` reads as `unknown`, never an error."""
        if deps.account is None:                                             # built without it
            raise RuntimeError(NO_ACCOUNT)                                   # said
        return await deps.account.read()                                     # `{state, who, method, expires, shown}`
    return handler                                                           # registered


def _login(deps: Deps) -> Handler:
    """`account-login`: the login opened in the pane and the Session tab shown (`Account.switch`); a refusal is raised
    in its words, which the table answers `{ok: false, error}`; the answer is the view."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Opened and shown, or refused in words."""
        if deps.account is None:                                             # built without it
            raise RuntimeError(NO_ACCOUNT)                                   # said
        refusal = await deps.account.switch()                                # None when opened
        if refusal is not None:                                              # a launch holds the pane, no pty
            raise RuntimeError(f"account-login: {refusal}")                  # said, the command named once
        return view_state(deps.hub.view)                                     # the Session tab shown
    return handler                                                           # registered
