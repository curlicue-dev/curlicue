"""What Chat, Image and private mode share: one model that answers in the background while the window shows every word."""
import threading
import time

import config
from harness import effort
from harness.files import CommandError
from harness.models import ModelError, ModelManager, Stopped

AGENT_BUSY = ("understanding", "planning", "working", "finishing")


class QuietModels(ModelManager):
    """The same model manager, but it leaves no logs and saves no conversations on disk."""
    quiet = True

    def __init__(self, on_event, catalogue):
        super().__init__(on_event)
        self.catalogue = catalogue


class Room:
    kind = ""                                                    # the name of its messages to the window
    system = ""                                                  # said to the model before the conversation

    def __init__(self, tell=lambda message: None, agent=None, catalogue=None):
        self.tell, self.agent, self.others = tell, agent, []     # others: rooms that must give their memory back first
        self.models = QuietModels(self._from_model, catalogue or {})
        self.entries = []
        self.meter = {"phase": "loading", "part": 0}             # how far the work is, for the picture that the window shows meanwhile
        self.working, self.status, self.visit = False, "", 0     # visit goes up when the conversation is wiped, so that late answers are dropped
        self.stop, self.lock, self.thread = threading.Event(), threading.RLock(), None

    def _show(self, **data):
        self.tell({"type": self.kind, **data})

    def _from_model(self, kind, data):
        if kind == "stream":
            if self.entries and self.entries[-1]["who"] == "model":
                part = "text" if data["part"] == "reply" else "thinking"
                self.entries[-1][part] = self.entries[-1].get(part, "") + data["text"]
                self._show(part=part, text=data["text"])
        elif kind == "speed" and data.get("done") and self.entries and data["speed"]:
            self.entries[-1]["speed"] = data["speed"]
        elif kind == "model" and data["state"] in ("loading", "drawing"):
            self.status = f"Drawing, step {data['step']} of {data['steps']}" if data["state"] == "drawing" else "Loading the model"
            self.meter = ({"phase": "drawing", "step": data["step"], "steps": data["steps"]} if data["state"] == "drawing"
                          else {"phase": "loading", "part": round(data.get("progress") or 0, 2)})
            self._show(status=self.status, meter=self.meter)

    def check_free(self):
        job = self.agent.current() if self.agent else None
        if job and job["state"] in AGENT_BUSY:
            raise CommandError("The agent is working on a job, and only one model fits in memory. Pause the job first.")
        if self.working or any(room.working for room in self.others):
            raise CommandError("A model is still busy. Press Stop first.")

    def _begin(self, work, *details):
        """Call this with the lock held, after adding the user's words and an empty answer to entries."""
        self.working, self.status, self.stop, self.meter = True, "Starting", threading.Event(), {"phase": "loading", "part": 0}
        self.thread = threading.Thread(target=self._run, args=(self.visit, self.stop, work, details), daemon=True)
        self.thread.start()

    def _run(self, visit, stop, work, details):
        note = ""
        try:
            for room in self.others:
                room.models.unload()                             # only one model fits
            if self.agent:
                self.agent.models.unload()
            work(visit, stop, *details)
        except Stopped:
            note = "Stopped."
        except (ModelError, OSError) as error:
            note = str(error)
        finally:
            with self.lock:
                if visit == self.visit:
                    self.working, self.status = False, ""
                    if note:
                        self._note(note)
                    self._finished()
            self._show(changed=True)

    def _finished(self):
        pass

    def _note(self, text):
        if self.entries:
            self.entries[-1]["note"] = text

    def _talk(self, visit, stop, model, thinking):
        self.models.load(model, stop=stop)
        with self.lock:
            if visit != self.visit:
                return
            self.status, self.meter = "Writing", {"phase": "writing", "part": 0}
            messages = self._messages(self.entries[:-1], model)
        self._show(status="Writing", meter=self.meter)
        messages, options = self._prepared(messages, bool(thinking)), self.models.catalogue[model]
        level = effort.asked(thinking, options)
        if level.get("budget", 0) > options.thinks:              # long thinking may not push the answer out of the memory
            left = options.context - self.models.count_tokens(messages, True) - config.REPLY_ROOM.get(model, 4096)
            level["budget"] = max(options.thinks, min(level["budget"], left))
        return self.models.chat(messages, thinking=bool(thinking), stop=stop, **level)

    def _prepared(self, messages, thinking):
        """A chance to change what is sent."""
        return messages

    def _messages(self, entries, model, room=None):
        """The conversation as the model wants it: the two sides take turns, and the oldest part goes when it gets too long."""
        sees, turns = self.models.catalogue[model].mmproj is not None, []
        for e in entries:
            role = "user" if e["who"] == "you" else "assistant"
            image = e.get("image") if sees else None
            files = [f"File {f['name']}:\n```\n{f['text']}\n```" for f in e.get("files", [])]
            if not e.get("text") and not image and not files:
                continue
            if not turns or turns[-1][0] != role:
                turns.append((role, [], []))
            turns[-1][1].extend([*files, f"This chat goes on from an earlier one. A summary of that:\n{e['text']}" if e.get("summary") else e.get("text", "")])
            if image:
                turns[-1][2].append(image)
        room = room or self.models.catalogue[model].context * 2  # letters
        size = lambda turn: sum(map(len, turn[1])) + 4000 * len(turn[2])
        while len(turns) > 1 and sum(map(size, turns)) > room:
            turns.pop(0)
        while len(turns) > 1 and turns[0][0] == "assistant":
            turns.pop(0)
        messages = [{"role": "system", "content": self.system}] if self.system else []
        for role, texts, images in turns:
            text = "\n\n".join(t for t in texts if t)
            messages.append({"role": role, "content": [{"type": "image_url", "image_url": {"url": i}} for i in images] + [{"type": "text", "text": text or "What is in this picture?"}] if images else text})
        return messages

    # ------------------------------------------------------------ ending
    def halt(self):
        self.stop.set()

    def release(self):
        """The agent needs the memory."""
        self.stop.set()
        self.models.unload()

    def _join(self, seconds=30):
        thread = self.thread
        if thread and thread is not threading.current_thread():
            thread.join(seconds)
        return not thread or not thread.is_alive()
