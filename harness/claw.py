"""OpenClaw (openclaw.ai, MIT licence, by the OpenClaw Foundation), run with the models of this computer.

Curlicue does not contain it. When the user presses Install, the official package comes from npm and Node.js from nodejs.org, both into a
folder of their own: nothing is added to Windows. OpenClaw talks to the models through a small door here (Door), which looks like the server
of OpenAI. So one model at a time stays in memory, and OpenClaw takes turns with Chat, Image and the agent.

It is a program with the rights of the user, outside of our sandbox. So it starts with its own strict settings: only this computer can reach
it, files only in its folder, every new command is asked about, and it reports nothing home.
"""
import functools
import hashlib
import http.client
import http.server
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import config
from harness import claw_test, gguf
from harness.files import CommandError
from harness.models import ModelError, Stopped
from harness.room import Room
from harness.sandbox import NO_WINDOW, Job

VERSION = "2026.12.22"                                           # tried out with this app. A newer one comes with a new version of Curlicue
NODE = {"name": "node-v26.15.1-win-x64", "sha256": "d2547f11d5f9b9d227c73ae32ce7c47ea9acfdf1fe77421268909c5e0c37de1e", "bytes": 41382715}
LEAST_CONTEXT = 16_384                                           # what its instructions and tools need, by its own documentation
ROOM_GB = 2.5                                                    # it takes 0.7 GB, and more for a moment while it is installed
PRIVATE = {"DO_NOT_TRACK": "1", "OPENCLAW_NO_AUTO_UPDATE": "1", "CLAWHUB_DISABLE_TELEMETRY": "1"}


@functools.lru_cache(100)
def _uses_tools(path, _changed):
    return gguf.facts(path)["tools"]


def fits(key):
    """Why this model cannot work with it, or ""."""
    model = config.MODELS[key]
    if not model.path.exists():
        return "Not on this computer"
    if model.context < LEAST_CONTEXT:
        return f"Remembers {model.context:,} tokens, and OpenClaw needs {LEAST_CONTEXT:,}. Tune it under Models"
    try:
        return "" if _uses_tools(model.path, model.path.stat().st_mtime) else "Cannot use tools"
    except (OSError, ValueError, CommandError):
        return "Its file cannot be read"


