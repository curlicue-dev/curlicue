# Curlicue

Your own AI, on your own Windows PC. Chat, make pictures, and let an agent plan, write and test small projects, all with models that run on your computer.

It brings no models with it. You link your own, and your chats and pictures never leave your computer, unless you set up sync.

## What is in it

| Section | What it does |
|---|---|
| **Chat** | Conversations saved on your computer. Edit any message, switch models halfway, attach pictures, PDF, Office files, code or sound, talk and be answered aloud, branch, search, export |
| **Tools in Chat** | Switches for what the model may make: pages and small apps beside the chat, recipes that scale, with a view for cooking step by step and timers that Windows tells you about, quizzes and flash cards, charts, live sums, checklists, Python that runs in the sandbox. All off at first, so they take no space in a conversation |
| **Image** | Make pictures in three shapes and sizes, change one (all of it, or only the part you paint over), and make short videos from words or from a picture |
| **Agent** | You describe a program or web page. It asks what it needs to know, shows you a plan, writes tests, writes the code and fixes it until the tests pass. It can also change a project you already have, and undo everything |
| **Toys** | 78 little things to play with, also while you wait |
| **Models** | Find models on Hugging Face and download them, or link files you have. It says what fits on your computer, tests a model, asks what it knows, lets it solve small programs in up to five languages, compares models, writes a report, and tunes one: it tries every llama.cpp build you have, helpers that guess ahead and other settings, in a short, medium or long run |

**Private mode** is a switch in the corner of Chat and Image. It works with every model. Nothing is saved or logged, your memory and instructions stay out of it, and leaving wipes it. Windows' own swap file is out of its reach.

## Install

You need Windows 11, [Git](https://git-scm.com/download/win) and [Python 3.13](https://www.python.org/downloads/windows/).

```
git clone -b stable https://github.com/curlicue-dev/curlicue.git
cd curlicue
py -3.13 install.py
```

The installer sets up the app and downloads [llama.cpp](https://github.com/ggml-org/llama.cpp), which runs the models. Afterwards Curlicue is in the Start menu.

## Getting started

1. Open **Models**, search for one, and choose the size marked "Best for this computer".
2. Press **Tune** to find the fastest settings for your hardware.
3. Start a chat.

To look around without a model, choose **Agent > Watch a demo**.

Pictures, voice, other folders and graphics cards are covered in the [setup guide](docs/SETUP.md).

## The same chats on two computers

**Settings > Sync** keeps chats, pictures, memory and instructions the same on all your computers, through a private git repository of your own. Make an empty private one and paste its address on each computer. Curlicue refuses a repository that anybody can read. Private mode, jobs and settings are never sent, and a chat with the lock stays where it is. A chat that was changed on two computers at once is kept twice. What was deleted elsewhere stays in `sync/removed` in the data folder for 30 days.

## New versions

A copy that was cloned with git updates itself from the branch `stable`. It downloads a new version, starts it out of sight to see that it works, and installs it the next time you open the app. A version that does not start is skipped. Files you changed yourself are never touched. The switch for this is in the settings.

## Good to know

- One model is loaded at a time. A job of the agent can take from 20 minutes to a few hours, depending on your computer.
- What goes online: the look for new versions (it can be switched off), sync if you set it up, the Models section when you search or download, and two switches that start off: Search in Chat, and web access for the agent.
- Finished work can still have mistakes. Try it out, and read code before you run it outside the app.

## Safety

Scripts that a model writes run in a Windows AppContainer with a Job Object. They can only open the project folder, have no network, and have limits on time, memory and disk. Web pages open in a separate browser with an empty profile and no internet. `python tests/run_all.py escape` tries to break out in many ways; every attempt must fail. A bug in Windows itself could still let something out.

## Tests

```
.venv\Scripts\python tests\run_all.py              everything, side by side
.venv\Scripts\python tests\run_all.py private      only tests with this word in the name
```

They use made-up models, so they do not need yours. Some need the extra programs from the setup guide.

## Licence

Not chosen yet. Until there is a licence here, all rights are reserved.

`ui/pdf` holds [PDF.js](https://github.com/mozilla/pdf.js) by Mozilla under the Apache License 2.0. Its licence files are in that folder.
