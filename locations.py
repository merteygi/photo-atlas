"""Private, reversible place labels, stored separately from the rebuildable index."""
import contextlib
import hashlib
import math
import sqlite3


def album_id(source, path):
    folder = path.rpartition("/")[0]
    return hashlib.sha256((source + "\0" + folder).encode()).hexdigest()


def validate(value):
    lat, lon, name = value["lat"], value["lon"], value["name"]
    for number, limit in ((lat, 85), (lon, 180)):
        if type(number) not in (int, float) or not math.isfinite(number) or abs(number) > limit:
            raise ValueError("Invalid coordinates")
    if not isinstance(name, str) or len(name) > 80 or not name.isprintable():
        raise ValueError("Invalid name")
    return lat, lon, name.strip()


def places(storage, allowed, change=None):
    """Only serve pins for missing-GPS photos in the active library."""
    dbpath = storage / "locations.sqlite"
    if change is None and not dbpath.exists():
        return {}
    with contextlib.closing(sqlite3.connect(dbpath)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("CREATE TABLE IF NOT EXISTS places (id TEXT PRIMARY KEY, lat REAL, lon REAL, name TEXT)")
        if change is not None:
            key = change["id"]
            if key not in allowed:
                raise ValueError("Unknown or protected target")
            if change["pin"] is None:
                db.execute("DELETE FROM places WHERE id=?", (key,))
            else:
                point = validate(change["pin"])
                db.execute("INSERT OR REPLACE INTO places VALUES(?,?,?,?)", (key, *point))
        return {key: dict(lat=lat, lon=lon, name=name)
                for key, lat, lon, name in db.execute("SELECT id,lat,lon,name FROM places")
                if key in allowed}
