"""Private, reversible place labels, stored separately from the rebuildable index."""
import contextlib
import hashlib
import math
import guards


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
    with contextlib.closing(guards.connect(dbpath)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS places (id TEXT PRIMARY KEY, lat REAL, lon REAL, name TEXT)")
        if change is not None:
            batch = "ids" in change
            keys = change["ids"] if batch else [change["id"]]
            if (not isinstance(keys, list) or not 1 <= len(keys) <= 50000
                    or any(not isinstance(k, str) or k not in allowed
                           or (batch and not k.startswith("photo:")) for k in keys)):
                raise ValueError("Invalid selection or protected photo")
            keys = list(dict.fromkeys(keys))
            if change["pin"] is None:
                db.executemany("DELETE FROM places WHERE id=?", ((k,) for k in keys))
                pin = None
            else:
                point = validate(change["pin"])
                db.executemany("INSERT OR REPLACE INTO places VALUES(?,?,?,?)",
                               ((key, *point) for key in keys))
                pin = dict(zip(("lat", "lon", "name"), point))
            if batch:
                return pin
        pins = {}
        for key, lat, lon, name in db.execute("SELECT id,lat,lon,name FROM places"):
            if key in allowed:
                try:
                    point = validate(dict(lat=lat, lon=lon, name=name))
                except (TypeError, ValueError, OverflowError):
                    continue
                pins[key] = dict(zip(("lat", "lon", "name"), point))
        return pins
