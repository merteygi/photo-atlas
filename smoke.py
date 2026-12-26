"""Run a disposable end-to-end check on a copy of the packaged application."""
import json
import sys
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import build_opener, ProxyHandler
from PIL import Image


def main():
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        app = root / "Portable Viewer"
        mac = sys.platform == "darwin"
        if mac:
            app = root / "PhotoAtlas"
            app.mkdir()
            exe = Path("dist/PhotoAtlas.app/Contents/MacOS/PhotoAtlas").resolve()
        else:
            shutil.copytree("dist/PhotoAtlas", app)
            exe = app / "PhotoAtlas.exe"
        folder = root / "Test Pictures"
        folder.mkdir()
        image = folder / "test.jpg"
        Image.new("RGB", (40, 20), "blue").save(image)
        original = image.read_bytes()
        client = build_opener(ProxyHandler({}))
        with subprocess.Popen([exe, "--no-browser", folder],
                              cwd=root, stdout=subprocess.PIPE, text=True) as proc:
            try:
                url = next(line.strip() for line in proc.stdout
                           if line.startswith("http://127.0.0.1:8791/"))
                def get(path):
                    with client.open(url + path, timeout=10) as response:
                        return response.read()
                if [p["source"] for p in json.loads(get("photos"))] != ["Test Pictures"] or not get("img/180/0").startswith(b"\xff\xd8"):
                    raise RuntimeError("Preview failed")
                from urllib.request import Request
                from urllib.parse import urlsplit
                record = json.loads(get("photos"))[0]
                state = json.loads(get("locations"))
                pin = {"name": "Example", "lat": 51.0, "lon": 4.0}
                payload = {"id": record["aid"], "pin": pin, "revision": state["revision"]}
                req = Request(url+"location", data=json.dumps(payload).encode(),
                              headers={"Origin": "http://"+urlsplit(url).netloc,
                                       "X-Atlas":"location", "Content-Type":"application/json"})
                with client.open(req, timeout=10) as result:
                    if json.load(result)["pins"][record["aid"]] != pin:
                        raise RuntimeError("Location save failed")
                second = folder / "second.jpg"
                Image.new("RGB", (40, 20), "green").save(second)
                request = Request(url+"refresh", method="POST", headers={
                    "Origin": "http://" + urlsplit(url).netloc, "X-Atlas": "refresh"})
                with client.open(request, timeout=15) as result:
                    if result.status != 204 or len(json.loads(get("photos"))) != 2:
                        raise RuntimeError("Refresh failed")
                if json.loads(get("locations"))["pins"].get(record["aid"]) != pin:
                    raise RuntimeError("Album location missing after refresh")
                state = json.loads(get("locations"))
                keys = ["photo:" + row["h"] for row in json.loads(get("photos"))]
                payload = {"ids": keys, "pin": pin, "revision": state["revision"]}
                request = Request(url+"location", data=json.dumps(payload).encode(),
                                  headers={"Origin": "http://"+urlsplit(url).netloc,
                                           "X-Atlas":"location", "Content-Type":"application/json"})
                with client.open(request, timeout=10) as result:
                    if json.load(result)["pin"] != pin:
                        raise RuntimeError("Batch save failed")
                saved = json.loads(get("locations"))["pins"]
                if len(set(keys)) != 2 or any(saved[key] != pin for key in keys):
                    raise RuntimeError("Batch incomplete")
                progress = get("progress")
                if b"Test Pictures" not in progress or b"estimated finish" not in progress:
                    raise RuntimeError("Progress unavailable")
                if image.read_bytes() != original or not (app / "PhotoAtlasData/sources.sqlite").is_file():
                    raise RuntimeError("Unexpected storage behavior")
            finally:
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    main()
