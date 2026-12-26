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

    def do_GET(self):
        try:
            if (self.headers.get_all("Host") != [host]
                    or self.headers.get("Sec-Fetch-Site") == "cross-site"
                    or not self.path.startswith(prefix)):
                return self.send_error(404)
            k = urlsplit(self.path).path[len(prefix) :]
            if k in files:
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
        roots[f"Folder {i}"] = base
    return roots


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
    if FROZEN:
        storage = APP / "PhotoAtlasData"
        if not args.folders:
            args.folders = portable.choose()
    roots = read_sources(args.folders, storage)
    portable.check_cache(storage)
    cache = storage / "thumbnails"
    slots = threading.BoundedSemaphore(3)
    items = []
    try:
        for label, base in roots.items():
            items.extend(scan.index(base, label, storage))
    except KeyboardInterrupt:
        sys.exit("Scan paused. Run the same command to resume.")
    items.sort(key=lambda x: x["stamp"], reverse=True)
    print(
        f'{len(items)-len(set(x["h"] for x in items)):,} repeated hashes. No files removed.'
    )
    files = {
        k: (typ, asset(k))
        for k, typ in (
            ("", "text/html; charset=utf-8"),
            ("app.css", "text/css; charset=utf-8"),
            ("earth.jpg", "image/jpeg"),
            ("app.js", "application/javascript; charset=utf-8"),
            ("leaf.js", "application/javascript"),
            ("leaf.css", "text/css"),
            ("world", "application/json"),
            ("credits", "text/plain; charset=utf-8"),
        )
    }
    files["photos"] = (
        "application/json",
        json.dumps(items, ensure_ascii=False).encode(),
    )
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
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
