"""Photo Atlas | Offline folder viewer. Python 3.10+."""

import argparse, contextlib, hashlib, io, json, os, re, secrets, sys, threading, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()
import scan
import portable
import locations
import picker
import warnings

warnings.simplefilter("error", Image.DecompressionBombWarning)
FROZEN = getattr(sys, "frozen", False)

HOME = Path(__file__).resolve().parent


APP = Path(sys.executable).resolve().parent if FROZEN else HOME


def asset(key):
    name = {"": "index.html", "world": "world.json", "credits": "CREDITS.txt"}.get(
        key, key
    )
    return (HOME / "web" / name).read_bytes()


def thumbnail(i, sz):
    m = items[i]
    root = roots[m["source"]]
    p = (root / m["path"]).resolve(strict=True)
    if (
        not p.is_relative_to(root)
        or not p.is_file()
        or any(part.casefold() in ("_system",) for part in p.relative_to(root).parts)
    ):
        raise ValueError()
    st = p.stat()
    key = hashlib.sha256(
        f"{m['h']}:{st.st_size}:{st.st_mtime_ns}:{sz}".encode()
    ).hexdigest()
    dest = cache / key[:2] / (key + ".jpg")
    if sz <= 480 and dest.exists():
        return dest.read_bytes()
    with slots:
        with Image.open(p) as im:
            im.draft("RGB", (sz, sz))
            im.thumbnail((sz, sz), Image.Resampling.LANCZOS, reducing_gap=2.0)
            img = ImageOps.exif_transpose(im).convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=90 if sz > 480 else 82)
            body = buf.getvalue()
        if sz <= 480:
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp = dest.with_suffix("." + secrets.token_hex(8))
                tmp.write_bytes(body)
                os.replace(tmp, dest)
            except OSError:
                pass
        return body


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *a):
        pass

    def do_POST(self):
        pin = self.path == prefix + "location"
        if ((not pin and (not FROZEN or self.path not in (prefix + "refresh", prefix + "choose")))
                or self.headers.get_all("Host") != [host]
                or self.headers.get("Origin") != "http://" + host
                or self.headers.get("X-Atlas") != ("location" if pin else "refresh")):
            return self.send_error(403)
        if not editing.acquire(False):
            return self.send_error(409)
        try:
            if pin:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4 * 1024 * 1024 or self.headers.get_content_type() != "application/json":
                    return self.send_error(400)
                change = json.loads(self.rfile.read(size))
                if change["revision"] != revision:
                    return self.send_error(409)
                reply = update_places(change)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(reply)
                return
            if self.path == prefix + "choose":
                portable.snapshot(storage, {"choose": True, "folders": names})
            else:
                rebuild()
            self.send_response(204)
            self.end_headers()
        except (ValueError, KeyError, TypeError):
            self.send_error(400, "Invalid request")
        except Exception:
            self.send_error(500, "Update failed")
        finally:
            editing.release()

    def do_GET(self):
        try:
            if (self.headers.get_all("Host") != [host]
                    or self.headers.get("Sec-Fetch-Site") == "cross-site"
                    or not self.path.startswith(prefix)):
                return self.send_error(404)
            k = urlsplit(self.path).path[len(prefix) :]
            if k == "locations":
                with editing:
                    typ, body = "application/json", location_data()
            elif k in files:
                typ, body = files[k]
            elif hit := re.fullmatch(r"img/(180|480|2560)/(\d{1,7})", k):
                typ = "image/jpeg"
                body = thumbnail(int(hit[2]), int(hit[1]))
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            with contextlib.suppress(OSError):
                self.send_error(404, "Preview unavailable")


class Server(ThreadingHTTPServer):
    request_queue_size = 64


def read_sources(paths, storage):
    storage = Path(storage).resolve()
    roots = {}
    for i, raw in enumerate(paths, 1):
        p = raw.expanduser()
        if not p.is_dir() or scan.linked(p):
            sys.exit(f"Source {i} must be an existing directory, not a link.")
        base = p.resolve()
        if base.parent == base or base == Path.home().resolve():
            sys.exit(
                "Choose a dedicated photo folder instead of an entire drive or home."
            )
        for other in (APP, storage, *roots.values()):
            if base.is_relative_to(other) or other.is_relative_to(base):
                sys.exit("Select separate folders outside the application and cache.")
        label = base.name
        suffix = 2
        while label.casefold() in {key.casefold() for key in roots}:
            label = f"{base.name} ({suffix})"
            suffix += 1
        roots[label] = base
    return roots


