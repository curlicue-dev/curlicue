"""The Models section: finds models on Hugging Face, downloads them, and links them. No model is named here: the lists come live from there.

It goes online only when the user searches, opens a repository or downloads. What it links is saved in linked.json (see config.py).
"""
import functools
import hashlib
import json
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import config
from harness import gguf, monitor
from harness.files import CommandError

HUB = "https://huggingface.co"
KINDS = {"chat": {"pipeline_tag": "text-generation"}, "code": {"search": "coder"}, "sees": {"pipeline_tag": "image-text-to-text"}}
REPO = re.compile(r"[A-Za-z0-9][\w.-]{0,95}/[A-Za-z0-9][\w.-]{0,95}")
QUANT = re.compile(r"(?:^|[-_.])((?:IQ|TQ|Q)\d(?:_[A-Z0-9]+)*|BF16|F16|F32|INT\d)(?=[-_.]|$)", re.I)
PIECE = re.compile(r"-(\d{5})-of-(\d{5})(?=\.gguf$)", re.I)
HELPER = re.compile(r"(?:^|[-_.])(mtp|draft|dflash\d?|eagle\d?|assistant|speculator)(?=[-_.]|$)", re.I)
ROLES = {"planner": "PLANNER", "coder": "CODER", "second_coder": "SECOND_CODER", "helper": "HELPER"}
PLAIN = ["-ngl", "all", "-np", "1", "--cache-ram", "0"]


STARTERS = config.PROJECT_DIR / "profiles" / "starters.json"      # for somebody who has no model yet. The only file of the app that names any; tools/starters.py keeps it true
CARDS = (4, 6, 8, 12, 16, 24, 32)        # GB


def quant(name):
    found = QUANT.findall(Path(name).stem)
    return found[-1].upper() if found else ""


def verdict(size_mb, room):
    """Does a model of this size fit? About 1 GB goes to the conversation and the calculations."""
    part = (size_mb * 1.03 + 1000) / room
    return "good" if part <= 0.9 else "tight" if part <= 1.02 else "big"


@functools.lru_cache(400)
def _facts(path, *_):
    """What the file says about itself. Size and time are part of the question, so a changed file is read again."""
    return gguf.facts(path)


