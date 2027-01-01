"""What makes music and 3D models: for each a program, its files and how to ask it. Which ones they are stands in profiles/starters.json."""
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import config
from harness import monitor


@dataclass
class Maker:
    key: str
    noun: str                                                    # "music": for sentences
    made: Path                                                   # where the results go
    ending: str
    engine: dict                                                 # the packed program: name, size, sha256, address, and program: what is started
    files: list
    command: list                                                # with {model}, {folder}, {out}, {words}, {seconds}, {seed}, {start}
    needs_mb: int                                                # free memory, where the graphics chip shares the computer's
    card_mb: int                                                 # a graphics card needs at least this much of its own
    limit: int                                                   # seconds, after which it is stopped
    lengths: tuple = ()
    levels: tuple = ()
    chip: tuple = ()                                             # what the command gets for the graphics chip
    licence: str = ""                # under which its parts come, said before they are fetched
    slow: dict = field(default_factory=dict)                     # the same for the processor alone, and how much memory that needs: {"command", "needs_mb"}
    stages: list = field(default_factory=list)                   # [[pattern in what the program says, words for the window, how far it is then]]

    @property
    def program(self):
        return config.APPS_DIR / self.engine["folder"] / self.engine["program"]

    @property
    def folder(self):
        return config.MODELS_DIR / self.key

    def ready(self):
        return self.program.exists() and all((self.folder / f["name"]).exists() for f in self.files)

    def size(self):
        """What is still to be fetched, in bytes."""
        return (0 if self.program.exists() else self.engine["size"]) + sum(f["size"] for f in self.files if not (self.folder / f["name"]).exists())

    def on_processor(self, card=None, free=None):
        """Is there too little memory for the graphics chip, but enough without it? MEASURED on a laptop with 16 GB: the chip needs 9 GB for a song, the processor 7."""
        card = monitor.own_card() if card is None else card
        return bool(self.slow) and (card < self.card_mb * 0.95 if card else (monitor.free_mb() if free is None else free) < self.needs_mb)

    def needs(self, processor):
        return self.slow["needs_mb"] if processor else self.needs_mb

    def fits(self, card):
        """A warning for a graphics card that is too small, or ""."""
        if self.slow:
            return f"Your graphics card has {card / 1024:.0f} GB, and this needs {self.card_mb / 1024:.0f} GB or more. So the processor does it, which takes minutes for each song." if card and self.on_processor(card) else ""
        return f"Your graphics card has {card / 1024:.0f} GB. This was made for {self.card_mb / 1024:.0f} GB or more, so it may stop with too little memory." if card and card < self.card_mb * 0.95 else ""

    def measure(self, item):
        """Things with the same name here take about the same time."""
        return f"{self.key} {item.get('seconds') or item.get('level') or ''}".strip()

    def ask(self, item, out, folder, processor=False):
        """The command for one of them. Every word of the user is one argument of its own, never part of a line that is taken apart again."""
        gives = {"model": str(self.folder / self.files[0]["name"]), "folder": str(self.folder), "out": str(out), "words": item["prompt"], "seconds": str(item.get("seconds", "")), "seed": str(item["seed"]), "start": str(Path(folder) / "start.png")}
        command = [str(self.program)] + [gives[a[1:-1]] if a[1:-1] in gives and a[0] == "{" else a for a in self.command]
        command += [str(os.cpu_count() or 4) if a == "{threads}" else a for a in self.slow["command"]] if processor else self.chip
        if lyrics := item.get("lyrics"):
            command += ["--lyrics", lyrics]
        elif self.key == "music":
            command += ["--lyrics", "[Instrumental]"]
        return command + self.LEVELS.get(item.get("level"), [])

    LEVELS = {"quick": ["--res", "512"], "fine": ["--res", "1024"]}

    def stage(self, line):
        """(words, part) when this line says that something new began, or None."""
        for pattern, words, part in self.stages:
            if re.search(pattern, line):
                return words, part
        return None


def _all():
    """The list, or nothing when a copy has an older or a broken one."""
    try:
        rows = json.loads((config.PROJECT_DIR / "profiles" / "starters.json").read_text("utf-8"))["makers"]
    except (OSError, ValueError, KeyError):
        return {}
    places = {"music": ("music", config.MUSIC_DIR, ".wav"), "solid": ("3D model", config.SOLIDS_DIR, ".glb")}
    return {r["key"]: Maker(r["key"], *places[r["key"]], **{k: v for k, v in r.items() if k != "key"}) for r in rows}


MAKERS = _all()
