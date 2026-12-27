"""Knows when a model that is still thinking has already found its answer. Then more thinking only repeats the same check until the budget is used up."""
import re

DOUBT = re.compile(r"\b(wait|actually|hold on|hmm|let me re-?(?:check|read|think)|on the other hand|unless|not so fast|but what if)\b", re.I)
SURE = 450                                                       # letters it goes on after its answer without doubting it
# role: the field that decides, and its values
DECIDES = {"judge_test": ("wrong", "test|code"), "judge_old_test": ("verdict", "broken|outdated"), "judge_own_test": ("verdict", "broken|outdated|lucky")}


def drafted(role, thoughts):
    """Where its last draft of the deciding field ends, and what it says. None if it has not written one."""
    if role not in DECIDES:
        return None
    field, values = DECIDES[role]
    found = list(re.finditer(rf"""^[ \t*-]*[`*"]*{field}[`*"]*\s*:[`*]*\s*[`"“*]*({values})\b[^\n]*""", thoughts, re.I | re.M))
    return (found[-1].end(), {m[1].lower() for m in found}) if found else None


def enough(role):
    """For ModelManager.chat: a function that says whether these thoughts have reached a steady answer. None for a role that has to use its time."""
    if role not in DECIDES:
        return None

    def check(thoughts):
        draft = drafted(role, thoughts)
        if not draft or len(draft[1]) > 1:                       # it changed its mind once: let it think
            return False
        rest = thoughts[draft[0]:]
        doubts = list(DOUBT.finditer(rest))
        return len(rest) - (doubts[-1].end() if doubts else 0) >= SURE
    return check
