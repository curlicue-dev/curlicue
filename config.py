"""Every path, port, limit and model setting in one place.

What differs from one computer to the next (folders, models, their flags, who does what) is in machine.toml, which git
ignores. profiles/example.toml shows every field. Nothing here needs the internet. Change a value, restart main.py, done.
"""
import json
import os
import time
import tomllib
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent          # this folder
VERSION = "1.53.23"

# ---------------------------------------------------------------- this computer
MACHINE_FILE = Path(os.environ.get("CURLICUE_MACHINE") or PROJECT_DIR / "machine.toml")
PROBLEM = ""                                            # what is wrong with machine.toml, in words for the user


def _read(file):
    global PROBLEM
    try:
        return tomllib.loads(file.read_text("utf-8-sig"))
    except FileNotFoundError:
        return {}                                       # a new computer
    except (OSError, ValueError) as error:
        PROBLEM = f"{file} cannot be read: {error}"
        return {}


_MACHINE = _read(MACHINE_FILE)
if os.environ.get("CURLICUE_MODELS"):                   # the tests bring their own made-up models, and keep this computer's folders
    _MACHINE = {**_MACHINE, **{k: v for k, v in _read(Path(os.environ["CURLICUE_MODELS"])).items() if k in ("roles", "models", "private", "pictures")}}
LINKED_FILE = MACHINE_FILE.with_name("linked.json")      # what the Models section linked and tuned. Git ignores it too. It goes over machine.toml, which only you write


def linked():
    for wait in (0.01, 0.05, 0.2, 0.5, 0):                   # while it is being saved, Windows refuses it for a moment. That must never count as "no models"
        try:
            return json.loads(LINKED_FILE.read_text("utf-8"))
        except PermissionError:
            time.sleep(wait)
        except (OSError, ValueError):
            break
    return {}


def _with_linked(machine, added):
    """Models that were linked in the window, and better settings for those of machine.toml."""
    models = dict(machine.get("models", {}))
    for key, table in added.get("models", {}).items():
        models[key] = {**models.get(key, {}), **table}
    private = {k: {**t, **added.get("tuned", {}).get(k, {})} for k, t in machine.get("private", {}).items()}
    models = {k: {**t, **added.get("tuned", {}).get(k, {})} for k, t in models.items()}
    return {**machine, "models": models, "private": private, "pictures": {**machine.get("pictures", {}), **added.get("pictures", {})}, "roles": {**machine.get("roles", {}), **added.get("roles", {})}}


if not os.environ.get("CURLICUE_MODELS"):
    _MACHINE = _with_linked(_MACHINE, linked())
NO_MODELS = not _MACHINE.get("models")                  # nothing linked yet: the made-up ones take their places, so that the window and the demo work
if NO_MODELS:
    _made_up = {k: v for k, v in _read(PROJECT_DIR / "profiles" / "example.toml").items() if k in ("roles", "models", "pictures")}
    if _MACHINE.get("pictures") and _made_up:           # a real picture model can be there before the first model to talk to
        _made_up["pictures"] = _MACHINE["pictures"]
        _made_up["roles"] = {k: v for k, v in _made_up["roles"].items() if k != "pictures"}
    _MACHINE = {**_MACHINE, **_made_up}
LINK_ONE = "No model is linked yet. Open Models in the sidebar to find one, or to link a file that you have."
_FOLDERS, _PROGRAMS, _VOICE, _LIMITS, _ROLES = (_MACHINE.get(k, {}) for k in ("folders", "programs", "voice", "limits", "roles"))

# ---------------------------------------------------------------- folders
AI_DIR = Path(_FOLDERS.get("home", r"C:\AI"))
APPS_DIR = Path(_FOLDERS.get("apps", AI_DIR / "apps"))
MODELS_DIR = Path(_FOLDERS.get("models", AI_DIR / "models"))


def model_folders():
    """Where models can be: first the folder that new ones go to, then the usual one, then those that were used before. The window can change them, so this looks each time."""
    saved = linked().get("folders", {})
    names = [saved.get("now") or MODELS_DIR, MODELS_DIR, *saved.get("all", [])]
    found = {}
    for name in names:
        found.setdefault(str(Path(name)).lower(), Path(name))
    return list(found.values())


