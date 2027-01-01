"""Chats from other services: reads the file that each of them gives out with everything one has written there, and turns it into chats of Curlicue.
Nothing goes online, and nobody signs in anywhere. The file came from outside, so nothing in it is believed: what does not fit is left out."""
import datetime
import hashlib
import json
import re
import time
import zipfile
from pathlib import Path

from harness.files import CommandError

MOST = 1_500_000_000                                         # bytes of one list of chats, unpacked
LISTS = re.compile(r"(?:^|/)(?:conversations(?:-\d+)?|chat-export[\w-]*)\.json$", re.I)
FILE_MOST = 400_000                                          # letters of the texts that hang on one message
MARKS = re.compile("\ue200[^\ue201]*\ue201|[\ue000-\uf8ff]|\u3010\\d+[^\u3011]{0,60}\u3011")      # notes for the page that showed the answer: signs nobody can read
LOST = "(a picture or file that is not in this text)"


def _when(value):
    """Seconds since 1970, from a number or from a date as text. 0: not known."""
    try:
        if isinstance(value, str):
            value = datetime.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        value = float(value)
        return value / 1000 if value > 1e11 else value if 0 < value < 1e11 else 0
    except (TypeError, ValueError, OverflowError, OSError):
        return 0


def _dict(value):
    return value if isinstance(value, dict) else {}


def _rows(value):
    return value if isinstance(value, list) else []


def _branch(messages, last, parent):
    """The messages from the first one to `last`. A chat there is a tree: each question that was changed has begun a new branch."""
    line, seen = [], set()
    while isinstance(last, str) and last in messages and last not in seen:
        seen.add(last)
        line.append(messages[last])
        last = _dict(messages[last]).get(parent)
    return line[::-1]


def _newest(messages, when):
    return max(messages, key=lambda key: when(_dict(messages[key])), default=None)


def _from_mapping(chat):
    """ChatGPT."""
    nodes = {k: n for k, n in _dict(chat.get("mapping")).items() if isinstance(n, dict)}
    last = chat.get("current_node")
    if last not in nodes:
        last = _newest(nodes, lambda n: _when(_dict(n.get("message")).get("create_time")))
    for node in _branch(nodes, last, "parent"):
        message = _dict(node.get("message"))
        role, content, about = _dict(message.get("author")).get("role"), _dict(message.get("content")), _dict(message.get("metadata"))
        if role not in ("user", "assistant") or about.get("is_visually_hidden_from_conversation") or message.get("recipient", "all") not in ("all", None) or content.get("content_type") not in ("text", "multimodal_text"):
            continue
        parts = []
        for part in _rows(content.get("parts")):
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                parts.append(part["text"] if isinstance(part.get("text"), str) else LOST)
        yield role == "user", "\n\n".join(p for p in parts if p.strip()), about.get("model_slug") or "ChatGPT", []


def _from_messages(chat):
    """A service that gives its chats as plain lists of messages."""
    rows = [m for m in _rows(chat.get("chat_messages")) if isinstance(m, dict)]
    known = {m["uuid"]: m for m in rows if isinstance(m.get("uuid"), str)}
    if len(known) == len(rows) and any(m.get("parent_message_uuid") in known for m in rows):
        rows = _branch(known, rows[-1]["uuid"], "parent_message_uuid")
    for message in rows:
        if message.get("sender") not in ("human", "assistant"):
            continue
        blocks = [b["text"] for b in map(_dict, _rows(message.get("content"))) if b.get("type") == "text" and isinstance(b.get("text"), str)]
        text = "\n\n".join(b for b in blocks if b.strip()) or (message["text"] if isinstance(message.get("text"), str) and not message.get("content") else "")
        files = [{"name": str(a.get("file_name") or "Text")[:120], "text": a["extracted_content"]} for a in map(_dict, _rows(message.get("attachments"))) if isinstance(a.get("extracted_content"), str)]
        if _rows(message.get("files")) and not files:
            text = f"{text}\n\n{LOST}".strip()
        yield message["sender"] == "human", text, "Another model", files


