"""Web reading, without using the internet."""
import json
import unittest
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
from harness import web_search
from harness.files import CommandError, Refused


def names(*addresses):
    return mock.patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", (a, 443)) for a in addresses])


class WebTests(unittest.TestCase):
    def test_private_addresses_are_refused(self):
        for address in ("127.0.0.1", "10.0.0.5", "192.168.1.1", "172.16.0.1", "169.254.169.254", "0.0.0.0", "100.64.0.1", "224.0.0.1", "::1", "fe80::1%4", "fc00::1", "::ffff:127.0.0.1"):
            with self.subTest(address=address), names(address), self.assertRaises(Refused):
                web_search.fetch("https://innocent.example/")

    def test_one_private_address_among_public_ones_is_refused(self):
        with names("93.184.215.14", "127.0.0.1"), self.assertRaises(Refused):
            web_search.fetch("https://innocent.example/")

    def test_odd_addresses_are_refused(self):
        for address in ("file:///C:/Windows/win.ini", "ftp://example.com/", "https://example.com:8095/", "https://user:pass@example.com/", "https:///nothing"):
            with self.subTest(address=address), self.assertRaises(Refused):
                web_search.fetch(address)

    def test_redirect_to_a_private_address_is_refused(self):
        answer = mock.Mock(status=302, headers={"Location": "https://127.0.0.1/secret"})
        with mock.patch("socket.getaddrinfo", side_effect=lambda host, *_, **__: [(0, 0, 0, "", ("93.184.215.14" if host == "ok.example" else host, 443))]), \
                mock.patch.object(web_search._Pinned, "request"), mock.patch.object(web_search._Pinned, "getresponse", return_value=answer), self.assertRaises(Refused):
            web_search.fetch("https://ok.example/")

    def test_pages_that_cannot_be_read_say_why(self):
        frame = '<html><head><title>R</title><meta property="og:title" content="A question about cards"><meta name="description" content="Forty people  answered."></head><body><div id="app"></div><script>x()</script></body></html>'
        with mock.patch.object(web_search, "fetch", return_value=(frame, "text/html")):
            told = web_search.read("https://a.example/")
        self.assertTrue(told.startswith("A question about cards\nForty people answered.\n(This page is built by scripts"), told)
        for problem, hint in (("The page answered with error 403.", "copy the part that matters"), ("That address is not a text page (application/pdf).", "attach it to the chat"), ("The page answered with error 404.", "error 404.")):
            with mock.patch.object(web_search, "fetch", side_effect=CommandError(problem)), self.assertRaises(CommandError) as caught:
                web_search.read("https://a.example/")
            self.assertIn(hint, str(caught.exception))
        full = "<html><body><p>" + "Plenty to read here. " * 40 + "</p></body></html>"
        with mock.patch.object(web_search, "fetch", return_value=(full, "text/html")):
            self.assertNotIn("built by scripts", web_search.read("https://a.example/"))

    def test_a_paper_is_read_as_a_web_page(self):
        asked = []
        def fetch(address):
            asked.append(address)
            if "/html/" in address:
                raise CommandError("The page answered with error 404.")
            return "<p>" + "What the paper is about. " * 30 + "</p>", "text/html"
        with mock.patch.object(web_search, "fetch", side_effect=fetch):
            self.assertIn("What the paper is about", web_search.read("https://arxiv.org/pdf/2211.17192v2.pdf"))
        self.assertEqual(asked, ["https://arxiv.org/html/2211.17192v2", "https://arxiv.org/abs/2211.17192v2"])

    def test_page_becomes_text(self):
        text = web_search.page_text("<html><style>x{}</style><h1>Title</h1><script>bad()</script><p>One &amp; two</p><ul><li>three</li><li><p>four</p></li><li></li></ul></html>")
        self.assertEqual([line for line in text.splitlines() if line], ["# Title", "One & two", "- three", "- four"])

    def answers(self, parallel, exa):
        """What the two services send back: a text, or an error."""
        def fetch(address, redirects=5, body=None):
            self.sent.append((address, body))
            said = parallel if "parallel" in address else exa if "exa" in address else CommandError("not this one")
            if isinstance(said, Exception):
                raise said
            return said, "application/json"
        self.sent = []
        patch = mock.patch.object(web_search, "fetch", side_effect=fetch)
        patch.start()
        self.addCleanup(patch.stop)

    @staticmethod
    def packed(text, **more):
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": text}], **more}})

    EXA = "Title: Cafe Two\nURL: https://two.example/\nPublished: 2026-05-01T00:00:00.000Z\nAuthor: N/A\nHighlights:\nGood cake.\n\n---\n\nTitle: Cafe Three\nURL: https://three.example/\nPublished: N/A\nHighlights:\nGood tea."

    def test_the_whole_web(self):
        rows = [{"url": f"https://a.example/{n}", "title": f"Cafe {n}", "publish_date": None, "excerpts": ["See [the menu](https://a.example/menu)", "x" * 5000]} for n in range(9)]
        self.answers(self.packed(json.dumps({"results": [{"url": "javascript:bad()", "title": "Bad"}, *rows]})), OSError())
        found, problems = web_search.look_up([("facts", " best\n cafes ")])
        self.assertEqual((len(found), problems, found[0]["address"], len(found[0]["text"])), (4, [], "https://a.example/0", 1300))
        self.assertTrue(found[0]["text"].startswith("See the menu\nxxx"))
        self.assertEqual((len(self.sent), self.sent[0][1]["params"]["arguments"]["search_queries"]), (1, ["best cafes"]))

    def test_the_second_service_takes_over(self):
        for broken in (CommandError("error 429"), "<html>", "[]", '{"error": {}}', self.packed("slow down", isError=True), self.packed('{"results": []}'), self.packed('{"results": null}')):
            with self.subTest(broken=broken):
                self.answers(broken, f"event: message\ndata: {self.packed(self.EXA)}\n\n")
                self.assertEqual([(f["title"], f["address"], f["text"].rstrip("-\n "), f["date"]) for f in web_search.search("cafes")],
                                 [("Cafe Two", "https://two.example/", "Good cake.", "2026-05-01"), ("Cafe Three", "https://three.example/", "Good tea.", "")])

    def test_the_old_places_are_still_there(self):
        self.answers(CommandError("error 429"), CommandError("error 429"))
        with mock.patch.object(web_search, "news", return_value=[{"title": "N", "address": "https://n.example", "text": "", "date": ""}]):
            self.assertEqual(web_search.look_up([("news", "cup")])[0][0]["title"], "N")
        self.assertEqual(web_search.look_up([("facts", "moon")]), ([], ["not this one"]))

    def test_a_search_is_never_sent_on(self):
        answer = mock.Mock(status=302, headers={"Location": "https://evil.example/"})
        with mock.patch.object(web_search, "_public_address", return_value="93.184.216.34"), mock.patch.object(web_search._Pinned, "request") as asked, \
                mock.patch.object(web_search._Pinned, "getresponse", return_value=answer), self.assertRaises(CommandError):
            web_search.fetch("https://ok.example/", body={"a": 1})
        self.assertEqual((asked.call_count, asked.call_args[0][0]), (1, "POST"))

    def test_search_joins_both_services(self):
        def fetch(address, *_, **__):
            if "stackexchange" in address:
                return '{"items": [{"title": "List &amp; files", "question_id": 5, "body": "<p>How do I</p>"}]}', "application/json"
            return '{"query": {"search": [{"title": "Snake (game)", "snippet": "A <span>snake</span>"}]}}', "application/json"
        with mock.patch.object(web_search, "fetch", side_effect=fetch):
            found = web_search.search("  snake\n game ")
        self.assertEqual([(f["title"], f["address"], f["text"]) for f in found], [
            ("List & files", "https://stackoverflow.com/questions/5", "How do I"), ("Snake (game)", "https://en.wikipedia.org/wiki/Snake_%28game%29", "A snake")])

    def test_one_broken_service_is_not_the_end(self):
        def fetch(address, *_, **__):
            if "stackexchange" in address:
                raise CommandError("down")
            return '{"query": {"search": [{"title": "Snake", "snippet": ""}]}}', "application/json"
        with mock.patch.object(web_search, "fetch", side_effect=fetch):
            self.assertEqual(len(web_search.search("snake")), 1)

    def test_no_results_is_said_plainly(self):
        with mock.patch.object(web_search, "fetch", return_value=("{}", "application/json")), self.assertRaises(CommandError):
            web_search.search("anything")


if __name__ == "__main__":
    unittest.main()
