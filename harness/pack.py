"""Packs what a program printed before a model reads it. Less to read is faster, and an error in the middle of a long log is not cut away.
What repeats word for word is always folded. Lines that only count upwards are folded when the text would not fit otherwise, because the numbers may be what matters."""
import re
from harness.commands import cut_middle

CODES = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[()][A-Z0-9]|[=>78])")
TROUBLE = re.compile(r"error|exception|traceback|assert|fail|fatal|warning|denied|not found|panic|^\s*File \"|^\s*at \S+ \(", re.I)
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
LONGEST = 12                                                     # lines in a part that repeats


def _clean(text):
    """A progress bar writes over its own line: only its last state counts."""
    rows = []
    for row in CODES.sub("", text).split("\n"):
        drawn = [part for part in row.split("\r") if part.strip()]
        rows.append((drawn[-1] if drawn else "").rstrip())
    return rows


def _fold(rows, same, least, say, ends=False):
    """Folds parts of 1 to LONGEST lines that come `least` times or more, one after the other."""
    keys, out, at = [same(r) for r in rows], [], 0
    while at < len(rows):
        best = None
        for size in range(1, min(LONGEST, (len(rows) - at) // least) + 1):
            if keys[at] != keys[at + size] or keys[at:at + size] != keys[at + size:at + 2 * size]:
                continue
            times = 2
            while keys[at + times * size:at + (times + 1) * size] == keys[at:at + size]:
                times += 1
            if times >= least and (not best or times * size > best[0] * best[1]):
                best = times, size
        if not best or not any(keys[at:at + best[1]]):           # empty lines say nothing and cost nothing
            out.append(rows[at])
            at += 1
            continue
        times, size = best
        note = say(times - 1 - ends, size)
        whole = rows[at:at + times * size]
        kept = whole[:size] + [note] + (whole[-size:] if ends else [])
        out += kept if sum(map(len, kept)) < sum(map(len, whole)) else whole
        at += times * size
    return out


def _again(times, size):
    return f"[the {'line' if size == 1 else f'{size} lines'} above came {times:,} more time{'s' if times > 1 else ''}]"


def _alike(times, size):
    return f"[{times * size:,} more lines like this, only the numbers differ]"


def _shortened(rows, limit):
    """The beginning, the end, and between them the lines that tell of trouble."""
    text = "\n".join(rows)
    if len(text) <= limit:
        return text
    head, tail, room = int(limit * 0.4), int(limit * 0.35), int(limit * 0.2)
    first, last, used = 0, len(rows), 0
    while first < len(rows) and used + len(rows[first]) < head:
        used += len(rows[first]) + 1
        first += 1
    used = 0
    while last > first and used + len(rows[last - 1]) < tail:
        last -= 1
        used += len(rows[last]) + 1
    told, seen = [], set()
    for n in range(first, last):
        near = TROUBLE.search(rows[n]) or n > first and re.match(r'\s*File "', rows[n - 1])
        if near and rows[n] not in seen and (room := room - len(rows[n][:300]) - 1) >= 0:
            seen.add(rows[n])
            told.append(rows[n][:300])
    gone = f"[{last - first:,} lines left out here" + (", of them these may matter:]" if told else "]")
    return cut_middle("\n".join([*rows[:first], gone, *told, *(["[the end:]"] if told else []), *rows[last:]]), limit)


def pack(text, limit=5000):
    rows = _fold(_clean(text), lambda r: r, 3, _again)
    if sum(len(r) + 1 for r in rows) - 1 > limit:
        rows = _fold(rows, lambda r: r if TROUBLE.search(r) else NUMBER.sub("0", r), 4, _alike, ends=True)
    return _shortened(rows, limit)
