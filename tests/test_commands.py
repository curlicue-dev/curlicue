"""Reading command tags out of model replies."""
import unittest

from harness import commands
from harness.commands import Tools, cut_middle, finished, line_range, never_closed, parse, impossible_check
from harness.files import CommandError, Refused
from tests.helpers import SandboxTest, config


class Parsing(unittest.TestCase):
    def test_checks_that_can_never_pass(self):
        bad = ["assertEqual(game.snake[0], {x: game.snake[0].x + 1, y: 2});", "  assertEqual(score, score + 10);", "self.assertEqual(a.n, a.n - 1)"]
        good = ["assertEqual(score, before + 10);", "assertEqual(items, sorted(items))", "assertEqual(add(2, 3), 2 + 3)", "assertEqual(n, n2 + 1)", "assertEqual(5, x + 5)", "assertEqual(x, box.x + 1)"]
        self.assertEqual([bool(impossible_check(x)) for x in bad + good], [True] * 3 + [False] * 6)

    def test_checks_that_exclude_each_other(self):
        first = 'assertEqual(game.bubbles[0].color, undefined, "why");\n'
        bad = [first + "// a note\nassert(typeof game.bubbles[0].color === 'string', 'text');", first + "assert(game.bubbles[0].color);", first + "assert(game.bubbles[0].color !== undefined);"]
        good = [first + "game.step(1);\nassert(game.bubbles[0].color);", first + "assert(game.bubbles[0].colors);", first + "assert(typeof game.bubbles[0].color === 'undefined');",
                first + "assertEqual(game.bubbles[0].color, undefined);", first + "assert(!game.bubbles[0].color);", "self.assertEqual(a.b, None)\nself.assertFalse(a.b)"]
        self.assertEqual([bool(impossible_check(x)) for x in bad + good], [True] * 3 + [False] * 6)

    def test_forgotten_closing_tag(self):
        text = '<write path="a.js">\nlet a = 1;\nif (a < 2) { a = 3; }\n'
        with self.assertRaises(CommandError):
            parse(text)                                          # perhaps cut off: never save half a file
        for end in ("", "</", "</wri", "</write"):
            command = parse(text + end, complete=True)
            self.assertEqual(command.body.strip(), "let a = 1;\nif (a < 2) { a = 3; }")
        with self.assertRaises(CommandError):
            parse(text + "\n<test/>", complete=True)             # another command follows, so it is not clear where the file ends

    def test_simple(self):
        command = parse('I will look first.\n<read path="game.js" lines="3-9"/>')
        self.assertEqual((command.name, command.values), ("read", {"path": "game.js", "lines": "3-9"}))

    def test_code_with_tags_survives(self):
        code = '<html>\n<body>&amp; a < b && c > d\n<script>"</write>"</script>\n</body>'
        self.assertEqual(parse(f'<write path="a.html">\n{code}\n</write>').body, code)

    def test_only_first_command_counts(self):
        text = '<write path="a.js">\nlet a = 1;\n</write>\n\n<write path="b.js">\nlet b = 2;\n</write>'
        command = parse(text)
        self.assertEqual((command.values["path"], command.body), ("a.js", "let a = 1;"))
        self.assertTrue(finished(text))
        self.assertFalse(finished('<write path="a.js">\nlet a = 1;\n</write>'))
        self.assertFalse(finished('<write path="a.js">\nconst s = "<read path=";'))
        self.assertFalse(finished("<problem>\nThe test is wrong."))
        self.assertTrue(finished("<problem>\n" + "Wait, let me think again. " * 60))          # it never ends by itself
        self.assertFalse(finished('<write path="a.js">\n' + "let a = 1;\n" * 300))

    def test_edit(self):
        command = parse('<edit path="a.py">\n<find>\n    x = 1\n</find>\n<replace>\n    x = 2\n    y = 3\n</replace>\n</edit>')
        self.assertEqual((command.values["find"], command.values["replace"]), ("    x = 1", "    x = 2\n    y = 3"))

    def test_edit_can_delete_lines(self):
        self.assertEqual(parse('<edit path="a.py">\n<find>\nx\n</find>\n<replace>\n</replace>\n</edit>').values["replace"], "")

    def test_fences_removed(self):
        self.assertEqual(parse('```xml\n<write path="a.py">\n```python\nx = 1\n```\n</write>\n```').body, "x = 1")

    def test_indentation_kept(self):
        self.assertEqual(parse('<write path="a.py">\n\n  x\n</write>').body, "\n  x")

    def test_broken(self):
        for text in ('<write path="a.js">\nlet a', "<read path=game.js>", '<edit path="a">\n<find>x</find>\n</edit>'):
            with self.assertRaises(CommandError):
                parse(text)
        self.assertIsNone(parse("Just words, no command. a < b"))

    def test_done(self):
        self.assertEqual(parse("<done>\nMade it.\n</done>").body, "Made it.")
        self.assertEqual(parse("<done>\nMade it.").body, "Made it.")
        self.assertEqual(parse("<test/>").name, "test")

    def test_small_helpers(self):
        self.assertEqual((line_range("4-9"), line_range("4"), line_range("4-"), line_range(None)), ((4, 9), (4, 4), (4, None), (None, None)))
        self.assertIn("cut from the middle", cut_middle("x" * 9000, 100))


