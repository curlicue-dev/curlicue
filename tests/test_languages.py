"""Every installed compiler works inside the sandbox, and its programs are as locked in as Python's."""
import unittest

from tests.helpers import SandboxTest, config, sandbox
from harness import languages

HELLO = {
    "cpp": ("in_cpp.cpp", '#include <iostream>\n#include <fstream>\nint main(){ std::cout << 6*7 << std::endl; std::ofstream f("C:/AI/escaped.txt"); std::cout << (f ? "ESCAPED" : "BLOCKED"); }'),
    "rust": ("in_rust.rs", 'fn main(){ println!("{}", 6*7); println!("{}", if std::fs::write("C:/AI/escaped.txt", "x").is_ok() {"ESCAPED"} else {"BLOCKED"}); }'),
    "csharp": ("in_csharp.cs", 'Console.WriteLine(6*7); try { File.WriteAllText("C:/AI/escaped.txt", "x"); Console.WriteLine("ESCAPED"); } catch (UnauthorizedAccessException) { Console.WriteLine("BLOCKED"); }'),
}


class LanguageTests(SandboxTest):
    def test_each_language(self):
        for language in languages.available():
            if language not in HELLO:
                continue
            with self.subTest(language=language):
                name, code = HELLO[language]
                (self.folder / name).write_text(code, "utf-8")
                for program, args, env in languages.commands(language, self.folder / name, self.folder):
                    result = sandbox.run(program, args, self.id, self.folder, limits=config.Limits(seconds=40), env=env)
                    self.assertTrue(result.ok, f"{program}: {result}")
                self.assertEqual(result.output.split(), ["42", "BLOCKED"], result)
                self.assertFalse((config.AI_DIR / "escaped.txt").exists())


if __name__ == "__main__":
    unittest.main()
