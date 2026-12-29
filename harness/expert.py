"""The harder half of the contest for writing code: eight programs, from hard to very hard.

Every task is tried with ten or more texts, and each one that comes out right counts, so two good models hardly ever end level. The right
answers come from the solutions below. Those of the chess task were compared with the published numbers of legal moves."""
import re


def workers(t):
    count, jobs = t.split("|")
    jobs = [(n, int(d), [x for x in after.split("+") if x]) for n, d, after in (j.split(":") for j in jobs.split())]
    free, done, running, out, now = list(range(1, int(count) + 1)), set(), [], [], 0
    started = set()
    while True:
        while True:
            job = next((j for j in jobs if j[0] not in started and all(x in done for x in j[2])), None)
            if not job or not free:
                break
            worker = min(free)
            started.add(job[0])
            out.append(f"{job[0]}@{now}#{worker}")
            if job[1]:
                free.remove(worker)
                running.append((now + job[1], worker, job[0]))
            else:
                done.add(job[0])
        if not running:
            break
        now = min(r[0] for r in running)
        for r in [r for r in running if r[0] == now]:
            running.remove(r)
            free.append(r[1])
            done.add(r[2])
    stuck = [j[0] for j in jobs if j[0] not in started]
    return " ".join([f"end {now}", *out] + (["stuck", *stuck] if stuck else []))


