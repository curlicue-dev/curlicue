"""How fast each model thinks, in tokens a second. Filled by the tests of the Models section and by every chat, so that the window can say how long thinking takes at most."""
import json
import threading

import config

_lock = threading.Lock()
PLAINLY = "Plain llama.cpp, nothing set"        # the name of that run in the results of a tuning
results = lambda key: None                       # set by the server: all that the Models section measured of a model


def writing(key):
    """{"now", "plain"}: how many tokens a second it writes as it is set now, and with nothing set. Either is None as long as nobody measured it. None if nothing is known."""
    found, model = results(key) or {}, config.MODELS.get(key) or config.PRIVATE_MODELS.get(key)
    tuned, quick = found.get("tuned") or {}, found.get("quick") or {}
    trials, better = tuned.get("trials") or [], tuned.get("better")
    plain = next((t.get("writing") for t in trials if t.get("name") == PLAINLY), None)
    gain, used = (tuned.get("plain") or {}).get("writing"), not better or bool(model) and list(model.flags) == list(better.get("flags") or [])
    now = plain * gain if plain and gain and used else quick.get("writing") or next((t.get("writing") for t in trials if t.get("writing")), None)      # the two that were measured side by side belong together
    return {"now": round(now, 1) if now else None, "plain": plain} if now or plain else None


def _file():
    return config.DATA_DIR / "speeds.json"


def _all():
    try:
        found = json.loads(_file().read_text("utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def thinking(key):
    speed = _all().get(key)
    return speed if isinstance(speed, (int, float)) and speed > 0 else None


def note(key, speed, measured=False):
    """measured: by a test, which counts in full. A chat moves it halfway, because the settings or the heat of the computer change it. Models of private mode are never written down."""
    if not speed or key in config.PRIVATE_MODELS or key not in config.MODELS:
        return
    with _lock:
        known = _all()
        old = known.get(key)
        known[key] = round(speed if measured or not isinstance(old, (int, float)) else (old + speed) / 2, 1)
        fresh = _file().with_suffix(".new")
        fresh.write_text(json.dumps(known), "utf-8")
        fresh.replace(_file())
