"""Small project ideas for the "Surprise me" button. Each one fits what this computer can build, and needs nothing from the internet."""
import random

from harness import environments, library

# kind, title, request, what it needs: a library file, or "python:<package>"
IDEAS = [
    ("3D", "Marble tilt", "Make a 3D marble game with Three.js. I tilt a wooden board with the arrow keys and roll a marble past holes to the goal. Show the time and let me restart.", ("three.min.js",)),
    ("3D", "Tiny planet", "Make a small 3D planet with Three.js that slowly turns, with low-poly trees, mountains and clouds. A slider changes the time of day, and a button grows a new random planet.", ("three.min.js",)),
    ("3D", "Block tower", "Make a 3D stacking game with Three.js. A block slides back and forth and space drops it on the tower. What hangs over is cut off. The tower gets higher and the colours change.", ("three.min.js",)),
    ("3D", "Bowling", "Make a 3D bowling game with Three.js and cannon-es physics. I aim with the arrow keys and hold space for power. Count the pins that fall over 5 turns.", ("three.min.js", "cannon.min.js")),
    ("3D", "Solar system", "Make a 3D solar system with Three.js, with planets that circle the sun at different speeds. Clicking a planet's name in a list moves the camera to it and shows two facts.", ("three.min.js",)),
    ("Arcade", "Rock dodge", "Make an arcade game with Play: I steer a small spaceship left and right through falling rocks and collect stars. It gets faster over time, and there are nice sparks when I crash.", ("play.js",)),
    ("Arcade", "Fruit basket", "Make an arcade game with Play: I move a basket with the mouse and catch falling fruit in different colours. Bombs cost a life, golden fruit gives more points, and I have three lives.", ("play.js",)),
    ("Arcade", "Bubble pop", "Make an arcade game with Play: bubbles of different sizes rise and I click them before they reach the top. Small ones give more points. A round lasts 60 seconds.", ("play.js",)),
    ("Game", "Brick breaker", "Make a brick breaker game with Phaser, with three levels and bricks that sometimes drop a wider paddle or an extra ball.", ("phaser.min.js",)),
    ("Game", "Space dodge", "Make a space game with Phaser where I fly through falling rocks, collect stars and get faster over time. Remember the best score.", ("phaser.min.js",)),
    ("Game", "Jump and run", "Make a small platform game with Phaser: one level with platforms, coins, moving enemies and a flag at the end. Draw all graphics in code.", ("phaser.min.js",)),
    ("Game", "Slingshot", "Make a slingshot game with Matter.js. I drag and release a ball to knock over a tower of blocks. Three towers, and a few balls for each.", ("matter.min.js",)),
    ("Game", "Memory cards", "Make a memory card game for two players on one computer, with patterns drawn in code, turns, a score and a nice flip animation.", ()),
    ("Game", "Word guess", "Make a word guessing game with 5-letter words and 6 tries. Green means right place, yellow means wrong place. Put a list of 150 common words in the code.", ()),
    ("Game", "Minesweeper", "Make a minesweeper game with three sizes, flags with right click, a timer and a safe first click.", ()),
    ("Game", "Typing race", "Make a typing game where words fall down and I type them before they land. It gets faster, and shows words per minute at the end.", ()),
    ("Game", "Maze", "Make a maze game. A new random maze each time, arrow keys to walk, a timer, and a button that shows the way out. Each maze is bigger than the last.", ()),
    ("Sound", "Drum machine", "Make a drum machine with Tone.js: a grid of 16 steps for kick, snare, hi-hat and clap, a speed slider, and a few ready-made beats.", ("tone.min.js",)),
    ("Sound", "Keyboard piano", "Make a piano that I play with the computer keyboard, with Tone.js. Three different sounds, and record and play back.", ("tone.min.js",)),
    ("Sound", "Melody maker", "Make a page where I draw a melody on a grid with the mouse and it plays in a loop with Tone.js. All notes always sound good together.", ("tone.min.js",)),
    ("Sound", "Simon says", "Make a Simon memory game with four coloured buttons and tones made with Tone.js. The row of tones gets one longer each round.", ("tone.min.js",)),
    ("Toy", "Sand", "Make a falling sand toy on a canvas with sand, water, wood and fire that react to each other. I draw with the mouse.", ()),
    ("Toy", "Fireworks", "Make a page with a night sky where each click launches a firework with a random shape and colours. Add a button for a grand finale.", ()),
    ("Toy", "Fish tank", "Make a relaxing fish tank on a canvas. Fish swim about on their own, come to food when I click, and bubbles rise.", ()),
    ("Toy", "Chain reaction", "Make a physics playground with Matter.js. I add balls, boxes and ramps with buttons, drag them about, and turn gravity around.", ("matter.min.js",)),
    ("Toy", "Pattern maker", "Make a kaleidoscope drawing page. What I draw is mirrored 6, 8 or 12 times in changing colours, and a button saves it as a picture.", ()),
    ("Physics", "Ring escape", "Make a simulation to watch with Bounce: a ball bounces inside 6 turning rings that each have a gate. When it gets out of a ring, that ring shatters. Show how many rings are left and the time.", ("bounce.js",)),
    ("Physics", "Ball battle", "Make a simulation to watch with Bounce: four balls with different weapons and 100 health fight in a square until one is left. Show the health bars, the winner, and a button for a new fight.", ("bounce.js",)),
    ("Physics", "Marble race", "Make a marble race to watch with Bounce: 6 coloured marbles fall through pegs and propellers to a finish line. I bet on a colour first, and my points are remembered.", ("bounce.js",)),
    ("Physics", "Bouncing music", "Make a simulation to watch with Bounce where three balls bounce in a ring and every bounce plays a note of a nice scale. Sliders change gravity, the speed of the ring and the number of balls.", ("bounce.js",)),
    ("Physics", "Shrinking arena", "Make a simulation to watch with Bounce: 12 balls of different colours bounce in a ring whose gate slowly gets wider. Who falls out is gone. The last ball wins.", ("bounce.js",)),
    ("Useful", "Habit tracker", "Make a habit tracker that remembers my habits in the browser, with a tick for each day, how many days in a row, and a chart of the last 30 days with Chart.js.", ("chart.min.js",)),
    ("Useful", "Focus timer", "Make a calm focus timer: 25 minutes of work, 5 minutes of rest, a big ring that fills up, and how many rounds I did today.", ()),
    ("Useful", "Dice and coins", "Make a page for board games: roll any number of dice with a nice animation, flip a coin, pick a random player and keep score for up to 6 players.", ()),
    ("Python", "Picture collage", "Make a Python program that takes a folder of pictures and makes one collage with rounded corners and a border. Make 6 colourful test pictures too, so I can try it.", ("python:pillow",)),
    ("Python", "Ascii art", "Make a Python program that turns a picture into text art, in three widths, and saves it to a text file. Make a test picture too.", ("python:pillow",)),
    ("Python", "Text adventure", "Make a small text adventure in Python in an old lighthouse, with 8 rooms, things to pick up, one puzzle and two endings. Saving and loading should work.", ()),
    ("Python", "Chart maker", "Make a Python program that reads a CSV file with numbers per month and saves three good-looking charts with matplotlib as pictures: bars, lines and a pie. Make an example file too, so I can try it.", ("python:matplotlib",)),
    ("Python", "Orbit film", "Make a Python program that works out how three planets pull on each other and saves the paths as a picture and as a short GIF with matplotlib.", ("python:matplotlib",)),
    ("Python", "Quiz sheet", "Make a Python program that reads questions from a text file and makes a printable PDF quiz with an answer page at the end. Add 10 example questions about space.", ("python:reportlab",)),
]


def _python_ready(package):
    return next((e["name"] for e in environments.environments() if package in e["packages"]), None)


def pick(done=(), skip=(), number=3):
    """Some ideas of different kinds that can be built here. `done` are requests made before, `skip` titles that were just shown."""
    shelf, fits = set(library.ready()), []
    for kind, title, request, needs in IDEAS:
        packages = [n.removeprefix("python:") for n in needs if n.startswith("python:")]
        python = [_python_ready(p) for p in packages]
        if request in done or not all(n in shelf for n in needs if not n.startswith("python:")) or None in python:
            continue
        fits.append({"kind": kind, "title": title, "request": request, "environment": python[0] if python else ""})
    fresh = [i for i in fits if i["title"] not in skip]
    random.shuffle(fresh)
    chosen = []
    for idea in fresh:                                           # three games in a row are no surprise
        if len(chosen) < number and idea["kind"] not in [c["kind"] for c in chosen]:
            chosen.append(idea)
    chosen += [i for i in fresh if i not in chosen][:number - len(chosen)]
    return chosen or random.sample(fits, min(number, len(fits)))
