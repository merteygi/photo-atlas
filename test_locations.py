import tempfile
import unittest
from pathlib import Path
from locations import places, album_id


class LocationsTest(unittest.TestCase):
    def test_scoped_persistence(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            first = album_id("A", "B/1.jpg")
            self.assertEqual(first, album_id("A", "B/2.jpg"))
            self.assertNotEqual(first, album_id("A", "C/2.jpg"))
            keys = {first, "photo:h"}
            pin = dict(lat=44.43, lon=26.10, name="Bucharest")
            for key in keys:
                places(folder, keys, dict(id=key, pin=pin))
            self.assertEqual(places(folder, keys), dict.fromkeys(keys, pin))
            self.assertEqual(places(folder, set()), {})
            self.assertEqual(places(folder, keys, dict(id="photo:h", pin=None)), {first: pin})
            for bad in (dict(id="other", pin=pin), dict(id=first, pin=dict(pin, lat=90)),
                        dict(id=first, pin=dict(pin, lon=float("nan")))):
                with self.assertRaises(ValueError):
                    places(folder, keys, bad)
            self.assertEqual(places(folder, keys), {first: pin})

    def test_batch_is_atomic_and_scoped(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            ids = ["photo:a", "photo:b"]
            allowed = set(ids) | {"album:A"}
            pin = dict(lat=43.2, lon=27.91, name="Varna")
            for bad in ([], "photo:a", [*ids, "photo:protected"], [*ids, "album:A"]):
                with self.assertRaises(ValueError):
                    places(folder, allowed, dict(ids=bad, pin=pin))
                self.assertEqual(places(folder, allowed), {})
            self.assertEqual(places(folder, allowed, dict(ids=ids+ids, pin=pin)), pin)
            self.assertEqual(places(folder, allowed), dict.fromkeys(ids, pin))
            places(folder, allowed, dict(ids=ids[:1], pin=None))
            self.assertEqual(places(folder, allowed), {ids[1]:pin})
