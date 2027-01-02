"""The control centre's web server. The security checks are in local_site.py."""
import base64
import binascii
import json
import mimetypes
import os
import queue
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

import config
import uninstall
from harness import contexts, devices, documents, environments, extras, helpers, ideas, leaving, make_room, maps, monitor, newcomers, news, notes, report, scheduler, share, speech, speeds, strata, survey, taskbar, timers, trust, tryout, voice
from harness.anywhere import Anywhere
from harness.folders import Folders
from harness.lend import Lend
from harness.tryout import Tryout
from harness.copilot import CopilotKey
from harness.coder import Coder
from harness.computer import Computer
from harness.connectors import Connectors
from harness.easel import KINDS, ImageRoom
from harness.files import CommandError, Workspace, check_project_folder, inside, real, sweep, read as read_file
from harness.local_site import LocalHandler, LocalSite
from harness.phone import Phone
from harness.private import PrivateRoom
from harness.saved_prompts import Prompts
from harness.topics import Topics
from harness.room import AGENT_BUSY
from harness.running import Running
from harness.sandbox import NO_WINDOW
from harness.talk import TalkRoom
from harness.finder import Finder
from harness.ears import EarStore
from harness.mouth import VoiceStore
from harness.other import KINDS as OTHER_KINDS
from harness.other import OtherRoom, OtherStore
from harness.engines import EngineStore
from harness.strata_store import StrataStore
from harness.shop import Shop, verdict
from harness.snapshots import Snapshots
from harness.direct import Direct
from harness.sync import Sync
from harness.tasks import Tasks
from harness.updater import Updater
from harness.workshop import Workshop

# Runs as its own small program, because such a box would stop the server while it is open.
PICK = """import sys, tkinter
from tkinter import filedialog
sys.stdout.reconfigure(encoding="utf-8")
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except OSError:
    pass
root = tkinter.Tk()
root.withdraw()
root.attributes("-topmost", True)
if sys.argv[1] == "model":
    print(filedialog.askopenfilename(parent=root, title="Choose a model", initialdir=sys.argv[2], filetypes=[("Models", "*.gguf")]))
elif sys.argv[1] == "chats":
    print(filedialog.askopenfilename(parent=root, title="Choose the file with your chats", filetypes=[("Chats", "*.zip;*.json")]))
else:
    print(filedialog.askdirectory(parent=root, title=sys.argv[3], mustexist=not sys.argv[3].endswith("models"), initialdir=sys.argv[2] if sys.argv[3].endswith("models") else None))
"""


def _names(d):
    names = d["names"]
    if not isinstance(names, list) or not 0 < len(names) <= 300:
        raise CommandError("Choose something first.")
    return names


def keep_view(file, view):
    """For the next start. It is only a convenience, so a full disk is no reason to fail."""
    text = json.dumps(view)
    try:
        if not file.exists() or file.read_text("utf-8", "replace") != text:
            fresh = file.with_suffix(f".{threading.get_ident()}")      # two windows may ask at the same time
            fresh.write_text(text, "utf-8")
            fresh.replace(file)
    except OSError:
        pass


