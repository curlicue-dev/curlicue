"""Safe connections where Windows does not have the root certificate yet. Nothing here goes online."""
import socket
import ssl
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

from harness import trust

# Two pretend roots, made for this test. Nobody has their key any more. The first ran out in 2021, the second is good until 2099
GONE = """-----BEGIN CERTIFICATE-----
MIIBhDCCASmgAwIBAgIUL1Yb0saV2S1ZI+b2mE2f8zWCiuowCgYIKoZIzj0EAwIw
FzEVMBMGA1UEAwwMUHJldGVuZCBnb25lMB4XDTIwMDEwMTAwMDAwMFoXDTIxMDEw
MTAwMDAwMFowFzEVMBMGA1UEAwwMUHJldGVuZCBnb25lMFkwEwYHKoZIzj0CAQYI
KoZIzj0DAQcDQgAE2luwwvIm15ihCewkGg3uter8CJHY5lgVieWEDcq4Mj2vTTRy
DSxO/eMaxWx5w2QxMoNvDRLfWPNOjhl2X93P+qNTMFEwHQYDVR0OBBYEFNDiG0gU
oYo9iRzjNyxgGGK7VfOeMB8GA1UdIwQYMBaAFNDiG0gUoYo9iRzjNyxgGGK7VfOe
MA8GA1UdEwEB/wQFMAMBAf8wCgYIKoZIzj0EAwIDSQAwRgIhAI5vRZN4zAXz7YZJ
jwg/cPiHDpXnoQ18JhKRbQ0hfx1rAiEA5kMXM9YQ7hQRo2wYpgks96Go0hkQr99B
5Wt9oEMdxN0=
-----END CERTIFICATE-----
"""
GOOD = """-----BEGIN CERTIFICATE-----
MIIBhjCCASugAwIBAgIUDbbnczJrfjvpQAFJHejFaTwkLukwCgYIKoZIzj0EAwIw
FzEVMBMGA1UEAwwMUHJldGVuZCBnb29kMCAXDTIwMDEwMTAwMDAwMFoYDzIwOTkw
MTAxMDAwMDAwWjAXMRUwEwYDVQQDDAxQcmV0ZW5kIGdvb2QwWTATBgcqhkjOPQIB
BggqhkjOPQMBBwNCAATaW7DC8ibXmKEJ7CQaDe616vwIkdjmWBWJ5YQNyrgyPa9N
NHINLE794xrFbHnDZDEyg28NEt9Y806OGXZf3c/6o1MwUTAdBgNVHQ4EFgQU0OIb
SBShij2JHOM3LGAYYrtV854wHwYDVR0jBBgwFoAU0OIbSBShij2JHOM3LGAYYrtV
854wDwYDVR0TAQH/BAUwAwEB/zAKBggqhkjOPQQDAgNJADBGAiEA9BQkZ7EiKw5x
sPftc5KyMiONy65BWRHRNg+8FkpmMZUCIQCz+tcQN1/g6XkceJnZ4qWY8JJTbA7K
N94OFuFjUBgSHg==
-----END CERTIFICATE-----
"""
BAD = urllib.error.URLError(ssl.SSLCertVerificationError(1, "certificate verify failed"))


class TrustTest(unittest.TestCase):
    def setUp(self):
        trust.Checked.second.clear()
        self.addCleanup(trust.Checked.second.clear)
        self.tried = []

    def ask(self, *answers):
        """Opens a page. Every connection gets the next one of these answers."""
        left = list(answers)

        def connect(handler, kind, request, **settings):
            self.tried.append(settings.get("context"))
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        with mock.patch.object(trust.Checked, "do_open", connect), mock.patch.object(trust, "_ask_windows") as asked:
            try:
                return trust.Checked().https_open(urllib.request.Request("https://example.com/a")), asked.call_count
            except urllib.error.URLError as error:
                return error, asked.call_count

    def test_good_connection_is_not_touched(self):
        self.assertEqual(self.ask("page"), ("page", 0))
        self.assertEqual(trust.Checked.second, {})

    def test_missing_root_is_found_and_remembered(self):
        self.assertEqual(self.ask(BAD, "page"), ("page", 0))
        self.assertEqual(self.ask("again"), ("again", 0))
        self.assertIs(self.tried[-1], self.tried[-2])

    def test_windows_is_asked_when_our_own_do_not_help(self):
        self.assertEqual(self.ask(BAD, BAD, "page"), ("page", 1))

    def test_never_without_a_check(self):
        error, _ = self.ask(BAD, BAD, BAD)
        self.assertIn("date and time", str(error))
        self.assertNotIn("_ssl.c", str(error))
        for made in self.tried[1:]:
            self.assertEqual((made.verify_mode, made.check_hostname), (ssl.CERT_REQUIRED, True))

    def test_other_errors_stay_what_they_are(self):
        gone = urllib.error.URLError(ConnectionRefusedError())
        self.assertEqual(self.ask(gone), (gone, 0))

    def test_what_has_run_out_is_left_out(self):
        """FOUND on a real computer: Windows still held an old certificate, Python chose it, and github.com could not be reached at all."""
        def windows(*a, **k):
            made = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            made.load_verify_locations(cadata=GONE + GOOD)
            return made
        self.assertEqual(len(windows().get_ca_certs()), 2)
        with mock.patch("ssl.create_default_context", windows):
            names = [dict(part[0] for part in one["subject"]).get("commonName") for one in trust.context().get_ca_certs()]
        self.assertIn("Pretend good", names)
        self.assertNotIn("Pretend gone", names)

    def test_our_roots_can_be_read_and_are_still_valid(self):
        made = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        made.load_verify_locations(trust.ROOTS)
        self.assertGreater(len(made.get_ca_certs()), 15)

        for one in made.get_ca_certs():
            self.assertGreater(ssl.cert_time_to_seconds(one["notAfter"]), time.time(), one["subject"])
            self.assertEqual(one["subject"], one["issuer"])


class PlainTest(unittest.TestCase):
    def test_everybody_understands_what_went_wrong(self):
        full, busy = OSError(28, "No space left on device"), PermissionError(13, "Permission denied", "C:/a/model.gguf")
        for error, words in ((urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")), "online"), (TimeoutError("timed out"), "too long"), (urllib.error.URLError(ConnectionResetError(10054, "x")), "broke off"),
                             (BAD, "date and time"), (full, "drive is full"), (busy, "model.gguf"), (ValueError("Something else"), "Something else")):
            said = trust.plain(error)
            self.assertIn(words, said)
            for raw in ("urlopen", "Errno", "WinError", "_ssl.c", "getaddrinfo"):
                self.assertNotIn(raw, said)


if __name__ == "__main__":
    unittest.main()
