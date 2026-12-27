"""Sends a new version to the other computers: runs every test, and only if all pass moves the branch `stable` to this commit.
Usage: python tests/release.py"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config                                               # noqa: E402

HOME = config.PROJECT_DIR


def git(*words):
    done = subprocess.run([str(config.GIT), *words], cwd=HOME, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        sys.exit(f"git {' '.join(words)}: {done.stderr.strip()}")
    return done.stdout.strip()


if git("status", "--porcelain"):
    sys.exit("Commit the changes first.")
if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
    sys.exit("Do this from the branch main.")
git("fetch", "origin")
for branch in ("main", "stable"):
    git("merge-base", "--is-ancestor", f"origin/{branch}", "HEAD")      # stops here when the other computer sent something first: pull that
for words in (["main.py", "--check"], ["tests/run_all.py"]):
    if subprocess.run([sys.executable, *words], cwd=HOME).returncode:
        sys.exit("Not released.")
git("push", "origin", "main", "main:stable")
print("Released", git("log", "-1", "--format=%h %s"))
