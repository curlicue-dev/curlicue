"""Turns speech into text on this computer, with whisper.cpp. The recording is never written to the drive."""
import base64
import binascii
import re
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
    with one_at_a_time:
        try:
            # FOUND: it cannot open a path with ö or И in it, and a user's name stands in every path. So it gets the sound itself, and looks for the model where it starts.
            # MEASURED: without -of it takes the - for a place to write to, and says nothing at all. No file is made
            done = subprocess.run([str(config.WHISPER), "-m", config.WHISPER_MODEL.name, "-f", "-", "-of", "none", *([] if times else ["-nt"]), "-np", "-t", "4", "-l", "en"],
                                  input=data, cwd=config.WHISPER_MODEL.parent, capture_output=True, creationflags=NO_WINDOW, timeout=180 + len(data) // 32000)
        except subprocess.TimeoutExpired:
            raise CommandError("Understanding the recording took too long.") from None
    if done.returncode:
        raise CommandError("The recording could not be read.")
    said = done.stdout.decode("utf-8", "replace")
    if not times:
        return tidy(said)
    lines = [(int(h) * 3600 + int(m) * 60 + int(s), tidy(text)) for h, m, s, text in LINE.findall(said)]
    return [[second, text] for second, text in lines if text]
