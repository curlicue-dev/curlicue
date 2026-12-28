"""The Code side of the Agent section: a model that works on the code in a folder of the user.

The engine is opencode (opencode.ai, MIT licence). Curlicue does not contain it: when the user presses Install, one program comes from its
official releases on GitHub, and it only stays when its sum is right. It has no window here. It runs while there is something to do, listens
on this computer only and behind a password, and gets its model through a small door (Door), so one model at a time stays in memory.

It is a program with the rights of the user, outside of our sandbox. So: every command is asked about, and so is everything outside of the
folder. Before a file is changed we keep the old one, for the Undo button. Settings and plugins that lie in the folder are not read, because
a project from somebody else could run things with them. It fetches no list of models and reports nothing home.
"""
import base64
import difflib
import hashlib
import http.client
import http.server
import json
import os
import queue
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import config
from harness import coder_test, computer, effort, trust
from harness.computer import Computer
from harness.files import CommandError, inside, real
from harness.hands import Hands, _sum, closed, tidy
from harness.models import ModelError, Stopped
from harness.sandbox import NO_WINDOW, Job

VERSION = "2.6.7"                                                # tried out with this app. A newer one comes with a new version of Curlicue
PACKED = {"url": f"https://github.com/anomalyco/opencode/releases/download/v{VERSION}/opencode-windows-x64-baseline.zip", "bytes": 131_273_531,
          "sha256": "3c983d26dba540fd984ba5c49af219ac5dc59067ee45ed3b293e500b6dbd3ea6"}
LEAST_CONTEXT, ROOM_GB, WAIT = 16_384, 0.8, 40                   # what its instructions and a few files need. Free room to install. Seconds to start
# what it has besides these is for other ways of working, and only makes the instructions longer
OFF = ("websearch", "subagent", "skill", "execute", "question", "automation_*", "opencode_*", "todowrite")
TOOLS = {"read", "write", "edit", "glob", "grep", "shell", "webfetch"}      # the model hears of no others
ASK = ("shell", "external_directory", "webfetch", "edit")
TITLES = {"shell": "Run this command", "external_directory": "Use something outside of the folder", "webfetch": "Open this page", "read": "Read this file", "edit": "Change this file"}
SECRETS = ("*.env", "*.env.*", "*.pem", "*.key", "*id_rsa*", "*id_ed25519*")
SETTINGS = {"OPENCODE_DISABLE_MODELS_FETCH": "1", "OPENCODE_DISABLE_FREE_MODELS": "1", "OPENCODE_CONFIG_PROJECT_DISABLE": "1",
            "OPENCODE_DISABLE_PROJECT_CONFIG": "1", "OPENCODE_DISABLE_AUTOUPDATE": "1"}


def _free_port():
    with socket.socket() as one:
        one.bind((config.HOST, 0))
        return one.getsockname()[1]


class Door(http.server.ThreadingHTTPServer):
    """Looks like the server of OpenAI. Only for who knows the key, and only on this computer."""
    daemon_threads = True

    def __init__(self, models, stop, extra):
        super().__init__((config.HOST, 0), _Guest)
        self.models, self.stop, self.extra, self.turn = models, stop, extra, threading.Lock()
        self.key, self.address = secrets.token_urlsafe(32), f"{config.HOST}:{self.server_address[1]}"
        threading.Thread(target=self.serve_forever, args=(0.2,), daemon=True).start()

    def handle_error(self, *_):
        pass                                                     # it went away in the middle

    def close(self):
        self.shutdown()
        self.server_close()


