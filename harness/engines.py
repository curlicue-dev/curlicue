"""Fetches builds of llama.cpp: the usual one when it is missing, and the one made for this graphics card, to compare the two.

Everything comes from the makers of llama.cpp on GitHub, and counts only with the fingerprint that GitHub gives. A download that broke off goes
on where it was, also after the app was closed. A new build is tried out beside its place, so a half one is never used.
"""
import hashlib
import http.client
import json
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import config
from harness import monitor, trust, workshop
from harness.files import CommandError

RELEASES = "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10"
KINDS = {"vulkan": ("Vulkan", r"vulkan", 30), "cuda": ("CUDA, by NVIDIA", r"cuda-[\d.]+", 800), "hip": ("ROCm, by AMD", r"(rocm|hip)[\w.-]*", 450), "sycl": ("SYCL, by Intel", r"sycl", 200)}      # the name, how its file is called, and about how many MB it is at most
OLD_NVIDIA = re.compile(r"\b(gtx (74|75|8\d|9\d|10\d)\d|titan (x|v)|quadro (k\d200|m|p|gv)|mx[123]\d\d|gt 10\d\d|[89][1-4]\dmx?|tesla (m|p|v)\d)", re.I)      # NVIDIA's newest files no longer know these
# The builds of the other two makers leave out their older chips too: AMD's begins with the RX 5000 cards, Intel's with the processors of the 11th generation. The usual build runs on all of them
OLD_AMD = re.compile(r"\b(rx ?[45]\d\d\b|(rx )?vega|radeon (pro )?vii\b|r[579] |hd \d{4}|pro (wx|duo|ssg|[45]\d\d\b)|firepro)", re.I)
OLD_INTEL = re.compile(r"\b(u?hd graphics( p?\d{3,4})?|iris( plus| pro)?( graphics)?( p?\d{3,4})?)$", re.I)
NEW_INTEL = re.compile(r"\buhd graphics( 7\d\d)?$", re.I)          # without a number it can be old or new
MARK, ROOM_GB = "curlicue.json", 6                               # the file in a folder that says it is ours; what packed and unpacked files need
NO_DLL = 0xC0000135
LOST = (trust.Garbled, urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError)


def made_for(cards):
    """Which kind of build was made for the biggest of these [(name, MB)] graphics chips, or "" when only the usual one fits."""
    for name, mb in sorted(cards, key=lambda c: -c[1]):
        low = name.lower()
        if any(word in low for word in ("nvidia", "geforce", "quadro", "tesla")):
            return "cuda"
        if "amd" in low or "radeon" in low:
            return "hip" if mb >= monitor.CARD_MB and not OLD_AMD.search(name.replace("(TM)", "")) else ""       # those without memory of their own are not supported
        if "intel" in low:
            plain = re.sub(r"\((r|tm)\)", "", low).strip()
            return "sycl" if NEW_INTEL.search(plain) or not OLD_INTEL.search(plain) else ""
    return ""


def pick(releases, kind, old=False):
    """(release, its files) from the newest release that has this build. The CUDA build comes in two parts."""
    pattern = re.compile(rf"llama-b\d+-bin-win-{KINDS[kind][1]}-x64\.zip")
    number = lambda name: [int(n) for n in re.findall(r"\d+", name.split("-win-")[1])]
    for release in releases:
        files = {a["name"]: a for a in release.get("assets", ())}
        if found := sorted(filter(pattern.fullmatch, files), key=number):
            name = found[0 if old else -1]
            extra = "cudart-llama-" + name.split("-", 2)[2]
            return release["tag_name"], [files[n] for n in (name, extra) if n in files]
    raise CommandError("The newest versions of llama.cpp have no such build.")


