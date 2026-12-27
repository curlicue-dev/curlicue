"""Does a toy on the screen, or the voice, slow the model down? Each twice, and every time about something else: a repeated answer is much faster, because its words are guessed from the one before.
python tests/slowdown.py [model]"""
import subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import monitor, speech                         # noqa: E402
from harness.models import ModelManager                     # noqa: E402
models, speaker, least = ModelManager(lambda *_: None), speech.Speaker(), [99999]
key, stop = sys.argv[1] if len(sys.argv) > 1 else config.PLANNER, threading.Event()
def watch():
    while not stop.wait(0.5): least[0] = min(least[0], monitor.free_mb())
about = iter(["a lighthouse keeper", "a lost dog in Rome", "a baker who cannot sleep", "two rival gardeners", "a night train", "a clock that runs backwards", "a girl and a whale"])
def run(name):
    least[0] = 99999
    reply = models.chat([{"role": "user", "content": f"Write a story about {next(about)}, about 300 words."}], thinking=False, max_tokens=150, temperature=0)
    print(f"{name:12} {reply.speed:5.1f} tokens/s ({reply.tokens})   lowest free memory {least[0]} MB", flush=True)
threading.Thread(target=watch, daemon=True).start()
try:
    models.load(key); run("warming up")
    for _ in range(2):
        run("alone")
        toys = subprocess.Popen([sys.executable, "tests/toys_gpu.py", "gpu", "slice,cloth,tree", "1200x760", "30", "1"], stdout=subprocess.DEVNULL); time.sleep(4.5); run("with toys"); toys.wait(60)
        talking = threading.Event()
        def talk():
            while not talking.is_set(): speaker.say("The old lighthouse keeper climbed the stairs slowly, one hand on the cold wall, and lit the lamp for the last time that winter."); talking.wait(4.5)
        t = threading.Thread(target=talk); t.start(); time.sleep(2); run("with voice"); talking.set(); t.join()
finally:
    stop.set(); speaker.rest(); models.unload()
