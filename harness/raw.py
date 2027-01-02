"""Reads what a model writes, token by token, when the model server leaves a part of it out.

MEASURED: one family writes each message with a mark that says what kind it is. Our commands came without such a mark, whole and right, and the server
dropped them without a word: 25 attempts at one step ended with nothing. Here the marks are read from the numbers of the tokens, and the commands arrive."""
import re

from harness.commands import NAMES, OPEN

MARKS = {"begin": "<|message_model|>", "thought": "<|content_thinking|>", "text": "<|content_text|>", "end": "<|end_message|>"}
BARE = re.compile(rf"\s*({'|'.join(NAMES)})(?=(?:\s+[\w-]+\s*=\s*[\"'][^\n]*)?\s*/?>)")      # MEASURED: in 7 of 8 commands the first "<" was missing

MAYBE = re.compile(rf"\s*(?:[a-z_]{{0,10}}|(?:{'|'.join(NAMES)})(?:\s[^\n>]{{0,300}})?)\Z")      # this can still become one


def usable(messages):
    """Only text can be asked for in this way."""
    return all(isinstance(m["content"], str) or all(part["type"] == "text" for part in m["content"]) for m in messages)


def plain(messages):
    return [{**m, "content": m["content"] if isinstance(m["content"], str) else "\n".join(part["text"] for part in m["content"])} for m in messages]


def request(body, prompt):
    """The same wish for /completion. What only the chat knows is left out."""
    keep = {k: v for k, v in body.items() if k not in ("messages", "max_tokens", "chat_template_kwargs", "stream_options", "grammar", "tools") and not k.startswith(("thinking_", "reasoning_"))}
    return {**keep, "prompt": prompt, "n_predict": body["max_tokens"], "return_tokens": True}


ENOUGH = "\n\nI have thought enough. Now the command."


def closing(marks, prompt, thought, words):
    """The numbers that go in to end a thought here and begin the text. MEASURED: thoughts of 5000 tokens ended with nothing. Closed at 1500, 16 of 16 replies were a whole command, about 10 seconds later."""
    return [*prompt, *thought, *words, marks["end"], marks["begin"], marks["text"]]


class Reader:
    """Turns the pieces of /completion into the pieces of a chat."""
    def __init__(self, marks):
        self.marks = {number: kind for kind, number in marks.items()}
        self.kind, self.begun, self.waiting, self.said = "text", False, "", ""

    @property
    def only_thinks(self):
        return self.kind == "thought" and not self.said and not self.waiting.strip()

    def read(self, chunk):
        """[(part, text)], and whether the reply is over."""
        out, kinds = [], [self.marks[t] for t in chunk.get("tokens") or [] if t in self.marks]
        if kinds and kinds[-1] != "end" and chunk.get("content"):      # the mark stands before the words of its piece
            self._mark(kinds, out)
            kinds = []
        if words := chunk.get("content"):
            self._words(words, out)
        self._mark(kinds, out)
        over = bool(chunk.get("stop")) or ("end" in kinds and bool(OPEN.search(self.said)))      # without this it goes on, and gives a second command before it has seen the result of the first
        if over:
            self._let_go(out)
        return out, over

    def _mark(self, kinds, out):
        for kind in kinds:
            self._let_go(out)
            if kind in ("begin", "end"):
                self.kind, self.begun = "text", False
            else:
                self.kind = kind

    def _words(self, words, out):
        if self.kind == "thought":
            out.append(("reasoning_content", words))
        elif self.begun:
            self._say(words, out)
        else:                                                    # the first word of a message shows whether it is a command without its first sign
            self.waiting += words
            if BARE.match(self.waiting) or not MAYBE.match(self.waiting):
                self._let_go(out)

    def _let_go(self, out):
        words, self.waiting = self.waiting, ""
        if words.strip():
            self.begun = True
            self._say(("\n" if self.said else "") + BARE.sub(r"<\1", words, count=1) if BARE.match(words) else ("\n" if self.said else "") + words, out)

    def _say(self, words, out):
        self.said += words
        out.append(("content", words))
