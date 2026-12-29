import http.client
import json
import tempfile
from pathlib import Path
from threading import Thread
import unittest

from workbench.server import Server
from workbench.service import Service
from workbench.store import Store


class TransportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.server = Server(Service(Store(Path(cls.temp.name))))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls.temp.cleanup()

    def send(self, path, method="POST", **headers):
        httpc = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=6)
        req = {"Content-Type": "application/json", "Origin": self.server.origin,
               "X-Hex-Key": self.server.token}
        req.update(headers)
        try:
            httpc.request(method, path, body=b"{}" if method == "POST" else None, headers=req)
            res = httpc.getresponse()
            return res.status, res.headers, res.read()
        finally:
            httpc.close()

    def test_server_returns_demo_with_proof(self):
        status, _, body = self.send("/api/open")
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["items"]), 5)

    def test_wrong_origin_key_or_host(self):
        for h in ({"X-Hex-Key": "wrong"}, {"Origin": "null"}, {"Host": "other.invalid"}):
            status, _, _ = self.send("/api/export", **h)
            self.assertEqual(status, 403)
        self.assertEqual(self.send("/api/export", **{"Content-Type":"text/plain"})[0], 400)

    def test_no_filesystem_or_token_disclosure(self):
        for path in ("/../run.py", "/.git/config", "/study.sqlite3", "/api/open", "/workbench/model.py"):
            self.assertEqual(self.send(path, "GET")[0], 404)
        status, headers, html = self.send("/", "GET")
        self.assertEqual(status, 200)
        self.assertNotIn(self.server.token.encode(), html)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIsNone(headers["Access-Control-Allow-Origin"])

    def test_ui_assets(self):
        for item in ("app.js", "shared.js", "library.js", "map.js", "practice.js", "style.css",
                     "logo.svg", "echoes.md"):
            self.assertEqual(self.send("/"+item, "GET")[0], 200)


if __name__ == "__main__":
    unittest.main()