class EngineStore:
    TYPE = "engines"                                             # what its messages are called

    def __init__(self, tell=lambda message: None):
        self.tell, self.lock, self.quit = tell, threading.Lock(), threading.Event()
        self.doing, self.problem, self.lost = None, "", False    # {kind, doing, part, left} while something happens; lost: only the connection failed

    # ------------------------------------------------------------ what is here
    @staticmethod
    def place(kind):
        return config.APPS_DIR / ("llama.cpp" if kind == "vulkan" else f"llama.cpp-{kind}")

    def missing(self):
        """Is there no program to run models with, and may we put one there? Somebody who named a place of their own looks after it."""
        return not config.LLAMA_SERVER.exists() and config.LLAMA_SERVER.parent == self.place("vulkan")

    def offer(self):
        """The build for this graphics card, or None. tried: it was compared here before and was no faster."""
        kind = made_for(monitor.graphics())
        if not kind:
            return None
        return {"kind": kind, "name": KINDS[kind][0], "megabytes": KINDS[kind][2], "here": any(chip == dict(workshop.CHIPS)[kind] for _, chip, _, _ in workshop.builds())}

    def view(self):
        return {"doing": self.doing, "problem": self.problem}

    # ------------------------------------------------------------ fetching
    def install(self, kind):
        """In the background. Afterwards doing is None, and problem says what went wrong."""
        if kind not in KINDS:
            raise CommandError("There is no such build.")
        self._begin(kind)

    def _begin(self, kind):
        with self.lock:
            if self.doing:
                raise CommandError("One moment, it is still busy.")
            self.doing, self.problem, self.lost = {"kind": kind, "doing": "Downloading", "part": 0, "left": 0}, "", False
            self.quit.clear()
        self._show()
        threading.Thread(target=self._guarded, args=(kind,), daemon=True).start()

    def watch(self, seconds=45):
        """Called once, when the app starts. FOUND: the model came by itself after a break, and the program that runs it did not."""
        def run():                                               # a half one from before the app was closed counts as lost, too
            half = config.LLAMA_SERVER.parent
            self.lost = self.lost or half.with_name(f"{half.name}.new").joinpath("plan.json").exists()
            while True:
                self.again()
                time.sleep(seconds)
        threading.Thread(target=run, daemon=True).start()

    def again(self):
        """Once more, if only the connection was lost and nothing can run a model without it."""
        if self.lost and not self.doing and self.missing():
            try:
                self.install("vulkan")
            except CommandError:                                 # somebody else was faster
                pass

    def stop(self):
        """What is here already is kept for the next time."""
        self.quit.set()

    def _show(self, **changes):
        if changes and self.doing:
            self.doing = {**self.doing, **changes}
        self.tell({"type": self.TYPE, **self.view()})

    def _guarded(self, kind):
        try:
            self._install(kind)
        except InterruptedError:
            pass
        except CommandError as error:
            self.problem = str(error)
        except LOST as error:
            self.problem, self.lost = f"The connection broke off. {trust.plain(error)}", not isinstance(error, urllib.error.HTTPError)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
            self.problem = f"That did not work. {trust.plain(error)}"
        finally:
            self.doing = None
            self._show()

    def _install(self, kind):
        target = self.place(kind)
        if target.exists():
            if (target / "llama-server.exe").exists():
                return
            if any(target.iterdir()):                            # something of the user's own
                raise CommandError(f"There is a folder {target} already, without llama-server.exe in it. Move it away first.")
            target.rmdir()
        config.APPS_DIR.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(config.APPS_DIR).free < ROOM_GB * 2**30:
            raise CommandError(f"There is too little room on the drive. This needs {ROOM_GB} GB for a moment.")
        box = config.APPS_DIR / f"{target.name}.new"
        box.mkdir(exist_ok=True)
        plan = self._plan(box, kind)
        whole, before, begun = sum(f["size"] for f in plan["files"]), 0, time.monotonic()
        for file in plan["files"]:
            self._fetch(file, box / file["name"], before, whole, begun)
            before += file["size"]
        self._show(doing="Unpacking", part=0.95, left=0)
        with tempfile.TemporaryDirectory(dir=box, ignore_cleanup_errors=True) as folder:
            for file in plan["files"]:
                with zipfile.ZipFile(box / file["name"]) as packed:
                    packed.extractall(folder)                    # leaves out ".." and drive letters by itself
            program = next(Path(folder).rglob("llama-server.exe"), None)
            if not program:
                raise CommandError("The download does not hold the program, so it was not used.")
            self._show(doing="Trying it out", part=0.98)
            try:
                self._try(program, kind)
            except CommandError:
                shutil.rmtree(box, ignore_errors=True)           # a second time would end the same
                raise
            if self.quit.is_set():
                raise InterruptedError
            (program.parent / MARK).write_text(json.dumps({"kind": kind, "release": plan["release"]}), "utf-8")
            self._move(program.parent, target)
        shutil.rmtree(box, ignore_errors=True)
        for known in (workshop._help, workshop.guessers, workshop._version):      # it may have been asked for while it was not there
            known.cache_clear()

    @staticmethod
    def _move(source, target):
        for wait in (0.5, 1, 2, 4, 0):                           # a virus scanner looks into new files for a moment
            try:
                return source.replace(target)
            except OSError:
                if not wait:
                    raise CommandError("The files could not be put in place. Is a virus scanner busy with them? Try it again.") from None
                time.sleep(wait)

    def _plan(self, box, kind):
        """The files that are fetched. After a break it is the same ones, so that the first half fits the second."""
        note = box / "plan.json"
        try:
            plan = json.loads(note.read_text("utf-8"))
            if plan["kind"] == kind and time.time() - plan["made"] < 14 * 24 * 3600:
                return plan
        except (OSError, ValueError, KeyError):
            pass
        for old in box.iterdir():
            shutil.rmtree(old, ignore_errors=True) if old.is_dir() else old.unlink(missing_ok=True)
        with self._open(RELEASES) as answer:
            releases = trust.told(answer, list)
        release, files = pick(releases, kind, any(OLD_NVIDIA.search(name) for name, _ in monitor.graphics()))
        if any(not str(f.get("digest")).startswith("sha256:") for f in files):
            raise CommandError("GitHub gives no fingerprint for this download, so it was not used.")
        plan = {"kind": kind, "made": time.time(), "release": release, "files": [{"name": f["name"], "size": f["size"], "sha256": f["digest"][7:], "address": f["browser_download_url"]} for f in files]}
        note.write_text(json.dumps(plan), "utf-8")
        return plan

    @staticmethod
    def _open(address, start=0):
        answer = urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "curlicue", **({"Range": f"bytes={start}-"} if start else {})}), timeout=40)
        host = urllib.parse.urlsplit(answer.url)
        if host.scheme != "https" or not ("." + (host.hostname or "")).endswith((".github.com", ".githubusercontent.com")):
            answer.close()
            raise CommandError("The download was sent on to an unknown place, so it was stopped.")
        return answer

    def _fetch(self, file, target, before, whole, begun):
        part, told, fresh = target.with_name(target.name + ".part"), 0, 0
        if target.exists():                                      # it is checked before it gets this name
            return
        have = part.stat().st_size if part.exists() else 0
        if have > file["size"]:
            part.unlink()
            have = 0
        if have < file["size"]:
            with self._open(file["address"], have) as answer:
                if have and answer.status != 206:                # it starts again from the beginning
                    have = 0
                with open(part, "ab" if have else "wb") as out:
                    while piece := answer.read(2**18):
                        if self.quit.is_set():
                            raise InterruptedError
                        out.write(piece)
                        have, fresh = have + len(piece), fresh + len(piece)
                        if have > file["size"]:
                            break
                        if time.monotonic() - told > 0.5:
                            told = time.monotonic()
                            self._show(part=round((before + have) / whole * 0.95, 3), left=round((whole - before - have) * (told - begun) / max(1, before + fresh)))
            if have < file["size"]:
                raise ConnectionError("The download ended too early.")
        with open(part, "rb") as done:
            seen = hashlib.file_digest(done, "sha256").hexdigest()
        if seen != file["sha256"]:
            part.unlink()
            raise CommandError("The download arrived damaged and was thrown away. Try it again.")
        part.replace(target)

    @staticmethod
    def _try(program, kind):
        """Does it start, and does it see a graphics chip? The usual one may also work without."""
        ran = subprocess.run([str(program), "--list-devices"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
        if ran.returncode & 0xFFFFFFFF == NO_DLL and kind == "vulkan":
            raise CommandError("A part of Windows is missing: the Visual C++ runtime, from Microsoft. Run the installer of Curlicue again, it brings it.")
        if kind != "vulkan" and not re.search(r"^\s+\w+\d+: .+$", ran.stdout + ran.stderr, re.M):
            raise CommandError("It does not work with this graphics card or its driver, so it was thrown away.")
        if ran.returncode:
            raise CommandError("The program was downloaded but does not start.")

    # ------------------------------------------------------------ afterwards
    def tidy(self):
        """Throws away the builds of ours that no model uses, because they were no faster. Answers their kinds."""
        gone = []
        used = {m.program for m in (*config.MODELS.values(), *config.PRIVATE_MODELS.values()) if m.program} | {t["program"] for t in config.linked().get("tuned", {}).values() if t.get("program")}      # the first model is not in use before the app opens again
        for kind in KINDS:
            folder = self.place(kind)
            if kind != "vulkan" and (folder / MARK).is_file() and not any(Path(p).is_relative_to(folder) for p in used):
                away = folder.with_name(folder.name + ".old")
                try:
                    folder.replace(away)                         # all or nothing
                except OSError:                                  # in use: another time
                    continue
                shutil.rmtree(away, ignore_errors=True)
                gone.append(kind)
        return gone
