"""Portable mode is enabled only in the packaged viewer."""
from pathlib import Path
import os
import scan


def choose():
    from tkinter import Tk, filedialog, messagebox
    ui = Tk()
    ui.withdraw()
    paths = []
    try:
        while True:
            folder = filedialog.askdirectory(parent=ui, mustexist=True,
                                             title="Choose a trusted photo folder")
            if not folder:
                raise SystemExit(0)
            paths.append(Path(folder))
            if not messagebox.askyesno("Photo Atlas", "Add another photo folder?", parent=ui):
                return paths
    finally:
        ui.destroy()


def check_cache(base):
    # Reject redirected cache writes, including SQLite journal files.
    if not os.path.lexists(base):
        return
    def failed(error):
        raise error
    if scan.linked(base) or not base.is_dir():
        raise SystemExit("Unsafe cache directory.")
    for parent, dirs, names in os.walk(base, onerror=failed):
        for name in dirs + names:
            p = Path(parent) / name
            if scan.linked(p) or (p.is_file() and p.stat().st_nlink > 1):
                raise SystemExit("Links in cache. Choose a clean application folder.")
