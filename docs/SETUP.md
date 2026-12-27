# Setting up Curlicue

Everything about your computer goes in one file, `machine.toml`, next to `config.py`. Git ignores it, so your models and folders stay private.

## 1. A folder for everything

By default that is `C:\AI`. Another place: set `home` under `[folders]`.

| Folder | What goes there |
|---|---|
| `apps` | The programs below |
| `models` | Your model files |
| `projects`, `pictures`, `harness-data` | Made by the app |

## 2. Programs

Only the first one is needed for chatting. If something is missing, that part of the app says so and the rest works.

| For | Program | Usual place in `apps` |
|---|---|---|
| Chat and the agent | [llama.cpp](https://github.com/ggml-org/llama.cpp/releases): the Windows build for your graphics card (Vulkan works on most, CUDA for NVIDIA, HIP for AMD) | `llama.cpp\llama-server.exe` |
| Pictures | [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/releases) | `stable-diffusion.cpp\sd-cli.exe` |
| The agent running Python | A separate copy of Python 3.13 that the sandbox may read | `python313\python.exe` |
| The agent's undo | [Git](https://git-scm.com/download/win), installed as usual | `C:\Program Files\Git` |
| Speech to text | [whisper.cpp](https://github.com/ggml-org/whisper.cpp/releases) | `whisper.cpp\Release\whisper-cli.exe` |
| Text to speech | [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) for Python, version 1.13 | `speech\engine` |

## 3. Link your models

1. Copy `profiles\example.toml` to `machine.toml`.
2. Take out the models you do not have and fill in your own. A chat model is a GGUF file, and only `name`, `path` and `context` are required.
3. Under `[roles]`, say who does what. One model may do everything.
4. Start the app. If something in the file is wrong, it says what and where.

The planner looks at screenshots of the pages it makes, so give that job to a model that can see pictures, with its `mmproj` file.

## 4. Make it fast

Start with `flags = ["-ngl", "all", "-np", "1"]`, which puts the whole model on the graphics card. Then measure:

| Command | What it shows |
|---|---|
| `python tests/quick_check.py <key>` | Does it load, make sense, and how fast is it? About two minutes |
| `python tests/flag_trial.py <key> "name: flags" ...` | Compares sets of flags |
| `python tests/memory_trial.py` | Does it survive many long conversations? Run it after every change |

What usually helps: a newer llama.cpp, guessing ahead with a small helper model (`--spec-type`, `--spec-draft-model`), and `-ctk q8_0 -ctv q8_0` for more context in the same memory. When a speed suddenly jumps, read the text too: a model that repeats itself is very fast.

## 5. A shortcut

`.venv\Scripts\python -m harness.taskbar` makes `Curlicue.lnk` in your home folder. You can pin it to the taskbar.
