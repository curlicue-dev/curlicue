"""The tests never depend on which models this computer has: they use the made-up ones of the example."""
import os
import subprocess
from pathlib import Path

os.environ["CURLICUE_NO_WINDOW"] = "1"
os.environ["CURLICUE_MODELS"] = str(Path(__file__).resolve().parent.parent / "profiles" / "example.toml")

# No program that a test starts may show a window, not even for a blink. FOUND: one did, on the screen of somebody who was working
_begin = subprocess.Popen.__init__


def _hidden(self, *args, creationflags=0, **more):
    own = subprocess.CREATE_NEW_CONSOLE | subprocess.DETACHED_PROCESS
    _begin(self, *args, creationflags=creationflags if creationflags & own else creationflags | subprocess.CREATE_NO_WINDOW, **more)


subprocess.Popen.__init__ = _hidden
