"""Read-only folder indexing. Only the local cache is writable."""

import os, stat, hashlib, re, json, sqlite3, contextlib, time
from datetime import datetime
from pathlib import Path
from PIL import Image


def linked(p):
    s = p.lstat()
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s, "st_file_attributes", 0) & 1024)


def coords(ex):
    try:
        g = ex.get_ifd(34853)

        def decimal(k, neg):
            d, m, s = map(float, g[k])
            ref = g[k - 1]
            if isinstance(ref, bytes):
                ref = ref.decode().strip("\0")
            if ref not in ("N", "S", "E", "W"):
                raise ValueError()
            return (d + m / 60 + s / 3600) * (-1 if ref == neg else 1)

        a, b = decimal(2, "S"), decimal(4, "W")
        if abs(a) <= 85 and abs(b) <= 180 and (a or b):
            return a, b
    except Exception:
        pass
    return None, None


def capture(ex, name):
    with contextlib.suppress(Exception):
        dates = ex.get_ifd(34665)
        raw = dates.get(36867) or ex.get(36867)
        d = datetime.strptime(str(raw).strip(" \0"), "%Y:%m:%d %H:%M:%S")
        if 1850 <= d.year <= datetime.now().year + 1:
            return d.isoformat(), "EXIF"
    candidates = set()
    for match in re.finditer(
        r"(?<!\d)((?:19|20)\d\d)[_.-]?(\d\d)[_.-]?(\d\d)(?=\D|$|\d{6}(?!\d))", name
    ):
        with contextlib.suppress(ValueError):
            d = datetime(*map(int, match.groups()))
            if d.year <= datetime.now().year + 1:
                candidates.add(d.date().isoformat())
    if len(candidates) == 1:
        return candidates.pop(), "Filename date"
    return "", "Unknown date"


def inspect_photo(p):
    with Image.open(p) as im:
        w, h = im.size
        ex = im.getexif()
        if ex.get(274) in (5, 6, 7, 8):
            w, h = h, w
        dt, note = capture(ex, p.stem)
        lat, lon = coords(ex)
        cam = str(ex.get(272) or "").strip(" \0")
    hsh = hashlib.sha256()
    with p.open("rb") as f:
        for buf in iter(lambda: f.read(1024 * 1024), b""):
            hsh.update(buf)
    return dict(
        h=hsh.hexdigest(),
        dt=dt[:10],
        stamp=dt,
        month=dt[:7],
        note=note,
        lat=lat,
        lon=lon,
        cam=cam,
        shape="Landscape" if w > h else "Portrait" if h > w else "Square",
    )


def list_photos(base, label):
    # Normalize Windows short paths and other aliases before containment checks.
    base = Path(base).resolve(strict=True)
    paths = []
    errors = []
    print(f"Listing {label} ...", flush=True)
    for folder, dirs, names in os.walk(base, onerror=errors.append):
        parent = Path(folder)
        for d in dirs.copy():
            try:
                if d.startswith(".") or d.casefold() == "_system" or linked(parent / d):
                    dirs.remove(d)
            except OSError as e:
                errors.append(e)
                dirs.remove(d)
        for n in names:
            if not n.startswith(".") and Path(n).suffix.lower() in {
                ".jpg",
                ".jpeg",
                ".heic",
                ".heif",
                ".png",
                ".gif",
                ".webp",
                ".tif",
                ".tiff",
                ".bmp",
                ".avif",
            }:
                paths.append(parent / n)
    return paths, errors


def identity_for(path, relative):
    return str(path) if relative is None else "ssd:" + path.relative_to(relative).as_posix()


