"""Starts, stops and talks to the local models. Only one is ever loaded at a time."""
import contextlib
import base64
import collections
import http.client
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import config
from harness import effort as effort_of, monitor, native, raw, speeds, strata
from harness.commands import own_format
from harness.helpers import watch
from harness.sandbox import NO_WINDOW, Job


class ModelError(Exception):
    """Something went wrong with a model. The message is shown to the user, so it says in plain words what happened.
    detail: what the program itself said. The window keeps it folded away. help: the buttons that the window offers, see ui/js/trouble.js."""
    help = ("again", "models")

    def __init__(self, text="", detail=""):
        super().__init__(text)
        self.detail = " ".join(str(detail).split())[:500]


class LowMemory(ModelError):
    """There is not enough free memory now. It may pass by itself."""

    def __init__(self, text, name="", needs=0, kind="RAM"):
        super().__init__(text)
        self.name, self.needs, self.kind = name, needs, kind     # which model it was, how many MB it wants free (0: not known), and of what: RAM, or the VRAM of a graphics card


class NoUse(ModelError):
    """The model answered, and nothing could be done with any of its answers to this question."""

    def __init__(self, text, role):
        super().__init__(text)
        self.role = role


class NeedsUser(ModelError):
    """Only the user can fix this, for example by closing a program."""
    help = ("models", "again")


class Stopped(Exception):
    """The user pressed Stop."""


ALWAYS_THINKS = 1500                 # tokens for the thoughts of a model that thinks also when nobody asked for it
STALL_SECONDS = 60                   # a reply that has begun and then stands still this long is over. MEASURED once: a model froze in the middle of a sentence and never went on
TIGHT_MB = 12000                                                 # with less than this left to promise beside the model, the program is told to keep less
NO_ROOM = re.compile(r"out of (device |host |video |gpu )?memory|OutOf(Device|Host)Memory|OUT_OF_(DEVICE|HOST|RESOURCES)|(unable|failed) to allocate|alloc\w* (\w+ )?failed|alloc_failed|cublascreate\W+cublas status [23]\b|bad.?alloc", re.I)      # how the model programs say it
LOW_LOADING = 3                      # seconds. MEASURED: a big model goes down to 456 MB free for a moment while it opens, and then works. One look below the limit is no reason to stop it
KEEP_FROM = 1500                     # tokens: a shorter conversation is read again in a few seconds
HIDDEN_TOKENS = 200                  # a reply that shows nothing new for this long is over


# Programs that draw over games hang themselves into everything that uses the graphics chip. MEASURED: one of them made llama-server crash while loading
CLEAR = {"VK_LOADER_LAYERS_DISABLE": "~implicit~"}


@dataclass
class Reply:
    text: str
    thinking: str = ""
    finish: str = ""                 # "stop" or "length"
    prompt_tokens: int = 0
    tokens: int = 0
    seconds: float = 0
    speed: float = 0                 # tokens per second
    hidden: str = ""                 # the beginning of what the server sent, but not as text or thinking
    thought_speed: float = 0         # tokens per second while it was thinking
    calls: list = None               # tools that the model wants to use: [{id, name, arguments}]
    settled: int = 0                 # after how many tokens the thinking was ended because the answer was there


def circling(text, given=""):
    """Does this end in the same piece again and again? Rows of a game map repeat too, so it takes a lot: 1,200 letters and 10 times, or 5 times for a long piece.
    given: what the model was given. A file that has the same row sixty times is copied with all of them."""
    tail = text[-3200:]
    for size in range(1, 601):
        needed = max(1200, size * 10) if size <= 240 else size * 5      # MEASURED: a plan check repeated 384 letters 23 times, which took 4 minutes
        if len(tail) >= needed and tail[-needed:-size] == tail[-needed + size:]:
            run = needed
            while given and run + size <= len(text) and text[-run - size:-run] == text[-run:size - run or None]:
                run += size
            return text[-run:] not in given                      # as often as it stands there, and not once more
    return False


def counting(thoughts):
    """Thoughts that say the same sentences for 3,000 letters, and only one number in them goes up: "Step 41: check it again." Only for thoughts, because a list in an answer may look like that.
    A sum has more than one number that changes, and a real list has other words in each line."""
    tail = re.sub(r"\d+", "0", thoughts[-3600:])
    piece = next((n for n in range(30, 601) if len(tail) > 3000 and tail[-3000:-n] == tail[-3000 + n:]), 0)
    return bool(piece) and tail[-piece:].count("0") == 1


