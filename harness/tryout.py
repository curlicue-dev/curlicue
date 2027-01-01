"""Run and Stop for what the Agent made: a page in a locked frame of the window, or a Python program in the sandbox.

A page gets no more than one that a model writes in a chat (see extras.PAGE_POLICY): an origin of its own, no internet, no cookies. The one
thing it can reach is /run/<a secret>/, which hands out the files of its own project and nothing else. What it stores lasts until Stop."""
import mimetypes
import re
import secrets
import threading
from pathlib import Path

import config
from harness import environments, extras, sandbox, survey
from harness.files import CommandError, Refused, Workspace

FIRST = ("index.html", "main.py", "app.py", "game.py", "src/main.py", "public/index.html", "dist/index.html")
MOST_FILES = 3000
STARTS = re.compile(r"^if\s+__name__\s*==", re.M)
LIMITS = config.Limits(memory_mb=4096, seconds=12 * 3600)          # it is the user's own program now: it runs until they stop it


def runnable(root):
    """The files of a project that can be run, the likeliest first."""
    space, pages, programs, others = Workspace(root), [], [], []
    for number, file in enumerate(space.walk()):
        name = space.name(file)
        if number >= MOST_FILES:
            break
        if name.startswith(("tests/", "test_", f"{survey.NOTES_DIR}/")) or "/test_" in name:
            continue
        if file.suffix.lower() in (".html", ".htm"):
            pages.append(name)
        elif file.suffix.lower() in (".py", ".pyw"):
            try:
                starts = STARTS.search(file.read_text("utf-8", "replace")) if file.stat().st_size < 1_000_000 else None
            except OSError:
                continue
            (programs if starts or name in FIRST else others).append(name)
    if not pages and not programs and len(others) == 1:
        programs = others
    rank = lambda n: (FIRST.index(n) if n in FIRST else len(FIRST), n.count("/"), not n.endswith("index.html"), n)
    return sorted(pages + programs, key=rank)[:30]


def chosen(job, wanted=""):
    """(the file to run, all that can be). What the user picked comes first, then what the Agent named."""
    files = runnable(job["folder"]) if Path(job["folder"]).is_dir() else []
    for name in (wanted, job.get("run_file", "")):
        name = str(name or "").strip().strip("`\"'").replace("\\", "/").removeprefix("./")
        if name in files:
            return name, files
    return (files[0] if files else ""), files


class Program:
    """A Python program that runs. The sandbox calls begin once, and look about ten times a second."""
    def __init__(self, tell):
        self.tell, self.write, self.seen, self.stop, self.thread = tell, None, None, threading.Event(), None

    def begin(self, write):
        self.write = write

    def look(self, text):
        if text != self.seen:
            self.seen = text
            self.tell({"output": extras.plain(text)[-20_000:]})


class Tryout:
    visible = True                                               # a program may open windows. The tests switch this off

    def __init__(self, tell, engine, address=lambda: ""):
        self.broadcast, self.engine, self.address = tell, engine, address
        self.lock = threading.RLock()
        self.now = {"state": "off"}
        self.key = self.root = self.program = None

    def _tell(self, **more):
        self.now = {**self.now, **more}
        self.broadcast({"type": "run", **self.now})

    def view(self, job):
        """What the corner shows for this job."""
        file, files = chosen(job) if job else ("", [])
        mine = job and self.now.get("job") == job["id"]
        return {"file": file, "files": files, "now": self.now if mine else {"state": "off"}}

    def start(self, job, wanted="", busy=False):
        with self.lock:
            file, files = chosen(job, wanted)
            if not file:
                raise CommandError("There is nothing to run in this project yet.")
            self.stop()
            if file.lower().endswith((".html", ".htm")):
                self.key, self.root = secrets.token_urlsafe(24), job["folder"]
                self.now = {"job": job["id"], "file": file, "kind": "page", "address": f"/run/{self.key}/{file}"}
                return self._tell(state="on")
            if busy:
                raise CommandError("The Agent is working in this folder. Pause it first, then run the program.")
            if not config.SANDBOX_PYTHON.exists():
                raise CommandError("The sandbox's own Python is not on this computer. docs/SETUP.md says where it goes.")
            run = self.program = Program(lambda more: self.program is run and self._tell(**more))
            self.now = {"job": job["id"], "file": file, "kind": "program", "output": ""}
            self._tell(state="on")
            run.thread = threading.Thread(target=self._work, args=(run, job, file), daemon=True)
            run.thread.start()

    def _work(self, run, job, file):
        folder = str(Path(job["folder"]))
        sid, said = sandbox.sid_text(folder), {}
        try:
            sandbox.share(folder, sid, "edit")
            ran = sandbox.run(environments.python_for(job.get("environment")), ["-X", "utf8", str(Path(folder, file))], folder, folder, limits=LIMITS, stop=run.stop, talk=run, visible=self.visible)
            said = {"output": extras.plain(ran.output)[-20_000:], "good": ran.exit_code == 0, "stopped": "" if run.stop.is_set() else ran.stopped, "seconds": round(ran.seconds, 1)}
        except (OSError, CommandError, Refused) as error:
            said = {"output": str(error), "good": False}
        finally:
            run.write = None
            space = self.engine.space
            if not space or str(space.root) != folder:           # else the Agent still needs it
                try:
                    sandbox.unshare(folder, sid)
                except OSError:
                    pass
            if self.program is run:
                self.program = None
                self._tell(state="done", **said)

    def type_in(self, text):
        write = self.program and self.program.write
        if not write:
            raise CommandError("That program is not running any more.")
        write(str(text).replace("\r", "").replace("\n", " ")[:2000])

    def stop(self):
        """Ends what runs, and waits for it: afterwards the folder is free for the Agent."""
        with self.lock:
            run, self.program, self.key = self.program, None, None
            if run:
                run.stop.set()
                run.thread.join(10)
            if self.now["state"] != "off":
                self.now = {"state": "off"}
                self._tell()

    # ------------------------------------------------------------ the files of a page
    def policy(self, key):
        own = f"http://{self.address()}/run/{key}/"
        return (f"sandbox allow-scripts allow-forms allow-pointer-lock; default-src {own} 'unsafe-inline' 'unsafe-eval' data: blob:; form-action 'none'; "
                f"base-uri {own}; object-src 'none'; frame-ancestors 'self'; webrtc 'block'")

    def file(self, path):
        """(status, kind, bytes, policy) for /run/<key>/<file>."""
        key, _, name = path.removeprefix("/run/").partition("/")
        nothing = (404, "text/plain", b"not found", "default-src 'none'")
        if not self.key or not secrets.compare_digest(key.encode(), self.key.encode()):
            return nothing
        try:
            file = Workspace(self.root).resolve(name)
            file = file / "index.html" if file.is_dir() else file
            data = file.read_bytes()
        except (Refused, CommandError, OSError):
            return nothing
        kind = "text/javascript" if file.suffix in (".js", ".mjs") else mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        if file.suffix.lower() in (".html", ".htm"):
            base = f"/run/{key}/"
            html = re.sub(r"""(<[^>]*?\s(?:src|href)\s*=\s*["'])/(?![/])""", lambda m: m[1] + base, data.decode("utf-8", "replace"))      # "/style.css" means the project, not this app
            data = extras.dressed(html).replace('if (a && !a.getAttribute("href").startsWith("#"))', f'if (a && !a.getAttribute("href").startsWith("#") && !a.href.includes("{base}"))', 1).encode()
        return 200, kind + ("; charset=utf-8" if kind.startswith("text/") else ""), data, self.policy(key)
