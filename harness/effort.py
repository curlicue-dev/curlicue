"""How hard a model thinks in a chat: the choices beside the Think button, and what each of them asks of the model.

Some models know levels of effort: their template names them, and it is read from the model file. For the others the number of thinking tokens is changed.
The usual level is what the settings of the model say, and choosing it changes nothing.
"""
import functools
import re
from pathlib import Path

from harness import gguf

ORDER = ("minimal", "low", "medium", "high", "xhigh", "max")
NAMES = {"minimal": "Minimal", "low": "Low", "medium": "Medium", "high": "High", "xhigh": "Extra high", "max": "Maximum"}
ABOUT = {"minimal": "Hardly thinks", "low": "Quick, for easy questions", "medium": "A good middle", "high": "Slower, for hard questions", "xhigh": "Much slower, checks everything", "max": "The slowest"}
LENGTHS = {"low": ("Short", 0.4), "medium": ("Normal", 1), "high": ("Long", 3)}
SCALE = 0.75                         # words in a token, about


@functools.lru_cache(64)
def _from_file(path, _stamp):
    """(levels, the one that the template takes by itself), or ((), "") when it knows none."""
    try:
        template = gguf.template(path)
    except (OSError, ValueError):
        return (), ""
    lines = [line for line in template.splitlines() if "reasoning_effort" in line]
    if not lines:
        return (), ""
    text = "\n".join(lines)
    named = set(re.findall(r"""['"](\w+)['"]""", text))
    levels = tuple(level for level in ORDER if level in named)
    if len(levels) < 2:                                          # it takes any word: these three are what such models were trained with
        levels = ("low", "medium", "high")
    own = re.search(r"""default\(\s*['"](\w+)['"]""", text)
    return levels, own[1] if own and own[1] in levels else ""


def _known(model):
    try:
        info = Path(model.path).stat()
    except OSError:
        return (), ""
    levels, own = _from_file(str(model.path), (info.st_mtime_ns, info.st_size))
    return levels, model.effort if model.effort in levels else own or ("medium" if "medium" in levels else levels[0] if levels else "")


def choices(model):
    """{"usual": key, "levels": [{"key", "name", "about"}]} for the window, or None when it cannot think."""
    if not model.can_think:
        return None
    levels, usual = _known(model)
    if levels:
        return {"usual": usual, "levels": [{"key": level, "name": NAMES[level], "about": ABOUT[level]} for level in levels]}
    return {"usual": "medium", "levels": [{"key": key, "name": name, "about": f"Up to about {round(model.thinks * times * SCALE, -2):,.0f} words of thinking"} for key, (name, times) in LENGTHS.items()]}


def chosen(wanted, model):
    """What came from the window, made safe: False, True for the usual way, or the name of another level."""
    if not wanted or not model.can_think:
        return False
    offer = choices(model)
    return wanted if isinstance(wanted, str) and wanted != offer["usual"] and any(level["key"] == wanted for level in offer["levels"]) else True


def asked(thinking, model):
    """The options for ModelManager.chat that go with a level."""
    if not isinstance(thinking, str):
        return {}
    levels, usual = _known(model)
    if not levels:
        return {"budget": round(model.thinks * LENGTHS[thinking][1])}
    # More effort needs more room. With less effort the model stops earlier by itself: cutting it off in the middle of a thought makes answers worse
    return {"effort": thinking, "budget": model.thinks * 2 ** min(2, max(0, levels.index(thinking) - levels.index(usual)))}
