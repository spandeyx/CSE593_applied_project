"""One command for the public link: the server in public mode and a tunnel to it.

python -m avatar_demo.share                    # prints the link to send; Ctrl-C ends it
python -m avatar_demo.share --via tailscale    # the same address at every start (README)
python -m avatar_demo.share --new-key          # links sent earlier stop working
python -m avatar_demo.share -- --sources v2    # options after "--" go to the server

The link works only while this command runs and the computer is awake (the
command keeps a Mac from idle sleep; closing the lid still stops it). Cloudflare
gives the tunnel a new random name each time it starts, so each start, and a
tunnel that has to be replaced, means a new link; the command prints it. With
--via tailscale (Tailscale Funnel, a free account) the address stays the same.

While it runs it looks after the link: a server that stopped or hangs is started
again behind the same link, and a tunnel that is gone is replaced.

Needs `cloudflared` (README, "Public link"; no account), or `tailscale` for --via tailscale.
"""

from __future__ import annotations

import argparse
import http.client
import itertools
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import IO, Any

from .config import APP_DIR
from .public import load_or_create_key
from .server import OUTPUT_DIR, PUBLIC_KEY_FILE

TUNNEL_URL = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")  # api.… appears in error messages
CONNECTED = "Registered tunnel connection"
SERVER_SECONDS = 600.0  # loading the models
TUNNEL_SECONDS = 60.0
REACH_SECONDS = 90.0  # a new name takes some seconds to be known everywhere
RETRY_SECONDS = (30.0, 60.0, 120.0, 240.0)  # pauses after a tunnel that did not start, then give up
CHECK_SECONDS = 30.0  # between checks of the server and the link
HUNG_SECONDS = 180.0  # a server that does not answer for this long is started again
LINK_SECONDS = 600.0  # a link that worked and fails for this long, with the internet working, is replaced
MAX_RESTARTS, RESTART_WINDOW = 3, 1800.0  # more server restarts than this in the window: give up
TAILSCALE_DIR = OUTPUT_DIR / "ts"  # this computer's Tailscale identity (private, ignored by Git)
TAILSCALE_NAME = "socrates"  # the address is https://socrates.<tailnet>.ts.net
CONFIG_NAMES = ("config.yml", "config.yaml")


class ShareError(RuntimeError):
    pass


class TunnelError(ShareError):
    """The tunnel did not start; it is worth trying again."""


def find_cloudflared() -> str:
    found = shutil.which("cloudflared") or shutil.which("cloudflared", path="/opt/homebrew/bin:/usr/local/bin")
    if found is None:
        raise ShareError("cloudflared is not installed. To install it: brew install cloudflared")
    return found


def check_config(folder: Path) -> None:
    """Cloudflare does not support quick tunnels while a configuration file exists."""
    for name in CONFIG_NAMES:
        if (folder / name).exists():
            raise ShareError(f"{folder / name} belongs to another tunnel; rename it while sharing, then start again")


def port_is_free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def join_works(base: str, key: str) -> bool:
    """Whether `base`/join/<key> reaches this server (it answers with a redirect and a cookie)."""
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(f"{base}/join/{key}", timeout=10):
            return False  # the server always redirects
    except urllib.error.HTTPError as e:
        with e:
            return e.code == 303
    except (OSError, http.client.HTTPException):
        return False


