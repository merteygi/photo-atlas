"""Apply the portable-only policy to a complete pip-audit JSON report."""
import json
import subprocess
import sys
from datetime import date, timezone, datetime
from pathlib import Path


def check(report, locked, folder, today, status):
    if status not in (0, 1) or not any((folder / f).is_file() for f in ("PhotoAtlas.exe", "Contents/MacOS/PhotoAtlas")):
        raise ValueError("Audit or build failed")
    if any(part in p.name.lower() for p in folder.rglob("*")
           for part in ("imagemath", "imagingmath")):
        raise ValueError("Unexpected ImageMath component")
    review(report, locked, today, status, candidate=True)


def inventory(locked, installed):
    """Match the isolated build interpreter to its platform lock, not the audit tool."""
    import re
    def normalize(name):
        return re.sub(r"[-_.]+", "-", name).lower()
    expected = sorted((normalize(n), v) for n,v in locked)
    actual = sorted((normalize(n), v) for n,v in installed if normalize(n) != "pip")
    if not expected or actual != expected or len({n for n,_ in expected}) != len(expected):
        raise ValueError("Build environment differs from the lock")


def review(report, locked, today, status, candidate=False):
    if status not in (0, 1):
        raise ValueError("Audit failed")
    pending = set(locked)
    if not pending or len(pending) != len(locked):
        raise ValueError("Missing or repeated lock entries")
    findings = 0
    for dep in report["dependencies"]:
        name = dep["name"].lower().replace("_", "-")
        version = dep["version"]
        if (name, version) not in pending:
            raise ValueError("Unexpected, mismatched or duplicate audit dependency")
        pending.remove((name, version))
        if "skip_reason" in dep or not isinstance(dep["vulns"], list):
            raise ValueError("Incomplete audit")
        for issue in dep["vulns"]:
            finding = (name, version, issue["id"])
            if (finding != ("pillow", "13.0.0", "CVE-2026-137940")
                    or issue.get("fix_versions") != []
                    or today >= date(2027, 2, 1)):
                raise ValueError(f"Unresolved vulnerability: {finding}")
            findings += 1
    if pending or findings != status:
        raise ValueError("Incomplete or inconsistent audit results")
    if findings and not candidate:
        print("::warning::Pillow advisory still present. No build verified by this lock-only check.")
    if findings and candidate:
        print("::warning::CVE-2026-137940 in build wheel only. ImageMath excluded "
              "from portable candidate. Update Pillow before 2027-02-01.")


if __name__ == "__main__":
    args = sys.argv[1:]
    mode = args.pop(0) if args and args[0] in ("--inventory", "--monitor") else "candidate"
    if len(args) > 1 or (mode != "candidate" and not args):
        raise SystemExit("Expected [--inventory|--monitor] LOCK")
    lock = Path(args[0] if args else "windows.lock")
    packages = [tuple(line.split()[0].split("==")) for line in
                lock.read_text().splitlines() if line.strip()]
    if mode == "--inventory":
        from importlib.metadata import distributions
        inventory(packages, [(d.metadata["Name"], d.version) for d in distributions()])
        sys.exit(0)
    run = subprocess.run([sys.executable, "-m", "pip_audit", "--no-deps",
                          "--disable-pip", "--strict", "-r", str(lock),
                          "--format", "json"], stdout=subprocess.PIPE)
    print(run.stdout.decode())
    today = datetime.now(timezone.utc).date()
    report = json.loads(run.stdout)
    if mode == "--monitor":
        review(report, packages, today, run.returncode)
    else:
        folder = Path("dist/PhotoAtlas.app" if sys.platform == "darwin" else "dist/PhotoAtlas")
        check(report, packages, folder, today, run.returncode)