def suggest_locations(rows):
    """Add display-only suggestions to copies. Never promote a suggestion to GPS."""
    from collections import defaultdict
    from datetime import datetime
    from math import radians, sin, cos, sqrt, asin

    groups = defaultdict(list)
    result = [dict(row) for row in rows]
    for row in result:
        row.pop("suggestion", None)
        model = row.get("cam", "").strip().casefold()
        if row.get("note") != "EXIF" or model in ("", "unknown", "unknown camera"):
            continue
        try:
            when = datetime.fromisoformat(row["stamp"])
        except (ValueError, KeyError):
            continue
        group = (row["source"], row["path"].rpartition("/")[0], model, when.date())
        groups[group].append((when, row))

    for group in groups.values():
        group.sort(key=lambda pair: pair[0])
        anchors = []
        seen = set()
        for i, (t, p) in enumerate(group):
            key = (t, p["lat"], p["lon"])
            if p["lat"] is not None and key not in seen:
                anchors.append((i, t, p))
                seen.add(key)
        times = [t for _, t, _ in anchors]
        for j in range(1, len(anchors)):
            lo, start, a = anchors[j-1]
            hi, end, b = anchors[j]
            if hi == lo + 1 or a["h"] == b["h"] or not 0 < (end-start).total_seconds() <= 120:
                continue
            if (j >= 2 and times[j-2] == start) or (j+1 < len(times) and times[j+1] == end):
                continue
            y1, y2 = radians(a["lat"]), radians(b["lat"])
            dx = radians(b["lon"] - a["lon"])
            v = sin((y2-y1)/2)**2 + cos(y1)*cos(y2)*sin(dx/2)**2
            if 12742000 * asin(sqrt(min(1, v))) > 50:
                continue
            for when, row in group[lo+1:hi]:
                if start < when < end and row["lat"] is None:
                    near = a if when-start <= end-when else b
                    row["suggestion"] = [near["lat"], near["lon"]]
    return result


def location_data():
    return json.dumps(dict(revision=revision, pins=pin_state)).encode()


def update_places(change=None):
    global revision, pin_state
    result = locations.places(storage, allowed, change)
    revision = secrets.token_hex(16)
    if change is not None and "ids" in change:
        for key in change["ids"]:
            if result is None:
                pin_state.pop(key, None)
            else:
                pin_state[key] = result
        return json.dumps(dict(revision=revision, pin=result)).encode()
    pin_state = result
    if change is not None:
        return location_data()


def publish(rows):
    global items, allowed
    rows.sort(key=lambda x: x["stamp"], reverse=True)
    sources = dict(zip(roots, names)) if names else {k: str(v) for k,v in roots.items()}
    display = suggest_locations(rows)
    allowed = set()
    for row in display:
        row["aid"] = "album:" + locations.album_id(sources[row["source"]], row["path"])
        if row["lat"] is None:
            allowed.update((row["aid"], "photo:" + row["h"]))
    update_places()
    body = json.dumps(display, ensure_ascii=False).encode()
    items = rows
    files["photos"] = ("application/json", body)


def report(line):
    print(line, flush=True)
    files["progress"] = ("text/plain; charset=utf-8", line.encode())


def rebuild():
    rows = []
    batches = []
    relative = library.parent if names else None
    for label, base in roots.items():
        if not base.is_dir() or scan.linked(base) or base.resolve() != base:
            raise OSError("Photo folder unavailable")
        report(f"Listing {label}…")
        batches.append(scan.list_photos(base, label))
    progress = scan.Progress(batches, storage, relative, report)
    for (label, base), batch in zip(roots.items(), batches):
        rows.extend(scan.index(base, label, storage, relative, batch, progress))
    if FROZEN:
        portable.snapshot(storage, {"folders": names, "items": rows} if names else {})
    publish(rows)