class Claw(Room):
    kind = "claw"

    def __init__(self, tell=lambda message: None, agent=None, folder=None, data=None, files=None):
        super().__init__(tell, agent, config.MODELS)
        self.program, self.data, self.files = Path(folder or config.APPS_DIR / "openclaw"), Path(data or config.DATA_DIR / "openclaw"), Path(files or config.AI_DIR / "openclaw")
        self.state, self.problem, self.told = "off", "", ""      # off, installing, starting, running
        self.job = self.process = self.door = None
        self.port, self.model, self.think, self.turn = 0, "", False, threading.Lock()
        self.window = None                                       # its own window, with a browser profile of its own
        self.testing = None
        self.halt, self.busy = threading.Event(), None           # halt: stop installing. busy: what installs or starts now

    def _from_model(self, kind, data):
        if kind == "model" and data["state"] == "loading":
            self._show(note="Loading the model")

    # ------------------------------------------------------------ for the window
    def installed(self):
        try:
            return json.loads((self.program / "app" / "node_modules" / "openclaw" / "package.json").read_text("utf-8"))["version"] if (self.program / "node" / "node.exe").exists() else ""
        except (OSError, ValueError, KeyError):
            return ""

    def view(self):
        if self.state == "running" and self.process.poll() is not None:
            self._down("OpenClaw has ended. " + self._last_words())
        version, tests = self.installed(), self.tests()
        return {"state": self.state, "problem": self.problem, "told": self.told, "version": version, "newer": bool(version) and version != VERSION, "offered": VERSION, "model": self.model, "think": self.think, "working": self.working, "files": str(self.files),
                "testing": self.testing, "models": [{"key": k, "name": m.name, "no": fits(k), "sees": m.mmproj is not None, "context": m.context, "test": tests.get(k)} for k, m in config.MODELS.items() if m.chat_about]}

    def _tell(self, **changes):
        for name, value in changes.items():
            setattr(self, name, value)
        self._show(state=self.state, told=self.told, problem=self.problem)

    def _in_background(self, work, *details):
        if self.busy and self.busy.is_alive():
            raise CommandError("One moment, it is still busy.")

        def run():
            try:
                work(*details)
            except (CommandError, OSError, ValueError, subprocess.SubprocessError) as error:
                self._down(str(error) or "That did not work.")
        self.busy = threading.Thread(target=run, daemon=True)
        self.busy.start()

    # ------------------------------------------------------------ installing
    def install(self):
        if self.state != "off":
            raise CommandError("Stop OpenClaw first.")
        home = next(p for p in (self.program, *self.program.parents) if p.exists())
        if shutil.disk_usage(home).free < ROOM_GB * 2**30:
            raise CommandError(f"There is too little room on the drive. It needs {ROOM_GB} GB for a moment, and keeps less than 1 GB.")
        self.halt = threading.Event()
        self._in_background(self._install)
        self._tell(state="installing", problem="", told="Getting ready")

    def _stopped(self):
        if self.halt.is_set():
            raise CommandError("Stopped.")

    @staticmethod
    def _open(address):
        return urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "curlicue"}), timeout=40)

    def _node(self, box):
        """Node.js, which OpenClaw is written for. Only if its sum is right."""
        data = bytearray()
        with self._open(f"https://nodejs.org/dist/{NODE['name'].split('-')[1]}/{NODE['name']}.zip") as answer:
            while piece := answer.read(2**20):
                self._stopped()
                data += piece
                if len(data) > NODE["bytes"]:
                    break
                self._tell(told=f"Downloading Node.js, {100 * len(data) // NODE['bytes']}%")
        if hashlib.sha256(data).hexdigest() != NODE["sha256"]:
            raise CommandError("Node.js arrived damaged and was thrown away. Try it again.")
        packed = box / "node.zip"
        packed.write_bytes(data)
        self._tell(told="Unpacking Node.js")
        with zipfile.ZipFile(packed) as z:
            z.extractall(box)                                    # leaves out ".." and drive letters by itself
        packed.unlink()
        return box / NODE["name"]

    def _install(self):
        """Builds everything beside the old one, and puts it in place only when it works."""
        self.program.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.program.parent, prefix="openclaw-new-", ignore_cleanup_errors=True) as folder:
            box = Path(folder)
            node = self._node(box)
            app = box / "app"
            app.mkdir()
            (app / "package.json").write_text('{"private": true}', "utf-8")
            began = time.monotonic()
            with open(box / "npm.log", "wb") as log:
                job = Job()                                      # its programs of installation (scripts) are not run: OpenClaw works without them
                try:
                    process = job.popen([str(node / "node.exe"), str(node / "node_modules" / "npm" / "bin" / "npm-cli.js"), "install", f"openclaw@{VERSION}", "--omit=dev", "--ignore-scripts", "--no-audit", "--no-fund", "--no-update-notifier"],
                                        cwd=app, env=self._env(node, npm_config_cache=str(box / "cache")), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
                    while process.poll() is None:
                        self._stopped()
                        if time.monotonic() - began > 1800:
                            raise CommandError("It took more than half an hour, so it was stopped. Is the connection very slow?")
                        self._tell(told=f"Installing OpenClaw, {int(time.monotonic() - began)} s. This takes 2 to 5 minutes")
                        time.sleep(1)
                finally:
                    job.kill()
                    job.close()
            if process.returncode:
                said = [line for line in (box / "npm.log").read_text("utf-8", "replace").splitlines() if "error" in line.lower()]
                raise CommandError("OpenClaw could not be installed. " + " ".join(said[-3:])[:300])
            self._tell(told="Trying it out")
            tried = subprocess.run([str(node / "node.exe"), str(app / "node_modules" / "openclaw" / "openclaw.mjs"), "--version"], cwd=app, env=self._env(node), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, creationflags=NO_WINDOW)
            if VERSION not in tried.stdout:
                raise CommandError("OpenClaw was installed but does not start. " + tried.stderr.strip()[-300:])
            old = box / "old"
            if self.program.exists():
                self.program.replace(old)
            try:
                self.program.mkdir()
                node.replace(self.program / "node")
                app.replace(self.program / "app")
            except OSError:
                shutil.rmtree(self.program, ignore_errors=True)
                if old.exists():
                    old.replace(self.program)
                raise CommandError("The files could not be put in place. Is a virus scanner busy with them? Try it again.") from None
        self._tell(state="off", told="", problem="")

    def remove(self):
        """The program goes. What OpenClaw knows and the files it made stay."""
        if self.state != "off":
            raise CommandError("Stop OpenClaw first.")
        if self.program.exists():
            gone = self.program.with_name(f"openclaw-gone-{secrets.token_hex(3)}")
            self.program.replace(gone)                           # all or nothing
            shutil.rmtree(gone, ignore_errors=True)
        self._tell()

    # ------------------------------------------------------------ running
    def _env(self, node=None, **more):
        keep = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OPENCLAW_", "NODE_", "NPM_CONFIG_"))}
        return {**keep, **PRIVATE, "PATH": f"{node or self.program / 'node'};{os.environ.get('PATH', '')}", "OPENCLAW_STATE_DIR": str(self.data), "OPENCLAW_CONFIG_PATH": str(self.data / "openclaw.json"), **more}

    def _command(self, *words):
        return [str(self.program / "node" / "node.exe"), str(self.program / "app" / "node_modules" / "openclaw" / "openclaw.mjs"), *words]

    def _write_settings(self):
        """Its settings. What the user changed in OpenClaw stays, except for the model and the way to reach it."""
        file = self.data / "openclaw.json"
        self.data.mkdir(parents=True, exist_ok=True)
        self.files.mkdir(parents=True, exist_ok=True)
        fresh = not file.exists()
        try:
            now = {} if fresh else json.loads(file.read_text("utf-8"))
        except ValueError:
            raise CommandError(f"OpenClaw's settings in {file} could not be read. Mend or delete that file.") from None
        model = config.MODELS[self.model]

        def put(value, *path):
            at = now
            for name in path[:-1]:
                at = at.setdefault(name, {})
            at[path[-1]] = value
        if fresh:
            put({"enabled": False}, "tools", "elevated")
            put({"mode": "ask", "strictInlineEval": True}, "tools", "exec")
            put({"workspaceOnly": True}, "tools", "fs")
            put(str(self.files), "agents", "defaults", "workspace")
            put(True, "agents", "defaults", "experimental", "localModelLean")
            put(False, "gateway", "controlUi", "automaticallyFetchFavicons")
        put(False, "update", "checkOnStart")
        put("local", "gateway", "mode")
        put("loopback", "gateway", "bind")
        put(self.port, "gateway", "port")
        if not now["gateway"].get("auth", {}).get("token"):
            put({"mode": "token", "token": secrets.token_urlsafe(32)}, "gateway", "auth")
        put({"baseUrl": f"http://{self.door.address}/v1", "apiKey": self.door.key, "api": "openai-completions", "timeoutSeconds": 1800,
             "models": [{"id": self.model, "name": model.name, "reasoning": False, "input": ["text", "image"] if model.mmproj else ["text"], "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0},
                         "contextWindow": model.context, "maxTokens": min(8192, model.context // 4)}]}, "models", "providers", "curlicue")
        put("merge", "models", "mode")
        was = now.get("agents", {}).get("defaults", {}).get("model")
        put({**(was if isinstance(was, dict) else {}), "primary": f"curlicue/{self.model}"}, "agents", "defaults", "model")
        put(1800, "agents", "defaults", "timeoutSeconds")
        half = file.with_suffix(".saving")
        half.write_text(json.dumps(now, indent=2, ensure_ascii=False), "utf-8")
        half.replace(file)

    def start(self, model, think=False):
        if self.state != "off":
            raise CommandError("OpenClaw is running already.")
        if not self.installed():
            raise CommandError("Install OpenClaw first.")
        if model not in config.MODELS or fits(model):
            raise CommandError("OpenClaw cannot work with that model.")
        self.model, self.think = model, bool(think)
        self._in_background(self._start)
        self._tell(state="starting", problem="", told="Starting OpenClaw")

    def _start(self):
        self.stop = threading.Event()
        self.halt = threading.Event()
        self.door = Door(self)
        self.port = _free_port()
        self._write_settings()
        log = self.data / "curlicue-start.log"
        self.job = Job()
        with open(log, "wb") as out:
            self.process = self.job.popen(self._command("gateway", "run", "--port", str(self.port)), cwd=self.files, env=self._env(), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        end = time.monotonic() + 180
        while not self._answers():
            if self.halt.is_set():
                return self._down("")
            if self.process.poll() is not None or time.monotonic() > end:
                return self._down("OpenClaw did not start. " + self._last_words())
            time.sleep(0.5)
        self._tell(state="running", told="")

    def _answers(self):
        try:
            connection = http.client.HTTPConnection(config.HOST, self.port, timeout=3)
            connection.request("GET", "/")
            ok = connection.getresponse().status < 500
            connection.close()
            return ok
        except (OSError, http.client.HTTPException):
            return False

    def _last_words(self):
        try:
            text = re.sub(r"\x1b\[[0-9;]*m", "", (self.data / "curlicue-start.log").read_text("utf-8", "replace"))
            lines = [line.strip() for line in text.splitlines() if line.strip() and "startup phase" not in line]
            return " ".join(line[:200] for line in lines[-3:])
        except OSError:
            return ""

    def page(self):
        """The address of its window. It works once, and pairs the window with OpenClaw."""
        if self.state != "running":
            raise CommandError("Start OpenClaw first.")
        done = subprocess.run(self._command("dashboard", "--json", "--browser-only"), cwd=self.files, env=self._env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, creationflags=NO_WINDOW)
        try:
            address = json.loads(done.stdout[done.stdout.index("{"):])["browserUrl"]
        except (ValueError, KeyError):
            raise CommandError("OpenClaw did not say where its window is. " + (done.stderr or done.stdout).strip()[-300:]) from None
        parts = urlsplit(address)
        if parts.scheme != "http" or parts.hostname not in ("127.0.0.1", "localhost") or parts.port != self.port:
            raise CommandError("OpenClaw named an address that is not on this computer, so it was not opened.")
        return address

    def show(self):
        """Opens its window, apart from ours: it refuses to be shown inside another page, and that is right."""
        address = self.page()
        self.window = subprocess.Popen([str(config.EDGE), f"--app={address}", f"--user-data-dir={self.data / 'window'}", "--window-size=1280,860", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-background-mode", "--disable-background-networking"])

    def _down(self, problem=""):
        self.halt.set()
        self.stop.set()
        if self.job:
            self.job.kill()
            self.job.close()
        if self.door:
            self.door.shutdown()
            self.door.server_close()
        self.job = self.door = None
        if self.window and self.window.poll() is None:           # without OpenClaw it shows nothing
            subprocess.run(["taskkill", "/PID", str(self.window.pid)], capture_output=True, creationflags=NO_WINDOW)
        self.window = None
        self._tell(state="off", problem=problem, told="")

    def shut(self):
        """Stops it, whatever it does now. Its model leaves the memory."""
        self.halt.set()
        if self.state == "running":
            self._down()
        elif self.busy:
            self.stop.set()                                      # a test of the models
            self.busy.join(10)
        self.models.unload()

    # ------------------------------------------------------------ which model suits it
    def tests(self):
        """What each model scored, by key."""
        try:
            found = json.loads((self.data.parent / "claw-tests.json").read_text("utf-8"))
            return {k: t for k, t in found.items() if t.get("version") == claw_test.VERSION}      # older tests were easier
        except (OSError, ValueError, AttributeError):
            return {}

    def test(self, keys):
        """Tries models with small jobs like those of OpenClaw, one after the other."""
        keys = [k for k in dict.fromkeys(keys) if k in config.MODELS and not fits(k)]
        if not keys:
            raise CommandError("There is no model to test.")
        if self.state != "off":
            raise CommandError("Stop OpenClaw first.")
        with self.lock:
            self.check_free()
            if self.busy and self.busy.is_alive():
                raise CommandError("One moment, it is still busy.")
            self.halt, self.stop, self.working = threading.Event(), threading.Event(), True
            self.testing, self.problem = {"key": keys[0], "name": config.MODELS[keys[0]].name, "doing": "Loading the model", "part": 0}, ""
            self._in_background(self._test, keys)
        self._show(state=self.state)

    def _test(self, keys):
        problems = []
        try:
            for room in self.others:
                room.models.unload()                             # only one model fits
            if self.agent:
                self.agent.models.unload()
            for n, key in enumerate(keys):
                name = config.MODELS[key].name

                def told(done, doing):
                    self.testing = {"key": key, "name": name, "doing": doing, "part": round((n + (done + 1) / (len(claw_test.JOBS) + 2)) / len(keys), 3)}
                    self._show(testing=self.testing)
                try:
                    told(-1, "Loading the model")
                    self.models.load(key, stop=self.stop)
                    told(0, "Reading its instructions")
                    result = claw_test.test(self.models, self.stop, tell=told)
                except ModelError as error:                      # the next one may work
                    problems.append(f"{name}: {error}")
                    continue
                file = self.data.parent / "claw-tests.json"
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(json.dumps({**self.tests(), key: result}, indent=1), "utf-8")
        except Stopped:
            pass
        finally:
            self.models.unload()
            self.how = "stopped" if self.stop.is_set() else "failed" if len(problems) == len(keys) else "ready"
            self.working, self.testing, self.problem = False, None, " ".join(problems)
            self._show(state=self.state)

    # ------------------------------------------------------------ answering
    def answer(self, path, body, send):
        """Lets the model answer one question of OpenClaw. send(status, kind) begins the answer and gives back what writes it."""
        with self.turn:                                          # one after the other
            end = time.monotonic() + 600
            while True:                                          # Chat or a job may have the model just now
                with self.lock:
                    try:
                        if self.halt.is_set():
                            raise Stopped()
                        self.check_free()
                        self.working, self.stop = True, threading.Event()
                        break
                    except CommandError:
                        if time.monotonic() > end:
                            raise
                time.sleep(0.5)
            try:
                self._show(working=True)
                for room in self.others:
                    room.models.unload()                         # only one model fits
                if self.agent:
                    self.agent.models.unload()
                self.models.load(self.model, self.stop)
                self._show(note="")
                connection, response = self.models._post(path, body, timeout=1800)
                try:
                    write = send(response.status, response.getheader("Content-Type", "application/json"))
                    while piece := response.read1(65536):
                        if self.stop.is_set():
                            break                                # the connection is cut, and the model stops writing
                        write(piece)
                finally:
                    connection.close()
            finally:
                self.working = False
                self._show(working=False, note="")


def _free_port():
    with socket.socket() as one:
        one.bind((config.HOST, 0))
        return one.getsockname()[1]


class Door(http.server.ThreadingHTTPServer):
    """Looks like the server of OpenAI. Only for who knows the key, and only on this computer."""
    daemon_threads = True

    def __init__(self, claw):
        super().__init__((config.HOST, 0), _Guest)
        self.claw, self.key, self.address = claw, secrets.token_urlsafe(32), f"{config.HOST}:{self.server_address[1]}"
        threading.Thread(target=self.serve_forever, args=(0.2,), daemon=True).start()

    def handle_error(self, *_):
        pass                                                     # it went away in the middle


class _Guest(http.server.BaseHTTPRequestHandler):
    server: Door

    def log_message(self, *_):
        pass

    def _skip(self):
        """What was sent is read before it is refused: Windows cuts a connection that closes with something unread, and then the answer is lost."""
        try:
            self.connection.settimeout(2)
            self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2**20)))
        except (OSError, ValueError):
            pass

    def _known(self):
        said = self.headers.get("Authorization", "")
        if self.headers.get("Host") == self.server.address and self.headers.get("Origin") is None and secrets.compare_digest(said.encode(), f"Bearer {self.server.key}".encode()):
            return True
        self._skip()
        self._send(401, {"error": {"message": "Not allowed."}})
        return False

    def _send(self, status, body):
        data = json.dumps(body).encode()
        self._begin(status, "application/json", len(data))(data)

    def _begin(self, status, kind, size=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        if size is not None:
            self.send_header("Content-Length", str(size))
        self.send_header("Connection", "close")
        self.end_headers()
        self.begun = True

        def write(data):
            self.wfile.write(data)
            self.wfile.flush()
        return write

    def do_GET(self):
        if self._known():
            claw = self.server.claw
            self._send(200, {"object": "list", "data": [{"id": claw.model, "object": "model", "owned_by": "curlicue"}]}) if self.path == "/v1/models" else self._send(404, {"error": {"message": "There is nothing here."}})

    def do_POST(self):
        self.begun = False
        length = int(self.headers.get("Content-Length") or 0)
        if not self._known():
            return
        if self.path != "/v1/chat/completions" or not 0 < length <= 60_000_000:
            self._skip()
            return self._send(404, {"error": {"message": "There is nothing here."}})
        try:
            body = json.loads(self.rfile.read(length))
            body["chat_template_kwargs"] = {**(body.get("chat_template_kwargs") or {}), "enable_thinking": self.server.claw.think}
        except (ValueError, TypeError):
            return self._send(400, {"error": {"message": "That was not JSON."}})
        try:
            self.server.claw.answer(self.path, body, self._begin)
        except Stopped:
            if not self.begun:
                self._send(503, {"error": {"message": "Stopped in Curlicue."}})
        except (CommandError, ModelError) as error:
            if not self.begun:
                self._send(503, {"error": {"message": f"Curlicue: {error}"}})
        except (OSError, http.client.HTTPException):
            if not self.begun:
                self._send(502, {"error": {"message": "Curlicue: the model broke off."}})