def _full(text):
    """{models} and {apps} in machine.toml stand for these folders."""
    return str(text).replace("{models}", str(MODELS_DIR)).replace("{apps}", str(APPS_DIR))


def _place(table, key, usual):
    return Path(_full(table[key])) if table.get(key) else usual


DATA_DIR = Path(os.environ.get("CURLICUE_DATA") or AI_DIR / "harness-data")      # everything the harness saves. A new version that is tried out gets a folder of its own
PROJECTS_DIR = AI_DIR / "projects"                      # default home for new projects
JOBS_DIR = DATA_DIR / "jobs"                            # locked tests, screenshots, logs, per job
PICTURES_DIR = AI_DIR / "pictures"                      # made with the picture maker
MUSIC_DIR, SOLIDS_DIR = AI_DIR / "music", AI_DIR / "3d-models"      # made under Other
SNAPSHOTS_DIR = DATA_DIR / "snapshots"                  # git data, never inside a project
CHATS_DIR = DATA_DIR / "open-chats"                     # what a model has read, while another role interrupts it. Emptied by itself
SANDBOX_DIR = DATA_DIR / "sandbox"                      # temp folders for sandboxed runs
LOGS_DIR = DATA_DIR / "logs"
TALKS_DIR = DATA_DIR / "talks"                          # the conversations of the Chat section
VOICE_DIR = DATA_DIR / "voice"                          # a recording, for the seconds that it is turned into text
PRIVATE_DIR = DATA_DIR / "private"                      # a picture made in private mode, for the moment between drawing and reading it. Always empty otherwise
DATABASE = DATA_DIR / "harness.db"
UI_PROFILE = DATA_DIR / "ui-profile"                    # Edge profile for the control centre
ENVIRONMENTS_DIR = DATA_DIR / "environments"            # venvs made from package packs
WHEELS_DIR = APPS_DIR / "python-packages"               # downloaded wheels
UI_DIR = PROJECT_DIR / "ui"
PROMPTS_DIR = PROJECT_DIR / "harness" / "prompts"

# ---------------------------------------------------------------- programs
LLAMA_SERVER = _place(_PROGRAMS, "llama_server", APPS_DIR / "llama.cpp" / "llama-server.exe")
SD_CLI = _place(_PROGRAMS, "sd_cli", APPS_DIR / "stable-diffusion.cpp" / "sd-cli.exe")
WHISPER = _place(_PROGRAMS, "whisper", APPS_DIR / "whisper.cpp" / "Release" / "whisper-cli.exe")      # speech to text
SPEECH_ENGINE = _place(_PROGRAMS, "speech_engine", APPS_DIR / "speech" / "engine")      # text to speech: sherpa-onnx 1.13.8 (from 2.0 on it skips words that are not in its list)
WHISPER_MODEL = _place(_VOICE, "listen", MODELS_DIR / "listen.bin")
SPEECH_MODEL = _place(_VOICE, "speak", MODELS_DIR / "speak")
SPEECH_LIGHT = _place(_VOICE, "speak_light", MODELS_DIR / "speak-light")      # half the memory and twice as fast
VOICES = [tuple(v) for v in _VOICE.get("voices", [])]   # (key, number in the voice file, what the user sees)
SANDBOX_PYTHON = APPS_DIR / "python313" / "python.exe"
SYSTEM_ROOT = Path(os.environ.get("SystemRoot", r"C:\Windows"))
GIT = Path(r"C:\Program Files\Git\cmd\git.exe")
EDGE = next(
    (p for p in (
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ) if p.exists()),
    Path("msedge.exe"),
)
WINDOW = PROJECT_DIR / "window" / "Curlicue.exe"          # our own window. Edge is there for when it cannot start
WINDOW_DATA = DATA_DIR / "window"

# ---------------------------------------------------------------- network
HOST = "127.0.0.1"
REPORT_URL = "https://curlicue.dev/report"       # where a problem report goes when the user presses Send
GUI_PORT = 8095
PHONE_SERVER = os.environ.get("CURLICUE_PHONE", "https://curlicue-phone.curlicue.workers.dev")          # where the phone and this PC meet, see harness/phone.py
PICTURES_PORT = 8096
MODEL_PORT = 8090