class Running(SandboxTest):
    def run_text(self, tools, text):
        return tools.execute(parse(text))

    def test_files(self):
        tools = Tools(self.space, ("write", "edit", "read", "list"))
        self.run_text(tools, '<write path="a.py">\nspeed = 5\n</write>')
        self.assertIn("+speed = 8", self.run_text(tools, '<edit path="a.py">\n<find>\nspeed = 5\n</find>\n<replace>\nspeed = 8\n</replace>\n</edit>'))
        self.assertIn("speed = 8", self.run_text(tools, '<read path="a.py"/>'))
        self.assertIn("syntax error", self.run_text(tools, '<write path="b.py">\ndef (\n</write>'))
        with self.assertRaises(Refused):
            self.run_text(tools, '<delete path="a.py"/>')
        with self.assertRaises(Refused):
            self.run_text(tools, '<write path="tests/test_x.py">\nx\n</write>')

    def test_test_writer_may_only_write_its_file(self):
        tools = Tools(self.space, ("write",), only_write="tests/test_x.py")
        self.run_text(tools, '<write path="tests/test_x.py">\nx = 1\n</write>')
        with self.assertRaises(Refused):
            self.run_text(tools, '<write path="a.py">\nx\n</write>')


class NeverClosed(unittest.TestCase):
    def test_it_names_the_place(self):
        for text, place in (("let a = 1;\n/* note\nlet b = 2;\n", "comment that starts in line 2"), ("function a() {\n  if (b) {\n  }\n", "the { in line 1"), ("x('}');\ny(`${z({ a: 1 })} } `);\n// {\ngo([1, 2);\n", ""),
                            ("a(`\n text ${b} {", "the ` in line 1"), ("let s = \"it's /* fine\"; f(() => { return '\\'{'; });", ""), ("", "")):
            found = never_closed(text)
            self.assertTrue(found.find(place) >= 0 if place else found == "", (text, found))

    def test_whole_scripts_have_nothing_open(self):
        for file in (config.PROJECT_DIR / "ui" / "js").glob("*.js"):
            self.assertEqual(never_closed(file.read_text(encoding="utf-8")), "", file.name)


class OwnFormat(unittest.TestCase):
    """Slips that a real model made on 25 December 2026."""

    def test_a_format_of_its_own_is_understood(self):
        found = commands.parse('I look.\n<|tool_call>call:read path="game.js" lines="1-95"<tool_call|>')
        self.assertEqual((found.name, found.values), ("read", {"path": "game.js", "lines": "1-95"}))
        self.assertEqual(commands.parse("<|tool_call>call:test<tool_call|>").name, "test")
        self.assertIsNone(commands.parse("I say <|tool_call>"))

    def test_another_format_of_its_own_is_understood(self):
        """Real replies of 26 December 2026, made shorter."""
        param = lambda name, value: f'<param name="{name}">{value}</param>'
        edit = "I'll update ui.js.\n<function name=\"edit\">" + param("path", "ui.js") + param("find", "<![CDATA[  a < b;\n  c();]]>") + param("replace", "<![CDATA[  a > b;\n</p>\n  d();]]>") + "</function>"
        found = commands.parse(edit)
        self.assertEqual((found.name, found.values), ("edit", {"path": "ui.js", "find": "  a < b;\n  c();", "replace": "  a > b;\n</p>\n  d();"}))
        self.assertTrue(commands.finished(edit))
        for end in range(len(edit) - 1):                         # nothing is taken for complete while it still streams in
            self.assertFalse(commands.finished(edit[:end]), edit[:end])
        self.assertTrue(commands.started(edit[:40]))
        found = commands.parse('<function name="write">' + param("path", "rules.js") + param("content", "<![CDATA[class A {\n  b = \"x\";\n}\n]]>") + "</function>")
        self.assertEqual((found.name, found.values, found.body.rstrip("\n")), ("write", {"path": "rules.js"}, 'class A {\n  b = "x";\n}'))
        for text, name, values in (('<function name="read path="rules.js"/>', "read", {"path": "rules.js"}), ('<function name="test"/>', "test", {}), ('<function name="test"></function>', "test", {}),
                                   ('<function name="search">' + param("text", "speed") + "</function>", "search", {"text": "speed"})):
            found = commands.parse(text)
            self.assertEqual((found.name, found.values), (name, values))
        self.assertEqual(commands.parse('<function name="done">' + param("summary", "All &lt;b&gt; is made.") + "</function>").body, "All <b> is made.")

    def test_a_stray_bracket_before_a_command(self):
        self.assertEqual(commands.parse('I look.\n><read path="a.js"/>').values, {"path": "a.js"})
        self.assertEqual(commands.parse('<write path="a.txt">\n><read path="a.js"/>\n</write>').body, '><read path="a.js"/>')

    def test_that_format_inside_a_file_is_just_code(self):
        code = 'text = \'<function name="test"/>\''
        self.assertEqual(commands.parse(f'<write path="a.py">\n{code}\n</write>').body, code)
        self.assertEqual(commands.parse('<function name="write"><param name="path">a.py</param><param name="content"><![CDATA[' + code + "]]></param></function>").body, code)

    def test_a_reply_stops_when_its_command_is_complete(self):
        for text in ("<test/>\n", '<list path=""/>\n', '<write path="a.js">\nx\n</write>\n', "<|tool_call>call:test<tool_call|>"):
            self.assertTrue(commands.finished(text), text)
        for text in ("<test/>", '<write path="a.js">\nx\n', "Let me look first.\n"):
            self.assertFalse(commands.finished(text), text)

    def test_the_example_is_never_saved(self):
        import tempfile
        from harness.files import CommandError, Workspace
        space = Workspace(tempfile.mkdtemp())
        space.write("game.js", "let a = 1;\n")
        tools = commands.Tools(space, ("write",))
        for _ in range(3):
            with self.assertRaises(CommandError):
                tools.execute(commands.parse('<write path="game.js">\nthe whole file\n</write>'))
        self.assertEqual(space.read_text("game.js"), "let a = 1;\n")


if __name__ == "__main__":
    unittest.main()