class _Guest(http.server.BaseHTTPRequestHandler):
    server: Door

    def log_message(self, *_):
        pass

    def _send(self, status, words):
        data = json.dumps({"error": {"message": words}}).encode()
        self._begin(status, "application/json", len(data))
        self.wfile.write(data)

    def _begin(self, status, kind, size=None):
        self.begun = True
        self.send_response(status)
        self.send_header("Content-Type", kind)
        if size is not None:
            self.send_header("Content-Length", str(size))
        self.send_header("Connection", "close")
        self.end_headers()

    def do_POST(self):
        door, self.begun, length = self.server, False, int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(max(0, min(length, 60_000_000)))      # read before it is refused: Windows loses the answer otherwise
        said = self.headers.get("Authorization", "").encode()
        if self.headers.get("Host") != door.address or self.headers.get("Origin") is not None or not secrets.compare_digest(said, f"Bearer {door.key}".encode()):
            return self._send(401, "Not allowed.")
        if self.path != "/v1/chat/completions" or length > 60_000_000:
            return self._send(404, "There is nothing here.")
        try:
            wish = json.loads(body)
            wish.update(door.extra)
            if "tools" in wish:
                wish["tools"] = [t for t in wish["tools"] if t["function"]["name"] in TOOLS]
        except (ValueError, TypeError, KeyError):
            return self._send(400, "That was not JSON.")
        try:
            with door.turn:                                      # one after the other
                if door.stop.is_set():
                    raise Stopped()
                connection, answer = door.models._post(self.path, wish, timeout=1800)
                try:
                    self._begin(answer.status, answer.getheader("Content-Type", "application/json"))
                    while piece := answer.read1(65536):
                        if door.stop.is_set():
                            break                                # the connection is cut, and the model stops writing
                        self.wfile.write(piece)
                        self.wfile.flush()
                finally:
                    connection.close()
        except (Stopped, ModelError, OSError, http.client.HTTPException) as error:
            if not self.begun:
                self._send(503, f"Curlicue: {error or 'stopped'}")