class ControlCentre(LocalSite):
    def __init__(self, store, engine, open_window=lambda: None, port=config.GUI_PORT, open_again=lambda: None, leave=lambda: None):
        super().__init__(Handler, port)
        self.store, self.engine, self.open_window = store, engine, open_window
        self.latest = {}                                     # last model, speed, queue... for new windows
        self.stream = {"thinking": "", "reply": ""}
        sweep(store.folder)
        self.speeds = []
        self.stopping = False
        self.users = {"ram": [], "gpu": []}                  # which programs use the most memory
        self.download = {"state": "idle"}
        self.browsing = threading.Lock()
        self.sheets = {}                                         # pages from chats that are being shown: {id: html}. Only in memory
        self.private = PrivateRoom(store.broadcast, engine)
        self.timers = timers.Timers(self.live, lambda title, text: taskbar.notify(title, text))
        self.talk = TalkRoom(store.broadcast, engine)
        self.connectors = self.talk.connectors = Connectors(store.broadcast)
        self.prompts = Prompts(store.folder / "prompts.json")
        self.topics = self.talk.topics = Topics(store.folder / "topics.json")
        self.folders = self.talk.folders = Folders(store.broadcast, store.folder / "folders")
        self.speaker = speech.Speaker()
        self.easel = ImageRoom(store.broadcast, engine)
        self.other = OtherRoom(store.broadcast, engine)
        self.lend = Lend(store.broadcast, engine, store.folder / "lend.json")
        self.workshop, self.shop = Workshop(store.broadcast, engine), Shop(store.broadcast)
        contexts.tested = lambda key: self.workshop.results.get(key, {}).get("limit")
        speeds.results = lambda key: self.workshop.results.get(key)
        helpers.watch.say = lambda text: store.broadcast({"type": "said", "text": text})
        self.workshop.keep, self.shop.ready = self.shop.keep, self._set_up
        self.computer, self.coder = Computer(store.broadcast, engine), Coder(store.broadcast, engine)
        self.tasks = Tasks(store.broadcast, engine, self.connectors, taskbar.notify, store.folder)
        self.rooms = [self.private, self.talk, self.easel, self.other, self.workshop, self.computer, self.coder, self.tasks, self.lend]
        for room in self.rooms:
            room.wanted_eye = lambda: store.settings().get("eyes", "")
            room.others = [r for r in self.rooms if r is not room]
        engine.real_models.make_room = lambda: [room.release() for room in self.rooms]
        self.running, self.dropped = Running(self), None         # dropped: what was just taken out of a line, to put it back
        self.tryout = Tryout(store.broadcast, engine, lambda: self.address)
        engine.free = lambda: not (any(room.working and not getattr(room, "gives_way", False) for room in self.rooms) or self.tryout.now["state"] == "on")
        self.strata = StrataStore(store.broadcast, lambda: self._occupied() or bool(engine.real_models.key))
        self.engines = EngineStore(store.broadcast)
        self.ears = EarStore(store.broadcast)
        self.mouth = VoiceStore(store.broadcast)
        self.makers = OtherStore(store.broadcast)
        self.finder = Finder(self.shop, self.workshop, store.broadcast, self._occupied, strata=self.strata, engines=self.engines)
        self.leave = leave                                   # closes the app for good
        self.open_again = open_again                         # closes the app and starts it once more
        self.updater = Updater(tell=store.broadcast)
        self.sync = Sync(self.talk, store.broadcast, store.folder / "sync")
        self.sync.report = lambda: devices.report(self.sync.name, self.workshop.results, self.shop.size_of, store.folder / "device.json")
        self.finder.send = self.send_answers
        self.direct = Direct(self.sync, lambda: store.settings()["sync_pictures"])
        self.phone = Phone(self.talk, store.broadcast, file=store.folder / "phone.json", easel=self.easel, work=self.running._rows)
        self.anywhere = Anywhere(self._came, lambda: taskbar.in_front("Curlicue"), where=taskbar.foremost)
        self.copilot = CopilotKey(self._front)
        store.on_broadcast = self._remember
        threading.Thread(target=self._gauges, daemon=True).start()

    def send_answers(self):
        """What the models answered goes along with the next round of the sync, and only into a private repository of the user's own."""
        if self.sync.address() and not self.sync.way:
            self.sync.answers = devices.answers(self.workshop.results, self.store.folder / "device.json")

    def _occupied(self):
        """Does anything use a model just now?"""
        job = self.engine.current()
        return bool(job and job["state"] in AGENT_BUSY) or any(room.working for room in self.rooms)

    def _came(self):
        """Text was copied twice in another program: the window comes to the front, and fetches it."""
        self.live("anywhere", {})
        self._front()

    def _front(self):
        if not taskbar.front("Curlicue"):
            self.open_window()

    def _set_up(self, key):
        """A model has everything that it was waiting for."""
        try:
            self.workshop.start(key, "setup")
        except CommandError as error:
            self.store.broadcast({"type": "shop", "note": f"The predictor is here. Press Set it up when nothing else runs. ({error})"})

    def live(self, kind, data):
        """Called by the model manager for things that are shown but not saved."""
        message = {"type": kind, **data}
        if kind == "model" and data["state"] == "loading":
            self.stream = {"thinking": "", "reply": ""}
        if kind == "stream":
            self.stream[data["part"]] = (self.stream[data["part"]] + data["text"])[-20_000:]
        elif kind == "speed":
            self.latest["speed"] = message
            if data.get("done") and data["speed"]:
                self.speeds = (self.speeds + [{"time": time.time(), "speed": data["speed"]}])[-120:]
        else:
            self.latest[kind] = message
        self.store.broadcast(message)

    def _remember(self, message):
        """A window that opens later still needs to know what is being worked on."""
        self.phone.hear(message)
        if message["type"] == "working-on":
            self.latest["working-on"] = message
            self.stream = {"thinking": "", "reply": ""}

    def loaded(self):
        """The name of the model in memory, whichever section runs it."""
        managers = [self.engine.real_models, *(room.models for room in self.rooms)]
        return next((m.name for m in managers if getattr(m, "process", None)), "")       # the demo has no program

    def _gauges(self):
        turn = 0
        while not self.stopping:
            if self.store.listeners:
                if turn % 4 == 0:
                    self.users = monitor.users()
                turn += 1
                self.store.broadcast({"type": "gauges", **monitor.reading(), "users": self.users, "loaded": self.loaded()})
            time.sleep(1.5)

    # ------------------------------------------------------------ what a new window needs
    def everything(self):
        job = self.engine.current()
        return {
            "private": bool(self.private.entries or self.private.pictures or self.private.working),
            "version": config.VERSION, "token": self.token, "settings": self.store.settings(), "job": job, "jobs": self.job_list(),
            "steps": self.store.steps(job["id"]) if job else [], "events": self.light(self.store.events(job["id"], limit=1500)) if job else [],
            "queue": self.queue(), "latest": self.latest, "stream": self.stream, "gauges": {**monitor.reading(), "users": self.users, "loaded": self.loaded()}, "speeds": self.speeds,
            "models": {**{k: {"name": m.name, "about": m.about, "context": m.context, "ready": m.path.exists(), "chat": True} for k, m in config.MODELS.items() if not m.trial},
                       **{k: {"name": p.name, "about": "Makes pictures", "context": 0, "ready": p.ready()} for k, p in config.PICTURE_MODELS.items()}},
            "update": self.updater.state, "sync": self.sync.view(), "phone": self.phone.view(),
            "unlinked": config.LINK_ONE if config.NO_MODELS else "", "phases": {**scheduler.cast(job).phases(), "image": config.PICTURES}, "second": scheduler.cast(job).second_coder, "roles": {r: getattr(scheduler.cast(), r) for r in scheduler.JOBS}, "second_from": config.SECOND_CODER_FROM, "projects_folder": str(config.PROJECTS_DIR), "environments": environments.environments(),
        }

    def job_list(self):
        return [{k: j.get(k) for k in ("id", "title", "state", "created", "folder")} for j in self.store.jobs(40)]

    def queue(self):
        job = self.engine.current()
        return scheduler.preview(self.store.steps(job["id"]), self.engine.models.key, scheduler.cast(job)) if job else []

    @staticmethod
    def light(events):
        """Leaves out the bulky parts of old events. The window asks for them when they are opened."""
        heavy = ("asked", "system", "reply", "thinking", "code", "result", "diff", "rows")
        return [{**e, "data": {k: v for k, v in e["data"].items() if k not in heavy}, "light": True} for e in events]


