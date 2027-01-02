<p align="center">
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="docs/art/banner-light.gif">
    <img src="docs/art/banner-dark.gif" width="880" alt="Curlicue: your own AI, on your own PC. A squirrel is drawn in one line that starts as the curl of its tail, and tosses its nut.">
  </picture>
</p>

<p align="center">
  <b>Your own AI, on your own PC. 100% private: your chats stay there, and nobody else can read them.</b><br>
  You press one button. Curlicue finds the best model for your computer, makes it fast, and you start talking.
</p>

<p align="center">
  <a href="../../releases/latest"><img src="https://img.shields.io/badge/Download_for_Windows-d9c7a3?style=for-the-badge" alt="Download for Windows" height="40"></a><br>
  <a href="https://curlicue.dev">curlicue.dev</a>
</p>

<p align="center">
  Free forever &nbsp;·&nbsp; Windows 10 and 11 &nbsp;·&nbsp; No account &nbsp;·&nbsp; No tracking &nbsp;·&nbsp; Works without internet
</p>

<img src="docs/art/chat.png" alt="A chat about tides, with a chart that the model drew">

<table>
  <tr>
    <td width="33%"><img src="docs/art/cooking.png" alt="The cooking view of a recipe, with a timer"><br><b>Recipes you cook from</b>, step by step, with timers</td>
    <td width="33%"><img src="docs/art/agent.png" alt="The agent working on a Snake game"><br><b>An agent</b> that plans, writes tests, and codes until they pass</td>
    <td width="33%"><img src="docs/art/toys.png" alt="A toy with balls and rings"><br><b>Over 100 toys</b> for while you wait</td>
  </tr>
</table>

Your chats and pictures never leave your computer, unless you set up sync between your own computers, use Curlicue from your phone, or let a connector have something. Curlicue comes without models: it helps you choose and download them.

