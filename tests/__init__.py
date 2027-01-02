"""The tests never depend on which models this computer has: they use the made-up ones of the example. And they never see what its user has written."""
import os
import subprocess
import tempfile
from pathlib import Path

os.environ["CURLICUE_NO_WINDOW"] = "1"
os.environ["CURLICUE_MODELS"] = str(Path(__file__).resolve().parent.parent / "profiles" / "example.toml")
if "CURLICUE_DATA" not in os.environ:                           # FOUND: the names of real chats stood in a picture of a test. One folder for all runs, so that the sandbox is set up only once
    _data = Path(tempfile.gettempdir()) / "curlicue-tests" / "harness-data"
    _data.mkdir(parents=True, exist_ok=True)
    os.environ["CURLICUE_DATA"] = str(_data)

# No program that a test starts may show a window, not even for a blink. FOUND: one did, on the screen of somebody who was working
_begin = subprocess.Popen.__init__


def _hidden(self, *args, creationflags=0, **more):
    own = subprocess.CREATE_NEW_CONSOLE | subprocess.DETACHED_PROCESS
    _begin(self, *args, creationflags=creationflags if creationflags & own else creationflags | subprocess.CREATE_NO_WINDOW, **more)


subprocess.Popen.__init__ = _hidden
