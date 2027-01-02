"""Runs every test, several at the same time, and prints one line for each group. Usage: python tests/run_all.py [word ...]
It remembers how long each test took (on this computer only, in tests/__pycache__): slow groups run in pieces, and the longest begin first. No test is ever left out. A run that was stopped goes on where it was, as long as not one file has changed."""
import contextlib
import ctypes as C
import hashlib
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
import config                                                # noqa: E402
from harness import monitor                                # noqa: E402

K32 = C.WinDLL("kernel32")
K32.CreateJobObjectW.restype = C.c_void_p
K32.AssignProcessToJobObject.argtypes = [C.c_void_p, C.c_void_p]
K32.QueryInformationJobObject.argtypes = [C.c_void_p, C.c_int, C.c_void_p, C.c_uint32, C.c_void_p]
K32.SetInformationJobObject.argtypes = [C.c_void_p, C.c_int, C.c_void_p, C.c_uint32]
K32.CloseHandle.argtypes = [C.c_void_p]
TIMES = HERE / "__pycache__" / "times.json"
PASSED = TIMES.with_name("passed.json")                      # {"files": what the files were, "passed": [[group, tests]]} of a run that did not come to its end
PIECE = 40                                                   # seconds: a group that takes longer is cut into pieces of about this length
AT_ONCE = 14                                                 # groups at the same time, if the processor has room for them
EACH_MB, KEEP_MB = 700, 4500                                 # for a group that was never measured, and what stays free. FOUND: 14 at once filled a laptop with 16 GB, and programs were ended
BEHIND = 0x4000                                              # below normal, for all alike. FOUND: the sandbox always runs like that, so beside tests of the window it waited: 220 seconds in place of 10, and proofs that ran out of time
SETTLED = 20                                                 # seconds until a group has taken its memory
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


class _Limits(C.Structure):
    _fields_ = [("times", C.c_int64 * 2), ("flags", C.c_uint32), ("sets", C.c_size_t * 2), ("processes", C.c_uint32), ("affinity", C.c_size_t), ("classes", C.c_uint32 * 2),
                ("io", C.c_uint64 * 6), ("memory", C.c_size_t * 2), ("most_one", C.c_size_t), ("most", C.c_size_t)]


def files_now():
    """One word for all files that a test can look at."""
    said = subprocess.run([str(config.GIT), "ls-files", "-co", "--exclude-standard", "-z"], cwd=HERE.parent, capture_output=True).stdout
    whole = hashlib.sha256()
    for name in sorted(filter(None, said.split(b"\0"))):
        file = HERE.parent / name.decode()
        whole.update(name + b"\0" + (hashlib.sha256(file.read_bytes()).digest() if file.is_file() else b"-"))
    return whole.hexdigest() if said else ""


