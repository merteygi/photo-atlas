"""Defensive regressions use only temporary application data and generated images."""
import contextlib
import http.client
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

from PIL import Image

import dashboard as app
import guards
import locations
import portable
import scan


class DrivePolicy(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.library = self.base / "PhotoAtlas"
        self.data = self.library / "PhotoAtlasData"
        self.album = self.base / "Images"
        self.album.mkdir()
        self.data.mkdir(parents=True)
        self.p = self.album / "test.jpg"
        Image.new("RGB", (72, 30), "green").save(self.p)
        self.orig = self.p.read_bytes()
        self.roots = {"Images": self.album}
        self.row = dict(scan.inspect_photo(self.p), source="Images", path="test.jpg", tags="photo")

    def tearDown(self):
        self.assertEqual(self.p.read_bytes(), self.orig)

    def test_allowed_formats(self):
        for fmt in sorted(set(guards.FORMATS.values())):
            with self.subTest(fmt=fmt):
                suffix = next(k for k, v in guards.FORMATS.items() if v == fmt)
                photo = self.album / ("sample" + suffix)
                Image.new("RGB", (32, 24), "green").save(photo, format=fmt)
                with guards.picture(photo) as im:
                    self.assertEqual(im.size, (32, 24))
                    im.load()

    def test_limits_apply_to_index_and_viewer(self):
        with patch.object(guards, "MAX_BYTES", len(self.orig)-1):
            self.assertEqual(scan.index(self.album, "Images", self.data), [])
            with self.assertRaises(ValueError):
                scan.inspect_photo(self.p)
        with patch.object(guards, "MAX_PIXELS", 100):
            with self.assertRaises(ValueError):
                scan.inspect_photo(self.p)
            with self.viewer(), self.assertRaises(ValueError):
                app.thumbnail(0, 480)

    def test_renamed_media_skipped(self):
        wrong = self.album / "other.png"
        wrong.write_bytes(self.orig)
        broken = self.album / "damaged.jpg"
        broken.write_bytes(b"not an image")
        self.assertEqual([x["path"] for x in scan.index(self.album,"Images",self.data)], ["test.jpg"])

    def test_invalid_cached_paths(self):
        for name in ("", None, ".", "..", "Pictures/../Other", "/Photos", "C:/Other",
                     "//host/dir", "C:photo", "Images\\old.jpg", "file.jpg:stream",
                     "NUL.jpg", "COM1", "aux ", "album.", "bad\nname", "a//b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                guards.safe_parts(name)
        for name in ("_System/1.jpg", ".hidden.jpg", "test.txt"):
            with self.assertRaises(ValueError):
                guards.photo_path(self.album, name)

    def test_only_selected_sources_survive(self):
        self.assertTrue(guards.valid_snapshot([self.row], self.roots))
        for bad in (dict(source="Other"), dict(path="../other.jpg"), dict(h=""),
                    dict(lat=float("inf"),lon=2), dict(stamp="invalid"), dict(cam=3)):
            self.assertFalse(guards.valid_snapshot([dict(self.row, **bad)], self.roots))
        self.assertFalse(guards.valid_snapshot({}, self.roots))
        self.assertNotIn("extra", guards.record(dict(self.row,extra=True),self.roots))

    def test_saved_list_requires_confirmation_without_rescan(self):
        state = {"folders": ["Images"], "items": [self.row]}
        with patch.object(portable, "choose", return_value=[self.album]) as dialog:
            paths, snapshot = portable.review_saved(self.library, state)
            dialog.assert_called_once_with([self.album])
            self.assertEqual(paths, [self.album])
            self.assertIs(snapshot, state)
        with patch.object(portable, "choose", return_value=[self.album]):
            self.assertEqual(portable.review_saved(self.library, {"folders":["../x"]})[1], {})
        with patch.object(portable, "choose", side_effect=SystemExit(0)):
            with self.assertRaises(SystemExit):
                portable.review_saved(self.library, state)
        with patch.object(portable, "choose") as dialog:
            with self.assertRaises(SystemExit):
                portable.review_saved(self.library, state, True)
            dialog.assert_not_called()

    def test_new_selection_does_not_inherit_snapshot(self):
        other = self.base / "Another"
        other.mkdir()
        state = {"folders": ["Images"], "items": [self.row]}
        with patch.object(portable, "choose", return_value=[other]):
            self.assertEqual(portable.review_saved(self.library, state), ([other], {}))

    def test_cache_root_must_not_redirect(self):
        real = scan.linked
        with patch.object(scan, "linked", side_effect=lambda p: p == self.data or real(p)):
            with self.assertRaises(SystemExit):
                portable.check_cache(self.data)

    def test_redirected_parent_blocks_first_cache_creation(self):
        fresh = self.library / "NewCache"
        with patch.object(Path, "resolve", return_value=self.album):
            with self.assertRaises(SystemExit):
                portable.check_cache(fresh)
        self.assertFalse(fresh.exists())

    def test_cache_uses_trusted_schema_off(self):
        with contextlib.closing(guards.connect(self.data/"sources.sqlite")) as db:
            self.assertEqual(db.execute("PRAGMA trusted_schema").fetchone(), (0,))
            if hasattr(db, "getlimit"):
                self.assertEqual(db.getlimit(sqlite3.SQLITE_LIMIT_ATTACHED), 0)

    def test_unexpected_schema_is_rejected(self):
        p = self.data / "sources.sqlite"
        with contextlib.closing(sqlite3.connect(p)) as db:
            db.execute("CREATE VIEW invalid AS SELECT 1")
        with self.assertRaises(ValueError):
            guards.connect(p)

    def test_validate_saved_locations(self):
        key = "photo:" + self.row["h"]
        locations.places(self.data,{key},dict(id=key,pin=dict(lat=1,lon=2,name="A")))
        with contextlib.closing(sqlite3.connect(self.data/"locations.sqlite")) as db, db:
            db.execute("UPDATE places SET lat = 91")
        self.assertEqual(locations.places(self.data,{key}), {})

    def test_hardlink_rejected(self):
        extra = self.album / "copy.jpg"
        try:
            os.link(self.p,extra)
        except OSError:
            self.skipTest("Hard links not supported")
        with self.assertRaises(ValueError):
            guards.photo_path(self.album, "copy.jpg")

    def test_symlink_rejected_on_preview(self):
        redirect = self.album / "linked.jpg"
        try:
            redirect.symlink_to(self.p)
        except OSError:
            self.skipTest("Links not supported")
        with self.assertRaises(ValueError):
            guards.photo_path(self.album, "linked.jpg")

    def viewer(self):
        return patch.multiple(app, create=True, items=[self.row], roots=self.roots,
                              cache=self.data/"thumbnails", slots=threading.BoundedSemaphore(2))

    def test_cache_hit_and_permissions(self):
        with self.viewer():
            preview = app.thumbnail(0,180)
            self.assertTrue(preview.startswith(b"\xff\xd8"))
            with patch.object(guards, "picture", side_effect=AssertionError):
                self.assertEqual(app.thumbnail(0,180),preview)
            dest = next((self.data/"thumbnails").rglob("*.jpg"))
            with patch.object(guards, "linked", side_effect=lambda p:p==dest):
                with self.assertRaises(ValueError):
                    app.thumbnail(0,180)

    def test_cached_preview_length_is_bounded(self):
        with self.viewer():
            app.thumbnail(0,180)
            with patch.object(guards,"MAX_PREVIEW",4), self.assertRaises(ValueError):
                app.thumbnail(0,180)

    def test_offline_policy(self):
        for file in ("web/app.js", "web/city-search.js"):
            source = (Path(__file__).parent/file).read_text(encoding="utf-8")
            for token in ("innerHTML", "outerHTML", "insertAdjacentHTML",
                          "bindPopup(", "bindTooltip(", "eval(", "document.write("):
                self.assertNotIn(token, source)


class LocalOnly(unittest.TestCase):
    def setUp(self):
        srv = app.Server(("127.0.0.1", 0), app.Handler)
        self.addCleanup(srv.server_close)
        self.host = "127.0.0.1:%s" % srv.server_port
        self.origin = "http://" + self.host
        self.headers = {"Origin":self.origin, "X-Atlas":"location", "Content-Type":"application/json"}
        state = patch.multiple(app, create=True, host=self.host, prefix="/session/",
                               files={"photos": ("application/json", b"[]")},
                               editing=threading.Lock(), revision="current")
        state.start()
        self.addCleanup(state.stop)
        t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval":.02})
        t.start()
        self.addCleanup(t.join)
        self.addCleanup(srv.shutdown)

    def request(self, method="GET", route="photos", headers=None, body=None, repeated=()):
        with contextlib.closing(http.client.HTTPConnection(self.host,timeout=4)) as c:
            c.putrequest(method,"/session/"+route)
            for name,val in [*(headers or {}).items(), *repeated]:
                c.putheader(name,val)
            if body is not None:
                c.putheader("Content-Length", str(len(body)))
            c.endheaders(body)
            response = c.getresponse()
            response.read()
            return response.status,response.headers

    def test_fetch_metadata(self):
        for hdr in [{"Sec-Fetch-Site":"same-site"}, {"Origin":"null"}, {"Origin":"https://other.invalid"}]:
            self.assertEqual(self.request(headers=hdr)[0],404)
        for hdr in [{}, {"Sec-Fetch-Site":"same-origin"},{"Sec-Fetch-Site":"none"}]:
            self.assertEqual(self.request(headers=hdr)[0],200)

    def test_security_headers(self):
        status, headers = self.request()
        self.assertEqual(status,200)
        for key,val in {"Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
                        "Cross-Origin-Opener-Policy":"same-origin", "Referrer-Policy":"no-referrer",
                        "X-Frame-Options":"DENY"}.items():
            self.assertEqual(headers.get(key),val)
        self.assertIn("form-action 'none'",headers["Content-Security-Policy"])

    def test_conflicting_headers_fail_closed(self):
        for name,value,expected in [("Origin",self.origin,403),("Host",self.host,403),
                                    ("X-Atlas","location",403),("Content-Length","2",400),
                                    ("Content-Type","application/json",400)]:
            with self.subTest(name=name):
                self.assertEqual(self.request("POST","location",self.headers,
                                              b"{}",[(name,value)])[0],expected)

    def test_update_scope(self):
        payload=json.dumps(dict(revision="current", id="photo:test", pin=None)).encode()
        with patch.object(app, "update_places", return_value=b"{}") as update:
            for header in [{"Origin":"null"},{"X-Atlas":"refresh"},{"Transfer-Encoding":"chunked"},
                           {"Sec-Fetch-Site":"same-site"}]:
                self.assertEqual(self.request("POST","location",{**self.headers,**header},payload)[0],403)
            for bad in (b"[]", b"{}", b'{"revision":"current","id":"a","ids":[]}', b'bad'):
                self.assertEqual(self.request("POST","location",self.headers,bad)[0],400)
            update.assert_not_called()
            self.assertEqual(self.request("POST","location",self.headers,payload)[0],200)
            update.assert_called_once()