if __name__ == "__main__":
    if FROZEN:
        from importlib.util import find_spec
        if any(find_spec(name) for name in ("PIL.ImageMath", "PIL._imagingmath")):
            sys.exit("Unexpected image arithmetic components in portable build.")
    ap = argparse.ArgumentParser(description="Browse local photos in your browser.")
    ap.add_argument(
        "folders", type=Path, nargs="*" if FROZEN else "+", help="One or more separate photo folders"
    )
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--select", action="store_true", help="Choose folders again")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    port = args.port
    if not 1024 <= port <= 65535:
        ap.error("Choose a port from 1024 through 65535.")
    storage = (
        Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "PhotoAtlas"
    ).resolve()
    if storage.is_relative_to(HOME):
        sys.exit("Keep the cache outside the application directory.")
    saved = {}
    library = APP
    if FROZEN:
        if sys.platform == "darwin":
            if args.no_browser:
                library = Path.cwd() / "PhotoAtlas"
            else:
                selected = picker.mac(False)
                if not selected:
                    sys.exit(0)
                library = selected[0].resolve(strict=True)
                if library.name.casefold() != "photoatlas":
                    sys.exit("Choose the PhotoAtlas folder on the drive.")
        storage = library / "PhotoAtlasData"
    portable.check_cache(storage)
    if FROZEN and not args.folders:
        if not args.select:
            saved = portable.snapshot(storage)
            if saved.get("folders"):
                try:
                    args.folders = portable.restore(library, saved["folders"])
                except (OSError, ValueError):
                    saved = {}
        if not args.folders or saved.get("choose"):
            args.folders = portable.choose(args.folders)
            saved = {}
    roots = read_sources(args.folders, storage)
    names = portable.relative_roots(library, roots) if FROZEN else []
    cache = storage / "thumbnails"
    slots = threading.BoundedSemaphore(3)
    editing = threading.Lock()
    files = {
        k: (typ, asset(k))
        for k, typ in (
            ("", "text/html; charset=utf-8"),
            ("app.css", "text/css; charset=utf-8"),
            ("earth.jpg", "image/jpeg"),
            ("city-search.js", "application/javascript; charset=utf-8"),
            ("app.js", "application/javascript; charset=utf-8"),
            ("leaf.js", "application/javascript"),
            ("leaf.css", "text/css"),
            ("world", "application/json"),
            ("credits", "text/plain; charset=utf-8"),
        )
    }
    if FROZEN:
        files[""] = (files[""][0], files[""][1].replace(b'id="actions" hidden', b'id="actions"'))
    if saved.get("folders") and "items" in saved and all(x.get("source") in roots for x in saved["items"]):
        publish(saved["items"])
    elif sys.platform == "darwin" and FROZEN and not args.no_browser:
        import tkinter as tk
        from concurrent.futures import ThreadPoolExecutor
        progress_ui = tk.Tk()
        progress_ui.title("Photo Atlas")
        progress_ui.protocol("WM_DELETE_WINDOW", lambda: None)
        line = tk.Label(progress_ui, text="Preparing library…", padx=24, pady=28, wraplength=600)
        line.pack()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(rebuild)
            def display_status():
                if future.done():
                    progress_ui.destroy()
                    return
                if "progress" in files:
                    line.config(text=files["progress"][1].decode())
                progress_ui.after(350, display_status)
            progress_ui.after(100, display_status)
            progress_ui.mainloop()
            future.result()
    else:
        rebuild()
    prefix = "/" + secrets.token_urlsafe(24) + "/"
    try:
        server = Server(("127.0.0.1", port), Handler)
    except OSError:
        sys.exit(
            f"Port {port} is busy. Close the other viewer or choose another --port."
        )
    host = f"127.0.0.1:{port}"
    url = "http://" + host + prefix
    print(
        f'{len(items):,} photos | {sum(r["lat"] is not None for r in items):,} on map'
    )
    print(url, flush=True)
    print("Leave this window open. Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        if sys.platform == "darwin" and FROZEN and not args.no_browser:
            import tkinter as tk
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            ui = tk.Tk()
            ui.title("Photo Atlas")
            tk.Label(ui, text="Photo Atlas is running. Close to stop.").pack(padx=30, pady=14)
            tk.Button(ui, text="Open browser", command=lambda: webbrowser.open(url)).pack()
            tk.Button(ui, text="Quit", command=ui.destroy).pack(pady=12)
            ui.mainloop()
            server.shutdown()
        else:
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
