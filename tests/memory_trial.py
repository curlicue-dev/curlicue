"""Does the planner keep working through many long, different conversations and a picture? Usage: python tests/memory_trial.py [name ...]
MODEL=<key> tests another model, ROUNDS=30 gives 60 replies, FULL=1 ends with one conversation that nearly fills the context, CONTEXT=49152 tries another size."""
import dataclasses, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from harness import engine, monitor
from harness.models import ModelError, ModelManager, picture

KEY = os.environ.get("MODEL", config.PLANNER)
BASE = config.MODELS[KEY]
ROOM = int(os.environ.get("CONTEXT", BASE.context))


def flags(drop=(), add=()):
    kept, skip = [], False
    for f in BASE.flags:
        if skip:
            skip = False
        elif f in drop:
            skip = True
        else:
            kept.append(f)
    return tuple(kept) + tuple(add)


SPEC = ("--spec-type", "--spec-draft-model", "--spec-draft-ngl", "--spec-draft-n-max")
WAYS = {
    "now": BASE.flags,
    "plain": flags(SPEC),
    "small-batch": flags((), ("-ub", "256")),
    "one-checkpoint": flags(("--ctx-checkpoints",), ("--ctx-checkpoints", "1")),
    "no-checkpoint": flags(("--ctx-checkpoints",), ("--ctx-checkpoints", "0")),
    "mtp-3": flags(("--spec-draft-n-max",), ("--spec-draft-n-max", "3")),
    "ngram": flags(("--spec-type",), ("--spec-type", "draft-mtp,ngram-mod")),
    "ngram-3": flags(("--spec-type", "--spec-draft-n-max"), ("--spec-type", "draft-mtp,ngram-mod", "--spec-draft-n-max", "3")),
    "ngram-short": flags(("--spec-type",), ("--spec-type", "draft-mtp,ngram-mod", "--spec-ngram-mod-n-max", "32", "--spec-ngram-mod-n-min", "16")),
}
source = "\n".join(p.read_text("utf-8") for p in sorted((Path(config.__file__).parent / "harness").glob("*.py")))
shot = next(iter(sorted((Path(config.__file__).parent / "ui" / "pictures").glob("*.png"))), None) or next(config.PROJECTS_DIR.rglob("*.png"))

for name in sys.argv[1:] or WAYS:
    config.MODELS[KEY] = dataclasses.replace(BASE, flags=WAYS[name], context=ROOM)
    models, good, lowest, speeds, failed = ModelManager(lambda *_: None), 0, 99999, [], ""
    models.load(KEY)
    began = time.monotonic()
    try:
        for n in range(int(os.environ.get("ROUNDS", 10))):
            system = {"role": "system", "content": "You read Python code. " * (1 + n % 3)}
            text = source[n * 5000:n * 5000 + 12000 + 2500 * (n % 4)]
            chat = [system, {"role": "user", "content": f"{text}\n\nDescribe in 60 words what this code does."}]
            if n % 5 == 4 and BASE.mmproj:
                chat[1] = {"role": "user", "content": [{"type": "text", "text": "What is in this picture?"}, picture(shot)]}
            for turn in range(2):
                reply = models.chat(chat, thinking=n % 3 == 0 and turn == 0, max_tokens=50, budget=60, steady=True, grammar=engine.COMMAND_FIRST if n % 3 == 1 and turn else None)
                lowest = min(lowest, monitor.free_mb())
                speeds.append(reply.speed)
                if not reply.text and not reply.thinking:
                    raise ModelError("an empty reply")
                chat += [{"role": "assistant", "content": reply.text or "ok"}, {"role": "user", "content": "Name one thing that could be better." if not turn else ""}]
                good += 1
                if turn: print(n + 1, monitor.free_mb(), "MB free", reply.speed, "tokens/s", flush=True)
        if os.environ.get("FULL"):
            before, began_full = lowest, time.monotonic()
            reply = models.chat([{"role": "user", "content": f"{source[:int((ROOM - 4500) * 3.6)]}\n\nWhat does this program do? Answer in 60 words."}], thinking=False, max_tokens=120)
            lowest = min(lowest, monitor.free_mb()); speeds.append(reply.speed); good += 1
            print(f"full: {reply.prompt_tokens} tokens read, {time.monotonic() - began_full:.0f} s, {monitor.free_mb()} MB free, answer {reply.text[:160]!r}", flush=True)
    except Exception as error:
        failed = f"FAILED at conversation {n + 1}: {str(error)[:200]}"
    print(f"{name:15} {good} replies, {sum(speeds) / max(1, len(speeds)):.1f} tokens/s, lowest free memory {lowest} MB, {time.monotonic() - began:.0f} s {failed}", flush=True)
    models.unload()
    time.sleep(4)
