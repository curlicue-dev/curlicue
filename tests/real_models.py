"""Checks that need the real models. Run them one at a time, with no other model open.

python tests/real_models.py swaps        10 model changes: loads, memory handed back, nothing left running
python tests/real_models.py bench        GPU against CPU with llama-bench, 3 runs each (the helper)
python tests/real_models.py heat         5 minutes of steady writing, to see whether heat slows it down
python tests/real_models.py picture 512 512 "a red fox"    one picture, with peak memory (more options for sd-cli may follow)
Results are added to the AI folder, benchmarks\\measurements.json
"""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config                                               # noqa: E402
from harness import monitor                                 # noqa: E402
from harness.models import ModelManager                     # noqa: E402
from harness.sandbox import NO_WINDOW                       # noqa: E402

FILE = config.AI_DIR / "benchmarks" / "measurements.json"


def save(name, data):
    everything = json.loads(FILE.read_text("utf-8")) if FILE.exists() else {}
    reading = monitor.reading()
    everything[name] = {"when": time.strftime("%Y-%m-%d %H:%M"), "plugged_in": reading["plugged_in"], **data}
    FILE.write_text(json.dumps(everything, indent=1), "utf-8")
    print(json.dumps(everything[name], indent=1))


class Peak:
    """Remembers the lowest free RAM and the highest GPU memory and pagefile use."""
    def __enter__(self):
        first = monitor.reading()
        self.free, self.gpu, self.commit, self.start_commit, self.done = first["ram_free"], 0, 0, first["commit_used"], False
        self.thread = threading.Thread(target=self._watch, daemon=True)
        self.thread.start()
        return self

    def _watch(self):
        while not self.done:
            now = monitor.reading()
            self.free, self.gpu, self.commit = min(self.free, now["ram_free"]), max(self.gpu, now["gpu_used"] or 0), max(self.commit, now["commit_used"])
            time.sleep(0.5)

    def __exit__(self, *_):
        self.done = True
        self.thread.join()

    def data(self):
        return {"lowest_free_mb": round(self.free), "highest_gpu_mb": round(self.gpu), "highest_commit_mb": round(self.commit), "commit_before_mb": round(self.start_commit)}


def swaps():
    models, rows = ModelManager(lambda *_: None), []
    before = monitor.free_mb()
    try:
        for number, key in enumerate([config.HELPER, config.SECOND_CODER, config.PLANNER] * 4, 1):
            if number > 10:
                break
            started = time.monotonic()
            models.load(key)
            loaded = time.monotonic() - started
            words = models.chat([{"role": "user", "content": "Reply with the word ready."}], max_tokens=20).text.strip()
            others = [p for p in monitor.model_programs() if p[0] != models.process.pid]
            rows.append({"model": key, "load_seconds": round(loaded, 1), "said": words[:40], "free_mb": round(monitor.free_mb()), "gpu_mb": round(monitor.gpu_mb() or 0), "other_model_programs": len(others)})
            print(rows[-1])
    finally:
        models.unload()
    time.sleep(3)
    save("swaps", {"rows": rows, "free_before_mb": round(before), "free_after_mb": round(monitor.free_mb()), "left_running": len(monitor.model_programs())})


def bench():
    rows = []
    for name, extra in (("GPU", ["-ngl", "99"]), ("CPU", ["-ngl", "0", "-dev", "none"])):
        done = subprocess.run([str(config.LLAMA_SERVER.with_name("llama-bench.exe")), "-m", str(config.MODELS[config.HELPER].path), "-p", "512", "-n", "64", "-r", "3", "-o", "json", *extra],
                              capture_output=True, text=True, creationflags=NO_WINDOW, timeout=900)
        for test in json.loads(done.stdout[done.stdout.index("["):]):
            rows.append({"on": name, "what": "reading" if test["n_prompt"] else "writing", "tokens_per_second": round(test["avg_ts"], 1), "spread": round(test["stddev_ts"], 2), "runs": [round(s, 1) for s in test["samples_ts"]]})
            print(rows[-1])
    save("bench", {"model": config.MODELS[config.HELPER].name, "prompt": 512, "written": 64, "rows": rows})


def heat(minutes=5):
    models, rows, started = ModelManager(lambda *_: None), [], time.monotonic()
    try:
        models.load(config.SECOND_CODER)
        started = time.monotonic()
        while time.monotonic() - started < minutes * 60:
            reply = models.chat([{"role": "user", "content": f"Write story number {len(rows) + 1} about a lighthouse, in about 300 words."}], max_tokens=400)
            rows.append({"minute": round((time.monotonic() - started) / 60, 1), "tokens_per_second": round(reply.speed, 1)})
            print(rows[-1])
    finally:
        models.unload()
    speeds = [r["tokens_per_second"] for r in rows]
    save("heat", {"model": config.MODELS[config.SECOND_CODER].name, "minutes": minutes, "first": speeds[0], "last": speeds[-1], "lowest": min(speeds), "rows": rows})


def picture(width, height, prompt, *extra):
    models = ModelManager(lambda kind, d: print(d) if d.get("state") == "drawing" else None)
    output = config.AI_DIR / "benchmarks" / f"picture-{width}x{height}-{time.strftime('%H%M%S')}.png"
    with Peak() as peak:
        done = models.make_image(prompt, output, int(width), int(height), seed=42, extra=extra)
    save(" ".join((f"picture {width}x{height}", *extra)), {"prompt": prompt, "seconds": done["seconds"], **peak.data(), "file": str(output)})


if __name__ == "__main__":
    {"swaps": swaps, "bench": bench, "heat": heat, "picture": picture}[sys.argv[1]](*sys.argv[2:])
