"""Small things that models believe to be impossible without extra packages, or forget. FOUND by a real job: "by the date they were taken" became the date of the file,
because "reading it requires other libraries". It does not. What fits a request stands in its brief, so that everybody who plans, tests and writes sees it."""
import re

TAKEN = '''The day a photo was taken stands inside the file (EXIF). Python reads it without any package, from .jpg, .jpeg, .heic and .heif:

def taken(path):
    """When a photo was taken, as "2019:07:14 18:30:05", or None if the photo does not say."""
    data = Path(path).read_bytes()
    start = data.find(b"Exif\\x00\\x00") + 6
    while start > 5:
        order = {b"II": "little", b"MM": "big"}.get(data[start:start + 2])
        number = lambda at, size: int.from_bytes(data[start + at:start + at + size], order)
        def tags(at):
            return {number(at + 2 + 12 * n, 2): number(at + 10 + 12 * n, 4) for n in range(min(number(at, 2), 500))}
        if order:
            first = tags(number(4, 4))
            inner = tags(first[0x8769]) if 0x8769 in first else {}
            at = inner.get(0x9003) or inner.get(0x9004) or first.get(0x0132)
            text = data[start + at:start + at + 19].decode("ascii", "replace") if at else ""
            if re.fullmatch(r"[12]\\d{3}:\\d\\d:\\d\\d \\d\\d:\\d\\d:\\d\\d", text):
                return text
        start = data.find(b"Exif\\x00\\x00", start) + 6
    return None

Use it as it is (it needs re and Path). Only when it gives None, take the date of the file, and say so beside that photo. Photos from iPhones end in .heic.'''
RECIPES = [
    (re.compile(r"(photo|picture|image|foto|bild)s?.*(taken|date|day|month|year|when|datum|aufgenommen)|(taken|date|aufgenommen).*(photo|picture|foto)", re.I | re.S), TAKEN),
    (re.compile(r"\b(folder|folders|directory|files|photos|documents|ordner|dateien)\b", re.I), "A Python program that prints names of files begins with sys.stdout.reconfigure(encoding='utf-8', errors='replace'): on many PCs a name with special letters otherwise stops it in the middle of the list. If a Python program asks for a folder or a file, take off quotes around it: \"Copy as path\" in Windows puts them there. Name files that were left out and say why. Say that it worked only if it did."),
    (re.compile(r"renam|new names?\b|umbenenn", re.I), "A file that gets a new name keeps its ending, such as .jpg: without it, nothing opens it any more. Two files that would get the same name get -2, -3 behind it, before the ending. Write both into the interface with an example."),
]


def for_request(text):
    fits = [recipe for sign, recipe in RECIPES if sign.search(text)]
    return "GOOD TO KNOW\n" + "\n\n".join(fits) if fits else ""