class Engine:
    """The program while it runs. It dies with this object, and also when Curlicue crashes."""

    def __init__(self, program, home, place, door, model, rules):
        self.home, self.place, self.port, self.word, self.events = Path(home), Path(place), _free_port(), secrets.token_urlsafe(24), queue.Queue()
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "temp").mkdir(exist_ok=True)
        settings = {"providers": {"curlicue": {"name": "Curlicue", "package": "@opencode/ai/providers/openai-compatible", "settings": {"baseURL": f"http://{door.address}/v1", "apiKey": door.key},
                    "models": {"local": {"name": model.name, "capabilities": {"tools": True, "input": ["text", "image"] if model.mmproj else ["text"], "output": ["text"]}, "limit": {"context": model.context, "output": min(8192, model.context // 4)}}}}},
                    "model": "curlicue/local", "update": "disable", "share": "disabled", "permissions": rules}
        file = self.home / "opencode.json"
        file.write_text(json.dumps(settings), "utf-8")
        keep = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OPENCODE_", "CURLICUE_", "XDG_"))}
        own = {f"XDG_{name}_HOME": str(self.home / name.lower()) for name in ("CONFIG", "DATA", "CACHE", "STATE")}
        self.log, self.job = open(self.home / "start.log", "wb"), Job()
        try:
            self.process = self.job.popen([str(program), "serve", "--hostname", config.HOST, "--port", str(self.port)], cwd=self.place, stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT, creationflags=NO_WINDOW,
                                          env={**keep, **own, **SETTINGS, "OPENCODE_CONFIG": str(file), "OPENCODE_TEST_HOME": str(self.home), "OPENCODE_PASSWORD": self.word, "NO_PROXY": f"{config.HOST},localhost"})
        except OSError:
            self.close()
            raise

    def _open(self, path, data=None, method=None, timeout=60):
        said = base64.b64encode(f"opencode:{self.word}".encode()).decode()
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(f"http://{config.HOST}:{self.port}{path}", None if data is None else json.dumps(data).encode(),
                                                                                 {"Authorization": f"Basic {said}", "Content-Type": "application/json"}, method=method), timeout=timeout)

    def ask(self, path, data=None, method=None):
        try:
            with self._open(path, data, method) as answer:
                text = answer.read()
            return json.loads(text) if text.strip() else {}
        except urllib.error.HTTPError as error:
            raise ModelError(f"opencode refused that ({error.code}). {error.read().decode('utf-8', 'replace')[:300]}") from None
        except (OSError, ValueError, http.client.HTTPException) as error:
            raise ModelError(f"opencode does not answer. {error}") from None

    def ready(self, stop):
        end = time.monotonic() + WAIT
        while True:
            if stop.is_set():
                raise Stopped()
            try:
                with self._open("/api/info", timeout=3):
                    break
            except (OSError, http.client.HTTPException):
                if self.process.poll() is not None or time.monotonic() > end:
                    raise ModelError("opencode did not start. " + self.last_words()) from None
                time.sleep(0.2)
        heard = threading.Event()

        def hear():
            try:
                with self._open("/api/event", timeout=None) as stream:
                    for line in stream:
                        if line.startswith(b"data:"):
                            heard.set()
                            self.events.put(json.loads(line[5:]))
            except (OSError, ValueError, http.client.HTTPException, AttributeError):
                pass
            self.events.put(None)                                # nothing comes any more
        threading.Thread(target=hear, daemon=True).start()
        heard.wait(10)

    def last_words(self):
        try:
            return " ".join((self.home / "start.log").read_text("utf-8", "replace").split())[-300:]
        except OSError:
            return ""

    def close(self):
        self.job.kill()
        self.job.close()
        self.log.close()


class Coder(Computer):
    kind = "coder"
    DOES = "work on code"

    def __init__(self, tell=lambda message: None, agent=None, folder=None, results=None, program=None):
        super().__init__(tell, agent, folder or config.DATA_DIR / "coder", None, results or config.DATA_DIR / "coder-tests.json")
        self.program = Path(program or config.APPS_DIR / "opencode")
        self.installing, self.quit = None, threading.Event()

    def fits(self, key):
        return computer.fits(key, LEAST_CONTEXT)

    def view(self, key=""):
        version = self.installed()
        return {**super().view(key), "installed": version, "newer": bool(version) and version != VERSION, "installing": self.installing, "megabytes": PACKED["bytes"] // 1_000_000, "places": self.places()}

    def places(self):
        """The folders that were worked on, newest first."""
        found = []
        for c in self.chats():
            if c["place"] and c["place"] not in found and Path(c["place"]).is_dir():
                found.append(c["place"])
        return found[:8]

    # ------------------------------------------------------------ the program
    def installed(self):
        try:
            return (self.program / "version.txt").read_text("utf-8").strip() if (self.program / "opencode.exe").exists() else ""
        except OSError:
            return ""

    def install(self):
        with self.lock:
            if self.installing or self.working:
                raise CommandError("One moment, it is still busy.")
            home = next(p for p in (self.program, *self.program.parents) if p.exists())
            if shutil.disk_usage(home).free < ROOM_GB * 2**30:
                raise CommandError(f"There is too little room on the drive. It needs {ROOM_GB} GB for a moment, and keeps 0.3 GB.")
            self.installing, self.problem, self.quit = {"doing": "Downloading", "part": 0}, "", threading.Event()
        threading.Thread(target=self._install, daemon=True).start()
        self._show(changed=True)

    def _step(self, doing, part):
        self.installing = {"doing": doing, "part": round(part, 3)}
        self._show(installing=self.installing)

    def _install(self):
        """Everything happens beside the old one. It is put in place only when it works."""
        try:
            self.program.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.program.parent, prefix="opencode-new-", ignore_cleanup_errors=True) as folder:
                box, size, sum_, told = Path(folder), 0, hashlib.sha256(), 0
                with self._fetch() as answer, open(box / "packed.zip", "wb") as out:
                    while piece := answer.read(2**18):
                        if self.quit.is_set():
                            return
                        out.write(piece)
                        sum_.update(piece)
                        size += len(piece)
                        if size > PACKED["bytes"]:
                            break
                        if time.monotonic() - told > 0.4:
                            told = time.monotonic()
                            self._step("Downloading", size / PACKED["bytes"] * 0.9)
                if sum_.hexdigest() != PACKED["sha256"]:
                    raise CommandError("The download arrived damaged and was thrown away. Try it again.")
                self._step("Unpacking", 0.92)
                new = box / "new"
                new.mkdir()
                with zipfile.ZipFile(box / "packed.zip") as z, z.open("opencode.exe") as a, open(new / "opencode.exe", "wb") as b:
                    shutil.copyfileobj(a, b, 2**20)
                self._step("Trying it out", 0.97)
                (box / "home").mkdir()
                tried = subprocess.run([str(new / "opencode.exe"), "--version"], cwd=new, env={**os.environ, **SETTINGS, **{f"XDG_{n}_HOME": str(box / "home") for n in ("CONFIG", "DATA", "CACHE", "STATE")}}, stdin=subprocess.DEVNULL,
                                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=NO_WINDOW)
                if VERSION not in tried.stdout:
                    raise CommandError("It was downloaded but does not start. " + (tried.stderr or tried.stdout).strip()[-300:])
                (new / "version.txt").write_text(VERSION, "utf-8")
                if self.program.exists():
                    self.program.replace(box / "old")
                try:
                    new.replace(self.program)
                except OSError:
                    if (box / "old").exists():
                        (box / "old").replace(self.program)
                    raise CommandError("The files could not be put in place. Is a virus scanner busy with them? Try it again.") from None
        except (CommandError, OSError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError, http.client.HTTPException) as error:
            self.problem = str(error) if isinstance(error, CommandError) else f"That did not work. {trust.plain(error)}"
        finally:
            self.installing = None
            self._show(changed=True)

    @staticmethod
    def _fetch():
        return urllib.request.urlopen(urllib.request.Request(PACKED["url"], headers={"User-Agent": "curlicue"}), timeout=40)

    def remove(self):
        """The program goes. The chats stay."""
        if self.working or self.installing:
            raise CommandError("One moment, it is still busy.")
        if self.program.exists():
            gone = self.program.with_name(f"opencode-gone-{secrets.token_hex(3)}")
            self.program.replace(gone)                           # all or nothing
            shutil.rmtree(gone, ignore_errors=True)
        self._show(changed=True)

    def halt(self):
        super().halt()
        self.quit.set()

    # ------------------------------------------------------------ asking for something
    def send(self, text, model, think=False, key="", place=""):
        if not self.installed():
            raise CommandError("Install the coding engine first.")
        place = self._read(key)["place"] if key else str(place)
        if not place or not Path(place).is_dir():
            raise CommandError("Choose the folder with your code first." if not place else f"The folder {place} is not there any more.")
        root = real(place)
        if root == root.parent or root in (real(Path.home()), real(config.SYSTEM_ROOT)):
            raise CommandError("That is too much. Choose the folder of one project.")
        if why := closed(root):
            raise CommandError(f"That folder stays closed: {why}.")
        return super().send(text, model, think, key, {"place": str(root)})

    def delete(self, key):
        try:
            session = self._read(key).get("session")
        except CommandError:
            session = None
        super().delete(key)
        if session:                                              # the engine keeps the words too, and forgets them when it runs next
            with self.lock:
                self._gone([*self._gone(), session])
        if not any(self.folder.glob("*.json")) and not self.working:
            shutil.rmtree(self.folder / "engine", ignore_errors=True)

    def _gone(self, new=None):
        file = self.folder / "engine" / "forget.txt"
        if new is not None and file.parent.is_dir():
            file.write_text("\n".join(new), "utf-8")
        return file.read_text("utf-8").split() if file.is_file() else []

    # ------------------------------------------------------------ the work
    def _rules(self, off=()):
        rules = [{"action": a, "resource": "*", "effect": "ask"} for a in ASK] + [{"action": a, "resource": "*", "effect": "deny"} for a in (*OFF, *off)]
        return rules + [{"action": "read", "resource": s, "effect": "deny" if off else "ask"} for s in SECRETS]

    def _extra(self, think, options):
        level = effort.asked(think, options)
        extra = {"chat_template_kwargs": {"enable_thinking": bool(think)}}
        if think:
            extra["thinking_budget_tokens"] = min(level.get("budget") or options.thinks or 2048, options.context // 4)
        return extra

    def _work(self, visit, stop, model, think):
        options, place = self.models.catalogue[model], Path(self.chat["place"])
        self.models.load(model, stop=stop)
        tidy(self.folder / "before")
        hands, door, engine = Hands(self.folder, self.folder / "before", stop, 4000), Door(self.models, stop, self._extra(think, options)), None
        try:
            self._say("Starting the engine")
            engine = Engine(self.program / "opencode.exe", self.folder / "engine", place, door, options, self._rules())
            engine.ready(stop)
            for old in self._gone():
                try:
                    engine.ask(f"/api/session/{old}", method="DELETE")
                except ModelError:
                    pass                                         # it was forgotten already
            self._gone([])
            session = self.chat.get("session")
            if session:
                try:
                    engine.ask(f"/api/session/{session}")
                except ModelError:
                    session = None
            if not session:                                      # with a title it does not spend an answer of the model on one
                session = self.chat["session"] = engine.ask("/api/session", {"title": self.chat["title"] or "Chat", "location": {"directory": str(place)}})["data"]["id"]
                self._save()
            self._follow(engine, session, self.entries[-2]["text"], place, hands, stop)
        finally:
            if engine:
                engine.close()
            door.close()
            hands.close()

    def _follow(self, engine, session, text, place, hands, stop):
        """Sends the wish and turns what the engine reports into steps, until it is done."""
        steps, before, tries = {}, {}, 0
        engine.ask(f"/api/session/{session}/prompt", {"text": text})
        self._say("Thinking" if self.chat.get("think") else "Working")
        while True:
            if stop.is_set():
                raise Stopped()
            try:
                event = engine.events.get(timeout=0.3)
            except queue.Empty:
                if engine.process.poll() is not None:
                    raise ModelError("opencode has ended. " + engine.last_words()) from None
                continue
            if event is None:
                raise ModelError("opencode has ended. " + engine.last_words())
            kind, d = event.get("type", ""), event.get("data") or {}
            if d.get("sessionID") != session:
                continue
            if kind == "session.text.delta":
                with self.lock:
                    self.entries[-1]["text"] += d["delta"]
                self._show(part="text", text=d["delta"])
            elif kind == "session.tool.input.started":
                steps[d["id"]] = {"tool": d["name"], "what": f"Prepares: {d['name']}", "state": "now"}
                self._say({"write": "Writing a file", "edit": "Writing a change", "shell": "Writing a command"}.get(d["name"], "Working"))
            elif kind == "session.tool.called":
                step = steps.setdefault(d["id"], {"tool": "?", "state": "now"})
                step["what"] = _words(step["tool"], d["input"], place)
                self._next(self.entries[-1]["text"])
                with self.lock:
                    self.entries[-1]["steps"].append(step)
                if step["tool"] in ("write", "edit") and isinstance(d["input"].get("path"), str):
                    file = place / d["input"]["path"]
                    before[d["id"]] = (file, _bytes(file), file.exists())
                self._say(step["what"])
                self._show(changed=True)
            elif kind == "permission.asked":
                self._permit(engine, session, d, steps, before, place, stop)
            elif kind in ("session.tool.success", "session.tool.failed") and d["id"] in steps:
                step = steps[d["id"]]
                said = "\n".join(c["text"] for c in d.get("content") or () if c.get("type") == "text") or (d.get("error") or {}).get("message", "")
                if step["state"] != "no":
                    step["state"] = "ok" if kind.endswith("success") else "bad"
                    step["came"] = said[:3000]
                file, old, was = before.pop(d["id"], (None, None, False))
                if file and step["state"] == "ok" and file.is_file() and (old is not None or not was):
                    now = _bytes(file)
                    if now != old:
                        step["undo"] = hands._keep({"kind": "write", "path": str(file), "sum": _sum(file)}, old)
                        step["diff"] = _diff(old, now, file.name)
                        step.pop("came", None)
                self._save()
                self._show(changed=True)
                self._say("Thinking" if self.chat.get("think") else "Working")
            elif kind == "session.compaction.started":
                self._say("Sums up what came before, to make room")
            elif kind == "session.retry.scheduled":
                tries += 1
                if tries > 2:
                    raise ModelError(f"The model gave no answer. {(d.get('error') or {}).get('message', '')[:300]}")
            elif kind == "session.execution.failed":
                raise ModelError(f"That did not work. {(d.get('error') or {}).get('message', '')[:400]}")
            elif kind == "session.execution.interrupted":
                raise Stopped()
            elif kind == "session.execution.succeeded":
                with self.lock:
                    done = self.entries[-1]
                    done["text"] = done["text"].strip()
                    if not done["text"] and not done["steps"]:
                        raise ModelError("The model gave no answer. Say it in other words, or try another model.")
                return

    def _permit(self, engine, session, d, steps, before, place, stop):
        """What the engine wants to do. Changes inside of the folder are let through, because they can be undone. Everything else is asked."""
        source, action = (d.get("source") or {}).get("id"), d["action"]
        step, what = steps.get(source) or {"state": "now"}, "\n".join(map(str, d.get("resources") or ()))
        file = before.get(source, (None,))[0]
        if action == "edit" and file and inside(real(file), real(place)) and not closed(real(file), True):
            reply = {"yes": True, "note": ""}
        elif action == "edit":
            reply = {"yes": False, "note": "Only files in the folder of this project may be changed, and none that may hold passwords."}
            step["state"] = "no"
        else:
            rule = f"{action} {what}"
            if rule in self.allowed.get(self.now, ()):
                reply = {"yes": True, "note": ""}
            else:
                reply = self._ask({"title": TITLES.get(action, f"Use {action}"), "detail": what[:4000], "kind": "text", "rule": rule}, step, stop)
            if not reply["yes"]:
                step["state"] = "no"
        engine.ask(f"/api/session/{session}/permission/{d['id']}/reply", {"decision": "once" if reply["yes"] else "reject", **({} if reply["yes"] else {"message": reply["note"] or "The user did not allow this. Do not try it in another way."})})
        if not stop.is_set() and step.get("what"):
            self._say(step["what"])

    # ------------------------------------------------------------ which model suits it
    VERSION_OF_TEST, JOBS = coder_test.VERSION, coder_test.JOBS

    def _try(self, key, stop, told):
        if not self.installed():
            raise CommandError("Install the coding engine first.")
        options = self.models.catalogue[key]
        door = Door(self.models, stop, self._extra(options.always_thinks, options))

        def solve(folder, text):
            """One job in a folder of its own. Nobody is asked: it cannot run commands, and nothing outside of the folder is reached."""
            with tempfile.TemporaryDirectory(prefix="curlicue-code-", ignore_cleanup_errors=True) as home:
                engine = Engine(self.program / "opencode.exe", home, folder, door, options, self._rules(("shell", "external_directory", "webfetch")))
                try:
                    engine.ready(stop)
                    session = engine.ask("/api/session", {"title": "Test", "location": {"directory": str(folder)}})["data"]["id"]
                    return _alone(engine, session, text, Path(folder), stop)
                finally:
                    engine.close()
        try:
            return coder_test.test(solve, stop, told)
        finally:
            door.close()


def _alone(engine, session, text, place, stop, seconds=480):
    """Lets the engine work without a user. Gives (tools used, how it ended)."""
    engine.ask(f"/api/session/{session}/prompt", {"text": text})
    end, used, files, tries = time.monotonic() + seconds, 0, {}, 0
    while time.monotonic() < end:
        if stop.is_set():
            raise Stopped()
        try:
            event = engine.events.get(timeout=0.3)
        except queue.Empty:
            continue
        if event is None:
            raise ModelError("opencode has ended. " + engine.last_words())
        kind, d = event.get("type", ""), event.get("data") or {}
        if d.get("sessionID") != session:
            continue
        if kind == "session.tool.called":
            used += 1
            files[d["id"]] = d["input"].get("path")
            if used > 60:
                return used, "It went round in circles"
        elif kind == "permission.asked":
            path = files.get((d.get("source") or {}).get("id"))
            fine = d["action"] == "edit" and isinstance(path, str) and inside(real(place / path), real(place))
            engine.ask(f"/api/session/{session}/permission/{d['id']}/reply", {"decision": "once" if fine else "reject"})
        elif kind == "session.retry.scheduled" and (tries := tries + 1) > 2 or kind == "session.execution.failed":
            return used, f"Broke off: {(d.get('error') or {}).get('message', '')[:200]}"
        elif kind == "session.execution.succeeded":
            return used, ""
    return used, "It took too long"


def _bytes(file):
    try:
        return file.read_bytes() if file.is_file() and file.stat().st_size < 20_000_000 else None
    except OSError:
        return None


def _diff(old, new, name):
    a, b = ((x or b"").decode("utf-8", "replace").splitlines() for x in (old, new))
    return "\n".join(list(difflib.unified_diff(a, b, name, name, lineterm=""))[:400])[:20_000]


def _words(tool, d, place):
    """What a tool does, in a few words."""
    def short(path):
        try:
            return str(real(Path(place) / str(path)).relative_to(real(place)))
        except (ValueError, OSError):
            return str(path)
    if tool in ("write", "edit", "read"):
        return f"{ {'write': 'Write', 'edit': 'Change', 'read': 'Read'}[tool] } {short(d.get('path', ''))}"
    if tool in ("glob", "grep"):
        return f"{'Look for files' if tool == 'glob' else 'Search the code for'} {d.get('pattern', '')}"[:200]
    if tool == "shell":
        return f"Run: {' '.join(str(d.get('command', '')).split())[:200]}"
    return f"Open {d.get('url', '')}"[:200] if tool == "webfetch" else tool.replace("_", " ")
