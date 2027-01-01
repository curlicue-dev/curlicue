"""Reads the first part of a model file (GGUF): what kind of model it is, without loading it."""
import mmap
import re
import struct
from pathlib import Path

_SIZES = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}
_TABLE, _ON_DISK = re.compile(r"per_layer_token_embd|ple_embd", re.I), 4 * 2**30      # llama-server does this by itself for tables above 4 GB
_KEPT = 200_000                      # letters of one value. Lists of words are skipped, they can be 10 MB


class NotAModel(ValueError):
    """The file is no GGUF file, or not a whole one."""


class _Reader:
    def __init__(self, file):
        self.file = file

    def take(self, count):
        data = self.file.read(count)
        if len(data) != count:
            raise NotAModel("The file ends too early. It may not be downloaded completely.")
        return data

    def number(self, letter):
        return struct.unpack("<" + letter, self.take(struct.calcsize("<" + letter)))[0]

    def text(self):
        size = self.number("Q")
        if size > 64 * 2**20:
            raise NotAModel("This is not a model file that can be read.")
        data = self.take(size)
        return data[:_KEPT].decode("utf-8", "replace")

    def skip_texts(self, count, part=2**20):
        """Steps over a list of words. There can be half a million of them, so this works on large parts and not word by word in the file."""
        unpack, at, data, big = struct.Struct("<Q").unpack_from, 0, b"", 64 * 2**20
        while count:
            data, at = data[at:] + self.file.read(part), 0       # what is left of the last part begins with the size of a word
            end = len(data) - 8
            if end < 0:
                raise NotAModel("The file ends too early. It may not be downloaded completely.")
            while count and at <= end:
                size = unpack(data, at)[0]
                if size > big:
                    raise NotAModel("This is not a model file that can be read.")
                at += 8 + size
                count -= 1
            if at > len(data):                                   # the last word goes on after this part
                self.file.seek(at - len(data), 1)
                data, at = b"", 0
        self.file.seek(at - len(data), 1)

    def value(self, kind):
        if kind in _SIZES:
            return self.number(_SIZES[kind])
        if kind == 8:
            return self.text()
        if kind != 9:
            raise NotAModel("This is not a model file that can be read.")
        inner, count = self.number("I"), self.number("Q")
        if count > 50_000_000:
            raise NotAModel("This is not a model file that can be read.")
        if inner in _SIZES:
            size = struct.calcsize("<" + _SIZES[inner]) * count
            if count <= 64:
                return [self.number(_SIZES[inner]) for _ in range(count)]
            self.file.seek(size, 1)
            return None
        if inner == 8:
            self.skip_texts(count)
            return None
        return [self.value(inner) for _ in range(count)]


def template(path):
    """The rules by which a conversation is written down for this model. Goes straight to it: the lists of words before it take a second to walk through."""
    name = b"tokenizer.chat_template"
    with open(path, "rb") as file:
        if file.read(4) != b"GGUF":
            raise NotAModel("This is not a GGUF file.")
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
            at = data.find(struct.pack("<Q", len(name)) + name + struct.pack("<I", 8), 0, 128 * 2**20)      # its length, its name, and "a text follows"
            if at < 0:
                return ""
            file.seek(at + 12 + len(name))
            return _Reader(file).text()


def table_bytes(path):
    """Bytes of the big tables in this file from which only a few rows are read for each word. llama-server leaves those on the disk, so they take no room on a graphics card."""
    with open(path, "rb", buffering=2**20) as file:
        read = _Reader(file)
        if file.read(4) != b"GGUF" or read.number("I") < 2:
            raise NotAModel("This is not a GGUF file. Curlicue uses models in that format.")
        many, step = read.number("Q"), 32
        for _ in range(min(read.number("Q"), 4000)):
            key, value = read.text(), read.value(read.number("I"))
            if key == "general.alignment" and isinstance(value, int) and value > 0:
                step = value
        found = []
        for _ in range(min(many, 100_000)):
            name = read.text()
            read.take(8 * read.number("I") + 4)                  # its shape and its kind
            found.append((read.number("Q"), name))
        begins = -(-file.tell() // step) * step
    found.sort()
    ends = [at for at, _ in found[1:]] + [Path(path).stat().st_size - begins]
    return sum(end - at for (at, name), end in zip(found, ends) if _TABLE.search(name) and end - at > _ON_DISK)


def parameters(path):
    """How many numbers this file holds, without the big tables from which only a few rows are read. Counted, because what files say about themselves is often missing or wrong."""
    with open(path, "rb", buffering=2**20) as file:
        read = _Reader(file)
        if file.read(4) != b"GGUF" or read.number("I") < 2:
            raise NotAModel("This is not a GGUF file. Curlicue uses models in that format.")
        many, count = read.number("Q"), 0
        for _ in range(min(read.number("Q"), 4000)):
            read.text(), read.value(read.number("I"))
        for _ in range(min(many, 100_000)):
            name, size = read.text(), 1
            for _ in range(read.number("I")):
                size *= read.number("Q")
            read.take(12)                                        # its kind and its place
            count += 0 if _TABLE.search(name) and size > _ON_DISK else size
    return count


def usual(path):
    """Is this a file as llama.cpp expects it? Ollama packs some models its own way: under a name of its own, or with the eyes inside the same file."""
    try:
        with open(path, "rb", buffering=2**20) as file:
            read, kind = _Reader(file), ""
            if file.read(4) != b"GGUF" or read.number("I") < 2:
                return False
            many = read.number("Q")
            for _ in range(min(read.number("Q"), 4000)):
                key, value = read.text(), read.value(read.number("I"))
                kind = value if key == "general.architecture" else kind
            for _ in range(min(many, 100_000)):
                if read.text().startswith(("v.", "mm.")):
                    return False
                read.take(8 * read.number("I") + 12)             # its shape, its kind and its place
        return kind != "gptoss"
    except (OSError, ValueError):
        return False


def facts(path):
    """{name, kind, context, layers, experts, predicts, template...} of a model file."""
    found = {}
    with open(path, "rb", buffering=2**20) as file:
        read = _Reader(file)
        if file.read(4) != b"GGUF":
            raise NotAModel("This is not a GGUF file. Curlicue uses models in that format.")
        if read.number("I") < 2:
            raise NotAModel("This GGUF file is too old.")
        read.number("Q")
        for _ in range(min(read.number("Q"), 4000)):
            key = read.text()
            found[key] = read.value(read.number("I"))
    kind = str(found.get("general.architecture", ""))
    number = lambda name: found.get(f"{kind}.{name}") if isinstance(found.get(f"{kind}.{name}"), int) else 0
    template = str(found.get("tokenizer.chat_template") or "")
    return {
        "name": str(found.get("general.name") or Path(path).stem)[:80], "kind": kind, "type": str(found.get("general.type") or "model"),
        "context": number("context_length"), "layers": number("block_count"), "experts": number("expert_count"),
        "predicts": number("nextn_predict_layers"),          # layers that guess the next words, built into the file
        "talks": bool(template), "tools": "tools" in template, "thinks": any(word in template for word in ("enable_thinking", "<think", "reasoning_effort", "reasoning_content")),
        "temperature": found.get("general.sampling.temp"), "top_k": found.get("general.sampling.top_k"), "min_p": found.get("general.sampling.min_p"),
    }
