"""Reads answers aloud with a natural voice that runs on the processor. The words and the sound stay in memory: nothing is written down and nothing leaves this computer."""
import base64
import json
import re
import struct
import subprocess
import sys
import threading

import config
from harness import monitor
from harness.files import CommandError
from harness.sandbox import NO_WINDOW

VOICES = config.VOICES                                       # (key, number in the voice file, what the user sees), from machine.toml
LIGHT = [(f"light_{sex}{n}", 100 + n - 1 + (5 if sex == "m" else 0), f"Light {word} {n} (half the memory)") for sex, word in (("f", "woman"), ("m", "man")) for n in range(1, 6)]
LIGHT.sort(key=lambda v: {"light_m1": 0, "light_f2": 1, "light_m3": 2}.get(v[0], 3))           # the three that the user likes best come first
USUAL = VOICES[0][1] if VOICES else 0
NUMBERS = {key: number for key, number, _ in VOICES + LIGHT}
QUIET_AFTER = 90                                             # seconds without a word, then the voice gives its memory back
NEEDS_MB, NEEDS_LIGHT_MB = 1100, 720                       # MEASURED: the full voice takes up to 690 MB, the light one 350. The rest stays free, so that a loaded model is not stopped
UNITS = {"km": "kilometres", "kg": "kilograms", "cm": "centimetres", "mm": "millimetres", "ml": "millilitres", "GB": "gigabytes", "MB": "megabytes", "ms": "milliseconds", "min": "minutes"}


def ready():
    return (config.SPEECH_MODEL / "model.onnx").exists() and (config.SPEECH_ENGINE / "sherpa_onnx").exists()


def light_ready():
    return (config.SPEECH_LIGHT / "voice.bin").exists() and (config.SPEECH_ENGINE / "sherpa_onnx").exists()


def voices():
    """What the user can pick from: four at most. An older choice keeps its voice until they pick another one."""
    men, women = ("light_m1", "light_m3"), ("light_f2", "light_f1")      # the ones that were liked best
    if not light_ready():
        full = [key for key, _, _ in VOICES] if ready() else []
        men, women = ([k for k in full if k[1:3] == f"{sex}_"][:2] for sex in "mf")
    return [[key, f"{word} {n}"] for word, keys in (("Man", men), ("Woman", women)) for n, key in enumerate(keys, 1)] or [[key, name] for key, _, name in VOICES[:4] if ready()]


def plain(text):
    """What a person would say when reading this out: no signs of formatting, no code, no addresses."""
    text = re.sub(r"```.*?(```|\Z)", " The code is in the chat. ", text, flags=re.S)
    if re.search(r"^\s*\|.*\|\s*$\n\s*\|[\s:|-]+\|", text, re.M):
        text = re.sub(r"(^\s*\|.*\|\s*$\n?)+", " The table is in the chat. ", text, flags=re.M)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://(?:www\.)?([\w.-]+)\S*", r"\1", text)
    text = re.sub(r"\\(?:rightarrow|to)\b|→|=>|->", " to ", text)
    text = re.sub(r"\\(?:times|cdot)\b|×", " times ", text)
    text = re.sub(r"\\[a-zA-Z]+|\\[()\[\]]|\$\$?(?=\D|$)", " ", text)
    text = re.sub(r"^\s*(?:#{1,6}|>|[-*+]|\[[ xX]\])\s+(?:\[[ xX]\]\s+)?", "", text, flags=re.M)
    text = re.sub(r"^\s*(\d+)[.)]\s+", r"\1: ", text, flags=re.M)
    text = re.sub(r"^\s*[-*_]{3,}\s*$", "", text, flags=re.M)
    text = re.sub(r"\*\*|__|~~|`|(?<!\w)[*_]|[*_](?!\w)", "", text)
    text = re.sub(r"(\d)\s*°\s*C\b", r"\1 degrees Celsius", text)
    text = re.sub(r"(\d)\s*°\s*F\b", r"\1 degrees Fahrenheit", text)
    text = re.sub(r"(\d)\s*°", r"\1 degrees", text)
    text = re.sub(r"(\d)\s*[–-]\s*(?=\d)", r"\1 to ", text) if not re.search(r"\d-\d+-\d", text) else text
    text = re.sub(r"(\d)\s*(" + "|".join(UNITS) + r")\b", lambda m: f"{m[1]} {UNITS[m[2]]}", text)
    text = re.sub(r"\s*[–—]\s*", ", ", text)
    text = text.replace("&", " and ").replace("≈", " about ").replace("~", " about ").replace("e.g.", "for example").replace("i.e.", "that is")
    text = re.sub(r"[^\w\s.,;:!?'\"()%$€£/+=<>-]", " ", text.replace("’", "'").replace("“", '"').replace("”", '"'))      # emoji and other signs
    lines = [line.strip() for line in text.splitlines() if re.search(r"\w", line)]
    return re.sub(r"\s+", " ", " ".join(line if line[-1] in ".!?:;,\"" else line + "." for line in lines)).strip()


