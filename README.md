# Photo Atlas

**Explore your photos by place, across folders and devices.** Spin the globe, open a cluster and follow a trip through the photos you took there. Photo Atlas runs locally and leaves your folder structure intact.

[![Tests](https://github.com/merteygi/photo-atlas/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/merteygi/photo-atlas/actions/workflows/tests.yml) ![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-32688e) ![WebGL](https://img.shields.io/badge/Globe-WebGL-51428c) ![SQLite](https://img.shields.io/badge/Index-SQLite-115e59)

![The Photo Atlas globe showing illustrated photo clusters across Europe, Africa and Asia](preview.jpg)

*Actual dashboard with 132 generated postcards from 12 fictional trips. The demo uses approximate city coordinates.*

[Try the demo](#quick-start) · [Explore](#explore) · [How it works](#how-it-works) · [Privacy](#local-data-and-privacy) · [Tests](#development)

## Download Photo Atlas

[Download v0.1.0 preview](https://github.com/merteygi/photo-atlas/releases/tag/v0.1.0) — no separate Python installation required for portable builds.

- **Windows x64:** Download `PhotoAtlas-Windows-x64.zip`, verify its SHA-256 checksum, extract the entire archive into a fresh folder, and launch `PhotoAtlas.exe` from that folder. Do not run it directly inside the ZIP.
- **macOS Intel:** Download `PhotoAtlas-x86_64.dmg`, verify its checksum, and open the disk image. Experimental; not tested on physical Mac hardware.
- **macOS Apple Silicon (M1 and later):** Download `PhotoAtlas-arm64.dmg`, verify its SHA-256 checksum, and open the disk image. Experimental; not tested on physical Mac hardware.

These are unsigned previews, not production-ready builds. Do not bypass operating-system security controls. See the release notes for the outstanding Pillow dependency warning.

## Quick start

Download and extract the project or clone it with Git. Use Python 3.10 or later. Run the following commands in the repository directory. Installation requires internet access. The viewer can then run offline.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
```

### macOS or Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python demo.py
```

Click a marker, switch to **Map**, or open **Library** and filter by the Lisbon tag. The demo generates its images in a temporary directory. Press Ctrl+C to stop.

### Browse your own folders

```powershell
.\.venv\Scripts\python.exe dashboard.py "D:\Photos" "D:\Archive"
```

```sh
.venv/bin/python dashboard.py "$HOME/Pictures"
```

Replace the example paths with your own dedicated photo folders. Use one or more non-overlapping directories outside the project. Source labels follow argument order. The first run reads metadata and file contents to build a local index. Repeat the command to refresh the index. Press Ctrl+C to stop. Use `--no-browser` for manual launch or `--port 8792` to change the default port.

## Explore

- Drag the globe to rotate. Scroll to zoom. Hover to pause rotation, or click a thumbnail to open a group. Switch to Map for city labels or when WebGL is unavailable.
- Search by folder, camera or date. Combine tags and narrow results by year or source.
- In the viewer, use the arrow keys to navigate, F to favourite and Escape to close.
- Only geotagged photos appear on the map. Library includes photos without GPS. The scan prefers EXIF capture dates, then recognisable filename dates. Unknown dates remain unsorted.
- Matching SHA-256 hashes appear once in Library and Places. Albums retains separate folder entries. No duplicate files are deleted.

The viewer supports JPEG, HEIC and other common still image formats supported by the installed decoders. Video playback, street maps and cloud sync are outside its scope.

## How it works

```mermaid
flowchart LR
  A[Selected folders] --> B[Read metadata and compute hashes]
  B --> C[(Local SQLite cache)]
  C --> D[Local Python server]
  A --> E[On-demand previews]
  E --> D
  D --> F[WebGL globe]
  D --> G[Leaflet map]
  D --> H[Library and albums]
```

The scanner compares file attributes with cached records on each launch. Unchanged files reuse existing metadata. The browser requests previews as you browse. The globe uses a bundled Earth texture, and the map uses local boundary and place data. No map API key is required.

If you already use [Photo Organizer](https://github.com/merteygi/photo-organizer), pass its output folder to Photo Atlas. The viewer skips the `_System` directory and builds its own index from the photos. Custom tags stored only in the organizer catalogue stay there.

## Local data and privacy

Only choose collections you have permission to browse. The app binds to 127.0.0.1 and creates a new URL on launch. Keep the URL private. Do not expose the server through a tunnel or publish it as a website.

The local SQLite index includes paths, file hashes, timestamps and GPS data. The thumbnail cache contains image previews. Both can persist after a folder is disconnected. Close the app and remove the PhotoAtlas cache directory to discard them.

- Windows uses `%LOCALAPPDATA%\PhotoAtlas`.
- macOS and Linux default to `~/.cache/PhotoAtlas`.

Favourites and view preferences use browser site storage for the selected port. Clearing that storage removes them. Folder arguments may appear in shell history. Keep logs, screenshots, settings, photos and databases out of commits and issue reports. Review staged changes before publishing. The Git ignore rules allow only specified project files and cannot protect private edits inside tracked files.

## Development

The [test workflow](.github/workflows/tests.yml) covers Ubuntu with Python 3.10 and Windows with Python 3.13. It checks generated GPS data, date selection, cache reuse, source isolation, duplicate hashes and bundled assets.

Run `python -m unittest -v` in the environment with dependencies installed. Tests generate disposable images. The scanner lives in `scan.py`, the local server in `dashboard.py`, and the interface in `web/`.

## Credits

The offline assets include Leaflet, Natural Earth via world-atlas, GeoNames and NASA Blue Marble imagery. See [asset credits](web/CREDITS.txt), [COPYING](web/COPYING) and [COPYING.LESSER](web/COPYING.LESSER) for sources and third-party terms.
