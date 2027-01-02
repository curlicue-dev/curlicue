"""One browser for many tests. MEASURED: to start and close one takes 0.9 s, a new private window in one that runs 0.08 s, and the jobs of the engine tests open hundreds.
Only for tests in which the browser itself is not what is tried out: test_escape_pages, test_unseen and test_testing.Testing start a real one for each page, as the app does."""
import atexit
from unittest import mock

from harness import pages
from harness.files import CommandError

Real = pages._Browser
OFTEN = 60                                                   # pages, then a new one: what a browser gathers in its memory must not decide about a test


class Quick:
    """Like pages._Browser, but it opens a private window of its own in a browser that is kept. Cookies, storage and caches are not shared between two of them."""
    kept, busy, used = None, False, 0

    def __new__(cls, origin, size=(1100, 760), online=False):
        if online or Quick.busy:                             # two at once: the second is a real one
            return Real(origin, size, online)
        return super().__new__(cls)

    def __init__(self, origin, size=(1100, 760), online=False):
        if Quick.kept and (Quick.kept.closed or Quick.kept.starved or Quick.used >= OFTEN):
            drop()
        if not Quick.kept:
            Quick.kept, Quick.used = Real(origin, size), 0
        Quick.busy, Quick.used = True, Quick.used + 1
        self.browser, self.size, self.bad = Quick.kept, size, False
        port = origin.rsplit(":", 1)[1]
        try:
            self.context = self.browser.call("Target.createBrowserContext", timeout=60, proxyServer="http://127.0.0.1:9", proxyBypassList=f"<-loopback>;127.0.0.1:{port}")["browserContextId"]
        except BaseException:
            Quick.busy = False
            drop()
            raise

    def __getattr__(self, name):
        return getattr(self.browser, name)

    def call(self, method, session=None, timeout=20, **params):
        if method == "Target.createTarget":
            params |= {"browserContextId": self.context, "newWindow": True, "width": self.size[0], "height": self.size[1]}
        elif method == "Browser.setDownloadBehavior":
            params["browserContextId"] = self.context
        try:
            return self.browser.call(method, session, timeout, **params)
        except pages.Froze:
            self.bad = True                                  # a page that hangs takes its browser with it
            raise

    def close(self):
        try:
            if not self.bad:
                self.browser.call("Target.disposeBrowserContext", timeout=5, browserContextId=self.context)
                self.browser.take_events()
        except (CommandError, OSError):
            self.bad = True
        Quick.busy = False
        if self.bad:
            drop()


def drop():
    if Quick.kept:
        Quick.kept, old = None, Quick.kept
        old.close()


def quick(case):
    """A decorator for a class of tests: the pages of these tests share one browser."""
    begin, end = case.setUpClass.__func__, case.tearDownClass.__func__

    def up(cls):
        cls._quick = mock.patch.object(pages, "_Browser", Quick)
        cls._quick.start()
        begin(cls)

    def down(cls):
        end(cls)
        cls._quick.stop()
    case.setUpClass, case.tearDownClass = classmethod(up), classmethod(down)
    return case


atexit.register(drop)