class Shop:
    def __init__(self, tell=lambda message: None):
        self.tell, self.lock, self.stop = tell, threading.Lock(), threading.Event()
        self.load = {"state": "idle"}                            # the download

    # ------------------------------------------------------------ Hugging Face
    @staticmethod
    def _open(address, headers=None, timeout=25):
        try:
            answer = urllib.request.urlopen(urllib.request.Request(address, headers=headers or {}), timeout=timeout)
        except urllib.error.HTTPError as error:
            raise CommandError({401: "That repository does not exist, or it needs an account.", 403: "The maker of this model wants you to sign in and agree to something on Hugging Face first. Download it there, then link the file here.",
                                404: "That repository or file does not exist.", 429: "Hugging Face asks to slow down. Try again in a few minutes."}.get(error.code, f"Hugging Face answered with error {error.code}.")) from None
        except OSError as error:
            raise CommandError(f"Hugging Face cannot be reached. Is there a connection? ({getattr(error, 'reason', error)})") from None
        host = urllib.parse.urlsplit(answer.url)
        if host.scheme != "https" or not ("." + (host.hostname or "")).endswith((".huggingface.co", ".hf.co")):
            answer.close()
            raise CommandError("The download was sent on to an unknown place, so it was stopped.")
        return answer

    def _ask(self, path, **query):
        with self._open(f"{HUB}/api/{path}?{urllib.parse.urlencode(query, doseq=True)}") as answer:
            return json.loads(answer.read(30_000_000))

    def search(self, words="", kind="chat", order="trendingScore"):
        words = str(words).strip()[:120]
        repo = self.repo_in(words)
        if repo:
            return {"repo": repo}
        query = {"filter": "gguf", "limit": 40, "sort": order if order in ("trendingScore", "downloads", "createdAt", "likes") else "trendingScore",
                 "expand[]": ["downloads", "likes", "gated", "createdAt", "tags", "gguf", "pipeline_tag"], **KINDS.get(kind, {})}
        if words:
            query["search"] = words
        rows = []
        for r in self._ask("models", **query):
            tags, inside = r.get("tags") or [], r.get("gguf") or {}
            rows.append({"repo": r["id"], "downloads": r.get("downloads", 0), "likes": r.get("likes", 0), "gated": bool(r.get("gated")), "created": str(r.get("createdAt", ""))[:10],
                         "context": inside.get("context_length", 0), "sees": r.get("pipeline_tag") == "image-text-to-text", "licence": next((t[8:] for t in tags if t.startswith("license:")), "")})
        return {"found": rows}

    @staticmethod
    def repo_in(words):
        """owner/name, also from a pasted address. "" if this is something to search for."""
        text = re.sub(r"^(https?://)?(www\.)?(huggingface\.co|hf\.co)/", "", words.strip())
        text = "/".join(text.split("?")[0].split("/")[:2])
        return text if REPO.fullmatch(text) else ""

    def files(self, repo):
        """The models in a repository, each with its helpers, and what fits on this computer."""
        if not REPO.fullmatch(str(repo)):
            raise CommandError("Write it as owner/name.")
        tree, room, own = self._ask(f"models/{repo}/tree/main", recursive="true"), *monitor.model_room()
        whole = {}
        for f in tree:
            if f.get("type") != "file" or not f["path"].lower().endswith(".gguf") or not self._safe(f["path"]):
                continue
            name = PIECE.sub("", f["path"])
            row = whole.setdefault(name, {"name": Path(name).name, "files": [], "bytes": 0, "quant": quant(name)})
            row["files"].append(f["path"])
            row["bytes"] += f.get("size", 0)
        rows, largest = sorted(whole.values(), key=lambda r: r["bytes"]), max((r["bytes"] for r in whole.values()), default=0)
        eyes = [r for r in rows if "mmproj" in r["name"].lower()]
        helpers = [r for r in rows if r not in eyes and HELPER.search(Path(r["name"]).stem) and r["bytes"] < largest * 0.3]
        models = [r for r in rows if r not in eyes and r not in helpers]
        for r in models:
            r["fits"] = verdict(r["bytes"] / 2**20, room)
        good = [r for r in models if r["fits"] == "good" and r["quant"] not in ("F16", "BF16", "F32")]
        if good:
            good[-1]["best"] = True
        return {"repo": repo, "models": models, "eyes": eyes, "helpers": helpers, "room": room, "own": own, "free": shutil.disk_usage(config.AI_DIR).free}

    @staticmethod
    def starters(gb=0):
        """Up to three good first models for a graphics card with so many GB, or for this computer: one for everything, one for code, one that is small."""
        here, own = monitor.model_room()
        room = gb * 1024 - 900 if gb in CARDS else here
        saved, picks = json.loads(STARTERS.read_text("utf-8")), []
        for kind in ("all", "code", "small"):
            own_kind = [(m, verdict(m["bytes"] / 2**20, room)) for m in saved["models"] if m["kind"] == kind]
            fitting = [m for m, fits in own_kind if fits == "good"] or [m for m, fits in own_kind if fits == "tight"]
            if fitting:
                best = max(fitting, key=lambda m: m["bytes"])
                picks.append({**best, "fits_here": verdict(best["bytes"] / 2**20, here)})
        if not picks:                                            # very little memory: the smallest, which may still run slowly
            least = min(saved["models"], key=lambda m: m["bytes"])
            picks.append({**least, "fits_here": verdict(least["bytes"] / 2**20, here)})
        return {"picks": picks, "cards": CARDS, "gb": gb if gb in CARDS else 0, "checked": saved["checked"], "room": round(here), "own": own, "chip": next((name for name, mb in sorted(monitor.graphics(), key=lambda c: -c[1])), ""),
                "free": shutil.disk_usage(config.AI_DIR if config.AI_DIR.exists() else config.AI_DIR.anchor).free, "program": config.LLAMA_SERVER.exists()}

    @staticmethod
    def _safe(path):
        parts = str(path).split("/")
        return bool(re.fullmatch(r"[\w.+()\- /]+", str(path), re.A)) and all(p.strip(" .") == p.strip() and p not in ("", ".", "..") for p in parts)

    # ------------------------------------------------------------ downloading
    def _show(self, **data):
        self.load = {**self.load, **data}
        self.tell({"type": "shop", "load": self.load})

    def download(self, repo, files):
        """Fetches files of one repository in the background, then links the model among them."""
        if not REPO.fullmatch(str(repo)) or not files or not all(self._safe(f) and str(f).lower().endswith(".gguf") for f in files):
            raise CommandError("Choose a model of this repository first.")
        with self.lock:
            if self.load["state"] == "running":
                raise CommandError("Another download is running. Wait for it, or stop it.")
            self.stop, self.load = threading.Event(), {"state": "running", "repo": repo, "done": 0, "total": 0, "speed": 0, "file": ""}
        threading.Thread(target=self._download, args=(repo, [str(f) for f in files], self.stop), daemon=True).start()

    def cancel(self):
        self.stop.set()

    def _download(self, repo, files, stop):
        try:
            known = {f["path"]: f for f in self._ask(f"models/{repo}/tree/main", recursive="true") if f.get("type") == "file"}
            wanted = [known[f] for f in files if f in known]
            if len(wanted) < len(files):
                raise CommandError("Those files are not in that repository any more.")
            folder = config.MODELS_DIR / repo.split("/")[1].lower()
            folder.mkdir(parents=True, exist_ok=True)
            total, before = sum(f["size"] for f in wanted), 0
            here = sum(p.stat().st_size for f in wanted for p in (folder / Path(f["path"]).name, folder / (Path(f["path"]).name + ".part")) if p.exists())
            if shutil.disk_usage(folder).free < total - here + 3 * 2**30:
                raise CommandError(f"This needs {(total - here) / 2**30:.1f} GB, and 3 GB of the disk should stay free.")
            self._show(total=total)
            for f in wanted:
                self._fetch(repo, f, folder / Path(f["path"]).name, before, stop)
                before += f["size"]
            self._show(state="checking", file="")
            main = next((folder / Path(f["path"]).name for f in wanted if self.role_of(folder / Path(f["path"]).name) == "model"), None)
            self._show(state="done", key=self.link(main) if main else "", done=total)
        except InterruptedError:
            self._show(state="stopped", problem="Stopped. What was fetched is kept, so it goes on from there next time.")
        except (CommandError, OSError, ValueError) as error:
            self._show(state="failed", problem=str(error))

    def _fetch(self, repo, f, target, before, stop):
        """One file. It goes on where an earlier download stopped, and is checked against the sum that Hugging Face gives."""
        size, sum_wanted, part = f["size"], (f.get("lfs") or {}).get("oid"), target.with_name(target.name + ".part")
        if target.exists() and target.stat().st_size == size:
            return self._show(done=before + size, file=target.name)
        for turn in range(6):
            check, have = hashlib.sha256(), 0
            if part.exists():
                self._show(file=target.name, done=before)
                with open(part, "rb") as old:
                    while piece := old.read(2**22):
                        if stop.is_set():
                            raise InterruptedError
                        check.update(piece)
                        have += len(piece)
            if have > size:
                part.unlink()
                continue
            if have < size:
                try:
                    have = self._stream(f"{HUB}/{repo}/resolve/main/{urllib.parse.quote(f['path'])}", part, check, have, before, target.name, stop)
                except InterruptedError:
                    raise
                except (CommandError, OSError) as error:         # a connection that drops is normal for a file of many GB
                    if turn == 5 or isinstance(error, CommandError):
                        raise
                    if stop.wait(3 * (turn + 1)):
                        raise InterruptedError from None
                    continue
            if have == size:
                if sum_wanted and check.hexdigest() != sum_wanted:
                    part.unlink()
                    raise CommandError(f"{target.name} arrived damaged and was thrown away. Try it again.")
                part.replace(target)
                return
        raise CommandError(f"{target.name} did not arrive completely. Start it again to go on from here.")

    def _stream(self, address, part, check, have, before, name, stop):
        with self._open(address, {"Range": f"bytes={have}-"} if have else {}, timeout=40) as answer, open(part, "ab") as out:
            if have and answer.status != 206:
                raise CommandError("The server cannot go on with a half file. Delete the .part file and try again.")
            begun, start, said = time.monotonic(), have, 0
            while piece := answer.read(2**20):
                if stop.is_set():
                    raise InterruptedError
                out.write(piece)
                check.update(piece)
                have += len(piece)
                if time.monotonic() - said > 0.5:
                    said = time.monotonic()
                    self._show(file=name, done=before + have, speed=round((have - start) / max(0.5, said - begun)))
        return have

    # ------------------------------------------------------------ linking
    @staticmethod
    def role_of(path):
        """model, eyes (it makes a model see), helper (it guesses ahead for a model) or other."""
        piece = PIECE.search(Path(path).name)
        if piece and int(piece[1]) > 1:
            return "other"
        try:
            about = _facts(str(path), *Path(path).stat()[6:9:2])
        except (OSError, ValueError):
            return "other"
        if about["type"] == "mmproj" or about["kind"] == "clip":
            return "eyes"
        if about["kind"].startswith(("dflash", "eagle", "dspark")) or about["kind"].endswith("assistant"):
            return "helper"
        return "model" if about["talks"] and about["layers"] else "other"

    @classmethod
    def beside(cls, path):
        """The files that belong to a model: those in its folder."""
        found = {"eyes": [], "helper": []}
        for file in sorted(Path(path).parent.glob("*.gguf")):
            if file != Path(path) and cls.role_of(file) in found:
                found[cls.role_of(file)].append(file)
        return found

    @staticmethod
    def size_of(path):
        """MB, with all pieces of a model that comes in pieces."""
        path = Path(path)
        piece = PIECE.search(path.name)
        files = path.parent.glob(PIECE.sub("-*-of-" + piece[2], path.name)) if piece else [path]
        return sum(f.stat().st_size for f in files if f.exists()) / 2**20

    @staticmethod
    def _save(change):
        saved = config.linked()
        change(saved)
        fresh = config.LINKED_FILE.with_suffix(".new")
        fresh.write_text(json.dumps(saved, indent=2), "utf-8")
        fresh.replace(config.LINKED_FILE)

    def link(self, path):
        """Links a model file with settings that work almost everywhere. Tuning finds better ones. Answers its key."""
        path = Path(str(path).strip().strip('"'))
        if not path.is_file():
            raise CommandError("There is no such file.")
        for key, model in {**({} if config.NO_MODELS else config.MODELS), **config.PRIVATE_MODELS}.items():
            if model.path.resolve() == path.resolve():
                raise CommandError(f"That file is linked already, as {model.name}.")
        try:
            about = gguf.facts(path)
        except gguf.NotAModel as error:
            raise CommandError(str(error)) from None
        role = self.role_of(path)
        if role != "model":
            raise CommandError({"eyes": "This file only gives a model its eyes. Link the model itself: files in the same folder are found by themselves.", "helper": "This is a helper that guesses ahead for a bigger model. Link the big one: helpers in the same folder are found by themselves."}
                               .get(role, "This file is not a model to chat with. For pictures, see docs/SETUP.md."))
        room, own = monitor.model_room()
        size, eyes = self.size_of(path), self.beside(path)["eyes"]
        fits = verdict(size, room)
        context = min(about["context"] or 8192, 16384 if fits == "good" else 8192)
        table = {"name": about["name"].replace("_", " "), "path": str(path), "context": context, "flags": PLAIN if fits != "big" else PLAIN[2:],      # too big: llama-server decides how much goes to the graphics chip
                 "needs_free_mb": 2500 if own else round(max(1500, size + 600)), "temperature": round(min(1.5, max(0.1, about["temperature"] or 0.7)), 2),
                 "about": "Linked in the Models section", "chat_about": f"{quant(path.name) or 'Your model'}, {size / 1024:.1f} GB", "can_think": about["thinks"]}
        if eyes:
            table["mmproj"] = str(eyes[-1])
        if about["top_k"]:
            table["sampling"] = {"top_k": int(about["top_k"])}
        base = re.sub(r"[^a-z0-9]+", "-", table["name"].lower()).strip("-")[:40] or "model"
        key, number = base, 2
        while key in config.MODELS or key in config.PRIVATE_MODELS or key in config.PICTURE_MODELS or key in config.linked().get("models", {}):
            key, number = f"{base}-{number}", number + 1
        self._save(lambda saved: saved.setdefault("models", {}).update({key: table}))
        config.put(key, table)
        self.tell({"type": "shop", "changed": True})
        return key

    def unlink(self, key):
        if key not in config.linked().get("models", {}):
            raise CommandError("This one is in machine.toml, a file that only you change. Take it out there.")

        def change(saved):
            saved["models"].pop(key)
            saved.get("tuned", {}).pop(key, None)
            saved["roles"] = {role: k for role, k in saved.get("roles", {}).items() if k != key}
        self._save(change)
        if not config.NO_MODELS and key not in (config.PLANNER, config.CODER, config.SECOND_CODER, config.HELPER):
            config.MODELS.pop(key, None)                         # one with a role stays until the next start
        self.tell({"type": "shop", "changed": True})

    def give_role(self, role, key):
        if role not in ROLES or key not in {**config.MODELS, **config.linked().get("models", {})}:
            raise CommandError("That does not go together.")
        self._save(lambda saved: saved.setdefault("roles", {}).update({role: key}))
        self.tell({"type": "shop", "changed": True})

    def rename(self, key, name):
        name = " ".join(str(name).split())[:60]
        if not name or key not in config.linked().get("models", {}):
            raise CommandError("Give it a name. The names of models in machine.toml are changed there.")
        self._save(lambda saved: saved["models"][key].update(name=name))
        config.put(key, {**config.linked()["models"][key], **config.linked().get("tuned", {}).get(key, {})})
        self.tell({"type": "shop", "changed": True})

    def keep(self, key, better):
        """Uses the settings that tuning found, or with None the ones from before."""
        model = config.MODELS.get(key) or config.PRIVATE_MODELS[key]

        def change(saved):
            tuned = saved.setdefault("tuned", {})
            now = {"flags": list(model.flags), "context": model.context, "program": str(model.program) if model.program else None}
            old = {"program": now["program"], **(tuned.get(key, {}).get("before") or now)}
            if better:
                tuned[key] = {**better, "before": old}
            else:
                tuned.pop(key, None)
        old = config.linked().get("tuned", {}).get(key, {}).get("before")
        self._save(change)
        if better or old:
            config.change(key, **(better or old))
        self.tell({"type": "shop", "changed": True})

    # ------------------------------------------------------------ what the window shows
    def view(self, results):
        saved, (room, own) = config.linked(), monitor.model_room()
        roles = {**{role: getattr(config, name) for role, name in ROLES.items()}, **saved.get("roles", {})} if not config.NO_MODELS else dict(saved.get("roles", {}))
        rows = []
        for private, models in ((False, {} if config.NO_MODELS else config.MODELS), (True, config.PRIVATE_MODELS)):
            for key, m in models.items():
                ready = m.path.exists()
                rows.append({"key": key, "name": m.name, "file": str(m.path), "mb": round(self.size_of(m.path)) if ready else 0, "context": m.context, "sees": m.mmproj is not None, "thinks": m.can_think, "ready": ready,
                             "private": private, "mine": key in saved.get("models", {}), "tuned": key in saved.get("tuned", {}), "flags": list(m.flags), "program": str(m.program or config.LLAMA_SERVER), "roles": [r for r, k in roles.items() if k == key], "results": results.get(key)})
        waiting = [{"key": k, "name": t["name"], "file": t["path"], "mb": round(self.size_of(t["path"])), "context": t["context"], "sees": "mmproj" in t, "thinks": t["can_think"], "ready": True, "private": False, "mine": True,
                    "tuned": False, "flags": t["flags"], "program": str(config.LLAMA_SERVER), "roles": [], "results": results.get(k)} for k, t in saved.get("models", {}).items() if config.NO_MODELS]
        running = {role: getattr(config, name) for role, name in ROLES.items()}
        return {"models": rows + waiting, "loose": self.loose(rows + waiting), "load": self.load, "room": round(room), "own": own, "chips": [name for name, _ in monitor.graphics()], "program": config.LLAMA_SERVER.exists(),
                "folder": str(config.MODELS_DIR), "restart": bool(waiting) or any(running.get(role) != key for role, key in saved.get("roles", {}).items())}

    def loose(self, rows):
        """Models in the models folder that are not linked, also not for private mode."""
        used, found = {Path(r["file"]).resolve() for r in rows}, []
        for files in config.PICTURE_MODELS.values():
            used |= {Path(f).resolve() for _, f in files.files}
        for file in sorted(config.MODELS_DIR.glob("*/*.gguf"))[:200]:
            if file.resolve() not in used and self.role_of(file) == "model":
                found.append({"path": str(file), "name": file.name, "mb": round(self.size_of(file))})
        return found
