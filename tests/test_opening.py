"""How long a model takes to open: remembered, without the odd ones, and told while it opens."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import speeds


class Opening(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.home = Path(holder.name)
        (self.home / "m.gguf").write_bytes(b"x" * 50)
        self.model = config._build(config.Model, "m", {"name": "M", "path": str(self.home / "m.gguf"), "context": 8192, "about": "x"})
        for patch in (mock.patch.object(config, "DATA_DIR", self.home), mock.patch.dict(config.MODELS, {"m": self.model})):
            patch.start()
            self.addCleanup(patch.stop)

    def note(self, *times, model=None):
        for t in times:
            speeds.note_opening(model or config.MODELS["m"], t)

    def test_the_average_without_the_odd_ones(self):
        self.assertIsNone(speeds.opening("m"))
        self.note(10, 12, 11, 95, 0.5)
        self.assertEqual(speeds.opening("m"), 11)

    def test_only_the_last_ones_count(self):
        self.note(*[40] * 12, *[10] * 12)
        self.assertEqual((speeds.opening("m"), len(json.loads((self.home / "loads.json").read_text())["m"]["took"])), (10, speeds.KEPT))

    def test_other_settings_begin_anew(self):
        self.note(10, 10)
        self.note(99, model=replace(self.model, flags=("-x",)))                              # a try of the tuning
        self.assertEqual(speeds.opening("m"), 10)
        with mock.patch.dict(config.MODELS, {"m": replace(self.model, context=4096)}):
            self.note(4)
            self.assertEqual(speeds.opening("m"), 4)

    def test_private_models_are_never_written_down(self):
        with mock.patch.dict(config.PRIVATE_MODELS, {"m": self.model}):
            self.note(10)
        self.assertFalse((self.home / "loads.json").exists())

    def test_a_broken_file_is_no_trouble(self):
        for bad in ("[1]", "{", '{"m": 3}', '{"m": {"took": ["x", -1]}}'):
            (self.home / "loads.json").write_text(bad)
            self.assertIsNone(speeds.opening("m"), bad)
        self.note(7)
        self.assertEqual(speeds.opening("m"), 7)


if __name__ == "__main__":
    unittest.main()
