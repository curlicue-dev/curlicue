"""Runs every test, several at the same time, and prints one line for each group. Usage: python tests/run_all.py [word ...]
It remembers how long each test took (on this computer only, in tests/__pycache__): slow groups run in pieces, and the longest begin first. No test is ever left out."""
import ctypes as C
import importlib
import inspect
import json
import math
import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from harness import monitor                                # noqa: E402

K32 = C.WinDLL("kernel32")
K32.CreateJobObjectW.restype = C.c_void_p
K32.AssignProcessToJobObject.argtypes = [C.c_void_p, C.c_void_p]
K32.QueryInformationJobObject.argtypes = [C.c_void_p, C.c_int, C.c_void_p, C.c_uint32, C.c_void_p]
K32.CloseHandle.argtypes = [C.c_void_p]
TIMES = HERE / "__pycache__" / "times.json"
PIECE = 40                                                   # seconds: a group that takes longer is cut into pieces of about this length
AT_ONCE = 14                                                 # groups at the same time, if the processor has room for them
EACH_MB, KEEP_MB = 700, 2500                                 # MEASURED: a test with a browser takes about 500 MB. FOUND: 14 at once filled a laptop with 16 GB, and programs were ended
ROOM = (os.cpu_count() or 4) * 0.75                          # cores that the tests may keep busy
GUESS, GUESS_SLOW = 1, 12                                    # seconds for a test that was never timed
SLOW = ("test_engine", "test_existing.Existing", "test_library", "test_testing", "test_escape_pages", "test_escape_system", "test_waiting.Waiting")
MOVES = re.compile(r"requestAnimationFrame|performance\.now")     # such a test in test_waiting looks at movement: it runs after the others, because a very busy computer leaves out most of the pictures
TOOK = re.compile(r"^([\d.]+)s\s+(test_\w+) \(tests\.([\w.]+)\)", re.M)


def found():
    """{group: {test: does it need a calm computer?}}. Python itself says which tests there are. FOUND: this was read from the text of the files before, and 11 tests that are
    made in a loop never ran in any release."""
    groups = {}
    for file in sorted(HERE.glob("test_*.py")):
        module = importlib.import_module(f"tests.{file.stem}")
        for name, group in vars(module).items():
            if isinstance(group, type) and issubclass(group, unittest.TestCase) and group.__module__ == module.__name__ and (tests := unittest.defaultTestLoader.getTestCaseNames(group)):
                groups[f"{file.stem}.{name}"] = {t: file.stem == "test_waiting" and bool(MOVES.search(inspect.getsource(getattr(group, t)))) for t in tests}
    return groups


def pieces(group, tests, times):
    """[(seconds, [tests])]: the group whole, or cut so that the pieces take about the same time."""
    guess = GUESS_SLOW if group.startswith(SLOW) else GUESS
    took = {t: times.get(f"{group}.{t}", guess) for t in tests}
    bins = [[0, []] for _ in range(min(len(tests), max(1, math.ceil(sum(took.values()) / PIECE))))]
    for test in sorted(took, key=took.get, reverse=True):
        least = min(bins, key=lambda b: b[0])
        least[0] += took[test]
        least[1].append(test)
    return [(seconds, some) for seconds, some in bins]


class _Used(C.Structure):
    _fields_ = [("user", C.c_int64), ("kernel", C.c_int64), ("period", C.c_int64 * 2), ("counts", C.c_uint32 * 4)]


def run(group, tests, whole):
    started = time.monotonic()
    names = [f"tests.{group}"] if whole else [f"tests.{group}.{t}" for t in tests]
    job, used = K32.CreateJobObjectW(None, None), _Used()    # counts the work of the processor, with everything that the tests start
    begun = subprocess.Popen([sys.executable, "-W", "ignore", "-m", "unittest", "--durations", "0", *names], cwd=HERE.parent, env={**os.environ, "CURLICUE_NO_WINDOW": "1"},
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    K32.AssignProcessToJobObject(job, int(begun._handle))
    said = begun.communicate()[1]
    K32.QueryInformationJobObject(job, 1, C.byref(used), C.sizeof(used), None)
    K32.CloseHandle(job)
    ran, seconds = re.search(r"^Ran (\d+) test", said, re.M), time.monotonic() - started
    short = not ran or int(ran[1]) != len(tests) and "skipped=" not in said      # a test that was found and did not run counts as failed
    return group, tests, whole, begun.returncode or short, seconds, said, (used.user + used.kernel) / 1e7 / max(seconds, 0.1)


def together(jobs, loads):
    """Runs the jobs, the longest first, and as many at once as the processor has room for. MEASURED: a job of the Agent waits nine tenths of its time, a test of the window keeps more than
    one core busy. Eight of any kind at once took as long as five, and three tests failed because of it."""
    todo, busy, begun = sorted(jobs, key=lambda j: -j[0]), {}, []
    load = lambda job: min(loads.get(job[1], 1.0), ROOM)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        while todo or busy:
            free = ROOM - sum(load(job) for job in busy.values())
            begun = [t for t in begun if time.monotonic() - t < 15]      # these have not taken their memory yet
            while len(busy) < AT_ONCE and (not busy or monitor.free_mb() - EACH_MB * len(begun) > KEEP_MB) and (job := next((j for j in todo if load(j) <= free + 0.01), None)):
                todo.remove(job)
                begun.append(time.monotonic())
                busy[pool.submit(run, *job[1:])] = job
                free -= load(job)
            for done in wait(busy, 2, FIRST_COMPLETED).done:
                del busy[done]
                yield done.result()


def main(words):
    groups, times, loads = found(), {}, {}
    try:
        known = json.loads(TIMES.read_text("utf-8"))
        times, loads = known["times"], known["loads"]
    except (OSError, ValueError, KeyError):
        pass
    work = {False: [], True: []}
    for group, tests in groups.items():
        if words and not any(word.lower() in group.lower() for word in words):
            continue
        for calm in work:
            if some := [t for t, needs in tests.items() if needs == calm]:
                parts = pieces(group, some, times)
                work[calm] += [(seconds, group, part, len(part) == len(tests)) for seconds, part in parts]
    known = {f"{group}.{t}" for group, tests in groups.items() for t in tests}
    TIMES.parent.mkdir(exist_ok=True)
    count, failed, began = sum(map(len, work.values())), 0, time.monotonic()
    for some in work.values():
        for group, tests, whole, bad, seconds, output, load in together(some, loads):
            failed += bool(bad)
            if bad:
                print(output)
            times.update({where: float(took) for took, _, where in TOOK.findall(output) if where in known})
            loads[group] = round(max(load, loads.get(group, 0) * 0.9), 2)      # on a crowded computer it looks smaller than it is
            TIMES.write_text(json.dumps({"times": times, "loads": loads}, indent=0), "utf-8")      # at once: a run that is stopped has still taught something
            print(f"{'FAILED' if bad else 'ok    '} {group if whole else f'{group} ({len(tests)} tests)':40} {seconds:6.1f}s  {len(tests)} tests, load {load:.1f}", flush=True)
    times = {name: took for name, took in times.items() if name in known}
    print("The slowest: " + ", ".join(f"{name} {took:.0f}s" for name, took in sorted(times.items(), key=lambda t: -t[1])[:10]))
    print(f"{count - failed} of {count} groups passed in {(time.monotonic() - began) / 60:.1f} minutes.")
    return failed > 0 or not count


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
