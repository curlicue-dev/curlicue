"""A helper is a small model that guesses ahead. It makes a model much faster, as long as both fit on the graphics card.
MEASURED: with 300 MB more of the card in use by other programs than on the day of the tuning, one model wrote 56 tokens a second with its helper, 139 without it, and 208 on the day of the tuning.
So the speed of every long answer is looked at. If it is far below what was measured, the helper stays out, until Curlicue is opened again or it turns out that it was not the helper."""
import threading

import config
from harness import monitor, speeds

ENOUGH = 200                        # tokens of an answer before its speed says something
LOW = 0.45                          # of the measured speed. Ordinary talk gives a helper less to guess than the tests do, so this is far down
TIMES = 2                           # answers in a row


class Watch:
    say = staticmethod(lambda text: None)                        # set by the server: a line for the user

    def __init__(self):
        self.rows, self.lock = {}, threading.Lock()              # model: {"low": how often, "with": its speed with the helper, "off", "settled"}

    @staticmethod
    def _helped(model):
        flags = list(model.flags)
        return "--spec-type" in flags and "draft-" in flags[flags.index("--spec-type") + 1]

    def off(self, key):
        return bool(self.rows.get(key, {}).get("off"))

    def flags(self, model):
        if not self.off(model.key) or not self._helped(model):
            return tuple(model.flags)
        from harness.workshop import with_flags                  # it imports the models itself
        ways = model.flags[list(model.flags).index("--spec-type") + 1].split(",")
        return tuple(with_flags(model.flags, spec_type=",".join(w for w in ways if not w.startswith("draft-")) or None, spec_draft_model=None, spec_draft_ngl=None, spec_draft_n_max=None, spec_draft_p_min=None))

    def note(self, model, tokens, speed):
        """Called after every answer. Says something if the model is to be opened in another way the next time."""
        known = config.MODELS.get(model.key) or config.PRIVATE_MODELS.get(model.key)
        if known != model or model.engine or tokens < ENOUGH or not speed or not self._helped(model) or not monitor.own_card():
            return ""                                            # a tuning tries many settings, and compares them itself
        with self.lock:
            row = self.rows.setdefault(model.key, {"low": 0, "with": 0, "off": False, "settled": False})
            if row["settled"]:
                return ""
            if row["off"]:                                       # the first long answer without it decides
                row["settled"] = True
                if speed > row["with"] * 1.1:
                    return ""
                row["off"] = False
                return f"{model.name} is not quicker without its helper, so it gets it back. Something else slows this computer down."
            usual = (speeds.writing(model.key) or {}).get("now")
            row["low"] = row["low"] + 1 if usual and speed < usual * LOW else 0
            row["with"] = max(speed, row["with"]) if row["low"] > 1 else speed
            if row["low"] < TIMES:
                return ""
            row["off"] = True
            return f"{model.name} is much slower than when it was measured. Other programs fill the graphics card, so it goes on without its helper, which needs room there too."

    def forget(self, key):
        """Its settings are new."""
        self.rows.pop(key, None)


watch = Watch()
