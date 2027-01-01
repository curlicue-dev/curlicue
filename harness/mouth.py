"""Fetches the voice that reads answers aloud, when somebody presses the speaker for the first time: sherpa-onnx from the Python package index, and a small voice model from GitHub.

All are one version that was tried out, and count only with the right fingerprint. A download that broke off goes on where it was. Before anything goes to its place, it has to speak a word.
"""
import json
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path

import config
from harness import speech
from harness.ears import EarStore
from harness.files import CommandError

PYTHON = (3, 13)                     # the engine is made for this one
WHEELS = ({"name": "engine.whl", "size": 2_288_187, "sha256": "195455d8d6cc49f616e9d459b7d08f10a32daf2ddcbe90d4d479a8ba9aab28bf",
           "address": "https://files.pythonhosted.org/packages/52/1f/a96759b33dab99647e57f94040d678c332e0d7eb595127d1e0b4e0b9af27/sherpa_onnx-1.13.8-cp313-cp313-win_amd64.whl"},
          {"name": "core.whl", "size": 16_903_581, "sha256": "5579e80196d516e6dae23c8f629292ce3142ab8869925d32b94612fd86f93733",
           "address": "https://files.pythonhosted.org/packages/94/38/64356ad97f68fffcf01fe7545407ad18a2ea86c1ffae5b0950f7fac73638/sherpa_onnx_core-1.13.8-py3-none-win_amd64.whl"})
VOICE = {"name": "voice.tar.bz2", "size": 128_774_318, "sha256": "82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427",
         "address": "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2"}


def possible():
    return sys.version_info[:2] == PYTHON


class VoiceStore(EarStore):
    TYPE = "mouth"
    HOSTS = (".github.com", ".githubusercontent.com", ".pythonhosted.org")

    @staticmethod
    def ready():
        return bool(speech.voices())

    def install(self):
        if self.ready():
            raise CommandError("The voice is ready already.")
        if not possible():
            raise CommandError("The voice needs Python 3.13. Install Curlicue with its own installer: it brings that.")
        self._begin("mouth")

    def _install(self, _):
        engine, voice = (config.SPEECH_ENGINE / "sherpa_onnx").exists(), (config.SPEECH_LIGHT / "voice.bin").exists()
        for place, there in ((config.SPEECH_ENGINE, engine), (config.SPEECH_LIGHT, voice)):
            if not there and place.exists() and any(place.iterdir()):      # something of the user's own
                raise CommandError(f"There is a folder {place} already, without the voice in it. Move it away first.")
        files = [*(() if engine else WHEELS), *(() if voice else (VOICE,))]
        box = config.SPEECH_LIGHT.parent / "voice.new"
        box.mkdir(parents=True, exist_ok=True)
        config.SPEECH_ENGINE.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(box).free < 10**9:
            raise CommandError("There is too little room on the drive. This needs 1 GB for a moment.")
        whole, before, begun = sum(f["size"] for f in files), 0, time.monotonic()
        for file in files:
            self._fetch(file, box / file["name"], before, whole, begun)
            before += file["size"]
        self._show(doing="Unpacking", part=0.96, left=0)
        with tempfile.TemporaryDirectory(dir=box, ignore_cleanup_errors=True) as folder:
            made, sounds = Path(folder) / "engine", Path(folder) / "voice"
            for file in () if engine else WHEELS:
                with zipfile.ZipFile(box / file["name"]) as packed:
                    packed.extractall(made)                      # leaves out ".." and drive letters by itself
            if not voice:
                with tarfile.open(box / VOICE["name"]) as packed:
                    packed.extractall(sounds, filter="data")     # refuses places outside the folder
                sounds = next((f.parent for f in sounds.rglob("voice.bin")), None)
                if not sounds:
                    raise CommandError("The download does not hold the voice, so it was not used.")
            self._show(doing="Trying it out", part=0.98)
            self._speaks(config.SPEECH_ENGINE if engine else made, config.SPEECH_LIGHT if voice else sounds)
            if self.quit.is_set():
                raise InterruptedError
            for source, place, there in ((made, config.SPEECH_ENGINE, engine), (sounds, config.SPEECH_LIGHT, voice)):
                if not there:
                    if place.exists():
                        place.rmdir()
                    self._move(source, place)
        shutil.rmtree(box, ignore_errors=True)

    @staticmethod
    def _speaks(engine, voice):
        """One word, which nobody hears: the sound is only counted."""
        ran = subprocess.run([sys.executable, "-I", str(config.PROJECT_DIR / "harness" / "speech_worker.py"), str(engine), str(voice), str(voice), "2"], input=json.dumps({"text": "Hello.", "voice": 100, "speed": 1.0}).encode() + b"\n",
                             capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
        if len(ran.stdout) < 1000 or struct.unpack("<I", ran.stdout[:4])[0] < 1000:
            raise CommandError("The voice was downloaded but does not speak here. Run the installer of Curlicue again: it brings a part of Windows that may be missing.")
