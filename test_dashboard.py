"""Generate disposable test images locally. No photo collection is required."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import dashboard
import scan


class FolderTest(unittest.TestCase):
    def test_scan(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            folder, cache = root / "input", root / "cache"
            folder.mkdir()
            photo = folder / "20200102.jpg"
            Image.new("RGB", (20, 10), "green").save(photo)
            raw = photo.read_bytes()
            (folder / "copy.jpg").write_bytes(raw)
            (folder / "._skip.jpg").write_bytes(raw)
            data = scan.index(folder, "Folder 1", cache)
            self.assertEqual(len(data), 2)
            self.assertEqual(len({p["h"] for p in data}), 1)
            self.assertEqual({p["dt"] for p in data}, {"2020-01-02", ""})
            with patch.object(scan, "inspect_photo") as inspect:
                self.assertEqual(len(scan.index(folder, "Folder 1", cache)), 2)
                inspect.assert_not_called()
            self.assertEqual(photo.read_bytes(), raw)
            with self.assertRaises(SystemExit):
                dashboard.read_sources([folder, folder], cache)
            with self.assertRaises(SystemExit):
                dashboard.read_sources([folder], folder / "cache")

    def test_date_priority_and_ambiguity(self):
        ex = Image.Exif()
        ex[34665] = {36867: "2022:10:01 15:30:00"}
        encoded = ex.tobytes()
        ex = Image.Exif()
        ex.load(encoded)
        self.assertEqual(scan.capture(ex, "20230101"), ("2022-10-01T15:30:00", "EXIF"))
        self.assertEqual(
            scan.capture(Image.Exif(), "20220101_20230101"), ("", "Unknown date")
        )
        self.assertEqual(scan.capture(Image.Exif(), "2023-02-29"), ("", "Unknown date"))

    def test_gps_and_rotation(self):
        with tempfile.TemporaryDirectory() as work:
            photo = Path(work) / "sample.jpg"
            ex = Image.Exif()
            ex[274] = 6
            ex[34853] = {1: "S", 2: (12, 30, 0), 3: "W", 4: (42, 15, 0)}
            Image.new("RGB", (20, 10)).save(photo, exif=ex)
            result = scan.inspect_photo(photo)
            self.assertEqual((result["lat"], result["lon"]), (-12.5, -42.25))
            self.assertEqual(result["shape"], "Portrait")
            self.assertEqual(scan.coords(Image.Exif()), (None, None))

    def test_update_and_removal(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "source"
            folder.mkdir()
            photo = folder / "sample.png"
            cache = Path(work) / "cache"
            Image.new("RGB", (9, 9), "red").save(photo)
            first = scan.index(folder, "A", cache)
            Image.new("RGB", (120, 45), "blue").save(photo)
            second = scan.index(folder, "A", cache)
            self.assertNotEqual(first[0]["h"], second[0]["h"])
            photo.unlink()
            self.assertEqual(scan.index(folder, "A", cache), [])

    def test_offline_assets(self):
        import json

        world = json.loads(dashboard.asset("world"))
        self.assertTrue(
            world["cities"] and world["countries"] and world["land"]["features"]
        )
        for asset in (
            "",
            "credits",
            "app.js",
            "app.css",
            "leaf.js",
            "leaf.css",
            "earth.jpg",
        ):
            self.assertTrue(dashboard.asset(asset), asset)

    def test_demo(self):
        import demo

        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            demo.generate(root / "albums")
            data = scan.index(root / "albums", "Demo", root / "cache")
            self.assertEqual(len(data), 132)
            self.assertEqual(len({p["h"] for p in data}), 132)
            self.assertTrue(
                all(p["lat"] is not None and p["note"] == "EXIF" for p in data)
            )


if __name__ == "__main__":
    unittest.main()
