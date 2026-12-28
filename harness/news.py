"""What is new in each version, from docs/NEWS.md, for the window."""
import config

FILE = config.PROJECT_DIR / "docs" / "NEWS.md"


def read(text=None):
    """[{version, words, new, fixed}], the newest first."""
    if text is None:
        try:
            text = FILE.read_text("utf-8")
        except OSError:
            return []
    found, part = [], "words"
    for line in text.splitlines():
        line = line.strip().replace("**", "")
        if line.startswith("## "):
            found.append({"version": line[3:].strip(), "words": [], "new": [], "fixed": []})
            part = "words"
        elif not line or not found:
            continue
        elif line.startswith("### "):
            part = {"new": "new", "fixed": "fixed"}.get(line[4:].strip().lower(), "new")
        elif line.startswith("- "):
            found[-1]["new" if part == "words" else part].append(line[2:])
        else:
            found[-1]["words"].append(line)
    return found
