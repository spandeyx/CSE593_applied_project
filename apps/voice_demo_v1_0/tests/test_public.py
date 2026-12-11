"""Public link: the key and cookie, hosts and headers, the shared queue, session limits, the launcher."""

import http.client
import json
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from fakes import FakeBackend
from test_server import ANSWER, LiveServer, SlowBackend

from avatar_demo import public, server, share
from avatar_demo.public import COOKIE, LINK_NEEDED, QUEUE_FULL, TurnQueue, load_or_create_key
from avatar_demo.server import SessionStore, StoreFullError

KEY = "test-key-0123456789"


class Visitor:
    """One browser: keeps its cookie; speaks to the server under a chosen host name."""

    def __init__(self, srv, host="quiet-river.trycloudflare.com", join=True):
        self.srv, self.host, self.cookie = srv, host, None
        if join:
            status, headers, _ = self.request("GET", f"/join/{KEY}")
            assert status == 303, status
            self.cookie = headers["Set-Cookie"].split(";")[0]

    def open(self, method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.srv.port, timeout=20)
        headers = {"Host": self.host, "Content-Type": "application/json"}
        if self.cookie:
            headers["Cookie"] = self.cookie
        conn.request(method, path, body=None if body is None else json.dumps(body), headers=headers)
        return conn, conn.getresponse()

    def request(self, method, path, body=None):
        conn, r = self.open(method, path, body)
        try:
            return r.status, r.headers, r.read().decode()
        finally:
            conn.close()

    def session(self):
        status, _, body = self.request("POST", "/api/sessions", {"voice": True})
        assert status == 201, (status, body)
        return json.loads(body)["session_id"]

    def turn(self, sid, text="What is courage?"):
        status, _, body = self.request("POST", f"/api/sessions/{sid}/turn", {"text": text})
        return status, [json.loads(line) for line in body.splitlines()] if status == 200 else json.loads(body)


