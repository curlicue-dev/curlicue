"""Web search and page reading, used only when the switch in Settings is on.

Python fetches pages and passes on text only. No browser, no scripts, no cookies. The whole web is searched through
Parallel, and Exa if that does not answer: both offer this to programs for free, without an account. The usual search
engines forbid it. If neither answers, there are still news feeds, Wikipedia and Stack Overflow. To use another
service, change ENGINES in this file.
"""
import html
import http.client
import ipaddress
import json
import re
import secrets
import socket
import zlib
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, quote_plus, urljoin, urlsplit

from harness import trust
from harness.files import CommandError, Refused

AGENT = "curlicue"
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
        super().__init__(host, 443, timeout=20, context=trust.context())
        self.address = address

    def connect(self):
        self.sock = self._context.wrap_socket(socket.create_connection((self.address, self.port), self.timeout), server_hostname=self.host)


def fetch(address, redirects=5, body=None):
    """body: something to send along, as JSON. Such a request is never sent on to another address."""
    parts = urlsplit(address if "://" in address else "https://" + address)
    if parts.scheme == "http":
        parts = parts._replace(scheme="https", netloc=parts.hostname or "")
    if parts.scheme != "https" or not parts.hostname or parts.port not in (None, 443) or parts.username:
        raise Refused("Only normal https web addresses are allowed.")
    connection = _Pinned(parts.hostname, _public_address(parts.hostname, 443))
    try:
        connection.request("POST" if body else "GET", (parts.path or "/") + (f"?{parts.query}" if parts.query else ""), body=json.dumps(body).encode() if body else None,
                           headers={"User-Agent": AGENT, "Accept": "application/json, text/event-stream" if body else "text/html,text/plain,application/json", "Accept-Encoding": "identity",
                                    **({"Content-Type": "application/json"} if body else {})})
        response = connection.getresponse()
        if response.status in (301, 302, 303, 307, 308) and redirects and not body:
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
        raise CommandError(f"The page could not be opened. {trust.plain(error)}") from None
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


SCANT = 250                                                      # letters. Less than that is no page but a frame for scripts


class _About(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.said = {}

    def handle_starttag(self, tag, attrs):
        row = dict(attrs)
        name = (row.get("name") or row.get("property") or "").lower()
        if tag == "meta" and name in ("og:title", "og:description", "description") and row.get("content"):
            self.said.setdefault(name, " ".join(row["content"].split())[:600])


def _about(source):
    """What a page says about itself for search engines."""
    parser = _About()
    parser.feed(source)
    return "\n".join(dict.fromkeys(parser.said[n] for n in ("og:title", "og:description", "description") if n in parser.said))


def read(address):
    question = re.match(r"(?:https?://)?stackoverflow\.com/(?:questions|q)/(\d+)", address)
    if question:
        return _answers(question[1])
    paper = re.match(r"(?:https?://)?(?:www\.)?arxiv\.org/pdf/([\w.-]+/?\d+(?:v\d+)?)", address)
    if paper:                                                    # the same paper as a web page. Not every one has it
        try:
            return page_text(fetch(f"https://arxiv.org/html/{paper[1]}")[0])
        except CommandError:
            address = f"https://arxiv.org/abs/{paper[1]}"
    try:
        source, kind = fetch(address)
    except CommandError as error:
        if "application/pdf" in str(error):
            raise CommandError("That address is a PDF, and only web pages can be read from the internet. Download it and attach it to the chat, then it can be read.") from None
        if re.search(r"error (401|402|403|429|451|503)\b", str(error)):
            raise CommandError(f"{error} This site does not let programs read it. Open it in your browser, copy the part that matters and paste it here.") from None
        raise
    if "html" not in kind:
        return source
    text = page_text(source)
    if len(text) < SCANT:                                        # MEASURED: Reddit gave 6 letters, X 1, a drawing app 21. Their pages are made by scripts
        said = _about(source)
        return (f"{said or text}\n" if said or text else "") + "(This page is built by scripts, so hardly anything of it could be read. Say so, and do not guess what it says.)"
    return text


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


VISIT = secrets.token_hex(16)            # new at every start, and says nothing about anybody. Parallel wants one to share its free searches out fairly


def _tool(address, name, values):
    """One question to a search service. They speak MCP, which is JSON, sometimes wrapped in an event."""
    text = fetch(address, body={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": values}})[0]
    try:
        if not text.lstrip().startswith("{"):
            text = [line[5:] for line in text.splitlines() if line.startswith("data:")][-1]
        result = json.loads(text)["result"]
        said = "\n".join(part["text"] for part in result["content"] if part.get("type") == "text")
    except (ValueError, LookupError, TypeError, AttributeError):
        raise CommandError("The search service sent something that could not be read.") from None
    if result.get("isError"):
        raise CommandError("The search service did not answer: " + said[:150])
    return said


def _parallel(words):
    try:
        rows = json.loads(_tool("https://search.parallel.ai/mcp", "web_search", {"objective": words, "search_queries": [words], "session_id": VISIT}))["results"]
        return [{"title": r.get("title") or r["url"], "address": r["url"], "text": "\n".join(r.get("excerpts") or []), "date": r.get("publish_date") or ""} for r in rows]
    except (ValueError, LookupError, TypeError, AttributeError):
        raise CommandError("The search service sent something that could not be read.") from None


def _exa(words):
    said, found = _tool("https://mcp.exa.ai/mcp", "web_search_exa", {"query": words, "objective": words, "numResults": 5}), []
    for part in re.split(r"^(?=Title: )", said, flags=re.M):
        line = lambda name: (re.search(rf"^{name}: (.*)$", part, re.M) or ["", ""])[1].strip()
        if line("URL"):
            text = re.split(r"^(?:Highlights|Text):", part, maxsplit=1, flags=re.M)
            found.append({"title": line("Title") or line("URL"), "address": line("URL"), "text": text[-1].strip() if len(text) > 1 else "", "date": line("Published")[:10].replace("N/A", "")})
    return found


ENGINES = (_parallel, _exa)
LINK = re.compile(r"!?\[([^\]]*)\]\([^)\s]*\)")                 # addresses inside the text only cost room


def web(words, most=4, letters=1300):
    """The whole web: the first service that answers. Raises CommandError if none does."""
    words, problem = " ".join(words.split())[:200], "The search found nothing."
    for engine in ENGINES:
        try:
            rows = [r for r in engine(words) if str(r["address"]).startswith(("https://", "http://"))]
        except (CommandError, Refused) as error:
            problem = str(error)
            continue
        if rows:
            return [{**r, "text": re.sub(r"\n{2,}", "\n", LINK.sub(r"\1", r["text"])).strip()[:letters]} for r in rows[:most]]
    raise CommandError(problem)


def search(text):
    """For the agent."""
    try:
        return web(text)
    except CommandError:
        return _few_places(text)


def _few_places(text):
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


PAGE = 14_000                                                    # letters of a page that somebody gave the address of


def _one(kind, words):
    try:
        if kind == "page":
            text = read(words)
            return [{"title": words, "address": words if "://" in words else "https://" + words, "text": text[:PAGE] + ("\n(The page goes on. Only its beginning is here.)" if len(text) > PAGE else "")}]
        try:
            return web(words)
        except CommandError:
            pass                                                 # then the places that never need a search service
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
