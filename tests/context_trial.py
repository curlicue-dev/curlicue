"""Fills a model's memory and asks for facts hidden at the start, middle and end. Usage: python tests/context_trial.py [part of the context, for example 0.85] [model]"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from harness import monitor
from harness.models import ModelManager

source = "\n".join(p.read_text("utf-8") for p in sorted((Path(config.__file__).parent / "harness").glob("*.py")))
facts = [("harbour", "4817"), ("violin", "2093"), ("glacier", "7756"), ("lantern", "3368")]
KEY = sys.argv[2] if len(sys.argv) > 2 else config.PLANNER
models = ModelManager()
models.load(KEY)
try:
    size = int(config.MODELS[KEY].context * float(sys.argv[1] if len(sys.argv) > 1 else 0.85))
    each = len(source[:100_000]) / models.count_tokens([{"role": "user", "content": source[:100_000]}])
    text = source[:int(size * each * 0.97)]
    for n, (word, number) in enumerate(facts):                   # at 5, 35, 65 and 95 percent
        at = text.index("\n", int(len(text) * (0.05 + 0.3 * n)))
        text = f"{text[:at]}\n# The secret number of the {word} is {number}.{text[at:]}"
    began = time.monotonic()
    reply = models.chat([{"role": "user", "content": text + "\n\nHidden in comments above are secret numbers of four things. List each thing with its number."}], max_tokens=120, temperature=0)
    print(f"{reply.prompt_tokens} tokens read and answered in {time.monotonic() - began:.0f} s, writing {reply.speed} tokens/s, found {sum(n in reply.text for _, n in facts)} of 4, free {monitor.free_mb()} MB, graphics {monitor.gpu_mb()} of {config.GPU_LIMIT_MB} MB")
finally:
    models.unload()
