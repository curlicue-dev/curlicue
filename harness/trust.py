"""Safe connections on computers where Windows does not have all root certificates yet.

Windows only fetches a root certificate when one of its own programs needs it. Python does not count as one, so on a fresh computer a
download can fail with "certificate verify failed" although the site is fine. Then the same connection is checked once more, with the
public roots in roots.pem beside those of Windows. Nothing is ever accepted without a check.
"""
import http.client
import ssl
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

ROOTS = Path(__file__).with_name("roots.pem")
HELP = "The safe connection to {} could not be checked. Look whether the date and time of this computer are right. A virus scanner or a company network that looks into connections can cause this too."


class NotTrusted(urllib.error.URLError):
    def __str__(self):
        return self.reason


def context():
    """Checks like Python before 3.13. Since then it also refuses roots with small faults of form, and those of many virus scanners have them."""
    made = ssl.create_default_context()
    made.load_verify_locations(ROOTS)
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


def use():
    """From now on every urllib.request.urlopen of this program works like this."""
    urllib.request.install_opener(urllib.request.build_opener(Checked()))
