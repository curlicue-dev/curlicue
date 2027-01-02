"""The Models section: finds models on Hugging Face, downloads them, and links them. No model is named here: the lists come live from there.

It goes online only when the user searches, opens a repository or downloads. What it links is saved in linked.json (see config.py).
"""
import contextlib
import functools
import hashlib
import json
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import tempfile
import traceback
import urllib.request
import zipfile
from pathlib import Path

import config
from harness.helpers import watch
from harness import gguf, monitor, neighbours, strata, trust
from harness import files
from harness.files import CommandError, inside, real, keep as keep_file, read as read_file

HUB = "https://huggingface.co"
KINDS = {"chat": {}, "code": {"search": "coder"}, "sees": {"pipeline_tag": "image-text-to-text"}}
TALKS = (None, "text-generation", "image-text-to-text", "any-to-any", "audio-text-to-text", "video-text-to-text", "visual-question-answering", "image-to-text")
DRAWS = {"pictures": ("text-to-image", "image-to-image"), "videos": ("text-to-video", "image-to-video")}
BESIDES = re.compile(r"mmproj|(?:^|[-_.])(?:vae|ae|te|clip|text|umt5|t5|encoder|projector|connectors?|lora|upscaler)(?=[-_.]|$)|encoder", re.I)      # what lies beside a picture model and does not draw
ADULT = re.compile(r"nsfw|porn|hentai|xxx|sexy|nude|uncensored|ablit|heretic|erotic|10eros|biglove", re.I)
WRITES = re.compile(r"text.?encoder|[-_.]te[-_.]", re.I)      # a repository with only the part that reads the words
REPO = re.compile(r"[A-Za-z0-9][\w.-]{0,95}/[A-Za-z0-9][\w.-]{0,95}")
QUANT = re.compile(r"(?:^|[-_.])((?:IQ|TQ|Q)\d(?:_[A-Z0-9]+)*|BF16|F16|F32|INT\d)(?=[-_.]|$)", re.I)
PIECE = re.compile(r"-(\d{5})-of-(\d{5})(?=\.gguf$)", re.I)
OWN_FILE = re.compile(r"(mtp|dspark|dflash\d?|eagle\d?|draft)[-_.]", re.I)      # a predictor in a file of its own begins with the word. One that ends with it is a model with a predictor inside
HELPER = re.compile(r"(?:^|[-_.])(mtp|dspark|draft|dflash\d?|eagle\d?|assistant|speculator)(?=[-_.]|$)", re.I)
ROLES = {"planner": "PLANNER", "coder": "CODER", "second_coder": "SECOND_CODER", "helper": "HELPER"}
PLAIN = ["-ngl", "all", "-np", "1", "--cache-ram", "0"]


STARTERS = config.PROJECT_DIR / "profiles" / "starters.json"      # for somebody who has no model yet. The only file of the app that names any; tools/starters.py keeps it true
CARDS = (4, 6, 8, 12, 16, 24, 32)        # GB
DENSE = 9000                             # MB: a model that uses all of itself for each word is slow beyond this size in the computer's own memory
SPARE = 5 * 10**9                        # bytes of the disk that stay free after a download


def quant(name):
    found = QUANT.findall(Path(name).stem)
    return found[-1].upper() if found else ""


def verdict(size_mb, room):
    """Does a model of this size fit? About 1 GB goes to the conversation and the calculations."""
    part = (size_mb * 1.03 + 1000) / room
    return "good" if part <= 0.9 else "tight" if part <= 1.02 else "big"


@functools.lru_cache(400)
def _parameters(path, *_):
    return gguf.parameters(path)


@functools.lru_cache(400)
def _facts(path, *_):
    """What the file says about itself. Size and time are part of the question, so a changed file is read again."""
    return gguf.facts(path)


@functools.lru_cache(400)
def _tables(path, *_):
    return gguf.table_bytes(path)


def _stamp(path):
    return path.stat().st_size, path.stat().st_mtime


# 35B-A3B in a name says: 35 billion numbers, of which 3 billion work on each word
FEW_AT_ONCE = re.compile(r"(?<![a-z0-9])(\d+x\d+b|a\d+(\.\d+)?b|moe)(?![a-z0-9])", re.I)


TABLE = re.compile(r"(?:^|/)(?:e|n-?)gram/", re.I)                # a folder with the lookup table of a model, the same for all its sizes


def on_disk(files):
    """{path in the repository: name on this computer}. A lookup table from a folder of its own takes the place of the piece that the model lacks, which is how llama.cpp finds it."""
    piece = next((PIECE.search(f) for f in files if PIECE.search(f)), None)
    first = next((Path(f).name for f in files if PIECE.search(f)), "")
    return {f: PIECE.sub(f"-{piece[2]}-of-{piece[2]}", first) if piece and TABLE.search(f) and not PIECE.search(f) else Path(f).name for f in files}


def name_of(file, repo):
    return f"{repo.split('/')[-1]} {file}".replace("_", "-")


def shares_well(mb, experts, own, card=0, ram=0):
    """Too big for the graphics card, and still good to use? Only if few of its parts work on each word, and if card and memory hold it together.
    MEASURED: such models lose about half their speed on half the card, and any other falls to a fifth or less."""
    return bool(experts and own and mb <= (card or monitor.own_card()) + (ram or monitor.reading()["ram_total"]) * 0.5)


class Lost(CommandError):
    """No connection: worth another try later."""


