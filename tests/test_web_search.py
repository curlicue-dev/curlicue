"""Web reading, without using the internet."""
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

    def test_page_becomes_text(self):
        text = web_search.page_text("<html><style>x{}</style><h1>Title</h1><script>bad()</script><p>One &amp; two</p><ul><li>three</li><li><p>four</p></li><li></li></ul></html>")
        self.assertEqual([line for line in text.splitlines() if line], ["# Title", "One & two", "- three", "- four"])

    def test_search_joins_both_services(self):
        def fetch(address, *_):
            if "stackexchange" in address:
                return '{"items": [{"title": "List &amp; files", "question_id": 5, "body": "<p>How do I</p>"}]}', "application/json"
            return '{"query": {"search": [{"title": "Snake (game)", "snippet": "A <span>snake</span>"}]}}', "application/json"
        with mock.patch.object(web_search, "fetch", side_effect=fetch):
            found = web_search.search("  snake\n game ")
        self.assertEqual([(f["title"], f["address"], f["text"]) for f in found], [
            ("List & files", "https://stackoverflow.com/questions/5", "How do I"), ("Snake (game)", "https://en.wikipedia.org/wiki/Snake_%28game%29", "A snake")])

    def test_one_broken_service_is_not_the_end(self):
        def fetch(address, *_):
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
