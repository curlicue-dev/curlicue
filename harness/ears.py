"""Fetches what turns speech into text, when somebody presses the microphone for the first time: whisper.cpp from GitHub, and a small English model from Hugging Face.

Both are one version that was tried out, and count only with the right fingerprint. A download that broke off goes on where it was.
"""
import shutil
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import config
from harness import voice
from harness.engines import EngineStore
from harness.files import CommandError

PROGRAM = {"name": "whisper.zip", "size": 9_168_428, "sha256": "ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b",
           "address": "https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip"}
MODEL = {"name": "listen.bin", "size": 190_098_681, "sha256": "bfdff4894dcb76bbf647d56263ea2a96645423f1669176f4844a1bf8e478ad30",
         "address": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en-q5_1.bin"}
HOSTS = (".github.com", ".githubusercontent.com", ".huggingface.co", ".hf.co")


class EarStore(EngineStore):
    TYPE = "ears"
    HOSTS = HOSTS

    @staticmethod
    def ready():
        return voice.ready()

    def install(self):
        if self.ready():
            raise CommandError("The microphone is ready already.")
        if not config.WHISPER.exists() and config.WHISPER != config.APPS_DIR / "whisper.cpp" / "Release" / "whisper-cli.exe":
            raise CommandError("machine.toml names a place of its own for the speech program, and it is not there.")
        self._begin("ears")

    def _install(self, _):
        files = [(f, place) for f, place in ((PROGRAM, config.WHISPER), (MODEL, config.WHISPER_MODEL)) if not place.exists()]
        whole, before, begun = sum(f["size"] for f, _ in files), 0, time.monotonic()
        for file, place in files:
            box = config.APPS_DIR / "whisper.cpp.new" if file is PROGRAM else place.parent      # the model goes to its place under its own name, once it is checked
            box.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(box).free < file["size"] * 4:
                raise CommandError("There is too little room on the drive. This needs 1 GB for a moment.")
            packed = place if file is MODEL else box / file["name"]
            self._fetch(file, packed, before, whole, begun)
            before += file["size"]
            if file is PROGRAM:
                self._unpack(packed, box)

    def _unpack(self, packed, box):
        with tempfile.TemporaryDirectory(dir=box, ignore_cleanup_errors=True) as folder:
            with zipfile.ZipFile(packed) as z:
                z.extractall(folder)                             # leaves out ".." and drive letters by itself
            program = next(Path(folder).rglob("whisper-cli.exe"), None)
            if not program:
                raise CommandError("The download does not hold the program, so it was not used.")
            if subprocess.run([str(program), "--help"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW).returncode:
                raise CommandError("The speech program was downloaded but does not start. Run the installer of Curlicue again: it brings a part of Windows that may be missing.")
            target = config.WHISPER.parent
            if target.exists() and any(target.iterdir()):        # something of the user's own
                raise CommandError(f"There is a folder {target} already, without whisper-cli.exe in it. Move it away first.")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                target.rmdir()
            self._move(program.parent, target)
        shutil.rmtree(box, ignore_errors=True)

    def _open(self, address, start=0):
        answer = urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "curlicue", **({"Range": f"bytes={start}-"} if start else {})}), timeout=40)
        host = urllib.parse.urlsplit(answer.url)
        if host.scheme != "https" or not ("." + (host.hostname or "")).endswith(self.HOSTS):
            answer.close()
            raise CommandError("The download was sent on to an unknown place, so it was stopped.")
        return answer
