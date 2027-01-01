"""Lets other programs on this computer use the models: an address that looks like the server of OpenAI, as many programs expect it.

Off until the user switches it on. It listens on this computer only, asks for a key, and turns web pages away: a browser says where a request
comes from, and nothing that says so gets in. Requests wait in the same line as Chat, Image and the rest, so one model at a time stays in memory.
What is asked and answered here is neither shown nor saved.
"""
import contextlib
import http.client
import http.server
import json
import secrets
import select
import socket
import threading
import time

import config
from harness.files import CommandError
from harness.models import ModelError, Stopped
from harness.room import Room

PORT = 8099                          # the same each time, because it is typed into other programs
MOST, WAITING = 60_000_000, 8        # letters in a request, and how many may stand in line
# What a program may set. Everything else is left out: the program that runs models knows wishes that are not for guests
MAY = ("messages", "stream", "stream_options", "temperature", "top_p", "top_k", "min_p", "stop", "max_tokens", "max_completion_tokens", "tools", "tool_choice", "parallel_tool_calls",
       "response_format", "seed", "presence_penalty", "frequency_penalty", "repeat_penalty", "chat_template_kwargs", "reasoning_effort")


def lendable():
    """{key: model}: what other programs are offered."""
    return {k: m for k, m in config.MODELS.items() if m.chat_about and not m.engine and not m.trial and m.path.exists()}


def checked(wish):
    """Only what may be set, and pictures only as they are: an address would be fetched by the model's program, and could be a file of the user."""
    if not isinstance(wish, dict) or not isinstance(wish.get("messages"), list) or not wish["messages"]:
        raise ValueError("There are no messages in it.")
    for message in wish["messages"]:
        if not isinstance(message, dict):
            raise ValueError("A message is not what it should be.")
        for part in message["content"] if isinstance(message.get("content"), list) else ():
            if not isinstance(part, dict) or part.get("type") not in ("text", "image_url"):
                raise ValueError("Only text and pictures can be read.")
            if part["type"] == "image_url":
                picture = part.get("image_url")
                address = picture.get("url") if isinstance(picture, dict) else picture
                if not isinstance(address, str) or not address.startswith("data:image/"):
                    raise ValueError("Send the picture itself, as data:image/..., and not an address.")
    asked = {k: wish[k] for k in MAY if k in wish}
    effort, own = asked.pop("reasoning_effort", None), asked.get("chat_template_kwargs")
    # MEASURED: a model that thinks used up a small max_tokens with its thoughts, and the program got an empty answer. So it only thinks when it is asked to
    asked["chat_template_kwargs"] = {"enable_thinking": effort not in (None, "none", "minimal"), **({"reasoning_effort": effort} if effort in ("low", "medium", "high") else {}), **(own if isinstance(own, dict) else {})}
    return asked


class _Door(http.server.ThreadingHTTPServer):
    daemon_threads, allow_reuse_address = True, False

    def __init__(self, room, port):
        super().__init__((config.HOST, port), _Guest)
        self.room = room
        threading.Thread(target=self.serve_forever, args=(0.2,), daemon=True).start()

    def handle_error(self, *_):
        pass                                                     # it went away in the middle


class _Guest(http.server.BaseHTTPRequestHandler):
    server: _Door
    timeout = 60

    def log_message(self, *_):
        pass

    def begin(self, status, kind, size=None):
        self.begun = True
        self.send_response(status)
        self.send_header("Content-Type", kind)
        if size is not None:
            self.send_header("Content-Length", str(size))
        self.send_header("Connection", "close")
        self.end_headers()

    def say(self, status, what):
        data = json.dumps(what if isinstance(what, dict) else {"error": {"message": what, "type": "curlicue"}}).encode()
        self.begin(status, "application/json", len(data))
        self.wfile.write(data)

    def refused(self):
        port, said = self.server.server_address[1], self.headers.get("Authorization", "").encode()
        if self.headers.get("Host") not in (f"{config.HOST}:{port}", f"localhost:{port}") or self.headers.get("Origin") is not None:
            return "Web pages are not let in."
        return "" if secrets.compare_digest(said, f"Bearer {self.server.room.key}".encode()) else "The key is wrong. Copy it in Curlicue, under Settings."

    def gone(self):
        """Did the other side hang up?"""
        try:
            ready, _, _ = select.select([self.connection], [], [], 0)
            return bool(ready) and not self.connection.recv(1, socket.MSG_PEEK)
        except OSError:
            return True

    def do_GET(self):
        if why := self.refused():
            return self.say(401, why)
        if self.path.split("?")[0].rstrip("/") != "/v1/models":
            return self.say(404, "There is nothing here. Models are at /v1/models, and chats at /v1/chat/completions.")
        self.say(200, {"object": "list", "data": [{"id": k, "object": "model", "created": 0, "owned_by": "curlicue", "name": m.name, "context_length": m.context} for k, m in lendable().items()]})

    def do_POST(self):
        self.begun = False
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MOST:
            return self.say(413, "That is too long.")
        body = self.rfile.read(length)                           # read before it is refused: Windows loses the answer otherwise
        if why := self.refused():
            return self.say(401, why)
        if self.path.split("?")[0].rstrip("/") != "/v1/chat/completions":
            return self.say(404, "There is nothing here. Chats are at /v1/chat/completions.")
        try:
            wish = json.loads(body)
            asked, wish = str(wish.get("model", "")) if isinstance(wish, dict) else "", checked(wish)
        except ValueError as error:
            return self.say(400, str(error) if not isinstance(error, json.JSONDecodeError) else "That was not JSON.")
        try:
            self.server.room.serve(self, asked, wish)
        except (CommandError, Stopped, ModelError, OSError, http.client.HTTPException) as error:
            if not self.begun:
                with contextlib.suppress(OSError):
                    self.say(503, str(error) or "It was stopped.")