def keys(t):
    rows = t.split("/")
    ways = {">": (1, 0), "<": (-1, 0), "^": (0, -1), "v": (0, 1)}
    start = next((x, y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "S")
    seen, now, steps = {(start, frozenset())}, [(start, frozenset())], 0
    while now:
        later = []
        for (x, y), held in now:
            here = rows[y][x]
            if here == "E":
                return str(steps)
            for dx, dy in [ways[here]] if here in ways else ways.values():
                a, b = x + dx, y + dy
                if not (0 <= b < len(rows) and 0 <= a < len(rows[b])):
                    continue
                c = rows[b][a]
                if c == "#" or c in "ABC" and c.lower() not in held:
                    continue
                got = held | {c} if c in "abc" else held
                if ((a, b), got) not in seen:
                    seen.add(((a, b), got))
                    later.append(((a, b), got))
        now, steps = later, steps + 1
    return "none"


def trains(t):
    way, begin, change, lines = t.split("|")
    minutes = lambda c: int(c[:2]) * 60 + int(c[3:])
    start, goal = way.split(">")
    rides = [(a, minutes(b), c, minutes(d)) for a, b, c, d in (r.split() for r in lines.split(";") if r)]
    at, best = {start: minutes(begin)}, None
    if start == goal:
        return f"{begin} 0"
    for number in range(1, len(rides) + 1):
        new = {}
        for a, leaves, b, comes in rides:
            if a in at and leaves >= at[a] + (int(change) if number > 1 else 0) and comes < new.get(b, 9999):
                new[b] = comes
        if goal in new and (best is None or new[goal] < best[0]):
            best = (new[goal], number)
        at = new
    return f"{best[0] // 60:02}:{best[0] % 60:02} {best[1]}" if best else "none"


REF = re.compile(r"(\$?)([A-Z])(\$?)(-?\d+)|(\?)")


def copies(t):
    cells, out = {}, []

    def moved(formula, dx, dy):
        def one(m):
            if m[5]:
                return "?"
            x, y = ord(m[2]) - 65 + (0 if m[1] else dx), int(m[4]) + (0 if m[3] else dy)
            return f"{m[1]}{chr(65 + x)}{m[3]}{y}" if 0 <= x < 26 and 1 <= y <= 99 else "?"
        return REF.sub(one, re.sub(r"SUM", "sum", formula)).replace("sum", "SUM")

    def value(name, above):
        if name in above:
            raise ValueError
        formula, total = cells.get(name, "0"), 0
        for sign, term in re.findall(r"([+-]?)([^+-]+)", formula):
            product = 1
            for part in term.split("*"):
                if "?" in part:
                    raise ValueError
                if part.startswith("SUM("):
                    a, b = (REF.fullmatch(p) for p in part[4:-1].split(":"))
                    columns, lines = sorted((ord(a[2]), ord(b[2]))), sorted((int(a[4]), int(b[4])))
                    product *= sum(value(f"{chr(c)}{r}", above | {name}) for c in range(columns[0], columns[1] + 1) for r in range(lines[0], lines[1] + 1))
                elif part.isdigit():
                    product *= int(part)
                else:
                    product *= value(part.replace("$", ""), above | {name})
            total += -product if sign == "-" else product
        return total
    for command in t.split(";"):
        words = command.split()
        if words[0] == "show":
            try:
                out.append(str(value(words[1], frozenset())))
            except ValueError:
                out.append("!")
        elif words[0] == "copy":
            a, b = words[1], words[2]
            if a in cells:
                cells[b] = moved(cells[a], ord(b[0]) - ord(a[0]), int(b[1:]) - int(a[1:]))
            else:
                cells.pop(b, None)
        else:
            name, formula = command.split("=")
            cells[name] = formula
    return " ".join(out)


class _Return(Exception):
    pass


def language(t):
    tokens, at = re.findall(r"\d+|\w+|==|[-+*/%<>=(){},;]", t), 0

    def peek():
        return tokens[at] if at < len(tokens) else ""

    def take(wanted=None):
        nonlocal at
        token = peek()
        assert wanted is None or token == wanted, (t, at, token, wanted)
        at += 1
        return token

    def block():
        take("{")
        rows = []
        while peek() != "}":
            rows.append(statement())
        take("}")
        return rows

    def statement():
        word = take()
        if word == "def":
            name, names = take(), []
            take("(")
            while peek() != ")":
                names.append(take())
                if peek() == ",":
                    take()
            take(")")
            return ("def", name, names, block())
        if word == "while":
            return ("while", compare(), block())
        if word == "if":
            test, yes, no = compare(), block(), []
            if peek() == "else":
                take()
                no = block()
            return ("if", test, yes, no)
        if word in ("print", "return"):
            row = (word, compare())
        else:
            take("=")
            row = ("set", word, compare())
        take(";")
        return row

    def compare():
        left = plus()
        while peek() in ("<", ">", "=="):
            left = (take(), left, plus())
        return left

    def plus():
        left = times()
        while peek() in ("+", "-"):
            left = (take(), left, times())
        return left

    def times():
        left = unary()
        while peek() in ("*", "/", "%"):
            left = (take(), left, unary())
        return left

    def unary():
        if peek() == "-":
            take()
            return ("minus", unary())
        token = take()
        if token == "(":
            inner = compare()
            take(")")
            return inner
        if token.isdigit():
            return ("number", int(token))
        if peek() == "(":
            take()
            given = []
            while peek() != ")":
                given.append(compare())
                if peek() == ",":
                    take()
            take(")")
            return ("call", token, given)
        return ("name", token)
    program, out, shared, functions = [], [], {}, {}
    while at < len(tokens):
        program.append(statement())

    def value(e, own):
        kind = e[0]
        if kind == "number":
            return e[1]
        if kind == "name":
            return own.get(e[1], shared.get(e[1], 0))
        if kind == "minus":
            return -value(e[1], own)
        if kind == "call":
            given = [value(g, own) for g in e[2]]
            names, body = functions[e[1]]
            try:
                run(body, dict(zip(names, given)))
            except _Return as back:
                return back.args[0]
            return 0
        a, b = value(e[1], own), value(e[2], own)
        if kind in "/%":
            return a // b if kind == "/" else a % b
        return {"+": a + b, "-": a - b, "*": a * b, "<": int(a < b), ">": int(a > b), "==": int(a == b)}[kind]

    def run(rows, own):
        for row in rows:
            if row[0] == "def":
                functions[row[1]] = row[2:]
            elif row[0] == "set":
                own[row[1]] = value(row[2], own)
            elif row[0] == "print":
                out.append(str(value(row[1], own)))
            elif row[0] == "return":
                raise _Return(value(row[1], own))
            elif row[0] == "if":
                run(row[2] if value(row[1], own) else row[3], own)
            else:
                while value(row[1], own):
                    run(row[2], own)
    try:
        run(program, shared)
    except ZeroDivisionError:
        out.append("error")
    return " ".join(out)


LINES = {"r": ((1, 0), (-1, 0), (0, 1), (0, -1)), "b": ((1, 1), (1, -1), (-1, 1), (-1, -1))}
LINES["q"] = LINES["k"] = LINES["r"] + LINES["b"]
JUMPS = ((1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1))


def board_of(text):
    rows, side, castle, passing = text.split()[:4]
    board = {}
    for y, row in enumerate(rows.split("/")):                    # y 0 is the eighth rank
        x = 0
        for c in row:
            if c.isdigit():
                x += int(c)
            else:
                board[x, y] = c
                x += 1
    return board, side == "w", castle, None if passing == "-" else (ord(passing[0]) - 97, 8 - int(passing[1]))


def attacked(board, place, by_white):
    x, y = place
    own = lambda p, kinds: (c := board.get(p)) is not None and c.isupper() == by_white and c.lower() in kinds
    if any(own((x + dx, y + dy), "n") for dx, dy in JUMPS) or any(own((x + dx, y + dy), "k") for dx, dy in LINES["q"]):
        return True
    if any(own((x + dx, y + (1 if by_white else -1)), "p") for dx in (-1, 1)):
        return True
    for kinds, ways in (("rq", LINES["r"]), ("bq", LINES["b"])):
        for dx, dy in ways:
            a, b = x + dx, y + dy
            while 0 <= a < 8 and 0 <= b < 8 and (a, b) not in board:
                a, b = a + dx, b + dy
            if own((a, b), kinds):
                return True
    return False


def legal(state):
    """Every position after one legal move."""
    board, white, castle, passing = state
    found = []

    def add(start, end, piece, gone=None, also=None, opened=None):
        new = dict(board)
        del new[start]
        new.pop(gone, None)
        new[end] = piece
        if also:
            new[also[1]] = new.pop(also[0])
        king = next(p for p, c in new.items() if c == ("K" if white else "k"))
        if not attacked(new, king, not white):
            left = "".join(c for c in castle if not ({start, end} & {"K": {(4, 7), (7, 7)}, "Q": {(4, 7), (0, 7)}, "k": {(4, 0), (7, 0)}, "q": {(4, 0), (0, 0)}}.get(c, set())))
            found.append((new, not white, left, opened))
    for (x, y), c in board.items():
        if c.isupper() != white:
            continue
        kind = c.lower()
        if kind == "p":
            step, first, last = (-1, 6, 0) if white else (1, 1, 7)
            ends = [((x, y + step), None, None)] if (x, y + step) not in board else []
            if ends and y == first and (x, y + 2 * step) not in board:
                ends.append(((x, y + 2 * step), None, (x, y + step)))
            for dx in (-1, 1):
                to = (x + dx, y + step)
                if to in board and board[to].isupper() != white:
                    ends.append((to, None, None))
                elif to == passing:
                    ends.append((to, (x + dx, y), None))
            for to, gone, opened in ends:
                for piece in ("qrbn" if to[1] == last else "p"):
                    add((x, y), to, piece.upper() if white else piece, gone, None, opened)
        elif kind in "nk":
            for dx, dy in JUMPS if kind == "n" else LINES["k"]:
                to = (x + dx, y + dy)
                if 0 <= to[0] < 8 and 0 <= to[1] < 8 and not (to in board and board[to].isupper() == white):
                    add((x, y), to, c)
        else:
            for dx, dy in LINES[kind]:
                to = (x + dx, y + dy)
                while 0 <= to[0] < 8 and 0 <= to[1] < 8:
                    if to in board and board[to].isupper() == white:
                        break
                    add((x, y), to, c)
                    if to in board:
                        break
                    to = (to[0] + dx, to[1] + dy)
    y = 7 if white else 0
    if not attacked(board, (4, y), not white):
        for sign, empty, over, rook in (("K", (5, 6), 5, (7, 5)), ("Q", (1, 2, 3), 3, (0, 3))):
            if (sign if white else sign.lower()) in castle and not any((x, y) in board for x in empty) and not attacked(board, (over, y), not white):
                add((4, y), (6 if sign == "K" else 2, y), "K" if white else "k", None, ((rook[0], y), (rook[1], y)))
    return found


def chess(t):
    state = board_of(t)
    count, king = len(legal(state)), next(p for p, c in state[0].items() if c == ("K" if state[1] else "k"))
    check = attacked(state[0], king, not state[1])
    return f"{count} {('check' if check else 'ok') if count else 'mate' if check else 'stalemate'}"


def shapes(t):
    full = set()
    for r in t.split():
        x, y, size = r.split(",")
        w, h = map(int, size.split("x"))
        full |= {(a, b) for a in range(int(x), int(x) + w) for b in range(int(y), int(y) + h)}
    around = lambda p: [(p[0] + 1, p[1]), (p[0] - 1, p[1]), (p[0], p[1] + 1), (p[0], p[1] - 1)]

    def groups(cells):
        left, count = set(cells), 0
        while left:
            count, todo = count + 1, [left.pop()]
            while todo:
                for n in around(todo.pop()):
                    if n in left:
                        left.remove(n)
                        todo.append(n)
        return count
    wide, high = max(x for x, _ in full) + 2, max(y for _, y in full) + 2
    empty = {(x, y) for x in range(-1, wide) for y in range(-1, high)} - full
    return f"{len(full)} {sum(n not in full for p in full for n in around(p))} {groups(full)} {groups(empty) - 1}"


class _Wrong(Exception):
    pass


def types(t):
    tokens, at, known, fresh = re.findall(r"\d+|\w+|=>|==|[()=+,]", t), 0, {}, iter(range(10 ** 6))

    def peek(more=0):
        return tokens[at + more] if at + more < len(tokens) else ""

    def take(wanted=None):
        nonlocal at
        token = peek()
        assert wanted is None or token == wanted, (t, at, token, wanted)
        at += 1
        return token

    def expression():
        if peek() == "let":
            take()
            name = take()
            take("=")
            value = expression()
            take("in")
            return ("let", name, value, expression())
        if peek() == "if":
            take()
            test = expression()
            take("then")
            yes = expression()
            take("else")
            return ("if", test, yes, expression())
        if peek(1) == "=>":
            name = take()
            take()
            return ("function", name, expression())
        left = plus()
        if peek() == "==":
            take()
            return ("same", left, plus())
        return left

    def plus():
        left = calls()
        while peek() == "+":
            take()
            left = ("plus", left, calls())
        return left

    def calls():
        token = take()
        if token == "(":
            left = expression()
            if peek() == ",":
                take()
                left = ("pair", left, expression())
            take(")")
        else:
            left = ("int",) if token.isdigit() else ("bool",) if token in ("true", "false") else ("name", token)
        while peek() == "(":
            take()
            left = ("call", left, expression())
            take(")")
        return left

    def real(a):
        while isinstance(a, int) and a in known:
            a = known[a]
        return a

    def free(a):
        a = real(a)
        return {a} if isinstance(a, int) else set().union(*map(free, a[1:]))

    def same(a, b):
        a, b = real(a), real(b)
        if a == b:
            return
        if isinstance(b, int) and not isinstance(a, int):
            a, b = b, a
        if isinstance(a, int):
            if a in free(b):
                raise _Wrong
            known[a] = b
        elif a[0] != b[0]:
            raise _Wrong
        else:
            for x, y in zip(a[1:], b[1:]):
                same(x, y)

    def copy(a, new):
        a = real(a)
        return new.get(a, a) if isinstance(a, int) else (a[0], *(copy(x, new) for x in a[1:]))

    def kind(e, names):
        what = e[0]
        if what in ("int", "bool"):
            return e
        if what == "name":
            if e[1] not in names:
                raise _Wrong
            general, a = names[e[1]]
            return copy(a, {v: next(fresh) for v in general})
        if what == "function":
            a = next(fresh)
            return ("to", a, kind(e[2], {**names, e[1]: (set(), a)}))
        if what == "let":
            a = kind(e[2], names)
            bound = set().union(*(free(b) - general for general, b in names.values()))
            return kind(e[3], {**names, e[1]: (free(a) - bound, a)})
        parts = [kind(p, names) for p in e[1:]]
        if what == "pair":
            return ("pair", *parts)
        if what == "call":
            a = next(fresh)
            same(parts[0], ("to", parts[1], a))
            return a
        if what == "if":
            same(parts[0], ("bool",))
            same(parts[1], parts[2])
            return parts[1]
        same(parts[0], parts[1])
        if what == "plus":
            same(parts[0], ("int",))
            return ("int",)
        return ("bool",)
    letters = {}

    def shown(a, left=False):
        a = real(a)
        if isinstance(a, int):
            return letters.setdefault(a, chr(97 + len(letters)))
        if a[0] == "to":
            text = f"{shown(a[1], True)} -> {shown(a[2])}"
            return f"({text})" if left else text
        return f"({shown(a[1])}, {shown(a[2])})" if a[0] == "pair" else a[0]
    tree = expression()
    assert at == len(tokens), t
    try:
        return shown(kind(tree, {}))
    except _Wrong:
        return "error"


# name: (solution, the task, the texts). The first two texts stand in the task as examples, and the others are not shown
TASKS = {
    "workers": (workers, "The text is WORKERS|JOBS. JOBS is a list separated by spaces, each written as NAME:MINUTES:AFTER, where AFTER is a list of job names joined by + and may be empty. A job can start when all jobs of its AFTER list have ended. Time starts at 0. Workers are numbered from 1. Whenever a worker is free and a job can start, that job starts at once. If several can start at the same moment, the one that stands first in the list goes first, and it gets the free worker with the lowest number. A worker whose job ends at some moment is free at that same moment, and jobs waiting for that job can start then; first all jobs that end at that moment end, then new ones start. A job of 0 minutes needs a free worker to start, but ends at once: the worker is free again and jobs waiting for it can start at the same moment. After every single start, look again from the beginning of the list for the next job to start. Print end N, where N is the moment when the last running job ended (0 if none ran), then every job in the order in which they started, as NAME@START#WORKER. If some jobs can never start, for example because they wait for each other or for a name that is not in the list, print the word stuck and their names in the order of the list after that. Everything is separated by single spaces.",
                ["2|a:3: b:2: c:2:a d:1:b", "1|x:1:y y:2:x z:4:", "2|a:5: b:5: c:0:a+b d:1:c e:1:c", "3|a:2: b:2: c:2: d:1: e:3:a", "1|c:1:a a:0: b:2:", "2|a:1:q b:0: c:0:b d:3:c", "2|m:4: n:1: o:1:n p:1:o q:1:p r:1:", "3|z:0:y y:0:x x:0: w:2:z", "1|a:2:a", "2|a:3: b:3: c:1:b d:1:a e:2:c+d f:1:", "4|a:7: b:3:a c:2:a d:2:b+c e:9: f:1:e+d", "2|a:2: b:1: c:0:b d:4: e:1:a+c+d"]),
    "keys": (keys, "The text is a map: rows separated by /. # is a wall and . is floor. S is the start and E is the exit. A small letter a, b or c is a key; you have it as soon as you stand on it, and you keep it. A capital letter A, B or C is a door, which you may only enter when you have the key with the same letter. The signs > < ^ v are floor that you may enter from any side but only leave in the direction that it shows (^ is up, v is down). Rows can have different lengths, and everything outside the map is wall. You walk one cell up, down, left or right per step. S, E, keys and open doors are otherwise floor. Print the smallest number of steps from S to E, or none if it cannot be reached.",
             ["S.A.E/a....", "S>.E/#..#", "S#E/.#./...", "aSA.E/#####", "S.a#/##.#/E.A.", "b..S..a/######B/E..A...", "S<E", "Sv.E/.v##/.>./.../a.A", "S..../.###./.#a#./.#^#./...../####A/E....", "SaAbBcCE", "c.S.b/#.#.#/a.B.A/#.#C#/..#.E", "S.>v/..^</a#.A/...E"]),
    "trains": (trains, "The text is FROM>TO|HH:MM|CHANGE|TRAINS. TRAINS is a list separated by ; and each train is written as PLACE HH:MM PLACE HH:MM: where and when it leaves, and where and when it arrives. All times are on the same day. You are at FROM at the given time and want to be at TO as early as possible. You can take a train that leaves at that time or later. Each time you change from one train to the next, at least CHANGE minutes must lie between arriving and leaving, also when you wait at a place where you were before. You can only take trains from the place where you are. Print the earliest time of arrival and the smallest number of trains with which you can arrive at that time, separated by a space. If FROM and TO are the same, print the given time and 0. If TO cannot be reached, print none.",
               ["A>C|08:00|5|A 08:10 B 08:30;B 08:35 C 09:00;A 08:00 C 09:05", "A>C|08:00|10|A 08:10 B 08:30;B 08:35 C 09:00", "A>D|07:00|0|A 07:00 B 07:30;B 07:30 C 08:00;C 08:00 D 09:00;A 07:10 D 09:00", "A>A|12:34|5|A 13:00 B 14:00", "A>C|09:00|5|A 08:59 C 09:30;A 09:00 B 09:10;B 09:14 C 09:20;B 09:15 C 09:50", "A>D|06:00|5|A 06:00 B 06:20;A 06:10 C 06:15;C 06:20 B 06:22;B 06:25 D 07:00;B 06:28 D 06:50", "P>Q|10:00|3|", "A>C|08:00|15|A 08:00 B 08:30;A 08:05 B 08:20;B 08:40 C 09:00;B 08:45 C 08:59", "A>E|05:00|1|A 05:05 B 05:10;B 05:11 C 05:20;C 05:21 D 05:30;D 05:31 E 05:40;A 05:20 C 05:29;C 05:30 E 05:40", "X>Z|23:00|5|X 23:10 Y 23:20;Y 23:24 Z 23:50;X 23:05 Y 23:18", "A>C|08:00|5|A 08:00 B 08:10;B 08:15 A 08:20;A 08:25 C 08:40;A 08:24 C 08:30", "A>C|08:00|5|B 08:00 C 08:10;A 08:00 B 08:00"]),
    "copies": (copies, "The text is a list of commands separated by ; for a spreadsheet. The columns are A to Z and the rows are 1 to 99. NAME=FORMULA fills a cell. A formula has terms joined by + and -, each term has factors joined by *, and a factor is a whole number, a cell, or SUM(CELL:CELL), the sum of all cells in the rectangle between these two corners, which can be given in any order. There are no spaces or other brackets in a formula. In a formula a cell can have a $ before its column, before its row, or both. copy FROM TO copies the formula of one cell to another. Then the columns and rows in the formula that have no $ before them move by the same distance as from FROM to TO, and those with a $ stay as they are; this is also true inside SUM. If that takes a column or row off the sheet, this place in the formula is broken for good, also in later copies. Copying an empty cell empties the other one. show CELL prints the value that the cell has at that moment. An empty cell counts as 0. A cell shows ! if its formula has a broken place, if its value depends on itself, or if it depends on a cell that shows !. Print the results of all show commands, separated by single spaces.",
               ["A1=2;B1=A1*3+1;copy B1 C1;show C1", "A1=1;A2=2;A3=SUM(A1:A2);copy A3 B3;show A3;show B3", "A1=5;B2=$A1+A$1;copy B2 C3;show C3;A3=2;A2=7;show C3", "B2=A1;copy B2 A1;show A1;copy A1 C3;show C3", "A1=B1;B1=A1+1;C1=B1*0;show C1;B1=4;show C1", "A1=1;B1=2;A2=3;B2=4;C3=SUM(B2:A1);copy C3 D4;show C3;show D4", "A1=2*3-4*5+6;show A1;show Z99", "A1=3;copy B1 A1;show A1", "A1=1;B1=SUM($A$1:A1);copy B1 C1;show C1;copy B1 B2;show B2", "D5=2;E5=$D5*D$5*$D$5;copy E5 F9;show F9;D9=3;E5=7;show F9", "A1=10;A2=A1-1;copy A2 A3;copy A3 A4;copy A4 A5;show A5;A3=100;show A5", "C1=B1-A1;copy C1 B1;show B1;show C1;B1=0;show C1", "A1=SUM(B1:C2);C2=A1;show A1;C2=2;B1=3;show A1", "Z1=Y1;copy Z1 A2;show A2;Y1=6;show Z1;A98=4;B99=A98;copy B99 B1;show B1"]),
    "language": (language, "Run a program in a small language. The text is the program. All values are whole numbers. Statements: NAME = EXPR; and print EXPR; and return EXPR; and if EXPR { ... } with an optional else { ... } and while EXPR { ... } and def NAME(A, B) { ... } with any number of parameters. There is no semicolon after a }. An expression has numbers, names, calls such as f(1, x), brackets, unary minus, and the operators * / % then + - then < > ==, from strong to weak; operators of the same strength go from left to right. A comparison gives 1 or 0, and in if and while everything except 0 is true. / rounds down (towards minus infinity) and a % b is a - a / b * b. Blocks of if and while do not have variables of their own. Inside a function, assigning always makes or changes a variable of that call only; reading a name that the call does not have reads the variable outside all functions, and a name that exists nowhere is 0. Functions can call themselves and functions that are defined later, as long as the definition has been run before the call. A function that ends without return gives 0. Dividing by 0 with / or % prints the word error and ends the whole program. Spaces have no meaning except between words. Print everything that the program prints, separated by single spaces.",
                 ["x = 2 + 3 * 4; print x; print -x / 4;", "def fact(n) { if n < 2 { return 1; } return n * fact(n - 1); } print fact(6);", "i = 0; while i < 5 { i = i + 1; if i % 2 { print i; } else { print -i; } }", "x = 1; def f() { x = x + 1; print x; } f = f(); print x; print f;", "print 10 - 3 - 2; print 2 * (3 + 4) % 5; print 1 < 2 == 1; print 3 > 2 > 1;", "print 7 % -3; print -7 / 2; print --4; print 1; print 5 / 0; print 2;", "def even(n) { if n == 0 { return 1; } return odd(n - 1); } def odd(n) { if n == 0 { return 0; } return even(n - 1); } print even(10); print odd(4);", "def f(a, b) { while a > 0 { if a == b { return a * 10; } a = a - 1; } } print f(5, 3); print f(2, 9);", "a = 5; def g(n) { a = n; if n > 0 { b = g(n - 1); } return a; } print g(3); print a; print b;", "def fib(n) { if n < 2 { return n; } return fib(n - 1) + fib(n - 2); } i = 0; while i < 8 { print fib(i); i = i + 1; }", "print missing; if missing { print 1; } else { if 1 - 1 { print 2; } else { print 3; } }", "def d(x) { return 6 / x; } i = 3; while 1 { i = i - 1; print d(i); }", "def h(x) { return x * 2; } print h(h(2) + h(1)) - h(-3) * 2;"]),
    "chess": (chess, "The text is a chess position in FEN: the pieces, the side to move (w or b), the castling rights and the en passant square. Count the legal moves of the side to move by all the rules of chess, including castling, taking en passant and promotion, where each of the four pieces that a pawn can become counts as a move of its own. A move that leaves the own king in check is not legal. The castling rights in the text are right: king and rook stand on their places if the letter is there. Print the number of legal moves, a space, and one word: mate if there is no legal move and the king is in check, stalemate if there is no legal move and it is not in check, check if the king is in check but there are legal moves, and otherwise ok.",
              ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -", "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq -", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - -", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq -", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ -", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - -", "7k/5Q2/6K1/8/8/8/8/8 b - -", "8/8/8/8/k2Pp2Q/8/8/3K4 b - d3", "4k3/8/8/8/8/8/3p4/R3K2R w KQ -", "r3k2r/8/8/8/8/8/6p1/R3K2R w KQkq -", "3k4/3p4/8/K1P4r/8/8/8/8 b - -"]),
    "shapes": (shapes, "The text is a list of rectangles separated by spaces, each written as X,Y,WxH: its corner with the smallest x and y, its width and its height, all whole numbers. They lie on a grid of squares and may overlap or touch. Look at the figure that they make together. Print four numbers separated by spaces. First, its area, where a square that is covered more than once counts once. Second, the length of its whole outline, including the outlines of holes. Third, the number of pieces: squares belong to the same piece if they are connected by sides; touching only at a corner does not connect. Fourth, the number of holes: groups of squares that are not covered, connected by sides, from which one cannot walk by sides to the outside.",
               ["0,0,2x2 1,1,2x2", "0,0,3x1 0,0,1x3 2,0,1x3 0,2,3x1", "0,0,1x1 1,1,1x1", "5,5,4x2", "0,0,5x5 1,1,2x2", "0,0,4x1 0,1,1x3 3,1,1x3 1,3,1x1", "0,0,7x1 0,2,7x1 0,1,1x1 3,1,1x1 6,1,1x1", "1,0,1x1 0,1,1x1 2,1,1x1 1,2,1x1", "0,0,60x1 0,2,60x1 10,0,1x3 20,0,1x3", "0,0,9x1 0,8,9x1 0,0,1x9 8,0,1x9 3,3,3x1 3,5,3x1 3,3,1x3 5,3,1x3", "2,2,3x3 2,2,3x3 3,3,1x1", "0,0,3x3 3,3,3x3 6,0,3x3 3,0,3x1"]),
    "types": (types, "Find the type of an expression in a small functional language, without any hints in the text, as Hindley-Milner type inference does. Expressions: whole numbers (int); true and false (bool); names; NAME => EXPR, a function with one parameter; EXPR(EXPR), a call; EXPR + EXPR for two ints, giving an int; EXPR == EXPR for two values of the same type, any type, giving a bool; (EXPR, EXPR), a pair; if EXPR then EXPR else EXPR, with a bool first and two branches of the same type; let NAME = EXPR in EXPR; and brackets. Calls bind strongest, then + (left to right), then == (at most one without brackets). A function, a let and an if reach as far to the right as possible. A name defined by let may be used with different types in different places, as far as its type is not fixed by a parameter around it; a parameter has one type only. A let name is not known inside its own value, and an inner name hides an outer one. Print the most general type: int, bool, A -> B for a function, where only a function on the left of an arrow stands in brackets, (A, B) for a pair, and the letters a, b, c and so on for types that stay open, in the order in which they first appear in the printed type. Print error if the expression has no type: types that do not fit, a type that would contain itself, or a name that is not defined.",
              ["f => x => f(f(x) + 1)", "let id = x => x in (id(1), id(true))", "x => x", "f => g => x => f(g(x))", "(id => (id(1), id(true)))(x => x)", "x => x(x)", "f => x => if f(x) then x else x + 1", "x => let y = x in (y(1), y(true))", "x => let f = y => (x, y) in (f(1), f(true))", "f => (f(1) == 2, f)", "let f = f in f", "x => y => z => x(z)(y(z))", "(1 + 2 == 3, y => (y, y))", "let x = 1 in let x = x == 1 in if x then x => x else y => y + 1"]),
}
# In the order of the contest
LANGUAGES = (("python", "trains"), ("js", "keys"), ("js", "shapes"), ("python", "workers"), ("js", "copies"), ("python", "language"), ("python", "chess"), ("python", "types"))
