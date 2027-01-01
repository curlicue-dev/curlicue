"""Models that other programs on this computer have downloaded already: LM Studio, Ollama, and the folder that Hugging Face's own tools use.
Curlicue only reads there. A model is used where it lies: nothing is copied, and nothing of theirs is ever changed or deleted."""
import functools
import json
import os
import re
from pathlib import Path

from harness import gguf

HOME = None if os.environ.get("CURLICUE_NO_WINDOW") else Path.home()      # a test sets its own
MOST = 300


def _studio():
    """LM Studio: publisher/model/file. Its folder can be changed in its settings."""
    places = [HOME / ".lmstudio" / "models", HOME / ".cache" / "lm-studio" / "models"]
    for settings in (HOME / ".lmstudio" / "settings.json", HOME / ".cache" / "lm-studio" / "settings.json"):
        try:
            own = json.loads(settings.read_text("utf-8")).get("downloadsFolder")
            places += [Path(own)] if isinstance(own, str) and Path(own).is_absolute() else []
        except (OSError, ValueError, AttributeError):
            pass
    for place in dict.fromkeys(places):
        yield from ((file, file.name) for file in _files(place, "*/*/*.gguf"))


def _hub():
    yield from ((file, file.name) for file in _files(HOME / ".cache" / "huggingface" / "hub", "models--*/snapshots/*/*.gguf"))


def _ollama():
    """Its files are named after their checksum. A list beside them says which is which."""
    own = os.environ.get("OLLAMA_MODELS", "")
    place = Path(own) if own and Path(own).is_absolute() else HOME / ".ollama" / "models"
    for listed in _files(place / "manifests", "*/*/*/*"):
        try:
            layers = json.loads(listed.read_text("utf-8"))["layers"]
            digest = next(str(x["digest"]) for x in layers if x.get("mediaType") == "application/vnd.ollama.image.model")
        except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
            continue
        file = place / "blobs" / digest.replace(":", "-")
        if re.fullmatch(r"sha256:[0-9a-f]{64}", digest) and file.is_file() and _usual(str(file), *file.stat()[6:9:2]):
            yield file, f"{listed.parent.name}:{listed.name}"


@functools.lru_cache(200)
def _usual(path, *_):
    return gguf.usual(path)                                      # size and time are part of the question, so a changed file is read again


def _files(place, pattern):
    try:
        return [f for f in sorted(place.glob(pattern))[:MOST] if f.is_file()]
    except OSError:
        return []


def models():
    """[(path, name, the program that it belongs to)]. The same file is named once."""
    found = {}
    for program, look in (("LM Studio", _studio), ("Ollama", _ollama), ("Hugging Face", _hub)) if HOME else ():
        for file, name in look():
            found.setdefault(file.resolve(), (file, name, program))
    return list(found.values())