class AccessTests(unittest.TestCase):
    def test_nothing_is_served_without_the_link(self):
        with LiveServer(FakeBackend(), public_key=KEY) as srv:
            stranger = Visitor(srv, join=False)
            for method, path in (
                ("GET", "/"),
                ("GET", "/app.js"),
                ("GET", "/api/health"),
                ("POST", "/api/sessions"),
                ("POST", "/api/transcribe"),
                ("GET", "/openapi.json"),
                ("GET", "/join/wrong-key-0123456789"),
                ("GET", "/join/"),
                ("GET", "/join/caf%C3%A9"),
            ):
                status, headers, body = stranger.request(method, path, {} if method == "POST" else None)
                self.assertEqual(status, 401, path)
                self.assertIn(LINK_NEEDED, body)
                self.assertNotIn(KEY, body)
                self.assertIsNone(headers["Set-Cookie"])
            self.assertEqual(len(srv.app.state.store), 0)

    def test_the_link_opens_the_page_and_a_conversation(self):
        with LiveServer(FakeBackend([{"raw": ANSWER}]), public_key=KEY) as srv:
            visitor = Visitor(srv)
            status, _, page = visitor.request("GET", "/")
            self.assertEqual(status, 200)
            self.assertIn("<title>Socratic Dialogue</title>", page)
            health = json.loads(visitor.request("GET", "/api/health")[2])
            self.assertTrue(health["public"])
            status, events = visitor.turn(visitor.session())
            self.assertEqual((status, events[-1]["answer"]), (200, ANSWER))
            self.assertNotIn("waiting", [e.get("status") for e in events])

    def test_cookie_is_signed_private_and_secure_outside_this_computer(self):
        with LiveServer(FakeBackend(), public_key=KEY) as srv:
            _, headers, _ = Visitor(srv, join=False).request("GET", f"/join/{KEY}")
            cookie = headers["Set-Cookie"]
            for part in ("HttpOnly", "SameSite=Lax", "Secure"):
                self.assertIn(part, cookie)
            self.assertNotIn(KEY, cookie)
            _, headers, _ = Visitor(srv, host="127.0.0.1", join=False).request("GET", f"/join/{KEY}")
            self.assertNotIn("Secure", headers["Set-Cookie"])  # plain http on this computer
            forged = Visitor(srv, join=False)
            for value in ("someone." + "0" * 64, "someone", ".", "", "\xe9.\xe9"):
                forged.cookie = f"{COOKIE}={value}"
                self.assertEqual(forged.request("GET", "/")[0], 401, value)

    def test_opening_the_link_again_keeps_the_visitor(self):
        with LiveServer(FakeBackend(), public_key=KEY) as srv:
            status, headers, _ = Visitor(srv).request("GET", f"/join/{KEY}")
            self.assertEqual(status, 303)
            self.assertIsNone(headers["Set-Cookie"])

    def test_other_host_names_are_refused(self):
        with LiveServer(FakeBackend(), public_key=KEY) as srv:
            for host in ("evil.example", "trycloudflare.com.evil.example", "eviltrycloudflare.com", ""):
                self.assertEqual(Visitor(srv, host=host, join=False).request("GET", f"/join/{KEY}")[0], 400, host)

    def test_a_fixed_host_name_is_answered_exactly(self):
        name = "socrates.tail1234.ts.net"
        with LiveServer(FakeBackend(), public_key=KEY, public_hosts=(public.host_name(name),)) as srv:
            self.assertEqual(Visitor(srv, host=name).request("GET", "/")[0], 200)
            for host in ("other.tail1234.ts.net", "socrates.tail1234.ts.net.evil.example", "tail1234.ts.net"):
                self.assertEqual(Visitor(srv, host=host, join=False).request("GET", f"/join/{KEY}")[0], 400, host)
        for bad in ("*.ts.net", "ts.net:443", "https://a.ts.net", "a..b", "-a.ts.net", ""):
            with self.assertRaises(ValueError):
                public.host_name(bad)

    def test_security_headers_on_every_answer(self):
        with LiveServer(FakeBackend(), public_key=KEY) as srv:
            visitor = Visitor(srv)
            for path in ("/", "/app.js", "/api/health", "/missing", "/join/wrong"):
                headers = visitor.request("GET", path)[1]
                self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
                self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
                self.assertEqual(headers["Referrer-Policy"], "no-referrer")  # the key never leaves in a Referer
            self.assertEqual(visitor.request("GET", "/app.js")[1]["Cache-Control"], "private, no-cache")

    def test_import_map_is_allowed_by_hash_and_inline_scripts_are_not(self):
        policy = public.content_security_policy('<script type="importmap">{}</script><script src="app.js"></script>')
        scripts = next(p for p in policy.split("; ") if p.startswith("script-src"))
        self.assertEqual(scripts.count("sha256-"), 1)
        self.assertIn("'sha256-RBNvo1WzZ4oRRq0W9+hknpT7T8If536DEMBg9hyq/4o='", scripts)  # SHA-256 of "{}"
        self.assertNotIn("unsafe-inline", scripts)

    def test_local_server_is_unchanged(self):
        with LiveServer(FakeBackend()) as srv:
            status, health = srv.json("GET", "/api/health")
            self.assertEqual((status, health["public"], health["conversations_saved"]), (200, False, True))
            self.assertEqual(srv.call("GET", f"/join/{KEY}")[0], 404)


class LogTests(unittest.TestCase):
    def files_after_a_turn(self, **kwargs):
        with LiveServer(FakeBackend([{"raw": ANSWER}]), public_key=KEY, **kwargs) as srv:
            visitor = Visitor(srv)
            saved = json.loads(visitor.request("GET", "/api/health")[2])["conversations_saved"]
            self.assertEqual(visitor.turn(visitor.session())[0], 200)
            return saved, list(Path(srv.tmp.name).rglob("*"))

    def test_nothing_is_written_when_the_log_is_off(self):
        self.assertEqual(self.files_after_a_turn(keep_log=False), (False, []))

    def test_log_on_is_reported_to_the_page(self):
        saved, files = self.files_after_a_turn(keep_log=True)
        self.assertTrue(saved)
        self.assertEqual(len(files), 1)


