"""Web search and page reading, used only when the switch in Settings is on.

Python fetches pages and passes on text only. No browser, no scripts, no cookies. Search uses the public services of
Stack Overflow (for code) and Wikipedia (for facts), which allow programs and need no account. General search engines
refuse programs. To use another service, change search() in this file.
"""
import html
import http.client
import ipaddress
import json
import re
import socket
import ssl
import zlib
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, quote_plus, urljoin, urlsplit

from harness.files import CommandError, Refused

AGENT = "offline-agent/1.0"
MAX_BYTES = 2_000_000


def _public_address(host, port):
    """Looks the name up once and returns an address we have checked, so it cannot change afterwards."""
    try:
        found = {row[4][0] for row in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        raise CommandError(f"{host} could not be found.") from None
    for address in found:
        ip = ipaddress.ip_address(address.split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if not ip.is_global or ip.is_multicast:
            raise Refused(f"{host} is a local or private address, which is not allowed.")
    return sorted(found, key=lambda a: ":" in a)[0]


class _Pinned(http.client.HTTPSConnection):
    """Connects to the checked address, but still verifies the certificate for the real name."""

    def __init__(self, host, address):
        super().__init__(host, 443, timeout=20, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        self.sock = self._context.wrap_socket(socket.create_connection((self.address, self.port), self.timeout), server_hostname=self.host)


def fetch(address, redirects=5):
    parts = urlsplit(address if "://" in address else "https://" + address)
    if parts.scheme == "http":
        parts = parts._replace(scheme="https", netloc=parts.hostname or "")
    if parts.scheme != "https" or not parts.hostname or parts.port not in (None, 443) or parts.username:
        raise Refused("Only normal https web addresses are allowed.")
    connection = _Pinned(parts.hostname, _public_address(parts.hostname, 443))
    try:
        connection.request("GET", (parts.path or "/") + (f"?{parts.query}" if parts.query else ""),
                           headers={"User-Agent": AGENT, "Accept": "text/html,text/plain,application/json", "Accept-Encoding": "identity"})
        response = connection.getresponse()
        if response.status in (301, 302, 303, 307, 308) and redirects:
            return fetch(urljoin(parts.geturl(), response.headers.get("Location", "")), redirects - 1)
        if response.status != 200:
            raise CommandError(f"The page answered with error {response.status}.")
        kind = response.headers.get("Content-Type", "")
        if not re.match(r"text/|application/(json|xhtml|xml)", kind):
            raise CommandError(f"That address is not a text page ({kind}).")
        charset = re.search(r"charset=([\w-]+)", kind)
        try:
            data = response.read(MAX_BYTES)
            if response.headers.get("Content-Encoding") == "gzip":       # some services always compress
                data = zlib.decompressobj(31).decompress(data, MAX_BYTES)
            return data.decode(charset[1] if charset else "utf-8", "replace"), kind
        except LookupError:
            raise CommandError("The page uses an unknown text format.") from None
    except (OSError, http.client.HTTPException, zlib.error) as error:
        raise CommandError(f"The page could not be opened: {error}") from None
    finally:
        connection.close()


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe", "template"}
    BREAK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "pre", "section", "article"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip = [], []

    def handle_starttag(self, tag, attrs):
        if self.skip:
            if tag == self.skip[-1]:                             # the same tag inside itself
                self.skip.append(tag)
        elif tag in self.SKIP or dict(attrs).get("role") in ("navigation", "search"):
            self.skip.append(tag)
        elif tag in self.BREAK:
            self.parts.append("\n" + ("- " if tag == "li" else "# " if tag in ("h1", "h2", "h3") else ""))

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()
        elif tag in self.BREAK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def page_text(source):
    parser = _Text()
    parser.feed(source)
    text = re.sub(r"[ \t\r\f\xa0]+", " ", "".join(parser.parts))
    text = re.sub(r"^ ?([-#]) *\n\s*", r"\1 ", text, flags=re.M)              # a bullet or heading and its text belong on one line
    lines = [re.sub(r"^(?:[-#] )+(?=[-#] )", "", line.strip()) for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(line for line in lines if not re.fullmatch(r"[-# |»]+", line))).strip()


def read(address):
    question = re.match(r"(?:https?://)?stackoverflow\.com/(?:questions|q)/(\d+)", address)
    if question:
        return _answers(question[1])
    source, kind = fetch(address)
    return page_text(source) if "html" in kind else source


def _json(address):
    try:
        return json.loads(fetch(address)[0])
    except ValueError:
        raise CommandError("The service sent something that could not be read.") from None


STACK = "https://api.stackexchange.com/2.3"


def _answers(number):
    """The question and its best answers, through Stack Overflow's own service."""
    asked = _json(f"{STACK}/questions/{number}?site=stackoverflow&filter=withbody").get("items")
    if not asked:
        raise CommandError("That question does not exist.")
    parts = [f"# {html.unescape(asked[0]['title'])}\n{page_text(asked[0]['body'])}"]
    for answer in _json(f"{STACK}/questions/{number}/answers?site=stackoverflow&filter=withbody&order=desc&sort=votes&pagesize=3").get("items", []):
        parts.append(f"# Answer with {answer['score']} votes{' (accepted)' if answer.get('is_accepted') else ''}\n{page_text(answer['body'])}")
    return "\n\n".join(parts)


def _clean(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", text)).split())


def _stack_overflow(text):
    items = _json(f"{STACK}/search/advanced?order=desc&sort=relevance&accepted=True&site=stackoverflow&pagesize=4&filter=withbody&q={quote_plus(text)}").get("items", [])
    return [{"title": _clean(i["title"]), "address": f"https://stackoverflow.com/questions/{i['question_id']}", "text": _clean(i["body"])[:300]} for i in items]


def _wikipedia(text):
    items = _json(f"https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit=3&srsearch={quote_plus(text)}").get("query", {}).get("search", [])
    return [{"title": i["title"], "address": "https://en.wikipedia.org/wiki/" + quote(i["title"].replace(" ", "_")), "text": _clean(i["snippet"])} for i in items]


def search(text):
    text, found, problems = " ".join(text.split())[:200], [], []
    for service in (_stack_overflow, _wikipedia):
        try:
            found += service(text)
        except CommandError as error:                            # one service may be down
            problems.append(str(error))
    if not found:
        raise CommandError("The search gave no results. " + (problems[0] if problems else "Try fewer, simpler words."))
    return found


def _feed(address):
    """The items of a news feed. Read with patterns: a feed from outside is not worth a real XML reader."""
    for item in re.findall(r"<item>(.*?)</item>", fetch(address)[0], re.S)[:30]:
        part = lambda name: _clean(html.unescape((re.search(rf"<{name}[^>]*>(.*?)</{name}>", item, re.S) or ["", ""])[1]).replace("<![CDATA[", "").replace("]]>", ""))
        yield {"title": part("title"), "address": part("link"), "text": part("description")[:400], "date": part("pubDate")[:16]}


def news(text):
    """Recent news: a few items with a summary, then more headlines."""
    words, found = quote_plus(" ".join(text.split())[:200]), []
    try:
        for item in list(_feed(f"https://www.bing.com/news/search?q={words}&format=rss"))[:5]:
            real = parse_qs(urlsplit(item["address"]).query).get("url", [""])[0]
            if real.startswith("https://"):
                found.append({**item, "address": real})
    except CommandError:
        pass                                                     # the other one may work
    try:
        found += [{**item, "text": ""} for item in list(_feed(f"https://news.google.com/rss/search?q={words}&hl=en&gl=US&ceid=US:en"))[:8]]
    except CommandError:
        if not found:
            raise
    return found


def _passages(text, words, letters=3500):
    """The beginning of a page and the parts that hold the most of these words."""
    parts, wanted = [p for p in text.split("\n") if len(p) > 40], {w for w in re.findall(r"\w{3,}", words.lower())}
    score = lambda p: sum(w in p.lower() for w in wanted)
    chosen, used = set(), 0
    for n in [*range(min(3, len(parts))), *sorted(range(3, len(parts)), key=lambda n: -score(parts[n]))]:
        if used > letters or (n > 2 and not score(parts[n])):
            break
        chosen.add(n)
        used += len(parts[n][:900])
    return "\n".join(parts[n][:900] for n in sorted(chosen))


def _one(kind, words):
    try:
        if kind == "page":
            return [{"title": words, "address": words if "://" in words else "https://" + words, "text": read(words)[:9000]}]
        if kind == "news":
            return news(words)
        found = (_stack_overflow if kind == "code" else _wikipedia)(words)[:2]
        for item in found[:1 if kind == "facts" else 2]:
            item["text"] = _passages(read(item["address"]), words)
        return found
    except (CommandError, Refused) as error:
        return str(error)


def look_up(searches):
    """searches: [(news | facts | code | page, words)]. Returns what was found, and the problems."""
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda s: _one(*s), searches))
    found = {r["address"]: r for a in answers if isinstance(a, list) for r in a}
    return list(found.values()), [a for a in answers if isinstance(a, str)]


def as_text(found):
    return "\n\n".join(f"{r['title']}\n{r['address']}\n{r['text']}" for r in found)