# ---------------------------------------------------------------- models
@dataclass(frozen=True)
class Model:
    key: str
    name: str
    path: Path
    context: int
    flags: tuple = ()
    mmproj: Path | None = None      # the file with which it sees pictures
    needs_free_mb: int = 0          # free RAM wanted before loading
    temperature: float = 0.4
    about: str = ""
    thinks: int = 1500              # thinking tokens, unless the role has its own number in THINKING_BUDGETS
    wrap_up: str = ""               # said for the model when its thinking tokens are used up, also when it writes code
    native: bool = False            # calls the commands as functions, in the format it was trained with (harness/native.py)
    effort: str = ""                # how hard it is asked to think, for a model whose template knows this
    environment: dict = field(default_factory=dict)      # switches that its llama-server reads
    program: Path | None = None     # the llama-server for this model, if not the usual one
    sampling: dict = field(default_factory=dict)      # what the maker of the model recommends, sent with every request
    chat_about: str = ""            # what the Chat section says about it. Empty: it is not offered there
    can_think: bool = True          # False: Chat has no Think button for it
    keep_thinking_on: bool = False  # for a model that reads the whole conversation again when thinking is switched on or off
    code_chars: int = 0             # letters in the first prompt that it can handle as the coder. More goes to the second coder. 0: no limit
    comfort: int = 0                # tokens it works best with in other jobs than writing code. 0: all that fit
    reply_room: int = 4096          # tokens kept free for the reply
    always_thinks: bool = False     # it thinks even when it is told not to
    engine: str = ""                # "strata": another program runs it, see harness/strata.py. Empty: llama-server
    trial: bool = False             # being tried out: no job uses it and the window does not show it


@dataclass(frozen=True)
class PictureModel:
    key: str
    name: str
    files: tuple                     # (flag of sd-cli, file)
    steps: int
    needs_free_mb: int = 7000
    about: str = ""
    flags: tuple = ()
    makes: str = "picture"           # or "video"
    edit: str = "start"              # how it changes a picture. "start": it paints over it. "reference": it looks at it and does what you say (models made for editing). "": not at all
    strength: float = 0.8            # for "start": how much may change, from 0 to 1. MEASURED with 8 steps: at 0.6 the words did next to nothing, at 0.75 colours changed, at 0.88 day became night
    begins: str = "both"             # for videos: from "words", from a "picture", or "both"
    seconds: tuple = (2, 3, 5)       # for videos: the lengths to choose from
    fps: int = 16                    # for videos
    frame_step: int = 4              # for videos: the model wants a multiple of this, plus one

    def frames(self, seconds):
        return max(1, round(seconds * self.fps / self.frame_step)) * self.frame_step + 1

    def ready(self):
        return all(file.exists() for _, file in self.files)


# MEASURED: without this some models went on thinking in their answer, for five minutes, and no usable code came. With it 90 s. Others repeat such a sentence: leave wrap_up out for those
ENOUGH_SAID = "\n\nThat is enough thinking. I know what to do and write the answer now.\n"


def _build(kind, key, table):
    """A table of machine.toml as a Model or PictureModel. A field that does not exist is a typing mistake, so it is not skipped in silence."""
    table, light = dict(table), table.get("light")
    table.pop("light", None)
    table.pop("before", None)                           # the settings before tuning, see harness/shop.py
    if light and os.environ.get("AGENT_LIGHT"):         # for runs beside other programs: slower, but more memory stays free
        table |= light
    unknown = set(table) - {f.name for f in fields(kind)}
    if unknown:
        raise ValueError(f"unknown field {', '.join(sorted(unknown))}")
    for name in ("path", "mmproj", "program"):
        if table.get(name):
            table[name] = Path(_full(table[name]))
    if "flags" in table:
        table["flags"] = tuple(_full(f) for f in table["flags"])
    if "seconds" in table:
        table["seconds"] = tuple(table["seconds"])
    for name, known in (("makes", ("picture", "video")), ("edit", ("start", "reference", "")), ("begins", ("words", "picture", "both"))):
        if kind is PictureModel and table.get(name, known[0]) not in known:
            raise ValueError(f"{name} is “{table[name]}”, and can be {', '.join(k or 'empty' for k in known)}")
    if "files" in table:
        table["files"] = tuple((flag, Path(_full(file))) for flag, file in table["files"])
    if table.get("wrap_up") is True:
        table["wrap_up"] = ENOUGH_SAID
    return kind(key, **table)


