# Setting up Curlicue

The [README](../README.md#install) has the short way: `install.py` does the parts marked with a star here. This is for everything else.

What belongs to your computer is kept in two files next to `config.py`, and git ignores both: `linked.json`, which the Models section writes, and `machine.toml`, which only you write. You need the second one only for other folders, other picture models, videos, voices and special flags.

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

Neither speech to text nor text to speech needs setup by hand: press the microphone or the speaker in Chat, and Curlicue fetches the program and its model.

**Find my best model** can fetch the build for your graphics card beside the Vulkan one: tick it before you start. It lies in `apps\llama.cpp-cuda`, `-hip` or `-sycl`, and goes again if no model is faster with it. A build that you unpack into a folder of its own in `apps` takes part too, and is never removed.

### Strata, a second engine (a trial)

[Strata](https://github.com/Niko1221/Strata) is another program that runs models. It is made for models with experts that are bigger than the memory of the graphics card, and knows only some kinds of models. It does not come with Curlicue.

1. Open Curlicue, **Models**, choose **Advanced** in the corner, and press **Install Strata**. It says what it fetches first. If you installed Strata's Terminal version yourself, Curlicue uses that one.
2. Open **Details** of a model, and press **Try it with Strata**. The same file is then linked a second time.
3. Press **Test it**, then look at **Compare them**. The first start can take many minutes, because Strata fetches its engine for your graphics card then (0.1 to 1.3 GB) and prepares the model.

**Find my best model** can do all of this by itself: tick Strata before you start.

In a terminal, with Curlicue closed, `py -3.13 tools/bench.py` lists the linked models, and `py -3.13 tools/bench.py KEY KEY-strata --times 3` tests the two in turns.

Keep the one that is better on your computer, and unlink the other. Strata finds its own settings, so Tune is not offered for it, and it is not offered in private mode. Curlicue keeps its own updates switched off while it runs it, and leaves a Strata that you started yourself alone. The agent works with it too, but without the rules that hold a model to its commands, so it may need more tries.

### Which build of llama.cpp

`install.py` takes the Vulkan build, which works on nearly every card. The one from the maker of the card can be faster, so try both with the same model: `py -3.13 install.py --amd` (newer Radeon cards) or `--nvidia`. It only downloads into an empty place, so first give the old folder another name, such as `llama.cpp-vulkan`. The faster one stays as `llama.cpp`.

### Two graphics chips

Many processors have a small graphics chip of their own beside the real card. llama.cpp may then spread a model over both, which is slow. `install.py` lists what it sees. To let models use only one, take its number from that list and run, for example for `Vulkan0`:

```
setx GGML_VK_VISIBLE_DEVICES 0
```

For the ROCm build that is `setx HIP_VISIBLE_DEVICES 0`. Then open Curlicue again. Task Manager > Performance shows which chip fills up when a model loads.

## 3. Link your models

Open **Models** in the app. Take one of the suggestions, or search: the size that suits your computer is chosen already. It is downloaded, checked and linked. A download that was broken off stays in the list, and **Go on** continues where it stopped. Files you already have can be added there too.

Then press **Set it up**. It fetches a predictor if the maker offers one, tries a few settings, keeps the fastest and tests the model. You can undo that under **Details**. **Tests > Look for faster settings** is the thorough version, and there nothing changes until you press **Use them**.

By hand, for everything the window does not offer:

1. Copy `profiles\example.toml` to `machine.toml`.
2. Take out the models you do not have and fill in your own. A chat model is a GGUF file, and only `name`, `path` and `context` are required.
3. Under `[roles]`, say who does what. One model may do everything.
4. Start the app. If something in the file is wrong, it says what and where.

The planner looks at screenshots of the pages it makes, so give that job to a model that can see pictures, with its `mmproj` file. In Chat, a model that can see also describes pictures for one that cannot. The first one linked does it, unless you name another with `eyes` under `[roles]` or beside the picture.

### Pictures

Open **Models > For pictures** and press **Download**. That fetches the model, its parts and `sd-cli`, and links it: the Image section can use it at once. The sizes come from `profiles/starters.json`.

### Other picture models, and videos

Any other picture or video model is a `[pictures.…]` table in `machine.toml`; `profiles/example.toml` has one of each to copy. The files go to `sd-cli` of stable-diffusion.cpp, so any model that it can run works. Its own documentation says which files and flags a model needs.

- **Changing pictures** works with every picture model: it paints over the picture. A model that was made for editing, which does what you ask (“make it night”), gets `edit = "reference"`.
- **Videos** need `makes = "video"`. Set `begins` to what the model can start from, `fps` to its usual speed, and `frame_step` to 8 if it wants a multiple of 8 frames plus one. Start with the smallest size and the shortest length. If memory runs out, use a smaller file for the model, or add `--offload-to-cpu` to `flags`.
- When something fails, the full output is in `harness-data/logs/image.log`.

Videos stay on the computer that made them: they are too large for sync.

## 4. Make it fast by hand

**Tests > Look for faster settings** in the Models section does most of this, in a short, medium or long run. It also compares every llama.cpp build in your `apps` folder (each in a folder of its own, such as Vulkan beside ROCm, CUDA or SYCL), because the same model can be much faster with another one. Plug a laptop in first. By hand: start with `flags = ["-ngl", "all", "-np", "1"]`, which puts the whole model on the graphics card. Then measure:

| Command | What it shows |
|---|---|
| `python tests/quick_check.py <key>` | Does it load, make sense, and how fast is it? About two minutes |
| `python tests/flag_trial.py <key> "name: flags" ...` | Compares sets of flags |
| `python tests/memory_trial.py` | Does it survive many long conversations? Run it after every change |

A model with experts (a mixture of experts) may be bigger than the memory of your graphics card: the test then tries to leave 2 or 3 GB of the card free (`--fit-target`) and to read in bigger pieces (`-ub`), and in a longer test also how many layers leave their experts with the processor (`-ncmoe`). On the card where this was measured, leaving room made seven such models write 1.3 to 2.2 times as fast. A model without experts has to fit the card completely, or it is slow whatever the settings. At the end the file runs once more in llama.cpp as it comes, with nothing set but the length of the conversation, and the result says how many times as fast the chosen settings are. What usually helps: a newer llama.cpp, guessing ahead with a predictor, a small helper model (`--spec-type`, `--spec-draft-model`), and `-ctk q8_0 -ctv q8_0` for more context in the same memory. When a speed suddenly jumps, read the text too: a model that repeats itself is very fast.

## 5. Connectors

**Settings > Connectors**, or **Tools > Connectors** in a chat. Press one of the list, or **Add your own**:

- **On the web**: the address of an MCP server (Streamable HTTP), such as `https://example.com/mcp`. Leave the key empty if it has none or if you sign in: Curlicue then opens your browser. `http://` works only for this computer and your own network.
- **A program on this computer**: the command that starts it, as in a terminal, such as `npx -y some-mcp-server` or `py C:\tools\my_server.py`, and its settings as `NAME=value`. It runs with your own rights, outside the sandbox.

Then switch it on under **Tools** in a chat. Every tool takes some room in the conversation: switch off those you do not need. Small models handle a few tools better than many. The model must know how to call tools; most recent ones do.

## 6. The Computer side

**Agent > Computer** lets a model work on this computer. There is nothing to install.

- **Models**: it needs one that can use tools, with a context of at least 12,288 tokens. Press the name of the model under the text box to choose, and to test which one is best at it. Tune the model under **Models** for more context.
- **What it asks**: reading and looking go by themselves. Changing files outside of its own folder, running commands and opening things wait for your yes. You can allow the same for the rest of a chat, or say no and what it should do instead.
- **Where things are**: its own folder is `computer` in your home folder, and the chats are in `computer` of the data folder. They stay on this computer and are never synced.
- **Undo**: every change to a file has an Undo button. Commands cannot be undone.
- **OpenClaw**, which earlier versions installed here, is not needed any more. The list of models has a button that removes its program.

## 7. A shortcut *

`.venv\Scripts\python -m harness.taskbar` puts Curlicue in the Start menu again.
