"""Public link: who may use the server, and how visitors share the one model (--public).

The server still listens on this computer only; a tunnel (share.py) brings the
visitors. Findings of the system test (docs/qa) that this file answers:

- Access (5.5): only a browser that opened the full link, /join/<key>, gets in.
  The link sets a signed cookie with a random visitor id; the key itself is
  not stored in the browser. Deleting the key file changes the link.
- Host names (5.12): only this computer's own names and the tunnel's are
  answered. Every response carries security headers.
- One model (5.5): visitors' answers run one at a time, in order of arrival
  (TurnQueue). A waiting visitor is told so; when the queue is full the
  request is refused with a plain message.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
from collections import deque
from collections.abc import Callable
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

LOCAL_HOSTS = ("127.0.0.1", "localhost")
TUNNEL_HOSTS = (*LOCAL_HOSTS, "*.trycloudflare.com")  # Cloudflare quick tunnels: a random name per start
HOST_NAME = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+")
COOKIE = "socrates_visitor"
COOKIE_SECONDS = 7 * 24 * 3600
VISITOR = "visitor"  # key in the request scope's state
KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{16,}")
LINK_NEEDED = "Please open the full link you were given again."
QUEUE_FULL = "Socrates is busy with other visitors. Please try again in a minute."

MAX_WAITING = 3  # visitors waiting behind the running answer
MAX_SESSIONS = 30
MAX_SESSIONS_PER_VISITOR = 3  # reloads replace the visitor's own conversations, not other people's
PROTECTED_SECONDS = 600.0  # a conversation used in the last 10 minutes is never removed for a new visitor


def host_name(value: str) -> str:
    """An exact host name such as socrates.tail1234.ts.net (no port, no wildcard)."""
    name = value.strip().lower().rstrip(".")
    if not HOST_NAME.fullmatch(name):
        raise ValueError(f"Not a host name: {value!r}")
    return name


def load_or_create_key(path: Path) -> str:
    """The key in the link, kept in a private file so that a restart keeps the same key."""
    if path.is_file():
        key = path.read_text(encoding="utf-8").strip()
        if not KEY_PATTERN.fullmatch(key):
            raise ValueError(f"{path} does not hold a valid link key; delete it to make a new one")
        return key
    path.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_urlsafe(16)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key + "\n")
    return key


def content_security_policy(page: str) -> str:
    """Only this server's own files run; the page's inline import map is allowed by its hash."""
    inline = re.findall(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", page, flags=re.DOTALL)
    hashes = " ".join(
        f"'sha256-{base64.b64encode(hashlib.sha256(s.encode('utf-8')).digest()).decode('ascii')}'" for s in inline
    )
    return "; ".join(
        (
            "default-src 'self'",
            f"script-src 'self' 'wasm-unsafe-eval' {hashes}".strip(),
            "worker-src 'self' blob:",
            "connect-src 'self' blob: data:",  # the head's textures are read from the loaded file
            "img-src 'self' blob: data:",
            "media-src 'self' blob:",
            "style-src 'self' 'unsafe-inline'",
            "object-src 'none'",
            "base-uri 'none'",
            "form-action 'none'",
            "frame-ancestors 'none'",
        )
    )


class PublicGate:
    """ASGI middleware: host check, the link's key, the visitor cookie, security headers.

    Plain ASGI (not BaseHTTPMiddleware), so streamed answers and browser
    disconnects pass through unchanged.
    """

    def __init__(self, app: ASGIApp, *, key: str, page: str = "", hosts: tuple[str, ...] = TUNNEL_HOSTS):
        if not KEY_PATTERN.fullmatch(key):
            raise ValueError("The link key needs at least 16 characters (letters, digits, - and _)")
        self.app = app
        self._key = key.encode("ascii")
        self._hosts = hosts
        self._headers = [
            (b"content-security-policy", content_security_policy(page).encode("ascii")),
            (b"x-content-type-options", b"nosniff"),
            (b"referrer-policy", b"no-referrer"),
            (b"permissions-policy", b"microphone=(self), camera=(), geolocation=()"),
            (b"x-robots-tag", b"noindex, nofollow"),
        ]

    # ------------------------------------------------------------ checks
    def host_allowed(self, host: str) -> bool:
        for allowed in self._hosts:
            if host == allowed or (allowed.startswith("*.") and host.endswith(allowed[1:])):
                return True
        return False

    def _sign(self, visitor: str) -> str:
        return hmac.new(self._key, visitor.encode("ascii"), hashlib.sha256).hexdigest()

    def visitor_of(self, cookie_header: str) -> str | None:
        """The visitor id in a cookie this server signed, else None."""
        try:
            morsel = SimpleCookie(cookie_header).get(COOKIE)
        except CookieError:
            return None
        if morsel is None or not morsel.value.isascii():
            return None
        visitor, _, signature = morsel.value.partition(".")
        return visitor if visitor and hmac.compare_digest(signature, self._sign(visitor)) else None

    def new_cookie(self, secure: bool) -> str:
        visitor = secrets.token_hex(16)
        flags = "; Secure" if secure else ""
        return (
            f"{COOKIE}={visitor}.{self._sign(visitor)}; Path=/; Max-Age={COOKIE_SECONDS}; HttpOnly; SameSite=Lax{flags}"
        )

    # -------------------------------------------------------------- ASGI
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":  # the demo has no websockets
            await send({"type": "websocket.close", "code": 1008})
            return

        async def send_secured(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = [
                    # "private": the tunnel's own caches must not keep a copy
                    (k, b"private, no-cache" if k.lower() == b"cache-control" and v == b"no-cache" else v)
                    for k, v in message.get("headers", [])
                ]
                message = {**message, "headers": headers + self._headers}
            await send(message)

        headers = {k.lower(): v.decode("latin-1") for k, v in scope["headers"]}
        host = headers.get(b"host", "").rsplit(":", 1)[0].lower()
        if not self.host_allowed(host):
            await _reply(send_secured, 400, "text/plain; charset=utf-8", "Unknown host")
            return
        visitor = self.visitor_of(headers.get(b"cookie", ""))
        path: str = scope["path"]
        if path.startswith("/join/"):
            given = path.removeprefix("/join/").rstrip("/").encode("utf-8")
            if not hmac.compare_digest(given, self._key):
                await _refuse(send_secured, path)
                return
            extra = [(b"location", b"/")]
            if visitor is None:
                extra.append((b"set-cookie", self.new_cookie(secure=host not in LOCAL_HOSTS).encode("ascii")))
            await _reply(send_secured, 303, "text/plain; charset=utf-8", "", extra)
            return
        if visitor is None:
            await _refuse(send_secured, path)
            return
        scope.setdefault("state", {})[VISITOR] = visitor
        await self.app(scope, receive, send_secured)


async def _refuse(send: Send, path: str) -> None:
    if path.startswith("/api/"):
        await _reply(send, 401, "application/json", json.dumps({"detail": LINK_NEEDED}))
        return
    page = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Socratic Dialogue</title>'
        '<body style="font: 18px/1.5 system-ui, sans-serif; max-width: 32rem; margin: 20vh auto; padding: 0 1.5rem">'
        f"<h1>This page needs its full link</h1><p>{LINK_NEEDED} "
        "It ends with a long code. If it no longer works, ask the author for a new one.</p></body></html>"
    )
    await _reply(send, 401, "text/html; charset=utf-8", page)


async def _reply(
    send: Send, status: int, content_type: str, body: str, extra: list[tuple[bytes, bytes]] | None = None
) -> None:
    data = body.encode("utf-8")
    headers = [
        (b"content-type", content_type.encode("ascii")),
        (b"content-length", str(len(data)).encode("ascii")),
        (b"cache-control", b"no-store"),
        *(extra or []),
    ]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": data})


class TurnQueue:
    """Answers run one at a time, first come first served, with a bounded queue."""

    def __init__(self, max_waiting: int = MAX_WAITING):
        if max_waiting < 0:
            raise ValueError("max_waiting must be >= 0")
        self._max = max_waiting + 1  # the running answer and those waiting
        self._tickets: deque[object] = deque()
        self._changed = threading.Condition()

    def reserve(self) -> object | None:
        """A place in the queue, or None when it is full. Every place must be released."""
        with self._changed:
            if len(self._tickets) >= self._max:
                return None
            ticket = object()
            self._tickets.append(ticket)
            return ticket

    def wait(self, ticket: object, cancel: threading.Event, on_wait: Callable[[], None]) -> bool:
        """Block until it is this ticket's turn; False when cancelled first."""
        told = False
        while not cancel.is_set():
            with self._changed:
                if self._tickets[0] is ticket:
                    return True
                if told:
                    self._changed.wait(timeout=0.25)  # also looks at `cancel`
            if not told:
                told = True
                on_wait()
        return False

    def release(self, ticket: object) -> None:
        with self._changed:
            with contextlib.suppress(ValueError):
                self._tickets.remove(ticket)
            self._changed.notify_all()
