"""The news of each version, for the message after an update."""
import unittest

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import news
from harness.updater import number


class News(unittest.TestCase):
    def test_reading(self):
        text = "# Title\n\nAbout this file\n\n## 2.0.0\n\nBig one.\n\n### New\n- **Chat**: faster\n- More\n\n### Fixed\n- A crash\n\n## 1.0.0\n- First\n"
        self.assertEqual(news.read(text), [{"version": "2.0.0", "words": ["Big one."], "new": ["Chat: faster", "More"], "fixed": ["A crash"]}, {"version": "1.0.0", "words": [], "new": ["First"], "fixed": []}])
        self.assertEqual(news.read(""), [])

    def test_this_version_is_told_about(self):
        found = news.read()
        versions = [number(n["version"]) for n in found]
        self.assertEqual(found[0]["version"], config.VERSION, "write down in docs/NEWS.md what is new")
        self.assertEqual(versions, sorted(versions, reverse=True))
        self.assertEqual(found[-1]["version"], "1.0.0")
        self.assertTrue(all(versions) and all(n["new"] or n["fixed"] for n in found))


if __name__ == "__main__":
    unittest.main()