def _all(kind, section):
    global PROBLEM
    made = {}
    for key, table in _MACHINE.get(section, {}).items():
        try:
            made[key] = _build(kind, key, table)
        except (TypeError, ValueError, AttributeError) as error:
            PROBLEM = PROBLEM or f"{MACHINE_FILE}, [{section}.{key}]: {error}"
    return made


MODELS = _all(Model, "models")
PRIVATE_MODELS = _all(Model, "private")                 # offered in private mode only (harness/private.py)
PICTURE_MODELS = _all(PictureModel, "pictures")



def put(key, table):
    """Links a model while the app runs. With no model linked before, the made-up ones hold the places until the next start."""
    if not NO_MODELS:
        MODELS[key] = _build(Model, key, table)
        REPLY_ROOM[key] = MODELS[key].reply_room


def put_picture(key, table):
    """Links a picture model while the app runs, and takes away the made-up one."""
    global PICTURES
    for old in [k for k, p in PICTURE_MODELS.items() if NO_MODELS and k not in linked().get("pictures", {})]:
        del PICTURE_MODELS[old]
    PICTURE_MODELS[key] = _build(PictureModel, key, table)
    if PICTURE_MODELS[key].makes == "picture" and (PICTURES not in PICTURE_MODELS or not PICTURE_MODELS[PICTURES].ready()):
        PICTURES = key


def drop_picture(key):
    global PICTURES
    PICTURE_MODELS.pop(key, None)
    if PICTURES == key:
        PICTURES = next((k for k, p in PICTURE_MODELS.items() if p.makes == "picture"), "")


def change(key, **settings):
    """Other settings for a linked model, from the next time that it is loaded."""
    group = PRIVATE_MODELS if key in PRIVATE_MODELS else MODELS
    settings.pop("before", None)
    if settings.get("program"):
        settings["program"] = Path(_full(settings["program"]))
    if key in group:
        group[key] = replace(group[key], **{**settings, "flags": tuple(settings.get("flags", group[key].flags))})


# ---------------------------------------------------------------- who does what
def chosen_roles():
    """The jobs that somebody gave to a model. The others follow the planner."""
    return {*_read(MACHINE_FILE).get("roles", {}), *linked().get("roles", {})}


def _role(name, usual, among=MODELS):
    global PROBLEM
    key = _ROLES.get(name) or usual
    if key and key not in among:
        PROBLEM = PROBLEM or f"{MACHINE_FILE}, [roles]: {name} is “{key}”, but no such model is linked."
        return usual if usual in among else ""
    return key


PLANNER = os.environ.get("AGENT_PLANNER") or _role("planner", next(iter(MODELS), ""))      # plans, asks, checks the work, looks at pictures. "" when no model is linked
HELPER = _role("helper", PLANNER)                       # small and quick: decides which questions are worth asking
CODER = os.environ.get("AGENT_CODER") or _role("coder", PLANNER)      # writes plan details, tests and code
_second = _role("second_coder", CODER)
SECOND_CODER = os.environ.get("AGENT_SECOND") or (_second if _second != CODER else _role("coder", PLANNER))      # takes over when a step keeps failing, or needs more room than the coder has
SECOND_CODER_FROM = int(os.environ.get("AGENT_SECOND_FROM") or _ROLES.get("second_coder_from", 4))      # the try from which the other one has a go
EYES = _ROLES.get("eyes", "")          # describes pictures for models that cannot see. Without it, the first one that can
PICTURES = _role("pictures", next((k for k, p in PICTURE_MODELS.items() if p.makes == "picture"), ""), {k: p for k, p in PICTURE_MODELS.items() if p.makes == "picture"})
REPLY_ROOM = {key: model.reply_room for key, model in MODELS.items()}

