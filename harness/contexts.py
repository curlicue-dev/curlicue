"""How much of a conversation a model remembers in Chat, when the user chose something else than its settings say.

A longer context takes more memory, and a shorter one leaves room for other programs. The choice counts for Chat and private mode only: the agent
keeps the settings that were tried out for it. tested(key) is what the context test of the Models section found.
"""
import functools
import json
from collections.abc import Mapping
from dataclasses import replace

import config
from harness import gguf
from harness import files
from harness.files import CommandError, read as read_file

SIZES = (4096, 8192, 16384, 32768, 49152, 65536, 98304, 131072, 196608, 262144)
tested = lambda key: None                                        # set by the server: {"most", "clear", "failed"} or None


def _file():
    return config.DATA_DIR / "contexts.json"


def _read():
    try:
        saved = read_file(_file())
        return {str(k): int(n) for k, n in saved.items()} if isinstance(saved, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


@functools.lru_cache(100)
def _trained(path, _stamp):
    return gguf.facts(path)["context"] or 0


def trained(model):
    """The most that this model was made for, or 0 if its file does not say."""
    try:
        return _trained(str(model.path), model.path.stat().st_mtime)
    except (OSError, ValueError, CommandError):
        return 0


grown = {}                                                       # model: the size it got because a chat needed it. Not saved: the next start is quick and small again


def more(key):
    """The next longer size that passed the test on this computer, or 0. Somebody who chose a size keeps it."""
    now, clear = model(key).context, (tested(key) or {}).get("clear", 0)
    return 0 if key in _read() else next((s for s in SIZES if now < s <= clear), 0)


def grow(key):
    """More room for a long chat. MEASURED: the engine starts again in 2 to 9 s, and the chat is read once more. Chat keeps nothing of a conversation in files of the engine, so it is not read back from the disk."""
    size = more(key)
    if size:
        grown[key] = size
    return bool(size)


def model(key):
    """The model as Chat uses it."""
    one = config.MODELS[key]
    wanted = _read().get(key) or grown.get(key)
    return replace(one, context=wanted) if wanted and wanted != one.context else one


def options(key):
    """What the window offers for this model."""
    usual, found, most = config.MODELS[key].context, tested(key) or {}, trained(config.MODELS[key])
    rows = []
    for size in sorted({usual, *(s for s in SIZES if s <= most)}):
        about = ("The usual" if size == usual else "Worked in the test, and it still found everything" if size <= found.get("clear", 0) else "Worked in the test, but it overlooked things" if size <= found.get("most", 0)
                 else "Did not fit in the test" if found.get("failed") and size >= found["failed"] else "Shorter, and takes less memory" if size < usual else "Longer, and takes more memory. Not tested here")
        rows.append({"size": size, "about": about})
    return rows


def choose(key, size):
    if key not in config.MODELS:
        raise CommandError("Pick a model first.")
    size, saved = int(size), _read()
    if size not in {row["size"] for row in options(key)}:
        raise CommandError("This model cannot remember that much.")
    saved.pop(key, None)
    grown.pop(key, None)
    if size != config.MODELS[key].context:
        saved[key] = size
    _file().parent.mkdir(parents=True, exist_ok=True)
    files.keep(_file(), json.dumps(saved))


class Catalogue(Mapping):
    """config.MODELS with the choices of the user."""

    def __getitem__(self, key):
        return model(key)

    def __iter__(self):
        return iter(config.MODELS)

    def __len__(self):
        return len(config.MODELS)
