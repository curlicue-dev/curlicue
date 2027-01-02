"""What a program printed is packed before a model reads it."""
import random
import time
import unittest
import tests.helpers                                        # noqa: F401  (sets the import path)
from harness.pack import pack


class Packing(unittest.TestCase):
    def test_short_output_stays_as_it_is(self):
        for text in ("", "Hello", "a\nb\nb\nc", "1\n2\n3\n4\n5\n6", "  indented\n\n\nend", "x = 1\n" * 2 + "done"):
            self.assertEqual(pack(text), text)

    def test_numbers_are_never_folded_while_there_is_room(self):
        text = "\n".join(f"Step {n}: loss {n / 7:.3f}" for n in range(100))
        self.assertEqual(pack(text), text)

    def test_the_same_line_again_and_again(self):
        self.assertEqual(pack("start\n" + "waiting for the server\n" * 500 + "ready"), "start\nwaiting for the server\n[the line above came 499 more times]\nready")

    def test_the_same_few_lines_again_and_again(self):
        part = "Traceback (most recent call last):\n  File \"main.py\", line 7, in tick\nKeyError: 'speed'\n"
        self.assertEqual(pack(part * 300), part + "[the 3 lines above came 299 more times]\n")

    def test_colours_and_progress_bars(self):
        bar = "\r".join(f"{n}% |{'#' * (n // 5)}" for n in range(101))
        self.assertEqual(pack(f"\x1b[32mLoading\x1b[0m\r\n{bar}\r\n\x1b[1;31mError:\x1b[0m no file\r\n"), "Loading\n100% |" + "#" * 20 + "\nError: no file\n")

    def test_an_error_in_the_middle_of_a_long_log_is_kept(self):
        rng = random.Random(4)
        word = lambda: "".join(rng.choices("abcdefghij", k=rng.randint(4, 12)))
        log = [" ".join(word() for _ in range(6)) for _ in range(3000)]
        log[1500:1500] = ['  File "game.py", line 88, in move', "    self.x += self.speed", "ValueError: speed is missing"]
        told = pack("\n".join(log), 5000)
        self.assertLessEqual(len(told), 5200)
        for row in ('  File "game.py", line 88, in move', "    self.x += self.speed", "ValueError: speed is missing", log[0], log[-1]):
            self.assertIn(row, told)
        self.assertRegex(told, r"\[2,\d{3} lines left out here, of them these may matter:\]")

    def test_long_logs_that_only_count(self):
        told = pack("begin\n" + "\n".join(f"Saved picture {n} of 9000 in 0.{n % 10} s" for n in range(1, 9001)) + "\nall saved")
        self.assertEqual(told, "begin\nSaved picture 1 of 9000 in 0.1 s\n[8,998 more lines like this, only the numbers differ]\nSaved picture 9000 of 9000 in 0.0 s\nall saved")

    def test_errors_with_different_numbers_are_not_folded(self):
        rows = [f"Error in row {n}: the price is missing, please look at the table again" for n in range(200)]
        self.assertNotIn("only the numbers differ", pack("\n".join(rows), 2000))

    def test_one_endless_line(self):
        self.assertLess(len(pack("x" * 100_000, 5000)), 5200)

    def test_it_is_quick(self):
        rng, began = random.Random(1), time.perf_counter()
        pack("\n".join(rng.choice(("a", "b", "", "tick 7", "Error: no")) for _ in range(60_000)))
        pack("a\n" * 200_000)
        self.assertLess(time.perf_counter() - began, 5)


if __name__ == "__main__":
    unittest.main()
