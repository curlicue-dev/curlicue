"""What Chat, Image and private mode share: one model that answers in the background while the window shows every word."""
import contextlib
import json
import threading
import time

import config
from harness import effort, extras, files, reading, report, speeds
from harness.files import CommandError
from harness.models import LowMemory, ModelError, ModelManager, Stopped

AGENT_BUSY = ("understanding", "planning", "working", "finishing")
TURN = threading.RLock()                                         # only one of those that wait may begin at a time. Taken before the lock of a room, never after it


class QuietModels(ModelManager):
    """The same model manager, but it leaves no logs and saves no conversations on disk."""
    quiet = True

    def __init__(self, on_event, catalogue):
        super().__init__(on_event)
        self.catalogue = catalogue


LOOK = ("Describe this picture for somebody who cannot see it and has to answer a question about it. Say what it is, what is on it and where, with the colours, numbers and details that matter. "
        "Write down all text in it word for word, and tables row by row. Do not answer the question yourself.")


def pictures_of(entry):
    """All pictures of a message. The first has a place of its own, because it was once the only one."""
    return [p for p in (entry.get("image"), *entry.get("images", ())) if p]


def with_pictures(images):
    """The other way round: what a message holds."""
    return {**({"image": images[0]} if images else {}), **({"images": list(images[1:])} if len(images) > 1 else {})}


def eyes():
    """The models that can describe a picture for one that cannot see."""
    return [k for k, m in config.MODELS.items() if m.mmproj and m.chat_about and m.path.exists() and m.mmproj.exists()]


FAILED = ("note", "help", "detail")     # what an answer has that did not work


