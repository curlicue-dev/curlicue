<p align="center">
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="docs/art/banner-light.gif">
    <img src="docs/art/banner-dark.gif" width="880" alt="Curlicue: your own AI, on your own PC. A squirrel is drawn in one line that starts as the curl of its tail, and tosses its nut.">
  </picture>
</p>

<p align="center">
  <b>Chat, make pictures, and let an agent plan, write and test small projects.</b><br>
  All with models that run on your own Windows PC. No account, no subscription, no cloud.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-10_|_11-765e30?style=flat-square&labelColor=262522" alt="Windows 10 and 11">
  <img src="https://img.shields.io/badge/runs-offline-765e30?style=flat-square&labelColor=262522" alt="Runs offline">
  <img src="https://img.shields.io/badge/tracking-none-765e30?style=flat-square&labelColor=262522" alt="No tracking">
  <img src="https://img.shields.io/badge/packages_needed-0-765e30?style=flat-square&labelColor=262522" alt="No packages needed">
</p>

<p align="center">
  <a href="#install"><b>Install</b></a> &nbsp;·&nbsp; <a href="#first-steps">First steps</a> &nbsp;·&nbsp; <a href="#what-is-in-it">What is in it</a> &nbsp;·&nbsp; <a href="docs/SETUP.md">Setup guide</a>
</p>

<img src="docs/art/chat.png" alt="A chat about tides, with a chart that the model drew">

<table>
  <tr>
    <td width="33%"><img src="docs/art/cooking.png" alt="The cooking view of a recipe, with a timer"><br><b>Recipes you cook from</b>, step by step, with timers</td>
    <td width="33%"><img src="docs/art/agent.png" alt="The agent working on a Snake game"><br><b>An agent</b> that plans, writes tests, and codes until they pass</td>
    <td width="33%"><img src="docs/art/toys.png" alt="A toy with balls and rings"><br><b>104 toys</b> for while you wait</td>
  </tr>
</table>

Your chats and pictures never leave your computer, unless you set up sync between your own computers or let a connector have something. Curlicue comes without models: it helps you choose and download them.

## What is in it

