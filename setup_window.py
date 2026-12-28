"""The window of the installer, for a copy that came as a zip: the squirrel, what is happening, and questions with buttons. It looks like the
app in dark, with the same colours, letters and round corners (ui/css/base.css).
The work is done by install.py, which runs beside it without a window of its own. Only Python's own tkinter is needed."""
import ctypes
import os
import queue
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HOME = Path(__file__).resolve().parent
GROUND, SUNKEN, RAISED, LINE, INK, SOFT, FAINT = "#1f1e1c", "#171614", "#373531", "#423f3a", "#f0eee9", "#b8b4ac", "#928e86"
ACCENT, STRONG, ON_ACCENT = "#d9c7a3", "#ebdcbd", "#241c0a"
# What install.py says, how far that is, and what the window shows
STEPS = (("Copying Curlicue", 0.03, "Copying Curlicue to its place"), ("Making the Python", 0.15, "Setting up its own Python"), ("Copying Python", 0.3, "Setting up the sandbox"),
         ("Downloading llama.cpp", 0.42, "Downloading the program that runs models"), ("Installing", 0.86, None), ("Trying out", 0.9, "Trying it out"), ("Ready.", 1.0, "Curlicue is ready"))
OPEN = "Open it now?"


def rounded(wide, high, radius, fill, edge=None, ground=GROUND):
    """The colours of a box with smooth round corners, row by row: tkinter itself only draws them jagged."""
    parts = lambda c: [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    inner, rim, outer, radius = parts(fill), parts(edge or fill), parts(ground), min(radius, high / 2, wide / 2)

    def colour(x, y):
        # How far this dot is outside the round corner, below zero inside
        dx, dy = max(radius - x - 0.5, x + 0.5 - (wide - radius), 0), max(radius - y - 0.5, y + 0.5 - (high - radius), 0)
        far = (dx * dx + dy * dy) ** 0.5 - radius if dx and dy else max(dx, dy) - radius
        out, on_rim = min(1, max(0, far + 0.5)), min(1, max(0, far + 1.5)) if edge else 0
        return "#%02x%02x%02x" % tuple(round((a + (b - a) * on_rim) * (1 - out) + c * out) for a, b, c in zip(inner, rim, outer))
    rows, side = [], int(radius) + 2
    for y in range(high):
        if wide > 2 * side:
            rows.append([colour(x, y) for x in range(side)] + [colour(wide // 2, y)] * (wide - 2 * side) + [colour(x, y) for x in range(wide - side, wide)])
        else:
            rows.append([colour(x, y) for x in range(wide)])
    return rows


class Story:
    """What the window should show, from the lines that the installer writes."""
    def __init__(self):
        self.part, self.words, self.question, self.lines, self.over = 0.0, "Starting", "", [], None
        self.from_, self.to = 0.0, 0.0

    def hear(self, line):
        line = line.rstrip()
        if line.startswith("@part "):
            self.part = self.from_ + (self.to - self.from_) * min(1.0, float(line[6:]))
        elif line.startswith("@ask "):
            self.question = line[5:]
        elif line:
            self.lines.append(line)
            for start, part, words in STEPS:
                if line.startswith(start):
                    self.part, self.words = max(self.part, part), words or line
                    self.from_, self.to = part, 0.86 if start.startswith("Downloading") else part

    def end(self, code):
        self.over = code == 0
        if code:
            self.words, self.question = "That did not work", ""

    @property
    def ready(self):
        return self.question == OPEN or self.over is True


class Window:
    def __init__(self, command, places=None):
        """places: {"place": folder of the app, "home": folder for models and chats}, to ask first. None: it was here before, and stays where it is."""
        import tkinter as tk
        from tkinter import font
        self.places = places
        self.tk, self.command, self.heard, self.process, self.shown = tk, command, queue.Queue(), None, None
        root = self.root = tk.Tk()
        root.withdraw()
        root.title("Curlicue")
        root.configure(bg=GROUND)
        root.resizable(False, False)
        try:
            root.iconbitmap(str(HOME / "ui" / "curlicue.ico"))
        except tk.TclError:
            pass
        scale = root.winfo_fpixels("1i") / 96
        self.d = d = lambda n: round(n * scale)
        have = set(font.families(root))
        serif = next((f for f in ("Sitka Display", "Sitka", "Sitka Text", "Constantia", "Georgia") if f in have), "Times New Roman")
        letters = lambda size, name="Segoe UI", *more: (name, -d(size), *more)          # below zero: in dots, not in points
        self.letters = letters
        picture = HOME / "ui" / "setup" / f"squirrel-{min((200, 250, 300, 400), key=lambda n: abs(n - 200 * scale))}.gif"
        self.pictures = []
        while True:
            try:
                self.pictures.append(tk.PhotoImage(master=root, file=str(picture), format=f"gif -index {len(self.pictures)}"))
            except tk.TclError:
                break
        self.hero = tk.Label(root, bg=GROUND, bd=0, image=self.pictures[0] if self.pictures else "")
        self.hero.pack(pady=(d(26), 0))
        self.name = tk.Label(root, text="Curlicue", bg=GROUND, fg=INK, font=letters(44, serif))
        self.name.pack()
        self.words = tk.Label(root, bg=GROUND, fg=SOFT, font=letters(15), wraplength=d(470), justify="center")
        self.words.pack(pady=(d(8), d(14)))
        self.progress = tk.Frame(root, bg=GROUND)
        self.progress.pack()
        self.bar = tk.Canvas(self.progress, width=d(360), height=d(8), bg=GROUND, highlightthickness=0)
        self.track = self.image(d(360), d(8), d(4), SUNKEN)
        self.bar.create_image(0, 0, anchor="nw", image=self.track)
        self.fill, self.filled, self.full = self.bar.create_image(0, 0, anchor="nw"), 0, None
        self.bar.pack()
        self.percent = tk.Label(self.progress, bg=GROUND, fg=FAINT, font=letters(13))
        self.percent.pack(pady=(d(7), 0))
        self.more = tk.Text(root, height=13, bg=SUNKEN, fg=SOFT, bd=0, padx=d(12), pady=d(10), font=letters(12, "Consolas"), wrap="word", highlightthickness=0)
        self.where = tk.Frame(root, bg=GROUND)
        self.buttons = tk.Frame(root, bg=GROUND)
        self.buttons.pack(side="bottom", pady=(d(12), d(26)))
        wide, high = d(560), d(630 if places else 500)
        root.geometry(f"{wide}x{high}+{(root.winfo_screenwidth() - wide) // 2}+{(root.winfo_screenheight() - high) // 3}")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.update_idletasks()
        for number in (20, 19):                                  # a dark title bar, by its number in newer and in older versions of Windows
            on = ctypes.c_int(1)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(ctypes.windll.user32.GetParent(root.winfo_id())), number, ctypes.byref(on), 4) == 0:
                break
        root.deiconify()
        self.at, self.seen = 0, 0.0
        if places:
            self.story, self.heard = Story(), queue.Queue()
            self.ask_where()
        else:
            self.begin()
        self.move()
        self.look()

    def image(self, *how, **more):
        rows = rounded(*how, **more)
        made = self.tk.PhotoImage(master=self.root, width=len(rows[0]), height=len(rows))
        made.put(" ".join("{" + " ".join(row) + "}" for row in rows))
        return made

    # ------------------------------------------------------------ where it goes
    def ask_where(self, problem=""):
        import install
        self.progress.pack_forget()
        self.story.words, self.asking = problem or "Where should it go? You can leave this as it is.", True
        self.where.pack(after=self.words, fill="x", padx=self.d(36))
        for old in self.where.winfo_children():
            old.destroy()
        for key, name, about in (("place", "The app", "About 200 MB"), ("home", "Models, chats and pictures", "Models are big: 3 to 20 GB each")):
            free = install.free(self.places[key])
            row = self.tk.Frame(self.where, bg=SUNKEN, padx=self.d(14), pady=self.d(9))
            row.pack(fill="x", pady=(0, self.d(8)))
            change = self.tk.Button(row, text="Change", command=lambda k=key: self.pick(k), bd=0, relief="flat", cursor="hand2", font=self.letters(13, "Segoe UI Semibold"), fg=ACCENT, activeforeground=STRONG, bg=SUNKEN, activebackground=SUNKEN,
                                    highlightthickness=self.d(1), highlightbackground=SUNKEN, highlightcolor=ACCENT)
            change.pack(side="right", padx=(self.d(10), 0))
            self.tk.Label(row, text=name, bg=SUNKEN, fg=INK, font=self.letters(14, "Segoe UI Semibold"), anchor="w").pack(fill="x")
            self.tk.Label(row, text=self.places[key], bg=SUNKEN, fg=SOFT, font=self.letters(13), anchor="w", justify="left", wraplength=self.d(370)).pack(fill="x")
            self.tk.Label(row, text=about + (f". {free / 2**30:.0f} GB are free there" if free else ""), bg=SUNKEN, fg=FAINT, font=self.letters(12), anchor="w").pack(fill="x")
        self.shown = None

    def pick(self, key):
        import install
        from tkinter import filedialog
        there = next((p for p in (Path(self.places[key]), *Path(self.places[key]).parents) if p.exists()), None)
        picked = filedialog.askdirectory(parent=self.root, title="Where should the app go?" if key == "place" else "Where should models, chats and pictures go?", initialdir=str(there or ""))
        if not picked:
            return
        folder = install.inside(Path(picked).resolve())
        wrong = install.suits(folder)
        if not wrong:
            self.places[key] = str(folder)
        self.ask_where(wrong)

    def go(self):
        self.asking = False
        self.where.pack_forget()
        self.progress.pack(after=self.words)
        self.command = [*self.command, *(f"--{key}={folder}" for key, folder in self.places.items())]
        self.begin()

    def begin(self):
        self.story, self.heard, self.shown, self.seen = Story(), queue.Queue(), None, 0.0
        self.more.pack_forget()
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1,
                                        env={**os.environ, "PYTHONIOENCODING": "utf-8"}, creationflags=subprocess.CREATE_NO_WINDOW)

        def listen(process, heard):
            for line in process.stdout:
                heard.put(line)
            heard.put(process.wait())
        threading.Thread(target=listen, args=(self.process, self.heard), daemon=True).start()

    def move(self):
        """The squirrel: it draws itself while there is work, and sits still when somebody has to read or decide."""
        still = self.asking or self.story.question or self.story.over is not None
        if self.pictures and not (still and self.at == 0):
            self.at = (self.at + 1) % len(self.pictures)
            self.hero.configure(image=self.pictures[self.at])
        self.seen += (self.story.part - self.seen) * 0.12
        part = 1 if self.story.part >= 1 and self.seen > 0.99 else self.seen
        wide = max(self.d(8), round(self.d(360) * part))
        if wide != self.filled:
            self.filled, self.full = wide, self.image(wide, self.d(8), self.d(4), ACCENT, ground=SUNKEN if wide < self.d(356) else GROUND)
            self.bar.itemconfigure(self.fill, image=self.full)
        self.percent.configure(text=f"{round(part * 100)}%")
        self.moving = self.root.after(900 if self.at == 0 and not still else 40, self.move)

    def look(self):
        while not self.heard.empty():
            said = self.heard.get()
            self.story.end(said) if isinstance(said, int) else self.story.hear(said)
        if self.story.over is True and self.answered_open:
            return self.leave()
        now = (self.story.words, self.story.question, self.story.over)
        if now != self.shown:
            self.shown = now
            self.draw()
        self.looking = self.root.after(80, self.look)

    answered_open, moving, looking, asking = False, None, None, False

    def draw(self):
        story = self.story
        ready = story.ready
        self.words.configure(text="Curlicue is ready. You also find it in the Start menu." if ready else story.question or story.words, fg=INK if story.question or story.over is False else SOFT)
        for old in self.buttons.winfo_children():
            old.destroy()
        if self.asking:
            self.button("Install", self.go, True)
            self.button("Cancel", self.close)
        elif story.over is False:
            self.progress.pack_forget()
            self.more.pack(fill="x", padx=self.d(36), after=self.words)
            self.more.configure(state="normal")
            self.more.delete("1.0", "end")
            self.more.insert("end", "\n".join(story.lines[-25:]))
            self.more.see("end")
            self.more.configure(state="disabled")
            self.hero.pack_forget()
            self.button("Try again", self.again, True)
            self.button("Close", self.close)
        elif story.question == OPEN:
            self.button("Open Curlicue", lambda: self.answer(True), True)
            self.button("Close", lambda: self.answer(False))
        elif story.question:
            going_on = story.question.endswith("done.")
            self.button("Go on" if going_on else "Yes", lambda: self.answer(True), True)
            if not going_on:
                self.button("Not now", lambda: self.answer(False))
        elif story.over:
            self.button("Close", self.close, True)

    def button(self, text, run, main=False):
        from tkinter import font
        letters = font.Font(root=self.root, font=self.letters(15, "Segoe UI Semibold" if main else "Segoe UI"))
        wide, high, ink = letters.measure(text) + self.d(44), self.d(40), ON_ACCENT if main else INK
        usual = self.image(wide, high, self.d(10), ACCENT if main else RAISED, None if main else LINE)
        over = self.image(wide, high, self.d(10), STRONG if main else RAISED, None if main else FAINT)
        made = self.tk.Button(self.buttons, text=text, command=run, image=usual, compound="center", bd=0, relief="flat", cursor="hand2", font=letters, fg=ink, activeforeground=ink,
                              bg=GROUND, activebackground=GROUND, highlightthickness=0, padx=0, pady=0)
        made.kept = letters, usual, over                         # tkinter forgets pictures that nobody holds
        made.bind("<Enter>", lambda _: made.configure(image=over))
        made.bind("<Leave>", lambda _: made.configure(image=usual))
        made.pack(side="left", padx=self.d(6))
        if main:
            made.focus_set()
            made.bind("<Return>", lambda _: run())

    def answer(self, yes):
        self.answered_open = self.story.question == OPEN
        self.story.question = ""
        try:
            self.process.stdin.write("y\n" if yes else "n\n")
            self.process.stdin.flush()
        except OSError:                                          # it ended meanwhile, and says so by itself
            pass

    def again(self):
        self.more.pack_forget()
        self.hero.pack(pady=(self.d(26), 0), before=self.name)
        self.progress.pack(after=self.words)
        self.begin()

    def close(self):
        """Closing it in the middle does no harm: the next time it goes on with what is missing."""
        if self.process and self.process.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.process.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        self.leave()

    def leave(self):
        for waiting in (self.moving, self.looking):
            if waiting:
                self.root.after_cancel(waiting)
        self.root.destroy()


def main():
    os.chdir(tempfile.gettempdir())                              # so that the unpacked folder is not in use
    for calls in (lambda: ctypes.windll.shcore.SetProcessDpiAwareness(1), lambda: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Curlicue.Setup")):
        try:
            calls()
        except OSError:
            pass
    python = Path(sys.executable).with_name("python.exe")
    import install
    target = install.place()
    new = not (target / "app" / "machine.toml").exists() and not any(a.startswith(("--place=", "--home=")) for a in sys.argv)
    places = {"place": str(target), "home": str(install.choose_home(install.disks()))} if new else None
    Window([str(python), "-u", str(HOME / "install.py"), "--packed", "--window", *sys.argv[1:]], places).root.mainloop()


if __name__ == "__main__":
    main()
