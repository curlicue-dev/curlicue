"""The screen, the mouse and the keyboard for the Computer side. harness/desk.cs does it, in a program of its own, which Windows compiles when it starts.

What is allowed is decided in harness/hands.py, before anything arrives here.
"""
import contextlib
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time

import config
from harness.files import CommandError
from harness.models import Stopped
from harness.sandbox import NO_WINDOW, Job

QUIET = 3                                                        # seconds without a move of the mouse, then the user is done with it
START = ("$ProgressPreference='SilentlyContinue'; $ErrorActionPreference='Stop'; Add-Type -TypeDefinition ([IO.File]::ReadAllText('{file}')) -ReferencedAssemblies UIAutomationClient,UIAutomationTypes,WindowsBase,System.Windows.Forms,System.Drawing,System.Web.Extensions,System.Core; [Desk]::Run({owner})")


@contextlib.contextmanager
def compiler_world():
    """The environment for a PowerShell that compiles something, or None for the usual one.
    FOUND: the compiler in Windows cannot write to a folder with И or 李 in its name, and the temporary folder of such a user has it. So it gets one with a plain name, that only this user can open."""
    folder = None
    if not (os.environ.get("TEMP") or tempfile.gettempdir()).isascii():
        with contextlib.suppress(OSError):
            folder = tempfile.mkdtemp(prefix="curlicue-", dir=os.environ.get("ProgramData") or "C:\\ProgramData")
    try:
        yield {**os.environ, "TEMP": folder, "TMP": folder} if folder else None
    finally:
        if folder:
            shutil.rmtree(folder, ignore_errors=True)


class Desk:
    """on_stop is called when the user presses Stop on the screen, on_answer(yes) when they answer a question there. on_wait(True) when the user has the mouse, on_wait(False) when it goes on."""

    def __init__(self, stop, on_stop=lambda: None, on_answer=lambda yes: None, on_wait=lambda waits: None):
        self.stop, self.on_stop, self.on_answer, self.on_wait = stop, on_stop, on_answer, on_wait
        self.job = self.process = None
        self.said, self.lock = queue.Queue(), threading.Lock()

    def _start(self):
        powershell = config.SYSTEM_ROOT / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        file = str(config.PROJECT_DIR / "harness" / "desk.cs").replace("'", "''")
        self.job, self.said = Job(), queue.Queue()
        with compiler_world() as world:
            self._open(powershell, file, world)

    def _open(self, powershell, file, world):
        self.process = self.job.popen([str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", START.format(file=file, owner=os.getpid())],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW, env=world)
        threading.Thread(target=self._hear, args=(self.process, self.said), daemon=True).start()
        if not self._answer(60).get("ready"):
            self.close()
            raise CommandError("Windows does not let Curlicue use the mouse and the keyboard here. On a computer of a company or a school this is often switched off.")

    def _hear(self, process, said):
        for raw in iter(process.stdout.readline, b""):
            try:
                row = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if row.get("stop"):
                self.on_stop()
            elif "yes" in row:
                self.on_answer(row["yes"])
            else:
                said.put(row)
        try:
            why = process.stderr.read(2000).decode("utf-8", "replace").strip()[:300]
        except (OSError, ValueError):                            # it was closed
            why = ""
        process.stdout.close()
        said.put({"problem": f"The part that uses the mouse ended. {why}".strip()})

    def _answer(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                return self.said.get(timeout=0.2)
            except queue.Empty:
                if self.stop.is_set():
                    self.close()                                 # what was going on ends too
                    raise Stopped() from None
        self.close()                                             # a late answer must not be taken for the next one
        return {"problem": "The screen did not answer in time. Try it once more."}

    def _once(self, do, **more):
        with self.lock:
            if not self.process or self.process.poll() is not None:
                self._start()
            try:
                self.process.stdin.write(json.dumps({"do": do, **more}).encode() + b"\n")
                self.process.stdin.flush()
            except OSError:
                return {"problem": "The part that uses the mouse ended. Try it once more."}
            return self._answer(30)

    def ask(self, do, **more):
        """One order. When the user has the mouse, it waits, and then says that the window has to be looked at again."""
        answer = self._once(do, **more)
        if answer.get("problem") == "USER":
            self.wait()
            raise CommandError("The user used the mouse in between, so this was not finished. Look at the window again before you go on.")
        if answer.get("problem"):
            raise CommandError(answer["problem"])
        return answer

    def wait(self):
        """Until the mouse has been still for a while."""
        self.on_wait(True)
        try:
            still, last = time.monotonic(), None
            while time.monotonic() - still < QUIET:
                if self.stop.wait(0.15):
                    raise Stopped()
                now = self._once("mouse")
                if (now.get("x"), now.get("y")) != last:
                    still, last = time.monotonic(), (now.get("x"), now.get("y"))
            self._once("mine")
        finally:
            self.on_wait(False)

    def tell(self, text, ask=False):
        """The line at the top of the screen, once it works there. ask: with Allow and No. It only shows something, so a problem here is no problem."""
        if self.process and not os.environ.get("CURLICUE_NO_WINDOW"):      # FOUND: a test drew the frame over the screen of somebody who was working
            try:
                self._once("pill", text=text, on=True, ask=ask)
            except CommandError:
                pass

    def close(self):
        job, self.job, process, self.process = self.job, None, self.process, None
        if job:
            job.kill()
            job.close()
            process.wait(5)
            for pipe in (process.stdin, process.stderr):         # the one it speaks on is closed by the thread that hears it
                try:
                    pipe.close()
                except OSError:
                    pass
