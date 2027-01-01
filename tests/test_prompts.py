"""Saved prompts: kept in one file, found again, and never two with one name."""
import tempfile
import unittest
from pathlib import Path

import tests.helpers                                             # noqa: F401  (sets the import path)
from harness.files import CommandError
from harness.saved_prompts import Prompts


class Saved(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.file = Path(box.name) / "deep" / "prompts.json"
        self.prompts = Prompts(self.file)

    def test_saving_changing_and_deleting(self):
        self.assertEqual(self.prompts.view(), [])
        self.prompts.save("/shorter ", "Make this shorter:\n{text}")
        rows = self.prompts.save("Answer a  mail", "Write a friendly answer to {mail}")
        self.assertEqual([r["name"] for r in rows], ["Answer a mail", "shorter"])
        self.prompts.save("brief", "Make it brief", rows[1]["id"])
        again = Prompts(self.file).view()
        self.assertEqual([(r["name"], r["text"]) for r in again], [("Answer a mail", "Write a friendly answer to {mail}"), ("brief", "Make it brief")])
        self.assertEqual([r["name"] for r in self.prompts.drop(again[0]["id"])], ["brief"])

    def test_what_is_refused(self):
        row = self.prompts.save("One", "text")[0]
        for name, text, which in (("", "x", ""), ("x", " ", ""), ("one", "x", ""), ("x" * 61, "x", ""), ("x", "x" * 8001, ""), ("x", "x", "nothing")):
            with self.assertRaises(CommandError):
                self.prompts.save(name, text, which)
        self.assertEqual(self.prompts.view(), [row])
        self.file.write_text("[1, {\"id\": 2}, broken", "utf-8")
        self.assertEqual(self.prompts.view(), [])


if __name__ == "__main__":
    unittest.main()
