"""What goes when somebody takes Curlicue off the computer, next to the program itself (uninstall.py). Only what is ticked, and only in folders that belong to Curlicue.
Other folders for models are asked about one by one, because another program may use them too."""
import os
import shutil
import stat
import time
from pathlib import Path

import config
from harness.makers import MAKERS

MODEL_FILES = {".gguf", ".safetensors", ".sft", ".ckpt", ".part"}
ENGINES = ("llama.cpp", "stable-diffusion.cpp", "whisper.cpp", "speech", "strata", "opencode", "openclaw", "python-packages", "python313", "web-libraries", "rust")
WORK = ("snapshots", "jobs")                                 # in the data folder, but they belong to the projects



def _walk(folder):
    """Every folder below, but never through a link: os.walk would follow one that Windows calls a junction, and come out in other folders."""
    for top, folders, names in os.walk(folder):
        folders[:] = [f for f in folders if not (Path(top) / f).is_junction() and not (Path(top) / f).is_symlink()]
        yield Path(top), names


def _safe(folder):
    """Never a disk, never what holds the user's folders or the program, and never a link that leads somewhere else."""
    folder = Path(folder)
    if not folder.is_absolute() or len(folder.parts) < 3 or folder.is_symlink() or folder.is_junction():
        return False
    return not any(p == folder or folder in p.parents for p in (Path.home(), config.PROJECT_DIR, Path(os.environ.get("SystemRoot", r"C:\Windows"))))


def _inside(folder):
    return list(folder.iterdir()) if folder.is_dir() and _safe(folder) else []


def _models(folder):
    """The model files in a folder, and nothing else that lies there."""
    if not folder.is_dir() or not _safe(folder):
        return []
    return [top / name for top, names in _walk(folder) for name in names if Path(name).suffix.lower() in MODEL_FILES]


def _own(folder):
    return config.AI_DIR in Path(folder).parents


def other_folders():
    """Folders for models that Curlicue did not make."""
    return [f for f in config.model_folders() if f != config.MODELS_DIR and f.is_dir()]


def things(kind):
    """The files and folders that go with this tick."""
    if kind == "models":
        return _models(config.MODELS_DIR)
    if kind == "projects":
        return _inside(config.PROJECTS_DIR) + [p for name in WORK if (p := config.DATA_DIR / name).exists()]
    if kind == "pictures":
        return _inside(config.PICTURES_DIR) + _inside(config.MUSIC_DIR) + _inside(config.SOLIDS_DIR)
    if kind == "chats":                                      # with the memory, the settings and the tests: all that tells something about the user
        return [p for p in _inside(config.DATA_DIR) if p.name not in WORK]
    if kind == "engines":
        return [p for p in _inside(config.APPS_DIR) if any(p.name == n or p.name.startswith(n + "-") for n in (*ENGINES, *(m.engine["folder"] for m in MAKERS.values())))] if _own(config.APPS_DIR) else []
    if kind.startswith("folder:"):
        return next((_models(f) for f in other_folders() if str(f) == kind[7:]), [])
    raise ValueError(kind)


def _size(path):
    try:
        if not path.is_dir():
            return path.stat().st_size
    except OSError:
        return 0
    total = 0
    if path.is_junction():
        return 0
    for top, names in _walk(path):
        for name in names:
            try:
                total += os.lstat(os.path.join(top, name)).st_size
            except OSError:
                pass
    return total


def offer():
    """What there is, for the window to ask about."""
    places = {"models": config.MODELS_DIR, "projects": config.PROJECTS_DIR, "pictures": config.PICTURES_DIR, "chats": config.DATA_DIR, "engines": config.APPS_DIR}
    rows = [(kind, place) for kind, place in places.items()] + [(f"folder:{f}", f) for f in other_folders()]
    return [{"id": kind, "place": str(place), "bytes": sum(map(_size, found)), "many": len(found)} for kind, place in rows for found in [things(kind)]]


def _free(work, path, _):
    """Git makes its files read-only, and Windows does not delete those."""
    os.chmod(path, stat.S_IWRITE)
    work(path)


def wipe(kinds, patience=20):
    """Deletes what was ticked. Answers what could not be deleted."""
    left = []
    for path in [p for kind in dict.fromkeys(kinds) for p in things(kind)]:
        until = time.monotonic() + patience
        while True:
            try:
                if path.is_symlink() or path.is_junction():
                    path.rmdir() if path.is_junction() else path.unlink()      # the link goes, not what it leads to
                elif path.is_dir():
                    shutil.rmtree(path, onexc=_free)
                else:
                    path.chmod(stat.S_IWRITE)
                    path.unlink()
            except FileNotFoundError:
                pass
            except OSError:                                  # something may still be closing
                if time.monotonic() < until:
                    time.sleep(0.5)
                    continue
                left.append(str(path))
            break
    for folder in (config.MODELS_DIR, config.PROJECTS_DIR, config.PICTURES_DIR, config.MUSIC_DIR, config.SOLIDS_DIR, config.DATA_DIR, config.APPS_DIR, config.AI_DIR):
        for top in reversed([top for top, _ in _walk(folder)]) if folder == config.MODELS_DIR and "models" in kinds and _safe(folder) else [folder]:
            try:
                top.rmdir()                            # only if nothing is left in it
            except OSError:
                pass
    return left