class Tunnel:
    """A running cloudflared process and the public address it announced."""

    def __init__(self, command: list[str]):
        self.process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.url: str | None = None
        self.connected = threading.Event()
        self.tail: list[str] = []
        assert self.process.stdout is not None
        self._reader = threading.Thread(target=self._read, args=(self.process.stdout,), daemon=True)
        self._reader.start()

    def _read(self, lines: IO[str]) -> None:
        with lines:
            for line in lines:  # read to the end: a full pipe would stop cloudflared
                self.tail = [*self.tail[-7:], line.rstrip()]
                if self.url is None and (match := TUNNEL_URL.search(line)):
                    self.url = match.group(0)
                if CONNECTED in line:
                    self.connected.set()

    def wait_for_url(self, seconds: float) -> str:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if self.url is not None and self.connected.wait(timeout=0.2):
                return self.url
            if self.process.poll() is not None:
                self._reader.join(timeout=2)  # its last message says why
                break
            time.sleep(0.1)
        raise TunnelError(self.explain())

    def explain(self) -> str:
        messages = "\n  ".join(self.tail)
        if re.search(r"status 429|429 Too Many Requests|error code: 1015", messages):
            return "Cloudflare refused a new tunnel for now: too many requests (status 429). This is on its side."
        return (
            "The tunnel did not start. Some networks block it (it needs outgoing port 7844); "
            f"if it keeps failing, try a phone hotspot. Its last messages:\n  {messages}"
        )


