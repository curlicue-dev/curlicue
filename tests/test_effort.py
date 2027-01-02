"""How hard a model thinks: the levels come from its template, and the usual one changes nothing."""
import struct
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import config
from harness import effort
from harness.room import Room

NAMED = """{%- set e = reasoning_effort|default('xhigh') %}
{%- if reasoning_effort not in ('xhigh', 'medium', 'low') %}{{ raise_exception('no') }}{%- endif %}"""
ANY = """{%- if reasoning_effort is not defined %}{%- set reasoning_effort = "medium" %}{%- endif %}Reasoning: {{ reasoning_effort }}"""


class Effort(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home = Path(holder.name)

    def model(self, template, **more):
        text = lambda words: struct.pack("<Q", len(words.encode())) + words.encode()
        path = self.home / f"{abs(hash(template))}.gguf"
        path.write_bytes(b"GGUF" + struct.pack("<IQQ", 3, 0, 1) + text("tokenizer.chat_template") + struct.pack("<I", 8) + text(template))
        return config.Model("m", "M", path, 32768, thinks=1000, **more)

    def test_levels_of_the_template(self):
        keys = lambda model: ([level["key"] for level in effort.choices(model)["levels"]], effort.choices(model)["usual"])
        self.assertEqual(keys(self.model(NAMED)), (["low", "medium", "xhigh"], "xhigh"))
        self.assertEqual(keys(self.model(NAMED, effort="medium")), (["low", "medium", "xhigh"], "medium"))
        self.assertEqual(keys(self.model(ANY)), (["low", "medium", "high"], "medium"))
        self.assertEqual(keys(self.model("{{ enable_thinking }}")), (["low", "medium", "high"], "medium"))
        self.assertIsNone(effort.choices(self.model(NAMED, can_think=False)))

    def test_the_usual_level_changes_nothing(self):
        for model in (self.model(NAMED, effort="medium"), self.model("{{ enable_thinking }}")):
            for wanted in (True, "medium", "nonsense", 7):
                self.assertEqual(effort.asked(effort.chosen(wanted, model), model), {})
        self.assertIs(effort.chosen("low", self.model(NAMED, can_think=False)), False)
        self.assertIs(effort.chosen(False, self.model(NAMED)), False)

    def test_what_a_level_asks(self):
        named, plain = self.model(NAMED, effort="medium"), self.model("{{ enable_thinking }}")
        self.assertEqual(effort.asked("low", named), {"effort": "low", "budget": 1000})
        self.assertEqual(effort.asked("xhigh", named), {"effort": "xhigh", "budget": 2000})
        self.assertEqual((effort.asked("low", plain), effort.asked("high", plain)), ({"budget": 400}, {"budget": 3000}))

    def test_long_thinking_leaves_room_for_the_answer(self):
        model = self.model("{{ enable_thinking }}")
        for used, budget in ((500, 3000), (32768 - 4096 - 1800, 1800), (32000, 1000)):
            room = Room(catalogue={"m": replace(model)})
            room.entries = [{"who": "you", "text": "Why?"}, {"who": "model", "text": ""}]
            room.models = mock.Mock(catalogue={"m": model}, count_tokens=lambda *_: used)
            room._talk(0, None, "m", "high")
            self.assertEqual(room.models.chat.call_args.kwargs["budget"], budget)

    def test_what_the_model_is_sent(self):
        from harness.models import ModelManager
        manager, sent = ModelManager(), []
        manager.catalogue, manager.key = {"m": self.model(NAMED, effort="medium")}, "m"

        def post(path, body, **_):
            sent.append(body)
            raise OSError("enough")
        with mock.patch.object(manager, "_post", post):
            for more in ({}, {"effort": "low", "budget": 1000}):
                with self.assertRaises(Exception):
                    manager.chat([{"role": "user", "content": "Hi"}], thinking=True, **more)
        self.assertEqual([(b["chat_template_kwargs"]["reasoning_effort"], b["thinking_budget_tokens"]) for b in sent], [("medium", 1000), ("low", 1000)])

    def test_a_model_that_cannot_stop_thinking_gets_a_limit(self):
        """FOUND: its template knew no switch, so it thought until no room was left for the answer, and every answer was empty."""
        from harness.models import ALWAYS_THINKS, ModelManager
        always, never = self.model(ANY), self.model("plain words")
        self.assertEqual([effort.always_thinks(m) for m in (always, never, self.model("{{ enable_thinking }} <think>"), self.model(ANY, can_think=False), self.model(ANY, engine="strata"))],
                         [True, False, False, False, False])
        for model, limit in ((always, ALWAYS_THINKS), (never, 0)):
            manager, sent = ModelManager(), []
            manager.catalogue, manager.key = {"m": model}, "m"

            def post(path, body, **_):
                sent.append(body)
                raise OSError("enough")
            with mock.patch.object(manager, "_post", post), self.assertRaises(Exception):
                manager.chat([{"role": "user", "content": "Hi"}], thinking=False, max_tokens=5000, schema={"type": "object"})
            self.assertEqual((sent[0].get("thinking_budget_tokens", 0), sent[0]["max_tokens"], "reasoning_budget_message" in sent[0]), (limit, 5000 + limit, bool(limit)))


if __name__ == "__main__":
    unittest.main()
