"""The account's menu: what `claude auth status` printed, reduced to the menu's facts (`account_view`) and the
words it shows (`shown`). Pure: nothing is run or read here. Only four keys of the object are read, `loggedIn`,
`email`, `authMethod` and `loginExpiresAt`; nothing else of it is kept. The address goes to the page and nowhere else:
never into an exception, a log field or a file.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the row's facts

IN, OUT, UNKNOWN = "in", "out", "unknown"                                    # a view's states
WORDS = {OUT: "signed out", UNKNOWN: "unknown"}                              # the row's words without an account named
SIGNED_IN = "signed in"                                                      # signed in, with nothing to name it by


@dataclass(frozen=True)
class AccountView:
    """The row's facts: `state` (`in`, `out` or `unknown`), `who` (the address, or None), `method` (how Claude Code is
    signed in, as it names it: `claude.ai`, `api_key`…, or None) and `expires` (when the login ends, as written, or
    None)."""
    state: str                                                               # in, out or unknown
    who: str | None                                                          # the account's address
    method: str | None                                                       # `authMethod`, as written
    expires: str | None                                                      # `loginExpiresAt`, as written


def account_view(status: object) -> AccountView:
    """The facts of `status`, the object `auth status` printed (None: nothing readable came back). `state` is `in` when
    `loggedIn` is True, `out` when it is False, else `unknown`; `who` the `email` when it is a non-empty string; `method`
    and `expires` their keys when they are strings; anything else None."""
    if not isinstance(status, dict):                                         # nothing, or not an object
        return AccountView(UNKNOWN, None, None, None)                        # unknown
    logged = status.get("loggedIn")                                          # a bool when Claude Code wrote one
    state = IN if logged is True else OUT if logged is False else UNKNOWN    # never read from a string
    who = status.get("email")                                                # the address, when there is one
    return AccountView(state, who if isinstance(who, str) and who else None,  # an empty address is none
                       _text(status.get("authMethod")), _text(status.get("loginExpiresAt")))


def shown(view: AccountView) -> str:
    """The words at the row's right: signed out or unknown said so; signed in, the address, else the method, else
    «signed in»."""
    if view.state != IN:                                                     # no account to name
        return WORDS[view.state]                                             # never the method's «none»
    return view.who or view.method or SIGNED_IN                              # the most telling one


def _text(value: object) -> str | None:
    """`value` when it is a non-empty string, else None."""
    return value if isinstance(value, str) and value else None              # as written
