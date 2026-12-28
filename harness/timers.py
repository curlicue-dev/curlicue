"""Kitchen timers. The app keeps the time and not the window, because a window that is minimised may wake up only once a minute."""
import threading
import time

from harness.files import CommandError

LONGEST, MOST = 48 * 3600, 40


class Timers:
    def __init__(self, live, show):
        """live(kind, data) tells the window, show(title, text) is the notification of Windows."""
        self.live, self.show, self.all, self.changed, self.thread = live, show, {}, threading.Condition(), None

    def set(self, key, end, title, text):
        """end: seconds since 1970. The same key again changes that timer."""
        key, end = str(key)[:80], float(end)
        if not key or not end - time.time() < LONGEST:           # this way round it also refuses what is not a number
            raise CommandError("A timer can run for 48 hours at most.")
        with self.changed:
            if key not in self.all and len(self.all) >= MOST:
                raise CommandError("There are too many timers.")
            self.all[key] = (end, str(title)[:120], str(text)[:200])
            if not self.thread:
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()
            self.changed.notify_all()

    def drop(self, key):
        with self.changed:
            self.all.pop(str(key)[:80], None)
            self.changed.notify_all()

    def _run(self):
        while True:
            with self.changed:
                if not self.all:
                    self.thread = None
                    return
                key, (end, title, text) = min(self.all.items(), key=lambda item: item[1][0])
                left = end - time.time()
                if left > 0:
                    self.changed.wait(min(left, 5))              # not longer: after the laptop slept, the clock has moved on
                    continue
                del self.all[key]
            self.live("timer", {"key": key})
            try:
                self.show(title, text)
            except OSError:
                pass                                             # the window still says it, and rings