class QueueTests(unittest.TestCase):
    def start_turn(self, visitor):
        conn, response = visitor.open("POST", f"/api/sessions/{visitor.session()}/turn", {"text": "Why?"})
        self.addCleanup(conn.close)
        return response

    def test_second_visitor_waits_is_told_and_is_answered(self):
        with LiveServer(SlowBackend(sentences=10), public_key=KEY) as srv:
            first = self.start_turn(Visitor(srv))
            self.assertEqual(json.loads(first.readline())["type"], "text")
            second = Visitor(srv)
            status, events = second.turn(second.session())
            self.assertEqual(status, 200)
            self.assertEqual(events[0], {"type": "status", "status": "waiting"})
            self.assertEqual(events[-1]["status"], "OK")
            self.assertEqual(json.loads(first.read().splitlines()[-1])["status"], "OK")

    def test_full_queue_is_refused_and_places_are_given_back(self):
        backend = SlowBackend(sentences=400)
        with LiveServer(backend, public_key=KEY) as srv:
            first = Visitor(srv)
            sid = first.session()
            conn, response = first.open("POST", f"/api/sessions/{sid}/turn", {"text": "Why?"})
            self.addCleanup(conn.close)
            response.readline()
            waiting = [self.start_turn(Visitor(srv)) for _ in range(public.MAX_WAITING)]
            for r in waiting:
                self.assertEqual(json.loads(r.readline())["status"], "waiting")
            late = Visitor(srv)
            late_sid = late.session()
            self.assertEqual(late.turn(late_sid), (503, {"detail": QUEUE_FULL}))
            for r in waiting:
                r.close()
            backend.text = "Short answer."
            first.request("POST", f"/api/sessions/{sid}/cancel", {})
            deadline = time.monotonic() + 10
            while (result := late.turn(late_sid))[0] != 200 and time.monotonic() < deadline:
                time.sleep(0.1)
            self.assertEqual(result[0], 200)  # not 409: the refused turn left no trace
            self.assertEqual(result[1][-1]["answer"], "Short answer.")

    def test_stop_while_waiting(self):
        with LiveServer(SlowBackend(sentences=400), public_key=KEY) as srv:
            self.start_turn(Visitor(srv)).readline()
            visitor = Visitor(srv)
            sid = visitor.session()
            conn, response = visitor.open("POST", f"/api/sessions/{sid}/turn", {"text": "Why?"})
            self.addCleanup(conn.close)
            self.assertEqual(json.loads(response.readline())["status"], "waiting")
            visitor.request("POST", f"/api/sessions/{sid}/cancel", {})
            self.assertEqual(
                json.loads(response.readline()),
                {"type": "done", "status": "CANCELLED", "answer": "", "is_answer": False},
            )

    def test_first_come_first_served(self):
        queue, order, cancel = TurnQueue(max_waiting=3), [], threading.Event()
        tickets = [queue.reserve() for _ in range(4)]
        self.assertIsNone(queue.reserve())

        def run(i):
            self.assertTrue(queue.wait(tickets[i], cancel, lambda: None))
            order.append(i)
            queue.release(tickets[i])

        threads = [threading.Thread(target=run, args=(i,)) for i in (3, 1, 2)]
        for t in threads:
            t.start()
        time.sleep(0.1)
        self.assertEqual(order, [])
        run(0)
        for t in threads:
            t.join(timeout=5)
        self.assertEqual(order, [0, 1, 2, 3])

    def test_silent_stream_sends_pings(self):
        with mock.patch.object(server, "PING_SECONDS", 0.05), LiveServer(SlowBackend(2, delay=0.2)) as srv:
            _, events = srv.turn(srv.session(), "Why?")
        self.assertIn({"type": "ping"}, events)
        self.assertEqual(events[-1]["type"], "done")


class SessionLimitTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0

    def store(self, **kw):
        return SessionStore(lambda voice: object(), clock=lambda: self.now, **kw)

    def test_reloads_replace_only_the_visitors_own_conversations(self):
        store = self.store(max_sessions=10, max_per_owner=2, protected_seconds=600)
        other, _ = store.create(True, "other")
        mine = []
        for _ in range(5):
            self.now += 1
            mine.append(store.create(True, "me")[0])
        store.get(other)
        self.assertEqual(len(store), 3)
        for sid in mine[:3]:
            with self.assertRaises(KeyError):
                store.get(sid)
        for sid in mine[3:]:
            store.get(sid)

    def test_visitor_with_all_answers_running_is_refused(self):
        store = self.store(max_per_owner=1)
        _, session = store.create(True, "me")
        store.begin_turn(session)
        with self.assertRaises(StoreFullError):
            store.create(True, "me")

    def test_recent_conversations_are_kept_when_full(self):
        store = self.store(max_sessions=1, max_per_owner=3, protected_seconds=600)
        old, _ = store.create(True, "a")
        self.now = 599
        with self.assertRaises(StoreFullError):
            store.create(True, "b")
        self.now = 600
        store.create(True, "b")
        with self.assertRaises(KeyError):
            store.get(old)