**No data centre, no cooling water.** Cooling the data centres of the world took about 222 billion litres of water in 2025, and may take up to 644 billion in 2030 if none is saved, as [Rystad Energy](https://www.rystadenergy.com/news/data-center-water-consumption-could-triple-by-2030) estimates. Those 222 billion litres are enough drinking water for 200 million people for a year, at 3 litres a day. Your answers need none of it: they come from the PC that you already have.

## Install

1. Get `Curlicue-…-windows.zip` from [Releases](../../releases/latest).
2. Right-click it, **Extract All**, then open **Install Curlicue** in the new folder.
3. Windows will warn you, because we have not paid for a signature yet: **More info**, then **Run anyway**.

It brings everything it needs, except a model. That comes with your first click in the app.

After each release, GitHub builds the zip once more from the public source, and checks that yours holds exactly the same files. The results are under [Actions](../../actions/workflows/same.yml).

<details>
<summary>With Git instead, if you want to change the code</summary>

You need Windows 10 or 11, [Git](https://git-scm.com/download/win) and [Python 3.13](https://www.python.org/downloads/windows/):

```
git clone -b stable https://github.com/curlicue-dev/curlicue.git
cd curlicue
py -3.13 install.py
```

</details>

Both ways download [llama.cpp](https://github.com/ggml-org/llama.cpp), which runs the models. Afterwards Curlicue is in the Start menu.

## First steps

1. The first time, Curlicue looks at your graphics card and suggests a model that fits. Press **Set it up**. Do you have models from LM Studio or Ollama already? Most of them are offered too, and used where they are.
2. While it loads, take the short tour.
3. Press **Start chatting**.

New copies start with **Simple**. Choose **Advanced** in the corner to get Agent, tests, all numbers and all settings. Press **Find my best model**, and Curlicue finds the fastest settings for it. It does this only when you ask. **Models** shows what it found. To look around without a model, choose **Agent > Watch a demo**.

| Memory of the graphics card | What to expect |
|---|---|
| 4 to 6 GB | A small, quick model for short questions |
| 8 to 12 GB | A good all-rounder for chat, writing and pictures you show it |
| 16 GB | A bigger one that is still quick, or a strong one for code |
| 24 GB and more | Big, recent models, with room for long conversations |

A laptop without a card of its own shares the computer's memory: with 16 GB, count on about 9 GB for a model. Some let you raise that, and Curlicue shows how.

Pictures, voice, other folders and several graphics cards are covered in the [setup guide](docs/SETUP.md).

## It makes your model faster

A model has dozens of settings, and the best ones depend on your computer. Press one button, and Curlicue tries them, measures each one, and keeps what wins. On our test laptop, with 16 GB of memory and no graphics card of its own:

| The same model, on the same laptop | Before | After | |
|---|---|---|---|
| A 27B model on eight hard tasks | 8.3 | 22.5 | **2.7 times as fast** |
| A 12B model writing code | 10 to 11 | 24 to 30 | **2.2 to 3 times** |
| A 12B model changing code | 10 to 11 | 37 to 47 | **3.5 to 4 times** |

On a PC with a graphics card of 16 GB, a 12B model is **8.2 times as fast at editing files**: 603 tokens a second in place of 74.

These are tokens a second. A token is about three quarters of a word. Your computer will give other numbers. We compare a model with itself before tuning, not with other apps.

## What is in it

| | |
|---|---|
| **Chat** | Keep chats that belong together in a topic, with instructions of its own. Let two models answer the same question, and read both side by side. Attach pictures, PDFs, Office files or code. Drop in a recording of up to two hours, such as a meeting or a voice memo, and it is written down on your PC with times (English only for now). A document that is too long for your model is searched for what fits your question, or read part by part. Or choose a whole folder and ask about everything in it: each answer names its files. Talk, and be answered aloud. Edit any message, switch models halfway, search everything |
| **From any program** | Mark text anywhere, hold Ctrl and press C twice. It opens in Curlicue: explain it, fix the writing, make it shorter, write a reply. Off until you switch it on, and a single copy is never read |
| **Tools in Chat** | Recipes you cook from, with timers. Quizzes, charts, diagrams, maps, checklists, small apps, and Python that runs in a sandbox. Each one is a switch |
| **Image** | Make pictures, change a picture or only a part of it, and make short videos |
| **Other** | Music from a description, with your own words to sing if you like, and 3D models from a picture |
| **Agent** | Describe a program. It asks what it needs to know, shows a plan, writes tests, and codes until they pass. Everything can be undone, and **Run** tries the result right there |
| **Code** | Changes a project that you have already, step by step, with [opencode](https://opencode.ai) as its engine |
| **Computer** | Does things on this computer for you: finds, sorts and changes files, runs commands, opens programs. It asks before it changes anything outside of its own folder. If you let it, it also uses your screen, mouse and keyboard, and you can talk with it meanwhile |
| **Tasks** | Something at a set time: the morning news, a page to watch, a price to write down each day |
| **Connectors** | Tools of other services, through [MCP](https://modelcontextprotocol.io). You are asked before one is used, and see what it sends |
| **For other programs** | Editors, notes apps and your own scripts can use your models through an address on this PC, in the way that OpenAI made common. Off until you switch it on, under Settings in Advanced |
| **Phone** | A trial: chat, search, use the tools of Chat, send photos and documents, make pictures and videos and play with the toys on your phone, while your PC at home does the work |
| **Models** | **Find my best model** picks, tunes and compares. Or choose yourself, from suggestions or from all of Hugging Face, and test them: knowledge, code, and official tests such as HumanEval |
| **Toys** | Over 100 little things to play with, also while you wait |

**Private mode** is a switch in the corner of Chat and Image. It works with every model. Nothing is saved or logged, your memory and instructions stay out of it, and leaving wipes it. Windows' own swap file is out of its reach.

## The same chats on two computers

**Settings > Sync > Switch on.** Then press **Add another PC**, and type the code that you see there on your other computer. That is all: no account.

Your chats, memory and instructions are then the same on all your computers. They are locked on your PC before they leave it. The server (`cloud/vault.js`, at Cloudflare) keeps them, up to 10 MB of text, and cannot read them: only your computers have the key. It does see how much there is, when it changes, when your computers are on, and from which internet address. **Delete it from the server** removes it there, and what nobody asked for in 180 days goes by itself. If you lose all your computers, nobody can open it. Topics and the folders that Chat can be asked about are not synced: they stay on the PC where you made them.

Pictures stay on the computer where they are, until you switch on **Pictures too**, on both computers. Then they go from one to the other while both are on, those in chats and those of the Image section. They are locked in the same way, and pass through the server without being kept there. A picture that you delete on one computer stays on the other.

You can also use a private git repository of your own, which keeps the pictures as well: **Use a repository of your own** on the same page. Curlicue refuses one that anybody can read. Whoever runs that site could read what is in it, and only there can the full answers of the model tests go along. You choose that when you compare your models, or with a button afterwards.

In both ways one small file about each computer goes along: its chip, its memory and how its models did in the tests, so that **Models** can show your computers beside each other. Private mode, jobs and settings are never sent, and a chat with the lock stays where it is. A chat that was changed on two computers at once is kept twice. A chat that was deleted on another computer can be brought back for 30 days, under the list of chats. Pictures like that are in `sync/removed` in the data folder.

## New versions

To remove a copy from the zip: **Uninstall** in the settings of Curlicue. There you tick whether your models, projects, images and chats go too. From Windows Settings, Apps, only the program goes, and your things stay until you delete their folder.

Curlicue updates itself: a copy from the zip takes the newest [release](../../releases/latest), a copy that was cloned with git follows the branch `stable`. It downloads a new version, starts it out of sight to see that it works, and installs it the next time you open the app. A version that does not start is skipped. Files you changed yourself are never touched. The switch for this is in the settings.

## Good to know

- One model is loaded at a time. A job of the agent can take from 20 minutes to a few hours, depending on your computer.
- What goes online: the look for new versions (it can be switched off), sync if you set it up, the Models section, which asks Hugging Face for its list when you open it, and when you search, download, or set up a model (Hugging Face, and GitHub for the program that draws), the questions of an official test when you start one (GitHub), what others measured when you press that (Hugging Face), and two switches that start off: Search in Chat, and web access for the agent. Search words then go to [Parallel](https://parallel.ai) or, if that does not answer, [Exa](https://exa.ai), which are free and need no account. If both are down, to Bing and Google news, Wikipedia or Stack Overflow. A link in a message is opened only with Search on or when you press Read the page: then that website sees your internet address, and no search service is asked.
- Two tools in Chat go online as well, only when you switched them on. **Maps** sends the names of the places on a map to [Photon](https://photon.komoot.io) or [Nominatim](https://nominatim.org), and gets the map from [OpenFreeMap](https://openfreemap.org) and the satellite pictures from [EOX](https://s2maps.eu). **Connectors** send to a service what the question on your screen shows. Their keys and sign-ins are locked with your Windows account and are never synced.
- **Tasks** go online only as far as you allowed for each one. Search works as in Chat. The hidden browser opens the sites themselves, over https only, with an empty profile: no sign-ins and no history. It cannot reach your home network, downloads nothing, and never fills in passwords or cards. Nobody checks what a task presses, so allow that only for pages you trust.
- **Code** uses opencode, which Curlicue downloads from its makers on GitHub when you press Install. It works with your own rights, outside the sandbox. Your code stays on this computer: the model runs here, and the engine's own online functions are switched off. A web page is opened, and a command is run, only when you allow it, and a command can do anything that you could do yourself. Settings and plugins of opencode that lie in a project are not used.
- **Computer** works with your own rights on your real files, outside the sandbox. It goes online when it searches the web or opens a page, and a command that you allow can do anything that you could do yourself. It asks first, but it cannot judge whether a command is wise: read what you allow.
- **Use my screen**, a switch in Computer that is off until you press it, lets the model read your windows and use the mouse and the keyboard. Nothing of that leaves this PC. Move the mouse yourself and it waits, and a line at the top of the screen has a Stop button. It asks each time before it presses something that sends, buys, deletes or installs, and it cannot type in password fields. It recognises those buttons by their words, so stay near, and save your work first. **Call it** listens through your microphone until you hang up, and understands English only for now.
- **For other programs** opens an address on this PC only (127.0.0.1, port 8099) while it is switched on. It needs a key, and web pages are turned away. Curlicue keeps nothing of what is asked there.
- **Phone** (a trial, off until you switch it on in Settings) lets you chat and make pictures and videos from your phone. This PC then keeps a connection to a small server of Curlicue, `cloud/worker.js`, which runs at Cloudflare. A new phone gets in only while the page with its code is open, and after you press Let it in on the PC; then it has a key of its own, and the code is good for nothing. On the phone you can choose a PIN, and Face ID or a fingerprint too. All that passes there is locked with a key that only the phone and the PC have, so the server can pass it on but not read it, and it does not keep it. It does see that a PC and a phone are connected, when, and from which internet address. It counts how many phones are linked and used each day, as two numbers, and nothing about which ones. Each phone gets a link of its own, and you can remove one at any time. Whoever has such a link can read your chats, write in them, and see your pictures. You can send it photos, which the phone makes smaller first. The phone can chat, make and see the pictures of the Image section, and see the names of what this PC is busy with. It has the tools of Chat too: Search and Maps go online from this PC, as described above, and never from the phone, and Run Python runs a program here in the locked sandbox, only one that a model wrote in a chat you can see on the phone. It reaches no other files, no connectors, no settings, and not the Agent, Code or Computer, and private mode is not shown there. The toys run on the phone itself, which fetches them from the same server when you first open them. A switch turns them off. If you switch on Messages on the phone, this PC tells it when something is done or the timer of a recipe is over: it sends an empty message to the service of the phone's maker (Apple, Google, Mozilla or Microsoft), which sees that there was one, and when.
- **The Copilot key** opens Curlicue only if you switch that on. It adds one entry to the table of keys of Windows, for which Windows asks you for permission, and switching it off takes the entry out again. Do that before you remove Curlicue.
- **Problem reports** go to the makers of Curlicue only when you press Send, after you read them. They hold the parts of your computer, the names of your model files and what went wrong: no chats and no folders. They are deleted after 90 days. Nothing is sent by itself.
- **The llama.cpp for your graphics card** (CUDA, ROCm or SYCL) is fetched from its makers on GitHub only when you tick it in the search for the best model. The usual one is fetched in the same way if it is missing. Both are checked against the fingerprint that GitHub gives.
- **The microphone** in Chat and Image needs a speech program and its model, 200 MB together. Curlicue fetches them from GitHub and Hugging Face only when you press the microphone and then Get it. Your voice itself is turned into text on this PC, and the recording is deleted.
- **Music and 3D models** (under Other) each need a program and a model, 5 to 6 GB. Curlicue fetches them from GitHub and Hugging Face only when you press Get it there. What you describe and the pictures you choose stay on this PC.
- **The voice** that reads answers aloud needs a small program and a voice model, 150 MB together. Curlicue fetches them from the Python package index and GitHub only when you press the speaker and then Get it. The voice is made on this PC.
- **Strata** is an optional second engine for models that are too big for the graphics card. Curlicue fetches it from its makers on GitHub only when you press Install or tick it in the search for the best model. At the first start of a model Strata itself fetches its engine for your graphics card from there. It runs with your own rights, outside the sandbox, and it may write settings and prepared files into your user folder.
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

## Support

Curlicue is free. If you like it, you can [buy me a coffee](https://buymeacoffee.com/curlicue). It is optional and unlocks nothing.

## Licence

[Apache License 2.0](LICENSE). You may use, change and share Curlicue, also in things you sell. If you pass it on, keep the licence and the credit in [NOTICE](NOTICE), and say which files you changed.

`ui/pdf` holds [PDF.js](https://github.com/mozilla/pdf.js) by Mozilla under the Apache License 2.0. Its licence files are in that folder. `ui/maplibre` holds [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js), under the BSD 3-Clause License in that folder. `window` holds the program that shows Curlicue's window, with its source, and three files of [Microsoft WebView2](https://developer.microsoft.com/microsoft-edge/webview2/) under the licence in that folder.
