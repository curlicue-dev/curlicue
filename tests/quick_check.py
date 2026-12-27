"""A look at one model in about two minutes: does it load, does it make sense, how fast is it and how much memory is left?
Usage: python tests/quick_check.py <key from config.MODELS or PRIVATE_MODELS>"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config                                               # noqa: E402
from harness import monitor                                 # noqa: E402
from harness.models import ModelError, ModelManager         # noqa: E402

key, low = sys.argv[1], [monitor.free_mb()]
models = ModelManager(lambda *_: None)
models.catalogue = {**config.MODELS, **config.PRIVATE_MODELS}
if monitor.free_mb() < models.catalogue[key].needs_free_mb:
    print("Note: less free memory than wanted:", monitor.free_mb(), "MB")


def ask(name, text, **options):
    start = time.time()
    reply = models.chat([{"role": "user", "content": text}], **options)
    low.append(monitor.free_mb())
    print(f"{name}: {time.time() - start:.1f} s, read {reply.prompt_tokens} tokens, wrote {reply.tokens} at {reply.speed} tokens/s, {reply.finish}, {low[-1]} MB free")
    return reply


try:
    start = time.time()
    models.load(key)
    low.append(monitor.free_mb())
    print(f"{models.catalogue[key].name}: loaded in {time.time() - start:.0f} s, {low[0]} MB free before, {low[-1]} MB after")
    print("  ", ask("sense", "Name the four largest planets of our solar system, largest first. Only the names.", max_tokens=60).text[:200].replace("\n", " | "))
    reply = ask("code", "Write a Python class LRUCache with get and put, without imports, and three short examples of its use. Only code.", max_tokens=500)
    print("  ", reply.text[:300].replace("\n", "\n   "))
    lines = "\n".join(f"Item {i}: shelf {i * 7 % 50}, weight {i * 13 % 90} kg." for i in range(170))
    print("  ", ask("reading", f"{lines}\n\nOn which shelf is item 123? Only the number.", max_tokens=20).text[:60], "(right: 11)")
    reply = ask("thinking", "A farmer has 17 sheep. All but 9 run away. How many are left, and why?", thinking=True, budget=300, max_tokens=700)
    print("  ", (reply.thinking[:120] + " ... " + reply.text[:200]).replace("\n", " "))
except ModelError as error:
    print("FAILED:", error)
finally:
    models.unload()
    print("lowest free:", min(low), "MB")
