# Curlicue

Your own AI, on your own Windows PC. Chat, make pictures, and let an agent plan, write and test small projects, all with models that run on your computer.

It brings no models with it. You link your own, and the app never sends anything out unless you switch that on.

## What is in it

| Section | What it does |
|---|---|
| **Chat** | Conversations saved on your computer. Edit any message, switch models halfway, attach pictures and text files, talk and be answered aloud, branch, search, export |
| **Image** | Pictures in three shapes and three sizes |
| **Agent** | You describe a program or web page. It asks what it needs to know, shows you a plan, writes tests, writes the code and fixes it until the tests pass. It can also change a project you already have, and undo everything |
| **Toys** | 78 little things to play with, also while you wait |

**Private mode** is a switch in the corner of Chat and Image. It works with every model. Nothing is saved or logged, your memory and instructions stay out of it, and leaving wipes it. Windows' own swap file is out of its reach.

## Start

You need Windows (it is made and tested on Windows 11), Microsoft Edge and Python 3.13. There are no packages to install.

```
py -3.13 -m venv .venv
.venv\Scripts\python main.py
```

It opens without any models, so you can look around: **Agent > Watch a demo** plays a scripted model through the real engine. To link your models, see [docs/SETUP.md](docs/SETUP.md).

## Good to know

- One model is loaded at a time. A job of the agent can take from 20 minutes to a few hours, depending on your computer.
- Two switches go online, and both start off: Search in Chat, and web access for the agent.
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
