"""Starts Curlicue. The entry in the Start menu does the same without a terminal.

Running it again while it is already open brings up its window instead of starting a second copy.
"""
import contextlib
import errno
import io
import json
import msvcrt
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import config
import uninstall
from harness import maps, sandbox, taskbar, trust
from harness.engine import ACTIVE, Engine
from harness.fake_model import FakeModels
from harness.files import CommandError
from harness.models import ModelManager
from harness.server import ControlCentre
from harness.store import Store
from harness.updater import Updater

PATIENCE = 45                                            # seconds for our own window to show the first page. After that Edge does it
GRACE = 8                                                # seconds for a new window to get in touch
RUNNING_FILE = config.DATA_DIR / "running.json"
TURN_FILE = config.DATA_DIR / "starting.lock"            # held by the copy that is starting
EDGE_FLAGS = ["--window-size=1440,900", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
              "--disable-background-mode", "--disable-background-networking", "--disable-component-update", "--disable-default-apps",
              "--renderer-process-limit=1", "--disable-features=msEdgeSidebarV2,msUndersideButton,Translate"]


def calm_profile(folder=config.UI_PROFILE):
    """The window has no developer tools: F12 does nothing. Only in our own profile, never in the user's Edge."""
    file = folder / "Default" / "Preferences"
    try:
        saved = json.loads(file.read_text("utf-8")) if file.exists() else {}
        if saved.get("devtools", {}).get("availability") == 2:
            return
        saved.setdefault("devtools", {})["availability"] = 2
        file.parent.mkdir(parents=True, exist_ok=True)
        fresh = file.with_name("Preferences.new")
        fresh.write_text(json.dumps(saved, separators=(",", ":")), "utf-8")
        fresh.replace(file)
    except (OSError, ValueError, AttributeError, TypeError):
        pass                                                 # then it is only the keys that ui/js/keys.js holds back


def open_edge(address):
    if os.environ.get("CURLICUE_NO_WINDOW"):                 # set for all tests: none of them may ever show a window
        raise SystemExit("A test tried to open the real window.")
    calm_profile()
    return subprocess.Popen([str(config.EDGE), f"--app={address}", f"--user-data-dir={config.UI_PROFILE}", *EDGE_FLAGS])


