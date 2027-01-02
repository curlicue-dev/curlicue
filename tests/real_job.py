"""Runs one real job with the real models and no window, approving the plan by itself. For checking quality.

Usage: python tests/real_job.py "make me a snake game" [quick|normal|relentless]
       python tests/real_job.py --folder C:\\AI\\projects\\my-game "make the snake slower"      (change an existing project)
       python tests/real_job.py --resume        (carry on with the last job after a crash)
       python tests/real_job.py --resume 20261225-234728-963d      (carry on with this one, also after another job was run)
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config                                               # noqa: E402
from harness.engine import Engine                           # noqa: E402
from harness.models import ModelManager                     # noqa: E402
from harness.store import Store                             # noqa: E402

store = Store(config.DATA_DIR / "real-job-tests.db")
folder = ""
if sys.argv[1] == "--folder":
    folder = sys.argv[2]
    del sys.argv[1:3]
resuming = sys.argv[1] == "--resume"
wanted = sys.argv[2] if resuming and len(sys.argv) > 2 else ""
for old in [] if resuming and not wanted else store.jobs():
    if old["id"] == wanted:
        store.update_job(wanted, state="working", finished=None)
    elif old["state"] not in ("finished", "failed", "closed"):
        store.update_job(old["id"], state="closed")
live = (config.LOGS_DIR / "live.txt").open("w", encoding="utf-8", buffering=1)      # what the model is writing right now


def show(kind, data):
    if kind == "stream":
        live.write(data["text"])
        live.flush()
    elif kind == "model" and data["state"] in ("loading", "ready"):
        live.write(f"\n\n===== {data['model']} {data['state']}\n")


models = ModelManager(show)
engine = Engine(store, models)
engine.start()
listener = store.listen()
job_id = engine.job_id if resuming else engine.submit(sys.argv[1], folder=folder, persistence=sys.argv[2] if len(sys.argv) > 2 else "normal")
started = time.time()
try:
    ended = False
    while True:
        try:
            message = listener.get(timeout=1)
        except Exception:
            message = {}
        if message.get("type") == "event":
            data = {k: (v if not isinstance(v, str) else v[:700]) for k, v in message["data"].items() if k not in ("system", "asked", "code", "thinking")}
            print(f"[{time.time() - started:6.0f}s] {message['kind']:14} {str(data)[:1500]}")
        job = engine.current()
        if job["state"] == "asking":
            engine.answer({})
        elif job["state"] == "approval":
            for step in store.steps(job_id):
                print("   PLAN", {k: step[k] for k in ("title", "goal", "files", "test", "interface", "must")})
            engine.approve()
        elif job["state"] in ("finished", "failed", "waiting", "stopped") and listener.empty():
            if not ended:                                        # the state turns a moment before the report is written down
                ended = True
                time.sleep(2)
                continue
            print("END", job["state"], job.get("waiting_for", ""), job["folder"], f"{(time.time() - started) / 60:.1f} minutes")
            break
finally:
    engine.shut_down()
    models.unload()
