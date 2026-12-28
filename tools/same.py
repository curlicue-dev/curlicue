"""Do the zips in two folders hold the same files? Used by .github/workflows/same.yml. Usage: python tools/same.py <folder> <folder>"""
import hashlib
import sys
import zipfile
from pathlib import Path


def inside(file):
    """{name: sum} of all that is in a zip. When it was packed, and how tightly, makes no difference to who opens it."""
    with zipfile.ZipFile(file) as z:
        names = z.namelist()
        if len(set(names)) != len(names):
            raise ValueError(f"{file.name} holds a name twice")
        return {name: hashlib.sha256(z.read(name)).hexdigest() for name in names}


def compare(one, other):
    """What is different, in words. Nothing: they are the same."""
    a, b = ({f.name: f for f in Path(folder).glob("*.zip")} for folder in (one, other))
    if not a or set(a) != set(b):
        return [f"Not the same zips: {sorted(a)} and {sorted(b)}"]
    out = []
    for name in sorted(a):
        x, y = inside(a[name]), inside(b[name])
        out += [f"{name}: {file} is {'only in ' + str(one) if file not in y else 'only in ' + str(other) if file not in x else 'different'}" for file in sorted({*x, *y}) if x.get(file) != y.get(file)]
        print(f"{name}: {len(x)} files compared")
    return out


if __name__ == "__main__":
    found = compare(*sys.argv[1:3])
    print("\n".join(found[:50]) or "The download holds exactly what the source makes.")
    sys.exit(bool(found))