def _from_history(chat):
    """Open WebUI, and others that keep chats in its way."""
    history = _dict(_dict(chat.get("chat")).get("history"))
    messages = {k: m for k, m in _dict(history.get("messages")).items() if isinstance(m, dict)}
    last = history.get("currentId")
    if last not in messages:
        last = _newest(messages, lambda m: _when(m.get("timestamp")))
    for message in _branch(messages, last, "parentId"):
        if message.get("role") in ("user", "assistant") and isinstance(message.get("content"), str):
            yield message["role"] == "user", re.sub(r"(?s)<details type=\"reasoning\".*?</details>", "", message["content"]).strip(), message.get("modelName") or message.get("model") or "Another model", []


READERS = (("mapping", "ChatGPT", _from_mapping), ("chat_messages", "Another service", _from_messages), ("chat", "Open WebUI", _from_history))


def _talk(chat, now):
    """(chat of Curlicue, where it is from), or None when there is nothing in it."""
    service, reader = next(((name, r) for key, name, r in READERS if isinstance(chat.get(key), (dict, list))), ("", None))
    if not reader:
        return None
    entries = []
    for mine, text, model, files in reader(chat):
        text, who = MARKS.sub("", text).strip(), "you" if mine else "model"
        if not text and not files:
            continue
        if entries and entries[-1]["who"] == who:            # an answer in several pieces, with a search between them
            entries[-1]["text"] = f"{entries[-1]['text']}\n\n{text}".strip()
        else:
            entries.append({"who": who, "text": text} | ({} if mine else {"model": str(model)[:60]}))
        room = FILE_MOST - sum(len(f["text"]) for f in entries[-1].get("files", []))
        for file in files:
            if file["text"].strip() and room > 0:
                entries[-1].setdefault("files", []).append({**file, "text": file["text"][:room]})
                room -= len(file["text"])
    if not entries:
        return None
    own = str(chat.get("uuid") or chat.get("conversation_id") or chat.get("id") or hashlib.sha256(json.dumps(entries).encode()).hexdigest())
    begun = _when(chat.get("create_time") or chat.get("created_at")) or now
    updated = min(now, max(begun, _when(chat.get("update_time") or chat.get("updated_at"))))
    title = next((t for t in (chat.get("title"), chat.get("name"), entries[0]["text"]) if isinstance(t, str) and t.strip()), service)
    return {"id": hashlib.sha256(f"{service} {own}".encode()).hexdigest()[:16], "title": " ".join(title.split())[:60], "created": begun, "updated": updated, "entries": entries,
            "here_only": True, "brought": {"from": service, "updated": updated}}


def _lists(path):
    """The lists of chats in a file: one by one, because they can be very big."""
    def parse(data):
        try:
            found = json.loads(data)
        except (ValueError, RecursionError):
            raise CommandError("This file is damaged, or it is no list of chats.") from None
        return found if isinstance(found, list) else _rows(_dict(found).get("conversations")) or [found]
    big = CommandError("That is too big to read at once.")
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as box:
                names = [i for i in box.infolist() if LISTS.search(i.filename)]
                if not names:
                    raise CommandError("There are no chats in this file. Choose the zip that the service sent you, as it came.")
                for info in names:
                    if info.file_size > MOST:
                        raise big
                    with box.open(info) as file:
                        yield parse(file.read(MOST))         # never more than it said it would be
        elif path.stat().st_size > MOST:
            raise big
        else:
            yield parse(path.read_bytes())
    except (OSError, zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError):      # RuntimeError: it asks for a password
        raise CommandError("This file could not be read. Download it once more.") from None


def bring(path, room):
    """Adds the chats in the file. What is here already stays as it is, unless it has gone on over there and nobody has written in it here."""
    now, said = time.time(), {"new": [], "newer": 0, "same": 0, "empty": 0, "from": []}
    for chats in _lists(Path(path)):
        for chat in chats:
            talk = _talk(chat, now) if isinstance(chat, dict) else None
            if not talk:
                said["empty"] += 1
                continue
            if talk["brought"]["from"] not in said["from"]:
                said["from"].append(talk["brought"]["from"])
            kind = room.take_in(talk)
            if kind == "new":
                said["new"].append(talk["id"])
            else:
                said[kind] += 1
    if not said["new"] and not said["newer"] and not said["same"]:
        raise CommandError("There are no chats in this file that Curlicue can read.")
    return said