class Tailscale:
    """Tailscale Funnel: a fixed https://socrates.<tailnet>.ts.net address for this computer.

    tailscaled runs as this user in userspace networking: no administrator password and no VPN
    on the Mac, and it runs only while this command does. The first start asks the author to sign
    in and to allow Funnel, each in the browser; later starts need neither.
    """

    def __init__(self, port: int, folder: Path = TAILSCALE_DIR):
        paths = [
            shutil.which(n) or shutil.which(n, path="/opt/homebrew/bin:/usr/local/bin")
            for n in ("tailscale", "tailscaled")
        ]
        cli_path, daemon_path = paths
        if cli_path is None or daemon_path is None:
            raise ShareError("Tailscale is not installed. To install it: brew install tailscale")
        self.cli_path, self.daemon_path = cli_path, daemon_path
        self.port, self.folder = port, folder
        self.socket = folder / "s.sock"
        self.process: subprocess.Popen[Any] | None = None

    def cli(self, *args: str, show: bool = False) -> subprocess.CompletedProcess[str]:
        """Run `tailscale`; with `show`, its messages (a sign-in address) go to this window."""
        command = [self.cli_path, f"--socket={self.socket}", *args]
        if show:
            return subprocess.run(command, check=False, text=True)
        return subprocess.run(command, check=False, text=True, capture_output=True, timeout=30)

    def start(self) -> str:
        self.folder.mkdir(parents=True, exist_ok=True)
        self.folder.chmod(0o700)
        self.socket.unlink(missing_ok=True)
        with (self.folder / "tailscaled.log").open("a") as log:
            self.process = subprocess.Popen(
                [
                    self.daemon_path,
                    "--tun=userspace-networking",
                    f"--statedir={self.folder}",
                    f"--socket={self.socket}",
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        deadline = time.monotonic() + 20
        while not self.socket.exists():
            if self.process.poll() is not None or time.monotonic() > deadline:
                raise ShareError(f"Tailscale did not start; see {self.folder / 'tailscaled.log'}")
            time.sleep(0.2)
        if self.status().get("BackendState") != "Running":
            print("Tailscale: sign in with the address below (first start only).", flush=True)
            if self.cli("up", f"--hostname={TAILSCALE_NAME}", show=True).returncode != 0:
                raise ShareError("Tailscale sign-in did not complete.")
        # The first time, this asks (with an address) to allow Funnel for the account, and waits.
        if self.cli("funnel", "--bg", "--yes", f"http://127.0.0.1:{self.port}", show=True).returncode != 0:
            raise ShareError("Tailscale Funnel could not be turned on; its message is above.")
        name = str(self.status().get("Self", {}).get("DNSName", "")).rstrip(".")
        if not name.endswith(".ts.net"):
            raise ShareError(f"Tailscale gave no address (got {name!r}).")
        return f"https://{name}"

    def status(self) -> dict[str, Any]:
        r = self.cli("status", "--json")
        try:
            return dict(json.loads(r.stdout))
        except ValueError:
            return {}

    def restart(self) -> str:
        stop(self.process)
        return self.start()


def stop(process: subprocess.Popen[Any] | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def wait_for_server(server: subprocess.Popen[Any], base: str, key: str, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise ShareError("The server stopped while starting; its messages are above.")
        if join_works(base, key):
            return
        time.sleep(0.5)
    raise ShareError("The server did not become ready.")


def open_tunnel(command: list[str], keep_trying: bool = False) -> tuple[Tunnel, str]:
    """A connected tunnel and its address; tries again with growing pauses while the models stay loaded."""
    pauses = itertools.chain(RETRY_SECONDS, itertools.repeat(RETRY_SECONDS[-1]) if keep_trying else (None,))
    for pause in pauses:
        print("Starting the tunnel …", flush=True)
        tunnel = Tunnel(command)
        try:
            return tunnel, tunnel.wait_for_url(TUNNEL_SECONDS)
        except TunnelError as exc:
            if pause is None:
                raise
            print(f"{exc}\nTrying again in {pause:.0f} seconds. Ctrl-C ends it.", flush=True)
        finally:
            if not tunnel.connected.is_set() or tunnel.url is None:
                stop(tunnel.process)
        time.sleep(pause)
    raise AssertionError("unreachable")


def online(host: str = "api.trycloudflare.com") -> bool:
    """Whether this computer reaches the tunnel's service (by default Cloudflare, which a new tunnel would need)."""
    try:
        socket.create_connection((host, 443), timeout=5).close()
        return True
    except OSError:
        return False


def watch(
    server: subprocess.Popen[Any], tunnel: Tunnel | Tailscale, local: str, url: str, key: str, reached: bool
) -> str:
    """Wait until something has to be started again: "server" or "tunnel".

    The link is judged only after it has worked from this computer: some networks hide new names
    from it while visitors elsewhere reach them, and a new tunnel would end a link that works.
    """
    server_ok = link_ok = time.monotonic()
    next_check = server_ok + CHECK_SECONDS
    while True:
        if server.poll() is not None:
            return "server"
        if tunnel.process is None or tunnel.process.poll() is not None:
            return "tunnel"
        if time.monotonic() >= next_check:
            answers = join_works(local, key)
            now = time.monotonic()
            if answers:
                server_ok = now
            elif now - server_ok > HUNG_SECONDS:
                return "server"
            if answers and join_works(url, key):
                reached, link_ok = True, time.monotonic()
            elif not answers or not reached or not online():
                link_ok = time.monotonic()  # not the tunnel's fault, or not known
            elif time.monotonic() - link_ok > LINK_SECONDS:
                return "tunnel"
            next_check = time.monotonic() + CHECK_SECONDS
        time.sleep(min(1.0, CHECK_SECONDS))


def server_command(port: int, server_args: list[str]) -> list[str]:
    return [sys.executable, "-m", "avatar_demo.server", *server_args, "--public", "--port", str(port)]


def announce(url: str, key: str, reached: bool, fixed: bool = False) -> None:
    print("\n" + "=" * 72)
    print("Public link (send it whole):\n")
    print(f"  {url}/join/{key}\n")
    if reached:
        print("Checked: the link reaches this computer.")
    else:
        print("Not confirmed from this computer yet. Open it on a phone (not on this Wi-Fi) before sending it.")
    print("It works while this window stays open, the lid is open and the computer is online.")
    if fixed:
        print("This address stays the same at every start (Tailscale).")
    print("Press Ctrl-C to end it.")
    print("=" * 72 + "\n", flush=True)


def confirm(url: str, key: str, server: subprocess.Popen[Any], tunnel: Tunnel | Tailscale) -> bool:
    time.sleep(5)  # asking before the new name exists makes this computer remember that it does not
    deadline = time.monotonic() + REACH_SECONDS
    while time.monotonic() < deadline and server.poll() is None and tunnel.process and tunnel.process.poll() is None:
        if join_works(url, key):
            return True
        time.sleep(3)
    return False


def _interrupt(*_: object) -> None:
    raise KeyboardInterrupt


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument(
        "--via",
        choices=["cloudflare", "tailscale"],
        default="cloudflare",
        help="cloudflare: no account, a new address at each start (default); tailscale: a fixed address",
    )
    p.add_argument("--new-key", action="store_true", help="Make a new key; links sent earlier stop working")
    p.add_argument("server_args", nargs="*", help='After "--": options for avatar_demo.server')
    a = p.parse_args(argv)
    server: subprocess.Popen[Any] | None = None
    tunnel: Tunnel | Tailscale | None = None
    awake: subprocess.Popen[Any] | None = None
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, _interrupt)
    try:
        # Everything that can be refused is checked before the models are loaded.
        relay = Tailscale(a.port) if a.via == "tailscale" else None
        if relay is None:
            cloudflared = find_cloudflared()
            check_config(Path.home() / ".cloudflared")
        if not port_is_free(a.port):
            raise ShareError(f"Port {a.port} is in use (another demo server?). Stop it, or add --port 8001")
        if a.new_key:
            PUBLIC_KEY_FILE.unlink(missing_ok=True)
        key = load_or_create_key(PUBLIC_KEY_FILE)
        local = f"http://127.0.0.1:{a.port}"
        server_args = list(a.server_args)
        if relay is not None:
            tunnel = relay  # stopped at the end, also when the server fails to start
            fixed_url = relay.start()
            server_args += ["--public-host", fixed_url.removeprefix("https://")]
        command = server_command(a.port, server_args)
        server = subprocess.Popen(command, cwd=APP_DIR)
        if shutil.which("caffeinate"):
            awake = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])  # ends with this command
        wait_for_server(server, local, key, SERVER_SECONDS)
        if relay is not None:
            url = fixed_url
        else:
            tunnel_command = [cloudflared, "tunnel", "--no-autoupdate", "--url", local]
            tunnel, url = open_tunnel(tunnel_command)
        assert tunnel is not None
        reached = confirm(url, key, server, tunnel)
        announce(url, key, reached, fixed=relay is not None)
        restarts: list[float] = []
        while True:
            if watch(server, tunnel, local, url, key, reached) == "server":
                now = time.monotonic()
                restarts = [t for t in restarts if now - t < RESTART_WINDOW]
                if len(restarts) >= MAX_RESTARTS:
                    raise ShareError("The server keeps stopping; its messages are above.")
                restarts.append(now)
                print(
                    f"{time.strftime('%H:%M')} The server stopped. Starting it again; the link stays the same.",
                    flush=True,
                )
                stop(server)
                server = subprocess.Popen(command, cwd=APP_DIR)
                try:
                    wait_for_server(server, local, key, SERVER_SECONDS)
                    print(f"{time.strftime('%H:%M')} The server is back.", flush=True)
                except ShareError as exc:
                    print(exc, flush=True)  # watch() sees it and it counts as another restart
            elif relay is not None:
                print(
                    f"{time.strftime('%H:%M')} Tailscale stopped. Starting it again; the link stays the same.",
                    flush=True,
                )
                relay.restart()
            else:
                print(
                    f"{time.strftime('%H:%M')} The tunnel stopped. Starting a new one; the link will change.",
                    flush=True,
                )
                stop(tunnel.process)
                time.sleep(5)
                tunnel, url = open_tunnel(tunnel_command, keep_trying=True)
                reached = confirm(url, key, server, tunnel)
                announce(url, key, reached)
    except KeyboardInterrupt:
        print("\nThe public link is closed.", flush=True)
        return 0
    except (ShareError, ValueError) as exc:
        print(f"\n{exc}", file=sys.stderr, flush=True)
        return 1
    finally:
        stop(tunnel.process if tunnel is not None else None)
        stop(server)
        stop(awake)


if __name__ == "__main__":
    sys.exit(main())
