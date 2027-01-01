"""How fast each model thinks, in tokens a second. Filled by the tests of the Models section and by every chat, so that the window can say how long thinking takes at most."""
import contextlib
import json
import statistics
import threading

import config

_lock = threading.Lock()
PLAINLY = "Plain llama.cpp, nothing set"        # the name of that run in the results of a tuning
results = lambda key: None                       # set by the server: all that the Models section measured of a model


KINDS = ("writing", "thinking", "editing")


def mixed(row):
    """One number for a model: tokens a second over the same amount of new text, thinking and changed text, as in everyday use. MEASURED: a predictor speeds up some of them and not the others, so new text alone told too little."""
    paces = [row[kind] for kind in KINDS if (row or {}).get(kind)]
    return len(paces) / sum(1 / p for p in paces) if paces else None


def writing(key):
    """{"now", "plain"}: how many tokens a second it makes as it is set now, and with nothing set. Either is None as long as nobody measured it. None if nothing is known."""
    found, model = results(key) or {}, config.MODELS.get(key) or config.PRIVATE_MODELS.get(key)
    tuned, quick = found.get("tuned") or {}, found.get("quick") or {}
    trials, better = tuned.get("trials") or [], tuned.get("better")
    gains = tuned.get("plain") or {}
    alone = next((t for t in trials if t.get("name") == PLAINLY and any(gains.get(kind) for kind in KINDS)), None)      # only what was measured side by side is compared
    plain, used = mixed(alone), not better or bool(model) and list(model.flags) == list(better.get("flags") or [])
    now = mixed({kind: alone[kind] * gains[kind] for kind in KINDS if alone.get(kind) and gains.get(kind)}) if alone and used else None
    now = now or mixed(quick) or next(filter(None, map(mixed, trials)), None)
    return {"now": round(now, 1) if now else None, "plain": round(plain, 1) if plain else None} if now or plain else None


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


# ---------------------------------------------------------------- how long a model takes to open
KEPT = 12                                       # so many times are remembered of each model


def _loads():
    return config.DATA_DIR / "loads.json"


def _opened():
    try:
        found = json.loads(_loads().read_text("utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def _sign(model):
    """Other settings or another file take another time."""
    return f"{model.path.stat().st_size} {model.context} {model.program or ''} {' '.join(model.flags)}"


def usual(times):
    """The average, without the odd ones: once the PC was busy, once the file was still in memory."""
    middle = statistics.median(times)
    return statistics.fmean(t for t in times if middle / 2 <= t <= middle * 2)


def opening(key):
    """About how many seconds it takes to open this model here. None: nobody knows yet."""
    row = _opened().get(key)
    times = [t for t in row.get("took", []) if isinstance(t, (int, float)) and t > 0] if isinstance(row, dict) else []
    return round(usual(times), 1) if times else None


def note_opening(model, seconds):
    """Only as it is linked: a tuning tries many settings. Models of private mode are never written down."""
    if model.key in config.PRIVATE_MODELS or config.MODELS.get(model.key) != model or seconds <= 0:
        return
    with _lock, contextlib.suppress(OSError):
        known, sign = _opened(), _sign(model)
        row = known.get(model.key)
        before = row["took"] if isinstance(row, dict) and row.get("sign") == sign and isinstance(row.get("took"), list) else []
        known[model.key] = {"sign": sign, "took": [*before, round(seconds, 1)][-KEPT:]}
        fresh = _loads().with_suffix(".new")
        fresh.write_text(json.dumps(known), "utf-8")
        fresh.replace(_loads())


# ---------------------------------------------------------------- how long a picture or a video takes after its last step
def _finishes():
    return config.DATA_DIR / "finishes.json"


def _finished():
    try:
        found = json.loads(_finishes().read_text("utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def finishing(what):
    """About how many seconds it is from the last step to the file. what: the model, the size and the length. None: nobody knows yet."""
    row = _finished().get(what)
    times = [t for t in row if isinstance(t, (int, float)) and t > 0] if isinstance(row, list) else []
    return round(usual(times), 1) if times else None


def note_finishing(what, seconds):
    with _lock, contextlib.suppress(OSError):
        known = _finished()
        before = known.pop(what, [])
        known[what] = [*(before if isinstance(before, list) else []), round(max(0.1, seconds), 1)][-KEPT:]
        fresh = _finishes().with_suffix(".new")
        fresh.write_text(json.dumps(dict(list(known.items())[-200:])), "utf-8")
        fresh.replace(_finishes())
