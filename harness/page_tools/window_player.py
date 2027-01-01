"""Runs inside the sandbox, on a desktop that nobody sees: starts a finished window program (tkinter) once, in a copy, with a folder of sample files.
Fills in its fields, presses every button and tells which errors came. A user who starts it with a double click would see nothing at all of them.
python window_player.py FOLDER FILE MARKER"""
import json
import os
import runpy
import shutil
import sys
import tempfile
import threading
import time
import traceback
import tkinter
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

SECONDS, PRESSES = 20, 40
NOT_OURS = ("PermissionError", "URLError", "gaierror", "ConnectionError", "ConnectionRefusedError", "TimeoutError")      # the sandbox has no internet and keeps files safe
LEAVE = ("quit", "exit", "close", "cancel", "beenden")
folder, file, marker = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
found, played, doing = [], [False], ["Starting it"]
real_exit = os._exit


def note(kind, error, trace):
    if kind.__name__ in NOT_OURS or issubclass(kind, (SystemExit, KeyboardInterrupt)):
        return
    own = [f for f in traceback.extract_tb(trace) if Path(f.filename).is_relative_to(copy)]
    place = f" ({Path(own[-1].filename).relative_to(copy).as_posix()} line {own[-1].lineno}, in {own[-1].name})" if own else ""
    text = f"{doing[0]} gives an error: {kind.__name__}: {str(error)[:300]}{place}"
    if not any(t.partition(" gives an error")[2] == text.partition(" gives an error")[2] for t in found):
        found.append(text)


def end():
    sys.stdout.write("\n" + marker + json.dumps({"played": played[0], "found": found[:5]}) + "\n")
    sys.stdout.flush()
    real_exit(0)


def every(widget):
    for child in widget.winfo_children():
        yield child
        yield from every(child)


def words(widget):
    try:
        return str(widget.cget("text")).strip()
    except (tkinter.TclError, ValueError, AttributeError):
        return ""


def fill(root):
    label = ""
    for widget in every(root):
        label = words(widget) or label
        if isinstance(widget, tkinter.Entry) and type(widget).__name__ != "Combobox":
            try:
                if not widget.get() and str(widget.cget("state")) == "normal":
                    widget.insert(0, str(samples) if any(w in label.lower() for w in ("folder", "directory", "path", "ordner")) else "12")
            except tkinter.TclError:
                pass


def play(root, *_):
    if played[0]:
        return
    played[0], until, count = True, time.monotonic() + SECONDS, 0

    def pump(seconds):
        stop = time.monotonic() + seconds
        while time.monotonic() < stop:
            root.update()
            time.sleep(0.01)
    try:
        pump(0.3)
        for turn in range(3):                                    # with empty fields, filled in, and once more for what can be pressed only now
            if turn == 1:
                fill(root)
            for widget in list(every(root)):
                if time.monotonic() > until or count >= PRESSES:
                    return
                try:
                    name = words(widget)
                    if not hasattr(widget, "invoke") or isinstance(widget, tkinter.Menu) or not widget.winfo_exists() or str(widget.cget("state")) == "disabled" or name.lower().startswith(LEAVE):
                        continue
                except (tkinter.TclError, ValueError, AttributeError):
                    continue
                count += 1
                doing[0] = f"Pressing “{name or type(widget).__name__}”" + (" while the fields are empty" if not turn and any(isinstance(w, tkinter.Entry) for w in every(root)) else "")
                try:
                    widget.invoke()
                except tkinter.TclError as error:
                    if "application has been destroyed" in str(error) or "invalid command name" in str(error):
                        return
                    note(type(error), error, error.__traceback__)
                except Exception as error:
                    note(type(error), error, error.__traceback__)
                pump(0.25)
    except tkinter.TclError:
        pass                                                     # a button closed the window


home = Path(tempfile.mkdtemp())
copy, samples = home / "program", home / "sample files"
shutil.copytree(folder, copy, ignore=shutil.ignore_patterns("tests", ".git", "__pycache__", "node_modules"))
samples.mkdir()
(samples / "holiday.jpg").write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9")
(samples / "notes.txt").write_text("Milk 2\nBread 1\n", "utf-8")
(samples / "table.csv").write_text("date,name,amount\n2026-01-05,Milk,2.50\n2026-01-09,Bread,3.10\n", "utf-8")


def one(**wish):
    for _, pattern in wish.get("filetypes") or ():
        for ending in pattern.split() if isinstance(pattern, str) else pattern:
            for sample in sorted(samples.iterdir()):
                if sample.suffix == ending.lstrip("*"):
                    return str(sample)
    return str(samples / "notes.txt")


filedialog.askdirectory = lambda **k: str(samples)
filedialog.askopenfilename = one
filedialog.askopenfilenames = lambda **k: (one(**k),)
filedialog.askopenfile = lambda mode="r", **k: open(one(**k), mode)
filedialog.asksaveasfilename = lambda **k: str(home / ("result" + (k.get("defaultextension") or ".txt")))
filedialog.asksaveasfile = lambda mode="w", **k: open(home / "result.txt", mode)
for name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, lambda *a, **k: "ok")
for name in ("askyesno", "askokcancel", "askretrycancel", "askyesnocancel"):
    setattr(messagebox, name, lambda *a, **k: True)
messagebox.askquestion = lambda *a, **k: "yes"
simpledialog.askstring, simpledialog.askinteger, simpledialog.askfloat = (lambda *a, **k: "Test"), (lambda *a, **k: 3), (lambda *a, **k: 3.0)
os.startfile = lambda *a, **k: None
tkinter.Tk.report_callback_exception = lambda self, kind, error, trace: note(kind, error, trace)
tkinter.Misc.wait_window = lambda self, window=None: self.update()
tkinter.Misc.mainloop = play
tkinter.mainloop = lambda n=0: play(tkinter._default_root)
threading.excepthook = lambda a: note(a.exc_type, a.exc_value, a.exc_traceback)
threading.Timer(SECONDS + 8, end).start()                        # a loop without an end
os.chdir(copy)
sys.path[0], sys.argv = str(copy), [file]
try:
    runpy.run_path(str(copy / file), run_name="__main__")
except SystemExit:
    pass
except BaseException as error:
    note(type(error), error, error.__traceback__)
end()
