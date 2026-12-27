"""The picture maker, with a stand-in for the image model."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import config
from tests.test_server import ServerCase
from harness.models import ModelError, Stopped
import pictures


class FakePictures:
    """Behaves like ModelManager.make_image."""
    def __init__(self):
        self.asked, self.wait, self.error = [], False, None

    def images_ready(self):
        return True

    def make_image(self, prompt, output, width, height, seed, stop):
        self.asked.append((prompt, width, height, seed))
        while self.wait:
            if stop.is_set():
                raise Stopped
            time.sleep(0.01)
        if self.error:
            raise self.error
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(b"\x89PNG fake")
        return {"seconds": 1.5}


class PictureTests(ServerCase, unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        patch = mock.patch.object(config, "PICTURES_DIR", Path(self.temp.name) / "pictures")
        patch.start()
        self.addCleanup(patch.stop)
        self.models = FakePictures()
        self.centre = pictures.PictureMaker(port=0, models=self.models)
        threading.Thread(target=self.centre.serve_forever, args=(0.05,), daemon=True).start()

    def tearDown(self):
        self.centre.shutdown()
        self.centre.server_close()
        self.temp.cleanup()

    def finish(self):
        end = time.time() + 5
        while self.centre.now["state"] in ("loading", "drawing") and time.time() < end:
            time.sleep(0.01)
        return self.centre.now

    def test_make_and_see_a_picture(self):
        self.assertEqual(self.ask("POST", "/api/make", {"prompt": "a red  fox\nin snow", "shape": "wide", "seed": 7}).status, 200)
        now = self.finish()
        self.assertEqual(self.models.asked, [("a red fox in snow", 768, 512, 7)])
        found = json.loads(self.ask("GET", "/api/everything").body)["pictures"]
        self.assertEqual((found[0]["prompt"], found[0]["seed"], found[0]["name"]), ("a red fox in snow", 7, now["made"]))
        reply = self.ask("GET", "/api/picture?name=" + now["made"].replace(" ", "%20"))
        self.assertEqual((reply.status, reply.headers["Content-Type"]), (200, "image/png"))

    def test_only_one_at_a_time_and_stop(self):
        self.models.wait = True
        self.assertEqual(self.ask("POST", "/api/make", {"prompt": "a red fox"}).status, 200)
        self.assertEqual(self.ask("POST", "/api/make", {"prompt": "a blue fox"}).status, 400)
        self.assertEqual(self.ask("POST", "/api/stop", {}).status, 200)
        self.assertEqual(self.finish(), {"state": "idle"})

    def test_failure_is_shown(self):
        self.models.error = ModelError("A chat model is running.")
        self.ask("POST", "/api/make", {"prompt": "a red fox"})
        self.assertEqual(self.finish(), {"state": "failed", "error": "A chat model is running."})

    def test_safety(self):
        for body in ({"prompt": ""}, {"prompt": "x" * 3000}, {"prompt": "a fox", "shape": "../.."}, {}):
            self.assertEqual(self.ask("POST", "/api/make", body).status, 400)
        self.assertEqual(self.ask("POST", "/api/make", {"prompt": "a fox"}, good=False).status, 403)
        self.assertEqual(self.ask("GET", "/", good=False).status, 403)
        self.assertEqual(self.ask("GET", "/").status, 200)
        for name in ("../../config.py", "C:/Windows/Web/Screen/img100.png", "..%5Cx.png"):
            self.assertEqual(self.ask("GET", f"/api/picture?name={name}").status, 404)


if __name__ == "__main__":
    unittest.main()
