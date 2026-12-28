# Notes for a coding agent

Curlicue is a local AI app for Windows. Only Python's standard library, no packages, no build step. The window is plain HTML, CSS and JS in `ui/`. README.md says what it does, docs/SETUP.md how a computer is set up.

## Setting up a computer

Do this when somebody asks you to set up Curlicue here. Ask before you change graphics drivers or anything outside the folders named in docs/SETUP.md.

1. Run `py -3.13 install.py`. It says what is missing and which graphics chips llama.cpp sees.
2. More than one chip? Follow "Two graphics chips" in docs/SETUP.md.
3. Ask what the models are for. Pick them in the app under Models, or link files. Each one belongs in its own folder in the models folder.
4. Close all other heavy programs, then measure: Models > Set it up, and Tests for more, or `tests/quick_check.py` and `tests/flag_trial.py`. Compare the Vulkan build with the one for the maker of the card, on the same model with the same flags. Only what was measured on this computer counts.
5. Pictures and voice are optional: docs/SETUP.md, then `machine.toml`.
6. Sync: the user does this in Settings > Sync. Connecting sends their chats, so do not do it for them.

## Rules

- Never name a real model in anything that git tracks. Models, folders and flags belong to `machine.toml` and `linked.json`, which git ignores. `tests/test_names.py` checks this.
  The one exception is `profiles/starters.json`: first models that the quick start offers to somebody who has none. Check it with `python tools/starters.py --write`, which asks Hugging Face, and never put anybody's own setup in it.
- Never commit names of people, addresses, keys or chats.
- Private mode leaves nothing on disk and is never synced. `harness/sync.py` has one function, `collect()`, that decides what may be sent.
- What goes online is listed in the README. Add nothing to that without asking.
- Every change gets a test. `.venv\Scripts\python tests\run_all.py` runs all of them, with made-up models.

## Changing the app

The branch `stable` is what every computer installs. Work on `main`:

1. `git switch main`, then `git pull`. Always, because another computer may have sent something.
2. Change, test, commit.
3. `.venv\Scripts\python tests\release.py` runs every test, then sends `main` and moves `stable`. Other computers get it the next time the app opens.
4. A computer that only uses the app goes back with `git switch stable` and `git pull`.

## Making a release

1. Raise `VERSION` in `config.py`, write in `docs/NEWS.md` what is new (the app shows it after the update), commit, and run `tests/release.py`.
2. `python tools/pack.py` makes two zips from exactly what is committed: `-windows.zip` for people without Git or Python, and `-update.zip`, which the copies from a zip fetch by themselves.
3. Try the zip in an empty folder before it goes anywhere. Then tag the commit `v` + the version, and add both zips to a release on GitHub. Its lines that start with `- ` are shown as the news. Copies from a zip only see it while the repository is public.

`tools/banner.py` and `tools/pictures.py` make the pictures of the README. They use made-up chats only; keep it so.