class Handler(LocalHandler):
    server: ControlCentre
    big = {"/api/easel-improve": 40_000_000, "/api/private-improve": 40_000_000,      # the picture, and once more with the painted part
           "/api/talk-voice": 60_000_000,                    # about twenty minutes of speech
           "/api/talk-send": 12_000_000, "/api/private-send": 12_000_000, "/api/read-file": 45_000_000, "/api/easel-make": 36_000_000, "/api/other-make": 20_000_000, "/api/private-make": 36_000_000, "/api/sheet-show": 6_500_000, "/api/sheet-keep": 6_500_000}      # pictures and documents
    special = {"/api/live": "_live", "/api/picture": "_picture", "/api/sheet": "_sheet", "/api/map-piece": "_map_piece", "/api/private-picture": "_private_picture", "/api/easel-picture": "_easel_picture", "/api/other-file": "_other_file", "/api/other-picture": "_other_picture"}

    def do_GET(self):
        """What the Agent made asks for its own files from a locked frame: without our cookie, but with a secret in the address."""
        path = unquote(urlsplit(self.path).path)
        if not path.startswith("/run/"):
            return super().do_GET()
        if self.headers.get("Host") != self.server.address:
            return self._send(403, b"wrong host", "text/plain")
        status, kind, data, policy = self.server.tryout.file(path)
        self.send_response(status)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(data))), ("Content-Security-Policy", policy), ("X-Content-Type-Options", "nosniff"),
                            ("Referrer-Policy", "no-referrer"), ("Cross-Origin-Resource-Policy", "cross-origin"), ("Access-Control-Allow-Origin", "*"), ("Cache-Control", "no-store")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def get_run(self, _):
        return self.server.tryout.view(self.server.engine.current())

    def post_run(self, d):
        """Runs what the Agent made, or stops it."""
        job = self.server.engine.current()
        if d.get("do") == "type":
            return self.server.tryout.type_in(d.get("text", ""))
        if d.get("do") != "start":
            return self.server.tryout.stop()
        if not job:
            raise CommandError("Open a job first.")
        if d.get("file"):
            file, files = tryout.chosen(job, d["file"])
            if file == d["file"] != job.get("run_file"):         # remembered for the next time
                self.server.store.update_job(job["id"], run_file=file)
        self.server.tryout.start(self.server.engine.current(), busy=job["state"] in AGENT_BUSY)

    # ------------------------------------------------------------ reading
    def _live(self, _):
        """Server-sent events: everything that happens, as it happens."""
        listener = self.server.store.listen()
        self.send_response(200)
        for name, value in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-store"), ("Connection", "close")):
            self.send_header(name, value)
        self.end_headers()
        self.close_connection = True
        try:
            while not self.server.stopping:
                try:
                    batch = [listener.get(timeout=10)]
                    time.sleep(0.05)                             # collect a few, so the page draws less often
                    while not listener.empty() and len(batch) < 200:
                        batch.append(listener.get_nowait())
                    self.wfile.write(b"data: " + json.dumps(batch).encode() + b"\n\n")
                except queue.Empty:
                    self.wfile.write(b": still here\n\n")
                self.wfile.flush()
        except OSError:
            pass
        finally:
            self.server.store.forget(listener)

    def _sheet(self, query):
        """A page that a model wrote, for the frame beside the chat. It comes with its own, stricter rules."""
        html = self.server.sheets.get(query.get("id", ""))
        self._send(200, extras.dressed(html).encode(), "text/html; charset=utf-8", policy=extras.PAGE_POLICY) if html else self._send(404, b"not found", "text/plain")

    def _map_piece(self, query):
        try:
            data, kind = maps.piece(query.get("u", ""))
            self._send(200, data, kind if kind.startswith(("image/", "application/")) else "application/octet-stream")
        except (CommandError, OSError) as error:
            self._send(502, str(error).encode(), "text/plain; charset=utf-8")

    def post_map_find(self, d):
        """Where these places are. Goes online: a map was asked for."""
        return {"places": maps.find(d["places"])}

    def post_sheet_show(self, d):
        html = str(d["html"])
        if len(html.encode()) > extras.PAGE_BYTES:
            raise CommandError("That page is too big to show.")
        name = secrets.token_urlsafe(16)
        self.server.sheets[name] = html
        for old in list(self.server.sheets)[:-8]:
            self.server.sheets.pop(old, None)
        return {"id": name}

    def post_sheet_keep(self, d):
        return {"folder": str(extras.keep_page(d["html"], d.get("title", "")))}

    # ------------------------------------------------------------ planned tasks
    def get_tasks(self, _):
        view, tests = self.server.tasks.view(), self.server.computer.tests()
        return {**view, "models": [{**m, "score": tests.get(m["key"], {}).get("score")} for m in view["models"]]}

    def post_task_save(self, d):
        return self.server.tasks.save(d)

    def post_task_switch(self, d):
        self.server.tasks.switch(d["id"], d["on"])

    def post_task_delete(self, d):
        self.server.tasks.delete(d["id"])

    def post_task_run(self, d):
        self.server.tasks.run(d["id"])

    def post_task_stop(self, _):
        self.server.tasks.halt()

    def post_task_files(self, d):
        folder = self.server.tasks.folder(d["id"])
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(folder)

    # ------------------------------------------------------------ things on this computer
    def get_computer(self, query):
        return {**self.server.computer.view(query.get("id", "")), "hears": voice.ready(), "voices": speech.voices()}

    def post_computer_send(self, d):
        return self.server.computer.send(d["text"], d["model"], d.get("think"), d.get("id") or "", live=d.get("live"), spoken=d.get("spoken"))

    def post_computer_hear(self, d):
        self.server.computer.hear(d["text"])

    def post_computer_answer(self, d):
        self.server.computer.answer(d["question"], d["yes"], d.get("always"), d.get("note") or "")

    def post_computer_stop(self, _):
        self.server.computer.halt()

    def post_computer_delete(self, d):
        self.server.computer.delete(d["id"])

    def post_computer_undo(self, d):
        self.server.computer.undo(d["id"], d["step"])

    def post_computer_test(self, d):
        self.server.computer.test(d["keys"])

    def post_computer_old(self, _):
        self.server.computer.remove_old()

    # ------------------------------------------------------------ code in a folder of the user
    def get_coder(self, query):
        return self.server.coder.view(query.get("id", ""))

    def post_coder_send(self, d):
        return self.server.coder.send(d["text"], d["model"], d.get("think"), d.get("id") or "", d.get("place") or "")

    def post_coder_answer(self, d):
        self.server.coder.answer(d["question"], d["yes"], d.get("always"), d.get("note") or "")

    def post_coder_stop(self, _):
        self.server.coder.halt()

    def post_coder_delete(self, d):
        self.server.coder.delete(d["id"])

    def post_coder_undo(self, d):
        self.server.coder.undo(d["id"], d["step"])

    def post_coder_test(self, d):
        self.server.coder.test(d["keys"])

    def post_coder_install(self, _):
        self.server.coder.install()

    def post_coder_remove(self, _):
        self.server.coder.remove()

    def post_coder_files(self, d):
        place = Path(self.server.coder._read(d["id"])["place"])
        if not place.is_dir():
            raise CommandError("That folder is not there any more.")
        os.startfile(place)

    def post_computer_files(self, _):
        self.server.computer.files.mkdir(parents=True, exist_ok=True)
        os.startfile(self.server.computer.files)

    # ------------------------------------------------------------ connectors
    def get_connectors(self, _):
        return self.server.connectors.view()

    def post_connector_add(self, d):
        return self.server.connectors.add(d.get("name", ""), d.get("address", ""), d.get("command", ""), d.get("token", ""), d.get("header", ""), d.get("env") or {})

    def post_connector_check(self, d):
        return self.server.connectors.check(d["key"])

    def post_connector_sign_in(self, d):
        self.server.connectors.sign_in(d["key"])

    def post_connector_remove(self, d):
        self.server.connectors.remove(d["key"])

    def post_connector_tool(self, d):
        self.server.connectors.set_tool(d["key"], str(d["tool"]), d.get("on"), d.get("always"))

    def post_talk_allow(self, d):
        self.server.talk.allow(d["id"], d["answer"])

    def post_timer_set(self, d):
        self.server.timers.set(d["key"], d["end"], d.get("title", ""), d.get("text", ""))

    def post_timer_drop(self, d):
        self.server.timers.drop(d["key"])

    def post_run_code(self, d):
        return extras.start_python(d["code"], self.server.store.broadcast)

    def post_code_type(self, d):
        extras.type_in(d["id"], d.get("text"))

    def _picture(self, query):
        file = real(query.get("path", ""))
        job = self.server.engine.current()
        allowed = [real(config.JOBS_DIR)] + ([real(job["folder"])] if job else [])
        if file.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".gif") or not any(inside(file, a) for a in allowed) or not file.is_file():
            return self._send(404, b"not found", "text/plain")
        self._send(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or "image/png")

    def _media(self, data, name):
        """A picture, or a video: a player asks for parts of that."""
        kind = (KINDS | OTHER_KINDS).get(Path(name).suffix, "image/png")
        part = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if not part or kind == "image/png" or int(part[1]) >= len(data):
            return self._send(200, data, kind)
        first, last = int(part[1]), min(int(part[2] or len(data)), len(data) - 1)
        self._send(206, data[first:last + 1], kind, headers=(("Content-Range", f"bytes {first}-{last}/{len(data)}"), ("Accept-Ranges", "bytes")))

    def _private_picture(self, query):
        data = self.server.private.data.get(query.get("name", ""))
        self._media(data, query["name"]) if data else self._send(404, b"not found", "text/plain")

    def get_talk(self, query):
        view = self.server.talk.view(query.get("id", ""))
        view["models"] = [{**m, "mb": round(self.server.shop.size_of(config.MODELS[m["key"]].path)) if m["key"] in config.MODELS else 0} for m in view["models"]]
        return {**view, "synced": self.server.sync.synced(), "hears": voice.ready(), "voices": speech.voices(), "topics": self.server.topics.view(), "picks": self.server.finder.picks()}

    def post_read_file(self, d):
        """The text of a document that somebody wants to add to a message. Nothing of it is kept."""
        try:
            data = base64.b64decode(d["data"], validate=True)
        except (binascii.Error, ValueError):
            raise CommandError("That file did not arrive whole.") from None
        return {"text": documents.read(d["name"], data)}

    def post_talk_send(self, d):
        return self.server.talk.send(d.get("text", ""), d["model"], d.get("id", ""), d.get("thinking", False), d.get("image", ""), d.get("files", ()), d.get("notes", False), d.get("search", False), d.get("images", ()), d.get("tools", ()), folder=d.get("folder"), topic=str(d.get("topic") or ""))

    def get_prompts(self, _):
        return {"prompts": self.server.prompts.view()}

    def post_prompts(self, d):
        if d["do"] == "save":
            return {"prompts": self.server.prompts.save(d.get("name", ""), d.get("text", ""), str(d.get("id", "")))}
        if d["do"] == "drop":
            return {"prompts": self.server.prompts.drop(d["id"])}
        raise CommandError("That is not known.")

    def post_topics(self, d):
        topics, do = self.server.topics, d["do"]
        if do == "save":
            return {"id": topics.save(d.get("name", ""), d.get("text", ""), d.get("folder", ""), str(d.get("id", "")))}
        if do == "drop":
            topics.drop(d["id"])
        elif do == "put":
            topics.put([str(c) for c in d["chats"]][:5000], str(d.get("id", "")))
        else:
            raise CommandError("That is not known.")
        return {}

    # ------------------------------------------------------------ folders to ask about
    def get_folders(self, _):
        return {"folders": self.server.folders.view()}

    def post_folders(self, d):
        """add: the user chooses one in a box of Windows, so no page can name one."""
        folders, do = self.server.folders, d["do"]
        if do == "add":
            path = self._pick("folder", "", "Choose a folder with documents")
            return {"id": folders.add(path) if path else "", "folders": folders.view()}
        if do == "look":
            folders.look(d["id"])
        elif do == "drop":
            folders.drop(d["id"])
        elif do == "pdf":
            return folders.next_pdf()
        elif do == "told":
            folders.told(d["id"], d["file"], str(d.get("text", "")), str(d.get("why", ""))[:200])
        elif do == "show":                                       # only shown in its folder: opening it could start something
            row = folders.load(d["id"])
            if d["file"] not in row["files"]:
                raise CommandError("That file is not there any more.")
            subprocess.Popen(["explorer", "/select,", str(Path(row["path"]) / d["file"])])
        else:
            raise CommandError("That is not known.")
        return {"folders": folders.view()}

    def post_talk_again(self, d):
        self.server.talk.again(d["id"], d["model"], d.get("thinking", False), d.get("search", False), d.get("tools", ()), folder=d.get("folder"))

    def post_talk_unqueue(self, d):
        self.server.talk.unqueue(d["key"])

    def post_talk_compact(self, d):
        return self.server.talk.compact(d["id"], d["model"])

    def post_talk_stop(self, _):
        self.server.talk.halt()

    def get_phone(self, _):
        return self.server.phone.view()

    def post_phone_switch(self, d):
        self.server.phone.switch(d["on"] is True)
        return self.server.phone.view()

    def post_phone_awake(self, d):
        self.server.phone.keep_awake(d["on"] is True)
        return self.server.phone.view()

    def post_phone_fresh(self, _):
        self.server.phone.fresh_link()
        return self.server.phone.view()

    def post_phone_open(self, _):
        self.server.phone.open_door()
        return self.server.phone.view()

    def post_phone_shut(self, _):
        self.server.phone.shut_door()
        return self.server.phone.view()

    def post_phone_in(self, d):
        self.server.phone.let_in(str(d.get("id") or ""))
        return self.server.phone.view()

    def post_phone_away(self, _):
        self.server.phone.turn_away()
        return self.server.phone.view()

    def post_phone_remove(self, d):
        self.server.phone.remove(str(d["sign"]))
        return self.server.phone.view()

    def get_talk_search(self, query):
        return {"found": self.server.talk.search(query.get("words", ""))}

    def post_talk_edit(self, d):
        self.server.talk.edit(d["id"], d["index"], d["text"], d.get("model", ""), d.get("thinking", False), d.get("search", False), d.get("tools", ()), folder=d.get("folder"))

    def post_talk_flip(self, d):
        self.server.talk.flip(d["id"], d["index"], d["to"])

    def post_talk_cut(self, d):
        self.server.talk.cut(d["id"], d.get("index", -1), bool(d.get("after")), bool(d.get("back")))

    def post_private_cut(self, d):
        self.server.private.cut(d.get("index", -1), bool(d.get("after")), bool(d.get("back")))

    def post_talk_branch(self, d):
        return self.server.talk.branch(d["id"], d["index"])

    def post_talk_pin(self, d):
        self.server.talk.pin(d["id"], d["pinned"])

    def post_talk_here(self, d):
        self._each(d, lambda name: self.server.talk.keep_here(name, d["here"]))

    def _each(self, d, work):
        """The same for one chat or for several. One that cannot be done does not stop the others."""
        problem = None
        for name in [str(n) for n in d.get("ids") or [d["id"]]][:50_000]:
            try:
                work(name)
            except CommandError as error:
                problem = error
        if problem:
            raise problem

    def get_talk_deleted(self, _):
        return {"deleted": self.server.talk.deleted()}

    def post_talk_restore(self, d):
        self._each(d, self.server.talk.restore)

    def post_talk_forget(self, d):
        self._each(d, self.server.talk.forget)

    def post_talk_memory(self, d):
        self.server.talk.set_memory(str(d["text"]).splitlines())

    @staticmethod
    def _fetch_part(store, do):
        """look: the window asks how it stands before it offers a download. A page that was open meanwhile may not know that it is here already."""
        if do in ("stop", "get"):
            store.stop() if do == "stop" else store.install()
        return {"ready": store.ready(), **store.view()}

    def post_ears(self, d):
        """What turns speech into text, when it is missing."""
        return self._fetch_part(self.server.ears, d["do"])

    def post_mouth(self, d):
        """What reads answers aloud, when it is missing."""
        return self._fetch_part(self.server.mouth, d["do"])

    def post_talk_voice(self, d):
        return {"lines": voice.listen(d["sound"], times=True)} if d.get("times") else {"text": voice.listen(d["sound"])}

    def post_talk_say(self, d):
        sound = self.server.speaker.say(d["text"], d.get("voice", ""), d.get("speed", 1))
        return {"sound": sound, "light": self.server.speaker.light}

    def post_talk_warm(self, d):
        self.server.speaker.warm(d.get("voice", ""))

    def post_talk_instructions(self, d):
        self.server.talk.set_instructions(d["text"])

    def _easel_picture(self, query):
        try:
            self._media(self.server.easel.data(query.get("name", "")), query["name"])
        except (CommandError, OSError):
            self._send(404, b"not found", "text/plain")

    def _other_file(self, query):
        try:
            self._media(self.server.other.data(query.get("name", "")), query["name"])
        except (CommandError, OSError):
            self._send(404, b"not found", "text/plain")

    def _other_picture(self, query):
        try:
            self._send(200, self.server.other.picture(query.get("name", "")), "image/png")
        except (CommandError, OSError):
            self._send(404, b"not found", "text/plain")

    def get_lend(self, _):
        return self.server.lend.view()

    def post_lend(self, d):
        if d["do"] == "key":
            self.server.lend.new_key()
        else:
            self.server.lend.switch(d["do"] == "on")
        return self.server.lend.view()

    def get_other(self, _):
        return self.server.other.view()

    def post_makers(self, d):
        """What music and 3D models need: a program and a model for each. look: how it stands."""
        store = self.server.makers
        if d["do"] in ("stop", "get"):
            store.stop() if d["do"] == "stop" else store.install(d.get("kind", ""))
        return store.view()

    def post_other_make(self, d):
        return self.server.other.make(d["kind"], d.get("prompt", ""), d.get("lyrics", ""), d.get("seconds", 0), d.get("picture", ""), d.get("level", ""), d.get("seed"), wait=bool(d.get("wait")))

    def post_other_stop(self, _):
        self.server.other.halt()

    def post_other_delete(self, d):
        self.server.other.delete(_names(d))

    def post_other_restore(self, d):
        self.server.other.restore(_names(d))

    def get_easel(self, _):
        return {**self.server.easel.view(), "hears": voice.ready()}

    def post_easel_make(self, d):
        return self.server.easel.make(d["prompt"], d.get("model", ""), d.get("shape", "square"), d.get("count", 1), d.get("seed"), d.get("size", "small"), wait=bool(d.get("wait")),
            start=d.get("start", ""), mask=d.get("mask", ""), strength=d.get("strength"), seconds=d.get("seconds", 0), makes=d.get("makes", ""))

    def post_unqueue(self, d):
        """Takes something out of the line, whatever it is. The last one can be put back."""
        key, shop = str(d["key"]).removeprefix("wait "), self.server.shop
        if key in [shop._id(i) for i in shop.waiting]:
            shop.drop(key)
            return {"back": False}
        if self.server.lend.unqueue(key):                        # the other program is told at once, so there is nobody to put back
            return {"back": False}
        for line in (self.server.talk, self.server.easel, self.server.other, self.server.engine):
            if gone := line.unqueue(key):
                self.server.dropped = (key, line, gone)
                return {"back": True}
        raise CommandError("It has begun already, or it is gone.")

    def post_requeue(self, d):
        dropped, self.server.dropped = self.server.dropped, None
        if not dropped or dropped[0] != str(d["key"]).removeprefix("wait "):
            raise CommandError("It can not be put back any more.")
        dropped[1].requeue(*dropped[2])

    def post_easel_improve(self, d):
        self.server.easel.improve(d["prompt"], d.get("mode", "draw"), d.get("model", ""), d.get("painter", ""), d.get("photo", ""), d.get("marked", ""))

    def post_private_improve(self, d):
        self.server.private.improve(d["prompt"], d.get("mode", "draw"), d.get("model", ""), d.get("painter", ""), d.get("photo", ""), d.get("marked", ""))

    def post_talk_context(self, d):
        contexts.choose(d["model"], d["size"])

    def post_easel_stop(self, _):
        self.server.easel.halt()

    def post_easel_delete(self, d):
        self.server.easel.delete(_names(d))

    def post_easel_restore(self, d):
        self.server.easel.restore(_names(d))

    def post_talk_rename(self, d):
        self.server.talk.rename(d["id"], d["title"])

    def post_talk_delete(self, d):
        self._each(d, self.server.talk.delete)

    # private mode: nothing of this is saved (harness/private.py)
    def get_private(self, _):
        return self.server.private.view()

    def get_private_easel(self, _):
        return self.server.private.easel()

    def post_private_send(self, d):
        return self.server.private.send(d.get("text", ""), d["model"], d.get("thinking", False), d.get("image", ""), d.get("files", ()), d.get("images", ()), d.get("tools", ()))

    def post_private_again(self, d):
        self.server.private.again(d["model"], d.get("thinking", False), d.get("tools", ()))

    def post_private_edit(self, d):
        self.server.private.edit(d["index"], d["text"], d.get("model", ""), d.get("thinking", False), d.get("tools", ()))

    def post_private_carry_on(self, d):
        self.server.private.carry_on(self.server.talk.copy(d["id"]))

    def post_private_make(self, d):
        self.server.private.make(d["prompt"], d.get("model", ""), d.get("shape", "square"), d.get("count", 1), d.get("seed"), d.get("size", "small"),
            start=d.get("start", ""), mask=d.get("mask", ""), strength=d.get("strength"), seconds=d.get("seconds", 0), makes=d.get("makes", ""))

    def post_private_delete(self, d):
        for name in _names(d):
            self.server.private.delete(name)

    def post_private_stop(self, _):
        self.server.private.halt()

    def post_private_fire(self, _):
        self.server.sheets.clear()                               # the pages that were shown
        self.server.private.fire()

    def get_everything(self, _):
        return self.server.everything()

    def get_event(self, query):
        rows = self.server.store._run("SELECT * FROM events WHERE id=?", int(query["id"]))
        if not rows:
            raise CommandError("That event is gone.")
        return {"data": json.loads(rows[0]["data"])}

    def get_step(self, query):
        job = self.server.engine.current()
        step = self.server.store.step(query["id"])
        if not job or not step or step["job"] != job["id"]:
            raise CommandError("That step does not exist.")
        return {"step": step, "events": self.server.store.events(job["id"], step_id=step["id"], limit=300)}

    def get_running(self, _):
        return self.server.running.view()

    def get_queue(self, _):
        return {"queue": self.server.queue()}

    def get_jobs(self, _):
        return {"jobs": self.server.job_list()}

    def _space(self):
        job = self.server.engine.current()
        if not job:
            raise CommandError("Open a job first.")
        return Workspace(job["folder"])

    def get_files(self, _):
        space = self._space()
        rows = []
        for file in space.walk():
            if len(rows) >= 500:
                break
            info = file.stat()
            rows.append({"path": space.name(file), "size": info.st_size, "time": info.st_mtime})
        return {"files": rows, "folder": str(space.root)}

    def get_file(self, query):
        space = self._space()
        snaps, first = Snapshots(space.root), self.server.engine.current().get("first_snapshot")
        file = space.resolve(query["path"])
        if file.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            return {"picture": str(file)}
        return {"text": space.read_text(query["path"])[:200_000], "before": snaps.file_at(first, query["path"]) if first else None}

    def get_snapshots(self, _):
        return {"snapshots": Snapshots(self._space().root).list(100)}

    def get_undo_preview(self, query):
        return {"changes": self.server.engine.undo_preview(query["id"])}

    def get_packs(self, _):
        sizes = environments.saved_sizes()
        return {"packs": [{"name": n, "packages": p, "ready": environments.pack_ready(n), "bytes": sizes.get(n)} for n, p in environments.PACKS.items()],
                "environments": environments.environments(), "download": self.server.download, "disk_free": monitor.reading()["disk_free"]}

    # ------------------------------------------------------------ changing
    def post_start(self, d):
        if config.NO_MODELS:
            raise CommandError(config.LINK_ONE)
        if d.get("wait") and self.server.engine.busy():
            return {"queued": self.server.engine.line_up(d["request"], d.get("folder", ""), d.get("persistence"), d.get("environment", ""), d.get("models"))}
        self.server.tryout.stop()
        return {"job": self.server.engine.submit(d["request"], d.get("folder", ""), d.get("persistence"), d.get("environment", ""), models=d.get("models"))}

    def post_agent_models(self, d):
        """The usual models of the Agent page. Only new jobs take them."""
        for role in scheduler.JOBS:
            if d.get(role) and d[role] != getattr(scheduler.cast(), role):
                self.server.shop.give_role(role, str(d[role]))
        return {"roles": {r: getattr(scheduler.cast(), r) for r in scheduler.JOBS}}

    def post_job_models(self, d):
        """Other models for the job that is open, also while it runs."""
        self.server.engine.set_models({r: str(d[r]) for r in scheduler.JOBS if d.get(r)})

    def post_ideas(self, d):
        done = [j["request"] for j in self.server.store.jobs()]
        return {"ideas": ideas.pick(done, [str(t) for t in d.get("skip", [])][:60])}

    def post_demo(self, _):
        return {"job": self.server.engine.submit("Make me a Snake game (demo)", persistence="normal", demo=True)}

    def post_answer(self, d):
        self.server.engine.answer(d["answers"])

    def post_approve(self, _):
        self.server.engine.approve()

    def post_redo_plan(self, d):
        self.server.engine.redo_plan(d.get("feedback", ""))

    def post_pause(self, _):
        self.server.engine.pause()

    def post_resume(self, _):
        self.server.tryout.stop()
        self.server.engine.resume()

    def post_stop(self, _):
        self.server.engine.stop_now()

    def post_close(self, _):
        self.server.tryout.stop()
        self.server.engine.close_job()

    def post_open(self, d):
        self.server.tryout.stop()
        self.server.engine.open_job(d["id"])

    def post_message(self, d):
        self.server.engine.message(d["text"])

    def post_persistence(self, d):
        self.server.engine.set_persistence(d["value"])

    def post_edit_step(self, d):
        self.server.engine.edit_step(d["id"], d["changes"])

    def post_add_step(self, d):
        if not d.get("title", "").strip() or len(d.get("goal", "").strip()) < 10:
            raise CommandError("Give the step a name and a goal.")
        self.server.engine.add_step(d["title"].strip(), d["goal"].strip())

    def post_delete_step(self, d):
        self.server.engine.delete_step(d["id"])

    def post_move_step(self, d):
        self.server.engine.move_step(d["id"], d.get("before"))

    def post_assumption(self, d):
        self.server.engine.edit_assumption(int(d["index"]), d["text"])

    def post_undo(self, d):
        self.server.tryout.stop()
        self.server.engine.undo(d["id"])

    def post_anywhere(self, d):
        """The text that was copied twice in another program. It can be fetched once."""
        return {"text": self.server.anywhere.take()}

    def post_anywhere_back(self, d):
        """To the window where the text came from. The answer is on the clipboard."""
        if not taskbar.to_front(self.server.anywhere.home):
            raise CommandError("The answer is copied, but its window is closed.")

    def get_report(self, _):
        """What somebody who helps needs to know. The user reads it first, and sends it, or not."""
        return {"text": report.write()}

    def post_send_report(self, d):
        return {"number": report.send(d.get("text"))}

    def get_share(self, query):
        """Could the graphics chip have more of the computer's memory?"""
        return {"blind": share.blind()} if query.get("blind") else {"advice": share.advice()}      # the second one starts a program, and nobody should wait for that

    def post_share(self, _):
        return {"opened": share.open_program()}

    def get_copilot(self, _):
        return self.server.copilot.view()

    def post_copilot(self, d):
        """Windows asks for permission before anything changes."""
        return self.server.copilot.switch(d.get("on") is True)

    def post_settings(self, d):
        choices = {"news": (config.VERSION,), "persistence": tuple(config.PERSISTENCE), "theme": ("dark", "light"), "simple": (True, False), "picked": (True, False), "search_told": (True, False), "share_told": (True, False), "thinking": (True, False), "web": (True, False), "notes": (True, False), "toys": (True, False), "updates": (True, False), "background": (True, False), "anywhere": (True, False), "sync_pictures": (True, False), "eyes": ("", *config.MODELS)}
        for name, value in d.items():
            if name not in config.DEFAULT_SETTINGS or (name in choices and value not in choices[name]):
                raise CommandError("Unknown setting.")
        limits = {"step_seconds": (5, 600), "memory_mb": (256, 4096)}
        for name, (low, high) in limits.items():
            if name in d:
                d[name] = max(low, min(high, int(d[name])))
        if "projects" in d:
            d["projects"] = [{"path": str(check_project_folder(p["path"])), "mode": "edit" if p.get("mode") == "edit" else "read"} for p in d["projects"]]
            for p in d["projects"]:
                if not Path(p["path"]).is_dir():
                    raise CommandError(f"There is no folder {p['path']}.")
        self.server.store.set_settings(d)
        if "anywhere" in d:
            self.server.anywhere.switch(d["anywhere"])

    # ------------------------------------------------------------ models
    def get_shop(self, query):
        """old: the list as it was the last time, at once. MEASURED: after a start, reading all model files and asking every llama.cpp for its version took 3 seconds."""
        last, bench = self.server.store.folder / "shop-view.json", self.server.workshop.view()
        if query.get("old"):
            try:
                found = read_file(last)
                return {**found, "load": self.server.shop.load, "bench": {"working": bench["working"]}, "waiting": [], "unfinished": [], "restart": False} if found["version"] == config.VERSION else {}
            except (OSError, ValueError, KeyError, TypeError):
                return {}
        view = self.server.shop.view(self.server.workshop.results)
        view["models"] = [{**m, "speed": speeds.writing(m["key"]), "parameters": self.server.shop.parameters(m["file"]) if m["ready"] else 0} for m in view["models"]]
        view["picks"] = self.server.finder.picks()
        if not query.get("private"):                             # those are nobody's business outside private mode
            view["models"] = [m for m in view["models"] if not m["private"]]
            keep_view(last, {**view, "version": config.VERSION})
        return {**view, "bench": bench if query.get("private") or bench.get("key") not in config.PRIVATE_MODELS else {"working": bench["working"]}}

    def get_starters(self, query):
        return self.server.shop.starters(int(query.get("gb") or 0))

    def post_shop_search(self, d):
        """Goes online. Started only by the user's click, like the next two."""
        return self.server.shop.search(d.get("words", ""), d.get("kind", "chat"), d.get("order", "trendingScore"))

    def post_shop_files(self, d):
        return self.server.shop.files(d["repo"])

    def post_shop_painter(self, d):
        return self.server.shop.painter_files(d["repo"])

    def post_shop_download(self, d):
        self.server.shop.download(d["repo"], d["files"], d.get("setup", ""))
        if self.server.engines.missing() and not self.server.engines.doing:      # a model alone does nothing. The page says that it comes along
            self.server.engines.install("vulkan")

    # ------------------------------------------------------------ the best model for this computer
    def get_finder(self, _):
        return self.server.finder.view()

    def get_finder_offer(self, query):
        return self.server.finder.offer(query.get("goal") or "all")

    def post_engine(self, _):
        """The program that runs models, when it is missing."""
        if not self.server.engines.missing():
            raise CommandError("The program that runs models is here already, or it has a place of its own in machine.toml.")
        self.server.engines.install("vulkan")

    def post_finder(self, d):
        finder = self.server.finder
        if d["do"] == "start":
            finder.start(d.get("goal", "all"), d.get("get", True), d.get("keys"), bool(d.get("helpers")), bool(d.get("send")), bool(d.get("strata")), bool(d.get("build")))
        elif d["do"] in ("hurry", "stop", "go_on", "forget", "back"):
            getattr(finder, d["do"])()
        elif d["do"] == "job":                                   # the user says which model is for what
            before, role = finder.give_job(d["job"], d.get("key", "")), {"chat": "planner", "code": "coder"}.get(d["job"])      # the agent plans with the one and writes with the other
            had, wanted = getattr(scheduler.cast(), role) if role else "", d.get("key") or d.get("agent")      # agent: undo says who had it before
            if role and wanted and wanted != had:
                self.server.shop.give_role(role, str(wanted))
            return {"before": before, "agent": had, "picks": finder.picks()}
        elif d["do"] == "use":                                   # the agent plans with the one and writes with the other
            for role, job in (("planner", "chat"), ("coder", "code")):
                if key := finder.view().get("chosen", {}).get(job):
                    self.server.shop.give_role(role, key)
        else:
            raise CommandError("That is not known.")
        return finder.view()

    def post_shop_cancel(self, _):
        self.server.shop.cancel()

    def get_painters(self, _):
        return self.server.shop.pictures()

    def post_shop_picture(self, d):
        self.server.shop.download_picture(d["id"])

    def post_shop_picture_delete(self, d):
        if d.get("sure"):
            self._idle(d["key"])
        return self.server.shop.delete_picture(d["key"], bool(d.get("sure")))

    def post_shop_carry_on(self, d):
        self.server.shop.carry_on(d["id"])

    def post_shop_drop(self, d):
        self.server.shop.drop(d["id"])

    def post_shop_predictor(self, d):
        """Goes online too, after a click on Set up."""
        return self.server.shop.find_predictor(d["key"])

    def post_shop_published(self, d):
        """Goes online too, after a click on What others measured."""
        return self.server.shop.published(d["key"])

    def post_shop_delete(self, d):
        if d.get("sure"):
            self._idle(d["key"])
        return self.server.shop.delete(d["key"], bool(d.get("sure")))

    def post_shop_link(self, d):
        return {"key": self.server.shop.link(d["path"])}

    def get_strata(self, _):
        return self.server.strata.view(next((name for name, _ in sorted(monitor.graphics(), key=lambda g: -g[1])), ""))

    def post_strata(self, d):
        """It goes online after this click only."""
        if d["do"] not in ("install", "renew", "stop", "remove"):
            raise CommandError("That is not known.")
        if d["do"] == "remove":                                  # what it ran cannot run any more
            store, mine = self.server.strata, [k for k, m in config.MODELS.items() if m.engine == "strata" and m.program and Path(m.program).is_relative_to(strata.HOME)]
            store.remove()
            for key in mine:
                self.server.shop.unlink(key)
            return
        getattr(self.server.strata, d["do"])()

    def post_shop_strata(self, d):
        return {"key": self.server.shop.with_strata(d["key"])}

    def post_shop_folder(self, d):
        return {"found": self.server.shop.use_folder(d["path"])}

    def post_shop_folder_forget(self, d):
        self.server.shop.forget_folder(d["path"])

    def post_shop_folder_open(self, d):
        folder = next((f for f in config.model_folders() if str(f) == d["path"] and f.is_dir()), None)
        if not folder:
            raise CommandError("That folder is not there now.")
        os.startfile(folder)

    def post_shop_unlink(self, d):
        self._idle(d["key"])
        self.server.shop.unlink(d["key"])

    def post_shop_rename(self, d):
        self.server.shop.rename(d["key"], d["name"])

    def post_shop_role(self, d):
        self.server.shop.give_role(d["role"], d["key"])

    def post_shop_keep(self, d):
        """The settings that tuning found, or the ones from before."""
        self._idle(d["key"])
        found = (self.server.workshop.results.get(d["key"], {}).get("tuned") or {}).get("better")
        if d.get("better") and not found:
            raise CommandError("Tuning has found nothing better for this model.")
        self.server.shop.keep(d["key"], found if d.get("better") else None)

    def _idle(self, key):
        if any(room.working for room in self.server.rooms):
            raise CommandError("A model is still busy. Wait for it, or press Stop first.")
        for room in self.server.rooms:                           # it is loaded again with what is new
            if room.models.key == key:
                room.models.unload()

    def post_bench_start(self, d):
        self.server.finder.give_way()
        self.server.workshop.gives_way = False
        self.server.workshop.start(d["key"], d.get("mode", "quick"), d.get("length", "medium"))

    def post_bench_stop(self, _):
        self.server.workshop.halt()

    # ------------------------------------------------------------ the same chats and pictures on every computer
    def get_sync(self, _):
        return self.server.sync.view()

    def get_devices(self, _):
        """All computers of this person beside each other. Empty while there is only this one."""
        sync = self.server.sync
        others = sync.others()
        return devices.compare(sync.report(), others, verdict) if others else {"computers": [], "rows": []}

    def post_send_answers(self, _):
        """Everything that the models answered in the tests, once, into the user's own private repository."""
        sync = self.server.sync
        if not sync.address():
            raise CommandError("Sync is off. Switch it on in Settings first.")
        sync.answers = devices.answers(self.server.workshop.results, self.server.store.folder / "device.json")
        return {"sent": sync.run()}

    def post_device_forget(self, d):
        self.server.sync.forget_device(d["id"])

    def post_sync_connect(self, d):
        self.server.sync.connect(d["address"])
        return self.server.sync.view()

    def post_sync_now(self, _):
        self.server.sync.run()
        return self.server.sync.view()

    def post_sync_off(self, _):
        self.server.sync.disconnect()

    def post_sync_code(self, _):
        return {"code": self.server.sync.code()}

    def post_sync_recovery(self, _):
        return {"recovery": self.server.sync.recovery()}

    def post_sync_email(self, d):
        """An address, the code that came there, or neither: then the link goes."""
        self.server.sync.email({k: str(d[k])[:300] for k in ("email", "code") if d.get(k)} or None)
        return self.server.sync.view()

    def post_sync_room(self, d):
        return self.server.sync.make_room(bool(d.get("sure")))

    def post_sync_delete(self, _):
        self.server.sync.delete_all()

    def post_sync_forget(self, _):
        self.server.sync.forget_history()

    # ------------------------------------------------------------ new versions
    def get_news(self, _):
        return {"version": config.VERSION, "seen": self.server.store.settings()["news"], "news": news.read()}

    def get_update(self, _):
        return self.server.updater.view()

    def post_update_check(self, _):
        self.server.updater.check()
        return self.server.updater.view()

    # ------------------------------------------------------------ a model ran out of memory
    def post_memory_apps(self, d):
        kind = "VRAM" if d.get("kind") == "VRAM" else "RAM"
        return {"apps": make_room.apps(kind), "free": monitor.free_of(kind)}

    def post_memory_free(self, d):
        kind = "VRAM" if d.get("kind") == "VRAM" else "RAM"
        done = make_room.close(d.get("keys", ()), kind)
        return {**done, "free": monitor.free_of(kind)}

    def post_memory_again(self, d):
        room = next((r for r in self.server.rooms if r.kind == d.get("room")), None)
        if room:                                                 # the agent goes on by itself
            room.try_again()

    def post_full_screen(self, _):
        return {"done": taskbar.full_screen("Curlicue")}

    def get_uninstall(self, _):
        """What can go with Curlicue, and how big it is."""
        return {"possible": uninstall.ours(config.PROJECT_DIR.parent), "things": leaving.offer(), "key": self.server.copilot.on(), "synced": bool(self.server.sync.view().get("address"))}

    def post_uninstall(self, d):
        """Only after the user has said twice that they are sure."""
        kinds, known = [str(k) for k in d.get("things", [])], {t["id"] for t in leaving.offer()}
        if d.get("sure") is not True or not set(kinds) <= known:
            raise CommandError("Nothing was removed. Open the settings and choose again.")
        if not uninstall.ours(config.PROJECT_DIR.parent):
            raise CommandError("This copy was not put here by the installer, so it is left alone.")
        job = self.server.engine.current()
        if job and job["state"] in AGENT_BUSY or any(room.working for room in self.server.rooms) or self.server.shop.load["state"] in ("running", "checking"):
            raise CommandError("Something is still running. Stop it first, then remove Curlicue.")
        uninstall.begin(kinds)
        self.server.leave()

    def post_open_storage(self, d):
        """Where Windows shows what fills the disk."""
        os.startfile("ms-settings:storagesense")

    def post_open_again(self, d):
        """Closes the app and opens it again, with the new version if there is one. update: first looks whether an even newer one has come out since, so that one restart is enough."""
        job = self.server.engine.current()
        if job and job["state"] in AGENT_BUSY:
            raise CommandError("The agent is working on a job. Pause it first, or let it finish.")
        self.server.finder.give_way()                            # it goes on after the start
        if any(room.working for room in self.server.rooms):
            raise CommandError("A model is still busy. Wait for it, or press Stop first.")
        if self.server.shop.load["state"] in ("running", "checking"):
            raise CommandError("A model is still being downloaded. Wait for it, or stop it: it goes on from there later.")
        if self.server.private.entries or self.server.private.pictures:
            raise CommandError("There is something in private mode, and opening the app again wipes it. Leave private mode first.")
        if d.get("update"):
            self.server.updater.check()                          # without a connection the one that is ready goes in
        self.server.open_again()

    def post_check_folder(self, d):
        """What is in a folder, shown before a job starts there."""
        folder = check_project_folder(d["folder"])
        if not folder.is_dir():
            return {"folder": str(folder), "exists": False}
        found = survey.survey(Workspace(folder))
        missing = [n for n in found["packages"] if n not in survey.installed(environments.python_for(d.get("environment", "")))]
        return {"folder": str(folder), "exists": True, "code": len(found["files"]), "words": survey.in_words(found), "tests": len(found["tests"]), "missing": missing[:8],
                "notes": (folder / notes.LOG).is_file()}

    def _pick(self, what, start="", title=""):
        """Opens the normal Windows box for choosing something. Only ever started by the user's click."""
        if not self.server.browsing.acquire(blocking=False):
            raise CommandError("The box for choosing is already open. It may be behind this window.")
        try:
            done = subprocess.run([sys.executable, "-c", PICK, what, start, title], capture_output=True, text=True, encoding="utf-8", creationflags=NO_WINDOW, timeout=600)
            return done.stdout.strip().replace("/", "\\")
        except subprocess.TimeoutExpired:
            return ""
        finally:
            self.server.browsing.release()

    def post_browse(self, d):
        return {"folder": self._pick("model" if d.get("model") else "folder", str(config.model_folders()[0]), "Choose a folder for models" if d.get("keep") else "Choose the project folder")}

    def post_bring_chats(self, _):
        """Chats from another service. The user picks the file in a box of Windows, so no page can name one."""
        path = self._pick("chats")
        if not path:
            return {"chosen": False}
        said = newcomers.bring(path, self.server.talk)
        self.server.talk._show(changed=True)
        return {"chosen": True, **said}

    def post_measure_packs(self, d):
        """Looks up sizes online. Started only by the user's click."""
        return environments.measure(d["packs"])

    def post_download_packs(self, d):
        server, packs = self.server, d["packs"]
        environments.packages(packs)
        if server.download["state"] == "running":
            raise CommandError("A download is already running.")

        def work():
            try:
                environments.download(packs)
                server.download = {"state": "done", "packs": packs}
            except Exception as error:
                server.download = {"state": "failed", "error": trust.plain(error)}
            server.store.broadcast({"type": "download", **server.download})
        server.download = {"state": "running", "packs": packs}
        threading.Thread(target=work, daemon=True).start()

    def post_environment(self, d):
        environments.create(d["name"].strip(), d["packs"])
        return {"environments": environments.environments()}

    def post_window(self, _):
        if self.server.stopping:
            raise CommandError("Curlicue is closing.")            # a window of this copy would be dead in a moment
        if not self.server.store.listeners and self.server.updater.state["state"] == "ready":
            try:
                return self.post_open_again({})                  # it only ran on for the planned tasks: now it opens as the new version
            except CommandError:
                pass                                             # busy: the button in the window does it later
        self.server.updater.soon()
        self.server.open_window()
