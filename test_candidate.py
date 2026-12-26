from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from audit_candidate import check, inventory, review


class CandidateTest(unittest.TestCase):
    def test_build_environment(self):
        packages = [("a-b", "1")]
        inventory(packages, [("A_B", "1"), ("pip", "26")])
        for installed in ([], [("a-b", "2")], packages * 2, packages + [("unexpected", "1")]):
            with self.assertRaises(ValueError):
                inventory(packages, installed)

    def test_monitor_requires_complete_report(self):
        packages = [("a-b", "1")]
        with self.assertRaises(ValueError):
            review({"dependencies":[]}, packages, date.today(), 0)
        dep = dict(name="a-b", version="1", vulns=[])
        review({"dependencies":[dep]}, packages, date.today(), 0)
        with self.assertRaises(ValueError):
            review({"dependencies":[dict(dep, skip_reason="unknown")]}, packages, date.today(), 0)

    def test_scoped_advisory(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "PhotoAtlas.exe").touch()
            locked = [("pillow", "13.0.0")]
            issue = {"fix_versions": [], "id": "CVE-2026-137940"}
            dep = dict(name="pillow", version="13.0.0", vulns=[issue])
            report = {"dependencies": [dep]}
            today = date(2026, 12, 26)
            check(report, locked, folder, today, 1)
            for day, pins, status in [(date(2027, 2, 1), locked, 1),
                                       (today, locked + [("other", "1")], 1),
                                       (today, locked, 2)]:
                with self.assertRaises(ValueError):
                    check(report, pins, folder, day, status)
            for fixes in (["13.1.0"], None):
                issue["fix_versions"] = fixes
                with self.assertRaises(ValueError):
                    check(report, locked, folder, today, 1)
            issue["fix_versions"] = []
            dep["vulns"].append({"id": "different"})
            with self.assertRaises(ValueError):
                check(report, locked, folder, today, 1)
            dep["vulns"] = []
            check(report, locked, folder, today, 0)
            (folder / "_imagingmath.cp313-win_amd64.pyd").touch()
            with self.assertRaises(ValueError):
                check(report, locked, folder, today, 0)
