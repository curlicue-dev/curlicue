"""Who holds the phone: a PIN, or the face or finger that the phone itself knows. Both are a choice.

It is this PC that asks and that looks at the answer, so a stolen key alone opens nothing, whatever page somebody puts around it. Of the PIN only
a slow hash is kept, and after ten wrong ones the phone is out. Face and finger never leave the phone: it signs a question of this PC with a key
that it gives out for nobody else (WebAuthn, ES256), and here is only the public half of that key."""
import hashlib
import hmac
import json
import os
import time
from urllib.parse import urlsplit

from harness import push
from harness.files import CommandError
from harness.lock import from_letters, letters

ROUNDS, FREE, MOST_WRONG, PAUSE = 300_000, 4, 10, 30      # so many wrong ones without a wait, then 30 seconds, 60, 120 ... and after ten it is out


def _slow(code, salt):
    return hashlib.pbkdf2_hmac("sha256", code.encode(), salt, ROUNDS)


def made(code):
    code = str(code)
    if not (code.isascii() and code.isdigit() and 4 <= len(code) <= 12):
        raise CommandError("A PIN has 4 to 12 digits.")
    salt = os.urandom(16)
    return {"salt": letters(salt), "hash": letters(_slow(code, salt)), "wrong": 0, "until": 0.0}


def rest(pin):
    """Seconds until the next try."""
    return max(0, int(pin["until"] - time.time() + 0.99))


def attempt(pin, code):
    """(right, what is kept from now on). Call it only when rest() is 0."""
    if hmac.compare_digest(from_letters(pin["hash"]), _slow(str(code)[:40], from_letters(pin["salt"]))):
        return True, {**pin, "wrong": 0, "until": 0.0}
    wrong = pin["wrong"] + 1
    return False, {**pin, "wrong": wrong, "until": time.time() + PAUSE * 2 ** (wrong - FREE - 1) if wrong > FREE else 0.0}


def read(found):
    """A PIN from the file, or ValueError."""
    if len(from_letters(found["salt"])) != 16 or len(from_letters(found["hash"])) != 32:
        raise ValueError
    return {"salt": found["salt"], "hash": found["hash"], "wrong": int(found["wrong"]), "until": float(found["until"])}


def _whole(der):
    """The two numbers of a signature, 32 bytes each, out of their usual wrapping."""
    if len(der) < 8 or der[0] != 0x30 or der[1] != len(der) - 2:
        raise ValueError
    at, out = 2, b""
    for _ in range(2):
        size = der[at + 1]
        number = der[at + 2:at + 2 + size]
        if der[at] != 2 or len(number) != size or len(number.lstrip(b"\0")) > 32:
            raise ValueError
        out, at = out + number.lstrip(b"\0").rjust(32, b"\0"), at + 2 + size
    if at != len(der):
        raise ValueError
    return out


HEAD = bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d030107034200") + b"\x04"      # what stands before a public key of this kind


def face(name, key):
    """What is kept of the key of a phone."""
    key = from_letters(str(key))
    if not 8 <= len(str(name)) <= 400 or len(key) != len(HEAD) + 64 or not key.startswith(HEAD):
        raise CommandError("This phone has a kind of key that Curlicue does not know.")
    return {"id": str(name), "key": letters(key[len(HEAD):])}


def proven(kept, asked, server, d):
    """Did the phone sign exactly this question, on our page, after it saw the right face or finger?"""
    try:
        said, data, signed = (from_letters(str(d[k])) for k in ("client", "data", "sign"))
        words, home = json.loads(said), urlsplit(server)
        return bool(asked) and d["id"] == kept["id"] and words["type"] == "webauthn.get" and hmac.compare_digest(str(words["challenge"]).encode(), asked.encode()) \
            and words["origin"] == f"{home.scheme}://{home.netloc}" and not words.get("crossOrigin") and len(data) >= 37 and data[:32] == hashlib.sha256(home.hostname.encode()).digest() \
            and data[32] & 5 == 5 and push.signed(kept["key"], data + hashlib.sha256(said).digest(), _whole(signed))
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return False
