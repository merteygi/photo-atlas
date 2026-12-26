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
    pending = set(locked)
    findings = 0
    for dep in report["dependencies"]:
        name = dep["name"].lower().replace("_", "-")
        version = dep["version"]
        pending.remove((name, version))
        if "skip_reason" in dep or not isinstance(dep["vulns"], list):
            raise ValueError("Incomplete audit")
        for issue in dep["vulns"]:
            finding = (name, version, issue["id"])
            if (finding != ("pillow", "13.0.0", "CVE-2026-137940")
                    or today >= date(2027, 2, 1)):
                raise ValueError(f"Unresolved vulnerability: {finding}")
            findings += 1
    if pending or findings != status:
        raise ValueError("Incomplete or inconsistent audit results")
    if findings:
        print("::warning::CVE-2026-137940 in build wheel only. ImageMath excluded "
              "from portable candidate. Update Pillow before 2027-02-01.")


if __name__ == "__main__":
    lock = Path(sys.argv[1] if len(sys.argv)>1 else "windows.lock")
    packages = [tuple(line.split()[0].split("==")) for line in
                lock.read_text().splitlines() if line.strip()]
    run = subprocess.run([sys.executable, "-m", "pip_audit", "--no-deps",
                          "--disable-pip", "--strict", "-r", str(lock),
                          "--format", "json"], stdout=subprocess.PIPE)
    print(run.stdout.decode())
    check(json.loads(run.stdout), packages, Path("dist/PhotoAtlas.app" if sys.platform=="darwin" else "dist/PhotoAtlas"),
          datetime.now(timezone.utc).date(), run.returncode)
