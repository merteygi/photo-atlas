"""Run a disposable end-to-end check on a copy of the packaged application."""
import json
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
        shutil.copytree("dist/PhotoAtlas", app)
        folder = root / "Test Pictures"
        folder.mkdir()
        image = folder / "test.jpg"
        Image.new("RGB", (40, 20), "blue").save(image)
        original = image.read_bytes()
        client = build_opener(ProxyHandler({}))
        with subprocess.Popen([app / "PhotoAtlas.exe", "--no-browser", folder],
                              cwd=root, stdout=subprocess.PIPE, text=True) as proc:
            try:
                url = next(line.strip() for line in proc.stdout
                           if line.startswith("http://127.0.0.1:8791/"))
                def get(path):
                    with client.open(url + path, timeout=10) as response:
                        return response.read()
                if len(json.loads(get("photos"))) != 1 or not get("img/180/0").startswith(b"\xff\xd8"):
                    raise RuntimeError("Preview failed")
                if image.read_bytes() != original or not (app / "PhotoAtlasData/sources.sqlite").is_file():
                    raise RuntimeError("Unexpected storage behavior")
            finally:
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    main()