class Lend(Room):
    kind = "lend"

    def __init__(self, tell=lambda message: None, agent=None, file=None, port=PORT):
        super().__init__(tell, agent, config.MODELS)
        self.file, self.port, self.door, self.problem, self.key = file or config.DATA_DIR / "lend.json", port, None, "", ""
        self.served, self.last = 0, 0                            # answers since Curlicue was opened, and when the last one was

    # ------------------------------------------------------------ the switch
    def _kept(self):
        try:
            found = json.loads(self.file.read_text("utf-8"))
            return found if isinstance(found, dict) else {}
        except (OSError, ValueError):
            return {}

    def _keep(self, **new):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        fresh = self.file.with_suffix(".new")
        fresh.write_text(json.dumps({**self._kept(), **new}), "utf-8")
        fresh.replace(self.file)

    def wake(self):
        """When Curlicue opens: as it was left."""
        if self._kept().get("on"):
            with contextlib.suppress(CommandError):
                self.switch(True)

    def switch(self, on):
        with self.lock:
            if on and not self.door:
                self.key = self._kept().get("key") or "curlicue-" + secrets.token_urlsafe(24)
                try:
                    self.door, self.problem = _Door(self, self.port), ""
                except OSError:
                    self.problem = f"Another program uses the address that this needs ({config.HOST}:{self.port}). Close it, then switch this on again."
                    raise CommandError(self.problem) from None
            elif not on:
                self._shut()
            self._keep(on=bool(on), **({"key": self.key} if self.key else {}))
        self._show(changed=True)

    def new_key(self):
        """Programs with the old one are turned away from now on."""
        with self.lock:
            self.key = "curlicue-" + secrets.token_urlsafe(24)
            self._keep(key=self.key)

    def _shut(self):
        door, self.door = self.door, None
        self.queue.clear()
        self.halt()
        if door:
            threading.Thread(target=lambda: (door.shutdown(), door.server_close()), daemon=True).start()

    def close(self):
        self.closing = True
        self._shut()
        self.models.unload()

    def view(self):
        return {"on": bool(self.door), "address": f"http://{config.HOST}:{self.port}/v1", "key": self.key or self._kept().get("key", ""), "problem": self.problem, "served": self.served, "last": self.last,
                "models": [{"key": k, "name": m.name} for k, m in lendable().items()]}

    # ------------------------------------------------------------ an answer
    def serve(self, guest, asked, wish):
        """Waits until it is its turn, and stays until the answer is written."""
        offered = lendable()
        if not offered:
            raise CommandError("There is no model yet. Get one in Curlicue, under Models.")
        name = asked.strip().lower()
        loaded = next((r.models.key for r in (self, *self.others) if getattr(r.models, "key", None) in offered), None)
        model = next((k for k, m in offered.items() if name in (k.lower(), m.name.lower())), None) or loaded or next(iter(offered))      # many programs send a name of their own
        item = {"key": secrets.token_hex(6), "prompt": f"For another program, with {offered[model].name}", "model": model, "wish": wish, "guest": guest, "done": threading.Event(), "error": None}
        with self.lock:
            if not self.door or self.closing:
                raise CommandError("This is switched off in Curlicue.")
            if len(self.queue) >= WAITING:
                raise CommandError("Too many requests are waiting already.")
            self._line_up(item)
        self._show(changed=True)
        while not item["done"].wait(0.25):
            if item in self.queue and guest.gone():              # nobody waits for it any more
                self.unqueue(item["key"])
                return
            if item not in self.queue and not item.get("begun") or not self.door and not item.get("begun"):
                time.sleep(0.3)                                  # taken out of the line in the window, or just about to begin
                if not item.get("begun"):
                    raise CommandError("It was taken out of the line in Curlicue.")
        if item["error"]:
            raise item["error"]

    def _serve(self, item):
        item["begun"] = True
        self._begin(self._answer, item)

    def _answer(self, visit, stop, item):
        guest = item["guest"]
        try:
            self.models.load(item["model"], stop=stop)
            self.status, self.meter = "Writing for another program", {"phase": "writing", "part": 0}
            self._show(status=self.status, meter=self.meter)
            connection, answer = self.models._post("/v1/chat/completions", {**self.models.catalogue[item["model"]].sampling, **item["wish"]}, timeout=1800)
            try:
                guest.begin(answer.status, answer.getheader("Content-Type", "application/json"))
                while piece := answer.read1(65536):
                    if stop.is_set():
                        break                                    # the connection is cut, and the model stops writing
                    guest.wfile.write(piece)
                    guest.wfile.flush()
            finally:
                connection.close()
            self.served, self.last = self.served + 1, time.time()
        except (Stopped, ModelError, CommandError, OSError, http.client.HTTPException) as error:
            item["error"] = error if not isinstance(error, (OSError, http.client.HTTPException)) else ModelError("The answer broke off.")
            if isinstance(error, (Stopped, ModelError)):
                raise
        finally:
            item["done"].set()