class Shop:
    def __init__(self, tell=lambda message: None):
        self.tell, self.lock, self.stop, self.closing = tell, threading.Lock(), threading.Event(), threading.Event()
        self.load = {"state": "idle"}                            # the download
        self.now, self.working = {}, False                       # what is being fetched, and whether it is really still at it
        self.waiting, self.unfinished = [], self._remembered()   # those after it, and those that were broken off
        self.ready = lambda key: None                            # called when a model has everything that it was waiting for, to set it up

    # ------------------------------------------------------------ Hugging Face
    @staticmethod
    def _open(address, headers=None, timeout=25):
        for pause in (1, 3, None):                               # 502 and the like are hiccups at Hugging Face, and mostly over in a moment
            try:
                answer = urllib.request.urlopen(urllib.request.Request(address, headers=headers or {}), timeout=timeout)
                break
            except urllib.error.HTTPError as error:
                if error.code >= 500 and pause:
                    time.sleep(pause)
                    continue
                if error.code >= 500 or error.code == 429:
                    raise Lost("Hugging Face asks to slow down." if error.code == 429 else f"Hugging Face has a problem of its own right now (error {error.code}). It is not your computer.") from None
                raise CommandError({401: "That repository does not exist, or it needs an account.", 403: "The maker of this model wants you to sign in and agree to something on Hugging Face first. Download it there, then link the file here.",
                                    404: "That repository or file does not exist."}.get(error.code, f"Hugging Face answered with error {error.code}.")) from None
            except OSError as error:
                raise Lost(f"Hugging Face cannot be reached. {trust.plain(error)}") from None
        host = urllib.parse.urlsplit(answer.url)
        if host.scheme != "https" or not ("." + (host.hostname or "")).endswith((".huggingface.co", ".hf.co")):
            answer.close()
            raise CommandError("The download was sent on to an unknown place, so it was stopped.")
        return answer

    def _ask(self, path, **query):
        with self._open(f"{HUB}/api/{path}?{urllib.parse.urlencode(query, doseq=True)}") as answer:
            try:
                return trust.told(answer, (dict, list))
            except OSError as error:
                raise Lost(f"Hugging Face cannot be reached. {trust.plain(error)}") from None

    def search(self, words="", kind="chat", order="trendingScore"):
        words = str(words).strip()[:120]
        repo = self.repo_in(words)
        if repo:
            return {"repo": repo}
        if kind in DRAWS:
            return {"found": self._painters_online(words, kind, order)}
        query = {"filter": "gguf", "limit": 60, "sort": order if order in ("trendingScore", "downloads", "createdAt", "likes") else "trendingScore",
                 "expand[]": ["downloads", "likes", "gated", "createdAt", "tags", "gguf", "pipeline_tag"], **KINDS.get(kind, {})}
        if words:
            query["search"] = words
        rows = []
        for r in self._ask("models", **query):
            if r.get("pipeline_tag") not in TALKS:               # most models to chat with see pictures too, and are filed under that
                continue
            tags, inside = r.get("tags") or [], r.get("gguf") or {}
            rows.append({"repo": r["id"], "downloads": r.get("downloads", 0), "likes": r.get("likes", 0), "gated": bool(r.get("gated")), "created": str(r.get("createdAt", ""))[:10],
                         "context": inside.get("context_length", 0), "sees": r.get("pipeline_tag") == "image-text-to-text", "licence": next((t[8:] for t in tags if t.startswith("license:")), "")})
        return {"found": rows}

    def _painters_online(self, words, kind, order):
        """Picture or video models. Those that Curlicue can put together by itself come first."""
        found = {}
        for tag in (*DRAWS[kind], *([None] if words else [])):   # None: some makers do not say what theirs is for. Then only a kind that we know is shown
            query = {"filter": "gguf", **({"pipeline_tag": tag} if tag else {}), "limit": 40, "sort": order if order in ("trendingScore", "downloads", "createdAt", "likes") else "trendingScore", "expand[]": ["downloads", "likes", "gated", "createdAt", "tags", "trendingScore"]}
            for r in self._ask("models", **query, **({"search": words} if words else {})):
                tags = r.get("tags") or []
                if not words and ("not-for-all-audiences" in tags or ADULT.search(r["id"])):
                    continue                                     # only who looks for those finds them
                if WRITES.search(r["id"]):
                    continue
                family = self.family(r["id"], tags)
                if not tag and (r["id"] in found or r.get("pipeline_tag") or not family or (family.get("makes") == "video") != (kind == "videos")):
                    continue
                found[r["id"]] = {"repo": r["id"], "downloads": r.get("downloads", 0), "likes": r.get("likes", 0), "trendingScore": r.get("trendingScore") or 0, "gated": bool(r.get("gated")), "created": str(r.get("createdAt", ""))[:10], "createdAt": str(r.get("createdAt", "")),
                                  "context": 0, "sees": False, "licence": next((t[8:] for t in tags if t.startswith("license:")), ""), "about": family["about"] if family else "", "works": bool(family) and (family.get("makes") == "video") == (kind == "videos")}
        rows = sorted(found.values(), key=lambda r: r[order if order in ("downloads", "likes", "createdAt") else "trendingScore"], reverse=True)
        return sorted(rows, key=lambda r: not r["works"])[:60]

    @staticmethod
    def _paints(kind):
        """By the name of its kind that a model file gives itself. Such files draw, and cannot talk."""
        return bool(re.fullmatch(json.loads(STARTERS.read_text("utf-8")).get("paints") or r"(?!)", str(kind), re.I))

    @classmethod
    def draws(cls, repo, about):
        """Is this one for pictures or videos? By what its maker says, or by what the file says."""
        if not isinstance(about, dict) or about.get("pipeline_tag") and about["pipeline_tag"] in TALKS:
            return False
        return about.get("pipeline_tag") in sum(DRAWS.values(), ()) or cls._paints((about.get("gguf") or {}).get("architecture", "")) or bool(cls.family(repo, about.get("tags") or []))

    @staticmethod
    def family(repo, tags=()):
        """How the picture models of a repository are put together: which other files they need, and their settings. None if nobody told Curlicue."""
        names = [repo, *(t.split(":", 1)[1] for t in tags if t.startswith("base_model:"))]
        for f in json.loads(STARTERS.read_text("utf-8"))["families"]:
            if any(re.search(f["match"], n, re.I) for n in names):      # the first that fits decides, also that it is a kind that does not work
                return None if "no" in f and any(re.search(f["no"], n, re.I) for n in names) else f
        return None

    def painter_files(self, repo):
        """The sizes of a picture or video model in a repository, and what else has to come along."""
        if not REPO.fullmatch(str(repo)):
            raise CommandError("Write it as owner/name.")
        about, tree, room = self._ask(f"models/{repo}", **{"expand[]": ["tags", "gated"]}), self._ask(f"models/{repo}/tree/main", recursive="true"), monitor.model_room()[0]
        beside = re.compile(json.loads(STARTERS.read_text("utf-8")).get("beside") or r"(?!)", re.I)      # models that only read the words
        family, rows, by = self.family(repo, about.get("tags") or []), [], {}
        for f in tree:                                           # a file's own name says it best: some repositories hold several kinds
            by[f.get("path", "")] = self.family(Path(f.get("path", "")).stem) or (family if family and not ("no" in family and re.search(family["no"], Path(f.get("path", "")).stem, re.I)) else None)
        family = family or next((f for path, f in by.items() if f and path.lower().endswith(".gguf")), None)
        if not family:
            return {"repo": repo, "models": [], "why": "Curlicue does not know yet which other files this one needs to draw. It can be linked by hand, see the guide."}
        for f in tree:
            name = Path(f.get("path", "")).name
            mine = by[f.get("path", "")]
            if mine and f.get("type") == "file" and name.lower().endswith(".gguf") and self._safe(f["path"]) and not PIECE.search(name) and not BESIDES.search(Path(name).stem) and not beside.search(name) and f.get("size", 0) > 300 * 2**20:
                rows.append({"name": name, "files": [f["path"]], "bytes": f["size"], "quant": quant(name), "fits": verdict(max(f["size"], *(p["bytes"] for p in mine["parts"])) / 2**20, room), "id": f"{mine['id']}|{repo}|{f['path']}", "about": mine["about"], "more": self._missing(mine)})
        rows.sort(key=lambda r: r["bytes"])
        good = [r for r in rows if r["fits"] == "good" and r["quant"] not in ("F16", "BF16", "F32")]
        if good:
            good[-1]["best"] = True
        return {"repo": repo, "models": rows, "why": "" if rows else "There is no file in this repository that Curlicue can use.", "about": family["about"], "gated": bool(about.get("gated")), "video": family.get("makes") == "video",
                "free": shutil.disk_usage(config.AI_DIR).free}

    def _missing(self, family):
        return sum(p["bytes"] for p in family["parts"] if not self._part(p).exists()) + (0 if config.SD_CLI.exists() else json.loads(STARTERS.read_text("utf-8"))["painter"]["bytes"])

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
        about = self._ask(f"models/{repo}", **{"expand[]": ["tags", "pipeline_tag", "gguf"]})
        if self.draws(repo, about):
            return {"repo": repo, "draws": True}                 # it needs other files too, and is linked in another way: see painter_files
        tree, room, own = self._ask(f"models/{repo}/tree/main", recursive="true"), *monitor.model_room()
        whole, tables, last = {}, [], {}                         # last: how big the last piece of each model is
        for f in tree:
            if f.get("type") != "file" or not f["path"].lower().endswith(".gguf") or not self._safe(f["path"]):
                continue
            if TABLE.search(f["path"]) and not PIECE.search(f["path"]):
                tables.append((f.get("size", 0), f["path"]))
                continue
            name, piece = PIECE.sub("", f["path"]), PIECE.search(f["path"])
            if piece and piece[1] == piece[2] != "00001":
                last[name] = f.get("size", 0)
            row = whole.setdefault(name, {"name": Path(name).name, "files": [], "bytes": 0, "quant": quant(name)})
            row["files"].append(f["path"])
            row["bytes"] += f.get("size", 0)
        sizes = list(last.values())
        for name, row in whole.items():
            lacks = PIECE.search(row["files"][0])
            if tables and lacks and name not in last and len(row["files"]) == int(lacks[2]) - 1:
                row["table"], path = min(tables)
                row["files"].append(path)
                row["bytes"] += row["table"]
            elif sizes.count(last.get(name)) > 2:                # the same last piece in three sizes or more: that is no part of the model that gets smaller, but its table
                row["table"] = last[name]
        rows, largest = sorted(whole.values(), key=lambda r: r["bytes"]), max((r["bytes"] for r in whole.values()), default=0)
        eyes = [r for r in rows if "mmproj" in r["name"].lower()]
        helpers = [r for r in rows if r not in eyes and HELPER.search(Path(r["name"]).stem) and r["bytes"] < largest * 0.3]
        models = [r for r in rows if r not in eyes and r not in helpers]
        for r in models:
            card = (r["bytes"] - r.get("table", 0)) / 2**20          # the table is read from the disk
            r["fits"] = verdict(card, room)
            r["shared"] = r["fits"] == "big" and shares_well(card, FEW_AT_ONCE.search(name_of(r["name"], repo)), own)
        good = [r for r in models if r["fits"] == "good" and r["quant"] not in ("F16", "BF16", "F32")]
        both = [r for r in good if helpers and verdict((r["bytes"] - r.get("table", 0) + helpers[0]["bytes"]) / 2**20, room) == "good"]
        good = both or good                                      # MEASURED: a smaller file with its predictor beats a bigger one without
        if good:
            good[-1]["best"] = True
        return {"repo": repo, "models": models, "eyes": eyes, "helpers": helpers, "room": room, "own": own, "free": shutil.disk_usage(config.AI_DIR).free}

    @staticmethod
    def needs(model):
        """MB that a suggested model takes in the memory for graphics. Some leave a part of their file elsewhere, or only read it from the disk: then the list says what was measured."""
        return model.get("card") or model["bytes"] / 2**20

    @staticmethod
    def starters(gb=0, roomy=False):
        """Good first models for a graphics card with so many GB, or for this computer: one for everything, one for code, one that is small, and one that is bigger than the card if the computer can hold it.
        The list has the best first, as they did in our tests. A chip that shares the computer's memory is slower at reading it: there, models that use only a part of themselves for each word go first.
        roomy: what it would be with enough free space on the disk.
        also: other jobs that a model is good for. The quick one is not simply the smallest: one that answers better goes first where there is room, if the card itself is large enough for it."""
        here, own = monitor.model_room()
        free = shutil.disk_usage(config.AI_DIR if config.AI_DIR.exists() else config.AI_DIR.anchor).free
        space = float("inf") if roomy else free
        room = monitor.card_room(gb * 1024) if gb in CARDS else here
        saved, picks = json.loads(STARTERS.read_text("utf-8")), []
        card, ram = (gb * 1024, 16384) if gb in CARDS else (monitor.own_card() if own else 0, 0)
        for kind in ("all", "code", "small"):
            own_kind = [(m, verdict(Shop.needs(m), room)) for m in saved["models"] if (m["kind"] == kind or kind in m.get("also", ())) and (gb in CARDS or m["bytes"] + SPARE < space or Shop._there(m))]
            own_kind = [(m, "good" if kind == "small" and fits == "tight" and card and m.get("experts") else fits) for m, fits in own_kind      # MEASURED: on 12 GB it lost a third of its speed, and stayed quick
                        if (m["kind"] == kind or fits == "good" or kind == "small") and not any(m["files"][0] == p["files"][0] for p in picks)]
            if not own and gb not in CARDS:                      # a big one that uses all of itself for each word would crawl there
                own_kind = [(m, fits) for m, fits in own_kind if m.get("experts") or Shop.needs(m) <= DENSE] or own_kind
            fitting = [m for m, fits in own_kind if fits == "good"] or [m for m, fits in own_kind if fits == "tight"]
            # MEASURED: a good coder with half of itself outside the card writes 36 to 73 words a second, and solves twice as much as the small ones that fit
            parted = [m for m, _ in own_kind if kind == "code" and card and Shop.needs(m) <= card * 2.1 and shares_well(Shop.needs(m), m.get("experts"), True, card, ram)]
            if parted and not any(m.get("experts") for m in fitting):
                picks.append({**min(parted, key=Shop.needs), "kind": kind, "shared": True, "quicker": False})
            elif fitting:
                best = fitting[0] if own or gb in CARDS else next((m for m in fitting if m.get("experts")), fitting[0])
                extra = best.get("helper")                       # its predictor comes along if there is room for both
                if extra and verdict(Shop.needs(best) + extra["bytes"] / 2**20, room) == "good":
                    best = {**best, "files": [*best["files"], extra["file"]], "bytes": best["bytes"] + extra["bytes"], "card": Shop.needs(best) + extra["bytes"] / 2**20}
                picks.append({**best, "kind": kind, "quicker": bool(extra and extra["file"] in best["files"] or best.get("predicts"))})
        if picks and not gb in CARDS:
            big = next((m for m in saved["models"] if m["kind"] == "big" and verdict(Shop.needs(m), room) == "big" and shares_well(Shop.needs(m), True, own) and m["bytes"] + SPARE < space), None)
            picks += [{**big, "shared": True}] if big else []
        if not picks:                                            # very little memory: the smallest, which may still run slowly
            least = min(saved["models"], key=lambda m: m["bytes"])
            picks.append(least)
        seen = lambda m: {**m, "mb": round(Shop.needs(m)), "have": Shop._there(m), "fits_here": verdict(Shop.needs(m), here)}
        chosen = {m["files"][0] for m in picks}
        return {"picks": [seen(m) for m in picks], "rest": [seen(m) for m in saved["models"] if m["files"][0] not in chosen], "cards": CARDS, "gb": gb if gb in CARDS else 0, "checked": saved["checked"], "room": round(here), "own": own, "chip": next((name for name, mb in sorted(monitor.graphics(), key=lambda c: -c[1])), ""),
                "free": free, "program": config.LLAMA_SERVER.exists()}

    @staticmethod
    def _there(model):
        return (Shop._folder(model["repo"]) / Path(model["files"][0]).name).exists()

    @staticmethod
    def _folder(repo):
        """Where the files of this repository go: to the folder for new models, or to an older one if some of them are there already."""
        name, folders = repo.split("/")[1].lower(), config.model_folders()
        return next((f / name for f in folders if (f / name).is_dir()), folders[0] / name)

    @classmethod
    def _place(cls, repo, beside=""):
        """The same, but what a model needs that is somewhere else goes beside that model."""
        table = config.linked().get("models", {}).get(beside or "")
        home = Path(table["path"]).parent if table else None
        return home if home and home.is_dir() else cls._folder(repo)

    @classmethod
    def _part(cls, part):
        """Where a file of a picture model goes. Two models that need the same file share it."""
        return Path(part["here"]) if "here" in part else cls._folder(part["repo"]) / Path(part["file"]).name

    @classmethod
    def pictures(cls):
        """Picture models that fit this computer: the best size of each. All parts are in one press, also the program that draws."""
        room, own = monitor.model_room()
        saved, picks = json.loads(STARTERS.read_text("utf-8")), []
        for name in dict.fromkeys(m["name"] for m in saved["pictures"]):
            sizes = [(m, verdict(max(p["bytes"] for p in m["parts"]) / 2**20, room)) for m in saved["pictures"] if m["name"] == name]      # the parts take turns in memory
            have = next((s for s in sizes if s[0]["id"] in config.PICTURE_MODELS and config.PICTURE_MODELS[s[0]["id"]].ready()), None)
            fitting = [s for s in sizes if s[1] == "good"] or [s for s in sizes if s[1] == "tight"] or sizes[:1]
            m, fits = have or fitting[-1]
            missing = sum(p["bytes"] for p in m["parts"] if not cls._part(p).exists()) + (0 if config.SD_CLI.exists() else saved["painter"]["bytes"])
            picks.append({k: m[k] for k in ("id", "name", "kind", "maker", "about", "edit")} | {"repo": m["parts"][0]["repo"], "bytes": missing, "whole": sum(p["bytes"] for p in m["parts"]), "fits": fits, "have": bool(have)})
        return {"picks": picks, "free": shutil.disk_usage(config.AI_DIR if config.AI_DIR.exists() else config.AI_DIR.anchor).free}

    @staticmethod
    def _picture(which):
        """From the list of good ones by its name there, or family|owner/name|file for one that was found by searching."""
        family, _, rest = str(which).partition("|")
        repo, _, file = rest.partition("|")
        if file and not repo:                                    # family||folder/file: it is on this computer, and only lacks its other parts
            f = next((f for f in json.loads(STARTERS.read_text("utf-8"))["families"] if f["id"] == family), None)
            here = next((d / file for d in config.model_folders() if Shop._safe(file) and (d / file).is_file()), None)
            if not f or not here:
                raise CommandError("That file is not there any more.")
            return {**f, "id": which, "name": re.sub(r"[-_]+", " ", here.stem), "parts": [{"flag": "--diffusion-model", "here": str(here), "bytes": here.stat().st_size}, *f["parts"]]}
        if file:
            f = next((f for f in json.loads(STARTERS.read_text("utf-8"))["families"] if f["id"] == family), None)
            if not f or not REPO.fullmatch(repo) or not Shop._safe(file) or not file.lower().endswith(".gguf"):
                raise CommandError("That picture model cannot be used.")
            return {**f, "id": which, "name": re.sub(r"[-_]+", " ", Path(file).stem), "parts": [{"flag": "--diffusion-model", "repo": repo, "file": file, "bytes": 0}, *f["parts"]]}
        found = next((m for m in json.loads(STARTERS.read_text("utf-8"))["pictures"] if m["id"] == which), None)
        if not found:
            raise CommandError("That picture model is not in the list any more.")
        return found

    def download_picture(self, which):
        """Fetches all parts of a picture model and what draws with it, and links it."""
        m = self._picture(which)
        known = {f.resolve() for p in config.PICTURE_MODELS.values() for _, f in p.files}
        if "|" in str(which) and self._part(m["parts"][0]).exists() and self._part(m["parts"][0]).resolve() in known:
            raise CommandError("You have this one already.")
        first = next(p for p in m["parts"] if "repo" in p)
        self._add({"repo": first["repo"], "files": [first["file"]], "setup": "", "picture": which, "title": m["name"]})

    @staticmethod
    def _safe(path):
        parts = str(path).split("/")
        return bool(re.fullmatch(r"[\w.+()\- /]+", str(path), re.A)) and all(p.strip(" .") == p.strip() and p not in ("", ".", "..") for p in parts)

    # ------------------------------------------------------------ downloading
    def _show(self, **data):
        self.load = {**self.load, **data}
        self.tell({"type": "shop", "load": self.load})

    @property
    def _list(self):
        return config.LINKED_FILE.with_name("downloads.json")

    @staticmethod
    def _id(item):
        return f"{item['repo']}|{item['files'][0]}"

    def _remembered(self):
        """Downloads that were not done when the app was closed. They go on by themselves at the next start, see resume."""
        try:
            return [i for i in read_file(self._list) if REPO.fullmatch(str(i["repo"])) and i["files"] and all(self._safe(f) for f in i["files"])]
        except (OSError, ValueError, KeyError, TypeError):
            return []

    def _remember(self, *now):
        rows = [{k: v for k, v in i.items() if k not in ("problem", "lost")} for i in (*now, *self.waiting, *self.unfinished)]
        try:
            if rows or self._list.exists():
                files.keep(self._list, json.dumps(rows, indent=1))
        except OSError:                                          # then it is only not remembered
            pass

    def download(self, repo, files, setup="", beside=""):
        """Fetches files of one repository in the background, then links the model among them. While another one runs it waits for its turn.
        setup: the key of a model that is set up when they are here. beside: the key of one that only gets them into its folder."""
        if not REPO.fullmatch(str(repo)) or not files or not all(self._safe(f) and str(f).lower().endswith(".gguf") for f in files):
            raise CommandError("Choose a model of this repository first.")
        self._add({"repo": str(repo), "files": [str(f) for f in files], "setup": str(setup or ""), "beside": str(beside or "")})

    def _add(self, item):
        with self.lock:
            busy = self.working                                  # not the state: that says "stopped" a moment before it is over, and a fast press began a second one beside it
            if busy and self._id(item) == self._id(self.now) or self._id(item) in map(self._id, self.waiting):
                raise CommandError("That one is on its way already.")
            gone = [i for i in self.unfinished if self._id(i) == self._id(item)]
            self.unfinished = [i for i in self.unfinished if i not in gone]
            self._sweep(gone, item, *([self.now] if busy else []))
            if busy:
                self.waiting.append(item)
                self._remember(self.now)
            else:
                self._begin(item)
        self.tell({"type": "shop", "changed": True})

    def _begin(self, item):
        """Call this with the lock held."""
        self.now, self.working = item, True
        self.stop, self.load = threading.Event(), {"state": "running", "id": self._id(item), "repo": item["repo"], "title": item.get("title", ""), "done": 0, "total": 0, "speed": 0, "file": ""}
        self._remember(item)
        threading.Thread(target=self._download, args=(item, self.stop), daemon=True).start()

    def cancel(self):
        self.now["halted"] = True                                # the user said so: it does not start again by itself
        self.stop.set()

    def resume(self, lost=False):
        """Goes on with what was under way when the app was closed, or with lost: only what broke off without a connection. Never with what the user stopped."""
        for item in [i for i in self.unfinished if not i.get("halted") and (i.get("lost") or not lost)]:
            try:
                self.carry_on(self._id(item))
            except (CommandError, OSError):
                pass                                             # it stays in the list, with its button

    def watch(self, seconds=90):
        """Called once, when the app starts."""
        def run():
            try:
                self.find_again()
            except (CommandError, OSError, ValueError):
                pass
            self.resume()
            while not self.closing.wait(seconds):
                self.resume(lost=True)
        threading.Thread(target=run, daemon=True).start()

    def carry_on(self, which):
        """Goes on with a download that was broken off, from where it was."""
        item = next((i for i in self.unfinished if self._id(i) == which), None)
        if not item:
            raise CommandError("That download is not in the list any more.")
        if item.get("picture"):
            return self.download_picture(item["picture"])
        self.download(item["repo"], item["files"], item.get("setup", ""), item.get("beside", ""))

    def drop(self, which):
        """Forgets a download that waits or was broken off, with the half files."""
        with self.lock:
            gone = [i for i in (*self.waiting, *self.unfinished) if self._id(i) == which]
            self.waiting, self.unfinished = [i for i in self.waiting if i not in gone], [i for i in self.unfinished if i not in gone]
            now = [self.now] if self.working else []
            self._remember(*now)
            self._sweep(gone, *now)
        self.tell({"type": "shop", "changed": True})

    def _sweep(self, gone, *more):
        """The half files of these go, but for what another download still needs. FOUND: the same model asked for again without its eyes left half a file behind for ever."""
        needed = {t for i in (*more, *self.waiting, *self.unfinished) for t in self._targets(i)}
        for target in {t for i in gone for t in self._targets(i)} - needed:
            try:
                target.with_name(target.name + ".part").unlink(missing_ok=True)
            except OSError:                                      # a virus scanner looks into it
                pass

    @classmethod
    def _targets(cls, item):
        if item.get("picture"):
            try:
                return [cls._part(p) for p in cls._picture(item["picture"])["parts"]]
            except CommandError:
                return []
        return [cls._place(item["repo"], item.get("beside") or item.get("setup")) / name for name in on_disk(item["files"]).values()]

    @classmethod
    def _have(cls, item):
        return sum(p.stat().st_size for t in cls._targets(item) for p in (t, t.with_name(t.name + ".part")) if p.exists())

    def _download(self, item, stop):
        problem = self._get_picture(item["picture"], stop) if item.get("picture") else self._get(item["repo"], item["files"], stop, item.get("setup", ""), item.get("beside", ""))
        with self.lock:
            if problem:
                self.unfinished.append({**item, "problem": problem, "lost": self.load.get("lost", False)})
            if self.waiting:
                self._begin(self.waiting.pop(0))
            else:
                self.working = False
                self._remember()
        self.tell({"type": "shop", "changed": True})
        if not problem and item.get("setup"):
            self.ready(item["setup"])

    def _get_picture(self, which, stop):
        """All parts of a picture model, from several places. Answers what went wrong, or ""."""
        def work():
            m, wanted = self._picture(which), []
            painter = json.loads(STARTERS.read_text("utf-8"))["painter"]
            for part in m["parts"]:
                if "here" in part:
                    continue
                known = next((f for f in self._ask(f"models/{part['repo']}/tree/main", recursive="true") if f.get("path") == part["file"]), None)
                if not known:
                    raise CommandError(f"{Path(part['file']).name} is not at its place on Hugging Face any more. A newer version of Curlicue may know where it is.")
                wanted.append((part, known))
            program = 0 if config.SD_CLI.exists() else painter["bytes"]
            total = program + sum(f["size"] for _, f in wanted)
            here = self._have({"picture": which}) - sum(p["bytes"] for p in m["parts"] if "here" in p)
            if shutil.disk_usage(self._reach()).free < total - here + 3 * 2**30:
                raise CommandError(f"This needs {(total - here) / 2**30:.1f} GB, and 3 GB of the disk should stay free.")
            self._show(total=total)
            if program:
                self._get_program(painter, stop)
            before = program
            for part, f in wanted:
                self._part(part).parent.mkdir(parents=True, exist_ok=True)
                self._fetch(part["repo"], f, self._part(part), before, stop)
                before += f["size"]
            self._show(state="checking", file="")
            self.link_picture(which)
            self._show(state="done", key="", picture=which, done=total)
        return self._attempt(work)

    def link_picture(self, which):
        m, (_, own) = self._picture(which), monitor.model_room()
        largest = max(self._part(p).stat().st_size for p in m["parts"]) / 2**20
        table = {"name": m["name"], "about": m["about"], "steps": m["steps"], "flags": m["flags"], "edit": m["edit"], "needs_free_mb": 2500 if own else round(largest + 700), "files": [[p["flag"], str(self._part(p))] for p in m["parts"]]}
        table |= {k: m[k] for k in ("makes", "fps", "frame_step", "begins") if k in m}
        key = re.sub(r"[^a-z0-9]+", "-", self._part(m["parts"][0]).stem.lower()).strip("-") if "|" in str(which) else which
        self._save(lambda saved: saved.setdefault("pictures", {}).update({key: table}))
        config.put_picture(key, table)
        self.tell({"type": "shop", "changed": True})

    @staticmethod
    def _open_program(address):
        answer = urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "curlicue"}), timeout=40)
        host = urllib.parse.urlsplit(answer.url)
        if host.scheme != "https" or not ("." + (host.hostname or "")).endswith((".github.com", ".githubusercontent.com")):
            answer.close()
            raise CommandError("The download was sent on to an unknown place, so it was stopped.")
        return answer

    def _get_program(self, painter, stop):
        """The program that draws. One version that was tried out, and only if its sum is right."""
        self._show(file=painter["name"])
        data = bytearray()
        with self._open_program(painter["address"]) as answer:
            while piece := answer.read(2**18):
                if stop.is_set():
                    raise InterruptedError
                data += piece
                if len(data) > painter["bytes"]:
                    break
                self._show(done=len(data))
        if hashlib.sha256(data).hexdigest() != painter["sha256"]:
            raise CommandError("The program that draws arrived damaged and was thrown away. Try it again.")
        home = config.SD_CLI.parent
        home.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=home.parent, ignore_cleanup_errors=True) as box:
            packed = Path(box) / "program.zip"
            packed.write_bytes(data)
            with zipfile.ZipFile(packed) as z:
                z.extractall(Path(box) / "all")                  # leaves out ".." and drive letters by itself
            found = next((Path(box) / "all").rglob("sd-cli.exe"), None)
            if not found:
                raise CommandError("The program that draws is not in that download.")
            shutil.copytree(found.parent, home, dirs_exist_ok=True)

    def _attempt(self, work):
        try:
            work()
            return ""
        except InterruptedError:
            self._show(state="stopped", problem="Stopped. What was fetched is kept, so it goes on from there next time.")
        except (CommandError, OSError, ValueError, zipfile.BadZipFile) as error:
            self._show(state="failed", problem=str(error) if isinstance(error, CommandError) else trust.plain(error), lost=isinstance(error, (OSError, Lost)))
        except Exception as error:                               # nobody expected it: without this it would be "on its way" for ever
            traceback.print_exc()
            self._show(state="failed", problem=f"Something in Curlicue broke ({type(error).__name__}). What was fetched is kept: press Go on.")
        return self.load["problem"]

    def delete_picture(self, key, sure=False):
        """A picture model that was downloaded here. Parts that another one needs stay."""
        table = config.linked().get("pictures", {}).get(key)
        if not table:
            raise CommandError("This one is in machine.toml, a file that only you change.")
        used = {f.resolve() for k, p in config.PICTURE_MODELS.items() if k != key for _, f in p.files}
        files = [f for f in (Path(name) for _, name in table["files"]) if f.exists() and f.resolve() not in used and {d.resolve() for d in config.model_folders()} & set(f.resolve().parents)]
        said = {"files": [f.name for f in files], "bytes": sum(f.stat().st_size for f in files)}
        if sure:
            for f in files:
                f.unlink()
                if not any(f.parent.iterdir()):
                    f.parent.rmdir()
            self._save(lambda saved: saved["pictures"].pop(key))
            config.drop_picture(key)
            self.tell({"type": "shop", "changed": True})
        return said

    def _get(self, repo, files, stop, setup="", beside=""):
        """Answers what went wrong, or ""."""
        def work():
            known = {f["path"]: f for f in self._ask(f"models/{repo}/tree/main", recursive="true") if f.get("type") == "file"}
            wanted = [known[f] for f in files if f in known]
            if len(wanted) < len(files):
                raise CommandError("Those files are not in that repository any more.")
            folder = self._place(repo, beside or setup)
            if not folder.exists():
                self._reach()
            folder.mkdir(parents=True, exist_ok=True)
            total, before, names = sum(f["size"] for f in wanted), 0, on_disk(files)
            here = sum(p.stat().st_size for f in wanted for p in (folder / names[f["path"]], folder / (names[f["path"]] + ".part")) if p.exists())
            if shutil.disk_usage(folder).free < total - here + 3 * 2**30:
                raise CommandError(f"This needs {(total - here) / 2**30:.1f} GB, and 3 GB of the disk should stay free.")
            self._show(total=total)
            for f in wanted:
                target = folder / names[f["path"]]
                if TABLE.search(f["path"]) and not target.exists():      # another size of this model brought the same table: both use it
                    twin = next((p for p in folder.glob("*.gguf") if PIECE.search(p.name) and p.stat().st_size == f["size"]), None)
                    with contextlib.suppress(OSError):
                        if twin:
                            os.link(twin, target)
                self._fetch(repo, f, target, before, stop)
                before += f["size"]
            self._show(state="checking", file="")
            main = next((folder / names[f["path"]] for f in wanted if self.role_of(folder / names[f["path"]]) == "model"), None)
            key = self.link(main) if main and not self._linked(main) else ""
            if key:
                self._save(lambda saved: saved.setdefault("sources", {}).update({key: repo}))
            self._show(state="done", key=key, setup=setup, done=total)
        return self._attempt(work)

    def _fetch(self, repo, f, target, before, stop):
        """One file. It goes on where an earlier download stopped, and is checked against the sum that Hugging Face gives."""
        size, sum_wanted, part = f["size"], (f.get("lfs") or {}).get("oid"), target.with_name(target.name + ".part")
        if target.exists() and target.stat().st_size == size:
            return self._show(done=before + size, file=target.name)
        turn, best = 0, 0                                        # turn: tries in a row that brought nothing new
        while turn < 6:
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
                turn += 1
                continue
            if have < size:
                try:
                    was, have = have, self._stream(f"{HUB}/{repo}/resolve/main/{urllib.parse.quote(f['path'])}", part, check, have, before, target.name, stop)
                    if have < size:
                        have = was
                        raise ConnectionResetError("it ended too early")
                except InterruptedError:
                    raise
                except (CommandError, OSError) as error:         # a connection that drops is normal for a file of many GB
                    got = part.stat().st_size if part.exists() else 0
                    turn, best = (0 if got > best and got > have else turn + 1), max(best, got)
                    if turn == 6 or isinstance(error, CommandError) and not isinstance(error, Lost):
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
        raise Lost(f"{target.name} did not arrive completely. Start it again to go on from here.")

    def _stream(self, address, part, check, have, before, name, stop):
        with self._open(address, {"Range": f"bytes={have}-"} if have else {}, timeout=40) as answer, open(part, "ab") as out:
            if have and answer.status != 206:
                raise Lost("The server did not go on where the download stopped. What is here is kept.")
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
        if OWN_FILE.match(Path(path).name):                      # MEASURED: some say in the file that they are the whole model
            return "helper"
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
    def parameters(path):
        """Of all pieces together, or 0 if the file does not tell."""
        path = Path(path)
        piece = PIECE.search(path.name)
        try:
            return sum(_parameters(f, *_stamp(f)) for f in (path.parent.glob(PIECE.sub("-*-of-" + piece[2], path.name)) if piece else [path]))
        except (OSError, ValueError):
            return 0

    @classmethod
    def card_size(cls, path):
        """MB that a graphics card has to hold: without the big tables that stay on the disk."""
        path, whole = Path(path), cls.size_of(path)
        piece = PIECE.search(path.name)
        try:
            return whole - sum(_tables(f, *_stamp(f)) for f in (path.parent.glob(PIECE.sub("-*-of-" + piece[2], path.name)) if piece else [path])) / 2**20
        except (OSError, ValueError):
            return whole

    @staticmethod
    def _linked(path):
        """The key of the model with this file, or ""."""
        models = {**{k: m.path for k, m in ({} if config.NO_MODELS else config.MODELS).items()}, **{k: Path(t["path"]) for k, t in config.linked().get("models", {}).items()}}
        return next((k for k, p in models.items() if p.resolve() == Path(path).resolve()), "")

    # ------------------------------------------------------------ predictors
    @classmethod
    def predictor(cls, path):
        """What guesses ahead for this model: "inside" it, "beside" it, or "" if there is nothing."""
        try:
            if _facts(str(path), *Path(path).stat()[6:9:2])["predicts"]:
                return "inside"
        except (OSError, ValueError):
            return ""
        return "beside" if cls.beside(path)["helper"] else ""

    def _path(self, key):
        table = config.linked().get("models", {}).get(key)
        model = None if config.NO_MODELS else config.MODELS.get(key)
        if not (table or model):
            raise CommandError("That model is not in the list any more.")
        return model.path if model else Path(table["path"])

    def _source(self, key, path):
        """The repository that a model came from: remembered, or found again by the names of its folder and its file."""
        known = config.linked().get("sources", {}).get(key)
        if known:
            return known
        for m in json.loads(STARTERS.read_text("utf-8"))["models"]:
            if path.name == m["files"][0] and path.parent.name == m["repo"].split("/")[1].lower():
                return m["repo"]
        for r in self._ask("models", search=path.parent.name, filter="gguf", limit=10):
            if r["id"].split("/")[1].lower() == path.parent.name.lower() and any(path.name == Path(f["path"]).name for f in self._ask(f"models/{r['id']}/tree/main", recursive="true")):
                return r["id"]
        # A file that came some other way: the same name and exactly the same size is the same file
        one, size = PIECE.sub("", path.name), round(self.size_of(path) * 2**20)
        words = re.split(re.escape(quant(one)) if quant(one) else r"\.gguf$", Path(one).name, flags=re.I)[0].strip("-_. ")
        words, seen = re.sub(r"[-_.]UD$", "", words), set()
        while len(words) >= 3 and len(seen) < 20:                # shorter and shorter: repositories seldom carry the whole name
            for r in self._ask("models", search=words, filter="gguf", sort="downloads", limit=12):
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
                try:
                    tree = self._ask(f"models/{r['id']}/tree/main", recursive="true")
                except Lost:
                    raise
                except CommandError:                             # one that needs an account
                    continue
                if sum(f.get("size", 0) for f in tree if PIECE.sub("", Path(f["path"]).name) == one) == size:
                    self._save(lambda saved: saved.setdefault("sources", {}).update({key: r["id"]}))
                    return r["id"]
            words = words.rpartition("-")[0]
        return ""

    def find_predictor(self, key):
        """Is there a predictor for this model where it came from? Goes online."""
        path = self._path(key)
        have = self.predictor(path)
        if have:
            return {"have": have}
        others = {PIECE.sub("", f.name) for f in path.parent.glob("*.gguf") if self.role_of(f) not in ("eyes", "helper")} - {PIECE.sub("", path.name)}
        if others:                                               # what lies in a folder counts for every model in it
            return {"why": f"There are other models in its folder ({path.parent.name}). Move this one into a folder of its own, link it again, and Curlicue can look for a predictor."}
        repo = self._source(key, path)
        if not repo:
            return {"why": "Curlicue does not know where this model came from."}
        found = self.files(repo)["helpers"]
        if not found:
            return {"why": "Its maker offers no predictor for it."}
        room, _ = monitor.model_room()
        if verdict(self.card_size(path) + found[0]["bytes"] / 2**20, room) == "big":
            return {"why": "There is a predictor, but both together are too big for this computer."}
        return {"repo": repo, "files": found[0]["files"], "bytes": found[0]["bytes"], "name": found[0]["name"]}

    def published(self, key):
        """Scores that others published for this model on Hugging Face, each with its source. They are mostly for the full-size model. Goes online."""
        path = self._path(key)
        repo = self._source(key, path)
        if not repo:
            return {"why": "Curlicue does not know where this model came from."}
        rows, seen, todo = [], [], [repo]
        while todo and len(seen) < 4:                            # the file that runs here, and what it was made from
            name = todo.pop(0)
            if name in seen:
                continue
            seen.append(name)
            try:
                about = self._ask(f"models/{name}", **{"expand[]": ["evalResults", "baseModels"]})
            except Lost:
                raise
            except CommandError:                                 # an original that is gone, or needs an account
                continue
            todo += [m["id"] for m in (about.get("baseModels") or {}).get("models", [])][:2]
            for found in about.get("evalResults") or []:
                data = found.get("data") or {}
                where, value, link = data.get("dataset") or {}, data.get("value"), str((data.get("source") or {}).get("url") or "")
                if isinstance(value, (int, float)) and where.get("id"):
                    task = str(where.get("task_id") or "")
                    rows.append({"model": name, "test": str(where["id"]).split("/")[-1][:60], "part": task[:40], "value": round(value, 2), "date": str(data.get("date") or "")[:10], "notes": str(data.get("notes") or "")[:300],
                                 "source": str((data.get("source") or {}).get("name") or "")[:80], "link": link if link.startswith("https://") else "", "checked": bool(found.get("verified"))})
        return {"rows": rows[:80], "asked": seen}

    # ------------------------------------------------------------ the folders for models
    @staticmethod
    def _reach():
        """The folder for new models. It is made if its drive is there."""
        folder = config.model_folders()[0]
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise CommandError(f"The folder for new models, {folder}, cannot be reached. Is its drive connected? You can choose another one under Models.") from None
        return folder

    @staticmethod
    def folders():
        """[{path, there, now, usual, count, mb, free}], the one for new models first."""
        rows = []
        for n, folder in enumerate(config.model_folders()):
            try:
                there = folder.is_dir()
                files = [f.stat().st_size for f in folder.glob("*/*") if f.suffix.lower() in (".gguf", ".safetensors", ".part")] if there else []
                rows.append({"path": str(folder), "there": there, "now": n == 0, "usual": folder == config.MODELS_DIR, "count": len(files), "mb": round(sum(files) / 2**20), "free": shutil.disk_usage(folder).free if there else 0})
            except OSError:
                rows.append({"path": str(folder), "there": False, "now": n == 0, "usual": folder == config.MODELS_DIR, "count": 0, "mb": 0, "free": 0})
        return rows

    def use_folder(self, path):
        """New models go there from now on. The folders before it stay in the list, with the models that are in them. Answers how many models were found again there."""
        text = str(path).strip().strip('"')
        folder = Path(text)
        if not text or not folder.is_absolute() or folder.parent == folder:
            raise CommandError("Choose a folder, not a whole drive.")
        folder = real(folder)
        if inside(real(Path.home()), folder):
            raise CommandError("That is too broad. Choose a folder inside it.")
        for name, place in (("Windows", os.environ.get("SystemRoot", r"C:\Windows")), ("the programs", r"C:\Program Files"), ("the programs", r"C:\Program Files (x86)"), ("Curlicue itself", config.PROJECT_DIR), ("your chats", config.DATA_DIR), ("the AI programs", config.APPS_DIR)):
            if inside(folder, real(place)) or inside(real(place), folder):
                raise CommandError(f"That folder belongs to {name}. Choose another one, such as D:\\Models.")
        try:
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryFile(dir=folder):
                pass
        except OSError:
            raise CommandError(f"Nothing can be saved in {folder}.") from None
        with self.lock:
            if self.load["state"] in ("running", "checking"):
                raise CommandError("Wait for the download, or stop it first. It goes on from there later.")
            before = [str(f) for f in config.model_folders()]
            self._save(lambda saved: saved.update(folders={"now": str(folder), "all": [f for f in before if f.lower() != str(folder).lower()]}))
        found = self.find_again()
        self.tell({"type": "shop", "changed": True})
        return found

    def forget_folder(self, path):
        """Takes a folder out of the list. Nothing is deleted."""
        now, *others = config.model_folders()
        if Path(path) == now or Path(path) == config.MODELS_DIR:
            raise CommandError("This folder stays in the list." if Path(path) != now else "New models go there. Choose another folder for them first.")
        self._save(lambda saved: saved["folders"].update(all=[str(f) for f in others if f != Path(path)]))
        self.tell({"type": "shop", "changed": True})

    def find_again(self):
        """Models that somebody moved to another of the folders: their links are put right. Answers how many."""
        moved, folders = {}, [f for f in config.model_folders() if f.is_dir()]

        def look(path):
            path = Path(path)
            if path.exists() or path.parent in moved:
                return
            for folder in folders:
                for place in (folder / path.parent.name, folder):
                    if place != path.parent and (place / path.name).is_file():
                        moved[path.parent] = place
                        return
        saved = config.linked()
        for table in saved.get("models", {}).values():
            look(table["path"])
        for table in saved.get("pictures", {}).values():
            for _, name in table["files"]:
                look(name)

        def put(value):
            """The same settings, with the new places in all paths."""
            if isinstance(value, dict):
                return {k: put(v) for k, v in value.items()}
            if isinstance(value, list):
                return [put(v) for v in value]
            if isinstance(value, str):
                for old, new in moved.items():
                    if Path(value).parent == old and Path(value).name and value != str(old) and (new / Path(value).name).exists():
                        return str(new / Path(value).name)
            return value
        if not moved:
            return 0
        changed = {group: {k: put(t) for k, t in saved.get(group, {}).items()} for group in ("models", "pictures", "tuned")}
        count = sum(changed[g][k] != t for g in ("models", "pictures") for k, t in saved.get(g, {}).items())
        self._save(lambda now: now.update({g: t for g, t in changed.items() if g in now}))
        for key in saved.get("models", {}):
            if changed["models"][key] != saved["models"][key]:
                config.put(key, {**changed["models"][key], **changed["tuned"].get(key, {})})
        for key in saved.get("pictures", {}):
            if changed["pictures"][key] != saved["pictures"][key]:
                config.put_picture(key, changed["pictures"][key])
        return count

    # ------------------------------------------------------------ taking a model off the disk
    def delete(self, key, sure=False):
        """What would go, and with sure it goes: the model, and its eyes and predictors if no other model is in that folder."""
        if key not in config.linked().get("models", {}):
            raise CommandError("This one is in machine.toml, a file that only you change.")
        path = Path(config.linked()["models"][key]["path"])
        folders = {f.resolve() for f in config.model_folders()}
        if not folders & set(path.resolve().parents):
            raise CommandError("This file is not in one of your folders for models, so Curlicue leaves it alone. You can unlink it.")
        if shared := next((m.name for k, m in config.MODELS.items() if k != key and m.path.resolve() == path.resolve()), ""):
            raise CommandError(f"{shared} uses the same file. Unlink one of the two first.")
        piece = PIECE.search(path.name)
        files = list(path.parent.glob(PIECE.sub("-*-of-" + piece[2], path.name))) if piece else [path]
        others = [f for f in path.parent.glob("*.gguf") if f not in files and self.role_of(f) in ("model", "other")]
        if not others and path.parent.resolve() not in folders:
            used = " ".join(str(x) for k, m in config.MODELS.items() if k != key for x in (m.path, m.mmproj, *m.flags)).lower()      # another model may borrow one
            files += [f for f in path.parent.glob("*.gguf") if f not in files and str(f).lower() not in used]
        files = [f for f in files if f.exists()]
        said = {"files": [f.name for f in files], "bytes": sum(f.stat().st_size for f in files)}
        if sure:
            try:
                for f in files:
                    f.unlink()
            except PermissionError:
                raise CommandError(f"{f.name} is in use. Stop the model, then try again.") from None
            self.unlink(key)
            if path.parent.resolve() not in folders and not any(path.parent.iterdir()):
                path.parent.rmdir()
        return said

    @staticmethod
    def _save(change):
        saved = config.linked()
        change(saved)
        keep_file(config.LINKED_FILE, json.dumps(saved, indent=2))

    @staticmethod
    def _first_flags(fits, experts):
        """Too big: llama-server decides how much goes to the graphics chip. MEASURED: it fills the card too far. With 2 GB left free, models with experts wrote 1.3 to 2.2 times as fast."""
        if (fits == "good" or fits == "tight" and not experts) and not monitor.small_card():      # all of it on a card of 2 GB would end in an error
            return PLAIN
        from harness import workshop                             # it needs this file first
        return [*PLAIN[2:], *(("--fit-target", "2048") if experts and workshop.knows(config.LLAMA_SERVER, "--fit-target") else ())]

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
            raise CommandError({"eyes": "This file only gives a model its eyes. Link the model itself: files in the same folder are found by themselves.", "helper": "This is a predictor: it guesses ahead for a bigger model. Link the big one: predictors in the same folder are found by themselves."}
                               .get(role, "This file is not a model to chat with. For pictures, see docs/SETUP.md."))
        room, own = monitor.model_room()
        size, eyes = self.size_of(path), self.beside(path)["eyes"]
        on_card = self.card_size(path)
        fits = verdict(on_card, room)
        context = min(about["context"] or 8192, 16384 if fits == "good" else 8192)
        table = {"name": about["name"].replace("_", " "), "path": str(path), "context": context, "flags": self._first_flags(fits, about.get("experts") and own),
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

    def with_strata(self, key):
        """Links the same file once more, run by Strata, so that the two can be compared. Answers its key."""
        place, model = strata.program(), None if config.NO_MODELS else config.MODELS.get(key)
        if not place:
            raise CommandError("Strata is not on this computer. Install it first, under Models.")
        if not model or model.engine:
            raise CommandError("Choose a model that llama.cpp runs.")
        if any(m.engine == "strata" and m.path == model.path for m in config.MODELS.values()):
            raise CommandError("This model is linked with Strata already.")
        new, number = f"{key}-strata", 2
        while new in config.MODELS or new in config.PRIVATE_MODELS or new in config.linked().get("models", {}):
            new, number = f"{key}-strata-{number}", number + 1
        table = {"name": f"{model.name} (Strata)"[:60], "path": str(model.path), "context": model.context, "engine": "strata", "program": str(place), "flags": ["--vision", "off"],
                 "needs_free_mb": model.needs_free_mb, "temperature": model.temperature, "sampling": dict(model.sampling), "thinks": model.thinks, "effort": model.effort, "about": "The same file, run by Strata",
                 "chat_about": "The same file, run by Strata", "can_think": model.can_think}
        self._save(lambda saved: saved.setdefault("models", {}).update({new: table}))
        config.put(new, table)
        self.tell({"type": "shop", "changed": True})
        return new

    def unlink(self, key):
        if key not in config.linked().get("models", {}):
            raise CommandError("This one is in machine.toml, a file that only you change. Take it out there.")

        def change(saved):
            saved["models"].pop(key)
            saved.get("tuned", {}).pop(key, None)
            saved.get("sources", {}).pop(key, None)
            saved["roles"] = {role: k for role, k in saved.get("roles", {}).items() if k != key}
        self._save(change)
        others = [k for k in config.MODELS if k != key]
        if not config.NO_MODELS and others:                      # its jobs go to the planner, or to the first one that is left
            stands_in = config.PLANNER if config.PLANNER in others else others[0]
            for name in ROLES.values():
                if getattr(config, name) == key:
                    setattr(config, name, stands_in)
        if not config.NO_MODELS and key not in (config.PLANNER, config.CODER, config.SECOND_CODER, config.HELPER):
            config.MODELS.pop(key, None)                         # one with a role stays until the next start
        self.tell({"type": "shop", "changed": True})

    def give_role(self, role, key):
        if role not in ROLES or key not in {**config.MODELS, **config.linked().get("models", {})}:
            raise CommandError("That does not go together.")
        self._save(lambda saved: saved.setdefault("roles", {}).update({role: key}))
        if not config.NO_MODELS and key in config.MODELS:        # from now on, and not only after the next start
            chosen, was = config.chosen_roles(), getattr(config, ROLES[role])
            for other in (role, *{"planner": ("coder", "second_coder", "helper"), "coder": ("second_coder",)}.get(role, ())):
                if other == role or other not in chosen and getattr(config, ROLES[other]) == was:      # who only stood in for lack of a choice goes along, or the old model would still be opened in the middle of a job
                    setattr(config, ROLES[other], key)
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
        watch.forget(key)
        table = config.linked().get("models", {}).get(key) if config.NO_MODELS else None      # the first one, before the app has opened again
        model = config._build(config.Model, key, table) if table else config.MODELS.get(key) or config.PRIVATE_MODELS[key]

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
        rows, place = [], strata.program()
        for private, models in ((False, {} if config.NO_MODELS else config.MODELS), (True, config.PRIVATE_MODELS)):
            for key, m in models.items():
                ready = m.path.exists()
                rows.append({"key": key, "name": m.name, "file": str(m.path), "mb": round(self.size_of(m.path)) if ready else 0, "context": m.context, "sees": m.mmproj is not None, "thinks": m.can_think, "ready": ready, "predictor": self.predictor(m.path) if ready else "",
                             "private": private, "engine": m.engine, "strata": bool(ready and not m.engine and place and strata.runs(m.path)), "mine": key in saved.get("models", {}), "tuned": key in saved.get("tuned", {}), "flags": list(m.flags), "program": str(m.program or config.LLAMA_SERVER), "roles": [r for r, k in roles.items() if k == key], "results": results.get(key)})
        waiting = [{"key": k, "name": t["name"], "file": t["path"], "mb": round(self.size_of(t["path"])), "context": t["context"], "sees": "mmproj" in t, "thinks": t["can_think"], "ready": Path(t["path"]).exists(), "private": False, "mine": True,
                    "tuned": k in saved.get("tuned", {}), "predictor": self.predictor(t["path"]), "flags": t["flags"], "program": str(config.LLAMA_SERVER), "roles": [], "results": results.get(k)} for k, t in saved.get("models", {}).items() if config.NO_MODELS]
        running = {role: getattr(config, name) for role, name in ROLES.items()}
        return {"strata": place is not None, "models": rows + waiting, "loose": self.loose(rows + waiting), "elsewhere": self.elsewhere(rows + waiting), "load": self.load, "pictures": self._painters(), "halves": self.halves(), "waiting": [{"id": self._id(i), "repo": i["repo"], "title": i.get("title", "")} for i in self.waiting],
                "unfinished": [{"id": self._id(i), "repo": i["repo"], "title": i.get("title", ""), "have": self._have(i), "problem": i.get("problem", ""), "lost": bool(i.get("lost"))} for i in self.unfinished], "room": round(room), "own": own, "chips": [name for name, _ in monitor.graphics()], "program": config.LLAMA_SERVER.exists(),
                "folders": self.folders(), "restart": bool(waiting) or any(running.get(role) != key for role, key in saved.get("roles", {}).items())}

    @staticmethod
    def _painters():
        mine = config.linked().get("pictures", {})
        return [{"key": k, "name": p.name, "about": p.about, "makes": p.makes, "edit": p.edit, "mine": k in mine, "mb": round(sum(f.stat().st_size for _, f in p.files) / 2**20)} for k, p in config.PICTURE_MODELS.items() if p.ready()]

    def halves(self):
        """Picture and video models that are here and cannot be used: they came without their other files. With what would finish them, if that is known."""
        used, found = {Path(f).resolve() for p in config.PICTURE_MODELS.values() for _, f in p.files}, []
        busy = {i.get("picture") for i in (self.now if self.load["state"] in ("running", "checking") else {}, *self.waiting, *self.unfinished)}
        for file in [f for folder in config.model_folders() if folder.is_dir() for f in sorted(folder.glob("*/*.gguf"))[:200]]:
            name = f"{file.parent.name}/{file.name}"
            if file.resolve() in used or BESIDES.search(file.stem) or any(str(b).endswith("|" + file.name) or str(b).endswith("/" + file.name) for b in busy if b):
                continue
            try:
                kind = _facts(str(file), *file.stat()[6:9:2])["kind"]
            except (OSError, ValueError):
                continue
            family = self.family(file.stem) or self.family(file.parent.name)
            if self._paints(kind) or not kind and family:     # some say nothing about themselves, only their name does
                found.append({"name": file.name, "mb": round(file.stat().st_size / 2**20), "id": f"{family['id']}||{name}" if family and self._safe(name) else "", "video": bool(family) and family.get("makes") == "video", "more": self._missing(family) if family else 0})
        return found

    def loose(self, rows):
        """Models in the folders for models that are not linked, also not for private mode."""
        used, found = {Path(r["file"]).resolve() for r in rows}, []
        for files in config.PICTURE_MODELS.values():
            used |= {Path(f).resolve() for _, f in files.files}
        for file in [f for folder in config.model_folders() if folder.is_dir() for f in sorted(folder.glob("*/*.gguf"))[:200]]:
            if file.resolve() not in used and self.role_of(file) == "model":
                found.append({"path": str(file), "name": file.name, "mb": round(self.size_of(file))})
        return found

    def elsewhere(self, rows):
        """Models that other programs on this computer have downloaded, and that are not in use here yet. The biggest that runs well comes first."""
        used, room, found = {Path(r["file"]).resolve() for r in rows}, monitor.model_room()[0], []
        for file, name, program in neighbours.models():
            if file.resolve() not in used and self.role_of(file) == "model":
                mb = round(self.size_of(file))
                found.append({"path": str(file), "name": name, "from": program, "mb": mb, "fits": verdict(mb, room)})
        return sorted(found, key=lambda f: (f["fits"] == "big", f["mb"] if f["fits"] == "big" else -f["mb"]))[:40]
