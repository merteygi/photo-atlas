import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import dashboard as app
import portable


class Security(unittest.TestCase):
    def test_private_routes(self):
        with app.Server(("127.0.0.1", 0), app.Handler) as server:
            host = "127.0.0.1:%s" % server.server_port
            with patch.multiple(app, create=True, host=host, prefix="/secret/",
                                files={"photos": ("application/json", b"[]")}):
                thread = threading.Thread(target=server.serve_forever)
                thread.start()
                try:
                    for path, headers, expected in [
                        ("/photos", {}, 404),
                        ("/secret/photos", {"Host": "invalid.example"}, 404),
                        ("/secret/photos", {"Sec-Fetch-Site": "cross-site"}, 404),
                        ("/secret/../dashboard.py", {}, 404),
                        ("/secret/photos", {}, 200),
                    ]:
                        conn = http.client.HTTPConnection(host, timeout=3)
                        conn.request("GET", path, headers=headers)
                        response = conn.getresponse()
                        self.assertEqual(response.status, expected)
                        if expected == 200:
                            self.assertEqual(response.getheader("Cache-Control"), "no-store")
                            self.assertEqual(response.read(), b"[]")
                        conn.close()
                finally:
                    server.shutdown()
                    thread.join()

    def test_cache(self):
        with tempfile.TemporaryDirectory() as d:
            # Portable storage lives under an already resolved application path.
            # The system temp parent can itself be an OS alias or short name.
            base = Path(d).resolve(strict=True) / "PhotoAtlasData"
            portable.check_cache(base)
            base.mkdir()
            portable.check_cache(base)
            (base / "sources.sqlite").touch()
            with patch("scan.linked", side_effect=lambda p: p.name == "sources.sqlite"):
                with self.assertRaises(SystemExit):
                    portable.check_cache(base)

    def test_separate_sources(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            with self.assertRaises(SystemExit):
                app.read_sources([base], base / "cache")
