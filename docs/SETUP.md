# Setting up Curlicue

The [README](../README.md#install) has the short way: `install.py` does the parts marked with a star here. This is for everything else.

What belongs to your computer is kept in two files next to `config.py`, and git ignores both: `linked.json`, which the Models section writes, and `machine.toml`, which only you write. You need the second one only for other folders, picture models, voices and special flags.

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
| Chat and the agent * | [llama.cpp](https://github.com/ggml-org/llama.cpp/releases): the Windows build for your graphics card (Vulkan works on most, CUDA for NVIDIA, ROCm for AMD) | `llama.cpp\llama-server.exe` |
| Pictures | [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/releases) | `stable-diffusion.cpp\sd-cli.exe` |
| The agent running Python * | A separate copy of Python 3.13 that the sandbox may read | `python313\python.exe` |
| The agent's undo | [Git](https://git-scm.com/download/win), installed as usual | `C:\Program Files\Git` |
| Speech to text | [whisper.cpp](https://github.com/ggml-org/whisper.cpp/releases) | `whisper.cpp\Release\whisper-cli.exe` |
| Text to speech | [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) for Python, version 1.13 | `speech\engine` |

### Which build of llama.cpp

`install.py` takes the Vulkan build, which works on nearly every card. The one from the maker of the card can be faster, so try both with the same model: `py -3.13 install.py --amd` (newer Radeon cards) or `--nvidia`. It only downloads into an empty place, so first give the old folder another name, such as `llama.cpp-vulkan`. The faster one stays as `llama.cpp`.

### Two graphics chips

Many processors have a small graphics chip of their own beside the real card. llama.cpp may then spread a model over both, which is slow. `install.py` lists what it sees. To let models use only one, take its number from that list and run, for example for `Vulkan0`:

```
setx GGML_VK_VISIBLE_DEVICES 0
```

For the ROCm build that is `setx HIP_VISIBLE_DEVICES 0`. Then open Curlicue again. Task Manager > Performance shows which chip fills up when a model loads.

## 3. Link your models

Open **Models** in the app. Search, pick the size marked “Best for this computer”, and it is downloaded, checked and linked. Files you already have can be linked there too. Then press **Test**, and **Tune** to find the fastest settings. Tuning changes nothing until you press **Use them**, and you can undo it.

By hand, for everything the window does not offer:

1. Copy `profiles\example.toml` to `machine.toml`.
2. Take out the models you do not have and fill in your own. A chat model is a GGUF file, and only `name`, `path` and `context` are required.
3. Under `[roles]`, say who does what. One model may do everything.
4. Start the app. If something in the file is wrong, it says what and where.

The planner looks at screenshots of the pages it makes, so give that job to a model that can see pictures, with its `mmproj` file. In Chat, a model that can see also describes pictures for one that cannot. The first one linked does it, unless you name another with `eyes` under `[roles]` or beside the picture.

### Changing pictures, and videos

Every picture and video model is a `[pictures.…]` table in `machine.toml`; `profiles/example.toml` has one of each to copy. The files go to `sd-cli` of stable-diffusion.cpp, so any model that it can run works. Its own documentation says which files and flags a model needs.

- **Changing pictures** works with every picture model: it paints over the picture. A model that was made for editing, which does what you ask (“make it night”), gets `edit = "reference"`.
- **Videos** need `makes = "video"`. Set `begins` to what the model can start from, `fps` to its usual speed, and `frame_step` to 8 if it wants a multiple of 8 frames plus one. Start with the smallest size and the shortest length. If memory runs out, use a smaller file for the model, or add `--offload-to-cpu` to `flags`.
- When something fails, the full output is in `harness-data/logs/image.log`.

Videos stay on the computer that made them: they are too large for sync.

## 4. Make it fast by hand

**Tune** in the Models section does most of this, in a short, medium or long run. It also compares every llama.cpp build in your `apps` folder (each in a folder of its own, such as Vulkan beside ROCm, CUDA or SYCL), because the same model can be much faster with another one. Plug a laptop in first. By hand: start with `flags = ["-ngl", "all", "-np", "1"]`, which puts the whole model on the graphics card. Then measure:

| Command | What it shows |
|---|---|
| `python tests/quick_check.py <key>` | Does it load, make sense, and how fast is it? About two minutes |
| `python tests/flag_trial.py <key> "name: flags" ...` | Compares sets of flags |
| `python tests/memory_trial.py` | Does it survive many long conversations? Run it after every change |

What usually helps: a newer llama.cpp, guessing ahead with a small helper model (`--spec-type`, `--spec-draft-model`), and `-ctk q8_0 -ctv q8_0` for more context in the same memory. When a speed suddenly jumps, read the text too: a model that repeats itself is very fast.

## 5. A shortcut *

`.venv\Scripts\python -m harness.taskbar` puts Curlicue in the Start menu again.