class KeyFileTests(unittest.TestCase):
    def test_key_is_private_and_stays_the_same(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "key.txt"
            key = load_or_create_key(path)
            self.assertGreaterEqual(len(key), 20)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(load_or_create_key(path), key)
            path.write_text("short")
            with self.assertRaises(ValueError):
                load_or_create_key(path)


class ShareTests(unittest.TestCase):
    def tunnel(self, script):
        t = share.Tunnel([sys.executable, "-u", "-c", script])
        self.addCleanup(share.stop, t.process)
        return t

    def test_address_is_read_once_connected(self):
        t = self.tunnel(
            "import time\n"
            "print('INF Requesting new quick Tunnel on trycloudflare.com...')\n"
            "print('INF |  https://quiet-river-four.trycloudflare.com  |')\n"
            "print('INF Registered tunnel connection connIndex=0')\ntime.sleep(30)"
        )
        self.assertEqual(t.wait_for_url(10), "https://quiet-river-four.trycloudflare.com")

    def test_failed_tunnel_explains_itself(self):
        t = self.tunnel("print('ERR Post \"https://api.trycloudflare.com/tunnel\": timeout')")
        t.process.wait(timeout=10)
        with self.assertRaisesRegex(share.ShareError, "phone hotspot"):
            t.wait_for_url(2)
        self.assertIsNone(t.url)

    def test_refused_tunnel_is_tried_again_then_given_up(self):
        refused = "print('quick tunnel provisioning failed with status 429: [10000] Tunnelstore request failed')"
        works = "import time; print('https://a-b.trycloudflare.com Registered tunnel connection'); time.sleep(30)"
        with tempfile.TemporaryDirectory() as tmp, mock.patch("builtins.print") as printed:
            flag = Path(tmp) / "second"
            script = (
                f"import pathlib\np = pathlib.Path({str(flag)!r})\nif p.exists():\n    {works}\np.touch()\n{refused}"
            )
            with mock.patch.object(share, "RETRY_SECONDS", (0.05,)):
                tunnel, url = share.open_tunnel([sys.executable, "-u", "-c", script])
                self.addCleanup(share.stop, tunnel.process)
                self.assertEqual(url, "https://a-b.trycloudflare.com")
                self.assertIsNone(tunnel.process.poll())
                self.assertIn("status 429", str(printed.call_args_list))
                self.assertNotIn("hotspot", str(printed.call_args_list))
                with self.assertRaisesRegex(share.TunnelError, "429"):
                    share.open_tunnel([sys.executable, "-u", "-c", refused])

    def test_replacing_a_tunnel_is_not_given_up(self):
        attempts = [share.TunnelError("429")] * 8 + ["https://a-b.trycloudflare.com"]
        with (
            mock.patch.object(share, "Tunnel") as tunnel,
            mock.patch.object(share, "RETRY_SECONDS", (0.0, 0.0)),
            mock.patch("builtins.print"),
        ):
            tunnel.return_value.process.poll.return_value = 1
            tunnel.return_value.wait_for_url.side_effect = attempts
            self.assertEqual(share.open_tunnel(["x"], keep_trying=True)[1], "https://a-b.trycloudflare.com")

    def watched(self, local=True, link=True, internet=True, reached=True, seconds=0.6):
        """What watch() decides while its checks give these answers, or None if it goes on watching."""
        server_process, tunnel = mock.Mock(), mock.Mock()
        tunnel.process.poll.return_value = None
        end = time.monotonic() + seconds

        def poll():
            if time.monotonic() > end:
                raise TimeoutError
            return None

        server_process.poll.side_effect = poll
        answers = {"local": local, "link": link}
        with (
            mock.patch.multiple(share, CHECK_SECONDS=0.01, HUNG_SECONDS=0.2, LINK_SECONDS=0.2),
            mock.patch.object(share, "join_works", lambda base, key: answers[base]),
            mock.patch.object(share, "online", lambda: internet),
        ):
            try:
                return share.watch(server_process, tunnel, "local", "link", KEY, reached)
            except TimeoutError:
                return None

    def test_only_what_failed_is_started_again(self):
        self.assertIsNone(self.watched())
        self.assertEqual(self.watched(local=False), "server")  # hangs
        self.assertEqual(self.watched(local=False, link=False), "server")
        self.assertEqual(self.watched(link=False), "tunnel")
        self.assertIsNone(self.watched(link=False, internet=False))  # offline: a new tunnel would not help
        self.assertIsNone(self.watched(link=False, reached=False))  # never seen from here: not judged

    def run_share(self, server_script, during):
        """main() with stand-ins for the server and cloudflared; `during(printed)` runs beside it."""
        with share.socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        tunnel = "import time; print('https://a-b.trycloudflare.com Registered tunnel connection'); time.sleep(60)"
        real_open, printed = share.open_tunnel, []
        handlers = {sig: share.signal.getsignal(sig) for sig in (share.signal.SIGTERM, share.signal.SIGHUP)}
        self.addCleanup(lambda: [share.signal.signal(sig, h) for sig, h in handlers.items()])
        opened = mock.Mock(side_effect=lambda command, **kw: real_open([sys.executable, "-u", "-c", tunnel], **kw))
        with tempfile.TemporaryDirectory() as tmp:
            key_file = Path(tmp) / "key.txt"
            load_or_create_key(key_file)
            with (
                mock.patch.object(share, "PUBLIC_KEY_FILE", key_file),
                mock.patch.object(share, "find_cloudflared", return_value="cloudflared"),
                mock.patch.object(share, "check_config"),
                mock.patch.object(share, "confirm", return_value=False),
                mock.patch.object(share, "open_tunnel", opened),
                mock.patch.object(
                    share, "server_command", lambda port, _: [sys.executable, "-c", server_script, str(port)]
                ),
                mock.patch("builtins.print", lambda *a, **_: printed.append(" ".join(map(str, a)))),
            ):
                beside = threading.Thread(target=during, args=(printed, port), daemon=True)
                beside.start()
                code = share.main(["--port", str(port)])
                beside.join(timeout=10)
        self.assertTrue(share.port_is_free(port))  # nothing left running
        return code, printed, opened.call_count

    SERVER = (
        "import http.server, os, sys\n"
        "class H(http.server.BaseHTTPRequestHandler):\n"
        "    def do_GET(self):\n"
        "        if self.path == '/crash': os._exit(1)\n"
        "        self.send_response(303); self.end_headers()\n"
        "    def log_message(self, *a): pass\n"
        "http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()"
    )

    def crash(self, printed, port, times):
        for n in range(times):
            deadline = time.monotonic() + 20
            ready = "Public link" if n == 0 else "The server is back."
            while sum(ready in line for line in printed) < max(1, n) and time.monotonic() < deadline:
                time.sleep(0.05)
            with self.assertRaises((OSError, http.client.HTTPException)):
                share.urllib.request.urlopen(f"http://127.0.0.1:{port}/crash", timeout=5)

    def test_crashed_server_comes_back_behind_the_same_link(self):
        def during(printed, port):
            self.crash(printed, port, 1)
            deadline = time.monotonic() + 20
            while not any("server is back" in line for line in printed) and time.monotonic() < deadline:
                time.sleep(0.05)
            share.os.kill(share.os.getpid(), share.signal.SIGTERM)

        code, printed, tunnels = self.run_share(self.SERVER, during)
        self.assertEqual((code, tunnels), (0, 1))  # one tunnel: the address did not change
        self.assertTrue(any("server is back" in line for line in printed), printed)

    def test_server_that_keeps_crashing_is_given_up(self):
        code, printed, tunnels = self.run_share(self.SERVER, lambda p, port: self.crash(p, port, 4))
        self.assertEqual((code, tunnels), (1, 1))
        self.assertIn("keeps stopping", " ".join(printed))

    def test_tailscale_gives_its_fixed_address(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, bin_dir = Path(tmp) / "ts", Path(tmp) / "bin"
            bin_dir.mkdir()
            calls = Path(tmp) / "calls.txt"
            (bin_dir / "tailscaled").write_text(
                "#!/bin/sh\nfor a; do case $a in --socket=*) touch ${a#--socket=};; esac; done\nexec sleep 60\n"
            )
            (bin_dir / "tailscale").write_text(
                f'#!/bin/sh\necho "$@" >> {calls}\n'
                "case \"$*\" in *'status --json'*) "
                'echo \'{"BackendState": "Running", "Self": {"DNSName": "socrates.tail1234.ts.net."}}\';; esac\n'
            )
            for f in bin_dir.iterdir():
                f.chmod(0o755)
            with mock.patch("shutil.which", side_effect=lambda name, path=None: str(bin_dir / name)):
                relay = share.Tailscale(8123, folder)
            self.addCleanup(lambda: share.stop(relay.process))
            self.assertEqual(relay.start(), "https://socrates.tail1234.ts.net")
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)  # holds this computer's identity
            used = calls.read_text()
            self.assertIn("funnel --bg --yes http://127.0.0.1:8123", used)
            self.assertNotIn(" up ", f" {used} ")  # already signed in: no sign-in step
            first = relay.process
            relay.restart()
            self.assertIsNotNone(first.poll())

    def test_link_check_tells_this_server_from_others(self):
        with LiveServer(FakeBackend(), public_key=KEY) as srv:
            base = f"http://127.0.0.1:{srv.port}"
            self.assertTrue(share.join_works(base, KEY))
            self.assertFalse(share.join_works(base, "another-key-0123456789"))
            self.assertFalse(share.port_is_free(srv.port))
        with LiveServer(FakeBackend()) as srv:
            self.assertFalse(share.join_works(f"http://127.0.0.1:{srv.port}", KEY))
        self.assertFalse(share.join_works(f"http://127.0.0.1:{srv.port}", KEY))  # stopped

    def test_missing_program_and_foreign_config_stop_early(self):
        with mock.patch("shutil.which", return_value=None), self.assertRaisesRegex(share.ShareError, "brew install"):
            share.find_cloudflared()
        with tempfile.TemporaryDirectory() as tmp:
            share.check_config(Path(tmp))
            (Path(tmp) / "config.yml").touch()
            with self.assertRaises(share.ShareError):
                share.check_config(Path(tmp))


if __name__ == "__main__":
    unittest.main()
