# Curlicue

Your own AI, on your own Windows PC. Chat, make pictures, and let an agent plan, write and test small projects, all with models that run on your computer.

It brings no models with it. You link your own, and your chats and pictures never leave your computer, unless you set up sync.

## What is in it

| Section | What it does |
|---|---|
| **Chat** | Conversations saved on your computer. Edit any message, switch models halfway, attach pictures and text files, talk and be answered aloud, branch, search, export |
| **Image** | Pictures in three shapes and three sizes |
| **Agent** | You describe a program or web page. It asks what it needs to know, shows you a plan, writes tests, writes the code and fixes it until the tests pass. It can also change a project you already have, and undo everything |
| **Toys** | 78 little things to play with, also while you wait |
| **Models** | Find models on Hugging Face and download them, or link files you have. It says what fits on your computer, tests a model, and tunes it: it tries helpers that guess ahead and other settings, and keeps what is really faster |

**Private mode** is a switch in the corner of Chat and Image. It works with every model. Nothing is saved or logged, your memory and instructions stay out of it, and leaving wipes it. Windows' own swap file is out of its reach.

## Start

You need Windows (it is made and tested on Windows 11), Microsoft Edge and Python 3.13. There are no packages to install.

```
py -3.13 -m venv .venv
.venv\Scripts\python main.py
```

It opens without any models, so you can look around: **Agent > Watch a demo** plays a scripted model through the real engine. Then open **Models** to get one. [docs/SETUP.md](docs/SETUP.md) says which programs go where.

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