| Section | What it does |
|---|---|
| **Chat** | Conversations saved on your computer. Edit any message, switch models halfway, attach pictures, PDF, Office files, code or sound, talk and be answered aloud, branch, search, export |
| **Tools in Chat** | Switches for what the model may make: pages and small apps beside the chat, recipes that scale, with a view for cooking step by step and timers that Windows tells you about, quizzes and flash cards, charts, live sums, checklists, maps with the places you talk about, Python that runs in the sandbox. All off at first, so they take no space in a conversation |
| **Connectors** | Tools of other services and programs, through [MCP](https://modelcontextprotocol.io): pick one from the list, or add your own by its address or as a program on your computer. You are asked before a tool is used, and see what it sends |
| **Image** | Make pictures in three shapes and sizes, change one (all of it, or only the part you paint over), and make short videos from words or from a picture |
| **Agent** | You describe a program or web page. It asks what it needs to know, shows you a plan, writes tests, writes the code and fixes it until the tests pass. It can also change a project you already have, and undo everything |
| **Code** | A side of the Agent section for code that you have already: choose a folder, say what to change, mend or build, and a model does it step by step with [opencode](https://opencode.ai) as its engine. Each change to a file can be undone, and commands are asked about first. **Test** gives your models 12 small projects and scores them. |
| **Tasks** | A side of the Agent section: a model does something at a set time and tells you what came of it, such as the morning news, a page to watch, or a price to write down each day. You choose per task whether it may search the web, read pages in a hidden browser, press and fill in there, keep files, or use your connectors. Tasks run while Curlicue is open, or in the background if you switch that on, and the computer must be awake. |
| **Computer** | A side of the Agent section: say what should happen on this computer, and a model does it step by step: finding, reading, sorting and changing files, running commands, opening programs and pages, searching the web, and looking at the screen if it can see. It asks before it changes anything outside of its own folder, shows what it wants to do first, and changes to files can be undone. **Test** gives your models 16 jobs from easy to hard and scores them, so you can see which one suits it. |
| **Toys** | 104 little things to play with, also while you wait |
| **Models** | **Find my best model** gets one that suits your computer, makes it as fast as it can be while you are away, and with several of them finds out which is best for what. Or choose yourself: Curlicue suggests models that fit, or finds others on Hugging Face, and downloads them one after another. Picture and video models too: one press fetches everything that they need. **Set it up** does the rest in one press: it fetches a predictor (a tiny model that guesses the next words) if there is one, finds the fastest settings by measuring them, and tests the result. For who wants to know more: tests of knowledge and coding, a comparison, a report, and longer tuning |

**Private mode** is a switch in the corner of Chat and Image. It works with every model. Nothing is saved or logged, your memory and instructions stay out of it, and leaving wipes it. Windows' own swap file is out of its reach.

## Install

**The easy way.** Get `Curlicue-…-windows.zip` from [Releases](../../releases/latest), unpack it, and open **Install Curlicue**. It brings everything it needs, except a model. The file is not signed, so Windows may ask whether you trust it: "More info", then "Run anyway".

**With Git**, if you want to change the code. You need Windows 10 or 11, [Git](https://git-scm.com/download/win) and [Python 3.13](https://www.python.org/downloads/windows/):

```
git clone -b stable https://github.com/curlicue-dev/curlicue.git
cd curlicue
py -3.13 install.py
```

Both download [llama.cpp](https://github.com/ggml-org/llama.cpp), which runs the models. Afterwards Curlicue is in the Start menu.

## First steps

1. The first time, Curlicue looks at your graphics card and suggests a model that fits. Press **Download**.
2. While it loads, take the short tour.
3. Press **Start chatting**.

New copies start with the **Simple view**: switch it off in the corner to get Agent, tests and all settings. While you are away from the computer, Curlicue then finds the fastest settings for it by itself. **Models** shows what it found. To look around without a model, choose **Agent > Watch a demo**.

| Memory of the graphics card | What to expect |
|---|---|
| 4 to 6 GB | A small, quick model for short questions |
| 8 to 12 GB | A good all-rounder for chat, writing and pictures you show it |
| 16 GB | A bigger one that is still quick, or a strong one for code |
| 24 GB and more | Big, recent models, with room for long conversations |

A laptop without a card of its own shares the computer's memory: with 16 GB, count on about 9 GB for a model.

Pictures, voice, other folders and several graphics cards are covered in the [setup guide](docs/SETUP.md).

## The same chats on two computers

**Settings > Sync** keeps chats, pictures, memory and instructions the same on all your computers, through a private git repository of your own. Make an empty private one and paste its address on each computer. Curlicue refuses a repository that anybody can read. It also sends one small file about each computer: its chip, its memory and how its models did in the tests, so that **Models** can show your computers beside each other. Private mode, jobs and settings are never sent, and a chat with the lock stays where it is. A chat that was changed on two computers at once is kept twice. What was deleted elsewhere stays in `sync/removed` in the data folder for 30 days. The full answers of the model tests go there only when you press "Send full answers to my sync".

## New versions

To remove a copy from the zip: Windows Settings, Apps, Curlicue, Uninstall. Your chats, pictures and models stay until you delete their folder.

Curlicue updates itself: a copy from the zip takes the newest [release](../../releases/latest), a copy that was cloned with git follows the branch `stable`. It downloads a new version, starts it out of sight to see that it works, and installs it the next time you open the app. A version that does not start is skipped. Files you changed yourself are never touched. The switch for this is in the settings.

## Good to know

- One model is loaded at a time. A job of the agent can take from 20 minutes to a few hours, depending on your computer.
- What goes online: the look for new versions (it can be switched off), sync if you set it up, the Models section, which asks Hugging Face for its list when you open it, and when you search, download, or set up a model (Hugging Face, and GitHub for the program that draws), the questions of an official test when you start one (GitHub), what others measured when you press that (Hugging Face), and two switches that start off: Search in Chat, and web access for the agent. Search words then go to [Parallel](https://parallel.ai) or, if that does not answer, [Exa](https://exa.ai), which are free and need no account. If both are down, to Bing and Google news, Wikipedia or Stack Overflow.
- Two tools in Chat go online as well, only when you switched them on. **Maps** sends the names of the places on a map to [Photon](https://photon.komoot.io) or [Nominatim](https://nominatim.org), and gets the map from [OpenFreeMap](https://openfreemap.org) and the satellite pictures from [EOX](https://s2maps.eu). **Connectors** send to a service what the question on your screen shows. Their keys and sign-ins are locked with your Windows account and are never synced.
- **Tasks** go online only as far as you allowed for each one. Search works as in Chat. The hidden browser opens the sites themselves, over https only, with an empty profile: no sign-ins and no history. It cannot reach your home network, downloads nothing, and never fills in passwords or cards. Nobody checks what a task presses, so allow that only for pages you trust.
- **Code** uses opencode, which Curlicue downloads from its makers on GitHub when you press Install. It works with your own rights, outside the sandbox. Your code stays on this computer: the model runs here, and the engine's own online functions are switched off. A web page is opened, and a command is run, only when you allow it, and a command can do anything that you could do yourself. Settings and plugins of opencode that lie in a project are not used.
- **Computer** works with your own rights on your real files, outside the sandbox. It goes online when it searches the web or opens a page, and a command that you allow can do anything that you could do yourself. It asks first, but it cannot judge whether a command is wise: read what you allow.
- **Phone** (a trial, off until you switch it on in Settings) lets you chat and make pictures from your phone. This PC then keeps a connection to a small server of Curlicue, `cloud/worker.js`, which runs at Cloudflare. All that passes there is locked with a key that is only in the link, so the server can pass it on but not read it, and it does not keep it. It does see that a PC and a phone are connected, when, and from which internet address. Whoever has the link can read your chats, write in them, and see your pictures. You can send it photos, which the phone makes smaller first. The phone can chat, make and see the pictures of the Image section, and see the names of what this PC is busy with: it reaches no other files, no tools and no settings, and private mode is not shown there.
- A download that broke off, because you closed the app or lost the connection, goes on by itself.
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

[Apache License 2.0](LICENSE). You may use, change and share Curlicue, also in things you sell. If you pass it on, keep the licence and the credit in [NOTICE](NOTICE), and say which files you changed.

`ui/pdf` holds [PDF.js](https://github.com/mozilla/pdf.js) by Mozilla under the Apache License 2.0. Its licence files are in that folder. `ui/maplibre` holds [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js), under the BSD 3-Clause License in that folder.
