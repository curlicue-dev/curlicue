"""Safe connections on computers where Windows does not have all root certificates yet.

Windows only fetches a root certificate when one of its own programs needs it. Python does not count as one, so on a fresh computer a
download can fail with "certificate verify failed" although the site is fine. Then the same connection is checked once more, with the
public roots in roots.pem beside those of Windows. Nothing is ever accepted without a check.
"""
import errno
import http.client
import json
import socket
import ssl
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOTS = Path(__file__).with_name("roots.pem")
HELP = "The safe connection to {} could not be checked. Look whether the date and time of this computer are right, and whether Windows has its updates. A virus scanner or a company network that looks into connections can cause this too."


class NotTrusted(urllib.error.URLError):
    def __str__(self):
        return self.reason


def _valid(usual):
    """The certificates of Windows without those that have run out. FOUND on a real computer: Windows still held an old one of the makers of github.com's certificate. Python
    chose that one of the two and refused the site, with "certificate has expired", although the other is good for years."""
    now = time.time()
    return [raw for raw, about in zip(usual.get_ca_certs(True), usual.get_ca_certs()) if ssl.cert_time_to_seconds(about["notAfter"]) > now]


def context():
    """Checks like Python before 3.13. Since then it also refuses roots with small faults of form, and those of many virus scanners have them."""
    made = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)                # it asks for a certificate and compares the name, like the usual one
    made.load_verify_locations(ROOTS)
    if known := b"".join(_valid(ssl.create_default_context())):
        made.load_verify_locations(cadata=known)
    made.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return made


def _ask_windows(host):
    """A program of Windows itself visits the site. With that Windows fetches the root certificate, if it knows one."""
    try:
        subprocess.run(["curl.exe", "--silent", "--head", "--max-time", "15", "--output", "NUL", f"https://{host}/"], timeout=20,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        pass


class Checked(urllib.request.HTTPSHandler):
    second = {}                                              # the hosts that needed it, with what worked

    def https_open(self, request):
        host = getattr(request, "_tunnel_host", None) or request.host
        if host not in self.second:
            try:
                return super().https_open(request)
            except urllib.error.URLError as error:
                if not isinstance(error.reason, ssl.SSLCertVerificationError):
                    raise
        for prepare in (lambda: None, lambda: _ask_windows(host)):
            prepare()
            checks = self.second.get(host) or context()
            try:
                answer = self.do_open(http.client.HTTPSConnection, request, context=checks)
                self.second[host] = checks
                return answer
            except urllib.error.URLError as error:
                if not isinstance(error.reason, ssl.SSLCertVerificationError):
                    raise
                self.second.pop(host, None)
        raise NotTrusted(HELP.format(host.split(":")[0]))


class Garbled(OSError):
    """Something answered, but not the service that was asked."""


WALL = "Something else answered in its place. On the Wi-Fi of a hotel, a café or a train, open any web page first and sign in there, then try again."


def told(answer, kind=dict, most=30_000_000):
    """What a service says, as data. FOUND by pretending to be in a hotel: its sign-in page came in place of every answer, and the user read "Expecting value: line 1 column 1"."""
    try:
        said = json.loads(answer if isinstance(answer, bytes) else answer.read(most))
    except http.client.HTTPException:
        raise ConnectionError("The connection broke off.") from None
    except ValueError:
        raise Garbled(WALL) from None
    if not isinstance(said, kind):
        raise Garbled(WALL)
    return said


def plain(error):
    """What went wrong with a download or a file, in words for everybody."""
    if isinstance(error, (NotTrusted, Garbled)):
        return str(error)
    cause = error.reason if isinstance(error, urllib.error.URLError) and isinstance(error.reason, BaseException) else error
    if isinstance(cause, ssl.SSLCertVerificationError):
        return HELP.format("that site")
    if isinstance(cause, socket.gaierror):
        return "The address was not found. Is this computer online?"
    if isinstance(cause, TimeoutError):
        return "It took too long to answer. Try it again in a moment."
    if isinstance(cause, ConnectionRefusedError):
        return "Nothing answers at that address."
    if isinstance(cause, (ConnectionError, ssl.SSLError, http.client.IncompleteRead, http.client.RemoteDisconnected)):
        return "The connection broke off. Try it again in a moment."
    if isinstance(cause, OSError):
        if cause.errno == errno.ENOSPC or getattr(cause, "winerror", None) in (39, 112):
            return "The drive is full."
        if isinstance(cause, PermissionError) or getattr(cause, "winerror", None) in (32, 33):
            return f"Windows did not allow the use of {Path(str(cause.filename)).name if cause.filename else 'a file'}. Another program may be busy with it."
        if cause.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH) or getattr(cause, "winerror", None) in (10051, 10065):
            return "There is no way to that address. Is this computer online?"
    return str(cause)


def use():
    """From now on every urllib.request.urlopen of this program works like this."""
    urllib.request.install_opener(urllib.request.build_opener(Checked()))
