"""Takes the pictures of the phone page for the website: docs/art/phone-chat.png, phone-cook.png and phone-toy.png. All chats in them are made up.
It uses the small server and the browser of the tests. Usage: python tools/phone_pictures.py"""
import json
import sys
import unittest
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
from tests.test_phone import ThePage                          # noqa: E402
from tools.pictures import SOUP                               # noqa: E402


class Pictures(ThePage):
    def runTest(self):
        for title, asked, said in (("Ten French words", "Ten words?", "Sure."), ("A weekend by the sea", "Two days?", "Sure."), ("Soup for a rainy day", "I have lentils and a tin of tomatoes. What can I cook tonight?", SOUP)):
            self.talk.add(title, [("you", asked), ("model", said)])
        js, wait, shot, result, tab = self.on_a_phone(self.ready())
        tab.pump(0.5)

        def take(name, seconds=0.8):
            js("document.activeElement?.blur()")
            tab.pump(seconds)
            tab.screenshot(HOME / "docs" / "art" / f"phone-{name}.png")
        press = lambda words: js(f"[...document.querySelectorAll('button')].filter((b) => b.getClientRects().length).find((b) => b.textContent.trim().startsWith({json.dumps(words)})).click()")
        wait("document.querySelectorAll('.talks button').length >= 3")
        press("Soup for")
        wait("document.querySelector('.tool-recipe')")
        js("document.querySelector('main').scrollTop = 0; scrollTo(0, 0)")
        take("chat")
        press("Start cooking")
        tab.pump(0.6)
        press("Next")
        tab.pump(0.5)
        press("Next")
        take("cook")
        press("Back to chat")
        tab.pump(0.5)
        js("document.querySelector('[aria-label=\\'All chats\\']').click()")
        tab.pump(0.5)
        press("Toys")
        tab.pump(1)
        press("Pinball")
        take("toy", 2.5)
        print("errors:", [e for e in result.errors if "favicon" not in e])


if __name__ == "__main__":
    sys.exit(not unittest.TextTestRunner().run(Pictures()).wasSuccessful())
