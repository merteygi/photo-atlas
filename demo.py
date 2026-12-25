"""Start Photo Atlas with temporary, illustrated postcards and fictional trips."""

import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, TiffImagePlugin

# Approximate public city centres. The photos and itinerary are entirely generated.
PLACES = [
    ("Reykjavik", 64, -22),
    ("Lisbon", 39, -9),
    ("Cairo", 30, 31),
    ("Nairobi", -1, 37),
    ("Dakar", 15, -17),
    ("Stockholm", 59, 18),
    ("Dubai", 25, 55),
    ("Rome", 42, 12),
    ("Tbilisi", 42, 45),
    ("Paris", 49, 2),
    ("Agadir", 30, -10),
    ("Tunis", 37, 10),
]
PALETTES = [
    ("#6ec5eb", "#f8fbff", "#6083b0", "#173d67"),
    ("#f78970", "#ffe9b6", "#b45345", "#5d314f"),
    ("#ffc96c", "#fff7da", "#ce7138", "#683845"),
    ("#9ddbc6", "#ffeb9e", "#448575", "#10404c"),
    ("#a099e9", "#f6bbac", "#655597", "#2e2954"),
]


def postcard(seed):
    rng = random.Random(seed)
    sky, horizon, ridge, shadow = PALETTES[seed % len(PALETTES)]
    image = Image.new("RGB", (640, 480), sky)
    draw = ImageDraw.Draw(image)
    x = rng.randint(230, 410)
    draw.ellipse((x - 60, 62, x + 60, 182), fill=horizon)
    for level, colour in enumerate((ridge, shadow)):
        peaks = [(i, rng.randint(90, 260) + level * 90) for i in range(-50, 751, 100)]
        draw.polygon([(-50, 480), *peaks, (750, 480)], fill=colour)
    draw.rectangle((0, 345, 640, 480), fill=ridge)
    for y in range(350, 480, 8):
        offset = rng.randint(-22, 22)
        w = rng.randint(15, 76)
        draw.line((x + offset - w, y, x + offset + w, y), fill=horizon, width=3)
    for _ in range(19):
        x = rng.choice([rng.randrange(150), rng.randrange(490, 640)])
        h = rng.randint(50, 215)
        draw.polygon([(x, 480 - h), (x - h // 4, 480), (x + h // 4, 480)], fill=shadow)
    return image


def generate(folder):
    for i, (name, lat, lon) in enumerate(PLACES):
        album = folder / name
        album.mkdir(parents=True)
        for j in range(5 + (i * 7) % 13):
            ex = Image.Exif()
            ex[34665] = {36867: f"2024:{i+1:02d}:{j+1:02d} 12:00:00"}

            def dms(value):
                return tuple(TiffImagePlugin.IFDRational(v) for v in (abs(value), j, 0))

            ex[34853] = {
                1: "N" if lat >= 0 else "S",
                2: dms(lat),
                3: "E" if lon >= 0 else "W",
                4: dms(lon),
            }
            postcard(i + 5 * j).save(
                album / f"postcard-{j:02d}.jpg", exif=ex, quality=92
            )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        generate(root / "Postcards")
        try:
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name("dashboard.py")),
                    str(root / "Postcards"),
                    "--port",
                    "8792",
                    *sys.argv[1:],
                ],
                env={**os.environ, "LOCALAPPDATA": str(root)},
                check=True,
            )
        except KeyboardInterrupt:
            pass
