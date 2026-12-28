"""Long documents, for models that cannot hold them. Nothing here goes online.
For a question the passages that fit it are looked up in the text. When the question is about the whole document, the model reads it part by part and takes notes first."""
import math
import re
from collections import Counter

PIECE = 900                          # letters: about a paragraph or two
PARTS = 5                            # of a file are read for one question. MEASURED: a 4B model on a laptop takes about 14 seconds for each
WORD = re.compile(r"\w+")
SMALL = 3                            # words up to this length say little, unless they are numbers
WORDS = {"type": "object", "properties": {"about": {"enum": ["document", "something else"]}, "words": {"type": "array", "maxItems": 14, "items": {"type": "string", "maxLength": 40}}}, "required": ["about", "words"], "additionalProperties": False}
THERE = {"type": "object", "properties": {"answered": {"type": "boolean"}}, "required": ["answered"], "additionalProperties": False}
WHOLE = re.compile(r"\b(summar\w*|sum (it|this|that|them|all)? ?up|overview|main (points?|ideas?|message)|key (points?|facts?|ideas?)|in (short|brief)|tl;?dr|gist|outline|conclusions?|"
                   r"what('s| is| are)? (is |are )?(it|this|that|these|they|(the|this|that) (\w+ )?(text|document|file|book|paper|report|article|pdf|contract|letter|story)) (is |are )?(all )?about|"
                   r"proof-?read|review (it|this|the)|read (it|this|the (whole|entire|full)|all)|zusammenfass\w*|fass\w* .{0,40}zusammen|r[eé]s[uú]m\w*|riassum\w*)\b", re.I)


PLAIN = set("about again also another answer anybody anything because been before being between both could does doing done each else even ever every everybody everything explain find from give good great have hello help here into just know like list look make many mean might more most much must need never nice nobody nothing okay only other over please really same says should show some somebody something such sure tell than thank thanks that their them then there these they thing things think this those very want well were what whats when where which while whose will with without would write your yours".split())


def mentions(text, question):
    """Whether a telling word of the question stands in the text. A model alone is not to be trusted with that: small ones called every question something else."""
    return any(w[:5] in text for w in terms(question) if not w.endswith("*") and w not in PLAIN) if (text := text.lower()) else False


def pieces(text):
    """The text in pieces of about the same length, cut between paragraphs, sentences or words, whatever comes first."""
    found, now = [], ""
    for part in re.split(r"(?<=\n)", text):
        while len(part) > PIECE:
            at = max(part.rfind(end, PIECE // 2, PIECE) for end in (". ", "! ", "? ", "; "))
            at = at + 2 if at > 0 else part.rfind(" ", PIECE // 2, PIECE) + 1 or PIECE
            if len(now) + at > PIECE and now.strip():
                found.append(now)
                now = ""
            now, part = now + part[:at], part[at:]
        if len(now) + len(part) > PIECE and now.strip():
            found.append(now)
            now = ""
        now += part
    return [*found, now] if now.strip() else found


def terms(text):
    """What a text is searched by: its words, and their beginnings, so that "rented" finds "rent"."""
    words = [w for w in WORD.findall(text.lower()) if len(w) > SMALL or any(c.isdigit() for c in w) or not w.isascii()]
    return words + [w[:n] + "*" for w in words if w.isalpha() for n in range(4, min(6, len(w)) + 1)]


def whole(question):
    """Whether it is about all of the document, so that no passage alone can answer it."""
    return not question.strip() or bool(WHOLE.search(question))


def rate(texts, wanted):
    """How well each text fits. wanted: [(words, weight)]. BM25, the usual way to rank texts by words."""
    counts = [Counter(terms(t)) for t in texts]
    known, usual = Counter(t for c in counts for t in c), sum(sum(c.values()) for c in counts) / max(1, len(texts)) or 1
    weight = {}
    for words, much in wanted:
        for t in terms(words):
            weight[t] = max(weight.get(t, 0), much * (0.25 if t.endswith("*") else 1))

    def score(count):
        size = sum(count.values())
        return sum(much * math.log(1 + (len(texts) - known[t] + 0.5) / (known[t] + 0.5)) * count[t] * 2.2 / (count[t] + 1.2 * (0.25 + 0.75 * size / usual)) for t, much in weight.items() if count[t])
    return [score(c) for c in counts]


def pick(files, wanted, letters):
    """The passages that fit best. files: [(name, text)]. wanted: [(words, weight)]. Answers ([(file, number, passage)] in the order of the documents, how many there are, whether anything fitted)."""
    rows = [(f, n, p) for f, (_, text) in enumerate(files) for n, p in enumerate(pieces(text))]
    scores = rate([p for _, _, p in rows], wanted)
    best = [i for i in sorted(range(len(rows)), key=lambda i: -scores[i]) if scores[i] > 0]
    order = [i for i in range(len(rows)) if rows[i][1] == 0]     # the beginning says what it is
    for place, i in enumerate(best):                             # around the best ones the sentence often goes on
        order += [i, *(j for j in (i + 1, i - 1) if place < 4 and 0 <= j < len(rows) and rows[j][0] == rows[i][0])]
    taken, left = set(), letters
    for i in dict.fromkeys(order):
        if len(rows[i][2]) <= left:
            taken.add(i)
            left -= len(rows[i][2])
    return [rows[i] for i in sorted(taken)], len(rows), bool(best)


def written(files, chosen):
    """The passages as the model reads them."""
    out, before = [], None
    for f, n, text in chosen:
        if before is None or before[0] != f:
            out.append(f"FILE {files[f][0]}")
        if before != (f, n - 1):
            out.append(f"[passage {n + 1}]")
        out.append(text.strip())
        before = (f, n)
    return "\n".join(out)


def left(seconds, done, every):
    """How long the rest takes, in words. Nothing before the first part is done, and nothing about a few seconds."""
    rest = seconds / done * (every - done) if done else 0
    return "" if rest < 20 else f", about {round(rest, -1):.0f} seconds left" if rest < 85 else f", about {round(rest / 60)} minutes left" if rest >= 90 else ", about a minute left"


def parts(text, letters):
    """The whole text in as few parts as possible, for reading all of it."""
    found = [""]
    for piece in pieces(text):
        if found[-1] and len(found[-1]) + len(piece) > letters:
            found.append("")
        found[-1] += piece
    return found
