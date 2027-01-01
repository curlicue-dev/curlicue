"""Chats from other services: the right words in the right order, nothing twice, and a file that wants to do harm gets nowhere."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import newcomers
from harness.files import CommandError
from harness.talk import TalkRoom


def node(key, parent, role, *parts, when=100, kind="text", **more):
    return {key: {"id": key, "parent": parent, "children": [], "message": {"author": {"role": role}, "create_time": when, "content": {"content_type": kind, "parts": list(parts)}, "metadata": more.pop("about", {}), **more}}}


def tree():
    return {"title": "Apples", "id": "one", "create_time": 1000, "update_time": 2000, "current_node": "f", "mapping": {
        "root": {"id": "root", "parent": None, "message": None}, **node("s", "root", "system", "be nice"), **node("h", "s", "user", "secret setup", about={"is_visually_hidden_from_conversation": True}),
        **node("a", "h", "user", "What is an apple?"), **node("old", "a", "assistant", "An answer nobody wanted"),
        **node("b", "a", "assistant", "Let me look.", about={"model_slug": "their-model"}), **node("c", "b", "assistant", "search(apple)", recipient="web"), **node("d", "c", "tool", "pages"),
        **node("e", "d", "assistant", "A fruit \ue200cite\ue202turn0search1\ue201and round\u30102\u2020source\u3011.", about={"model_slug": "their-model"}),
        **node("f", "e", "user", {"content_type": "image_asset_pointer", "asset_pointer": "x"}, "And this?", kind="multimodal_text")}}


def line():
    return {"uuid": "two", "name": "", "created_at": "2025-03-01T10:00:00.123456Z", "updated_at": "2025-03-02T10:00:00Z", "chat_messages": [
        {"uuid": "1", "sender": "human", "text": "Read this", "content": [{"type": "text", "text": "Read this"}], "attachments": [{"file_name": "a.txt", "extracted_content": "long words"}], "files": []},
        {"uuid": "2", "sender": "assistant", "text": "x", "content": [{"type": "thinking", "thinking": "hm"}, {"type": "text", "text": "I read it."}, {"type": "tool_use", "name": "y", "input": {}}, {"type": "text", "text": "All of it."}]}]}


def history():
    return {"id": "three", "title": "Pears", "updated_at": 1_700_000_000, "created_at": 1_699_000_000, "chat": {"history": {"currentId": "q", "messages": {
        "p": {"id": "p", "parentId": None, "role": "user", "content": "Hi"}, "q": {"id": "q", "parentId": "p", "role": "assistant", "content": "<details type=\"reasoning\" done=\"true\">hm</details>\nHello", "modelName": "Small one"}}}}}


class Newcomers(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.box = Path(box.name)
        patch = mock.patch.object(config, "TALKS_DIR", self.box / "talks")
        patch.start()
        self.addCleanup(patch.stop)
        self.room = TalkRoom()

    def file(self, lists, name="export.zip"):
        with zipfile.ZipFile(self.box / name, "w") as box:
            for inner, chats in lists.items():
                box.writestr(inner, chats if isinstance(chats, str) else json.dumps(chats))
        return self.box / name

    def chat(self, title):
        return self.room._load(next(t["id"] for t in self.room.list() if t["title"] == title))

    def test_each_service(self):
        said = newcomers.bring(self.file({"user.json": "{}", "data/conversations-000.json": [tree()], "data/conversations-001.json": [line(), {"uuid": "nothing", "chat_messages": []}]}), self.room)
        self.assertEqual((len(said["new"]), said["empty"], said["from"]), (2, 1, ["ChatGPT", "Another service"]))
        one, two = self.chat("Apples"), self.chat("Read this")
        self.assertEqual([(e["who"], e["text"]) for e in one["entries"]], [("you", "What is an apple?"), ("model", "Let me look.\n\nA fruit and round."), ("you", f"{newcomers.LOST}\n\nAnd this?")])
        self.assertEqual((one["entries"][1]["model"], one["created"], one["updated"], one["here_only"]), ("their-model", 1000, 2000, True))
        self.assertEqual([(e["who"], e["text"], e.get("files")) for e in two["entries"]], [("you", "Read this", [{"name": "a.txt", "text": "long words"}]), ("model", "I read it.\n\nAll of it.", None)])
        self.assertEqual(time.gmtime(two["updated"])[:3], (2025, 3, 2))
        (self.box / "chat-export-1.json").write_text(json.dumps([history()]), "utf-8")
        newcomers.bring(self.box / "chat-export-1.json", self.room)
        self.assertEqual([(e["text"], e.get("model")) for e in self.chat("Pears")["entries"]], [("Hi", None), ("Hello", "Small one")])
        self.assertIn("Apples", [t["title"] for t in self.room.list()])

    def test_a_second_time_brings_only_what_is_new(self):
        newcomers.bring(self.file({"conversations.json": [tree(), line()]}), self.room)
        self.assertEqual({k: v for k, v in newcomers.bring(self.file({"conversations.json": [tree(), line()]}), self.room).items() if k != "from"}, {"new": [], "newer": 0, "same": 2, "empty": 0})
        later = tree()
        later["mapping"].update(node("g", "f", "assistant", "A pear."))
        later.update(current_node="g", update_time=3000, title="Another name")
        self.assertEqual(newcomers.bring(self.file({"conversations.json": [later]}), self.room)["newer"], 1)
        mine = self.chat("Apples")                            # the name stays as it is here
        self.assertEqual(mine["entries"][-1]["text"], "A pear.")
        self.room._save({**mine, "updated": time.time(), "entries": [*mine["entries"], {"who": "you", "text": "mine"}]})
        later.update(update_time=4000)
        self.assertEqual(newcomers.bring(self.file({"conversations.json": [later]}), self.room)["same"], 1)      # somebody wrote in it here
        self.assertEqual(self.chat("Apples")["entries"][-1]["text"], "mine")
        self.room.throw(self.room._file(mine["id"]))
        self.assertEqual(newcomers.bring(self.file({"conversations.json": [later]}), self.room)["same"], 1)      # and what was deleted does not come back
        self.assertNotIn("Apples", [t["title"] for t in self.room.list()])

    def test_strange_files(self):
        ring = tree()
        ring["mapping"]["a"]["parent"] = "f"                  # goes round for ever
        odd = [None, 5, [], {"mapping": []}, {"mapping": {"a": 3}, "current_node": "a"}, {"chat_messages": [3, {"sender": "human", "content": "x", "text": ["y"]}]}, {"chat": {"history": 4}}, {**line(), "uuid": {"a": 1}, "created_at": "soon", "updated_at": 1e300, "name": 7}]
        said = newcomers.bring(self.file({"conversations.json": [ring, *odd]}), self.room)
        self.assertEqual(len(said["new"]), 2)
        self.assertLessEqual(max(t["updated"] for t in self.room.list()), time.time())
        for wrong in ({"../../evil.py": "x"}, {"conversations.json": "no json"}, {"conversations.json": "[" * 200_000}, {"conversations.json": [{"a": 1}]}):
            with self.assertRaises(CommandError):
                newcomers.bring(self.file(wrong), self.room)
        (self.box / "half.zip").write_bytes(self.file({"conversations.json": [tree()]}).read_bytes()[:-40])
        with self.assertRaises(CommandError):
            newcomers.bring(self.box / "half.zip", self.room)
        with mock.patch.object(newcomers, "MOST", 50), self.assertRaises(CommandError):
            newcomers.bring(self.file({"conversations.json": [tree()]}), self.room)


PAGE = r"""
import json, sys, time
from pathlib import Path
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
box = Path(sys.argv[1])
chats = [{"uuid": str(i), "name": f"Chat number {i}", "created_at": 1_600_000_000 + i * 1000, "updated_at": 1_600_000_000 + i * 1000, "chat_messages": [{"sender": "human", "text": "Hi"}, {"sender": "assistant", "text": "Hello"}]} for i in range(1500)]
(box / "conversations.json").write_text(json.dumps(chats), "utf-8")
harness = Harness(box / "h.db", port=0)
harness.store.set_settings({"toured": True, "simple": False, "picked": True})
answers = ["", str(box / "conversations.json")]
harness.start()
from harness import server
server.Handler._pick = lambda self, what, start="", title="": answers.pop(0)
class Site: origin = f"http://{harness.centre.address}"
browser = _Browser(Site.origin, (1100, 860)); tab = _Tab(browser, PageResult(), Site)
js = lambda code: tab.evaluate(code, 30)
def until(code):
    for _ in range(200):
        if js(code): return True
        tab.pump(0.1)
    raise AssertionError(code + js("document.querySelector('#sheet').innerText"))
