"""Turns speech into text on this computer, with whisper.cpp. The recording is deleted as soon as it is read."""
import base64
import binascii
import re
import secrets
import subprocess
import threading

import config
from harness.files import CommandError
from harness.sandbox import NO_WINDOW

one_at_a_time = threading.Lock()


def ready():
    return config.WHISPER.exists() and config.WHISPER_MODEL.exists()


LINE = re.compile(r"\[(\d+):(\d\d):(\d\d)[.,]\d+ --> [^\]]*\]\s*(.*)")


def tidy(text):
    return re.sub(r"\[[A-Z_ ]+\]|\((?:silence|music|inaudible)[^)]*\)", "", " ".join(text.split()), flags=re.I).strip()


def listen(sound, times=False):
    """sound: a WAV file (16,000 samples a second, one channel) as base64. Returns the words, or with times a list of [second, words]."""
    if not ready():
        raise CommandError("The speech model is not downloaded.")
    try:
        data = base64.b64decode(sound, validate=True)
    except (binascii.Error, ValueError, TypeError):
        raise CommandError("That recording was not understood.") from None
    if not data.startswith(b"RIFF") or data[8:12] != b"WAVE":
        raise CommandError("That recording was not understood.")
    file = config.VOICE_DIR / f"{secrets.token_hex(8)}.wav"
    file.parent.mkdir(parents=True, exist_ok=True)
    with one_at_a_time:
        try:
            file.write_bytes(data)
            done = subprocess.run([str(config.WHISPER), "-m", str(config.WHISPER_MODEL), "-f", str(file), *([] if times else ["-nt"]), "-np", "-t", "4", "-l", "en"],
                                  capture_output=True, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=180 + len(data) // 32000)
        except subprocess.TimeoutExpired:
            raise CommandError("Understanding the recording took too long.") from None
        finally:
            file.unlink(missing_ok=True)
    if done.returncode:
        raise CommandError("The recording could not be read.")
    said = done.stdout.decode("utf-8", "replace")
    if not times:
        return tidy(said)
    lines = [(int(h) * 3600 + int(m) * 60 + int(s), tidy(text)) for h, m, s, text in LINE.findall(said)]
    return [[second, text] for second, text in lines if text]
