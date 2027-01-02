"""The way of sync.py over the small server of Curlicue (cloud/vault.js), for who has no repository.

A folder here is made the same as what the server has, and what changed in it is sent back. Names and contents are packed and locked
before they leave (lock.py), with a key that only the computers of this person have. Pictures stay where they are: this is for text."""
import hashlib
import http.client
import json
import secrets
import struct
import urllib.error
import urllib.request
import zlib
from pathlib import Path

import config
from harness import lock, trust
from harness import files
from harness.files import CommandError

MARK = "curlicue:"                         # what an address of this kind begins with. The key follows
PATTERNS = ("chats/*.json", "devices/*.json", "memory.txt", "instructions.txt", "deleted.json")
ONE, ONCE = 1_890_000, 6_000_000           # bytes: one thing at most, and one message
LONGEST = 60 * 2**20                       # of one chat, unpacked
SIGNS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"  # no letters that look like others
CODE, RECOVERY = 12, 55                     # letters of a code for another computer, and of one to print out
FULL = "Your sync is full, so new messages stay on this PC for now. Open Settings, Sync, and press Make room."


class Full(CommandError):
    """No room on the server for what is new."""


class Faster(OSError):
    """Another computer sent something in the same moment. The round begins anew."""
    def __init__(self):
        super().__init__("rejected, fetch first")


class Closed(CommandError):
    """Everything was deleted from the server, by this person on another computer."""


class Unreachable(Exception):
    pass


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def _ask(method, path, data=None, pass_="", wait=60):
    """(number, contents). Only what the server says counts as an answer; everything else is no connection."""
    if not config.PHONE_SERVER:
        raise CommandError("There is no server for this.")
    ask = urllib.request.Request(config.PHONE_SERVER + path, data=data, method=method, headers={"User-Agent": "curlicue", "Content-Type": "application/octet-stream", **({"Authorization": f"Bearer {pass_}"} if pass_ else {})})
    try:
        with urllib.request.build_opener(_Stay, trust.Checked).open(ask, timeout=wait) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        with error:
            if error.code >= 500 and error.code != 507 or error.code == 429:
                raise Unreachable from None
            return error.code, b""
    except (OSError, http.client.HTTPException):
        raise Unreachable from None


def _said(answer):
    try:
        return trust.told(answer)
    except OSError:                                              # the sign-in page of a hotel: that is no connection either
        raise Unreachable from None


