"""Keeps profiles/starters.json true: the models that the quick start offers to somebody who has none yet.
It asks Hugging Face whether each file is still there, how big it is, and under which licence. Usage: python tools/starters.py [--write]"""
import datetime
import json
import sys
import urllib.request
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "profiles" / "starters.json"
OPEN = ("apache-2.0", "mit")


def ask(path):
    with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models/{path}", headers={"User-Agent": "curlicue"}), timeout=40) as answer:
        return json.load(answer)


def main():
    saved, wrong = json.loads(FILE.read_text("utf-8")), []
    for repo in sorted({m["repo"] for m in saved["models"]}):
        about, sizes = ask(repo), {f["path"]: f.get("size", 0) for f in ask(f"{repo}/tree/main?recursive=true")}
        licence = next((t[8:] for t in about.get("tags", []) if t.startswith("license:")), "")
        if about.get("gated") or licence not in OPEN:
            wrong.append(f"{repo}: licence {licence or 'unknown'}, sign-in {about.get('gated')}")
        for m in saved["models"]:
            if m["repo"] != repo:
                continue
            missing = [f for f in m["files"] if f not in sizes]
            if missing:
                wrong.append(f"{repo}: {', '.join(missing)} is gone")
                continue
            m.update(bytes=sum(sizes[f] for f in m["files"]), licence=licence)
            print(f"{m['bytes'] / 2**30:6.2f} GB  {m['kind']:6} {m['name']}  ({m['files'][0]}, {licence})")
    if "--write" in sys.argv and not wrong:
        saved["checked"] = datetime.date.today().isoformat()
        FILE.write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
        print("Saved.")
    if wrong:
        sys.exit("\n".join(wrong))


if __name__ == "__main__":
    main()
