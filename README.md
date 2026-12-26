# Photo Atlas

**Explore your photos by place, across folders and devices.** Spin the globe, open a cluster and follow a trip through the photos you took there. Photo Atlas runs locally and leaves your folder structure intact.

[![Tests](https://github.com/merteygi/photo-atlas/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/merteygi/photo-atlas/actions/workflows/tests.yml) ![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-32688e) ![WebGL](https://img.shields.io/badge/Globe-WebGL-51428c) ![SQLite](https://img.shields.io/badge/Index-SQLite-115e59)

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

Download and extract the project or clone it with Git. Use Python 3.11 or later. Read the [open dependency advisory](SECURITY.md) before running from source: the portable exclusion does not protect a Python installation. Run the following commands in the repository directory. Installation requires internet access. The viewer can then run offline.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe demo.py
```

### macOS or Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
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

Source runs compare file attributes with cached records on each launch. Unchanged files reuse existing metadata. The browser requests previews as you browse. The globe uses a bundled Earth texture, and the map uses local boundary and place data. No map API key is required.

If you already use [Photo Organizer](https://github.com/merteygi/photo-organizer), pass its output folder to Photo Atlas. The viewer skips the `_System` directory and builds its own index from the photos. Custom tags stored only in the organizer catalogue stay there.

## Local data and privacy

Only choose collections you have permission to browse. The app binds to 127.0.0.1 and creates a new URL on launch. Keep the URL private. Do not expose the server through a tunnel or publish it as a website.

The local SQLite index includes paths, file hashes, timestamps and GPS data. The thumbnail cache contains image previews. Both can persist after a folder is disconnected. Close the app and remove only sources.sqlite and thumbnails to discard them. Keep locations.sqlite for manual locations.

- Windows uses `%LOCALAPPDATA%\PhotoAtlas`.
- macOS and Linux default to `~/.cache/PhotoAtlas`.

Favourites and view preferences use browser site storage for the selected port. Clearing that storage removes them. Folder arguments may appear in shell history. Keep logs, screenshots, settings, photos and databases out of commits and issue reports. Review staged changes before publishing. The Git ignore rules allow only specified project files and cannot protect private edits inside tracked files.

## Development

The [test workflow](.github/workflows/tests.yml) covers Ubuntu with Python 3.11 and Windows with Python 3.13. It checks generated GPS data, date selection, cache reuse, source isolation, duplicate hashes and bundled assets.

Run `python -m unittest -v` in the environment with dependencies installed. Tests generate disposable images. The scanner lives in `scan.py`, the local server in `dashboard.py`, and the interface in `web/`.

## Credits

The offline assets include Leaflet, Natural Earth via world-atlas, GeoNames and NASA Blue Marble imagery. See [asset credits](web/CREDITS.txt), [COPYING](web/COPYING) and [COPYING.LESSER](web/COPYING.LESSER) for sources and third-party terms.

## Portable previews

These test builds include Python. Read [verification instructions](SECURITY.md) and [local data and privacy](PRIVACY.md) before use. Keep the drive private and use only one viewer at a time.

- **Windows x64** · Extract the verified inner ZIP to a fresh PhotoAtlas folder at the drive root. Start PhotoAtlas.exe. To upgrade, close the viewer, keep the old folder separately and copy only your trusted PhotoAtlasData folder to the fresh installation. Press Ctrl+C to stop.
- **Mac** · Choose the arm64 disk image for Apple silicon or x86_64 for Intel. Keep the app inside the mounted disk image to preserve bundle links on exFAT. Open PhotoAtlas.app if allowed by your Mac. Choose the writable PhotoAtlas folder on the SSD for the shared index. Create this folder at the drive root first if needed. Use Quit before ejecting. These previews lack Developer ID signing and notarization. Gatekeeper may block them. Do not disable security controls.

Use Ctrl on Windows or Command on macOS to pick multiple folders. Shift selects a range. Add folders from different locations, remove unwanted selections, then choose Open library. Selecting a parent includes its subfolders.

The app remembers photo folders under the same parent as PhotoAtlas, including nested folders elsewhere on that drive. If any selection falls outside that tree, choose folders again on the next launch. Check the suggested paths and confirm them on each interactive launch. Unchanged selections can reuse the saved snapshot without a full refresh. In portable mode, pass explicit photo folders with --no-browser. Use **Refresh** to find additions, edits and removals. **Folders** requests a new selection at the next launch. The finish estimate adapts as the scanner learns how long new and cached files take. It excludes listing time and final database writes.

Only use trusted drives and photos. The viewer skips links, multiply linked files, mismatched extensions, files over 256 MiB and images over 80 megapixels or 65,535 pixels per edge. A cached entry may remain in the catalogue until refreshed. The unencrypted cache is not proof of authenticity.

Portable refresh checks relative paths, file size and modification time. Replacing a file without changing either attribute can leave stale previews. For a full rebuild close the viewer and back up PhotoAtlasData, then remove only sources.sqlite and thumbnails. Keep locations.sqlite.

### Reading the map

Places counts each distinct file hash once. The headline shows the full library. If filters narrow the selection, the counts and percentages below refer to matching photos. On map includes locations outside the current viewport. Photos in view changes with zoom and rotation. All photos remain accessible through Library.

**Include estimates** is off by default and appears only when there are candidates. A photo without GPS must have an EXIF capture time strictly between two GPS images in the same source, folder, day and camera model. Those images must be at most two minutes and 50 metres apart. The viewer uses the nearer photo in time. An amber ≈ indicates that a marker includes estimates. Individual previews identify estimated photos. Different devices can share a model, and camera clocks can be wrong. Treat estimates as suggestions. No GPS tags are written.

### Set a place yourself

Open **Albums → an album → Set album location**, or open a photo without GPS and choose **Set location**. Search the offline city list, click a point on the map or enter decimal coordinates such as `44.43, 26.10`. Check the point, optionally add a place name, then save. Named pins are searchable. The offline map has city labels and borders, without street-level detail.

An album pin is a default for the full folder, including hidden or filtered files and future additions. An individual photo pin follows its file hash, including exact copies. Recorded GPS stays protected. Photo pins take priority over album defaults, which take priority over optional estimates. Use **Edit location → Remove pin** to revert. Renaming a folder may require setting the album default again.

For a multi-city trip, pin individual photos if there is no single location that represents the album. Check the number of affected files before saving an album default.

### Set one location for a selection

Open Library, an album, Favourites or a place. Choose **Select photos** and click thumbnails, or start with Ctrl-click on Windows or Command-click on Mac. Shift-click extends the selection from the last individually clicked photo. Click a selected thumbnail again to deselect it. Escape or Cancel clears the selection. Changing views or filters also clears it.

Choose **Set location**, review the number of unique targets, then click a point or search for a city. Recorded GPS is protected. Exact copies share one photo pin. The editor asks before replacing existing photo pins. Select the same group and use **Remove photo pins** to fall back to album defaults. Removing a replacement does not recover an older individual pin.

A group save uses one local SQLite transaction for up to 50,000 unique photos. It does not rescan the folders. The viewer keeps the loaded thumbnails in place unless a text search must be reapplied.

### Offline city search

Try **Nessebar** for Nesebar, **Bükreş** for Bucharest, or **Izmir** for İzmir. The picker ranks exact names first, recognizes a curated list of alternative spellings and offers similar spellings for longer queries with one typo. Check the coordinates before choosing between places with the same name. Only a deliberate selection and save updates a pin.

Library search also recognizes supported single-word aliases in existing text. It does not reverse-geocode photos. The city index is built locally in small batches when the location editor first opens. No new scan or online lookup is needed. Run `node test_cities.js` to test against the bundled city list.
