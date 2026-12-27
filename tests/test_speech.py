"""Reading aloud: what is said, and that the voice gives its memory back. The last test speaks for real, if the voice is installed."""
import base64
import unittest
from unittest import mock

import config
from harness import monitor, speech, voice
from harness.files import CommandError


class Words(unittest.TestCase):
    def test_signs_are_not_read(self):
        for written, said in {
            "## Plan\n\n**First**, do *this*:\n- one\n- two": "Plan. First, do this: one. two.",
            "Use `git status` now.": "Use git status now.",
            "```python\nprint(1)\n```\nThat is all.": "The code is in the chat. That is all.",
            "Here:\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\nDone": "Here: The table is in the chat. Done.",
            "See [the guide](https://example.com/a?b=1) or https://www.python.org/downloads/": "See the guide or python.org.",
            "Heat to 180 °C for 5–10 min 🎉": "Heat to 180 degrees Celsius for 5 to 10 minutes.",
            "Tokyo $\\rightarrow$ Kyoto": "Tokyo to Kyoto.",
            "1. Boil water\n2. Add salt": "1: Boil water. 2: Add salt.",
            "It costs $25 – not more.": "It costs $25, not more.",
            "Call my_function(x) on 2026-12-27.": "Call my_function(x) on 2026-12-27.",
            "- [x] done\n- [ ] open": "done. open.",
            "🎉": "", "---": ""}.items():
            self.assertEqual(speech.plain(written), said, written)


class Voice(unittest.TestCase):
    def test_too_little_memory(self):
        speaker = speech.Speaker()
        with mock.patch.object(monitor, "free_mb", lambda: 400), mock.patch.object(speech, "ready", lambda: True):
            with self.assertRaises(CommandError):
                speaker.say("Hello")
        self.assertIsNone(speaker.process)

    def test_the_light_voice_steps_in(self):
        speaker = speech.Speaker()
        with mock.patch.object(speech, "light_ready", lambda: True):
            for free, asked, spoken in ((3000, 3, 3), (900, 3, 100), (900, 26, 105), (900, 107, 107)):
                with mock.patch.object(monitor, "free_mb", lambda free=free: free):
                    self.assertEqual(speaker._fitting(asked), spoken)

    def test_nothing_to_say(self):
        with mock.patch.object(speech, "ready", lambda: True):
            self.assertEqual(speech.Speaker().say("🎉"), "")

    @unittest.skipUnless(speech.ready() and voice.ready() and monitor.free_mb() > speech.NEEDS_MB, "no voice, or too little memory")
    def test_it_really_speaks(self):
        speaker = speech.Speaker()
        self.addCleanup(speaker.rest)
        heard = {}
        for who in ("af_heart", "bm_george", *(["light_f1"] if speech.light_ready() else [])):
            heard[who] = base64.b64decode(speaker.say("Fry the vegetables for four minutes.", who))
            self.assertTrue(heard[who].startswith(b"RIFF"))
        self.assertEqual(len(set(heard.values())), len(heard))
        self.assertGreater(len(heard["af_heart"]), 48000)        # more than a second
        speaker.process.kill()                                   # it comes back when it was stopped from outside
        speaker.process.wait(5)
        self.assertTrue(speaker.say("Hello again."))
        speaker.rest()
        self.assertIsNone(speaker.process)
        self.assertFalse(list(config.VOICE_DIR.glob("*")) if config.VOICE_DIR.exists() else [])


if __name__ == "__main__":
    unittest.main()
