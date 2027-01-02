"""Strata, a second engine for models with experts that are too big for the graphics card (github.com/Niko1221/Strata). Optional: whoever wants it installs it, and links a model with it.
Its server talks like llama-server, with these differences: a launcher starts it and ends, it knows no grammars of ours, and it cannot count tokens for us.
It runs under a name of its own, so a Strata that somebody uses beside Curlicue is left alone."""
import functools
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import config
from harness import gguf

KEY = "CURLICUE_STRATA_KEY"
NO_WINDOW, LOADING = 0x08000000, 6                               # the launcher ends with 6 when the model is not ready yet
# It fetches the engine for a model when there is none yet, and never a newer one by itself. And the two switches that are faster but answer differently stay off
CALM = {"STRATA_NO_AUTO_UPDATE": "1", "STRATA_UPDATE_CHECK": "0", "STRATA_ROUTE_TAIL_SKIP": "0"}
LOUD = ("STRATA_ROUTE_PRIOR", "STRATA_ROUTE_RESIDENT", "STRATA_ROUTE_RESIDENT_MTP", "STRATA_BIND", "STRATA_API_KEY")
HOME = config.APPS_DIR / "strata"                                # the one that Curlicue installs (strata_store.py), with its engines
ODD = re.compile(r'["&|<>^%!\r\n]')                              # strata.cmd is read by cmd, which takes these for orders
EFFORTS = ("low", "medium", "high")


@functools.lru_cache(400)
def _runs(path, *_):
    try:
        return gguf.facts(path)["kind"] in _known()["kinds"]
    except (OSError, ValueError):
        return False


@functools.cache
def _known():
    return json.loads((config.PROJECT_DIR / "profiles" / "starters.json").read_text("utf-8"))["strata"]


def runs(path):
    """Is this file of a kind that Strata has an engine for? Any other one would only end in an error."""
    try:
        return _runs(str(path), *Path(path).stat()[6:9:2])
    except OSError:
        return False


def may_run(name):
    """The same for a file that is not here yet, by its name."""
    return bool(re.search(_known()["files"], name, re.I))


def ours():
    """The command of the copy that Curlicue installed, or None."""
    place = HOME / "terminal" / "bin" / "strata.cmd"
    return place if place.is_file() else None


def longer(path):
    """Windows takes paths of more than 260 letters only when they are written like this."""
    return "\\\\?\\" + str(Path(path).absolute())


def program():
    """Where its command is, or None when it is not installed. One that somebody installed by hand comes first: it is the one they look after."""
    own = Path(os.environ.get("STRATA_DATA_DIR") or Path(os.environ.get("LOCALAPPDATA", "")) / "Strata") / "terminal" / "current" / "bin" / "strata.cmd"
    found = own if own.is_file() else shutil.which("strata.cmd") or shutil.which("strata.exe")
    return Path(found) if found else ours()


def quiet_world(home=None):
    """What it is started with. home: the folder of our own copy, which keeps its engines there too."""
    world = {**{k: v for k, v in os.environ.items() if k.upper() not in LOUD}, **CALM}
    return {**world, "STRATA_COMPONENTS_DIR": str(home / "components")} if home else world


def surroundings(model, key):
    return {**quiet_world(HOME if model.program and Path(model.program).is_relative_to(HOME) else None), **model.environment, KEY: key}


def name(model):
    """What its launch is saved under. FOUND: with one name for all, Strata opened only the first of two sizes of a model and refused the other for good."""
    try:
        size = model.path.stat().st_size
    except OSError:
        size = 0
    return "Curlicue-" + hashlib.sha256(f"{model.path}|{size}".lower().encode()).hexdigest()[:10]


def command(model):
    """The key is not on it: only the name of the place where it is."""
    made = [str(model.program), "launch", "--model-path", str(model.path), "--context", str(model.context), "--access", "local", "--port", str(config.MODEL_PORT),
            "--api-key-env", KEY, "--save-preset", name(model), *model.flags, "--yes", "--no-tui"]
    if any(ODD.search(part) for part in made):
        raise ValueError("The name of a folder or file has a sign that Strata cannot be given: one of \" & | < > ^ % !")
    return made


def health():
    """What its server says of itself, or None while there is none."""
    connection = http.client.HTTPConnection(config.HOST, config.MODEL_PORT, timeout=2)
    try:
        connection.request("GET", "/health")
        answer = connection.getresponse()
        said = answer.read(20000)
        if answer.status != 200:
            return None
        said = json.loads(said)
        return said if isinstance(said, dict) else {}
    except ValueError:
        return {}
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()


class Served:
    """The launcher and the server it leaves behind, with the face of one subprocess.Popen."""
    def __init__(self, launcher, job, model, surroundings):
        self.launcher, self.job, self.model, self.env, self.stdout, self.pid = launcher, job, model, surroundings, launcher.stdout, launcher.pid
        self.gone = self.seen = None

    def ready(self):
        """Only once the launcher is done: until then another server could be at this address."""
        if self.launcher.poll() not in (0, LOADING):
            return False
        said = health()
        self.seen = time.monotonic() if said is not None else self.seen
        return said is not None and said.get("loaded") is not False and said.get("status", "ok") in ("ok", "ready", "healthy")

    def poll(self):
        if self.gone is not None:
            return self.gone
        ended = self.launcher.poll()
        if ended is None or ended in (0, LOADING) and (self.job.usage()[0] or health() is not None):
            return None
        self.gone = ended or 1
        return self.gone

    def wait(self, timeout=None):
        end = time.monotonic() + (timeout if timeout is not None else 10**9)
        while self.poll() is None:
            if time.monotonic() > end:
                raise subprocess.TimeoutExpired("strata", timeout)
            time.sleep(0.1)
        return self.gone

    def stop(self):
        """Asks it to end, so that it lets go of the graphics card in order. What is left after that, the job ends."""
        if self.launcher.poll() in (0, LOADING):
            try:
                subprocess.run([str(self.model.program), "launch", "--stop", "--preset", name(self.model)], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=NO_WINDOW, timeout=30)
            except (OSError, subprocess.SubprocessError):
                pass


def request(body, thinking, effort):
    """Our request in its words."""
    body = {k: v for k, v in body.items() if k not in ("grammar", "cache_prompt", "timings_per_token", "reasoning_control", "chat_template_kwargs", "logit_bias")}
    if not thinking:
        body["reasoning_effort"] = "none"
        body.pop("thinking_budget_tokens", None)
    elif effort in EFFORTS:
        body["reasoning_effort"] = effort
    return {"model": "strata", **body}


def about_tokens(messages, tools=None, letters=3.0):
    """It has no way to count them, so this is a guess, and rather too many."""
    count, pictures = 0, 0
    for m in messages:
        content = m["content"]
        if isinstance(content, list):
            pictures += sum(part["type"] == "image_url" for part in content)
            content = "\n".join(part["text"] for part in content if part["type"] == "text")
        count += len(content or "") + len(json.dumps(m["tool_calls"]) if m.get("tool_calls") else "")
    return int((count + len(json.dumps(tools) if tools else "")) / letters) + 8 * len(messages) + 20 + pictures * 1100
