"""Runs every test class at the same time and prints one line for each. Usage: python tests/run_all.py [word ...]"""
import ast
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).parent
PARTS = {"test_engine.Repeats": 4, "test_existing.Existing": 4, "test_library.Shelf": 2, "test_waiting.Waiting": 3}
CALM = "test_waiting.Waiting"          # looks at movement in the window: after the others, because a very busy computer leaves out most of the pictures
SLOW = ("test_engine", "test_existing.Existing", "test_library", "test_testing", "test_escape_pages", "test_escape_system")


def run(name):
    started = time.monotonic()
    done = subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", *(f"tests.{part}" for part in name.split())], cwd=HERE.parent, env={**os.environ, "CURLICUE_NO_WINDOW": "1"},
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, done.returncode, time.monotonic() - started, done.stderr


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    names = []
    for file in sorted(HERE.glob("test_*.py")):
        for group in [c for c in ast.parse(file.read_text("utf-8")).body if isinstance(c, ast.ClassDef)]:
            tests = [m.name for m in group.body if isinstance(m, ast.FunctionDef) and m.name.startswith("test")]
            full = f"{file.stem}.{group.name}"
            parts = PARTS.get(full, 1)                           # a slow group runs in a few pieces side by side
            names += [" ".join(f"{full}.{t}" for t in tests[n::parts]) for n in range(parts)] if parts > 1 else [full] if tests else []
    names = [n for n in names if len(sys.argv) < 2 or any(word.lower() in n.lower() for word in sys.argv[1:])]
    names.sort(key=lambda n: not n.startswith(SLOW))             # the slow ones first, so that none is left at the end
    failed = 0
    for some in ([n for n in names if not n.startswith(CALM)], [n for n in names if n.startswith(CALM)]):
        with ThreadPoolExecutor(5) as pool:
            for done in as_completed([pool.submit(run, name) for name in some]):
                name, code, seconds, output = done.result()
                failed += code != 0
                if code:
                    print(output)
                print(f"{'ok    ' if code == 0 else 'FAILED'} {name if " " not in name else name.split()[0].rpartition(".")[0] + f" ({len(name.split())} tests)":40} {seconds:5.1f}s  {output.strip().splitlines()[-3] if code == 0 else ''}", flush=True)
    print(f"{len(names) - failed} of {len(names)} groups passed.")
    sys.exit(failed > 0 or not names)
