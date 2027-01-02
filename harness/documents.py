"""Turns a document into plain text for a model: Word, Excel, PowerPoint, OpenDocument, EPUB, RTF, web pages, e-mail, notebooks and anything that is text.
PDF files are read in the window (ui/js/attach.js). The file comes from anywhere, so nothing in it is run and its size is limited."""
import email
import email.policy
import html.parser
import io
import json
import re
import zipfile
from pathlib import PurePosixPath
from xml.etree import ElementTree

from harness import sums
from harness.files import CommandError, usual

BIGGEST = 40 * 2**20                 # bytes that may come out of a zipped document: a small file can hold an enormous one
LETTERS = 400_000
PAGE_CODE = 60_000                   # a web page up to this many letters stays as it was written: it is more likely code that somebody works on than something saved to read
BLOCKS = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table", "pre", "blockquote", "title"}


class _Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, _):
        self.skip += tag in ("script", "style")
        self.out.append("\n" if tag in BLOCKS else "\t" if tag in ("td", "th") else "")

    def handle_endtag(self, tag):
        self.skip = max(0, self.skip - (tag in ("script", "style")))
        self.out.append("\n" if tag in BLOCKS else "")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))


def _web(text):
    page = _Page()
    page.feed(text)
    return "".join(page.out)


class _Zip:
    def __init__(self, data):
        self.zip, self.left = zipfile.ZipFile(io.BytesIO(data)), BIGGEST
        self.names = self.zip.namelist()

    def read(self, name):
        with self.zip.open(name) as file:
            data = file.read(self.left + 1)
        self.left -= len(data)
        if self.left < 0:
            raise CommandError("There is too much in that file.")
        return data

    def xml(self, name):
        data = self.read(name)
        if b"<!DOCTYPE" in data[:2000] or b"<!ENTITY" in data:      # these formats need none, and it is a known way to fill the memory
            raise CommandError("That document is built in an odd way, so it was not opened.")
        return ElementTree.fromstring(data)

    def numbered(self, pattern):
        """The parts with a number in their name, in that order."""
        found = [(re.fullmatch(pattern, name), name) for name in self.names]
        return [name for _, name in sorted((int(match[1]), name) for match, name in found if match)]


_tag = lambda node: node.tag.rpartition("}")[2]


def _word(doc):
    def words(node):
        out = []
        for part in node.iter():
            kind = _tag(part)
            if kind == "t":
                out.append(part.text or "")
            elif kind in ("tab", "br", "cr"):
                out.append("\t" if kind == "tab" else "\n")
        return "".join(out)

    def blocks(node):
        for part in node:
            kind = _tag(part)
            if kind == "p":
                yield words(part)
            elif kind == "tbl":
                for row in (r for r in part if _tag(r) == "tr"):
                    yield " | ".join(" ".join(filter(None, blocks(cell))) for cell in row if _tag(cell) == "tc")
            elif kind in ("body", "sdt", "sdtContent", "footnote", "endnote"):
                yield from blocks(part)
    parts = ["word/document.xml", *(n for n in ("word/footnotes.xml", "word/endnotes.xml") if n in doc.names)]
    return "\n".join(line for name in parts for line in blocks(doc.xml(name)))


