"""The code names no models and nobody: those belong in machine.toml. What to look for is in there too, so that this file gives nothing away."""
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

import config

HOME = Path(__file__).resolve().parent.parent
KINDS = (".py", ".js", ".css", ".html", ".txt", ".toml", ".svg", ".md")


class Names(unittest.TestCase):
    def test_no_model_is_named_in_the_code(self):
        file = Path(os.environ.get("CURLICUE_MACHINE") or HOME / "machine.toml")      # a second copy of the code has none of its own
        if not file.exists() or not (HOME / ".git").exists():
            self.skipTest("needs machine.toml and git")
        machine = tomllib.loads(file.read_text("utf-8"))
        words = list(machine.get("never_in_code", []))
        for section in ("models", "private", "pictures"):
            words += [table["name"] for table in machine.get(section, {}).values()]
        look = re.compile("|".join(rf"(?<![a-z]){re.escape(w)}(?![a-z])" for w in words), re.I)
        found = []
        listed = subprocess.run([config.GIT, "ls-files", "-co", "--exclude-standard"], cwd=HOME, capture_output=True, text=True, encoding="utf-8")      # what git has or would take
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertFalse({"machine.toml", "linked.json", "downloads.json"} & set(listed.stdout.splitlines()))
        for name in listed.stdout.splitlines():
            if name.endswith(KINDS):
                found += [f"{name}:{n}: {m[0]}" for n, line in enumerate((HOME / name).read_text("utf-8", "replace").splitlines(), 1) for m in look.finditer(line)]
        # The one place that may name models: first ones for somebody who has none. Its own words must not
        starters = json.loads((HOME / "profiles" / "starters.json").read_text("utf-8"))
        self.assertEqual(set(starters), {"checked", "models", "pictures", "painter", "families", "beside", "paints", "strata", "makers"})
        self.assertEqual(set(starters["painter"]), {"name", "address", "bytes", "sha256", "licence"})
        for m in starters["models"]:
            self.assertEqual(set(m) - {"helper", "predicts", "card", "experts", "also"}, {"name", "kind", "maker", "repo", "files", "sees", "about", "bytes", "licence"})
            self.assertLessEqual(set(m.get("helper", {})), {"file", "bytes"})
            self.assertFalse(look.search(m["about"]), m["about"])
        for m in starters["pictures"]:
            self.assertEqual(set(m), {"id", "name", "kind", "maker", "about", "steps", "flags", "edit", "parts"})
            self.assertTrue(all(set(p) == {"flag", "repo", "file", "bytes", "licence"} for p in m["parts"]))
            self.assertFalse(look.search(m["about"]), m["about"])
        for f in starters["families"]:
            self.assertEqual(set(f) - {"no", "makes", "fps", "frame_step", "begins"}, {"id", "match", "about", "steps", "flags", "edit", "parts"})
            self.assertTrue(all(set(p) == {"flag", "repo", "file", "bytes", "licence"} for p in f["parts"]))
            self.assertFalse(look.search(f["about"]), f["about"])
        self.assertEqual(found, [])

    def config(self, text, *show):
        """What config.py makes of a machine.toml, in a fresh Python."""
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "machine.toml"
            if text is not None:
                file.write_text(text.replace("HOME", folder), "utf-8")
            environment = {k: v for k, v in os.environ.items() if k != "CURLICUE_MODELS" and not k.startswith("AGENT_")}
            code = "import config, json; print(json.dumps([" + ", ".join(show) + "], default=str))"
            done = subprocess.run([sys.executable, "-c", code], cwd=HOME, env={**environment, "CURLICUE_MACHINE": str(file)}, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_a_new_computer_without_machine_toml(self):
        none, problem, planner, ready = self.config(None, "config.NO_MODELS", "config.PROBLEM", "config.PLANNER in config.MODELS", "any(m.path.exists() for m in config.MODELS.values())")
        self.assertEqual((none, problem, planner, ready), (True, "", True, False))

    def test_one_model_does_everything(self):
        roles = self.config("[folders]\nhome = 'HOME'\n[models.only]\nname = 'Only'\npath = '{models}/a.gguf'\ncontext = 4096\n",
                            "config.PLANNER", "config.CODER", "config.SECOND_CODER", "config.HELPER", "config.PICTURES", "config.PROBLEM", "config.NO_MODELS")
        self.assertEqual(roles, ["only"] * 4 + ["", "", False])

    def test_mistakes_are_explained(self):
        start = "[folders]\nhome = 'HOME'\n"
        for text, words in (("[models.a\n", "cannot be read"),
                            ("[models.a]\nname = 'A'\npath = 'a'\ncontext = 1\ntemprature = 1\n", "unknown field temprature"),
                            ("[models.a]\nname = 'A'\n", "path"),
                            ("[roles]\ncoder = 'b'\n[models.a]\nname = 'A'\npath = 'a'\ncontext = 1\n", "no such model")):
            self.assertIn(words, self.config(start + text, "config.PROBLEM")[0])



class Licence(unittest.TestCase):
    def test_the_licence_and_the_credit_go_along(self):
        import subprocess
        import config
        self.assertIn("Version 2.0, January 2004", (config.PROJECT_DIR / "LICENSE").read_text("utf-8"))
        self.assertIn("Copyright 2026 Curlicue", (config.PROJECT_DIR / "NOTICE").read_text("utf-8"))
        packed = subprocess.run([str(config.GIT), "check-attr", "export-ignore", "LICENSE", "NOTICE"], cwd=config.PROJECT_DIR, capture_output=True, text=True).stdout
        self.assertEqual(packed.count("unspecified"), 2, packed)


if __name__ == "__main__":
    unittest.main()
