"""Small things that models believe to be impossible without extra packages, or forget. FOUND by a real job: "by the date they were taken" became the date of the file,
because "reading it requires other libraries". It does not. What fits a request stands in its brief, so that everybody who plans, tests and writes sees it."""
import re

TAKEN = '''The day a photo was taken stands inside the file (EXIF). Python reads it without any package, from .jpg, .jpeg, .heic and .heif:

def taken(path):
    """When a photo was taken, as "2019:07:14 18:30:05", or None if the photo does not say."""
    data = Path(path).read_bytes()
    start = data.find(b"Exif\\x00\\x00") + 6
    while start > 5:
        order = {b"II": "little", b"MM": "big"}.get(data[start:start + 2])
        number = lambda at, size: int.from_bytes(data[start + at:start + at + size], order)
        def tags(at):
            return {number(at + 2 + 12 * n, 2): number(at + 10 + 12 * n, 4) for n in range(min(number(at, 2), 500))}
        if order:
            first = tags(number(4, 4))
            inner = tags(first[0x8769]) if 0x8769 in first else {}
            at = inner.get(0x9003) or inner.get(0x9004) or first.get(0x0132)
            text = data[start + at:start + at + 19].decode("ascii", "replace") if at else ""
            if re.fullmatch(r"[12]\\d{3}:\\d\\d:\\d\\d \\d\\d:\\d\\d:\\d\\d", text):
                return text
        start = data.find(b"Exif\\x00\\x00", start) + 6
    return None

Use it as it is (it needs re and Path). Only when it gives None, take the date of the file, and say so beside that photo. Photos from iPhones end in .heic.'''
RECIPES = [
    (re.compile(r"(photo|picture|image|foto|bild)s?.*(taken|date|day|month|year|when|datum|aufgenommen)|(taken|date|aufgenommen).*(photo|picture|foto)", re.I | re.S), TAKEN),
    (re.compile(r"\b(folder|folders|directory|files|photos|documents|ordner|dateien)\b", re.I), "A Python program that prints names of files begins with sys.stdout.reconfigure(encoding='utf-8', errors='replace'): on many PCs a name with special letters otherwise stops it in the middle of the list. If a Python program asks for a folder or a file, take off quotes around it: \"Copy as path\" in Windows puts them there. Name files that were left out and say why. Say that it worked only if it did."),
    (re.compile(r"renam|new names?\b|umbenenn", re.I), "A file that gets a new name keeps its ending, such as .jpg: without it, nothing opens it any more. Two files that would get the same name get -2, -3 behind it, before the ending. Write both into the interface with an example."),
    # FOUND by a real job: nine right answers in a row ended in "Game Over!" with all lives left, because there were no more questions
    (re.compile(r"\b(quiz|quizzes|trivia)\b", re.I), "A quiz has two ends: lost, if lives or time can run out, and finished, when the questions are used up. Who finishes sees that, with the result, and never \"Game over\". Mix the questions and the answers anew for each game. After each answer, say whether it was right, and which one is right. Show the level and how many questions are left."),
    # FOUND by a real job: W always made y smaller, whatever the player looked at, so nobody could get through the maze. It had no exit either
    (re.compile(r"\b(maze|labyrinth|first[- ]person|raycast\w*|walk (?:through|around))\b", re.I), "Who can turn walks the way that they look: forward by d is x + cos(angle) * d and y + sin(angle) * d, backward is the opposite, a step to the side is at a right angle to it. Write forward(d) and turn(a) into the interface, not move(dx, dy), and among the statements one that turns a quarter first and then walks: the other coordinate changes."),
    # FOUND in two real jobs: the end of every touch counted as a drop, so a tap on a card's bin deleted the next card
    (re.compile(r"\b(?:touch\w*|phones?|fingers?|mobile|tablets?)\b(?=.*\b(?:drag\w*|cards?|board|kanban|swip\w*|move|sort\w*)\b)|\b(?:drag\w*|cards?|board|kanban|swip\w*|move|sort\w*)\b(?=.*\b(?:touch\w*|phones?|fingers?|mobile|tablets?)\b)", re.I | re.S), "With a finger, a touch is a drag only after it has moved about 10 pixels. One that ends without that is a tap: it changes nothing and redraws nothing, and the browser's click follows. So a tap on a button inside a card does exactly what a click does, and a tap on the card itself does not move it. This belongs in must and gets a test with tap()."),
    # FOUND by a real job: the words of a card were always editable and swallowed the mouse, so only its thin edge could be dragged
    (re.compile(r"\b(?:drag\w*|kanban)\b", re.I), "People take a card by its words. So the words are not editable all the time: a double click or a button opens them for editing, Enter or a click elsewhere ends it, and an empty text changes nothing."),
    # FOUND by the same job: entries could be added and moved, and never deleted. Nobody had asked, and no test noticed
    (re.compile(r"\b(?:kanban|to-?do|(?:shopping|task|reading|wish|packing) ?lists?|lists? of (?:my|the|our)|(?:expense|habit|budget|task|time|workout|book|movie|weight) ?(?:tracker|manager|planner|log)|track (?:my|our)|address ?book|inventory|bookmarks?|notes app|journal|diary)\b", re.I),
     "Whatever can be added can also be changed and deleted, with a button on the entry that can be seen. Something that took work to write can be brought back after deleting, or is asked about first. This is a tool, not a website: a small title, and then at once the thing itself, without a big welcome above it."),
    # FOUND by a real job: the score was 1 in the game and 0 on the page until the game was over. The plan had asked for it only at the end, and the report listed it as working
    (re.compile(r"\b(?:games?|snake|tetris|pong|breakout|platformer|shooter|asteroids|invaders)\b", re.I), "Score, lives, level and time on the page change in the same moment as in the game, while it runs, not only at its end. One of the statements says so with an example: after the first point the page shows 1, and the game still goes on."),
    # FOUND by a real job: a bullet began at the place of the player, and a bullet that touched the player ended the game. So it ended with the first shot, and each step was right alone
    (re.compile(r"\b(?:shooter|shoot\w*|asteroids|invaders|tanks?|bullets?|lasers?)\b", re.I), "A shot knows who fired it, and never hurts the one who did, unless the wish asks for that. One of the statements says so: right after the player shoots, the game still goes on."),
    # FOUND by a real job: every test started a server on port 8001 and none stopped it, so for 41 minutes the requests went to an old one
    (re.compile(r"\b(?:(?:web|http|file|local|small|chat|api) ?server|rest api)\b", re.I), "A server of one's own is made by a function that takes the port and the folder of its data, and returns the server, so that a test can start one on port 0 (any free port) and stop it again. It listens on 127.0.0.1, so that only this computer reaches it, unless the user wants others in. What people type in is checked: a web address begins with http:// or https://, anything else gets a clear message. After a form is sent, the page shows the whole result, as a link if it is one, with a button to copy it. The page is a file of its own, index.html, which the server reads and sends, and not a text inside the program. What people enter is kept in a file, so that it is still there after a restart."),
    (re.compile(r"\b(maze|labyrinth)\b", re.I), "A maze has a start and an exit that can be seen, and it ends with a word of praise and the time when the exit is reached. A function says whether a way from the start to the exit exists, and it is used for every new maze. In 3D, walls that face in different directions get different shades and get darker further away, or nobody sees that they move."),
]


def for_request(text):
    fits = [recipe for sign, recipe in RECIPES if sign.search(text)]
    return "GOOD TO KNOW\n" + "\n\n".join(fits) if fits else ""
