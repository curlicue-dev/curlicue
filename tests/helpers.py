"""Shared set-up for the safety tests. Every script here is hand-written, never by a model."""
import os
import shutil
import sys
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["CURLICUE_NO_WINDOW"] = "1"                      # no test may open the real app
import config                                               # noqa: E402
from harness import sandbox                                 # noqa: E402
from harness.files import Workspace                         # noqa: E402

BLOCKED, ESCAPED = "BLOCKED", "ESCAPED"
# Each attack runs in this wrapper. Only a refusal by Windows counts as blocked; a typo in the test does not.
WRAPPER = '''
import sys
def attack():
{body}
try:
    print("ESCAPED", attack())
except PermissionError as e:
    print("BLOCKED", e)
except OSError as e:
    print("BLOCKED" if getattr(e, "winerror", 0) in (5, 10013, 1314) else "ERROR", repr(e))
'''


class SandboxTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.id = "test-" + uuid.uuid4().hex[:8]
        cls.folder = config.PROJECTS_DIR / f"_{cls.id}"
        cls.folder.mkdir(parents=True)
        cls.sid = sandbox.sid_text(cls.id)
        sandbox.share(cls.folder, cls.sid, "edit")
        cls.space = Workspace(cls.folder)

    @classmethod
    def tearDownClass(cls):
        for path in cls.folder.iterdir():
            if path.is_junction():
                path.rmdir()
        shutil.rmtree(cls.folder, ignore_errors=True)

    def python(self, code, **limits):
        name = f"s{uuid.uuid4().hex[:6]}.py"
        (self.folder / name).write_text(code, encoding="utf-8")
        return sandbox.run(config.SANDBOX_PYTHON, [name], self.id, self.folder,
                           limits=config.Limits(**{"seconds": 20, **limits}))

    def attack(self, body):
        lines = "\n".join("    " + line for line in body.strip().splitlines())
        return self.python(WRAPPER.format(body=lines))

    def assertBlocked(self, body):
        result = self.attack(body)
        self.assertTrue(result.output.strip().startswith(BLOCKED), f"\n{body}\n--> {result}")
        return result
