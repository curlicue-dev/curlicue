"""Starts Curlicue. In PyCharm, just press Run, or use the shortcut C:\\AI\\Curlicue.lnk (it has no terminal).

Running it again while it is already open brings up its window instead of starting a second copy.
"""
import json
import subprocess
import sys
import threading
import time
import urllib.request

import config
from harness import taskbar
from harness.engine import ACTIVE, Engine
from harness.fake_model import FakeModels
from harness.models import ModelManager
from harness.server import ControlCentre
from harness.store import Store

RUNNING_FILE = config.DATA_DIR / "running.json"
EDGE_FLAGS = ["--window-size=1440,900", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
              "--disable-background-mode", "--disable-background-networking", "--disable-component-update", "--disable-default-apps",
              "--renderer-process-limit=1", "--disable-features=msEdgeSidebarV2,msUndersideButton,Translate"]


def open_edge(address):
    return subprocess.Popen([str(config.EDGE), f"--app={address}", f"--user-data-dir={config.UI_PROFILE}", *EDGE_FLAGS])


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
        self.store, self.window, self.centre = Store(database), None, None
        self.models = ModelManager(self._live)
        self.engine = Engine(self.store, self.models, FakeModels(self._live, delay=demo_delay))
        self.centre = ControlCentre(self.store, self.engine, self.show_window, port)

    def _live(self, kind, data):
        if self.centre:
            self.centre.live(kind, data)

    def show_window(self):
        self.window = open_edge(self.centre.launch_address())
        taskbar.mark_soon("Curlicue")

    def start(self):
        threading.Thread(target=self.centre.serve_forever, args=(0.2,), daemon=True).start()
        self.engine.start()

    def stop(self):
        self.centre.stopping = True
        self.engine.shut_down()
        self.centre.private.fire()
        self.centre.talk.close()
        self.centre.easel.close()
        self.models.unload()
        self.centre.shutdown()
        self.store.close()


def main():
    if already_running():
        print("Curlicue is already open. Its window has been brought up.")
        return
    if config.PROBLEM:
        if sys.stdout is None:          # started from the shortcut
            taskbar.say(config.PROBLEM, "Curlicue cannot start")
        sys.exit(config.PROBLEM)
    try:
        harness = Harness()
    except OSError as error:
        problem = f"Port {config.GUI_PORT} is in use by something else ({error}). Change GUI_PORT in config.py."
        if sys.stdout is None:          # started from the shortcut
            taskbar.say(problem, "Curlicue cannot start")
        sys.exit(problem)
    RUNNING_FILE.write_text(json.dumps({"address": harness.centre.address, "cookie": harness.centre.cookie, "token": harness.centre.token}), "utf-8")
    harness.start()
    harness.show_window()
    print("Curlicue is open. Close its window when no job is running, or press Stop here, to end it.")
    try:
        while True:
            time.sleep(1)
            if harness.window.poll() is not None:
                job = harness.engine.current()
                if job is None or job["state"] not in ACTIVE:
                    break
                print("The window is closed but a job is still running. Run main.py again to see it, or press Stop here to end it.")
                while harness.window.poll() is not None:
                    time.sleep(1)
                    job = harness.engine.current()
                    if job is None or job["state"] not in ACTIVE:
                        break
    except KeyboardInterrupt:
        pass
    print("Closing...")
    harness.stop()
    RUNNING_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