class Vault:
    def __init__(self, address, folder):
        key = lock.from_letters(address.removeprefix(MARK))
        if len(key) != 32:
            raise CommandError("That key is not complete.")
        self.folder, self.names = folder, lock.part(key, "curlicue vault names")
        self.path, self.word = f"/vault/{lock.part(key, 'curlicue vault').hex()[:32]}", lock.letters(lock.part(key, "curlicue vault pass"))
        self.lock, self.file = lock.Lock(lock.part(key, "curlicue vault things")), folder / "seen.json"
        self.direct = lock.part(key, "curlicue vault direct")       # for direct.py
        self.rev, self.seen, self.sizes = 0, {}, {"used": 0, "full": 0}

    def sign(self, name):
        return lock.part(self.names, name).hex()[:32]

    # ------------------------------------------------------------ one thing
    def shut(self, name, data):
        return self.lock.close(zlib.compress(name.encode() + b"\n" + data, 6))

    def size(self, name, data):
        """How much room it takes on the server."""
        return len(zlib.compress(name.encode() + b"\n" + data, 6)) + 28

    def open(self, sign, data):
        """(name, contents), or None for what is not from one of the own computers."""
        try:
            work = zlib.decompressobj()
            plain = work.decompress(self.lock.open(data), LONGEST)
            name, contents = plain.split(b"\n", 1)
            name = name.decode()
        except (lock.Broken, zlib.error, ValueError):
            return None
        return (name, contents) if not work.unconsumed_tail and self.sign(name) == sign and self._ours(name) else None

    @staticmethod
    def _ours(name):
        """A name from outside becomes a file here, so it must be one of ours."""
        parts = name.split("/")
        plain = all(p and p[0] != "." and all(c.isascii() and (c.isalnum() or c in "._-") for c in p) for p in parts)
        return plain and (name in PATTERNS or (len(parts) == 2 and parts[0] in ("chats", "devices") and name.endswith(".json")))

    # ------------------------------------------------------------ there and back
    def pull(self):
        """Makes the folder the same as the server has it. False: there is nothing yet."""
        self.folder.mkdir(parents=True, exist_ok=True)
        code, answer = _ask("GET", self.path, pass_=self.word)
        if code == 404:
            self.rev, self.seen = 0, {}
            for file in self._files().values():
                file.unlink()
            return False
        if code == 410:
            raise Closed("Your chats were deleted from the server on another computer, so this one has stopped too. What is here stays here.")
        if code != 200:
            raise CommandError("The server does not know this computer. Set up sync once more.")
        said = _said(answer)
        self.rev, self.sizes = said["rev"], {"used": said["used"], "full": said["full"], "email": said.get("email")}      # None: the server links none
        there = {name: rev for name, rev, _ in said["things"]}
        try:
            old = json.loads(self.file.read_text("utf-8"))        # {sign: [rev, name, digest]}
        except (OSError, ValueError):
            old = {}
        self.seen, want = {}, []
        for sign, rev in there.items():
            was = old.get(sign)
            file = self.folder / was[1] if was and was[1] else None
            if was and was[0] == rev and (not file or (file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest() == was[2])):
                self.seen[sign] = was
            else:
                want.append(sign)
        while want:
            code, answer = _ask("POST", f"{self.path}/get", json.dumps(want).encode(), self.word, 300)
            if code != 200:
                raise Unreachable
            at, got = 0, set()
            while at + 36 <= len(answer):
                sign, size = answer[at:at + 32].decode("ascii", "replace"), struct.unpack(">I", answer[at + 32:at + 36])[0]
                found = self.open(sign, answer[at + 36:at + 36 + size])
                at += 36 + size
                got.add(sign)
                if sign not in there:
                    continue
                if found:
                    file = self.folder / found[0]
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes(found[1])
                self.seen[sign] = [there[sign], *((found[0], hashlib.sha256(found[1]).hexdigest()) if found else ("", ""))]
            if not got & set(want):                               # taken away in this very moment
                raise Faster
            want = [s for s in want if s not in got]
        names = {was[1] for was in self.seen.values()}
        for name, file in self._files().items():
            if name not in names:
                file.unlink()
        self._note()
        return True

    def _files(self):
        return {file.relative_to(self.folder).as_posix(): file for pattern in PATTERNS for file in self.folder.glob(pattern)}

    def _note(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        files.keep(self.file, json.dumps(self.seen))

    def push(self, may=lambda: True):
        """Sends what is different in the folder. Answers whether there was anything."""
        files, put, big = self._files(), {}, []
        now = {name: file.read_bytes() for name, file in files.items()}
        for name, data in now.items():
            was = self.seen.get(self.sign(name))
            if not was or was[2] != hashlib.sha256(data).hexdigest():
                shut = self.shut(name, data)
                (big.append(name) if len(shut) > ONE else put.__setitem__(name, shut))
        if big:
            raise CommandError("One chat is too long for sync. Keep it on this PC only: that is in the menu of the chat.")
        drop = [sign for sign, was in self.seen.items() if was[1] and was[1] not in now]
        if not put and not drop:
            return False
        while put or drop:                                        # what goes away first, so that there is room
            part, size = {}, 0
            for name in sorted(put, key=lambda n: n != "deleted.json"):      # and what was deleted on purpose before all else
                if part and size + len(put[name]) > ONCE:
                    break
                part[name], size = put[name], size + len(put[name])
            if not may():
                raise CommandError("A newer copy of Curlicue is running. This one sends nothing any more.")
            head = json.dumps({"put": [[self.sign(n), len(d)] for n, d in part.items()], "drop": drop}).encode()
            code, answer = _ask("POST", f"{self.path}/put?base={self.rev}", struct.pack(">I", len(head)) + head + b"".join(part.values()), self.word, 600)
            if code == 409:
                raise Faster
            if code == 413:
                raise Full(FULL)
            if code == 410:
                raise Closed("Your chats were deleted from the server on another computer, so this one has stopped too. What is here stays here.")
            if code == 507:
                raise CommandError("The server has no room for more people just now. Try again in a few days, or use a repository of your own.")
            if code != 200:
                raise CommandError("The server did not take it. Try again later.")
            said = _said(answer)
            self.rev, self.sizes = said["rev"], {**self.sizes, "used": said["used"], "full": said["full"]}
            for sign in drop:
                self.seen.pop(sign, None)
            for name in part:
                self.seen[self.sign(name)] = [self.rev, name, hashlib.sha256(now[name]).hexdigest()]
                del put[name]
            drop = []
            self._note()
        return True

    def delete(self):
        """Everything on the server goes. The other computers stop when they see that."""
        code, _ = _ask("DELETE", self.path, pass_=self.word)
        if code not in (200, 404, 410):
            raise CommandError("The server did not delete it. Try again later.")

    def email(self, said=None):
        """Links this place to an address for mail. {"email": …} sends a code there, {"code": …} shows that it arrived, None takes the link away."""
        code, _ = _ask("POST" if said else "DELETE", f"{self.path}/email", json.dumps(said).encode() if said else None, self.word)
        if code != 200:
            raise CommandError({400: "That does not look like an email address.", 403: "That is not the code. Look at the mail once more.", 410: "That code is over. Ask for a new one.",
                                423: "Too many codes for today. Try again tomorrow.", 424: "The mail could not be sent. Try again later."}.get(code, "That did not work. Try again later."))


# ---------------------------------------------------------------- a second computer
def new_address():
    return MARK + lock.letters(secrets.token_bytes(32))


def _from_code(code):
    """(where it is, the key it is locked with). Slow on purpose, so that nobody can try codes by the million."""
    whole = hashlib.scrypt(code.encode(), salt=b"curlicue pairing", n=2**15, r=8, p=1, maxmem=2**26, dklen=64)
    return whole[:16].hex(), whole[32:]


def offer(address):
    """A code that lets one other computer in, within ten minutes."""
    code = "".join(secrets.choice(SIGNS) for _ in range(CODE))
    where, key = _from_code(code)
    answer, _ = _ask("POST", f"/pair/{where}", lock.letters(lock.Lock(key).close(lock.from_letters(address.removeprefix(MARK)))).encode())
    if answer != 200:
        raise CommandError("The server gave no code. Try it once more.")
    return "-".join(code[i:i + 4] for i in range(0, CODE, 4))


def recovery(address):
    """The key as letters to print out, for when all computers are lost. It is made here and goes nowhere."""
    key = lock.from_letters(address.removeprefix(MARK))
    number, out = int.from_bytes(key + _check(key)), ""
    for _ in range(RECOVERY):
        number, rest = divmod(number, len(SIGNS))
        out = SIGNS[rest] + out
    return "-".join(out[i:i + 5] for i in range(0, RECOVERY, 5))


def _check(key):
    return hashlib.sha256(b"curlicue recovery" + key).digest()[:2]


def _recovered(code):
    number = 0
    for c in code:
        number = number * len(SIGNS) + SIGNS.index(c)
    whole = number.to_bytes(35)                                   # 55 letters can hold a little more than 34 bytes
    key = whole[1:33]
    if whole[0] or whole[33:] != _check(key):
        raise CommandError("There is a mistake in this recovery code. Compare it letter by letter.")
    place = Vault(MARK + lock.letters(key), Path())           # only to ask, nothing is written
    answer, _ = _ask("GET", place.path, pass_=place.word)
    if answer != 200:
        raise CommandError("The code is right, but the server has nothing under it any more.")
    return MARK + lock.letters(key)


def accept(code):
    """The address that another computer offers, or the one in a recovery code."""
    code = "".join(c for c in str(code).upper() if c.isalnum())
    if len(code) == RECOVERY and not set(code) - set(SIGNS):
        return _recovered(code)
    if len(code) != CODE or set(code) - set(SIGNS):
        raise CommandError("A code has 12 letters and numbers, such as K7QM-9XRT-2HPW.")
    where, key = _from_code(code)
    answer, data = _ask("GET", f"/pair/{where}")
    if answer != 200:
        raise CommandError("That code does not work. It is good for ten minutes, and only once. Get a new one on your other PC.")
    try:
        return MARK + lock.letters(lock.Lock(key).open(lock.from_letters(data.decode("ascii"))))
    except (lock.Broken, ValueError):
        raise CommandError("That code does not work. Get a new one on your other PC.") from None
