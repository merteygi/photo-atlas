"""Portable mode is enabled only in the packaged viewer."""
from pathlib import Path
import os
import scan


from picker import choose

def check_cache(base):
    # Reject redirected cache writes, including SQLite journal files.
    if not os.path.lexists(base):
        return
    def failed(error):
        raise error
    if scan.linked(base) or not base.is_dir():
        raise SystemExit("Unsafe cache directory.")
    for parent, dirs, names in os.walk(base, onerror=failed):
        for name in dirs + names:
            p = Path(parent) / name
            if scan.linked(p) or (p.is_file() and p.stat().st_nlink > 1):
                raise SystemExit("Links in cache. Choose a clean application folder.")


def relative_roots(library, roots):
    # Only remember siblings on the same drive, never absolute local paths.
    try:
        return [p.relative_to(library.parent).as_posix() for p in roots.values()]
    except ValueError:
        return []


def restore(library, names):
    from pathlib import PureWindowsPath
    result = []
    for name in names:
        win = PureWindowsPath(name)
        if (not name or win.anchor or "\\" in name or ":" in name or
                any(x in ("", ".", "..") or x.endswith((" ", ".")) for x in name.split("/"))):
            raise ValueError("Invalid source in saved library")
        path = library.parent
        for part in name.split("/"):
            path = path / part
            if scan.linked(path):
                raise ValueError("Redirected source in saved library")
        if not path.resolve().is_relative_to(library.parent):
            raise ValueError("Invalid source location")
        result.append(path)
    return result


def snapshot(storage, save=None):
    import sqlite3, json, contextlib
    storage.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(storage / "sources.sqlite")) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("CREATE TABLE IF NOT EXISTS atlas_view(id INTEGER PRIMARY KEY, data TEXT)")
        if save is not None:
            db.execute("INSERT OR REPLACE INTO atlas_view VALUES(1,?)", (json.dumps(save),))
            db.commit()
            return
        row = db.execute("SELECT data FROM atlas_view WHERE id=1").fetchone()
        return json.loads(row[0]) if row else {}