press = lambda word, where="#sheet": until("(() => { const b = [...document.querySelectorAll(%s)].find((b) => b.textContent.startsWith(%s)); if (b) b.click(); return Boolean(b); })()" % (json.dumps(where + " button"), json.dumps(word)))
said = {}
try:
    tab.open(harness.centre.launch_address())
    until("Boolean(document.querySelector('.talk-main'))")
    js("import('/js/sheets.js').then((m) => m.settingsSheet())"); press("Bring them in")
    press("Choose the file"); tab.pump(0.5); said["none"] = js("document.querySelector('#sheet .leaving').innerText")
    press("Choose the file"); until("document.querySelector('#sheet').innerText.includes('are here now')")
    said["text"] = js("document.querySelector('#sheet').innerText")
    if len(sys.argv) > 2: tab.screenshot(Path(sys.argv[2] + "/bring.png"))
    until("document.querySelector('.talk-list').innerText.includes('Chat number 1499')")
    said["rows"] = js("(document.querySelector('.talk-list').innerText.match(/Chat number/g) || []).length")
    press("Show more", ".talk-list"); tab.pump(0.3); said["more"] = js("(document.querySelector('.talk-list').innerText.match(/Chat number/g) || []).length")
    press("Take them out again"); until("document.querySelector('#sheet').innerText.includes('They are out again')"); said["left"] = len(harness.centre.talk.list())
finally:
    browser.close(); harness.stop()
print("SAID" + json.dumps(said))
"""


class InTheWindow(unittest.TestCase):
    def test_bringing_many_and_taking_them_out_again(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as box:
            shot = [os.environ["SHOT"]] if os.environ.get("SHOT") else []
            done = subprocess.run([sys.executable, "-c", PAGE, box, *shot], cwd=config.PROJECT_DIR, capture_output=True, text=True, encoding="utf-8", timeout=110, env={**os.environ, "CURLICUE_DATA": box + "\\data", "PYTHONIOENCODING": "utf-8"}, creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertIn("SAID", done.stdout, done.stderr[-1500:])
        said = json.loads(done.stdout.split("SAID")[1])
        self.assertEqual((said["none"], said["rows"], said["more"], said["left"]), ("", 200, 500, 0))
        self.assertIn("1,500 chats are here now", said["text"])


if __name__ == "__main__":
    unittest.main()