class Speaker:
    def __init__(self):
        self.lock = threading.Lock()
        self.process = self.timer = None
        self.light = False                                       # is the light voice the one that is loaded?

    def say(self, text, voice="", speed=1.0):
        """Returns the spoken text as a WAV file in base64, or "" if there is nothing to say. With little memory the light voice speaks instead: self.light tells."""
        if not ready() and not light_ready():
            raise CommandError("The voice is not downloaded.")
        words = plain(str(text)[:6000])
        if not words:
            return ""
        sound = self._ask(words, NUMBERS.get(voice, USUAL if ready() else 100), max(0.6, min(1.6, float(speed))))
        if not sound:
            raise CommandError("This could not be read aloud.")
        return base64.b64encode(sound).decode()

    def _ask(self, words, number, speed):
        with self.lock:
            number = self._fitting(number)
            ask = json.dumps({"text": words, "voice": number, "speed": speed}).encode() + b"\n"
            if self.timer:
                self.timer.cancel()
            for attempt in (1, 2):
                try:
                    self._start(number >= 100)
                    self.process.stdin.write(ask)
                    self.process.stdin.flush()
                    head = self.process.stdout.read(4)
                    if len(head) == 4:
                        sound = self.process.stdout.read(struct.unpack("<I", head)[0])
                        break
                except OSError:
                    pass
                self._end()                                      # it was stopped from outside: once more with a new one
                if attempt == 2:
                    raise CommandError("The voice stopped working.")
            self.timer = threading.Timer(QUIET_AFTER, self.rest)
            self.timer.daemon = True
            self.timer.start()
        return sound

    def _fitting(self, number):
        """The voice that was asked for, or a light one of the same kind when there is not enough memory for it."""
        running = self.process and self.process.poll() is None
        if number < 100 and light_ready() and not (running and not self.light) and monitor.free_mb() + (350 if running else 0) < NEEDS_MB:
            return 105 if number in range(11, 20) or number in range(24, 28) else 100
        return number

    def warm(self, voice=""):
        """Loads the voice beforehand, while the user is still talking."""
        def load():
            try:
                self._ask("", NUMBERS.get(voice, USUAL), 1.0)
            except CommandError:
                pass                                             # it says so when there is something to read
        if ready() or light_ready():
            threading.Thread(target=load, daemon=True).start()

    def _start(self, light):
        if self.process and self.process.poll() is None:
            if light == self.light:
                return
            self._end()                                          # the other kind: a fresh start really gives the memory back
        self.light = light
        if monitor.free_mb() < (NEEDS_LIGHT_MB if light else NEEDS_MB):
            raise CommandError("There is not enough free memory for the voice right now. Close other apps, or pick a smaller model.")
        self.process = subprocess.Popen([sys.executable, "-I", str(config.PROJECT_DIR / "harness" / "speech_worker.py"), str(config.SPEECH_ENGINE), str(config.SPEECH_MODEL), str(config.SPEECH_LIGHT), "4"],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)

    def _end(self):
        process, self.process = self.process, None
        if process:
            process.kill()
            process.wait(10)
            process.stdin.close() if not process.stdin.closed else None
            process.stdout.close()

    def rest(self):
        """Gives the memory back."""
        with self.lock:
            self._end()
