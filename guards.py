"""Defensive checks shared by indexing, the viewer and portable storage."""
import contextlib
import os
import math
import re
from pathlib import Path, PureWindowsPath
import sqlite3
import stat

from PIL import Image

# Use only the corresponding decoder, not every plugin installed on the PC.
FORMATS = {
    ".jpg": "JPEG", ".jpeg": "JPEG", ".heic": "HEIF", ".heif": "HEIF",
    ".png": "PNG", ".gif": "GIF", ".webp": "WEBP", ".tif": "TIFF",
    ".tiff": "TIFF", ".bmp": "BMP", ".avif": "AVIF",
}
MAX_BYTES = 256 * 1024 * 1024
MAX_PIXELS = 80_000_000
MAX_EDGE = 65535
MAX_PREVIEW = 2 * 1024 * 1024


def linked(p):
    s = p.lstat()
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s, "st_file_attributes", 0) & 1024)


def regular(st):
    # Some filesystems (notably exFAT) don't report a link count.
    if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
        raise ValueError("Expected a single, regular file")


def safe_parts(value):
    """Validate before joining or resolving; never probe a cache-supplied drive."""
    if (not isinstance(value, str) or not value or len(value) > 32767
            or "\\" in value or ":" in value or PureWindowsPath(value).anchor):
        raise ValueError("Invalid relative name")
    parts = value.split("/")
    if any(not x or x.endswith((" ", ".")) or not x.isprintable() or any(ord(c) < 32 for c in x)
           or any(c in x for c in '<>"|?*')
           or x.partition(".")[0].rstrip().upper() in DEVICES for x in parts):
        raise ValueError("Invalid path component")
    return parts


DEVICES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {
    k + n for k in ("COM", "LPT") for n in "123456789¹²³"
}


def photo_path(root, relative):
    parts = safe_parts(relative)
    if (any(x.startswith(".") or x.casefold() == "_system" for x in parts)
            or Path(parts[-1]).suffix.lower() not in FORMATS):
        raise ValueError("Not an indexed photo")
    if linked(root) or root.resolve(strict=True) != root:
        raise ValueError("Unavailable source")
    p = root
    for part in parts:
        p = p / part
        if linked(p):
            raise ValueError("Redirected photo")
    if not p.resolve(strict=True).is_relative_to(root):
        raise ValueError("Outside source")
    regular(p.lstat())
    return p


@contextlib.contextmanager
def reader(p, limit):
    """Reject special files or changed identities before reading."""
    if linked(p):
        raise ValueError("Redirected file")
    st = p.lstat()
    regular(st)
    if not 0 < st.st_size <= limit:
        raise ValueError("Invalid file length")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(p, flags), "rb") as stream:
        after = os.fstat(stream.fileno())
        regular(after)
        if not os.path.samestat(st, after) or st.st_size != after.st_size:
            raise ValueError("Changed file")
        yield stream


@contextlib.contextmanager
def picture(p):
    fmt = FORMATS[Path(p).suffix.lower()]
    with reader(p, MAX_BYTES) as stream:
        with Image.open(stream, formats=(fmt,)) as im:
            w, h = im.size
            if (im.format != fmt or min(w, h) <= 0 or max(w, h) > MAX_EDGE
                    or w * h > MAX_PIXELS):
                raise ValueError("Unsupported image")
            yield im


def cache_file(base, path):
    """Recheck only the components that are about to be used."""
    if not path.is_relative_to(base) or ".." in path.parts:
        raise ValueError("Invalid cache path")
    current = base
    for name in ("", *path.relative_to(base).parts):
        if name:
            current /= name
        if not os.path.lexists(current):
            return
        if linked(current):
            raise ValueError("Redirected cache entry")
        if current == path:
            regular(current.lstat())
        elif not current.is_dir():
            raise ValueError("Invalid cache directory")


def connect(path):
    for suffix in ("", "-journal", "-wal", "-shm"):
        cache_file(path.parent, path.with_name(path.name + suffix))
    db = sqlite3.connect(path, timeout=5)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA trusted_schema").fetchone() != (0,):
            raise ValueError("Unsupported SQLite configuration")
        if hasattr(db, "setlimit"):
            limit = 128 * 1024 * 1024 if path.name == "sources.sqlite" else 65536
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, limit)
            db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        if hasattr(db, "setconfig") and hasattr(sqlite3, "SQLITE_DBCONFIG_DEFENSIVE"):
            db.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
        if db.execute("SELECT 1 FROM sqlite_master WHERE type IN ('view','trigger') LIMIT 1").fetchone():
            raise ValueError("Unexpected cache schema")
        return db
    except Exception:
        db.close()
        raise


def record(row, roots):
    """Treat snapshot metadata as untrusted and copy only defined public fields."""
    keys = ("source", "path", "h", "dt", "stamp", "month", "note", "cam", "shape", "tags")
    if not isinstance(row, dict) or any(not isinstance(row.get(k), str) for k in keys):
        raise ValueError("Invalid photo")
    if (row["source"] not in roots or not re.fullmatch("[0-9a-f]{64}", row["h"])
            or len(row["tags"]) > 4096 or len(row["cam"]) > 256
            or any(len(row[k]) > 80 for k in ("dt", "stamp", "month", "note", "shape"))):
        raise ValueError("Unexpected photo metadata")
    parts = safe_parts(row["path"])
    if (any(x.startswith(".") or x.casefold() == "_system" for x in parts)
            or Path(parts[-1]).suffix.lower() not in FORMATS):
        raise ValueError("Unsupported photo path")
    coords = row["lat"], row["lon"]
    if coords != (None, None):
        for v, bound in zip(coords, (85, 180)):
            if type(v) not in (int, float) or abs(v) > bound or not math.isfinite(v):
                raise ValueError("Invalid location")
    if row["stamp"]:
        from datetime import datetime
        if datetime.fromisoformat(row["stamp"]).tzinfo is not None:
            raise ValueError("Unexpected time zone")
    clean = {k: row[k] for k in (*keys, "lat", "lon")}
    for k in keys:
        clean[k].encode("utf-8")
    return clean


def valid_snapshot(rows, roots):
    if not isinstance(rows, list):
        return False
    try:
        for row in rows:
            record(row, roots)
    except (TypeError, KeyError, ValueError):
        return False
    return True
