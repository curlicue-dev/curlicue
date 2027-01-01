"""Keeps profiles/starters.json true: the models that the quick start offers to somebody who has none yet.
It asks Hugging Face whether each file is still there, how big it is, and under which licence. Usage: python tools/starters.py [--write]"""
import datetime
import json
import sys
import urllib.request
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "profiles" / "starters.json"
OPEN = ("apache-2.0", "mit")
READ = ("openmdw-1.1", "swift-open-license-1.0", "mistral-5-ecosystem-open-weight-license")      # licences of their own that were read: free to download and use. The window names them


def ask(path):
    with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models/{path}", headers={"User-Agent": "curlicue"}), timeout=40) as answer:
        return json.load(answer)


def main():
    saved, wrong = json.loads(FILE.read_text("utf-8")), []
    parts = [p for m in saved["pictures"] for p in m["parts"]]
    for repo in sorted({m["repo"] for m in (*saved["models"], *parts)}):
        about, sizes = ask(repo), {f["path"]: f.get("size", 0) for f in ask(f"{repo}/tree/main?recursive=true")}
        licence = next((t[8:] for t in about.get("tags", []) if t.startswith("license:")), "")
        if licence == "other":
            licence = (about.get("cardData") or {}).get("license_name") or licence
        if about.get("gated") or licence not in (*OPEN, *READ):
            wrong.append(f"{repo}: licence {licence or 'unknown'}, sign-in {about.get('gated')}")
        for p in parts:
            if p["repo"] == repo:
                if p["file"] not in sizes:
                    wrong.append(f"{repo}: {p['file']} is gone")
                p.update(bytes=sizes.get(p["file"], 0), licence=licence)
        for m in saved["models"]:
            if m["repo"] != repo:
                continue
            helper = m.get("helper")                             # its predictor, in a file of its own
            missing = [f for f in (*m["files"], *([helper["file"]] if helper else [])) if f not in sizes]
            if missing:
                wrong.append(f"{repo}: {', '.join(missing)} is gone")
                continue
            m.update(bytes=sum(sizes[f] for f in m["files"]), licence=licence)
            if helper:
                helper["bytes"] = sizes[helper["file"]]
            print(f"{m['bytes'] / 2**30:6.2f} GB  {m['kind']:6} {m['name']}  ({m['files'][0]}, {licence})")
    for m in saved["pictures"]:
        print(f"{sum(p['bytes'] for p in m['parts']) / 2**30:6.2f} GB  {m['kind']:6} {m['id']}")
    with urllib.request.urlopen(urllib.request.Request(saved["painter"]["address"], method="HEAD"), timeout=40) as answer:
        if int(answer.headers["Content-Length"]) != saved["painter"]["bytes"]:
            wrong.append("The program that draws has changed.")
    if "--write" in sys.argv and not wrong:
        saved["checked"] = datetime.date.today().isoformat()
        FILE.write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
        print("Saved.")
    if wrong:
        sys.exit("\n".join(wrong))


if __name__ == "__main__":
    main()