class Progress:
    """Estimate the whole batch using separate observed costs for hits and misses."""
    def __init__(self, batches, cache, relative, report=print):
        known = set()
        cache.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(sqlite3.connect(cache / "sources.sqlite")) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='photos'").fetchone():
                known = {row[0] for row in db.execute("SELECT path FROM photos")}
        self.expected = {p for paths, _ in batches for p in paths if identity_for(p, relative) in known}
        self.total = sum(len(paths) for paths, _ in batches)
        self.count = [0, 0]
        self.seconds = [0., 0.]
        self.report = report
        self.start = self.last = time.monotonic()

    def tick(self, path, hit):
        now = time.monotonic()
        k = int(hit)
        self.expected.discard(path)
        self.seconds[k] += now - self.last
        self.count[k] += 1
        self.last = now

    def summary(self):
        done = sum(self.count)
        left = self.total - done
        cached = len(self.expected)
        avg = sum(self.seconds) / max(done, 1)
        rates = [secs/n if n else avg for secs,n in zip(self.seconds,self.count)]
        seconds = max(1, round((left-cached)*rates[0] + cached*rates[1])) if left else 0
        eta = time.strftime("%H:%M:%S", time.localtime(time.time()+seconds))
        h, rem = divmod(seconds,3600)
        return (f"overall {done:,}/{self.total:,} | remaining ~{h:02}:{rem//60:02}:{rem%60:02}"
                f" | estimated finish {eta}")


def index(base, label, cache, relative=None, batch=None, progress=None):
    base = Path(base).resolve(strict=True)
    paths, errors = batch if batch is not None else list_photos(base, label)
    cache.mkdir(parents=True, exist_ok=True)
    result = []
    new = 0
    start = last = time.monotonic()
    with contextlib.closing(sqlite3.connect(cache / "sources.sqlite")) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS photos(path TEXT PRIMARY KEY, signature TEXT, data TEXT)"
        )
        for i, p in enumerate(paths, 1):
            hit = False
            try:
                if (
                    linked(p)
                    or not p.is_file()
                    or not p.resolve(strict=True).is_relative_to(base)
                ):
                    continue
                st = p.stat()
                key = f"{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}:{st.st_ino}"
                identity = identity_for(p, relative)
                if relative is not None:
                    key = f"{st.st_size}:{st.st_mtime_ns}"
                row = db.execute(
                    "SELECT data FROM photos WHERE path=? AND signature=?",
                    (identity, key),
                ).fetchone()
                if row:
                    hit = True
                    r = json.loads(row[0])
                else:
                    r = inspect_photo(p)
                    after = p.stat()
                    if (after.st_mtime_ns, after.st_size) != (
                        st.st_mtime_ns,
                        st.st_size,
                    ):
                        raise ValueError("File changed")
                    db.execute(
                        "INSERT OR REPLACE INTO photos VALUES (?,?,?)",
                        (identity, key, json.dumps(r)),
                    )
                    new += 1
                tags = ["photo", r["cam"], p.suffix[1:].upper(), r["note"], r["shape"]]
                if r["lat"] is not None:
                    tags.append("GPS")
                if p.parent != base:
                    tags.append(p.parent.name.replace(",", " "))
                if "whatsapp" in str(p).lower() or "-wa" in p.name.lower():
                    tags.append("WhatsApp")
                result.append(
                    dict(
                        r,
                        path=p.relative_to(base).as_posix(),
                        source=label,
                        tags=", ".join(filter(None, tags)),
                    )
                )
            except sqlite3.Error:
                raise
            except Exception as e:
                if len(errors) < 3:
                    print("Skipped", type(e).__name__)
                errors.append(type(e).__name__)
            finally:
                if progress:
                    progress.tick(p, hit)
            now = time.monotonic()
            if now - last >= 3 or i % 100 == 0 or i == len(paths):
                db.commit()
                line = f"{label} | {i:,}/{len(paths):,} | {new:,} new | elapsed {int(now-start)}s"
                if progress:
                    line += " | " + progress.summary()
                    progress.report(line)
                else:
                    print(line, flush=True)
                last = now
        db.commit()
    print(
        f"{label} | {len(result):,} photos | {new:,} new | {len(errors)} errors",
        flush=True,
    )
    return result
