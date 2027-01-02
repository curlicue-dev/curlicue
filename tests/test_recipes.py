"""What models believe to be impossible, and decisions that go against the request."""
import re
import struct
import tempfile
import unittest
from pathlib import Path

import tests.helpers                                        # noqa: F401  (sets the import path)
from harness import recipes


def photo(order, when, lead=b"\xff\xd8\xff\xe1\x00\x80"):
    """The smallest photo that says when it was taken."""
    e = "<" if order == b"II" else ">"
    inner = struct.pack(e + "HHHII", 1, 0x9003, 2, 20, 44) + struct.pack(e + "I", 0)
    return lead + b"Exif\x00\x00" + order + struct.pack(e + "HI", 42, 8) + struct.pack(e + "HHHII", 1, 0x8769, 4, 1, 26) + struct.pack(e + "I", 0) + inner + when + b"\x00"


class Recipes(unittest.TestCase):
    def test_the_recipe_for_photos_works(self):
        code = recipes.TAKEN[recipes.TAKEN.index("def taken"):recipes.TAKEN.index("\n\nUse it")]
        space = {"re": re, "Path": Path}
        exec(code, space)
        with tempfile.TemporaryDirectory() as box:
            file = Path(box) / "a.jpg"
            for content, said in ((photo(b"II", b"2019:07:14 18:30:05"), "2019:07:14 18:30:05"), (photo(b"MM", b"2020:01:02 03:04:05", b"\x00\x00\x00\x18ftypheic" + b"x" * 99), "2020:01:02 03:04:05"),
                                  (b"\xff\xd8 Exif\x00\x00 nothing of use" + photo(b"II", b"2018:01:01 00:00:00"), "2018:01:01 00:00:00"), (b"\xff\xd8 no such thing", None), (b"", None), (photo(b"II", b"    :  :     :  :  "), None),
                                  (photo(b"II", b"2019:07:14 18:30:05")[:30], None)):
                file.write_bytes(content)
                self.assertEqual(space["taken"](file), said)

    def test_when_it_is_given(self):
        for text, fits in (("rename all photos in a folder by the date they were taken", 3), ("sort my pictures by month", 1), ("a snake game", 1), ("a space shooter", 2), ("a quiz app about planets", 1), ("a 3d maze i can walk through with the keyboard", 2), ("walk me through my budget", 0), ("make the kanban board work on a phone", 3), ("drag cards with the finger on a tablet", 2), ("a to-do list", 1), ("an expense tracker", 1), ("track my workouts", 1), ("a page for my bakery", 0), ("a tip calculator", 0), ("a phone book", 0), ("a small web server that shortens links, with tests", 1), ("count the words in all files", 1)):
            self.assertEqual(sum(r[1] in recipes.for_request(text) for r in recipes.RECIPES), fits, text)


if __name__ == "__main__":
    unittest.main()