class ModelManager:
    private = False                  # True: private mode, where nothing may be left behind
    quiet = False                    # True: no logs, and no conversations on disk (the Chat section and private mode)
    catalogue = config.MODELS
    make_room = staticmethod(lambda: None)      # called before loading, so that the Chat section and private mode give their memory back

    def __init__(self, on_event=lambda kind, data: None):
        self.on_event = on_event     # called with ("model", {...}) and ("stream", {...})
        self.key = None              # which model is loaded
        self.name = ""               # what the running program is called for people, also while it loads or draws
        self.process = self.job = self.api_key = None
        self.lock = threading.RLock()
        self.card = None                                         # MB of graphics memory in use before the model came
        self.context = 0                                         # the length of memory it was loaded with
        self.swaps, self.began = 0, False                        # began: the last try to open a model came as far as starting its program
        self.log = None
        self.promise = self.least_promise = 1 << 30              # MB that Windows could still promise before the model was opened, and the least since then
        self.open_chat, self.open_tokens = None, 0               # the long conversation that the model has in its memory now
        self.letters = 3.0                                       # letters in a token, for an engine that cannot count them
        self.bare = False                                        # opened without its helper, see helpers.py
        self.kept = {}                                           # conversation: the model that read it, for those saved on disk
        self.marks, self.dropped = {}, set()                     # for raw.py: {model: numbers of its marks}, and the models whose commands the server left out

    # ------------------------------------------------------------ loading
    def _say(self, state, **data):
        self.on_event("model", {"state": state, "model": self.key, **data})

    def _ours(self):
        return (self.process.pid,) if self.process else ()

    def check_free(self):
        others = monitor.model_programs(self._ours())
        if others:
            names = ", ".join(sorted({name for _, name in others}))
            raise NeedsUser(f"Another model is already running ({names}). Close its window, then press Resume. "
                            "The harness never closes programs it did not start.")

    def _wait_for_memory(self, needed_mb, name, stop=None):
        """Windows takes a moment to hand memory back after a model closes."""
        deadline = time.monotonic() + 25
        most, risen = monitor.free_mb(), time.monotonic()
        while (free := monitor.free_mb()) < needed_mb and time.monotonic() < deadline:
            self._stop_check(stop)
            if free > most + 100:
                most, risen = free, time.monotonic()
            elif time.monotonic() - risen > 8:                   # nothing comes back any more: say so now
                break
            time.sleep(0.5)
        free = monitor.free_mb()
        if free < needed_mb * 0.85:
            raise LowMemory(f"{name} needs about {needed_mb / 1024:.1f} GB of free memory and only {free / 1024:.1f} GB is free. "
                            "Close Chrome, PyCharm or other big apps, then press Resume.", name, needed_mb)

    @staticmethod
    def _stop_check(stop):
        if stop is not None and stop.is_set():
            raise Stopped()

    def load(self, key, stop=None):
        with self.lock:
            before = monitor.free_mb()
            try:
                self._load(key, stop)
            except LowMemory as error:
                # MEASURED: a try that failed pushes other programs out of memory, and the next one had 1.8 GB more
                if error.kind != "RAM" or not self.began or monitor.free_mb() < before + 300:
                    raise
                self._load(key, stop)

    def _load(self, key, stop=None):
        with self.lock:
            self.began = False
            if self.key == key and self.process and self.process.poll() is None and self.context == self.catalogue[key].context and self.bare == watch.off(key):
                return
            self._keep_open_chat()
            self.unload()
            model = self.catalogue.get(key)
            if not model:
                raise NeedsUser("There is no model for this yet. Get one under Models.")
            if not model.path.exists():
                raise NeedsUser(f"The file of {model.name} is not where it was. Was it moved or deleted?", str(model.path))
            self.make_room()
            self.check_free()
            self.context, self.bare = model.context, watch.off(key)
            self.on_event("model", {"state": "loading", "model": key})
            self._wait_for_memory(model.needs_free_mb, model.name, stop)
            started, usual = time.monotonic(), None if key in config.PRIVATE_MODELS else speeds.opening(key)
            for old in config.CHATS_DIR.glob("*.bin"):           # left behind by a crash
                if old.stem not in self.kept:
                    with contextlib.suppress(OSError):
                        old.unlink(missing_ok=True)
            self.api_key = secrets.token_urlsafe(24)
            command = self._strata(model) if model.engine == "strata" else [str(model.program or config.LLAMA_SERVER), "-m", str(model.path), "--alias", key, "-c", str(model.context), *watch.flags(model),
                       "--host", config.HOST, "--port", str(config.MODEL_PORT), "--no-ui",
                       "--cors-origins", "localhost", "--no-slots", *(() if self.quiet else ("--slot-save-path", str(config.CHATS_DIR)))]
            if model.mmproj:
                command += ["--mmproj", str(model.mmproj)]
            self.promise = self.least_promise = monitor.promise_mb()
            command += self._modest(model, command)

            environment = strata.surroundings(model, self.api_key) if model.engine == "strata" else {**CLEAR, **os.environ, **model.environment, "LLAMA_API_KEY": self.api_key}      # not on the command line, where others can see it
            log = config.LOGS_DIR / f"{key}-server.log"
            if not self.quiet and log.exists():                                     # the one before may show why it had to be started again
                try:
                    log.replace(log.with_name(f"{key}-server-before.log"))
                except OSError:
                    pass
            self.log = None if self.quiet else open(log, "wb")
            self.job, self.name, self.began, room = Job(), model.name, True, monitor.free_mb()
            self.card = monitor.gpu_mb()
            self.process = self._start(self.job, command, model.name, model.needs_free_mb, stdout=self.log or subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                          env=environment, creationflags=NO_WINDOW)
            if model.engine == "strata":
                self.process = strata.Served(self.process, self.job, model, environment)
            if self.quiet:
                self._listen()
            size, least, low_since = model.path.stat().st_size, room, None
            # What it takes in truth, when it ran out: all that was free, and what was missing
            short = lambda: LowMemory(f"Memory ran out while loading {model.name}. Close other apps, then press Resume.", model.name, max(model.needs_free_mb, room - least + config.MIN_FREE_MB + 400))
            try:
                while not self._healthy():
                    self._stop_check(stop)
                    least = min(least, monitor.free_mb())
                    self.least_promise = min(self.least_promise, monitor.promise_mb())
                    if self.process.poll() is not None:
                        if model.engine == "strata" and self.process.launcher.poll() not in (0, strata.LOADING) and not re.search(rf"{NO_ROOM.pattern}|not enough (ram|memory)", said := self._said(key), re.I):
                            raise ModelError(f"{model.name} did not open, because Strata refused it.", " ".join(said.split())[-500:])      # FOUND: it said why, and Curlicue blamed the memory
                        if none := self._no_promise(model):
                            raise none
                        if least < config.MIN_FREE_MB:           # it went down because there was nothing left
                            raise short()
                        if NO_ROOM.search(self._said(key)):
                            if monitor.own_card():
                                raise LowMemory(f"The graphics card has too little free memory for {model.name}. Close other apps, then press Resume.", model.name, 0, "VRAM")
                            raise short()
                        raise ModelError(f"{model.name} did not open. Its file may be damaged, or this kind of model is not supported yet.", self._log_tail(key))
                    if time.monotonic() - started > (config.STRATA_LOAD_TIMEOUT if model.engine else config.MODEL_LOAD_TIMEOUT):
                        raise ModelError(f"{model.name} took too long to open, so it was stopped. A smaller model opens faster.")
                    free = monitor.free_mb()
                    least = min(least, free)
                    low_since = (low_since or time.monotonic()) if free < config.MIN_FREE_MB else None
                    if low_since and (free < config.MIN_FREE_MB / 2 or time.monotonic() - low_since > LOW_LOADING):
                        raise short()
                    loaded = monitor.process_mb(self.process.pid) * 2**20
                    self.on_event("model", {"state": "loading", "model": key, "progress": min(0.97, (time.monotonic() - started) / usual) if usual else min(0.99, loaded / size),
                                            "seconds": round(time.monotonic() - started, 1), **({"left": max(0, round(usual - time.monotonic() + started, 1))} if usual else {})})
                    time.sleep(0.4)
            except BaseException:
                self.unload()
                raise
            self.key = key
            self.swaps += 1
            speeds.note_opening(model, time.monotonic() - started)
            self._say("ready", seconds=round(time.monotonic() - started, 1), swaps=self.swaps, context=model.context)

    def _start(self, job, command, name, needs=0, **options):
        """FOUND by letting the memory jump up and down: Windows would not start the program at all, and the user read "[WinError 1455] The paging file is too small"."""
        try:
            return job.popen(command, **options)
        except OSError as error:
            job.close()
            self.job = None
            if self.log:
                self.log.close()
            code, file = getattr(error, "winerror", None) or 0, Path(command[0]).name
            if code in (8, 14, 1450, 1455):
                raise LowMemory(f"Windows has no memory left to open {name}. Close other apps, then try again.", name, needs) from None
            if code in (2, 3, 225, 226):
                raise NeedsUser(f"{file}, the program that runs it, is gone. A virus scanner may have taken it away. Get it again under Models.", error) from None
            if code in (5, 1260):
                raise NeedsUser(f"Windows did not let {file} start. A virus scanner or a rule of this computer may stand in the way.", error) from None
            raise ModelError(f"{name} could not be started. Get its program again under Models.", error) from None

    def _strata(self, model):
        """Chat may use it, private mode not: we do not decide what it writes down."""
        if model.key in config.PRIVATE_MODELS or self.private:
            raise NeedsUser("Strata is not used in private mode, because Curlicue cannot promise that it keeps nothing. Choose another model.")
        if not model.program or not model.program.exists():
            raise NeedsUser("Strata is not on this computer any more. Install it again, or unlink this model.")
        if strata.health() is not None:
            raise NeedsUser(f"Another program uses the address that Strata needs ({config.HOST}:{config.MODEL_PORT}). Close it, then try again.")
        try:
            return strata.command(model)
        except ValueError as error:
            raise NeedsUser(str(error)) from None

    def _healthy(self):
        if isinstance(self.process, strata.Served):
            return self.process.ready()
        try:
            connection = http.client.HTTPConnection(config.HOST, config.MODEL_PORT, timeout=2)
            connection.request("GET", "/health")
            ok = connection.getresponse().status == 200
            connection.close()
            return ok
        except OSError:
            return False

    def _listen(self):
        """Reads what a quiet model says and writes it nowhere. The last lines from while it opens are kept in memory, to see why it failed."""
        self.heard, pipe, manager = collections.deque(maxlen=80), self.process.stdout, self
        heard, process = self.heard, self.process

        def read():
            for line in pipe:
                if not (manager.process is process and manager.key):      # once it is open, nothing is kept
                    heard.append(line.decode("utf-8", "replace"))
                elif heard:
                    heard.clear()
            pipe.close()

        self.listener = threading.Thread(target=read, daemon=True)
        self.listener.start()

    def _said(self, key):
        """What a model program that has ended said."""
        if self.quiet:
            self.listener.join(2)
            return "".join(self.heard)
        try:
            return (config.LOGS_DIR / f"{key}-server.log").read_text("utf-8", "replace")
        except OSError:
            return ""

    def _no_promise(self, model):
        """The error for a model that ended because Windows may promise no more memory, or None. The RAM can be half empty then, so the guard for that sees nothing."""
        size = lambda m: sum(p.stat().st_size for p in (m.path, m.mmproj) if p and p.exists()) // 2**20
        try:
            needs = size(model) + 1000
            if self.least_promise > 600 and (self.promise >= needs or not monitor.own_card()):      # a file that is only read from the drive is not promised, what goes on a card is
                return None
            fits = [m for m in self.catalogue.values() if m.key != model.key and m.path.exists() and bool(m.mmproj) >= bool(model.mmproj) and size(m) + 1500 < self.promise]
            other = f" {max(fits, key=size).name} fits." if fits else ""
        except (OSError, TypeError):
            return None
        short = f"{self.promise / 1024:.0f} GB, and {model.name} needs about {needs / 1024:.0f}."
        if self.promise >= needs:                                # FOUND: "17 GB, and it needs about 13". Some programs take far more than the file
            short = f"it had {self.promise / 1024:.0f} GB, and {model.name} used all of it while it opened."
        return LowMemory(f"Windows has too little memory left to promise: {short} Your RAM or graphics card need not be full for that.{other} "
                         "To run bigger models, let Windows manage the page file (search for “Adjust the appearance and performance of Windows”, then Advanced, Change), or close other programs. A restart helps too.", model.name, 0, "PROMISE")

    def _modest(self, model, command):
        """Flags for when Windows can promise little beside the model. The program keeps up to 32 copies of what it has read, MEASURED: up to 160 MB each. With fewer it reads a little more again."""
        from harness.workshop import knows                       # it needs this file itself
        if model.engine or "--ctx-checkpoints" in command or self.promise - model.path.stat().st_size // 2**20 > TIGHT_MB or not knows(model.program or config.LLAMA_SERVER, "--ctx-checkpoints"):
            return []
        return ["--ctx-checkpoints", "4"]

    def _ran_out(self, model, detail):
        """The error for when the program goes on running but says itself that it got no memory, or None.
        FOUND in a report: "could not finish its answer. (got exception: bad allocation)", and nobody could know what to do about that."""
        if not NO_ROOM.search(str(detail)):
            return None
        left = min(self.least_promise, monitor.promise_mb())
        error = self._no_promise(model) or LowMemory(f"Windows gave {model.name} no more memory in the middle of its answer. It could still promise {left / 1024:.1f} GB at the lowest. Close other programs or take a smaller model. "
                                                     "It can also help to let Windows manage the page file.", model.name, 0, "PROMISE")
        error.detail = " ".join(str(detail).split())[:500]
        self.unload()                                            # what it holds is free again, and the next try begins with a fresh one
        return error

    def _broke_off(self, model, error):
        """Why an answer ended in the middle. FOUND: two big models in a row "stopped before it was done. WinError 10054", and nobody could know what to do about that."""
        process, key = self.process, self.key
        try:
            process.wait(2)                                      # the connection breaks a moment before the program has ended
        except (subprocess.TimeoutExpired, AttributeError):
            return ModelError(f"{model.name} stopped before it was done.", error)
        if short := self._no_promise(model):
            return short
        if NO_ROOM.search(self._said(key)):
            if monitor.own_card():
                return LowMemory(f"The graphics card ran full while {model.name} was working. Close other apps, or take a smaller model.", model.name, 0, "VRAM")
            return LowMemory(f"Memory ran out while {model.name} was working. Close other apps, or take a smaller model.", model.name, model.needs_free_mb)
        return ModelError(f"The program that runs {model.name} ended in the middle of the answer. Try again. If it happens again, take a smaller model.", self._log_tail(key) or error)

    def _log_tail(self, key):
        if self.quiet:
            return ""
        try:
            text = (config.LOGS_DIR / f"{key}-server.log").read_text("utf-8", "replace")
            lines = [line for line in text.splitlines() if re.search(r"error|fail|unable", line, re.I)]
            return " ".join(lines[-3:])[:500]
        except OSError:
            return ""

    def unload(self):
        with self.lock:
            if not self.process:
                return
            before = monitor.gpu_mb()
            self.on_event("model", {"state": "unloading", "model": self.key})
            if isinstance(self.process, strata.Served):
                self.process.stop()
            self.job.kill()
            try:
                self.process.wait(20)
            except subprocess.TimeoutExpired:
                raise ModelError("The old model would not close.") from None
            self.job.close()
            if self.log:
                self.log.close()
            self.process = self.job = self.key = self.open_chat = None
            deadline = time.monotonic() + 15                     # wait until the GPU has really let go
            # FOUND: a model of 1 GB never gives 1,500 MB back, so each change away from it waited for all of the 15 s
            back = 1500 if before is None or self.card is None else min(1500, (before - self.card) * 0.6)
            while before and before > 2500 and back > 150 and time.monotonic() < deadline:
                now = monitor.gpu_mb()
                if now is None or now < before - back:
                    break
                time.sleep(0.2)
            self.on_event("model", {"state": "empty", "model": None})

    # ------------------------------------------------------------ keeping a long conversation while another role interrupts it
    # MEASURED: going back to a chat of 7,000 tokens takes 6 s with this and 27 s without. The file is about 600 MB and is gone when the conversation ends.
    def _slot(self, action, chat):
        """Saves or restores what the model has read. False if that did not work: then it simply reads it again."""
        if isinstance(self.process, strata.Served):
            return False
        try:
            connection, response = self._post(f"/slots/0?action={action}", {"filename": f"{chat}.bin"}, timeout=60)
            ok = response.status == 200
            response.read()
            connection.close()
            return ok
        except (OSError, http.client.HTTPException):
            return False

    def _keep_open_chat(self):
        chat, self.open_chat = self.open_chat, None
        if chat is None or self.open_tokens < KEEP_FROM or not self.process or self.process.poll() is not None or shutil.disk_usage(config.CHATS_DIR).free < 4 * 2**30:
            return
        if self._slot("save", chat):
            self.kept[chat] = self.key
        else:
            self.forget(chat)

    def _return_to(self, chat):
        """Before a request: puts the right conversation back in the model's memory."""
        if chat is not None and chat == self.open_chat:
            return
        self._keep_open_chat()
        if chat is not None and self.kept.get(chat) == self.key:
            self._slot("restore", chat)

    def forget(self, chat):
        """The conversation is over."""
        self.kept.pop(chat, None)
        if self.open_chat == chat:
            self.open_chat = None
        with contextlib.suppress(OSError):                       # the program may still be writing it. It goes when the next model opens
            (config.CHATS_DIR / f"{chat}.bin").unlink(missing_ok=True)

    # ------------------------------------------------------------ talking
    def _post(self, path, body, timeout=60):
        connection = http.client.HTTPConnection(config.HOST, config.MODEL_PORT, timeout=timeout)
        connection.request("POST", path, json.dumps(body), {"Content-Type": "application/json",
                                                            "Authorization": f"Bearer {self.api_key}"})
        return connection, connection.getresponse()

    @staticmethod
    def _patience(connection, response, seconds):
        """How long to wait for the next piece of a reply."""
        try:
            (connection.sock or response.fp.raw._sock).settimeout(seconds)
        except AttributeError:
            pass

    def _end_thinking(self, reply_id):
        """Tells the server to end the thinking of a reply that is being written. If that fails, it thinks on until its budget is used."""
        if isinstance(self.process, strata.Served):
            return False
        try:
            connection, response = self._post("/v1/chat/completions/control", {"id": reply_id, "action": "reasoning_end"}, timeout=10)
            answer = json.loads(response.read())
            connection.close()
            return response.status == 200 and bool(answer.get("success"))
        except (OSError, ValueError, http.client.HTTPException):
            return False

    def count_tokens(self, messages, thinking=False, tools=None):
        """Exact size of a request, using the model's own template. Pictures are estimated."""
        if self.catalogue[self.key].engine == "strata":
            return strata.about_tokens(messages, tools, self.letters)
        plain, pictures = [], 0
        if self.catalogue[self.key].native:
            messages = native.outgoing(messages)
        for message in messages:
            content = message["content"]
            if isinstance(content, list):
                pictures += sum(part["type"] == "image_url" for part in content)
                content = "\n".join(part["text"] for part in content if part["type"] == "text")
            plain.append({**message, "content": content})
        connection, response = self._post("/apply-template", {
            "messages": plain, "chat_template_kwargs": {"enable_thinking": thinking}, **({"tools": tools} if tools else {})})
        prompt = json.loads(response.read()).get("prompt", "")
        connection.close()
        connection, response = self._post("/tokenize", {"content": prompt, "add_special": True})
        tokens = len(json.loads(response.read()).get("tokens", []))
        connection.close()
        return tokens + pictures * 300

    def _marks(self):
        """The numbers of the marks that raw.py reads, or nothing if this model does not know them."""
        if self.key not in self.marks:
            found = {}
            for kind, mark in raw.MARKS.items():
                connection, response = self._post("/tokenize", {"content": mark, "add_special": False, "parse_special": True})
                numbers = json.loads(response.read()).get("tokens", []) if response.status == 200 else []
                connection.close()
                if len(numbers) != 1:
                    found = {}
                    break
                found[kind] = numbers[0]
            self.marks[self.key] = found
        return self.marks[self.key]

    def _numbers(self, text, special):
        connection, response = self._post("/tokenize", {"content": text, "add_special": special, "parse_special": special})
        numbers = json.loads(response.read()).get("tokens", []) if response.status == 200 else []
        connection.close()
        return numbers

    def _prompt(self, messages, kwargs):
        connection, response = self._post("/apply-template", {"messages": raw.plain(messages), "chat_template_kwargs": kwargs})
        prompt = json.loads(response.read()).get("prompt", "")
        connection.close()
        return prompt

    def chat(self, messages, thinking=False, max_tokens=None, grammar=None, schema=None, stop_words=None, stop=None,
             temperature=None, budget=None, on_text=None, role=None, title=None, steady=False, chat=None, extra=None, enough=None, effort=""):
        """Sends a conversation and streams the reply. Raises Stopped if the user presses Stop.
        chat is the name of a long conversation that goes on later: it is kept while others use the model.
        enough(thoughts) can say that the thinking has reached its answer: then the model is told to write it down."""
        model = self.catalogue[self.key]
        if model.native:
            messages, grammar = native.outgoing(messages), grammar and native.grammar(grammar)
        body = {
            "messages": messages, "stream": True, "cache_prompt": True,
            "temperature": model.temperature if temperature is None else temperature, "top_p": 0.95,
            "max_tokens": max_tokens or config.REPLY_ROOM.get(self.key, 4096),
            "chat_template_kwargs": {"enable_thinking": bool(thinking), **({"reasoning_effort": effort or model.effort} if effort or model.effort else {})},
            "stream_options": {"include_usage": True}, "timings_per_token": True, **model.sampling,
        }
        if steady and not thinking and model.keep_thinking_on:      # MEASURED: switching thinking on or off makes it read a long conversation again (24 s, not 1 s)
            body["chat_template_kwargs"] = {"enable_thinking": True}
            body["thinking_budget_tokens"] = 0
        if thinking:
            body["thinking_budget_tokens"] = budget or model.thinks
            body["max_tokens"] += body["thinking_budget_tokens"]
            body["reasoning_control"] = bool(enough)
            if model.wrap_up:
                body["reasoning_budget_message"] = model.wrap_up
        elif effort_of.always_thinks(model):                     # it cannot be told not to think. MEASURED with a limit and the words that end a thought 4 of 4 answers were usable, without 0 of 6
            body["thinking_budget_tokens"] = ALWAYS_THINKS
            body["max_tokens"] += ALWAYS_THINKS
            body["reasoning_budget_message"] = model.wrap_up or config.WRAP_UP
        if grammar:
            body["grammar"] = grammar
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
            if thinking:
                body["reasoning_budget_message"] = config.WRAP_UP
        if stop_words:
            body["stop"] = stop_words
        body.update(extra or {})                                 # for trials: a seed or other sampling
        if body.get("tools"):
            body.pop("logit_bias", None)                         # MEASURED: a model whose own tool words were forbidden, for the agent, only talked about using tools
        if other := model.engine == "strata":
            body = strata.request(body, thinking, effort or model.effort)
        started = time.monotonic()
        direct = not other and not schema and not body.get("tools") and raw.usable(messages)      # could this be asked for without the chat of the server?
        reader = raw.Reader(self.marks[self.key]) if direct and self.key in self.dropped else None
        reply, text, thoughts, last = Reply(""), [], [], 0.0
        seen_at, looked, hidden = 0, 0, ""
        said, before, most = [], 0, 0                            # for the reader: the numbers of all tokens so far, how many came before a thought was closed, and how long it may be
        low_since = first = ended = None                         # when the thinking began and ended: (seconds, tokens)
        self._return_to(chat)
        try:
            letters = sum(len(m["content"]) if isinstance(m["content"], str) else 4000 for m in messages)
            where = "/v1/chat/completions"
            if reader:
                most = min(body.get("thinking_budget_tokens") or model.thinks, body["max_tokens"] // 2)
                where, body = "/completion", raw.request(body, self._prompt(messages, body["chat_template_kwargs"]))
            connection, response = self._post(where, body, timeout=180 + letters / 200)      # reading a long prompt is silent
        except OSError as error:
            raise self._broke_off(model, error) from None
        try:
            if response.status != 200:
                detail = response.read().decode("utf-8", "replace")
                if none := self._ran_out(model, detail):
                    raise none
                raise ModelError(f"This is too long for {model.name}. Make it shorter, or start a new chat." if "exceed" in detail and "context" in detail else f"{model.name} could not work with this.", detail)
            while True:
                self._stop_check(stop)
                free, self.least_promise = monitor.free_mb(), min(self.least_promise, monitor.promise_mb())
                low_since = (low_since or time.monotonic()) if free < config.MIN_FREE_MB else None
                if low_since and (free < config.MIN_FREE_MB / 2 or time.monotonic() - low_since > config.LOW_SECONDS):
                    raise LowMemory("Memory is nearly full. Close other apps, then press Resume.", model.name, model.needs_free_mb)
                line = response.readline()
                if not line:
                    raise ModelError(f"{model.name} stopped in the middle of its answer.", self._log_tail(self.key))
                if not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    break
                chunk = json.loads(data)
                if "error" in chunk:
                    if none := self._ran_out(model, chunk["error"]):
                        raise none
                    raise ModelError(f"{model.name} could not finish its answer.", chunk['error'].get('message', chunk['error']))
                over = False
                if reader:
                    parts, over = reader.read(chunk)
                    said += chunk.get("tokens") or []
                    chunk["choices"] = [{"delta": {part: words}} for part, words in parts] + ([{"finish_reason": "length" if chunk.get("stop_type") == "limit" else "stop"}] if over else [])
                timings = chunk.get("timings") or {}
                if timings and not reply.tokens:
                    self._patience(connection, response, STALL_SECONDS)
                if timings:
                    reply.speed = round(timings.get("predicted_per_second") or 0, 1)
                    reply.tokens = before + timings["predicted_n"] if timings.get("predicted_n") else reply.tokens
                    reply.prompt_tokens = max(0, (timings.get("prompt_n") or 0) + (timings.get("cache_n") or 0) - before)
                if other and not timings:                          # it says how fast it was only at the end: until then the pieces are counted
                    if used := chunk.get("usage"):
                        reply.tokens, reply.prompt_tokens = used.get("completion_tokens") or reply.tokens, used.get("prompt_tokens") or 0
                    elif any(choice.get("delta", {}).get(k) for choice in chunk.get("choices", []) for k in ("content", "reasoning_content", "tool_calls")):
                        if not reply.tokens:
                            self._patience(connection, response, STALL_SECONDS)
                            began = time.monotonic()
                        reply.tokens += 1
                        reply.speed = round((reply.tokens - 1) / max(0.05, time.monotonic() - began), 1)
                for choice in chunk.get("choices", []):
                    delta = choice.get("delta", {})
                    if delta.get("reasoning_content") or delta.get("content"):
                        seen_at = reply.tokens
                    elif delta.get("tool_calls"):
                        seen_at = reply.tokens
                        for piece in delta["tool_calls"]:
                            calls = reply.calls = reply.calls or []
                            while len(calls) <= piece.get("index", 0):
                                calls.append({"id": "", "name": "", "arguments": ""})
                            one, said = calls[piece.get("index", 0)], piece.get("function") or {}
                            one["id"], one["name"], one["arguments"] = piece.get("id") or one["id"], one["name"] + (said.get("name") or ""), one["arguments"] + (said.get("arguments") or "")
                    elif any(v for k, v in delta.items() if k != "role"):
                        hidden = (hidden + json.dumps(delta))[:600]
                    if delta.get("reasoning_content"):
                        first, ended = first or (time.monotonic(), reply.tokens), (time.monotonic(), reply.tokens)
                        thoughts.append(delta["reasoning_content"])
                        if enough and not reply.settled and "\n" in delta["reasoning_content"] and enough("".join(thoughts)):
                            reply.settled = reply.tokens or 1
                            self._end_thinking(chunk.get("id"))
                        self.on_event("stream", {"part": "thinking", "text": delta["reasoning_content"]})
                    if delta.get("content"):
                        text.append(delta["content"])
                        self.on_event("stream", {"part": "reply", "text": delta["content"]})
                        if on_text and on_text("".join(text)):
                            reply.finish = "stop"
                            raise StopIteration
                    reply.finish = choice.get("finish_reason") or reply.finish
                if over:
                    raise StopIteration
                if reader and not before and len(said) >= most and reader.only_thinks:      # the server does not know where these thoughts end, so its own limit does nothing
                    connection.close()
                    words = self._numbers(raw.ENOUGH, False) if "<write path" in body["prompt"] else []
                    body = {**body, "prompt": raw.closing(self.marks[self.key], self._numbers(body["prompt"], True), said, words), "n_predict": max(1, body["n_predict"] - len(said))}
                    before, reader = len(said), raw.Reader(self.marks[self.key])
                    connection, response = self._post(where, body, timeout=180 + letters / 200)
                    if response.status != 200:
                        raise ModelError(f"{model.name} could not work with this.", response.read().decode("utf-8", "replace"))
                    self._patience(connection, response, STALL_SECONDS)
                    continue
                if reply.tokens - seen_at > HIDDEN_TOKENS:         # MEASURED: up to 4,500 tokens in a format of its own that the server hides
                    self.on_event("hidden", {"tokens": reply.tokens - seen_at, "sample": hidden})
                    reply.finish = "stop"
                    raise StopIteration
                if reply.tokens - looked >= 80:
                    looked = reply.tokens
                    if not text and counting("".join(thoughts[-1500:])) or circling("".join((text or thoughts)[-1500:])) and not (text and not circling("".join(text), "\n".join(str(m.get("content") or "") for m in messages if m.get("role") != "assistant"))):      # MEASURED: replies that said the same thing for up to 28,000 letters
                        self.on_event("hidden", {"tokens": reply.tokens, "sample": (text or thoughts)[-1]})
                        reply.finish = "loop"
                        raise StopIteration
                if time.monotonic() - last > 0.5:
                    last = time.monotonic()
                    self.on_event("speed", {"tokens": reply.tokens, "speed": reply.speed,
                                            "context_used": reply.prompt_tokens + reply.tokens, "context": model.context})
        except StopIteration:
            pass
        except (OSError, http.client.HTTPException) as error:
            raise self._broke_off(model, error) from None
        finally:
            connection.close()                                    # closing makes the server stop generating
        self.open_chat, self.open_tokens = chat, reply.prompt_tokens
        if direct and not reader and not text and not reply.calls and reply.tokens and reply.finish == "stop" and self._marks():
            self.dropped.add(self.key)                           # it said something that the server left out. Once more, and from now on, read by ourselves
            return self.chat(messages, thinking, max_tokens, grammar, None, stop_words, stop, temperature, budget, on_text, role, title, steady, chat, extra, enough, effort)
        reply.text, reply.thinking, reply.hidden = own_format("".join(text)) if model.native else "".join(text), "".join(thoughts), hidden
        reply.seconds = round(time.monotonic() - started, 1)
        if other and letters > 3000 and reply.prompt_tokens > 500:       # the next guess of a length is a better one, and still a little high
            self.letters = max(1.5, min(4.0, letters / reply.prompt_tokens * 0.93))
        if first and ended[1] - first[1] >= 60 and ended[0] > first[0]:      # fewer say little about the speed
            reply.thought_speed = round((ended[1] - first[1]) / (ended[0] - first[0]), 1)
        self.on_event("speed", {"tokens": reply.tokens, "speed": reply.speed, "done": True,
                                "context_used": reply.prompt_tokens + reply.tokens, "context": model.context})
        if said := watch.note(model, reply.tokens, reply.speed):
            watch.say(said)
        return reply

    # ------------------------------------------------------------ pictures
    @staticmethod
    def images_ready():
        return bool(config.PICTURES) and config.PICTURE_MODELS[config.PICTURES].ready()

    def make_image(self, prompt, output, width=512, height=512, seed=-1, stop=None, extra=(), kind=None, start=None, mask=None, strength=None, seconds=0):
        """Makes one picture or video. When the graphics card drops out in the middle, it tries once more in small portions, and begins like that the next time.
        Windows resets a card that works on one portion for longer than two seconds, and a video on a slow card, or one that is nearly full, takes longer."""
        kind = kind or config.PICTURE_MODELS.get(config.PICTURES)
        wish = (prompt, output, width, height, seed, stop, extra, kind, start, mask, strength, seconds)
        if kind and kind.key in _gentle():
            return self._make_image(*wish, gentle=True)
        try:
            return self._make_image(*wish)
        except CardLost:
            self._stop_check(stop)
            time.sleep(3)                                        # the driver starts again
            made = self._make_image(*wish, gentle=True)
            if not self.quiet:
                _gentle(kind.key)
            return made

    def _make_image(self, prompt, output, width, height, seed, stop, extra, kind, start, mask, strength, seconds, gentle=False):
        """Makes one picture or video, with the usual picture model or another one from config.PICTURE_MODELS. Unloads the chat model first."""
        kind = kind or config.PICTURE_MODELS.get(config.PICTURES)
        if not kind or not kind.ready():
            raise ModelError("No picture model is ready. Get one under Models > Pictures.")
        with self.lock:
            self._keep_open_chat()
            self.unload()
            self.make_room()
            self.check_free()
            self.on_event("model", {"state": "loading", "model": kind.key})
            self._wait_for_memory(kind.needs_free_mb, kind.name, stop)
            output = Path(output)
            output.parent.mkdir(parents=True, exist_ok=True)
            command, width, height = drawing(kind, prompt, output, width, height, seed, extra, start, mask, strength, seconds)
            if gentle and monitor.own_card():
                command += ["--max-vram", "-1"]                  # 1 GB stays free for Windows and the other programs
            limit, what = (config.VIDEO_TIMEOUT, "video") if kind.makes == "video" else (config.IMAGE_TIMEOUT, "picture")
            started, job = time.monotonic(), Job()
            self.job, self.name, lines = job, kind.name, []
            totals = rounds(kind, start, strength)
            # After the last step the picture is still to be made of it. MEASURED: seconds for a picture, minutes for a video, and without a word from the program
            size = f"{kind.key} {width}x{height}x{seconds or 0}{' gentle' if gentle else ''}"
            after, ended, turns = None if getattr(self, "private", False) else speeds.finishing(size), None, 2 if "--high-noise-steps" in kind.flags else 1
            self.process = self._start(job, command, kind.name, kind.needs_free_mb, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     creationflags=NO_WINDOW, **({"env": {**os.environ, "GGML_VK_MAX_NODES_PER_SUBMIT": "1"}} if gentle else {}))
            try:
                def finish(steps):
                    nonlocal ended
                    ended = time.monotonic()
                    self.on_event("model", {"state": "finishing", "model": kind.key, "step": steps, "steps": steps, "seconds": round(ended - started), **({"left": after} if after else {})})

                def read():
                    nonlocal turns
                    buffer, most = b"", kind.steps
                    while data := self.process.stdout.read1(4096):
                        buffer += data
                        *done, buffer = re.split(rb"[\r\n]+", buffer)
                        for raw in done:
                            line = raw.decode("utf-8", "replace").strip()
                            lines.append(line)
                            step = re.search(r"(\d+)/(\d+)\s*-", line)
                            if ended:                            # its own bars for putting it together are no steps
                                continue
                            if step and int(step[2]) in totals:
                                at, most = int(step[1]), int(step[2])
                                self.on_event("model", {"state": "drawing", "model": kind.key, "step": at, "steps": most, "seconds": round(time.monotonic() - started), **({"after": after} if after else {})})
                                if at == most:
                                    turns -= 2 if most > kind.steps else 1      # some count both kinds of step in one go
                                    if turns <= 0:
                                        finish(most)
                            elif DECODES.search(line):
                                finish(most)
                reader = threading.Thread(target=read, daemon=True)
                reader.start()
                while self.process.poll() is None:
                    self._stop_check(stop)
                    if time.monotonic() - started > limit:
                        raise ModelError(f"The {what} took too long, so it was stopped. A smaller size is faster.")
                    if monitor.free_mb() < config.MIN_FREE_MB:
                        raise LowMemory(f"Memory ran out while making a {what}. Close other apps, then try again.", kind.name, kind.needs_free_mb)
                    time.sleep(0.25)
                reader.join(3)
                if self.process.returncode or not output.exists():
                    problems = [line for line in lines if re.search(r"error|fail", line, re.I)]
                    if CARD_LOST.search("\n".join(lines)):
                        raise CardLost(f"The graphics card stopped while it made the {what}, also in small portions. Choose the smallest size{' and the shortest time' if what == 'video' else ''}, close games and browsers, and update the driver of the card.")
                    if NO_ROOM.search("\n".join(problems)):
                        raise LowMemory(f"There was too little memory for the {what}. Close other apps, then try again.", kind.name, *((0, "VRAM") if monitor.own_card() else (kind.needs_free_mb,)))
                    raise ModelError(f"The {what} could not be made. Try a smaller size, or another model.", " ".join(problems[-3:] or lines[-3:]))
                if ended and not getattr(self, "private", False):
                    speeds.note_finishing(size, time.monotonic() - ended)
            finally:
                job.kill()
                self.process.wait()
                job.close()
                self.process = self.job = None
                if not self.quiet:
                    with contextlib.suppress(OSError):              # a full drive must not take away what is done
                        (config.LOGS_DIR / "image.log").write_text("\n".join(lines), "utf-8")
                self.on_event("model", {"state": "empty", "model": None})
            return {"path": str(output), "width": width, "height": height, "seconds": round(time.monotonic() - started, 1)}

    def make_other(self, maker, item, output, folder, stop, hear):
        """Makes music or a 3D model (harness/makers.py). hear(words, part) is told how far it is. Like a picture: when the graphics card drops out, once more in small portions."""
        try:
            return self._make_other(maker, item, output, folder, stop, hear, maker.key in _gentle())
        except CardLost:
            self._stop_check(stop)
            if maker.key in _gentle():
                raise
            time.sleep(3)                                        # the driver starts again
            self._make_other(maker, item, output, folder, stop, hear, True)
            _gentle(maker.key)
            return None

    def _make_other(self, maker, item, output, folder, stop, hear, gentle):
        with self.lock:
            self._keep_open_chat()
            self.unload()
            self.make_room()
            self.check_free()
            hear("Loading the model", 0)
            processor = maker.on_processor() or maker.crowded()
            if processor or not monitor.own_card():
                self._wait_for_memory(maker.needs(processor), f"Making {maker.noun if maker.key == 'music' else 'a ' + maker.noun}", stop)
            what = "music" if maker.key == "music" else maker.noun
            started, job, lines = time.monotonic(), Job(), []
            self.job, self.name = job, what
            self.process = self._start(job, maker.ask(item, output, folder, processor), f"the program that makes {maker.noun if maker.key == 'music' else 'a ' + maker.noun}", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=folder, creationflags=NO_WINDOW,
                                     env={**os.environ, "TEMP": str(folder), "TMP": str(folder), **({"GGML_VK_MAX_NODES_PER_SUBMIT": "1"} if gentle else {})})      # what it unpacks goes with the folder
            process = self.process

            def read():
                far = 0.0
                for raw in iter(process.stdout.readline, b""):
                    line = raw.decode("utf-8", "replace").strip()
                    lines.append(line)
                    if (found := maker.stage(line, far)) and found[1] >= far:      # never back again: some things are done twice
                        far = found[1]
                        hear(*found)
            try:
                reader = threading.Thread(target=read, daemon=True)
                reader.start()
                while process.poll() is None:
                    self._stop_check(stop)
                    if time.monotonic() - started > maker.limit:
                        raise ModelError(f"The {what} took too long, so it was stopped.")
                    if monitor.free_mb() < config.MIN_FREE_MB:
                        raise LowMemory(f"Memory ran out while making the {what}. Close other apps, then try again.", what, maker.needs(processor))
                    time.sleep(0.25)
                reader.join(3)
                if process.returncode or not output.exists():
                    problems = [line for line in lines if re.search(r"error|fail", line, re.I)]
                    if CARD_LOST.search("\n".join(lines)):
                        raise CardLost(f"The graphics card stopped while it made the {what}, also in small portions. Close other programs, then try again.")
                    if NO_ROOM.search("\n".join(problems)):
                        raise LowMemory(f"There was too little memory for the {what}. Close other apps, then try again.", what, *((0, "VRAM") if monitor.own_card() and not processor else (maker.needs(processor),)))
                    raise ModelError(f"The {what} could not be made. Try it once more, or a little differently.", " ".join(problems[-3:] or lines[-3:]))
            finally:
                job.kill()
                process.wait()
                reader.join(3)
                process.stdout.close()
                job.close()
                self.process = self.job = None
                (config.LOGS_DIR / f"{maker.key}.log").write_text("\n".join(lines), "utf-8")
                self.on_event("model", {"state": "empty", "model": None})


class CardLost(ModelError):
    """Windows or the driver reset the graphics card in the middle of the work."""


DECODES = re.compile(r"\bdecoding \d+ (?:video )?latent", re.I)
CARD_LOST = re.compile(r"device.?lost|waitSemaphores", re.I)


def _gentle(add=""):
    """The models that only work here in small portions."""
    file = config.DATA_DIR / "gentle.txt"
    known = set(file.read_text("utf-8").split()) if file.is_file() else set()
    if add and add not in known:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("\n".join(sorted(known | {add})), "utf-8")
    return known


def drawing(kind, prompt, output, width, height, seed, extra=(), start=None, mask=None, strength=None, seconds=0):
    """The command for sd-cli, and the size that it will have. start is a picture to change, or the first one of a video."""
    video = kind.makes == "video"
    grid = 32 if video else 64
    width, height = (max(256, min(1280, round(v / grid) * grid)) for v in (width, height))
    more = []
    if video:
        more += ["-M", "vid_gen", "--video-frames", str(kind.frames(seconds or kind.seconds[0])), "--fps", str(kind.fps)]
    if start and not video and kind.edit == "reference":
        more += ["-r", str(start)]
    elif start:
        more += ["-i", str(start)]
        if not video:
            more += ["--strength", f"{kind.strength if strength is None else strength:.2f}"]
            if mask:
                more += ["--mask", str(mask)]
    if not extra and (video or width * height > 640 * 640):      # MEASURED: 1024x1024 runs out of memory without both of these
        extra = [*(() if "--attn-type" in kind.flags else ("--attn-type", "diffusion=flash")), *(() if "--vae-tiling" in kind.flags else ("--vae-tiling",))]
    if not {"--params-backend", "--offload-to-cpu"} & set(kind.flags):
        extra = ["--params-backend", "disk", *extra]
    return [str(config.SD_CLI), *(str(part) for pair in kind.files for part in pair), "-p", prompt, *kind.flags, "--steps", str(kind.steps),
            "-W", str(width), "-H", str(height), "-s", str(seed), "-o", str(output), *more, "--disable-image-metadata", *extra], width, height


def rounds(kind, start=None, strength=None):
    """How many steps sd-cli may say that it takes: fewer when it paints over a picture, and a second kind of step in some video models."""
    totals = {kind.steps}
    if start and kind.makes == "picture" and kind.edit == "start":
        part = kind.steps * (kind.strength if strength is None else strength)
        totals |= {max(1, int(part)), int(part) + 1}
    if "--high-noise-steps" in kind.flags:
        extra = int(kind.flags[kind.flags.index("--high-noise-steps") + 1])
        totals |= {extra, kind.steps + extra} if extra > 0 else set(range(1, kind.steps + 1))
    return totals


def picture(path):
    """A picture as part of a message, for models that can see."""
    kind = "jpeg" if str(path).lower().endswith((".jpg", ".jpeg")) else "png"
    data = base64.b64encode(Path(path).read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:image/{kind};base64,{data}"}}
