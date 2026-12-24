"""The local server: only the game's own page may use the API, and a stopped database is reported at once."""
import asyncio
import json
import re
import socket
import time
import unittest
from unittest import mock

from tests import helpers
from datashift import game
from datashift.checks import base
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.server import app

HOST = "127.0.0.1:8765"


def request(method: str, path: str, content: bytes = b"", **headers) -> tuple[int, dict]:
    """Send one request straight to the app, with exactly these headers (underscores become dashes)."""
    path, _, query = path.partition("?")
    headers.setdefault("host", HOST)
    raw = [(k.replace("_", "-").encode(), v.encode()) for k, v in headers.items()]
    out = {"status": 0, "body": b""}
    body = [{"type": "http.request", "body": content, "more_body": False}]

    async def receive():
        if not body:
            await asyncio.Event().wait()  # like a browser: the request is sent once, then it waits for the answer
        return body.pop()

    async def send(message):
        if message["type"] == "http.response.start":
            out["status"] = message["status"]
        elif message["type"] == "http.response.body":
            out["body"] += message.get("body", b"")

    asyncio.run(app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "path": path,
                     "raw_path": path.encode(), "query_string": query.encode(), "headers": raw, "scheme": "http",
                     "server": ("127.0.0.1", 8765), "client": ("127.0.0.1", 1), "root_path": ""}, receive, send))
    try:
        return out["status"], json.loads(out["body"])
    except ValueError:
        return out["status"], {}


class OwnPageOnlyTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()
        s = game.load()
        s["completed"]["0.1"] = {"stars": 3, "at": "x"}
        game.save(s)

    def test_other_websites_cannot_reset_the_game(self):
        for headers in ({"origin": "https://evil.example"}, {"origin": "null"}, {"origin": "http://localhost:3000"},
                        {"origin": "http://127.0.0.1:9999"}, {"sec_fetch_site": "cross-site"},
                        {"host": "evil.example:8765", "origin": "http://evil.example:8765"}):
            status, body = request("POST", "/api/reset", **headers)
            self.assertEqual(status, 403, headers)
            self.assertIn("detail", body)
            self.assertIn("0.1", game.load()["completed"], headers)

    def test_other_websites_cannot_read_the_game(self):
        self.assertEqual(request("GET", "/api/game", host="evil.example:8765")[0], 403)  # DNS rebinding
        self.assertEqual(request("GET", "/api/game", sec_fetch_site="cross-site")[0], 403)

    def test_the_games_own_page_works(self):
        for host in (HOST, "localhost:8765", "[::1]:8765", "localhost:8799"):
            status, body = request("GET", "/api/game", host=host, sec_fetch_site="same-origin")
            self.assertEqual((status, body["player"]["missions_done"]), (200, 1), host)
            for path in ("/api/reset", "/api/restore"):
                self.assertEqual(request("POST", path, host=host, origin=f"http://{host}",
                                         sec_fetch_site="same-origin")[0], 200, (host, path))
        self.assertEqual(request("GET", "/api/game")[0], 200)  # curl and scripts send no Origin
        self.assertEqual(request("GET", "/", sec_fetch_site="cross-site")[0], 200)  # a link to the game still opens it

    def test_reset_and_restore_over_http(self):
        own = {"origin": f"http://{HOST}"}
        status, body = request("POST", "/api/reset", **own)
        self.assertEqual((status, body["backup"]["tasks"]), (200, 1))
        self.assertEqual(request("POST", "/api/restore", **own), (200, {"ok": True, "tasks": 1}))
        status, body = request("POST", "/api/restore", **own)
        self.assertEqual((status, body["detail"]), (400, "There's no backup to bring back."))


class StoppedDatabaseTest(unittest.TestCase):
    def test_a_stopped_database_fails_fast(self):
        helpers.fresh_root()
        with socket.socket() as s:  # a port that's surely free
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        (ROOT / ".env").write_text(f"POSTGRES_USER=x\nPOSTGRES_PASSWORD=x\nPOSTGRES_DB=x\nPOSTGRES_PORT={port}\n")
        start = time.monotonic()
        with self.assertRaises(base.DatabaseError) as caught:
            base.connect()
        self.assertLess(time.monotonic() - start, 4)
        self.assertIn("docker compose up -d", str(caught.exception))
        self.assertEqual(game.company_stats(), {"online": False})

    def test_a_database_on_one_address_only_is_found_at_once(self):
        """`127.0.0.1:5432:5432` in docker-compose.yml is a good idea, and it must not make every check wait."""
        helpers.fresh_root()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
            port = s.getsockname()[1]
            (ROOT / ".env").write_text(f"POSTGRES_USER=x\nPOSTGRES_PASSWORD=x\nPOSTGRES_DB=x\nPOSTGRES_PORT={port}\n")
            start = time.monotonic()
            with mock.patch("psycopg.connect") as connect:
                base.connect()
        self.assertLess(time.monotonic() - start, 2)
        self.assertEqual((connect.call_args.kwargs["host"], connect.call_args.kwargs["hostaddr"]), ("localhost", "127.0.0.1"))

    def test_the_guide_sets_a_connection_timeout(self):
        blocks = re.findall(r"```python\n(.*?)```", MISSIONS["1.3"]["body"], re.S)
        code = "\n\n".join(blocks)
        compile(code, "generate.py", "exec")  # the pasted pieces fit together
        self.assertIn("connect_timeout=", code)


if __name__ == "__main__":
    unittest.main()
