"""The rules for who may ask, tested alone (`tests/api/test_access.py`).

The host, origin and secret checks guard every request, and a one-time code opens the page. The browser is
opened on `/<one-time code>`;
that request is answered once, within the code's lifetime, by a redirect to `/<secret>/`; every address of the page,
its assets and its sockets starts with `/<secret>/`; anything else is 404. The secret is therefore never on a command
line another process can read.

Before all of them, the account rule (`same_account`): a connection whose client end belongs to another account of
the machine, or whose owner the kernel's TCP tables do not show, is refused, whatever it learned.
"""
from __future__ import annotations

import hmac                                                                  # constant-time comparisons
import secrets                                                               # the secret, the token, the codes
from dataclasses import dataclass, field                                     # the access state, a refusal

from ade.model.settings import CODE_LIFETIME_S                               # how long a code lives

LOOPBACK = ("127.0.0.1", "localhost")                                        # the only names the Host may carry
SECRET_BYTES, TOKEN_BYTES, CODE_BYTES = 24, 24, 16                           # entropy of each, before base64
REFERRER_POLICY = "no-referrer"                                              # the secret never leaves in a Referer


@dataclass(frozen=True)
class Refusal:
    """Why a request is not served: the status and one short text."""
    status: int                                                              # 403, 404 or 401
    reason: str                                                              # what the response says


HOST_REFUSED, ORIGIN_REFUSED = Refusal(403, "host refused"), Refusal(403, "origin refused")  # a foreign name; a foreign page
NOT_FOUND, TOKEN_REFUSED = Refusal(404, "not found"), Refusal(401, "token refused")  # no secret; no control token
CLIENT_REFUSED = Refusal(403, "refused")                                     # another account: the answer never says why


@dataclass
class Access:
    """What requests are checked against; generated at each start and kept in memory only."""
    secret: str                                                              # the first path segment of everything of the page
    token: str                                                               # the control endpoint's bearer token
    port: int = 0                                                            # set once the socket is bound; 0 refuses everything
    codes: dict[str, float] = field(default_factory=dict)                    # one-time code → the monotonic instant it dies


def new_secret() -> str:
    """A fresh secret: URL-safe, 24 random bytes."""
    return secrets.token_urlsafe(SECRET_BYTES)                               # never logged, never on a command line


def new_access() -> Access:
    """The access state of one backend: a fresh secret and a fresh control token."""
    return Access(secret=new_secret(), token=secrets.token_urlsafe(TOKEN_BYTES))  # the port comes with the bind


def new_code(access: Access, now: float, lifetime_s: float = CODE_LIFETIME_S) -> str:
    """Mint a one-time code that `redeem_code` accepts once, until `now + lifetime_s` (`now` is monotonic)."""
    code = secrets.token_urlsafe(CODE_BYTES)                                 # goes on the browser's command line
    access.codes[code] = now + lifetime_s                                    # dies at that instant
    return code                                                              # the path the browser is opened on


def redeem_code(access: Access, offered: str, now: float) -> bool:
    """True exactly once for a code that was minted and is still alive at `now`; the code is spent either way."""
    for code in [c for c, dies in access.codes.items() if dies < now]:       # codes whose time is up
        del access.codes[code]                                               # forgotten
    match = next((c for c in access.codes if hmac.compare_digest(c.encode(), offered.encode())), None)  # constant time
    if match is None:                                                        # unknown, spent or dead
        return False                                                         # refused
    del access.codes[match]                                                  # spent: it works once
    return True                                                              # traded for the secret


def same_account(owner: int | None, own: int) -> bool:
    """True only when `owner`, the account that owns a connection's client end, is `own`, this backend's account.
    An owner that could not be read, or that no line of the tables shows (None), is refused: the app prefers not to
    serve over serving another account."""
    return owner is not None and owner == own                                # the own account, and no other


def check_source(access: Access, host: str | None, origin: str | None) -> Refusal | None:
    """The two checks every request passes first: the `Host` is a loopback name on the backend's own port (DNS
    rebinding), and an `Origin`, when sent, is the app's own (another page's script)."""
    if not access.port or host not in {f"{name}:{access.port}" for name in LOOPBACK}:  # a foreign name for this port
        return HOST_REFUSED                                                  # 403
    if origin is not None and origin not in {f"http://{name}:{access.port}" for name in LOOPBACK}:  # a foreign page
        return ORIGIN_REFUSED                                                # 403
    return None                                                              # may go on to the secret or the token


def check_page_request(access: Access, host: str | None, origin: str | None, path: str) -> Refusal | None:
    """The page's way in: `check_source`, then the secret as the first path segment of the page, its assets and
    its sockets. A request with no `Origin` passes only with the secret. None means served."""
    refusal = check_source(access, host, origin)                             # host and origin first
    if refusal is not None:                                                  # refused before the secret is looked at
        return refusal                                                       # 403
    first = path.split("/")[1] if path.count("/") >= 2 else ""               # `/<first>/…`; a bare `/<x>` has none
    if not hmac.compare_digest(first.encode(), access.secret.encode()):      # no secret, no answer
        return NOT_FOUND                                                     # 404, as for any unknown address
    return None                                                              # served


def check_control_request(access: Access, host: str | None, origin: str | None, authorization: str | None) -> Refusal | None:
    """The control endpoint's way in: `check_source`, then `Authorization: Bearer <token>` compared in constant
    time. The token opens the command table only: never the page, its assets or the terminal socket."""
    refusal = check_source(access, host, origin)                             # the loopback host on this port first
    if refusal is not None:                                                  # a foreign name, or a foreign page
        return refusal                                                       # 403, before the token is looked at
    if origin is not None:                                                   # any browser page, the app's own included
        return ORIGIN_REFUSED                                                # 403: the page has its own way in
    scheme, _space, offered = (authorization or "").partition(" ")          # `Bearer <token>`
    if scheme != "Bearer" or not hmac.compare_digest(offered.encode(), access.token.encode()):  # constant time
        return TOKEN_REFUSED                                                 # 401, the token never said back
    return None                                                              # the command table may answer
