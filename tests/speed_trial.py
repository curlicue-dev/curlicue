"""Measures how fast the planner reads and writes with different ways of guessing ahead. About 2 minutes each.

Usage: python tests/speed_trial.py [name ...]     a name can have another llama.cpp folder in front: llama.cpp-new:now
WRITING=1 leaves out the reading of long prompts, and measures more writing: about a minute each.
Extra flags for all of them can go in EXTRA, for example EXTRA="-ub 512".
"""
import json, os, subprocess, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from harness import monitor

_FLAGS = config.MODELS[config.PLANNER].flags                 # the file that guesses ahead, if machine.toml names one
HELPER = ("--spec-draft-model", _FLAGS[_FLAGS.index("--spec-draft-model") + 1], "--spec-draft-ngl", "all") if "--spec-draft-model" in _FLAGS else ()
WAYS = {
    "now": None,                                             # exactly the flags in machine.toml
    "plain": (),
    "mtp-2": (*HELPER, "--spec-type", "draft-mtp", "--spec-draft-n-max", "2"),
    "mtp-3": (*HELPER, "--spec-type", "draft-mtp", "--spec-draft-n-max", "3"),
    "mtp-4": (*HELPER, "--spec-type", "draft-mtp", "--spec-draft-n-max", "4"),
    "mtp-2+ngram": (*HELPER, "--spec-type", "draft-mtp,ngram-mod", "--spec-draft-n-max", "2"),
    "ngram-32": (*HELPER, "--spec-type", "draft-mtp,ngram-mod", "--spec-draft-n-max", "2", "--spec-ngram-mod-n-max", "32", "--spec-ngram-mod-n-min", "16"),
    "ngram-16": (*HELPER, "--spec-type", "draft-mtp,ngram-mod", "--spec-draft-n-max", "2", "--spec-ngram-mod-n-max", "16", "--spec-ngram-mod-n-min", "8", "--spec-ngram-mod-n-match", "16"),
    "mtp-3+ngram": (*HELPER, "--spec-type", "draft-mtp,ngram-mod", "--spec-draft-n-max", "3"),
}
SPEC = ("--spec-type", "--spec-draft-model", "--spec-draft-ngl", "--spec-draft-n-max")


def without(flags, names):
    """The flags without these names and their values."""
    drop = {i for i, f in enumerate(flags) if f in names}
    return tuple(f for i, f in enumerate(flags) if i not in drop and i - 1 not in drop)


CODE = (Path(__file__).resolve().parent.parent / "ui" / "js" / "util.js").read_text("utf-8")[:5000]
PROMPTS = {
    "new code": "Write a JavaScript class TodoList with add, remove, toggle, count and saving to localStorage. Only code.",
    "edit": f"Return this file in full with one change: every function gets a one-line comment above it.\n\n{CODE}",
    "reasoning": "A bakery sells 3 sizes of box. Think step by step, in plain sentences, about how to pack 47 rolls in boxes of 4, 6 and 10 with the fewest boxes and none half empty.",
}
PORT = 8099


def ask(path, body=None, timeout=300):
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(body).encode() if body else None, {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(request, timeout=timeout).read())



LONG = "\n".join(p.read_text("utf-8") for p in sorted((Path(config.__file__).parent / "harness").glob("[efs]*.py")))


def trial(name, folder, extra):
    model = config.MODELS[config.PLANNER]
    flags = model.flags if extra is None else without(model.flags, SPEC) + extra
    flags += tuple(os.environ.get("EXTRA", "").split())
    server_file = config.APPS_DIR / folder / "llama-server.exe" if folder else config.LLAMA_SERVER
    log = open(config.DATA_DIR / "logs" / f"speed-{folder}{name}.log", "w")
    server = subprocess.Popen([str(server_file), "-m", str(model.path), "-c", os.environ.get("CONTEXT", str(model.context)), "--port", str(PORT), "--host", "127.0.0.1", "--no-ui", "--mmproj", str(model.mmproj), *flags],
                              stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(240):
            if server.poll() is not None:
                return print(f"{name}: did not start, see speed-{name}.log", flush=True)
            try:
                ask("/health", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        for size in (12_000, 36_000) if not os.environ.get("WRITING") else ():
            t = ask("/v1/chat/completions", {"messages": [{"role": "user", "content": f"{size} letters of code.\n{LONG[size:size * 2]}\nWhat is this?"}], "max_tokens": 1})["timings"]
            print(f"{name:12} reading {t['prompt_n']} tokens: {t['prompt_per_second']:.0f}/s, {t['prompt_ms'] / 1000:.0f} s", flush=True)
        total = [0, 0]
        only = os.environ.get("ONLY", "")
        prompts = {k: v for k, v in PROMPTS.items() if k in only.split(",")} if only else {**PROMPTS, "judge": f"A test fails: 'move() after food must make the snake longer'. Which line is wrong, and why?\n\n{LONG[4000:9000]}", "plan": "Plan the rules of a Breakout game in detail: names, numbers, edge cases, and what can go wrong."} if os.environ.get("WRITING") else PROMPTS
        for kind, text in prompts.items():
            for thinking in ((False, True) if kind == "reasoning" else (kind in ("judge", "plan"),)):
                reply = ask("/v1/chat/completions", {"messages": [{"role": "user", "content": text}], "max_tokens": 350, "temperature": 0.6, "seed": 1, "chat_template_kwargs": {"enable_thinking": thinking}})
                t = reply["timings"]
                if thinking:
                    total = [total[0] + t["predicted_n"], total[1] + t["predicted_ms"] / 1000]
                print(f"{name:12} {kind + (' (thinking)' if thinking else ''):22} {t['predicted_per_second']:5.1f} tokens/s, {t['predicted_n']} tokens, guesses right {t.get('draft_n_accepted', 0)} of {t.get('draft_n', 0)}, reading {t['prompt_per_second']:.0f}/s", flush=True)
        print(f"{name:12} THINKING IN ALL {total[0] / max(total[1], 1):.1f} tokens/s", flush=True)
        shape = {"type": "json_schema", "json_schema": {"name": "steps", "schema": {"type": "object", "required": ["steps"], "properties": {"steps": {"type": "array", "minItems": 3, "maxItems": 5, "items": {"type": "object", "required": ["title", "goal"], "properties": {"title": {"type": "string"}, "goal": {"type": "string"}}}}}}}}
        reply = ask("/v1/chat/completions", {"messages": [{"role": "user", "content": "Plan a small web page with a timer, in 3 steps."}], "max_tokens": 600, "temperature": 0.6, "seed": 1, "response_format": shape, "chat_template_kwargs": {"enable_thinking": False}})
        t = reply["timings"]
        print(f"{name:12} {'structured reply':22} {t['predicted_per_second']:5.1f} tokens/s, valid: {len(json.loads(reply['choices'][0]['message']['content'])['steps'])} steps", flush=True)
        print(f"{name:12} graphics memory {monitor.gpu_mb()} of {config.GPU_LIMIT_MB} MB", flush=True)
        used = subprocess.run(["powershell", "-NoProfile", "-Command", "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)"], capture_output=True, text=True).stdout.strip()
        print(f"{name:12} memory left {used} MB", flush=True)
    finally:
        server.kill()
        server.wait()
        log.close()
        time.sleep(4)


for way in sys.argv[1:] or WAYS:
    place, _, key = way.rpartition(":")
    print(f"--- {way} {os.environ.get('EXTRA', '')}", flush=True)
    try:
        trial(key, place, WAYS[key])
    except OSError as error:
        print(f"{key}: FAILED {error}", flush=True)