def open_window(address):
    """Our own window, or None if Windows does not let it start."""
    if os.environ.get("CURLICUE_NO_WINDOW"):
        raise SystemExit("A test tried to open the real window.")
    if os.environ.get("CURLICUE_EDGE") or not config.WINDOW.exists():
        return None
    try:
        return subprocess.Popen([str(config.WINDOW), address, str(config.WINDOW_DATA)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:                                              # blocked, for example because it is not signed
        return None


def already_running():
    """If another copy is open, asks it to show its window. Returns True if that worked."""
    try:
        saved = json.loads(RUNNING_FILE.read_text("utf-8"))
        request = urllib.request.Request(f"http://{saved['address']}/api/window", b"{}", {
            "Cookie": f"harness={saved['cookie']}", "X-Token": saved["token"], "Content-Type": "application/json"})
        return urllib.request.urlopen(request, timeout=3).status == 200
    except (OSError, ValueError, KeyError):
        return False


class Harness:
    """Joins the parts together."""

    def __init__(self, database=None, port=config.GUI_PORT, demo_delay=0.03):
        self.store, self.window, self.centre, self.own = Store(database), None, None, True      # own: try our own window before Edge
        self.models = ModelManager(self._live)
        self.engine = Engine(self.store, self.models, FakeModels(self._live, delay=demo_delay))
        self.leaving = False                             # closed for good, to be taken off the computer
        self.again = threading.Event()                   # set when the app must close and open again, for a new version or new models
        self.centre = ControlCentre(self.store, self.engine, self.show_window, port, self.again.set, self.leave)

    def leave(self):
        self.leaving = True
        self.again.set()

    def first_view(self):
        """Somebody new starts with the simple view, and is asked at once. Who has used Curlicue already keeps everything. Decided once."""
        saved = self.store.saved_settings()
        if "simple" not in saved:
            used = saved or not config.NO_MODELS or any(config.TALKS_DIR.glob("*.json"))
            self.store.set_settings({"simple": not used, "picked": bool(used)})
        elif "picked" not in saved:                          # from before there was that question
            self.store.set_settings({"picked": True})

    def _live(self, kind, data):
        if self.centre:
            self.centre.live(kind, data)

    def show_window(self):
        address = self.centre.launch_address()
        self.window = self.own and open_window(address) or None
        self.own, self.seen = bool(self.window), False
        self.window, self.opened = self.window or open_edge(address), time.monotonic()
        taskbar.mark_soon("Curlicue", self.window.pid)

    def window_closed(self):
        """Edge may hand a window over to a process that is there already, and then the one we started ends at once. So a page that listens counts as well."""
        self.seen = self.seen or bool(self.store.listeners)
        stuck = self.window.poll() is None and time.monotonic() - self.opened > PATIENCE
        if self.own and not self.seen and (self.window.poll() or stuck):
            self.own = False                             # it ended with an error or stayed empty: no WebView2 on this computer, or it is blocked
            if stuck:
                close_window(self.window)
            self.show_window()
            return False
        return self.window.poll() is not None and not self.store.listeners and time.monotonic() - self.opened > GRACE

    def in_background(self):
        """Planned tasks go on without a window, if the user wants that."""
        return self.store.settings()["background"] and self.centre.tasks.any_on()

    def leave_window(self):
        """What belongs to the window ends with it, and the memory is given back."""
        for end in (self.centre.private.fire, self.centre.computer.halt, self.centre.coder.halt):
            try:
                end()
            except CommandError:
                pass
        for room in self.centre.rooms:
            if not room.working:
                room.models.unload()

    def start(self):
        threading.Thread(target=self.centre.serve_forever, args=(0.2,), daemon=True).start()
        self.engine.start()

    def stop(self):
        self.centre.stopping = True
        self.centre.finder.close()
        self.centre.phone.close()
        self.centre.shop.closing.set()                   # after an update this program waits for the new one, and must not go on working beside it
        self.centre.updater.closing = True
        self.engine.shut_down()
        self.centre.private.fire()
        self.centre.connectors.hang_up()
        self.centre.computer.shut()
        self.centre.coder.shut()
        self.centre.tasks.shut()
        self.centre.talk.close()
        self.centre.easel.close()
        self.centre.other.close()
        self.centre.lend.close()
        self.centre.folders.close()
        self.centre.sync.last_call()
        self.centre.shop.cancel()
        self.centre.workshop.release()
        self.models.unload()
        self.centre.shutdown()
        self.centre.server_close()                       # gives the port back: this program may wait for the next copy, which needs it
        self.store.close()


def my_turn(port, seconds=40):
    """Waits until this copy may start. None: another one is open, and shows its window now. Otherwise what to close once this copy can be found.

    The copy before this one may still be closing: it ends its work and sends the last chats. And somebody who clicks twice starts two at once. FOUND: the second looked for
    the first only once, too early, waited 40 seconds and then said that the port is in use. Both could also have put a new version in place at the same time."""
    until, turn = time.monotonic() + seconds, None
    while True:
        if already_running():
            if turn:
                turn.close()
            return None
        try:
            if turn is None:
                TURN_FILE.parent.mkdir(parents=True, exist_ok=True)
                turn = _locked(TURN_FILE)
            with socket.socket() as trial:
                trial.bind((config.HOST, port))
            return turn
        except OSError:
            if time.monotonic() > until:
                return turn or io.BytesIO()                  # the start itself then says what is wrong
            time.sleep(0.3)


def _locked(path):
    """Windows gives the lock back by itself when a copy ends, however it ends."""
    file = open(path, "ab")
    try:
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        file.close()
        raise
    return file


def cannot_start(problem):
    if sys.stdout is None:                                   # started from the shortcut, where nobody sees a terminal
        taskbar.say(problem, "Curlicue cannot start")
    sys.exit(problem)


def check():
    """Does this version open? Asked by the version before it, see harness/updater.py. Shows no window, uses a data file of its own and loads no model."""
    if config.PROBLEM:
        print(f"Note: {config.PROBLEM}")                     # that is about this computer, not about this version
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        harness = Harness(Path(folder) / "check.db", port=0)
        harness.start()
        try:
            address = f"http://{harness.centre.address}"
            for path in ("/", "/js/app.js", "/api/everything", "/api/talk", "/api/easel", "/api/shop"):
                with urllib.request.urlopen(urllib.request.Request(address + path, headers={"Cookie": f"harness={harness.centre.cookie}"}), timeout=20) as answer:
                    if answer.status != 200 or not answer.read():
                        sys.exit(f"{path} does not answer")
        finally:
            harness.stop()
    print("This version starts.")


def close_window(window):
    """Asks the window to close, as if its cross was pressed."""
    taskbar.close("Curlicue", window.pid)
    if window.poll() is None:
        subprocess.run(["taskkill", "/PID", str(window.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            window.wait(6)
        except subprocess.TimeoutExpired:
            window.terminate()


def main():
    trust.use()
    if "--check" in sys.argv:
        return check()
    turn = my_turn(config.GUI_PORT)                          # before anything else: a copy that closes still uses the files
    if turn is None:
        print("Curlicue is already open. Its window has been brought up.")
        return
    if Updater().install():                                  # tried out while the app was open before
        turn.close()                                         # the next one needs it, and this one waits for it
        return start_again()
    if config.PROBLEM:
        cannot_start(config.PROBLEM)
    try:
        harness = Harness()
    except (OSError, sqlite3.Error) as error:
        if getattr(error, "winerror", None) in (10013, 10048):
            cannot_start(f"Port {config.GUI_PORT} is in use ({error}). Another Curlicue may still be closing: wait a moment and open it again. If that does not help, change GUI_PORT in config.py.")
        if "disk is full" in str(error):
            error = OSError(errno.ENOSPC, "No space left on device")
        cannot_start(f"Curlicue could not open its own files in {config.DATA_DIR}. {trust.plain(error)}")
    with contextlib.suppress(OSError):                       # a full drive: it opens all the same, so that one can make room
        RUNNING_FILE.write_text(json.dumps({"address": harness.centre.address, "cookie": harness.centre.cookie, "token": harness.centre.token}), "utf-8")
    turn.close()
    harness.first_view()
    harness.start()
    harness.centre.updater.watch(lambda: harness.store.settings()["updates"])
    harness.centre.anywhere.switch(harness.store.settings()["anywhere"])
    harness.centre.lend.wake()
    harness.centre.copilot.listen(harness.centre.copilot.on())
    harness.centre.sync.watch()
    harness.centre.direct.watch()
    harness.centre.phone.watch()
    harness.centre.shop.watch()
    harness.centre.engines.watch()
    harness.centre.tasks.watch()
    harness.centre.finder.watch()
    threading.Thread(target=maps.tidy, daemon=True).start()
    threading.Thread(target=sandbox.tidy, daemon=True).start()
    try:
        uninstall.enter(config.VERSION)                      # an installed copy tells the list of apps in Windows its number
    except OSError:
        pass
    harness.show_window()
    if harness.store.damaged:
        taskbar.notify("A file of Curlicue was damaged", "Settings and Agent jobs were taken over as far as they could be read. Your chats are not in that file.")
    print("Curlicue is open. Close its window when no job is running, or press Stop here, to end it.")
    try:
        while True:
            if harness.again.wait(1):
                close_window(harness.window)
                break
            if harness.window_closed():
                job = harness.engine.current()
                if job is None or job["state"] not in ACTIVE:
                    if not harness.in_background():
                        break
                    harness.leave_window()
                    taskbar.notify("Curlicue keeps running", "Your planned tasks go on. Open Curlicue to see them, or to switch this off under Agent, Tasks.")
                    while harness.window_closed() and harness.in_background() and not harness.again.is_set():
                        time.sleep(1)
                    continue
                print("The window is closed but a job is still running. Run main.py again to see it, or press Stop here to end it.")
                while harness.window_closed():
                    time.sleep(1)
                    job = harness.engine.current()
                    if job is None or job["state"] not in ACTIVE:
                        break
    except KeyboardInterrupt:
        pass
    print("Closing...")
    harness.centre.stopping = True
    RUNNING_FILE.unlink(missing_ok=True)                     # first this: the next copy writes its own as soon as this one lets go
    harness.stop()
    if harness.again.is_set() and not harness.leaving:
        start_again()



def start_again():
    """The files may be new, so a new Python reads them. This one waits, for when somebody looks at its terminal."""
    sys.exit(subprocess.call([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]], cwd=config.PROJECT_DIR))


if __name__ == "__main__":
    main()
