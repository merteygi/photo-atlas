from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from audit_candidate import check


class CandidateTest(unittest.TestCase):
    def test_scoped_advisory(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "PhotoAtlas.exe").touch()
            locked = [("pillow", "13.0.0")]
            issue = {"id": "CVE-2026-137940"}
            dep = dict(name="pillow", version="13.0.0", vulns=[issue])
            report = {"dependencies": [dep]}
            today = date(2026, 12, 26)
            check(report, locked, folder, today, 1)
            for day, pins, status in [(date(2027, 2, 1), locked, 1),
                                       (today, locked + [("other", "1")], 1),
                                       (today, locked, 2)]:
                with self.assertRaises(ValueError):
                    check(report, pins, folder, day, status)
            dep["vulns"].append({"id": "different"})
            with self.assertRaises(ValueError):
                check(report, locked, folder, today, 1)
            dep["vulns"] = []
            check(report, locked, folder, today, 0)
            (folder / "_imagingmath.cp313-win_amd64.pyd").touch()
            with self.assertRaises(ValueError):
                check(report, locked, folder, today, 0)