def _sheets(doc):
    shared = ["".join(t.text or "" for t in item.iter() if _tag(t) == "t") for item in doc.xml("xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in doc.names else []
    titles = [s.get("name") for s in doc.xml("xl/workbook.xml").iter() if _tag(s) == "sheet"]
    out = []
    for number, name in enumerate(doc.numbered(r"xl/worksheets/sheet(\d+)\.xml")):
        out.append(f"\n## Sheet: {titles[number] if number < len(titles) else number + 1}")
        for row in (r for r in doc.xml(name).iter() if _tag(r) == "row"):
            cells = {}
            for cell in (c for c in row if _tag(c) == "c"):
                column = 0
                for letter in re.match(r"[A-Z]*", cell.get("r", ""))[0]:
                    column = column * 26 + ord(letter) - 64
                value = next((v.text or "" for v in cell if _tag(v) == "v"), "")
                if cell.get("t") == "s" and value.isdigit() and int(value) < len(shared):
                    value = shared[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(t.text or "" for t in cell.iter() if _tag(t) == "t")
                cells[min(column or len(cells) + 1, 300)] = value.replace("\n", " ")
            if any(cells.values()):
                out.append("\t".join(cells.get(n, "") for n in range(1, max(cells) + 1)))
    return "\n".join(out)


def _slides(doc):
    out = []
    for number, name in enumerate(doc.numbered(r"ppt/slides/slide(\d+)\.xml"), 1):
        out.append(f"\n## Slide {number}")
        out += ["".join(t.text or "" for t in line.iter() if _tag(t) == "t") for line in doc.xml(name).iter() if _tag(line) == "p"]
    return "\n".join(out)


def _open_document(doc):
    out = []

    def walk(node):
        kind = _tag(node)
        if kind in ("p", "h"):
            return out.append("".join(node.itertext()) + "\n")
        if kind == "table-row":
            cells = []
            for cell in node:
                cells += [" ".join("".join(p.itertext()) for p in cell)] * min(50, int(next((v for k, v in cell.attrib.items() if k.endswith("columns-repeated")), 1)))
            return out.append("\t".join(cells).rstrip() + "\n")
        for part in node:
            walk(part)
    walk(doc.xml("content.xml"))
    return "".join(out)


def _book(doc):
    spine = next((n for n in doc.names if n.endswith(".opf")), None)
    if not spine:
        raise CommandError("That book cannot be read.")
    root, folder = doc.xml(spine), PurePosixPath(spine).parent
    items = {i.get("id"): i.get("href", "") for i in root.iter() if _tag(i) == "item"}
    pages = [str(folder / items[r.get("idref")]) for r in root.iter() if _tag(r) == "itemref" and r.get("idref") in items]
    return "\n\n".join(_web(doc.read(p).decode("utf-8", "replace")) for p in pages if p in doc.names)


def _zipped(data):
    doc = _Zip(data)
    if "word/document.xml" in doc.names:
        return _word(doc)
    if "xl/workbook.xml" in doc.names:
        return _sheets(doc)
    if "ppt/presentation.xml" in doc.names:
        return _slides(doc)
    if any(n.endswith(".opf") for n in doc.names):
        return _book(doc)
    if "content.xml" in doc.names and "mimetype" in doc.names:
        return _open_document(doc)
    listing, parts = "Files in this archive:\n" + "\n".join(f"- {n}" for n in doc.names[:500]), []
    for name in doc.names[:200]:                                 # and what is text in it
        if not name.endswith("/") and doc.zip.getinfo(name).file_size < 200_000 and (text := _plain(doc.read(name))) is not None:
            parts.append(f"\n--- {name}\n{text}")
    return listing + "\n" + "\n".join(parts)


def _rich(text):
    """RTF: groups that are not text go, and the codes for letters become letters."""
    out, stack, skip, raw = [], [], False, b""
    page = re.search(r"\\ansicpg(\d+)", text[:2000])
    page, twice, left = f"cp{page[1]}" if page else usual(), 1, 0   # twice: how many old letters stand behind each Unicode letter, for old programs
    try:
        b"".decode(page)
    except LookupError:
        page = "cp1252"
    for m in re.finditer(r"\\u(-?\d+) ?\??|\\'([0-9a-fA-F]{2})|\\([a-z]+)(-?\d+)? ?|\\([^a-z])|([{}])|([^\\{}\r\n]+)", text):
        number, code, word, count, sign, brace, plain = m.groups()
        if code and left:
            left -= 1
            continue
        left = 0
        if code and not skip:                                    # some letters take two bytes, so they are read together
            raw += bytes.fromhex(code)
            continue
        if raw:
            out.append(raw.decode(page, "replace"))
            raw = b""
        if word == "uc":
            twice = int(count or 1)
        if brace == "{":
            stack.append(skip)
        elif brace:
            skip = stack.pop() if stack else False
        elif sign == "*" or word in ("fonttbl", "colortbl", "stylesheet", "info", "pict", "themedata", "listtable", "generator"):
            skip = True
        elif not skip:
            left = twice if number and not m[0].endswith("?") else 0
            out.append(chr(int(number) % 65536) if number else "\n" if word in ("par", "line", "row") else "\t" if word in ("tab", "cell") else sign if sign and sign in "\\{}" else plain or "")
    return ("".join(out) + raw.decode(page, "replace")).encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def _mail(data):
    message = email.message_from_bytes(data, policy=email.policy.default)
    body = message.get_body(("plain", "html"))
    text = body.get_content() if body else ""
    names = [p.get_filename() for p in message.iter_attachments() if p.get_filename()]
    return "\n".join([*(f"{k}: {message[k]}" for k in ("From", "To", "Date", "Subject") if message[k]), "", _web(text) if body and body.get_content_type() == "text/html" else text, *([f"Attached: {', '.join(names)}"] if names else [])])


def _notebook(text):
    return "\n\n".join(f"[{cell.get('cell_type', 'cell')}]\n{''.join(cell.get('source', []))}" for cell in json.loads(text)["cells"])


def _plain(data):
    """Text in one of the usual encodings, or None if it is something else."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    if b"\0" in data[:4096]:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode(usual(), "replace")
        odd = sum(ord(c) < 32 and c not in "\t\r\n\f" or c == "\ufffd" for c in text[:4096])
        return text if odd <= len(text[:4096]) / 100 else None


def read(name, data):
    """The text of a document. CommandError says what is wrong in words for the user."""
    kind, short = PurePosixPath(str(name).lower()).suffix, str(name)[:80]
    try:
        if data[:4] == b"PK\x03\x04":
            text = _zipped(data)
        elif data[:5] == b"{\\rtf":
            text = _rich(data.decode("cp1252", "replace"))
        elif data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise CommandError(f"{short} is in the old Office format, or has a password. Open it and save it as .docx, .xlsx or .pptx, or as PDF.")
        elif kind == ".eml":
            text = _mail(data)
        elif (text := _plain(data)) is None:
            raise CommandError(f"{short} holds no text that can be read.")
        elif kind == ".ipynb":
            text = _notebook(text)
        elif kind in (".html", ".htm", ".xhtml") and len(text) > PAGE_CODE:
            text = _web(text)
        elif kind in (".mht", ".mhtml"):
            text = _mail(data)
    except CommandError:
        raise
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError, IndexError, TypeError, RuntimeError, RecursionError, NotImplementedError, AttributeError, OSError, LookupError):
        raise CommandError(f"{short} cannot be read. It may be damaged or have a password.") from None
    text = re.sub(r"\n{3,}", "\n\n", text.replace("\r\n", "\n").replace("\0", "")).strip()
    if not text:
        raise CommandError(f"There is no text in {short}.")
    if kind in (".csv", ".tsv", ".xlsx", ".ods") and (added := sums.told(text)):      # above the table, so that it is never what gets cut off
        text = f"{added}\n\n{text}"
    return text[:LETTERS]