def run(group, tests, whole):
    started = time.monotonic()
    names = [f"tests.{group}"] if whole else [f"tests.{group}.{t}" for t in tests]
    job, used = K32.CreateJobObjectW(None, None), _Used()    # counts the work and the memory of all that the tests start
    most = _Limits(flags=0x2000)                             # when this program is stopped, its tests end too. FOUND: they went on for minutes
    K32.SetInformationJobObject(job, 9, C.byref(most), C.sizeof(most))
    begun = subprocess.Popen([sys.executable, "-W", "ignore", "-m", "unittest", "--durations", "0", *names], cwd=HERE.parent, env={**os.environ, "CURLICUE_NO_WINDOW": "1"},
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", creationflags=BEHIND)
    K32.AssignProcessToJobObject(job, int(begun._handle))
    said = begun.communicate()[1]
    K32.QueryInformationJobObject(job, 1, C.byref(used), C.sizeof(used), None)
    K32.QueryInformationJobObject(job, 9, C.byref(most), C.sizeof(most), None)
    K32.CloseHandle(job)
    ran, seconds = re.search(r"^Ran (\d+) test", said, re.M), time.monotonic() - started
    short = not ran or int(ran[1]) != len(tests) and "skipped=" not in said      # a test that was found and did not run counts as failed
    return group, tests, whole, begun.returncode or short, seconds, said, (used.user + used.kernel) / 1e7 / max(seconds, 0.1), most.most // 2**20


def together(jobs, loads, sizes):
    """Runs the jobs, the longest first, and as many at once as the processor has room for. MEASURED: a job of the Agent waits nine tenths of its time, a test of the window keeps more than
    one core busy. Eight of any kind at once took as long as five, and three tests failed because of it."""
    todo, busy, begun = sorted(jobs, key=lambda j: -j[0]), {}, []
    load, size = lambda job: min(loads.get(job[1], 1.0), ROOM), lambda job: sizes.get(job[1], EACH_MB)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        while todo or busy:
            free = ROOM - sum(load(job) for job in busy.values())
            begun = [b for b in begun if time.monotonic() - b[0] < SETTLED]      # these have not taken their memory yet
            room = monitor.free_mb() - KEEP_MB - sum(mb for _, mb in begun)
            while len(busy) < AT_ONCE and (job := next((j for j in todo if load(j) <= free + 0.01 and (not busy or size(j) <= room)), None)):
                todo.remove(job)
                begun.append((time.monotonic(), size(job)))
                room -= size(job)
                busy[pool.submit(run, *job[1:])] = job
                free -= load(job)
            for done in wait(busy, 2, FIRST_COMPLETED).done:
                del busy[done]
                yield done.result()


def main(words):
    groups, times, loads, sizes, before, had = found(), {}, {}, {}, files_now(), []
    try:
        known = json.loads(TIMES.read_text("utf-8"))
        times, loads, sizes = known["times"], known["loads"], known.get("sizes", {})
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
    with contextlib.suppress(OSError, ValueError, KeyError):
        old = json.loads(PASSED.read_text("utf-8"))
        had = old["passed"] if not words and before and old["files"] == before else []
    done = {(group, t) for group, some in had for t in some}
    if done:
        print(f"{len(done)} tests passed already with exactly these files, in a run that was stopped.", flush=True)
        for calm, some in work.items():
            work[calm] = [job for job in some if not all((job[1], t) in done for t in job[2])]
    known = {f"{group}.{t}" for group, tests in groups.items() for t in tests}
    TIMES.parent.mkdir(exist_ok=True)
    count, failed, began = sum(map(len, work.values())), 0, time.monotonic()
    for some in work.values():
        for group, tests, whole, bad, seconds, output, load, most in together(some, loads, sizes):
            failed += bool(bad)
            if bad:
                print(output)
            times.update({where: float(took) for took, _, where in TOOK.findall(output) if where in known})
            loads[group] = round(max(load, loads.get(group, 0) * 0.9), 2)      # on a crowded computer it looks smaller than it is
            sizes[group] = round(max(most, sizes.get(group, 0) * 0.9)) if most else sizes.get(group, EACH_MB)
            if not bad and not words and before:
                had.append([group, tests])
                PASSED.write_text(json.dumps({"files": before, "passed": had}), "utf-8")
            TIMES.write_text(json.dumps({"times": times, "loads": loads, "sizes": sizes}, indent=0), "utf-8")      # at once: a run that is stopped has still taught something
            print(f"{'FAILED' if bad else 'ok    '} {group if whole else f'{group} ({len(tests)} tests)':40} {seconds:6.1f}s  {len(tests)} tests, load {load:.1f}, {most} MB", flush=True)
    times = {name: took for name, took in times.items() if name in known}
    print("The slowest: " + ", ".join(f"{name} {took:.0f}s" for name, took in sorted(times.items(), key=lambda t: -t[1])[:10]))
    print(f"{count - failed} of {count} groups passed in {(time.monotonic() - began) / 60:.1f} minutes.")
    if not words:
        PASSED.unlink(missing_ok=True)                       # it came to its end: the next one runs everything, also after a fault
    return failed > 0 or not count


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
