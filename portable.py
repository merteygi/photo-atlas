"""Portable mode is enabled only in the packaged viewer."""
from pathlib import Path
import os
import scan
import guards
from picker import choose


def check_cache(base):
    # Reject redirected cache writes, including SQLite journal files.
    # Check the resolved application parent even before the first cache write.
    # Reject redirected parents as well as symlinks at the cache root.
    if base.parent.absolute() != base.parent.resolve():
        raise SystemExit("Unsafe cache parent.")
    if not os.path.lexists(base):
        return
    def failed(error):
        raise error
    if scan.linked(base) or not base.is_dir() or base.absolute() != base.resolve():
        raise SystemExit("Unsafe cache directory.")
    for parent, dirs, names in os.walk(base, onerror=failed):
        for name in dirs + names:
            p = Path(parent) / name
            if (scan.linked(p) or not (p.is_dir() or p.is_file())
                    or (p.is_file() and p.stat().st_nlink > 1)):
                raise SystemExit("Links in cache. Choose a clean application folder.")


def relative_roots(library, roots):
    # Only remember siblings on the same drive, never absolute local paths.
    try:
        return [p.relative_to(library.parent).as_posix() for p in roots.values()]
    except ValueError:
        return []


def restore(library, names):
    result = []
    if not isinstance(names, list) or not 1 <= len(names) <= 512:
        raise ValueError("Invalid saved folder list")
    for name in names:
        parts = guards.safe_parts(name)
        path = library.parent
        for part in parts:
            path = path / part
            if scan.linked(path):
                raise ValueError("Redirected source in saved library")
        if not path.resolve().is_relative_to(library.parent):
            raise ValueError("Invalid source location")
        result.append(path)
    return result


def snapshot(storage, save=None):
    import json, contextlib
    storage.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(guards.connect(storage / "sources.sqlite")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS atlas_view(id INTEGER PRIMARY KEY, data TEXT)")
        if save is not None:
            db.execute("INSERT OR REPLACE INTO atlas_view VALUES(1,?)", (json.dumps(save),))
            db.commit()
            return
        row = db.execute("SELECT data FROM atlas_view WHERE id=1").fetchone()
        try:
            state = json.loads(row[0]) if row else {}
            return state if isinstance(state, dict) else {}
        except (ValueError, TypeError, RecursionError):
            return {}


def review_saved(library, saved, explicit_only=False):
    """Treat the removable drive's list as suggestions, never as consent."""
    initial = []
    try:
        labels = saved.get("folders")
        if not isinstance(labels, list) or not 1 <= len(labels) <= 512:
            raise ValueError("Invalid folder list")
        # No filesystem calls on unapproved paths, including Windows shares.
        initial = [library.parent.joinpath(*guards.safe_parts(s)) for s in labels]
    except (ValueError, TypeError):
        saved = {}
    if explicit_only:
        raise SystemExit("Pass explicit photo folders with --no-browser in portable mode.")
    selected = choose(initial)
    if initial and selected == initial:
        verified = restore(library, labels)
        if not saved.get("choose"):
            return verified, saved
        return verified, {}
    # Revalidate any retained suggestion as well as additions.
    for p in selected:
        if p in initial:
            restore(library, [p.relative_to(library.parent).as_posix()])
    return selected, {}
