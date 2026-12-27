"""Commands in the <function=...> format."""
import json
import unittest

from harness import native
from harness.commands import HELP, finished, own_format, parse, started
from harness.engine import CHANGE_FIRST, CHANGE_OR_TEST, COMMAND_FIRST

CODE = 'const a = "<b>x</b>";\nif (a < 3 && b > 2) { say(\'</p>\'); }'


class NativeCalls(unittest.TestCase):
    def test_every_command_goes_there_and_back(self):
        values = {"path": "a b/game.js", "content": CODE, "find": "x = 1;\n  y = 2;", "replace": CODE, "text": "two\nlines", "files": "*.js", "lines": "4-9", "to": "b.js", "file": "main.py",
                  "args": '--name "Al"', "keys": "Enter,Up", "size": "512x512", "address": "https://example.com/a"}
        for name, (needed, extra, body) in native.SHAPES.items():
            said = "I will do it.\n\n" + native.call(name, {k: ("one line" if name in ("search", "web_search") and k == "text" else values[k]) for k in needed + extra})
            self.assertTrue(started(said) and finished(said + "\n\nMore"), name)
            command = parse(said)
            self.assertEqual(command.name, name)
            for key in needed + extra:
                wanted = "one line" if name in ("search", "web_search") and key == "text" else values[key]
                self.assertEqual(command.body if key == body else command.values[key], wanted, f"{name} {key}")
            self.assertEqual(native._said(own_format(said)), said)      # the model sees its own words again, or it would have to read everything anew

    def test_the_conversation_is_translated(self):
        system = "Do it.\n\nThe only commands:\n\n" + "\n\n".join(HELP[n].replace("{seconds}", "60") for n in ("read", "write", "run", "done")) + "\n\nHow to work: test it."
        talk = [{"role": "system", "content": system}, {"role": "user", "content": "Make a game"}, {"role": "assistant", "content": f'First.\n\n<write path="a.js">\n{CODE}\n</write>'},
                {"role": "user", "content": "RESULT OF write a.js\nSaved"}]
        kept = json.dumps(talk)
        out = native.outgoing(talk)
        self.assertEqual(json.dumps(talk), kept)
        first = out[0]["content"]
        tools = [json.loads(line) for line in first.split("<tools>\n")[1].split("\n</tools>")[0].splitlines()]
        self.assertEqual([t["function"]["name"] for t in tools], ["read", "write", "run", "done"])
        self.assertIn("stops after 60 seconds", tools[2]["function"]["description"])
        self.assertNotIn("<read path", first)
        self.assertTrue(first.endswith("How to work: test it.") and "Do it." in first)
        self.assertEqual(out[1]["content"], "Make a game")
        self.assertIn(f"First.\n\n<tool_call>\n<function=write>\n<parameter=path>\na.js\n</parameter>\n<parameter=content>\n{CODE}\n</parameter>", out[2]["content"])
        self.assertEqual(out[3]["content"], "<tool_response>\nRESULT OF write a.js\nSaved\n</tool_response>")
        plain = [{"role": "system", "content": "Be kind."}, {"role": "user", "content": "Hi"}]
        self.assertIs(native.outgoing(plain), plain)

    def test_forced_beginnings(self):
        self.assertIn('("write" | "edit" | "problem") ">"', native.grammar(CHANGE_FIRST))
        self.assertIn('"test"', native.grammar(CHANGE_OR_TEST))
        self.assertIn('"open_page"', native.grammar(COMMAND_FIRST))

    def test_a_call_inside_a_file_is_only_text(self):
        inside = f'<write path="notes.md">\n{native.call("delete", {"path": "a.js"})}\n</write>'
        self.assertEqual(parse(inside).name, "write")

    def test_a_reply_that_was_cut_off_does_nothing(self):
        half = native.call("write", {"path": "a.js", "content": CODE})[:-60]
        self.assertTrue(started(half) and not finished(half))
        self.assertIsNone(parse(half))


if __name__ == "__main__":
    unittest.main()
