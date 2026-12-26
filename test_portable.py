import unittest
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import picker
import portable
import scan
from PIL import Image


class PortableTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows native dialog")
    def test_native_options(self):
        self.assertTrue(picker.windows(None, probe=True))

    def test_merge(self):
        a,b = Path("Alpha"),Path("Beta")
        self.assertEqual(picker.merge([a], [b,a]), [a,b])
        with self.assertRaises(ValueError):
            picker.merge([a], [a / "Nested"])

    def test_remount(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work).resolve() / "Before"
            library = folder / "PhotoAtlas"
            cache = library / "PhotoAtlasData"
            photos = folder / "Pictures"
            photos.mkdir(parents=True)
            Image.new("RGB",(30,40)).save(photos / "1.jpg")
            rows = scan.index(photos,"Folder 1",cache,folder)
            names = portable.relative_roots(library, {"Folder 1": photos})
            portable.snapshot(cache, {"folders": names, "items": rows})
            new = folder.rename(folder.with_name("After"))
            cache = new / "PhotoAtlas/PhotoAtlasData"
            data = portable.snapshot(cache)
            self.assertEqual(data["items"], rows)
            sources = portable.restore(cache.parent, data["folders"])
            self.assertEqual(sources, [new / "Pictures"])
            with patch("scan.inspect_photo", side_effect=AssertionError()):
                self.assertEqual(scan.index(sources[0],"Folder 1",cache,new),rows)
            for name in ("../escape", "/etc", "D:/Other"):
                with self.assertRaises(ValueError):
                    portable.restore(cache.parent,[name])

    def test_labels_and_estimate(self):
        import dashboard
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work).resolve()
            inputs = [folder / x / "Album" for x in ("First", "Second")]
            for p in inputs:
                p.mkdir(parents=True)
            roots = dashboard.read_sources(inputs, folder / "cache")
            self.assertEqual(list(roots), ["Album", "Album (2)"])
            with patch("scan.time.monotonic", side_effect=[0, 3]):
                eta = scan.Progress([([p], []) for p in inputs], folder / "cache", None)
                eta.tick(inputs[0], False)
                self.assertIn("overall 1/2 | remaining ~00:00:03 | estimated finish", eta.summary())
