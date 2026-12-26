"""Platform folder dialogs. No paths interpolated into scripts."""
from pathlib import Path
import sys


def windows(owner, probe=False):
    import ctypes as c
    from uuid import UUID
    ptr, uint = c.c_void_p, c.c_uint32
    ole = c.OleDLL("ole32")
    free = c.WinDLL("ole32").CoTaskMemFree
    free.argtypes, free.restype = [ptr], None

    def call(obj, index, types=(), args=(), result=c.c_long):
        table = c.cast(obj, c.POINTER(c.POINTER(ptr))).contents
        hr = c.WINFUNCTYPE(result, ptr, *types)(table[index])(obj, *args)
        if hr < 0:
            raise OSError(hr, "Windows folder dialog")
        return hr

    def release(obj):
        if obj:
            call(obj, 2, result=uint)

    dialog, selection = ptr(), ptr()
    ole.CoInitializeEx(None, 2)
    try:
        cls = UUID("dc1c5a9c-e88a-4dde-a5a1-60f82a20aef7").bytes_le
        iid = UUID("d57c7288-d4ad-4768-be02-9d969532d960").bytes_le
        ole.CoCreateInstance(cls, None, 1, iid, c.byref(dialog))
        options = uint()
        call(dialog, 10, [ptr], [c.byref(options)])
        # PICKFOLDERS, FORCEFILESYSTEM, ALLOWMULTISELECT, PATHMUSTEXIST, DONTADDTORECENT
        flags = 0x20 | 0x40 | 0x200 | 0x800 | 0x02000000
        call(dialog, 9, [uint], [options.value | flags])
        call(dialog, 17, [c.c_wchar_p], ["Select photo folders (Ctrl or Shift for multiple)"])
        if probe:
            call(dialog, 10, [ptr], [c.byref(options)])
            return options.value & flags == flags
        try:
            call(dialog, 3, [ptr], [owner])
        except OSError as exc:
            if exc.errno == -2147023673:  # cancelled
                return []
            raise
        call(dialog, 27, [ptr], [c.byref(selection)])
        count = uint()
        call(selection, 7, [ptr], [c.byref(count)])
        paths = []
        for i in range(count.value):
            item, name = ptr(), ptr()
            try:
                call(selection, 8, [uint, ptr], [i, c.byref(item)])
                call(item, 5, [uint, ptr], [0x80058000, c.byref(name)])
                paths.append(Path(c.wstring_at(name)))
            finally:
                free(name)
                release(item)
        return paths
    finally:
        release(selection)
        release(dialog)
        c.WinDLL("ole32").CoUninitialize()


def mac(multiple=True):
    import json
    import subprocess
    script = """
    function run(args) {
      const app = Application.currentApplication();
      app.includeStandardAdditions = true;
      const many = args[0] === 'many';
      try {
        const picked = app.chooseFolder({
          withPrompt: many ? 'Select photo folders (Command or Shift for multiple)' :
            'Select the PhotoAtlas folder on your SSD for the shared library',
          multipleSelectionsAllowed: many
        });
        return JSON.stringify((many ? picked : [picked]).map(x => x.toString()));
      } catch (e) { if (e.errorNumber === -128) return '[]'; throw e; }
    }
    """
    raw = subprocess.check_output(["/usr/bin/osascript", "-l", "JavaScript",
                                   "-e", script, "many" if multiple else "one"])
    return [Path(p) for p in json.loads(raw)]


def merge(paths, additions):
    updated = list(paths)
    for p in additions:
        if p in updated:
            continue
        if any(p in q.parents or q in p.parents for q in updated):
            raise ValueError("Choose either a parent folder or its subfolders.")
        updated.append(p)
    return updated


def choose(initial=()):
    from tkinter import Tk, filedialog, messagebox, Listbox, Button, Label, Frame
    ui = Tk()
    ui.title("Photo Atlas")
    paths = list(initial)
    result = []
    Label(ui, text="Review saved folders before opening" if initial else "Choose photo folders", font=("", 16, "bold")).pack(pady=12)
    Label(ui, text="Use Ctrl (Mac: Command) or Shift to select several. Add more from other locations.").pack(padx=16)
    box = Listbox(ui, width=76, height=10, selectmode="extended")
    box.pack(fill="both", expand=True, padx=16, pady=(12, 0))
    from tkinter import Scrollbar
    scroll = Scrollbar(ui, orient="horizontal", command=box.xview)
    box.config(xscrollcommand=scroll.set)
    scroll.pack(fill="x", padx=16, pady=(0, 6))
    bar = Frame(ui)
    bar.pack(fill="x", padx=12, pady=12)

    def update():
        box.delete(0, "end")
        for p in paths:
            box.insert("end", str(p))
        start.config(state="normal" if paths else "disabled")

    def add():
        try:
            if sys.platform == "win32":
                selected = windows(ui.winfo_id())
            elif sys.platform == "darwin":
                selected = mac()
            else:
                raise OSError()
        except Exception:
            single = filedialog.askdirectory(parent=ui, mustexist=True)
            selected = [Path(single)] if single else []
        try:
            paths[:] = merge(paths, selected)
            update()
        except ValueError as exc:
            messagebox.showwarning("Overlapping folders", str(exc), parent=ui)

    def remove():
        for i in reversed(box.curselection()):
            paths.pop(i)
        update()

    def accept():
        result.extend(paths)
        ui.destroy()

    Button(bar, text="Add folders…", command=add).pack(side="left")
    Button(bar, text="Remove selected", command=remove).pack(side="left")
    start = Button(bar, text="Open library", command=accept, state="disabled")
    start.pack(side="right")
    update()
    if not paths:
        ui.after(150, add)
    ui.mainloop()
    if not result:
        raise SystemExit(0)
    return result