class Room:
    kind = ""                                                    # the name of its messages to the window
    told = True                                                  # a problem may stand in a report (harness/report.py)
    system = ""                                                  # said to the model before the conversation

    AGAIN = 5                                                    # seconds until a chat that could not be saved is tried once more

    def __init__(self, tell=lambda message: None, agent=None, catalogue=None):
        self.tell, self.agent, self.others = tell, agent, []     # others: rooms that must give their memory back first
        self.models = QuietModels(self._from_model, catalogue or {})
        self.wanted_eye, self.aside = lambda: "", False          # which model describes pictures, by the settings. aside: it does so now, and that is no answer
        self.tools = ()                                          # what the user switched on for the answer that is being written: extras.TOOLS
        self.entries = []
        self.passages = ""                                       # what was read in long files for the question that is being answered
        self.meter = {"phase": "loading", "part": 0}             # how far the work is, for the picture that the window shows meanwhile
        self.unsaved, self.saver = {}, None                      # {id: chat} that wait for room on the drive
        self.working, self.status, self.visit = False, "", 0     # visit goes up when the conversation is wiped, so that late answers are dropped
        self.stop, self.lock, self.thread = threading.Event(), threading.RLock(), None
        self.taken = None                                        # messages that were just deleted, for Undo: (chat, all as they were, how it was left)
        self.how = ""                                            # how the last work ended: ready, stopped or failed
        self.queue, self.runner, self.closing = [], None, False  # what waits for its turn: {"key", "since", ...}
        self.short = None                                        # the work that ran out of memory, to do it again when there is room: (work, details)

    def _show(self, **data):
        self.tell({"type": self.kind, **data})

    def _from_model(self, kind, data):
        if self.aside and kind != "model":
            return
        if kind == "stream":
            if self.entries and self.entries[-1]["who"] == "model":
                part = "text" if data["part"] == "reply" else "thinking"
                self.entries[-1][part] = self.entries[-1].get(part, "") + data["text"]
                self._show(part=part, text=data["text"])
        elif kind == "speed" and data.get("done") and self.entries and data["speed"]:
            self.entries[-1]["speed"] = data["speed"]
        elif kind == "model" and data["state"] == "finishing":
            self.status, self.meter = "Finishing", {"phase": "finishing", "step": data["steps"], "steps": data["steps"], **({"left": data["left"]} if "left" in data else {})}
            self._show(status=self.status, meter=self.meter)
        elif kind == "model" and data["state"] in ("loading", "drawing"):
            self.status = f"Drawing, step {data['step']} of {data['steps']}" if data["state"] == "drawing" else "Loading the model"
            self.meter = ({"phase": "drawing", "step": data["step"], "steps": data["steps"], **({"after": data["after"]} if "after" in data else {})} if data["state"] == "drawing"
                          else {"phase": "loading", "part": round(data.get("progress") or 0, 2), **({"left": data["left"]} if "left" in data else {})})
            self._show(status=self.status, meter=self.meter)

    def check_free(self):
        job = self.agent.current() if self.agent else None
        if job and job["state"] in AGENT_BUSY:
            raise CommandError("The agent is working on a job, and only one model fits in memory. Pause the job first.")
        for room in self.others:
            room.step_aside()
        if self.working or any(room.working for room in self.others):
            raise CommandError("A model is still busy. Press Stop first.")

    # ------------------------------------------------------------ waiting for a turn
    def _line_up(self, item, at=None):
        """Call this with the lock held."""
        item.setdefault("since", time.time())
        self.queue.insert(len(self.queue) if at is None else at, item)
        if not self.runner or not self.runner.is_alive():
            self.runner = threading.Thread(target=self._serve_queue, daemon=True)
            self.runner.start()

    def _serve_queue(self):
        """Starts the next one as soon as the model is free: also after the work of another room, or a job of the agent."""
        while True:
            with TURN, self.lock:
                if not self.queue or self.closing:
                    self.runner = None
                    return
                if not any(q["since"] < self.queue[0]["since"] for room in self.others for q in list(room.queue)):
                    try:
                        self.check_free()
                    except CommandError:
                        pass
                    else:
                        try:
                            self._serve(self.queue.pop(0))
                        except Exception as error:               # FOUND: one that could not begin stopped the line for good, and the others waited for ever
                            report.remember(type(self).__name__.removesuffix("Room"), "The next in the line could not begin.", repr(error))
            time.sleep(0.2)

    def _serve(self, item):
        """Begins with one that waited. Called with the lock held."""
        raise NotImplementedError

    def unqueue(self, key):
        """Takes one out of the line. Answers (where it stood, what it was), or None."""
        with self.lock:
            at = next((i for i, q in enumerate(self.queue) if q["key"] == key), None)
            gone = None if at is None else (at, self.queue.pop(at))
        self._show(changed=True)
        return gone

    def requeue(self, at, item):
        with self.lock:
            self._line_up(item, min(at, len(self.queue)))
        self._show(changed=True)

    def _begin(self, work, *details):
        """Call this with the lock held, after adding the user's words and an empty answer to entries."""
        self.working, self.status, self.stop, self.meter, self.short = True, "Starting", threading.Event(), {"phase": "loading", "part": 0}, None
        self.thread = threading.Thread(target=self._run, args=(self.visit, self.stop, work, details), daemon=True)
        self.thread.start()

    def _run(self, visit, stop, work, details):
        note, full, why = "", None, {}
        try:
            for room in self.others:
                room.models.unload()                             # only one model fits
            if self.agent:
                self.agent.models.unload()
            work(visit, stop, *details)
        except Stopped:
            note = "Stopped."
        except LowMemory as error:
            note, full = str(error).replace("then press Resume", "then try again"), error      # only the agent has a Resume button
            why = {"help": ["again", "models"]}
        except ModelError as error:
            note, why = str(error).replace("then press Resume", "then try again"), {"help": list(error.help), "detail": error.detail}
        except OSError as error:
            note, why = "The drive is full. Delete something big, then try again." if files.full(error) else "Something on this computer got in the way.", {"help": ["again"], "detail": str(error)[:500]}
        except CommandError as error:
            note = str(error)
        except Exception as error:                               # FOUND by a made-up model that answers nonsense: the work just ended, and nobody was told
            note, why = "Something in Curlicue broke in the middle of this. Try it again.", {"help": ["again"], "detail": repr(error)[:500]}
        finally:
            with self.lock:
                if visit == self.visit:
                    self.how = "stopped" if note == "Stopped." else "failed" if note else "ready"
                    self.working, self.status = False, ""
                    if note:
                        self._note(note)
                        self._why({k: v for k, v in why.items() if v})
                        if note != "Stopped." and self.told:
                            report.remember(type(self).__name__.removesuffix("Room"), note, why.get("detail", ""))
                    try:
                        self._finished()
                    except OSError as error:                     # FOUND: the drive was full when an answer was done. The window said "working" for ever, and the answer was lost
                        self.how = "failed"
                        self._unsaved(error)
                    self.short = (work, details) if full else None
                else:
                    full = None
            self._show(changed=True)
            if full and full.name:                               # the window offers to close some apps
                self.tell({"type": "low-memory", "model": full.name, "needs": full.needs, "kind": full.kind, "room": self.kind})

    def try_again(self):
        """Does the work once more that ran out of memory."""
        with self.lock:
            if not self.short:
                raise CommandError("There is room now. Send it once more.")
            self.check_free()
            work, details = self.short
            self._clear(work)
            self._begin(work, *details)
        self._show(changed=True)

    def _clear(self, work):
        """Takes away what the failed try left behind."""
        last = self.entries[-1] if self.entries else {}
        for name in FAILED:
            last.pop(name, None)
        if work in (getattr(self, "_reply", None), self._talk) and last.get("who") == "model":
            last["text"] = ""
            last.pop("thinking", None)
            last.pop("calls", None)

    def _finished(self):
        pass

    def _unsaved(self, error):
        """What could not be saved stays in the memory, and is saved as soon as there is room."""
        if chat := self._whole():
            self._hold(chat, error)

    NOT_YET = "This is not saved yet"

    def _hold(self, chat, error):
        note = f"{self.NOT_YET}, because " + ("the drive is full" if files.full(error) else "its file cannot be written") + ". Leave Curlicue open and make some room: then it is saved by itself."
        if chat["entries"]:
            chat["entries"][-1]["note"] = note
        self.unsaved[chat["id"]] = json.loads(json.dumps(chat))      # its own copy: a later change that does not work either must not get in
        if not self.saver or not self.saver.is_alive():
            self.saver = threading.Thread(target=self._save_later, daemon=True)
            self.saver.start()

    def _whole(self):
        """The open chat as it goes into its file. None: this section has no such files."""

    def _write(self, chat):
        """Puts a chat into its file."""

    def _store(self, chat, write):
        """Saves a chat, and takes back what was said about it when that did not work before."""
        said = [(e, e.pop("note")) for entry in chat["entries"] for e in (entry, *entry.get("others", ())) if str(e.get("note", "")).startswith(self.NOT_YET)]
        try:
            write()
        except OSError:
            for entry, note in said:
                entry["note"] = note
            raise
        self.unsaved.pop(chat["id"], None)

    def _save_later(self):
        while self.unsaved:
            time.sleep(self.AGAIN)
            with self.lock:
                for chat in list(self.unsaved.values()):
                    with contextlib.suppress(OSError):
                        self._write(chat)
                        if (self._whole() or {}).get("id") == chat["id"]:
                            for entry in self.entries:
                                if str(entry.get("note", "")).startswith(self.NOT_YET):
                                    del entry["note"]
                left = bool(self.unsaved)
            if not left:
                self._show(changed=True)

    def _note(self, text):
        if self.entries:
            self.entries[-1]["note"] = text

    def _why(self, why):
        """Which buttons help, and what the program said: beside the note."""
        if self.entries:
            self.entries[-1].update(why)

    def eye(self):
        found = eyes()
        wanted = self.wanted_eye()
        return wanted if wanted in found else config.EYES if config.EYES in found else found[0] if found else ""

    def _see(self, visit, stop, model):
        """Pictures for a model that cannot see: another one describes them first. That is kept with the message, so it happens once."""
        if self.models.catalogue[model].mmproj:
            return
        todo = [e for e in self.entries if e["who"] == "you" and pictures_of(e) and not e.get("seen")][-4:]
        eye = self.eye() if todo else ""
        if not eye:
            return
        name = self.models.catalogue[eye].name
        self.models.load(eye, stop=stop)
        self.aside, count, done = True, sum(len(pictures_of(e)) for e in todo), 0
        try:
            for entry in todo:
                told = []
                for picture in pictures_of(entry):
                    self.status, self.meter = f"{name} describes the picture" + (f" ({done + 1} of {count})" if count > 1 else ""), {"phase": "looking", "part": (done + 0.3) / count}
                    self._show(status=self.status, meter=self.meter)
                    ask = LOOK + (f"\n\nThe question will be: {entry['text'][:1500]}" if entry.get("text") else "")
                    told.append(self.models.chat([{"role": "user", "content": [{"type": "image_url", "image_url": {"url": picture}}, {"type": "text", "text": ask}]}], max_tokens=900, stop=stop).text.strip())
                    done += 1
                with self.lock:
                    if visit != self.visit:
                        return
                    entry["seen"] = {"by": name, "told": told}
        finally:
            self.aside = False

    def _talk(self, visit, stop, model, thinking):
        self._see(visit, stop, model)
        self.models.load(model, stop=stop)
        self._read(stop, model)
        with self.lock:
            if visit != self.visit:
                return
            self.status, self.meter = "Writing", {"phase": "writing", "part": 0}
            messages = self._messages(self.entries[:-1], model)
        self._show(status="Writing", meter=self.meter)
        messages, options = self._prepared(messages, bool(thinking)), self.models.catalogue[model]
        level = effort.asked(thinking, options)
        least, used = config.REPLY_ROOM.get(model, 4096), self.models.count_tokens(messages, True)
        if level.get("budget", 0) > options.thinks:              # long thinking may not push the answer out of the memory
            level["budget"] = max(options.thinks, min(level["budget"], options.context - used - least))
        thoughts = (level.get("budget") or options.thinks) if thinking else 0
        # MEASURED: a small model with 1,024 tokens for its answer broke off in the middle of a page. Here everything that is left may be used
        reply = self._converse(messages, bool(thinking), stop, lambda used: max(least, options.context - used - thoughts - 100), used, level)
        if getattr(reply, "finish", "") == "length":
            with self.lock:
                if visit == self.visit:
                    self._note("The answer stops here, because this chat fills the whole memory of the model." + (" Compact it to go on." if self.kind == "talk" else ""))
        elif getattr(reply, "finish", "") == "loop":             # FOUND: it was stopped without a word, and a driver that makes a model write only @@@@ looked like a broken Curlicue
            one_sign = len(set("".join((reply.text or reply.thinking)[-600:].split()))) < 4
            with self.lock:
                if visit == self.visit:
                    self._note("The model writes the same sign again and again. If it does that with every question, it does not work with your graphics card: update the driver of the card, or choose another model."
                               if one_sign else "The model said the same thing again and again, so Curlicue stopped it. Ask again, or in other words.")
        if self.kind == "talk":                                  # private mode writes nothing down
            speeds.note(model, getattr(reply, "thought_speed", 0))
        return reply

    def _converse(self, messages, thinking, stop, room, used, level):
        """room(used): how long the answer may be."""
        return self.models.chat(messages, thinking=thinking, stop=stop, max_tokens=room(used), **level)

    def _prepared(self, messages, thinking):
        """A chance to change what is sent."""
        return self._before_question(messages, [self.passages] if self.passages else [])

    @staticmethod
    def _before_question(messages, extra):
        if extra:
            last, extra = messages[-1], "\n\n---\n\n".join(extra)
            if isinstance(last["content"], str):
                last["content"] = f"{extra}\n\n---\n\nThe message of the user:\n{last['content']}"
            else:
                last["content"].insert(0, {"type": "text", "text": extra})
        return messages

    # ------------------------------------------------------------ long files
    @staticmethod
    def mark_long(files, tokens, room):
        """Files that would fill the memory of the model are read in passages. tokens: what is in the chat already."""
        size = sum(len(f["text"]) for f in files) // 3           # MEASURED: 2.9 to 4 letters for each token
        for f in files:
            if tokens + size > room * 0.7 and len(f["text"]) > 3 * reading.PIECE:
                f["long"] = True

    def _ask_aside(self, prompt, stop, **options):
        self.aside = True
        try:
            return self.models.chat([{"role": "user", "content": prompt}], temperature=0.1, stop=stop, **options).text
        finally:
            self.aside = False

    def _answers(self, passages, question, stop):
        """Whether the passages that were looked up are enough."""
        try:
            return json.loads(self._ask_aside(f"{passages}\n\n---\n\nTHE QUESTION\n{question}\n\nDo these passages of a longer document say the answer? answered is true only if it stands there. Reply in JSON.", stop, schema=reading.THERE, max_tokens=30))["answered"]
        except (ModelError, ValueError, KeyError):
            return True

    def _step(self, words, part=0):
        self.status, self.meter = words, {"phase": "reading", "part": part}
        self._show(status=words, meter=self.meter)

    def _read(self, stop, model):
        """Finds what matters for the question in the long files of this conversation."""
        self.passages, files = "", [f for e in self.entries for f in e.get("files", ()) if f.get("long")]
        if not files:
            return
        context = self.models.catalogue[model].context
        rest = context - config.REPLY_ROOM.get(model, 4096) - 700 - len(self.system + extras.teach(self.tools)) // 3
        letters = max(2500, min(60_000, int(rest * 0.6 * 3)))
        asked = [e.get("text", "") for e in self.entries if e["who"] == "you"]
        question, texts = asked[-1] if asked else "", [(f["name"], f["text"]) for f in files]
        # "Who has a spare?" means nothing without the question before it
        full = f"{question[:1500]}\n(Just before, they asked: {asked[-2][:300]})" if len(asked) > 1 and asked[-2].strip() else question[:1500]
        if not reading.whole(question):
            self._step("Looking in the file")
            try:
                found = json.loads(self._ask_aside(f"Somebody asks about a long document called {files[-1]['name']}. It begins like this:\n{files[-1]['text'][:500]}\n\nTHE QUESTION\n{full}\n\n"
                                                  "about: something else, only if the question has nothing to do with the document, such as thanks, small talk or general knowledge.\nwords: which words may stand in the passage that answers it? Give up to 12 single words in the language of the document: also other words for the same thing. Reply in JSON.", stop, schema=reading.WORDS, max_tokens=220))
                more, apart = found["words"], found["about"] != "document" and not reading.mentions("\n".join(text for _, text in texts), question)
            except (ModelError, ValueError, KeyError):
                more, apart = [], False
            wanted = [(question, 1), (" ".join(map(str, more)), 0.6), (" ".join(asked[-3:-1]), 0.25)]
            known = "\n\n".join(f"NOTES ON ALL OF {f['name']}\n{f['notes']}" for f in files if f.get("notes"))[:letters // 2]      # from an earlier summary
            chosen, count, fitted = reading.pick(texts, wanted, letters - len(known))
            passages, size = "\n\n".join(filter(None, [known, reading.written(texts, chosen)])), max(3000, (context - 1300) * 5 // 2)
            if apart:                                            # the passages go along all the same, in case that was a mistake. But it is no reason to read everything
                self.passages = "These passages of the files may or may not matter for the message. If it is about something else, answer without a word about them.\n\n" + passages
                return
            if fitted and self._answers(passages, full, stop):
                self.entries[-1]["read"] = {"parts": len(chosen), "of": count}
                self.passages = "The files are too long to read at once. These are the passages that fit the question, looked up just now, not the whole files. Answer from them.\n\n" + passages
                return
            # MEASURED: "Did anybody get hurt?" did not find "broke his left arm". Then everything is read, with the question in mind
            split, found = [(name, part) for name, text in texts for part in reading.parts(text, size)], []
            every, rated = len(split), reading.rate([part for _, part in split], wanted)
            split = [split[i] for i in sorted(sorted(range(every), key=lambda i: -rated[i])[:reading.PARTS])]
            for n, (name, part) in enumerate(split, 1):
                self._step(f"Reading {'all of it' if len(split) == every else 'what fits best'}: part {n} of {len(split)}", (n - 1) / len(split))
                told = self._ask_aside(f"This is a part of the document {name}.\n\n{part}\n\n---\n\nTHE QUESTION\n{full}\n\nCopy every sentence of this part that helps to answer the question, also when it uses other words for it. "
                                       "Write nothing else. If there is none, write only: NOTHING", stop, max_tokens=300).strip()
                if told and not told.upper().strip(" .*").startswith("NOTHING"):
                    found.append(f"[{name}, part {n}]\n{told}")
            self.entries[-1]["read"] = {"whole": True} if len(split) == every else {"parts": len(split), "of": every, "read": True}
            self.passages = (f"The files are too long to read at once, so you read {'all of them' if len(split) == every else 'the parts that fit best'} for this question. " + ("This is what you found. Answer from it, and say so if it does not answer the question.\n\n" + "\n\n".join(found)[:letters] if found
                             else "There was nothing in them that answers it. Say that, and do not guess."))
            return
        notes, size = [], max(3000, (context - 1300) * 5 // 2)
        for f in files:
            if not f.get("notes"):                               # they stay with the file: the next question about all of it needs no second reading
                split, found, began = reading.parts(f["text"], size), [], time.monotonic()
                # MEASURED: 18 long notes took a small model 8 minutes on a laptop, and then they were shortened. They are only as long as fits in the end
                long = max(100, min(400, letters // len(files) // len(split) // 4))
                for n, part in enumerate(split, 1):
                    self._step(f"Reading part {n} of {len(split)}" + reading.left(time.monotonic() - began, n - 1, len(split)), (n - 1) / len(split))
                    found.append(self._ask_aside(f"This is part {n} of {len(split)} of the document {f['name']}.\n\n{part}\n\n---\n\nWrite down what matters in this part, in short points: what happens or is said, with names, numbers and dates. "
                                                 f"At most {long // 2} words. Only what stands there, in the language of the document. No introduction.", stop, max_tokens=long).strip())
                f["notes"] = "\n".join(f"[part {n}]\n{text}" for n, text in enumerate(found, 1))
            notes.append(f"FILE {f['name']}\n{f['notes']}")
        notes = "\n\n".join(notes)
        if len(notes) > letters:                                 # many parts: the notes are shortened in the same way
            split, found = reading.parts(notes, size), []
            for n, part in enumerate(split, 1):
                self._step("Putting the notes together", (n - 1) / len(split))
                found.append(self._ask_aside(f"These are notes on a long document.\n\n{part}\n\n---\n\nKeep the most important points, in the same order, in at most {max(60, letters // len(split) // 8)} words. No introduction.", stop, max_tokens=max(120, letters // len(split) // 4)).strip())
            notes = "\n".join(found)[:letters]
        self.entries[-1]["read"] = {"whole": True}
        self.passages = "The files are too long to read at once, so you read all of them part by part and took these notes. Answer from them.\n\n" + notes

    def _messages(self, entries, model, room=None):
        """The conversation as the model wants it: the two sides take turns, and the oldest part goes when it gets too long."""
        sees, turns = self.models.catalogue[model].mmproj is not None, []
        for e in entries:
            role = "user" if e["who"] == "you" else "assistant"
            images = pictures_of(e) if sees else []
            seen = [] if sees else [f"A picture that the user added, as {e['seen']['by']} described it to you:\n{told}" for told in e["seen"]["told"]] if e.get("seen") else ["(The user added a picture here that you cannot see.)"] * len(pictures_of(e))
            files = [f"(The user added the long file {f['name']}. What matters in it for the last message is given there.)" if f.get("long") else f"File {f['name']}:\n```\n{f['text']}\n```" for f in e.get("files", [])]
            if not e.get("text") and not images and not files and not seen:
                continue
            if not turns or turns[-1][0] != role:
                turns.append((role, [], []))
            turns[-1][1].extend([*files, *seen, f"This chat goes on from an earlier one. A summary of that:\n{e['text']}" if e.get("summary") else e.get("text", "")])
            turns[-1][2].extend(images)
        room = room or self.models.catalogue[model].context * 2  # letters
        size = lambda turn: sum(map(len, turn[1])) + 4000 * len(turn[2])
        over, step, self.gone = sum(map(size, turns)) - room, self.models.catalogue[model].context // 2, []
        if over > 0:                                             # a whole piece at a time: if one old message went with each new one, the model would read everything again every time
            over = -(-over // step) * step
        while len(turns) > 1 and (over > 0 or self.gone and turns[0][0] == "assistant"):
            over -= size(turns[0])
            self.gone.append(turns.pop(0))
        while len(turns) > 1 and turns[0][0] == "assistant":
            turns.pop(0)
        system = self.system + extras.teach(self.tools)
        messages = [{"role": "system", "content": system.strip()}] if system.strip() else []
        for role, texts, images in turns:
            text = "\n\n".join(t for t in texts if t)
            messages.append({"role": role, "content": [{"type": "image_url", "image_url": {"url": i}} for i in images] + [{"type": "text", "text": text or "What is in this picture?"}] if images else text})
        return messages

    def _fit(self, messages, limit, thinking, listed):
        """Leaves out the oldest answers of tools when the memory of the model gets full."""
        while (used := self.models.count_tokens(messages, thinking, tools=listed or None)) > limit:
            old = next((m for m in messages if m["role"] == "tool" and len(m["content"]) > 400), None)
            if not old or old is messages[-1]:
                if old:
                    old["content"] = old["content"][:max(300, len(old["content"]) // 2)] + "\n(The rest was cut off.)"
                    continue
                raise ModelError("This does not fit in the memory of the model any more. Start a new one, or take a model with a longer context.")
            old["content"] = old["content"][:200] + "\n(The rest was left out to save room.)"
        return used

    # ------------------------------------------------------------ deleting messages
    def _cut(self, name, entries, index, after):
        """Takes one message out, or with after also everything that follows it. Call this with the lock held."""
        index = int(index)
        if not 0 <= index < len(entries):
            raise CommandError("That message is gone.")
        before = json.loads(json.dumps(entries))
        del entries[index:len(entries) if after else index + 1]
        for e in entries[index:]:
            e.pop("context", None)                               # the size was counted with what is gone now
        self.taken, self.short = (name, before, self._shape(entries)), None

    def _uncut(self, name, entries):
        if not self.taken or self.taken[0] != name or self.taken[2] != self._shape(entries):
            raise CommandError("The chat went on since then, so that cannot be undone.")
        entries[:], self.taken = self.taken[1], None

    @staticmethod
    def _shape(entries):
        return [(e["who"], e.get("text", "")) for e in entries]

    # ------------------------------------------------------------ ending
    def halt(self):
        self.stop.set()

    def step_aside(self):
        """Another room wants the model. Only planned tasks give way: they can begin again later."""

    def release(self):
        """The agent needs the memory."""
        self.stop.set()
        self.models.unload()

    def _join(self, seconds=30):
        thread = self.thread
        if thread and thread is not threading.current_thread():
            thread.join(seconds)
        return not thread or not thread.is_alive()
