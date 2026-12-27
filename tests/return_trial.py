"""What does it cost to go back to a long conversation after another role interrupted it? Usage: python tests/return_trial.py [name ...]

The coder's conversation is about 6,000 tokens. A judge interrupts it, then the coder goes on. "read again" is what the coder had to read twice.
"""
import json, shutil, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from harness import monitor

PORT, STORE = 8099, config.DATA_DIR / "slot-trial"
SAVE, CACHE = ("--slot-save-path", str(STORE)), ("--cache-disk", str(STORE), "--cache-disk-min-tokens", "1024")
WAYS = {                                                         # extra flags, with the picture part or not, save and restore by hand or not
    "now": ((), True, False),
    "save": (SAVE, True, True),
    "save-no-picture": (SAVE, False, True),
    "ram-1500": (("--cache-ram", "1500"), True, False),
    "disk": (("--cache-ram", "1", *CACHE), True, False),
    "disk-300": (("--cache-ram", "300", *CACHE), True, False),
    "disk-no-picture": (("--cache-ram", "1", *CACHE), False, False),
}
CODE = "\n".join(p.read_text("utf-8") for p in sorted((Path(config.__file__).parent / "harness").glob("[efs]*.py")))


def ask(path, body=None, timeout=600):
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(request, timeout=timeout).read())
    except urllib.error.HTTPError as error:
        return {"error": error.read().decode("utf-8", "replace")[:300]}


def chat(name, messages, budget, tokens=60):
    began = time.monotonic()
    reply = ask("/v1/chat/completions", {"messages": messages, "max_tokens": tokens + budget, "temperature": 0, "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": True}, "thinking_budget_tokens": budget})
    if "error" in reply:
        raise SystemExit(f"{name}: {reply['error']}")
    t, text = reply["timings"], reply["choices"][0]["message"]["content"]
    print(f"   {name:34} read {t['prompt_n']:5} of {t['prompt_n'] + t.get('cache_n', 0):5} in {t['prompt_ms'] / 1000:5.1f} s, whole call {time.monotonic() - began:5.1f} s, free {monitor.free_mb()} MB   {text[:50]!r}", flush=True)
    return text


def trial(name):
    extra, picture, by_hand = WAYS[name]
    shutil.rmtree(STORE, ignore_errors=True)
    STORE.mkdir(parents=True)
    model, flags = config.MODELS[config.PLANNER], list(config.MODELS[config.PLANNER].flags)
    if "--cache-ram" in extra:
        at = flags.index("--cache-ram")
        del flags[at:at + 2]
    print(f"--- {name}", flush=True)
    log = open(config.LOGS_DIR / f"return-{name}.log", "w")
    server = subprocess.Popen([str(config.LLAMA_SERVER), "-m", str(model.path), "-c", str(model.context), "--port", str(PORT), "--host", "127.0.0.1", "--no-ui", "--no-slots",
                               *(("--mmproj", str(model.mmproj)) if picture else ()), *flags, *extra], stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        while "status" not in (health := _health(server)):
            time.sleep(0.5)
        coder = [{"role": "system", "content": "You are a programmer. Answer in one short sentence."}, {"role": "user", "content": CODE[:22_000] + "\n\nWhich part would you test first?"}]
        coder += [{"role": "assistant", "content": chat("coder, first time", coder, 0)}, {"role": "user", "content": "Why?"}]
        for budget, kind in ((80, "with thinking"), (0, "without thinking")):
            coder += [{"role": "assistant", "content": chat(f"coder goes on, {kind}", coder, budget)}, {"role": "user", "content": f"RESULT\n{CODE[60_000:61_500]}\nAnd this?"}]
            if by_hand:
                began = time.monotonic()
                saved = ask("/slots/0?action=save", {"filename": "coder.bin"})
                print(f"   saved: {str(saved)[:200]} {time.monotonic() - began:.1f} s", flush=True)
            chat("judge interrupts", [{"role": "system", "content": "You judge tests."}, {"role": "user", "content": CODE[90_000 + budget * 100:102_000 + budget * 100] + "\n\nWhat is this?"}], 0)
            if by_hand:
                began = time.monotonic()
                saved = ask("/slots/0?action=restore", {"filename": "coder.bin"})
                print(f"   restored: {str(saved)[:200]} {time.monotonic() - began:.1f} s", flush=True)
            coder += [{"role": "assistant", "content": chat(f"BACK TO THE CODER, {kind}", coder, 0)}, {"role": "user", "content": "And then?"}]
        print("   files: " + (", ".join(f"{p.name[:20]} {p.stat().st_size / 2**20:.0f} MB" for p in STORE.rglob("*") if p.is_file()) or "none"), flush=True)
    finally:
        server.kill()
        server.wait()
        log.close()
        shutil.rmtree(STORE, ignore_errors=True)
        time.sleep(4)


def _health(server):
    if server.poll() is not None:
        raise RuntimeError("it did not start, see the log")
    try:
        return ask("/health", timeout=2)
    except OSError:
        return {}


def in_the_app():
    """The same through the app's own model manager, also with another model in between."""
    from harness.models import ModelManager
    models = ModelManager()
    coder = [{"role": "system", "content": "You are a programmer. Answer in one short sentence."}, {"role": "user", "content": CODE[:22_000] + "\n\nWhich part would you test first?"}]
    judge = [{"role": "system", "content": "You judge tests."}, {"role": "user", "content": CODE[90_000:100_000] + "\n\nWhat is this?"}]
    print("--- the app itself", flush=True)
    try:
        for who, key, messages, chat in (("coder", config.PLANNER, coder, "coder-trial"), ("judge", config.PLANNER, judge, None), ("coder", config.PLANNER, coder, "coder-trial"), ("other model", config.HELPER, judge, None), ("coder", config.PLANNER, coder, "coder-trial")):
            models.load(key)
            began = time.monotonic()
            reply = models.chat(messages, max_tokens=60, steady=chat is not None, chat=chat)
            print(f"   {who:12} {reply.prompt_tokens:5} tokens, {time.monotonic() - began:5.1f} s   kept {[p.stat().st_size // 2**20 for p in config.CHATS_DIR.iterdir()]} MB   {reply.text[:60]!r}", flush=True)
            if who == "coder":
                coder += [{"role": "assistant", "content": reply.text}, {"role": "user", "content": "And then?"}]
        models.forget("coder-trial")
        print("   left behind:", [p.name for p in config.CHATS_DIR.iterdir()])
    finally:
        models.unload()


for way in sys.argv[1:] or WAYS:
    if way == "app":
        in_the_app()
        continue
    try:
        trial(way)
    except (Exception, SystemExit) as error:
        print(f"   FAILED: {error}", flush=True)