MODEL_LOAD_TIMEOUT = 180             # seconds
STRATA_LOAD_TIMEOUT = 3600           # at the first start it fetches its engine, prepares the model, and may measure it
MIN_FREE_MB = _LIMITS.get("min_free_mb", 300)           # a running model is stopped if less than this stays free for LOW_SECONDS
LOW_SECONDS = _LIMITS.get("low_seconds", 12)            # Windows often gets some memory back by itself
GPU_LIMIT_MB = _LIMITS.get("gpu_mb", 0)                 # what models may use of the graphics memory, for the gauge. 0: not known, no gauge
IMAGE_TIMEOUT = 1800                 # seconds
VIDEO_TIMEOUT = 3 * 3600

# ---------------------------------------------------------------- thinking
THINKING_BUDGETS = {"check_plan": 3500, "judge_test": 1600, "audit_tests": 2500, "review_code": 2200, "judge_old_test": 800, "judge_own_test": 1600, "fix_shared": 800, "look_check": 1000, "prove": 900}      # finding mistakes needs more: with 1,500 the planner missed wrong numbers it found with 3,500
# MEASURED with tests/exam.py: judge_test was right 12 of 12 times with 2,200 (89 s each) and with 1,300 (65 s). 1,600 leaves room for longer questions
# Said for the model when its thinking budget is used up in the middle of a sentence, so that it answers with what it has.
# Only for answers in JSON: MEASURED, a coder that may write anything said this sentence 200 times instead of a command
WRAP_UP = "\n\nThat is enough thinking. My answer, with what I worked out above:\n"
JUDGE_MANY_THINKING = 3000           # judging two or three failing tests in one call, instead of 1,600 for each


# ---------------------------------------------------------------- sandbox
@dataclass(frozen=True)
class Limits:
    memory_mb: int = 2048
    processes: int = 20
    seconds: int = 60
    written_mb: int = 1024           # total bytes a run may write to disk
    output_chars: int = 200_000      # captured output kept in memory


LIMITS = Limits()

# ---------------------------------------------------------------- jobs
MAX_STEPS = 500                      # the only hard stop
REVIEW_DEPTH = 4                     # the plan is reviewed again if it is deeper than this...
REVIEW_STEPS = 30                    # ...or longer than this, then at every doubling
MAX_QUESTION_ROUNDS = 3
MAX_PASSED_OVER = 5                  # times a waiting step may be skipped to avoid a reload
MAX_COMMANDS_PER_ATTEMPT = 40
SAME_ERROR_LIMIT = 3
PERSISTENCE = {"quick": 2, "normal": 5, "relentless": 0}      # 0 = until stopped
REPLAN_AFTER = {"quick": 2, "normal": 2, "relentless": 3}
MUTATIONS = 6                        # deliberate breakages tried per step

DEFAULT_SETTINGS = {
    "persistence": "normal",
    "thinking": True,
    "web": False,
    "news": "",                      # the version whose news were shown
    "background": False,             # goes on without a window while there are planned tasks
    "theme": "dark",
    "picked": False,                 # has somebody new chosen between the two views?
    "share_told": False,             # does somebody not want to hear that the graphics chip could have more memory?
    "search_told": False,            # was it said that a search service sees the words?
    "simple": False,                 # the short view: no Agent and no technical settings. New people start with it (main.py)
    "eyes": "",                      # the model that describes pictures for those that cannot see; "" is the usual one
    "toys": True,                    # a toy to play with while a chat waits, or else the squirrel
    "step_seconds": LIMITS.seconds,
    "memory_mb": LIMITS.memory_mb,
    "notes": True,                   # leave a map, a log and short descriptions in the project
    "sync_pictures": False,          # pictures go straight to the other computers of the user, over the server of Curlicue (harness/direct.py)
    "anywhere": False,               # Ctrl+C twice in any program brings the text here (harness/anywhere.py)
    "updates": True,                 # look for new versions of the app
    "toured": False,                 # the tour was seen, so it does not open by itself any more
    "projects": [],                  # extra folders: {"path": ..., "mode": "edit" | "read"}
}

for _folder in (DATA_DIR, JOBS_DIR, SNAPSHOTS_DIR, CHATS_DIR, SANDBOX_DIR, LOGS_DIR, PROJECTS_DIR):
    _folder.mkdir(parents=True, exist_ok=True)
